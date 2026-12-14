#!/usr/bin/env python3
"""Run the prompt template regressions defined in ai_new/modules/agent_test/private/test_prompt_templates.py.

scripts/run_tests.py uses private as its test directory.
It discovers the suite with python -m unittest test_prompt_templates.
This wrapper contains no test logic.
It supports running the suite directly with
python scripts/test_prompt_templates.py.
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
