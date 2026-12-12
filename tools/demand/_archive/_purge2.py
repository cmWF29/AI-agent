# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_purge2.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""删除私有专用用例（类感知版）：整类删、整函数删，最后删空文件。"""
import ast
import io
import json
import os
import py_compile

T = r'E:\AI\hive-ai\ai_new\modules\agent_test\private'
EXEMPT = {('test_run_pure', 'test_flow_repush_with_unknown_stage_goes_idle')}
rows = json.loads(io.open(r'E:\AI\_test_classify.json', encoding='utf-8').read())
dead = {(r['file'], r['func']) for r in rows if r['kind'] == 'private_only'} - EXEMPT

by_file = {}
for f, fn in dead:
    by_file.setdefault(f, set()).add(fn)

deleted_files, edited, removed = [], [], 0
for f, funcs in sorted(by_file.items()):
    path = os.path.join(T, f)
    src = io.open(path, encoding='utf-8').read()
    tree = ast.parse(src)
    lines = src.splitlines(True)
    spans = []
    for cls in [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
        defs = [m for m in cls.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
        others = [m for m in cls.body if not isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                  and not (isinstance(m, ast.Expr) and isinstance(m.value, ast.Constant))]
        if defs and not others and all(d.name in funcs for d in defs):
            spans.append((cls.lineno - 1, cls.end_lineno))
    if spans:
        for cls in [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
            if any(s[0] == cls.lineno - 1 for s in spans):
                for m in cls.body:
                    funcs.discard(m.name if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) else '')
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in funcs:
            spans.append((n.lineno - 1, n.end_lineno))
    for a, b in sorted(spans, reverse=True):
        while a - 1 >= 0 and (lines[a - 1].lstrip().startswith('@') or lines[a - 1].strip() == ''):
            a -= 1
        removed += b - a
        del lines[a:b]
    out = ''.join(lines).rstrip('\n') + '\n'
    if not any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_')
               for n in ast.walk(ast.parse(out))):
        os.remove(path)
        deleted_files.append(f)
    else:
        io.open(path, 'w', encoding='utf-8').write(out)
        edited.append(f)

print('删除函数 %d 个 / %d 行；整文件 %d，部分 %d' % (len(dead), removed, len(deleted_files), len(edited)))
