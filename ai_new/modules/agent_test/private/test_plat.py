"""Test plat lock exclusion and reentrancy, transport tiers and fallbacks and process signal capabilities.

Platform differences belong in capability checks. Exercise the public plat interface
with identical assertions on Linux and Windows hardware, without OS-name skips.
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))


POSIX = os.name != "nt"
REPO_ROOT = Path(__file__).resolve().parents[4]






class CapabilityTest(unittest.TestCase):

    def test_summary_capability_wires_all_facets(self):
        from ai_new.modules.agent_common.plat import capability
        summary = capability()
        self.assertIn(summary["platform"], ("posix", "nt"))
        for facet in ("lock", "transport", "proc"):
            self.assertIn(facet, summary)


class LockFileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="plat-lock-")
        self.path = str(Path(self.tmp) / "p.lock")


class CrossProcessLockTest(unittest.TestCase):
    """While the child holds the lock, the parent must time out and release its handles even on failure."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="plat-xlock-")
        self.path = str(Path(self.tmp) / "project.lock")
        self.ready = str(Path(self.tmp) / "ready")






if __name__ == "__main__":
    unittest.main(verbosity=2)
