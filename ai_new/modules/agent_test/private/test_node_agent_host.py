"""Ensure node host sampling works on both supported platforms.

node_agent.py runs persistently on Windows and Linux. On Windows,
os.getloadavg() raised AttributeError instead of OSError, killing the
first heartbeat. Tasks kept running while the node disappeared from the
registry. Windows node-agent-*-err.log showed AttributeError: module 'os'
has no attribute 'getloadavg' and last_seen stopped advancing for win-01.
Capacity sampling uses GlobalMemoryStatusEx as a Windows fallback.

Require a load field without getloadavg and integer capacity fields in every case.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import node_agent  # noqa: E402


class HostLoadTest(unittest.TestCase):
    def test_load_reported_when_getloadavg_exists(self):
        with mock.patch.object(node_agent.os, "getloadavg",
                               create=True, new=lambda: (1.234, 0.5, 0.25)):
            got = node_agent.host_load(3)
        self.assertEqual(got, {"load1": 1.23, "load5": 0.5, "load15": 0.25, "jobs": 3})

    def test_windows_without_getloadavg_falls_back_to_zero(self):
        # Windows lacks os.getloadavg. The node must keep running when getattr returns None.
        with mock.patch.object(node_agent.os, "getloadavg", create=True, new=None):
            got = node_agent.host_load(0)
        self.assertEqual(got, {"load1": 0.0, "load5": 0.0, "load15": 0.0, "jobs": 0})

    def test_loadavg_oserror_falls_back_to_zero(self):
        def boom():
            raise OSError("no loadavg")

        with mock.patch.object(node_agent.os, "getloadavg", create=True, new=boom):
            got = node_agent.host_load(2)
        self.assertEqual((got["load1"], got["jobs"]), (0.0, 2))

    def test_capacity_fields_are_ints(self):
        got = node_agent.host_capacity(Path("."))
        for key in ("cpu", "memory_mb", "disk_mb"):
            self.assertIsInstance(got[key], int, key)
        self.assertGreaterEqual(got["cpu"], 1)


if __name__ == "__main__":
    unittest.main()