"""D16 重写：装配图组合根的公共入口仍是 boot.main。"""
from __future__ import annotations

import inspect
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import ai_new.modules.agent_common.boot as boot


class BootGraphPublicApiTest(unittest.TestCase):
    def test_main_contract(self):
        self.assertTrue(callable(boot.main))
        self.assertIn("argv", inspect.signature(boot.main).parameters)
        self.assertIn("对外只有 main", boot.__doc__ or "")


if __name__ == "__main__":
    unittest.main()
