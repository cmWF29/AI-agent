"""Exercise console reads and writes against isolated deployments and a fresh process."""
import json
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

import yaml

from hive_policy import policy
from _fixtures import ROOT, stage, write_config
from ai_new.modules.agent_common.boot.private._boot import Context, _build


class ConsoleSettings(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.root = stage(Path(folder))
        self.config = self.root / "agent_common/config"
        self.file = self.config / "console-overrides.yaml"
        for key in ("AI_NEW_DATA", "AI_NEW_NODE_CONFIG", "AI_NEW_NODE_NAME", "AI_NEW_NODE_ID",
                    "AI_NEW_NODE_ENDPOINT", "AI_NEW_PORT", "AI_NEW_LLM_BASE_URL", "AI_NEW_STORE_URL"):
            if key in os.environ:
                self.addCleanup(os.environ.__setitem__, key, os.environ.pop(key))
            else:
                self.addCleanup(os.environ.pop, key, None)
        os.environ["AI_NEW_DATA"] = folder

    def start(self, **extra):
        self.original = write_config(self.root, dict(server=dict(host="127.0.0.1", port=0,
                                                                token="private-token"), **extra))
        self.ctx = Context(ROOT)
        _build(self.ctx, start_phase=False)
        self.addCleanup(self.ctx.http.server_close)
        self.saved = self.original.read_bytes()
        self.get()

    def get(self, **payload):
        result = self.ctx.demand_engine.run_callable("settings-control", payload)
        self.assertTrue(result["ok"], result.get("failed"))
        self.view = result["result"]
        self.fields = {field["key"]: field for field in self.view["fields"]}
        self.assertNotIn("private-", str(self.view))

    def save(self, **edits):
        self.get(revision=self.view["revision"], changes=[dict(key=k, value=v) for k, v in edits.items()])

    def reject(self, **payload):
        before = self.file.read_bytes() if self.file.exists() else None
        result = self.ctx.demand_engine.run_callable("settings-control", payload)
        self.assertFalse(result["ok"])
        self.assertEqual(self.file.read_bytes() if self.file.exists() else None, before)

    def test_company_profile_uses_deployed_binding_and_independent_wire_mode(self):
        company = dict(base_url="https://private-provider.example/v1", model="chat", api_key="private-credential")
        self.start(pc_route="local", pc_single_server=True, llm=dict(profiles=dict(company=company)))
        self.assertIn("company", self.view["sources"])
        self.assertNotIn("profile.pc.wire_schema", self.fields)
        self.get(revision=self.view["revision"], create=dict(name="team", source="company"))
        self.save(**{"profile.team.wire_schema": True, "profile.team.model": "new-model"})
        self.assertEqual(self.fields["profile.team.model"]["next"], "new-model")
        self.assertTrue(self.fields["profile.team.wire_schema"]["next"])
        self.assertFalse(self.fields["profile.company.wire_schema"]["next"])
        self.assertNotIn("private-", self.file.read_text())

    def test_route_alias_and_restarted_fresh_process(self):
        self.start(pc_route="local")
        self.assertNotIn("pc_single_server", self.fields)
        self.assertFalse(self.view["pending"])
        self.assertEqual(self.view["sources"], ["pc"])
        self.assertEqual(self.fields["profile.default.provider"]["source"], "Alias of pc")
        self.assertFalse(self.fields["policy.tickets.note_responses"]["next"])
        self.get(revision=self.view["revision"], create=dict(name="local-test", source="pc"))
        self.save(**{"profile.pc.model": "fixture-chat", "profile.pc.think": False,
                     "profile.local-test.num_batch": 83, "policy.recall.checklists": 4,
                     "policy.pc.todos.note_rerank.candidates": 23, "todos.note_rerank.think": True,
                     "todos.embedding_model": "fixture-embedding", "todos.summary_profile": "local-test",
                     "policy.console.poll_ms": 810, "policy.command.timeout_seconds": 17,
                     "policy.tickets.note_responses": True, "runtime.session_workers": 3,
                     "sessions.context.resume_on_boot": False, "policy.fork.until_return": False})
        self.assertTrue(self.view["pending"])
        self.assertNotEqual(self.ctx.cfg["llm"]["model"], "fixture-chat")
        self.assertEqual(self.original.read_bytes(), self.saved)
        self.reject(revision=self.view["revision"], remove="local-test")
        code = """
from pathlib import Path
from hive_policy import policy, console_settings
from ai_new.modules.agent_common.boot.private._boot import Context, _build
from ai_new.modules.agent_common.llm import _encode_call
from ai_new.modules.agent.todos.private import _summary
from scripts.pc_model import resident_settings
ctx = Context(Path.cwd())
_build(ctx, start_phase=False)
try:
    view = ctx.demand_engine.run_callable("settings-control", {})["result"]
    assert not view["pending"]
    cfg, todos = ctx.cfg["llm"], ctx.cfg["todos"]
    assert cfg["model"] == cfg["profiles"]["pc"]["model"] == "fixture-chat"
    assert todos["embedding_model"] == "fixture-embedding"
    assert resident_settings()["models"] == {"/api/chat":"fixture-chat", "/api/embed":"fixture-embedding"}
    assert todos["note_rerank"]["candidates"] == 23
    assert todos["note_rerank"]["selected"] == 4
    assert todos["note_rerank"]["think"]
    assert _summary.profile(ctx) == "local-test"
    assert ctx.runtime._session_pool._max_workers == 3
    assert not ctx.cfg["sessions"]["context"]["resume_on_boot"]
    assert policy.command.timeout_seconds == 17
    public = console_settings(policy)
    assert public["poll_ms"] == 810 and public["note_responses"] and not public["until_return"]
    request = _encode_call(ctx, dict(llm_profile="local-test", messages=[dict(role="user",content="fixture")],
                           response_format=dict(type="json_schema",json_schema=dict(schema=dict(type="object")))), True)
    assert request["payload"]["options"]["num_batch"] == 83
    assert request["payload"]["think"] is False
finally:
    ctx.http.server_close()
"""
        result = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, capture_output=True,
                                text=True, timeout=policy.acceptance.startup_seconds)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.save(**{"todos.summary_profile": "pc"})
        self.get(revision=self.view["revision"], remove="local-test")
        self.assertNotIn("local-test", self.view["custom"])
        self.save(pc_route="relay")
        self.assertEqual(self.fields["profile.pc.provider"]["source"], "Managed relay")
        self.assertEqual(self.fields["profile.default.provider"]["next"], "Unconfigured")

    def test_relay_copies_follow_the_pc_model_through_switch_and_restart(self):
        self.start(pc_route="relay")
        self.get(revision=self.view["revision"], create=dict(name="copy", source="pc"))
        key = "profile.copy.model"
        self.assertEqual(self.fields[key]["kind"], "read")
        self.reject(revision=self.view["revision"], changes=[dict(key=key, value="different")])
        self.save(pc_route="local")
        self.assertEqual(self.fields[key]["kind"], "model")
        self.save(**{key: "local-only"})
        self.reject(revision=self.view["revision"], changes=[dict(key="pc_route", value="relay"),
                                                             dict(key=key, value="different")])
        self.save(pc_route="relay")
        self.save(**{"profile.pc.model": "chat-v2", "profile.copy.num_batch": 43})
        self.assertEqual(self.fields[key]["next"], "chat-v2")
        self.assertIn("inactive", self.fields[key]["source"])
        code = """
import io, json
from pathlib import Path
from types import SimpleNamespace
from ai_new.modules.agent_common.boot.private._boot import Context, _build
from ai_new.modules.agent_common.llm import _encode_call
from scripts.pc_model import Inference
ctx = Context(Path.cwd())
_build(ctx, start_phase=False)
try:
    models = ctx.demand_engine.run_callable("ticket-models", {})["result"]["items"]
    assert {p["profile"]:p["model"] for p in models} == {"copy":"chat-v2", "pc":"chat-v2"}
    wire = _encode_call(ctx, dict(llm_profile="copy", messages=[dict(role="user",content="fixture")],
                        response_format=dict(type="json_schema",json_schema=dict(schema=dict(type="object")))), True)
    assert wire["payload"]["options"]["num_batch"] == 43
    assert wire["url"].endswith("/api/chat")
    body = json.dumps(wire["payload"]).encode()
    accepted, errors = [], []
    handler = SimpleNamespace(path="/api/chat", models=Inference.models, headers={"Content-Length": str(len(body))},
                              rfile=io.BytesIO(body), forward=accepted.append, send_error=lambda *args:errors.append(args))
    Inference.do_POST(handler)
    assert accepted == [body] and not errors
finally:
    ctx.http.server_close()
"""
        result = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, capture_output=True,
                                text=True, timeout=policy.acceptance.startup_seconds)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.save(pc_route="local")
        self.assertEqual(self.fields[key]["next"], "local-only")
        self.save(pc_route="relay")
        self.get(revision=self.view["revision"], changes=[dict(key=key, reset=True)])
        self.assertFalse(self.fields[key]["override"])
        self.save(pc_route="local")
        self.assertEqual(self.fields[key]["next"], "chat-v2")

    def test_deployment_secrets_and_conflicting_writes(self):
        node = self.root / "node.yaml"
        node.write_text(yaml.safe_dump(dict(pc_route="relay", runtime=dict(api_workers=7),
                                            nodes=dict(endpoint="https://private-node/"),
                                            llm=dict(base_url="https://private-provider/api?key=private-secret",
                                                     api_key="private-key", model="deployed"))), encoding="utf8")
        os.environ["AI_NEW_NODE_CONFIG"] = str(node)
        self.start()
        self.assertEqual(self.fields["profile.default.model"]["kind"], "read")
        self.assertEqual(self.fields["runtime.api_workers"]["kind"], "read")
        revision = self.view["revision"]
        for key, value in (("server.auth.enabled", False), ("server.token", "fake"),
                           ("profile.default.base_url", "http://localhost"), ("todos.embedding_url", "url"),
                           ("pc_route", "local"), ("runtime.api_workers", 4),
                           ("runtime.session_workers", True), ("policy.nodes.ttl_seconds", 1),
                           ("policy.console.poll_ms", -1), ("todos.summary_profile", "missing"),
                           ("todos.note_rerank.profile", "default"), ("web.bundle", "fake"),
                           ("profile.pc.model", "x-cloud"), ("../../config.yaml", 1)):
            with self.subTest(key=key):
                self.reject(revision=revision, changes=[dict(key=key, value=value)])
        self.reject(revision=revision, create=dict(name="../bad", source="default"))
        self.reject(revision=revision, create=dict(name="pc", source="default"))
        self.get(revision=revision, create=dict(name="service", source="default"))
        self.assertNotIn("private-", self.file.read_text(encoding="utf8"))
        self.reject(revision=revision, remove="service")
        self.save(**{"profile.service.timeout": 65})
        self.get(revision=self.view["revision"], changes=[dict(key="profile.service.timeout", reset=True)])
        self.assertFalse(self.fields["profile.service.timeout"]["override"])
        self.assertEqual(self.saved, self.original.read_bytes())
        node.write_text(node.read_text(encoding="utf8") + "pc_timeout: 51\n", encoding="utf8")
        self.reject(revision=self.view["revision"], remove="service")

    def test_cross_origin_and_unauthenticated_host(self):
        self.start()
        host = self.ctx.http
        threading.Thread(target=host.serve_forever, daemon=True).start()
        self.addCleanup(host.shutdown)
        url = f"http://127.0.0.1:{host.server_address[1]}/api/rpc/demand_engine/run"
        request = urllib.request.Request(url, data=b'{"id":"settings-control"}',
                                         headers={"Content-Type": "application/yaml", "X-Auth-Token": "private-token"})
        with self.assertRaises(urllib.error.HTTPError) as denied:
            urllib.request.urlopen(request, timeout=policy.acceptance.api_seconds)
        self.assertEqual(denied.exception.code, 403)
        self.ctx.cfg["server"]["token"] = ""
        for headers in ({"Origin": "https://foreign.invalid"}, {"Sec-Fetch-Site": "cross-site"},
                        {"Host": "foreign.invalid"}, {"Content-Type": "text/plain"}):
            request = urllib.request.Request(url, data=json.dumps(dict(id="settings-control")).encode(),
                                             headers={"Content-Type": "application/yaml", **headers})
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(request, timeout=policy.acceptance.api_seconds)
            self.assertEqual(error.exception.code, 403)

    def test_restart_needs_idle_current_revision_without_edits(self):
        from unittest.mock import Mock, patch
        self.start()
        revision = self.view["revision"]
        self.reject(restart=True, revision=revision)
        self.ctx.request_restart = Mock()
        self.reject(restart=True, revision="stale")
        self.reject(restart=True, revision=revision, changes=[])
        with patch.object(self.ctx.runtime, "active_keys", return_value={"busy"}):
            self.reject(restart=True, revision=revision)
        self.get(restart=True, revision=revision)
        self.assertTrue(self.view["restarting"])
        self.ctx.request_restart.assert_not_called()

    def test_one_writer_per_revision_and_node_precedence(self):
        self.start()
        revision = self.view["revision"]
        barrier = threading.Barrier(2)

        def save(workers):
            barrier.wait(timeout=policy.acceptance.join_seconds)
            payload = dict(revision=revision, changes=[dict(key="runtime.session_workers", value=workers)])
            return self.ctx.demand_engine.run_callable("settings-control", payload)["ok"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(list(pool.map(save, (9, 10))), [True, False])
        node = self.root / "node.yaml"
        node.write_text("runtime: {session_workers: 11}\n", encoding="utf8")
        os.environ["AI_NEW_NODE_CONFIG"] = str(node)
        self.get()
        field = self.fields["runtime.session_workers"]
        self.assertEqual(field["next"], 11)
        self.assertEqual(field["kind"], "read")
        self.get(revision=self.view["revision"], changes=[dict(key=field["key"], reset=True)])
        self.assertEqual(yaml.safe_load(self.file.read_bytes()), {})

    def test_local_alias_preserves_the_environment_and_rejects_linked_overrides(self):
        os.environ["AI_NEW_LLM_BASE_URL"] = "http://private-stub.invalid/v1"
        self.start(pc_route="local")
        self.assertEqual(self.ctx.cfg["llm"]["base_url"], os.environ["AI_NEW_LLM_BASE_URL"])
        self.assertEqual(self.fields["profile.default.provider"]["source"], "AI_NEW_LLM_BASE_URL")
        self.assertNotEqual(self.ctx.cfg["llm"]["profiles"]["pc"]["base_url"], os.environ["AI_NEW_LLM_BASE_URL"])
        os.link(self.original, self.file)
        self.reject(revision=self.view["revision"], changes=[dict(key="runtime.session_workers", value=8)])
        self.assertEqual(self.original.read_bytes(), self.saved)


def browser_settings(page, case):
    """Run with the recorded round still open and restore the staged source afterward."""
    from playwright.sync_api import expect
    page.locator("#open-settings").click()
    dialog = page.locator("#systemSettings")
    expect(dialog).to_be_visible()
    page.locator("#ssFind").fill("session_workers")
    field = dialog.locator('[data-key="runtime.session_workers"]')
    expect(field).to_be_visible()
    previous = int(field.input_value())
    field.fill(str(previous + 1))
    page.locator("#ssSave").click()
    expect(dialog.locator("#ssStatus")).to_contain_text("Restart Hive")
    page.locator("#ssClose").click()
    page.locator("#open-settings").click()
    page.locator("#ssFind").fill("session_workers")
    expect(field).to_have_value(str(previous + 1))
    expect(dialog.locator(".ss-pending b")).to_have_text(str(previous))
    case.assertTrue(dialog.evaluate("d=>d.scrollWidth<=d.clientWidth"))
    case.assertTrue(dialog.locator("#ssBody").evaluate("d=>d.scrollWidth<=d.clientWidth"))
    dialog.locator("[data-reset]").click()
    page.locator("#ssSave").click()
    expect(field).to_have_value(str(previous))
    page.locator("#ssClose").click()
