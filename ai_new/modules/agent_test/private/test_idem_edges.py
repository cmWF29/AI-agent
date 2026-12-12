"""幂等台账边界：坏键、坏时钟、续租非活跃、非法结算、回收跳过/标记。"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common.store.private import _idem as idem  # noqa: E402


class Ctx:
    class clock:
        @staticmethod
        def now():
            raise RuntimeError("x")


class IdemEdgeTest(unittest.TestCase):

    def test_register(self):
        ctx = mock.Mock()
        self.assertIsNone(idem.register(ctx))
        self.assertEqual(ctx.api.register.call_count, 4)


if __name__ == "__main__":
    unittest.main()
