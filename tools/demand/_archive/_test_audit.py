# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_test_audit.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""调研 agent_test 的形态：规模、耦合方式、重复度。"""
import io
import os
import re
import collections
import ast

T = r'E:\AI\hive-ai\ai_new\modules\agent_test\private'
files = sorted(f for f in os.listdir(T) if f.endswith('.py'))
loc = {}
srcs = {}
for f in files:
    s = io.open(os.path.join(T, f), encoding='utf-8', errors='ignore').read()
    srcs[f] = s
    loc[f] = s.count('\n')

total = sum(loc.values())
print('files=%d  total_lines=%d' % (len(files), total))
print('top10 by lines:')
for f, n in sorted(loc.items(), key=lambda kv: -kv[1])[:10]:
    print('  %-40s %5d' % (f, n))

pat = collections.Counter()
for f, s in srcs.items():
    pat['imports_private'] += len(re.findall(r'from \.{1,2}private|private\.\w+|\.private import', s))
    pat['class_fake_ctx'] += len(re.findall(r'class \w*(Ctx|Context|Fake|Stub|Harness)', s))
    pat['setup_call'] += len(re.findall(r'\.setup\(', s))
    pat['mock'] += len(re.findall(r'unittest\.mock|Mock\(|patch\(', s))
    pat['sleep'] += len(re.findall(r'time\.sleep', s))
    pat['demand_id_literal'] += len(re.findall(r'["\'][a-z]+-[a-z-]+\.yaml["\']', s))
print('patterns:', dict(pat))

# 测试函数级统计
tests = []
for f, s in srcs.items():
    try:
        tree = ast.parse(s)
    except SyntaxError:
        continue
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_'):
            body = ast.get_source_segment(s, n) or ''
            tests.append((f, n.name, body.count('\n'), body.count('assert')))
print('test_funcs=%d  unique_names=%d' % (len(tests), len({t[1] for t in tests})))
dup = [k for k, c in collections.Counter(t[1] for t in tests).items() if c > 1]
print('duplicate test names: %d  e.g. %s' % (len(dup), dup[:6]))
short = [t for t in tests if t[2] <= 6]
print('funcs <=6 lines: %d (%.0f%%)' % (len(short), 100.0 * len(short) / max(1, len(tests))))
noassert = [t for t in tests if t[3] == 0]
print('funcs with 0 assert: %d' % len(noassert))
avg = sum(t[2] for t in tests) / max(1, len(tests))
print('avg func lines=%.1f' % avg)
