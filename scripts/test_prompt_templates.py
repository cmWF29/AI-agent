#!/usr/bin/env python3
"""薄壳入口：提示词模板回归测试的实体在
``ai_new/modules/agent_test/private/test_prompt_templates.py``。

``scripts/run_tests.py`` 以 private 为测试目录，用
``python -m unittest test_prompt_templates`` 自动发现本用例；
本文件仅为在 ``scripts/`` 下直接运行 ``python scripts/test_prompt_templates.py``
提供入口，不含任何测试逻辑。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_DIR = ROOT / "ai_new" / "modules" / "agent_test" / "private"
sys.path.insert(0, str(PRIVATE_DIR))

if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromName("test_prompt_templates")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
