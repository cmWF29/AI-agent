# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_post_purge_check.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""删除后体检：语法、剩余用例、空类、空文件。"""
import ast
import io
import os
import py_compile

T = r'E:\AI\hive-ai\ai_new\modules\agent_test\private'
files = sorted(f for f in os.listdir(T) if f.endswith('.py'))
bad_syntax, empty_cls, no_tests, total_tests = [], [], [], 0
for f in files:
    p = os.path.join(T, f)
    try:
        py_compile.compile(p, doraise=True)
    except Exception as e:
        bad_syntax.append((f, str(e)[:80]))
        continue
    src = io.open(p, encoding='utf-8').read()
    tree = ast.parse(src)
    tests = [n for n in ast.walk(tree)
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_')]
    total_tests += len(tests)
    if f.startswith('test_') and not tests:
        no_tests.append(f)
    for n in ast.walk(tree):
        if isinstance(n, ast.ClassDef):
            if not [m for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]:
                empty_cls.append('%s::%s' % (f, n.name))

print('files=%d  remaining_tests=%d' % (len(files), total_tests))
print('syntax_bad=%d %s' % (len(bad_syntax), bad_syntax[:5]))
print('no_tests_files=%d %s' % (len(no_tests), no_tests[:8]))
print('empty_classes=%d %s' % (len(empty_cls), empty_cls[:12]))
