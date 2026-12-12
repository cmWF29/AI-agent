"""节点侧的宿主采样必须两端都能跑。

契约来源：``node_agent.py`` 是 Windows 与 Linux 双端共用的常驻进程。负载采样早期写
``os.getloadavg()``，Windows 上该方法不存在且抛的是 ``AttributeError``（不是
``OSError``），首轮心跳就把进程打死；表现为"任务在跑、节点不在册"
（🔴 实测：Windows 节点 ``node-agent-*-err.log`` 里
``AttributeError: module 'os' has no attribute 'getloadavg'``，台账 ``win-01``
last_seen 不推进）。容量采样同理：Windows 走 ``GlobalMemoryStatusEx`` 回退。

这里锁的是"没有 getloadavg 也要能给出负载字段"，以及容量字段恒为整数。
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
        # Windows 上 getattr(os, "getloadavg") 为 None；节点不能因此崩。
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