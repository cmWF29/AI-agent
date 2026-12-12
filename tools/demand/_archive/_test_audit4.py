# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_test_audit4.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
import io
import os
import re
import collections
import ast

T = r'E:\AI\hive-ai\ai_new\modules\agent_test\private'
files = sorted(f for f in os.listdir(T) if f.endswith('.py'))
names = collections.Counter()
where = collections.defaultdict(list)
loc = {}
for f in files:
    s = io.open(os.path.join(T, f), encoding='utf-8', errors='ignore').read()
    loc[f] = s.count('\n')
    try:
        tree = ast.parse(s)
    except SyntaxError:
        continue
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_'):
            names[n.name] += 1
            where[n.name].append(f)
print('重名用例：')
for k, c in names.most_common(10):
    if c > 1:
        print('  %-42s x%d  %s' % (k, c, ', '.join(sorted(set(where[k]))[:3])))
print('')
print('按行数分档：')
buckets = collections.Counter()
for f, n in loc.items():
    buckets['>1000' if n > 1000 else '600-1000' if n > 600 else '300-600' if n > 300 else '<=300'] += 1
print(' ', dict(buckets))
print('  合计 %d 文件 / %d 行' % (len(loc), sum(loc.values())))
