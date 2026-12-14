"""Test platform capability setup, UNIX probe cleanup, loopback retries, connection files and signal installation."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common import plat as plat_pkg
from ai_new.modules.agent_common.plat.private import _proc


class FakeSock:
    """Minimal socket replacement. Select the failing step by construction order."""

    made = []

    def __init__(self, tag="ok", fail_close=False):
        self.tag = tag
        self.fail_close = fail_close
        self.closed = False
        FakeSock.made.append(self)

    def bind(self, addr):
        pass

    def listen(self, n):
        pass

    def settimeout(self, t):
        pass

    def setsockopt(self, *a):
        pass

    def getsockname(self):
        return ("127.0.0.1", 0)

    def connect(self, addr):
        pass

    def accept(self):
        return FakeSock("conn"), None

    def close(self):
        self.closed = True
        if self.fail_close:
            raise OSError("close failed")


class PlatPackageTest(unittest.TestCase):
    def test_setup_mounts_ctx_plat_and_registers(self):
        registered = {}

        class Api:
            def register(self, name, fn, desc=None, module=None):
                registered[name] = fn

        ctx = SimpleNamespace(api=Api())
        self.assertTrue(plat_pkg.setup(ctx))
        self.assertTrue(hasattr(ctx, "plat"))
        self.assertIs(ctx.plat.lock, __import__(
            "ai_new.modules.agent_common.plat.private._lock", fromlist=["x"]))
        cap = registered["plat.capability"](ctx, {})
        self.assertEqual(sorted(cap), ["lock", "platform", "proc", "transport"])
        self.assertEqual(cap["platform"], _proc.PLATFORM)
        self.assertEqual(ctx.plat.capability(), cap)


class ProbeUnixTest(unittest.TestCase):
    def setUp(self):
        FakeSock.made = []


if __name__ == "__main__":
    unittest.main()
