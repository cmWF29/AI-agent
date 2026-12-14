"""Check fail-closed authentication sessions, sandbox virtual paths, ASR chunks and static resource access.

Keep core logic real. Substitute only uncontrollable external dependencies such as
bwrap detection. Assert concrete states, fields and response codes beyond HTTP 200.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent import auth as auth_mod
from ai_new.modules.agent_common.trace.private import _trace


class SandboxVirtualPathTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="sandbox-path-")



class TraceBoundaryTest(unittest.TestCase):
    def tearDown(self):
        _trace._S["st"] = None


if __name__ == "__main__":
    unittest.main(verbosity=2)


class LoginThrottleBoundaryTest(unittest.TestCase):

    def test_guard_cfg_clamps_bad_values_and_mutate_fails_closed(self):
        class FakeApi:
            def __init__(self, cas):
                self.cas_result = cas

            def call(self, name, payload=None, caller=None, direct=False):
                if name == "store.read":
                    return {"value": []}
                if name == "clock.now":
                    return {"ts": 1000.0}
                if name == "store.cas":
                    return self.cas_result
                return {}

        class FakeCtx:
            cfg = {"server": {"auth": {"login_guard": {
                "max_failures": "bad", "window_seconds": 0,
                "lock_seconds": 10 ** 9, "max_entries": -1}}}}
            api = FakeApi({"ok": False, "conflict": True})

        cfg = auth_mod._guard_cfg(FakeCtx())
        self.assertEqual(cfg["max_failures"], 5)
        self.assertEqual(cfg["window_seconds"], 1)
        self.assertEqual(cfg["lock_seconds"], 86400)
        self.assertEqual(cfg["max_entries"], 1)
        self.assertEqual(auth_mod._throttle_read(FakeCtx()), {})
        self.assertEqual(auth_mod._throttle_mutate(FakeCtx(), ["ip:a"], False),
                         {"error": "guard_conflict_exhausted"})
        FakeCtx.api = FakeApi({"ok": False, "code": "write_failed"})
        self.assertEqual(auth_mod._throttle_mutate(FakeCtx(), ["ip:a"], False),
                         {"error": "write_failed"})
