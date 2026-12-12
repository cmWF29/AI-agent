# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_test_audit3.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
import io
import os
import re
import ast

T = r'E:\AI\hive-ai\ai_new\modules\agent_test\private'
files = sorted(f for f in os.listdir(T) if f.endswith('.py'))
n_assert = n_str = n_cn = 0
for f in files:
    s = io.open(os.path.join(T, f), encoding='utf-8', errors='ignore').read()
    try:
        tree = ast.parse(s)
    except SyntaxError:
        continue
    for n in ast.walk(tree):
        if isinstance(n, ast.Assert):
            calls = [n]
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr.startswith('assert'):
            calls = [n]
        else:
            continue
        for c in calls:
            n_assert += 1
            args = c.test if isinstance(c, ast.Assert) else c
            for a in ast.walk(args):
                if isinstance(a, ast.Constant) and isinstance(a.value, str) and len(a.value) > 1:
                    n_str += 1
                    if re.search(r'[\u4e00-\u9fff]', a.value):
                        n_cn += 1
                        break
print('assertions=%d  带字符串字面量=%d (%.0f%%)  带中文文案=%d (%.0f%%)'
      % (n_assert, n_str, 100.0 * n_str / n_assert, n_cn, 100.0 * n_cn / n_assert))
