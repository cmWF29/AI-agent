"""Test bwrap virtual path rejection, ensure_cwd, Job cleanup, broken stdin pipes and pump exceptions."""

import asyncio
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from hive_policy import policy
from ai_new.modules.agent_common.exec import _route_run, setup
from ai_new.modules.agent_common.exec.private import _runner as r


class ResolverTest(unittest.TestCase):
    def test_network_mount_is_one_file_only_and_never_private(self):
        resolver = mock.Mock()
        target = resolver.resolve.return_value
        target.__str__ = mock.Mock(return_value="/run/systemd/resolve/stub-resolv.conf")
        self.assertEqual(r._resolver_mount(True, resolver), [])
        resolver.resolve.assert_not_called()
        self.assertEqual(r._resolver_mount(False, resolver), ["--ro-bind", str(target), str(target)])
        target.is_relative_to.assert_called_once_with("/run")
        target.is_relative_to.return_value = False
        self.assertEqual(r._resolver_mount(False, resolver), [])
        target.is_relative_to.return_value = True
        target.is_file.return_value = False
        self.assertEqual(r._resolver_mount(False, resolver), [])
        resolver.resolve.side_effect = FileNotFoundError()
        self.assertEqual(r._resolver_mount(False, resolver), [])


class Reader:
    def __init__(self, lines=None, exc=None):
        self.lines = list(lines or [])
        self.exc = exc

    async def read(self, n=-1):
        if self.lines:
            return self.lines.pop(0)
        if self.exc:
            raise self.exc
        return b""


class Writer:
    def __init__(self, fail=False):
        self.fail = fail

    def write(self, data):
        if self.fail:
            raise BrokenPipeError("x")

    async def drain(self):
        if self.fail:
            raise BrokenPipeError("x")

    def close(self):
        pass


class Proc:
    def __init__(self, code=0, out=None, err=None, hang=False, stdin_fail=False, read_exc=None):
        self.returncode = None if hang else code
        self._code = code
        self.stdout = Reader(out or [], read_exc)
        self.stderr = Reader(err or [])
        self.stdin = Writer(stdin_fail)
        self.pid = 1
        self.killed = False

    async def wait(self):
        if self.returncode is None:
            self.returncode = self._code
        return self.returncode

    def kill(self):
        self.killed = True
        self.returncode = -9


class Runtime:
    def __init__(self, cancel=False):
        self._cancel = cancel

    def cancelled(self, key, since):
        return self._cancel


class Api:
    def call(self, name, payload=None, caller=None):
        return {"value": 10}


class Ctx:
    def __init__(self, runtime=None):
        self.runtime = runtime if runtime is not None else Runtime()
        self.api = Api()
        self.storage = mock.Mock(checkpoint_root=mock.Mock(return_value=None))


class BwrapEdgeTest(unittest.TestCase):
    def setUp(self):
        self._which = mock.patch.object(r.shutil, "which", return_value="/bwrap")
        self._which.start()

    def tearDown(self):
        self._which.stop()


