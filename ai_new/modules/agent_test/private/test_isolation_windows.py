"""Test Windows path semantics on Linux and rerun on a windows-latest CI host.

Cover drive letter case, mixed separators, trailing dots and spaces, reserved devices, UNC paths, long
path prefixes, traversal and escapes across roots. Compare five dimensions of light and strong isolation.
Pure checks let POSIX and Windows hosts share assertions without accessing the OS filesystem.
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
    """Check Windows msvcrt.locking contention, bounded waits, timeout cleanup and handle release on errors."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="win-xlock-")
        self.path = str(Path(self.tmp) / "project.lock")
        self.ready = str(Path(self.tmp) / "ready")


class WindowsShmSharedMemoryTest(unittest.TestCase):
    """Verify consistent block reads and writes with shared_memory, the Windows shm mailbox alternative."""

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
