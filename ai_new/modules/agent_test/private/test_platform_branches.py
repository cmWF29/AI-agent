"""Exercise Windows Job, drive letter and probe failure paths on Linux with controlled stubs."""
from __future__ import annotations

import asyncio
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.exec.private import _runner  # noqa: E402


class _Proc:
    returncode = 0

    def __init__(self, rc=0, stdout="", stderr=""):
        self.returncode = rc
        self.stdout = stdout
        self.stderr = stderr


class _Job:
    def __init__(self, assign=True, fail=None):
        self.assign_result = assign
        self.fail = fail
        self.closed = False
        self.assigned = None

    def __enter__(self):
        if self.fail:
            raise self.fail
        return self

    def __exit__(self, *_exc):
        self.close()
        return False

    def assign(self, pid):
        self.assigned = pid
        return self.assign_result

    def close(self):
        self.closed = True


class JobObjectBranchesTest(unittest.TestCase):
    def setUp(self):
        _winjob._STATE = None
        self._old_state = None

    def tearDown(self):
        _winjob._STATE = None



class RunnerJobBranchesTest(unittest.TestCase):
    def _run(self, payload):
        return asyncio.run(_runner._arun(types.SimpleNamespace(runtime=None), payload))

    def _payload(self, **limits):
        return {"argv": [sys.executable, "-c", "pass"],
                "sandbox": {"engine": "winjob", "limits": limits}, "timeout": 5}

    def test_ready_false_and_job_error(self):
        with mock.patch.object(_runner._winjob, "ready", return_value=False):
            self.assertEqual(self._run(self._payload())["code"], "sandbox_unavailable")
        with mock.patch.object(_runner._winjob, "ready", return_value=True), \
                mock.patch.object(_runner._winjob, "Job",
                                  side_effect=_runner._winjob.JobError("x", "boom")):
            self.assertEqual(self._run(self._payload())["code"], "sandbox_unavailable")

    def test_spawn_oserror_closes_job(self):
        job = _Job()
        with mock.patch.object(_runner._winjob, "ready", return_value=True), \
                mock.patch.object(_runner._winjob, "Job", return_value=job), \
                mock.patch.object(_runner.asyncio, "create_subprocess_exec",
                                  side_effect=OSError("no")):
            self.assertEqual(self._run(self._payload())["code"], "spawn_failed")
            self.assertTrue(job.closed)

    def test_assign_false_kills_proc(self):
        job = _Job(assign=False)
        proc = types.SimpleNamespace(pid=7, kill=mock.Mock(),
                                     wait=mock.AsyncMock(return_value=0))
        with mock.patch.object(_runner._winjob, "ready", return_value=True), \
                mock.patch.object(_runner._winjob, "Job", return_value=job), \
                mock.patch.object(_runner.asyncio, "create_subprocess_exec",
                                  return_value=proc):
            out = self._run(self._payload())
            self.assertEqual(out["code"], "sandbox_assign_failed")
            proc.kill.assert_called_once()
            self.assertTrue(job.closed)

    def test_success_path_assigns_and_runs(self):
        job = _Job(assign=True)
        with mock.patch.object(_runner._winjob, "ready", return_value=True), \
                mock.patch.object(_runner._winjob, "Job", return_value=job):
            out = self._run(self._payload())
            self.assertTrue(out["ok"], out)
            self.assertIsInstance(job.assigned, int)


if __name__ == "__main__":
    unittest.main()
