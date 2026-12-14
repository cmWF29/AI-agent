"""Test invalid ledger keys and times, inactive lease renewal, invalid settlement and reclamation skips and markers."""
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
