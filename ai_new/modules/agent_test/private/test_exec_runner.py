"""Process output and timeout."""
import sys
from _public_contract import PublicApiCase


class TestExecRunnerTest(PublicApiCase):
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