class RouteTest(unittest.TestCase):
    def test_relative_executable_with_spaces_and_distinct_arguments(self):
        import os
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "tools here" / "print value.exe"
            target.parent.mkdir()
            windows = os.name == "nt"
            program = Path(os.environ["SystemRoot"]) / "System32/cmd.exe" if windows else Path("/bin/echo")
            shutil.copy2(program, target)
            argv = ["tools here/print value.exe", *(["/d", "/c", "echo"] if windows else []), "one", "value"]
            with mock.patch.object(asyncio, "create_subprocess_exec", wraps=asyncio.create_subprocess_exec) as launch:
                result = asyncio.run(_route_run(Ctx(), dict(argv=argv, cwd=folder)))
            self.assertTrue(result["ok"], result)
            self.assertEqual(Path(launch.call_args.args[0]), target)
            self.assertEqual(launch.call_args.args[1:], tuple(argv[1:]))
            self.assertEqual(result["out"].strip(), "one value")
            self.assertNotIn("executable", result)
            self.assertEqual(argv[0], "tools here/print value.exe")

    def test_started_wrapper_retains_status_and_submitted_program(self):
        sandbox = dict(engine="bwrap", cwd="/workspace", private=True)
        argv = ["missing tool ./input.txt", "one value"]
        proc = Proc(code=127, err=[b"not found"])
        with mock.patch.object(r.os, "name", "posix"), mock.patch.object(r, "_bwrap_command", return_value=(["bwrap"], None)), \
                mock.patch.object(asyncio, "create_subprocess_exec", return_value=proc) as launch:
            result = asyncio.run(_route_run(Ctx(), dict(argv=argv, cwd=".", sandbox=sandbox)))
        self.assertEqual(launch.call_args.args, ("bwrap", *argv))
        self.assertEqual((result["code"], result["err"], result["executable"]), (127, "not found", argv[0]))
        self.assertEqual(result["cwd"], "/workspace")
        self.assertNotIn("No process started", str(result))

    def test_workspace_creation_failure_reports_only_the_mount(self):
        sandbox = dict(engine="bwrap", cwd="/workspace")
        with mock.patch.object(r.os, "name", "posix"), mock.patch.object(r, "Path") as path, \
                mock.patch.object(asyncio, "create_subprocess_exec") as launch:
            path.return_value.mkdir.side_effect = PermissionError(13, "Permission denied", "/backing")
            result = asyncio.run(_route_run(Ctx(), dict(argv=["example"], cwd="/backing",
                                                        ensure_cwd=True, sandbox=sandbox)))
        launch.assert_not_called()
        self.assertEqual((result["ok"], result["code"], result["cwd"]), (False, "cwd_unavailable", "/workspace"))
        self.assertIn("Permission denied", result["error"])
        self.assertNotIn("/backing", str(result))

    def test_mounted_process_reports_the_visible_directory_even_when_missing(self):
        sandbox = dict(engine="bwrap", cwd="/workspace")
        with mock.patch.object(r.os, "name", "posix"), mock.patch.object(r, "_bwrap_command", return_value=(["bwrap"], None)), \
                mock.patch.object(asyncio, "create_subprocess_exec", return_value=Proc()):
            for exists in (True, False):
                with mock.patch.object(r.os.path, "isdir", return_value=exists):
                    result = asyncio.run(_route_run(Ctx(), dict(argv=["example"], cwd="/backing", sandbox=sandbox)))
                self.assertEqual(result["ok"], exists, result)
                self.assertEqual(result["cwd"], "/workspace")
                self.assertNotIn("/backing", str(result))

    def test_partial_read_failure_does_not_become_a_successful_receipt(self):
        proc = Proc(out=[b"partial\n"], read_exc=OSError("pipe error"))
        with mock.patch.object(asyncio, "create_subprocess_exec", return_value=proc), \
                mock.patch.object(r.plat, "job_ready", return_value=False):
            result = asyncio.run(_route_run(Ctx(), dict(argv=[sys.executable])))
        self.assertFalse(result["ok"])
        self.assertEqual(result["code"], 0)
        self.assertEqual(result["out"], "partial\n")
        self.assertIn("pipe error", result["error"])

    def test_pipe_deadline_after_direct_exit_and_task_cancellation(self):
        async def run(mode):
            ctx = Ctx()
            ready = asyncio.Event()
            stopped = asyncio.Event()
            proc = Proc()
            proc._transport = mock.Mock()

            async def blocked(_):
                ready.set()
                try:
                    await asyncio.Event().wait()
                finally:
                    stopped.set()

            proc.stdout.read = blocked
            options = dict(argv=[sys.executable], cancel=dict(id="fixture"), timeout=0.05 if mode == "timeout" else 5)
            settings = mock.Mock()
            settings.command.timeout_seconds = 5
            settings.command.poll_seconds = 0.01
            settings.command.cleanup_seconds = 0.02
            with mock.patch.object(asyncio, "create_subprocess_exec", return_value=proc), \
                    mock.patch.object(r.plat, "job_ready", return_value=False), \
                    mock.patch.object(r.os, "killpg", create=True) as group, mock.patch.object(r, "policy", settings):
                task = asyncio.create_task(_route_run(ctx, options))
                await asyncio.wait_for(ready.wait(), policy.acceptance.join_seconds)
                if mode == "task":
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
                else:
                    ctx.runtime._cancel = mode == "cancelled"
                    result = await asyncio.wait_for(task, policy.acceptance.join_seconds)
                    self.assertFalse(result["ok"])
                    self.assertEqual((result["killed"], result["code"]), (mode, 0))
                self.assertTrue(stopped.is_set())
                proc._transport.close.assert_called_once()
                if r.os.name == "posix":
                    group.assert_called_once_with(proc.pid, r.signal.SIGKILL)

        for mode in ("timeout", "cancelled", "task"):
            with self.subTest(mode=mode):
                asyncio.run(run(mode))

    def test_limits_and_child_environment(self):
        with mock.patch.object(asyncio, "create_subprocess_exec") as launch:
            for field, invalid in (("timeout", (-1, True, "5", float("nan"), float("inf"))),
                                   ("max_out_chars", (-1, True, "5", 1.5))):
                for value in invalid:
                    reply = asyncio.run(_route_run(Ctx(), {"argv": [sys.executable], field: value}))
                    self.assertEqual(reply["code"], "bad_request", reply)
            launch.assert_not_called()
        public = dict(PATH="path", HOME="home", LANG="lang", HTTPS_PROXY="http://proxy.invalid", VIRTUAL_ENV="env")
        private = dict(AI_NEW_STORE_URL="fixture", EXAMPLE_API_KEY="fixture", EXAMPLE_TOKEN="fixture",
                       SERVICE_PASSWORD="fixture", EXAMPLE_SECRET_ACCESS_KEY="fixture", DB_CREDENTIALS="fixture")
        with mock.patch.dict(r.os.environ, dict(public, **private), clear=True):
            self.assertEqual(r._child_environment(), public)
            self.assertTrue(set(private) <= set(r.os.environ))

    def test_job_probe_retries_and_binds_before_resume(self):
        from ai_new.modules.agent_common.plat.private import _winjob

        with mock.patch.object(_winjob, "_STATE", None), mock.patch.object(_winjob, "PLATFORM", "nt"), \
                mock.patch.object(_winjob, "Job") as ctor, mock.patch.object(_winjob.subprocess, "Popen") as spawn:
            job = ctor.return_value.__enter__.return_value
            job.launch_options.return_value = dict(creationflags=_winjob._CREATE_SUSPENDED)
            job.start.side_effect = [False, True]
            proc = spawn.return_value
            proc.poll.side_effect = [None, 0]
            proc.wait.return_value = 0
            self.assertFalse(_winjob.probe()["verified"])
            proc.kill.assert_called_once()
            self.assertTrue(_winjob.probe()["verified"])
            self.assertTrue(_winjob.probe()["verified"])
            self.assertEqual(spawn.call_count, 2)
            self.assertEqual(job.start.call_count, 2)
            for call in spawn.call_args_list:
                self.assertEqual(call.kwargs["creationflags"], _winjob._CREATE_SUSPENDED)

    def test_cancelled_before_launch(self):
        with mock.patch.object(asyncio, "create_subprocess_exec") as launch:
            result = asyncio.run(_route_run(Ctx(Runtime(True)), dict(argv=[sys.executable], cancel=dict(id="S", since=1))))
            self.assertEqual(result["code"], "cancelled")
            launch.assert_not_called()

    def test_empty_operands_keep_their_position_and_empty_program_is_rejected(self):
        got = asyncio.run(_route_run(Ctx(), {"argv": [
            sys.executable, "-c", "import sys; print(repr(sys.argv[1:]))", "", "last"]}))
        self.assertTrue(got["ok"])
        self.assertEqual(got["out"].strip(), "['', 'last']")
        got = asyncio.run(_route_run(Ctx(), {"argv": ["", sys.executable]}))
        self.assertEqual(got["code"], "no_argv")

    def test_setup_and_route_run(self):
        captured = {}

        class RegApi(Api):
            def register(self, name, fn, desc=None, module=None, internal=False):
                captured["name"] = name
                captured["fn"] = fn

        ctx = Ctx()
        ctx.api = RegApi()
        self.assertTrue(setup(ctx))
        self.assertEqual(captured["name"], "exec.run")
        self.assertTrue(asyncio.iscoroutinefunction(captured["fn"]))
        got = asyncio.run(captured["fn"](ctx, {"argv": [sys.executable, "-c", "print('ok')"]}))
        self.assertTrue(got["ok"])
        self.assertEqual(got["out"], "ok\n")

    def test_checkpoint_scope_overrides_supplied_host_sandbox(self):
        ctx = Ctx()
        root = str(Path.cwd().resolve())
        ctx.storage.checkpoint_root.return_value = root
        payload = dict(argv=["example"], sandbox=dict(engine="path"))
        with mock.patch.object(r, "_checkpoint", return_value=dict(ok=True)) as checkpoint, \
                mock.patch.object(r, "_run_process") as host:
            self.assertTrue(asyncio.run(_route_run(ctx, payload))["ok"])
        sandbox = dict(engine="checkpoint", root=root)
        checkpoint.assert_awaited_once_with(ctx, dict(payload, cwd=root, sandbox=sandbox), sandbox)
        host.assert_not_called()


if __name__ == "__main__":
    unittest.main()
