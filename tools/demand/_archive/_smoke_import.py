# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_smoke_import.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""导入冒烟：遍历 ai_new/modules 下全部包并 import，任一失败即报。"""

import importlib
import os
import sys
import traceback

ROOT = r"E:/AI/hive-ai"
sys.path.insert(0, ROOT)

bad = []
for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, "ai_new")):
    if "__pycache__" in dirpath:
        continue
    if "__init__.py" not in filenames:
        continue
    rel = os.path.relpath(dirpath, ROOT).replace(os.sep, ".")
    try:
        importlib.import_module(rel)
    except Exception:
        bad.append((rel, traceback.format_exc().strip().splitlines()[-1]))

print("imported packages:", "ok" if not bad else "FAIL")
for rel, err in bad:
    print("  ", rel, err)
