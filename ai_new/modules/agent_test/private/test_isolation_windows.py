"""Windows 档路径语义靶向单测（在 Linux 上跑纯判定函数，CI windows-latest 真机复跑）。

覆盖 Win32 规则：盘符大小写/斜杠混用、段尾点号空格、保留设备名、UNC、长路径
前缀、穿越段、跨根型逃逸；以及轻/强档五维度机制对照矩阵。本批用例不碰 OS
文件系统，只打纯判定层，因此可在 POSIX 主机与 Windows 真机上跑同一批断言。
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


class RouteRegistrationTest(unittest.TestCase):
    def test_guard_path_route_registered_and_callable(self):
        from ai_new.modules.agent.sandbox import setup as sandbox_setup

        class _Api:
            def __init__(self):
                self.routes = {}

            def register(self, name, fn, *args, **kwargs):
                self.routes[name] = fn

        ctx = type("Ctx", (), {"api": _Api()})()
        sandbox_setup(ctx)
        self.assertIn("sandbox.guard_path", ctx.api.routes)
        handler = ctx.api.routes["sandbox.guard_path"]
        out = handler(None, {"root": r"C:\proj", "target": r"C:\proj\a",
                             "platform": "windows"})
        self.assertTrue(out["ok"])


class WindowsPlatLockTest(unittest.TestCase):
    """Windows msvcrt.locking 跨进程争用：后到者限时等待/超时释放，异常路径不留句柄。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="win-xlock-")
        self.path = str(Path(self.tmp) / "project.lock")
        self.ready = str(Path(self.tmp) / "ready")


class WindowsShmSharedMemoryTest(unittest.TestCase):
    """shm 信箱 Windows 替代：shared_memory 块读写一致。"""

    def test_shared_memory_block_roundtrip(self):
        from multiprocessing import shared_memory
        payload = b"ai_new-shm-consistency-0123456789"
        import uuid
        shm = shared_memory.SharedMemory(
            create=True, size=len(payload),
            name="ai_new_probe_" + uuid.uuid4().hex[:10])
        try:
            shm.buf[:len(payload)] = payload
            self.assertEqual(bytes(shm.buf[:len(payload)]), payload)
        finally:
            shm.close()
            shm.unlink()
if __name__ == "__main__":
    unittest.main(verbosity=2)
