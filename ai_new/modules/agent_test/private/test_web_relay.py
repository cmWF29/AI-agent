"""Exercise the Windows deployment contract without external hosts or live data."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
import uuid

import yaml

from _fixtures import ROOT, stage, write_config
from ai_new.modules.agent_common import config, http, plat
from ai_new.modules.agent_common.boot.private._boot import Context, _build
from hive_policy import load_policy, policy
from scripts import web_relay


class WebRelay(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, {k: v for k, v in os.environ.items()
                                                       if not k.startswith("AI_NEW_")}, clear=True))
        self.auth = dict(enabled=True, username="fixture", salt="fixture",
                         password_hash=sha256(b"fixture:example").hexdigest())
        self.port = policy.defaults.server.port

    def test_local_deployment_guard_and_ssh_policy(self):
        root = stage(self.folder)
        os.environ.update(AI_NEW_DATA=str(root), AI_NEW_WEB_RELAY="1")
        server = dict(host="127.0.0.1", auth=self.auth)
        write_config(root, dict(server=server))
        self.assertEqual(web_relay.local_port(), self.port)
        for change in (dict(host="0.0.0.0"), dict(token="node"), dict(tls=dict(enabled=True)),
                       dict(auth=dict(enabled=False)), dict(auth=dict(self.auth, password_hash="")),
                       dict(auth=dict(self.auth, password_hash=sha256(b"fixture:").hexdigest()))):
            with self.subTest(change=list(change)):
                write_config(root, dict(server={**server, **change}))
                with self.assertRaisesRegex(ValueError, "Web relay"):
                    config.setup(Context(ROOT))
                with self.assertRaisesRegex(ValueError, "Web relay"):
                    web_relay.local_port()
        weak = dict(self.auth, password_hash=sha256(b"fixture:123456").hexdigest())
        write_config(root, dict(server=dict(server, auth=weak)))
        # A guarded console can restart underneath a running relay.
        with self.assertRaisesRegex(ValueError, "default console password"):
            config.setup(Context(ROOT))
        with self.assertRaisesRegex(ValueError, "default console password"):
            web_relay.local_port()
        write_config(root, dict(server=server))
        with mock.patch.dict(os.environ, AI_NEW_STORE_URL="https://fixture.invalid"):
            with self.assertRaisesRegex(ValueError, "local storage"):
                config.setup(Context(ROOT))
        overlay = self.folder / "node.yaml"
        overlay.write_text("server: {port: 19543}")
        os.environ["AI_NEW_NODE_CONFIG"] = str(overlay)
        port = web_relay.local_port()
        self.assertEqual(port, 19543)
        directory = self.folder / "agent_common/demand_engine/demands"
        path = directory / "platform-contract.yaml"
        data = yaml.safe_load(path.read_bytes())
        data["settings"]["web_relay"]["forwarded"] = 19544
        data["settings"]["pc"]["relay"]["alive_interval"] = 7
        path.write_text(yaml.safe_dump(data), encoding="utf8")
        args = SimpleNamespace(destination="test@fixture.invalid", identity=None, ssh_port=None)
        os.environ.setdefault("SystemRoot", str(self.folder))
        for settings in (policy, load_policy(directory)):
            argv = web_relay.command(args, port, settings)
            self.assertEqual(argv[-3:], ["-R", f"127.0.0.1:{settings.web_relay.forwarded}:127.0.0.1:{port}",
                                        args.destination])
            self.assertEqual(argv[1:4], ["-NT", "-F", "none"])
            for option in ("StrictHostKeyChecking=yes", "BatchMode=yes", "ExitOnForwardFailure=yes",
                           f"ServerAliveInterval={settings.pc.relay.alive_interval}"):
                self.assertIn(option, argv)
        args.identity = overlay
        args.ssh_port = 2222
        argv = web_relay.command(args, port, policy)
        self.assertIn("IdentitiesOnly=yes", argv)
        self.assertEqual(argv[argv.index("-i") + 1], str(overlay.resolve()))
        self.assertEqual(argv[argv.index("-p") + 1], str(args.ssh_port))
        args.destination = "-unsafe"
        with self.assertRaises(ValueError):
            web_relay.command(args, port, policy)

    def test_anonymous_page_and_api_denial(self):
        root = stage(self.folder)
        os.environ["AI_NEW_DATA"] = str(root)
        write_config(root, dict(server=dict(host="127.0.0.1", port=0, auth=self.auth)))
        ctx = Context(ROOT)
        _build(ctx, start_phase=False)
        self.addCleanup(ctx.http.server_close)
        http.start(ctx)
        self.addCleanup(ctx.http.shutdown)
        port = ctx.http.server_port
        web_relay.check_login(port, policy.pc.relay.connect_timeout)
        original = ctx.api.call

        def allow_api(name, *args, **kwargs):
            if name == "auth.verify" and "caller" not in kwargs:
                return dict(allow=True, mode="open")
            return original(name, *args, **kwargs)

        with mock.patch.object(ctx.api, "call", side_effect=allow_api):
            with self.assertRaisesRegex(ValueError, "session enforcement"):
                web_relay.check_login(port, policy.pc.relay.connect_timeout)
        ctx.cfg["server"]["auth"]["enabled"] = False
        with mock.patch.object(subprocess, "Popen") as spawn:
            with self.assertRaisesRegex(ValueError, "login redirect"):
                web_relay.connect(["unused"], port, policy)
            spawn.assert_not_called()

    def test_disconnect_and_guard_failure(self):
        process = mock.MagicMock()
        child = process.__enter__.return_value
        child.wait.side_effect = subprocess.TimeoutExpired("test", policy.web_relay.probe_seconds)
        child.poll.return_value = None
        with mock.patch.object(plat, "Job") as job, mock.patch.object(subprocess, "Popen", return_value=process), \
                mock.patch.object(subprocess, "CREATE_NO_WINDOW", 0, create=True), \
                mock.patch.object(web_relay, "check_login", side_effect=[OSError(), None, ValueError("unsafe")]), \
                mock.patch.object(web_relay, "time") as clock, self.assertLogs(level="WARNING"):
            clock.monotonic.return_value = 0
            with self.assertRaisesRegex(ValueError, "unsafe"):
                web_relay.reconnect(["unused"], self.port, policy)
            clock.sleep.assert_called_once_with(policy.pc.relay.retry_initial)
            job.return_value.__enter__.return_value.start.assert_called_once_with(child.pid)
            child.wait.assert_called_once_with(timeout=policy.web_relay.probe_seconds)
            child.terminate.assert_called_once_with()

    def test_console_transport_policy(self):
        from email.message import Message
        from ai_new.modules.agent_common.http.private import _server

        headers = Message()
        headers["Content-Type"] = "application/yaml"
        headers["Host"] = "localhost"
        headers["Origin"] = "http://localhost"
        headers["Content-Length"] = "1"
        self.assertEqual(_server._content_length(headers), 1)
        self.assertTrue(_server._console_origin(headers, "127.0.0.1", "open"))
        headers.replace_header("Origin", "https://console.invalid")
        self.assertFalse(_server._console_origin(headers, "127.0.0.1", "session"))
        headers.replace_header("Host", "console.invalid")
        self.assertTrue(_server._console_origin(headers, "127.0.0.1", "session"))
        self.assertFalse(_server._console_origin(headers, "127.0.0.1", "open"))
        headers["Content-Length"] = "1"
        with self.assertRaises(ValueError):
            _server._content_length(headers)
        self.assertTrue(_server._logout_matches({}, "current", "session"))
        self.assertFalse(_server._logout_matches({"token": "other"}, "current", "session"))
        self.assertFalse(_server._logout_matches({}, "current", "open"))
        with mock.patch.object(_server, "_Server") as listener, self.assertRaises(ValueError):
            _server.setup(SimpleNamespace(cfg=dict(server=dict(tls=dict(enabled=True)))))
        listener.assert_not_called()

        directory = stage(self.folder) / "agent_common/demand_engine/demands"
        path = directory / "platform-contract.yaml"
        data = yaml.safe_load(path.read_bytes())
        data["settings"]["http"].update(worker_limit=1, read_timeout_seconds=11)
        path.write_text(yaml.safe_dump(data))
        for config in (policy, load_policy(directory)):
            with mock.patch.object(_server, "policy", config), \
                    _server._Server(("127.0.0.1", 0), None, bind_and_activate=False) as server:
                for _ in range(config.http.worker_limit):
                    self.assertTrue(server.slots.acquire(blocking=False))
                request = mock.Mock()
                with mock.patch.object(server, "shutdown_request") as reject:
                    server.process_request(request, None)
                    reject.assert_called_once_with(request)
                with mock.patch.object(server, "_serve_client"):
                    server.process_request_thread(request, None)
                request.settimeout.assert_called_once_with(config.http.read_timeout_seconds)
                self.assertTrue(server.slots.acquire(blocking=False))

    def test_windows_entry_points(self):
        script = ROOT / "scripts/windows_node.ps1"
        source = script.read_text()
        self.assertNotIn("https://", source)
        self.assertIn("AI_NEW_WEB_RELAY", source)
        if sys.platform != "win32":
            return
        name = "Local\\HiveTest" + uuid.uuid4().hex
        with web_relay.single_instance(name):
            with self.assertRaisesRegex(RuntimeError, "already manages"), web_relay.single_instance(name):
                self.fail("A second relay was admitted.")
        with mock.patch.object(web_relay, "check_login"):
            self.assertEqual(web_relay.connect([sys.executable, "-B", "-c", "pass"], self.port, policy), 0)
        target = self.folder / "scripts/windows_node.ps1"
        target.parent.mkdir()
        target.write_text(source.replace("Global\\HiveLocalConsole", name))
        (self.folder / "agent_start.py").write_text(
            'import json,os\nprint(json.dumps({k:v for k,v in os.environ.items() if k.startswith("AI_NEW_")}))')
        data = self.folder / "private data"
        data.mkdir()
        overlay = self.folder / "node.yaml"
        overlay.write_text("{}")
        os.environ.update(AI_NEW_STORE_URL="https://old.invalid", AI_NEW_STORE_TOKEN="fixture",
                          AI_NEW_PORT="12000", AI_NEW_NODE_CONFIG="ignored", AI_NEW_NODE_ID="stale",
                          AI_NEW_LLM_BASE_URL="stale")

        def run(*args):
            return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                                   "Bypass", "-File", str(target), "-Python", sys.executable, *args],
                                  capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW,
                                  timeout=policy.acceptance.process_seconds)

        local = run("-LocalData", str(data))
        self.assertEqual(local.returncode, 0, local.stderr)
        self.assertEqual(json.loads(local.stdout), dict(AI_NEW_DATA=str(data), AI_NEW_WEB_RELAY="1"))
        remote = run("-StoreUrl", "https://worker.invalid", "-Config", str(overlay))
        self.assertEqual(remote.returncode, 0, remote.stderr)
        self.assertEqual(json.loads(remote.stdout)["AI_NEW_STORE_URL"], "https://worker.invalid")
        self.assertTrue({"AI_NEW_NODE_ID", "AI_NEW_PORT", "AI_NEW_LLM_BASE_URL"}.isdisjoint(json.loads(remote.stdout)))
        self.assertNotEqual(run("-LocalData", str(data), "-StoreUrl", "https://old.invalid").returncode, 0)

    def test_upgrade_precedes_guarded_startup(self):
        root = stage(self.folder / "site")
        private = write_config(root, dict(server=dict(auth=dict(enabled=False))))
        saved = private.read_bytes()
        path = root / "agent_common/demand_engine/demands/platform-contract.yaml"
        old = yaml.safe_load(path.read_bytes())
        del old["settings"]["web_relay"]
        del old["settings"]["recall"]["candidates"]  # An early policy import must fail.
        path.write_text(yaml.safe_dump(old), encoding="utf8")
        os.environ.update(AI_NEW_DATA=str(root), AI_NEW_WEB_RELAY="1")
        cmd = [sys.executable, "-B", str(ROOT / "agent_start.py")]
        if sys.platform == "win32":
            script = self.folder / "windows_node.ps1"
            source = (ROOT / "scripts/windows_node.ps1").read_text()
            source = source.replace("Global\\HiveLocalConsole", "Local\\HiveTest" + uuid.uuid4().hex)
            source = source.replace("$PSScriptRoot", "'" + str(ROOT / "scripts").replace("'", "''") + "'")
            script.write_text(source, encoding="utf-8-sig")
            cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                   "-File", str(script), "-Python", sys.executable, "-LocalData", str(root)]
            os.environ.pop("AI_NEW_WEB_RELAY")
        run = subprocess.run(cmd, capture_output=True, timeout=policy.acceptance.startup_seconds,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertNotEqual(run.returncode, 0)
        self.assertIn(b"Web relay requires console login", run.stderr)
        self.assertEqual(private.read_bytes(), saved)
        self.assertEqual(load_policy(path.parent).web_relay.forwarded, policy.web_relay.forwarded)
