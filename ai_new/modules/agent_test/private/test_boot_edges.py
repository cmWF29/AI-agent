"""D16 重写：组合根公共 API 只有 main；不导入私有 _boot 实现。"""
from __future__ import annotations

import inspect
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.boot import main


class BootPublicApiTest(unittest.TestCase):
    def test_main_is_public_entry(self):
        self.assertTrue(callable(main))
        self.assertIn("argv", inspect.signature(main).parameters)

    def test_composition_root_does_not_expose_setup(self):
        import ai_new.modules.agent_common.boot as boot
        self.assertFalse(hasattr(boot, "setup"))
        self.assertIn("main", boot.__all__ if hasattr(boot, "__all__") else dir(boot))


if __name__ == "__main__":
    unittest.main()
