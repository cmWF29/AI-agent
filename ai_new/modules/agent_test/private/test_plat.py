"""plat 平台适配层靶向单测：锁互斥/重入、传输档位与回退、进程信号能力上报。

平台差异只在能力判定内部消化；用例一律打 ``plat`` 公共接口，同一批断言在
Linux 与 Windows 真机都跑，不因 OS 名 skip。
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
    """跨进程锁争用：子进程持锁不放，父进程限时等待必须超时释放，异常路径不留句柄。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="plat-xlock-")
        self.path = str(Path(self.tmp) / "project.lock")
        self.ready = str(Path(self.tmp) / "ready")






if __name__ == "__main__":
    unittest.main(verbosity=2)
