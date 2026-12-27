"""Process output and timeout."""
import hashlib
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from _public_contract import PublicApiCase


class TestExecRunnerTest(PublicApiCase):
    @unittest.skipUnless(os.name == "nt", "Windows checkpoint execution")
    def test_checkpoint_uses_only_verified_runtime_for_configured_names(self):
        program = Path(os.environ["SystemRoot"]) / "System32/cmd.exe"
        runtime = dict(path=str(program), sha256=hashlib.sha256(program.read_bytes()).hexdigest(),
                       commands=["hivecmd"])
        work = self.ctx.storage.fork_workspace("test", sources=[("agent_common/exec", "messages.yaml")])
        self.addCleanup(work.close)
        args = dict(argv=["HiveCmd.exe", "/d", "/c", "echo sample>sample.txt"])
        with work.activate(), patch.dict(self.ctx.cfg["exec"], windows_checkpoint_runtime=runtime):
            missing = "missing tool ./input.txt"
            lookup = self.call("exec.run", dict(argv=[missing, "other argument"]))
            self.assertEqual((lookup["code"], lookup["executable"], lookup["cwd"]),
                             ("command_not_found", missing, str(work.root)))
            self.assertIn("No process started", lookup["error"])
            result = self.call("exec.run", args)
            self.assertTrue(result["ok"], result)
            self.assertNotIn("executable", result)
            self.assertEqual((work.root / "sample.txt").read_text().strip(), "sample")
            self.assertFalse((work.root / "hivecmd.exe").exists())
            runtime.update(sha256="0" * 64, commands=["cmd"])
            invalid = dict(argv=["cmd", "/d", "/c", "echo invalid>unexpected.txt"])
            denied = self.call("exec.run", invalid)
            self.assertFalse(denied["ok"])
            self.assertEqual(denied["executable"], invalid["argv"][0])
            self.assertFalse((work.root / "unexpected.txt").exists())

    def test_handler_declares_process_status_and_keeps_diagnostics(self):
        fields = dict(ok=True, out="partial", err="diagnostic", code=200, seconds=0.1)

        def sample(ctx, args, session):
            return dict(fields, **args)

        self.ctx.tools.register("sample_process", "Execute a process.", [], sample, process=True)
        self.ctx.tools.register("sample_data", "Return a record.", [], sample)

        def invoke(name, **args):
            return self.call("tools.execute", dict(name=name, args=args, defer=True))

        self.assertEqual(invoke("sample_data"), fields)
        self.assertEqual(invoke("sample_process"), dict(fields, ok=False))
        self.assertEqual(invoke("sample_process", code=0, killed="timeout"),
                         dict(fields, code=0, killed="timeout", ok=False))
        self.assertTrue(invoke("sample_process", code=0, out="exit=1")["ok"])
        self.assertFalse(invoke("sample_process", code=0, ok=False)["ok"])
        self.assertFalse(invoke("sample_process", code="unknown")["ok"])
        with self.assertRaises(ValueError):
            self.ctx.tools.register("mixed", "Mixed.", [], None, process=True, demand="other")

    def test_only_registered_demand_can_defer(self):
        def handler(ctx, args, session):
            return dict(ok=True, deferred=True, demand="ignored", input={}, out="partial")

        self.ctx.tools.register("custom", "Call a handler.", [], handler)
        result = self.call("tools.execute", dict(name="custom", args={}, defer=True))
        self.assertFalse(result["ok"])
        self.assertFalse(result["deferred"])
        self.assertEqual(result["out"], "partial")
        self.assertEqual(result["code"], "unexpected_deferred")
        self.ctx.tools.register("declared", "Call a demand.", [], None, demand="example")
        declared = self.call("tools.execute", dict(name="declared", args={}, defer=True))
        self.assertEqual(declared, dict(ok=True, deferred=True, demand="example", input={}))

    def test_timeout_includes_blocked_stdin(self):
        result = self.call("exec.run", dict(argv=[sys.executable, "-c", "import time; time.sleep(1.5)"],
                                            stdin="x" * 1_000_000, timeout=0.15))
        self.assertFalse(result["ok"])
        self.assertEqual(result["killed"], "timeout")
        self.assertGreater(result["seconds"], 0)

    def test_public_route_contract(self):
        success = self.call("exec.run", {"argv": [sys.executable, "-c", "print('ready')"]})
        self.assertTrue(success["ok"])
        self.assertEqual(success["code"], 0)
        self.assertIn("ready", success["out"])
        timeout = self.call("exec.run", {"argv": [sys.executable, "-c", "import time; time.sleep(5)"],
                                        "timeout": 0.2})
        self.assertFalse(timeout["ok"])
        self.assertEqual(timeout["killed"], "timeout")

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('exec.run', {'argv': [sys.executable, '-c', "print('concurrent')"]}, workers=4, rounds=2)
