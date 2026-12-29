"""Process output and timeout."""
import hashlib
import os
from pathlib import Path
import sys
from unittest.mock import patch
from _public_contract import PublicApiCase
from hive_policy import policy


class TestExecRunnerTest(PublicApiCase):
    def test_checkpoint_uses_only_verified_runtime_for_configured_names(self):
        work = self.ctx.storage.fork_workspace("test", sources=[("agent_common/exec", "messages.yaml")])
        self.addCleanup(work.close)
        if os.name != "nt":
            from ai_new.modules.agent_common.exec.private import _runner

            with work.activate(), patch.object(_runner.shutil, "which", return_value=None) as locate, \
                    patch.object(_runner.asyncio, "create_subprocess_exec") as launch:
                denied = self.call("exec.run", dict(argv=[sys.executable, "-V"]))
            self.assertFalse(denied["ok"])
            self.assertEqual((denied["code"], denied["executable"]), ("sandbox_unavailable", sys.executable))
            locate.assert_called_once_with("bwrap")
            launch.assert_not_called()
            return
        program = Path(os.environ["SystemRoot"]) / "System32/cmd.exe"
        runtime = dict(path=str(program), sha256=hashlib.sha256(program.read_bytes()).hexdigest(),
                       commands=["hivecmd"])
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

    def test_concurrent_checkpoint_directory_publication(self):
        from concurrent.futures import ThreadPoolExecutor
        import tempfile
        import threading
        from ai_new.modules.agent_common.exec.private import _appcontainer

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / "fixture"
            source.write_bytes(b"local fixture")
            runtime = dict(path=str(source), sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                           commands=["example"])
            barrier = threading.Barrier(2)
            publish = _appcontainer._publish_directory

            def simultaneous(stage, dest):
                barrier.wait(timeout=policy.acceptance.join_seconds)
                return publish(stage, dest)

            with patch.object(_appcontainer, "_publish_directory", side_effect=simultaneous), \
                    ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(_appcontainer.checkpoint_program, folder / name, "example", runtime)
                           for name in ("one", "two")]
                paths = [future.result() for future in futures]
            self.assertEqual(paths[0], paths[1])
            self.assertEqual(paths[0].read_bytes(), source.read_bytes())

    def test_timeout_includes_blocked_stdin(self):
        result = self.call("exec.run", dict(argv=[sys.executable, "-c", "import time; time.sleep(1.5)"],
                                            stdin="x" * 1_000_000, timeout=0.15))
        self.assertFalse(result["ok"])
        self.assertEqual(result["killed"], "timeout")
        self.assertGreater(result["seconds"], 0)

    def test_public_route_contract(self):
        from ai_new.modules.agent_common.exec.private import _runner

        success = self.call("exec.run", {"argv": [sys.executable, "-c", "print('ready')"]})
        self.assertTrue(success["ok"])
        self.assertEqual(success["code"], 0)
        self.assertIn("ready", success["out"])
        self.assertEqual(success["process_scope"], "windows_job" if os.name == "nt" else "process_group")
        argv = [sys.executable, "-c", "import sys; sys.stdout.write('output'); sys.stderr.write('errors')"]
        with patch.object(_runner, "DEFAULT_OUT_CHARS", 2):
            internal = self.call("exec.run", dict(argv=argv))
            self.assertEqual((internal["out"], internal["err"]), ("ou", "er"))
            for supplied, streams in (({}, ("output", "errors")), (dict(max_out_chars=0), ("output", "errors")),
                                      (dict(max_out_chars=3), ("out", "err"))):
                with self.subTest(supplied=supplied):
                    result = self.call("tools.execute", dict(name="exec", args=dict(argv=argv, **supplied)))
                    self.assertTrue(result["ok"], result)
                    self.assertEqual((result["out"], result["err"]), streams)
        timeout = self.call("exec.run", {"argv": [sys.executable, "-c", "import time; time.sleep(5)"],
                                        "timeout": 0.2})
        self.assertFalse(timeout["ok"])
        self.assertEqual(timeout["killed"], "timeout")

    def test_concurrent_public_reads(self):
        program = "import sys; sys.stdout.write(sys.argv[1]); sys.stderr.write('err-' + sys.argv[1])"
        batches = [[dict(argv=[sys.executable, "-c", program, f"run-{r}-{i}"]) for i in range(4)]
                   for r in range(2)]
        results = self.concurrent_reads("exec.run", batches)
        for request, result in zip(sum(batches, []), results, strict=True):
            marker = request["argv"][-1]
            with self.subTest(marker=marker):
                self.assertIs(result.get("ok"), True, result)
                self.assertEqual((result["code"], result["out"], result["err"]), (0, marker, "err-" + marker))
                self.assertNotIn("killed", result)
