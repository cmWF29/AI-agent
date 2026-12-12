# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_test_audit2.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""量化"业务字面量耦合"与装配重复。"""
import io
import os
import re
import collections
import ast

T = r'E:\AI\hive-ai\ai_new\modules\agent_test\private'
files = sorted(f for f in os.listdir(T) if f.endswith('.py'))
loc = {}
for f in files:
    s = io.open(os.path.join(T, f), encoding='utf-8', errors='ignore').read()
    loc[f] = s.count('\n')

cn_assert = 0
samples = []
str_asserts = 0
total_asserts = 0
fakes = collections.Counter()
for f in files:
    s = io.open(os.path.join(T, f), encoding='utf-8', errors='ignore').read()
    try:
        tree = ast.parse(s)
    except SyntaxError:
        continue
    lines = s.splitlines()
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr.startswith('assert')):
            total_asserts += 1
            continue
        total_asserts += 1
        for a in n.args:
            if isinstance(a, ast.Constant) and isinstance(a.value, str):
                str_asserts += 1
                if re.search(r'[\u4e00-\u9fff]', a.value):
                    cn_assert += 1
                    if len(samples) < 8:
                        ln = n.lineno
                        samples.append('%s:%d %s' % (f, ln, lines[ln - 1].strip()[:100]))
                break
    for m in re.findall(r'class (\w*(?:Ctx|Fake|Stub|Harness)\w*)', s):
        fakes[m] += 1

print('asserts=%d  with str literal=%d (%.0f%%)  with Chinese literal=%d'
      % (total_asserts, str_asserts, 100.0 * str_asserts / max(1, total_asserts), cn_assert))
print('fake/stub classes: %d 个不同名字, 合计定义 %d 次' % (len(fakes), sum(fakes.values())))
for k, v in fakes.most_common(8):
    print('  %-28s %d' % (k, v))
print('--- 中文断言样例')
for s in samples:
    print(' ', s)

# 文件域混杂：test_core 覆盖多少 route 前缀
core = io.open(os.path.join(T, 'test_core.py'), encoding='utf-8', errors='ignore').read()
pref = collections.Counter(re.findall(r'"([a-z_]+)\.[a-z_]+"', core))
print('test_core.py 里出现的模块前缀 top:', pref.most_common(10))
print('test_core.py 定义的 test 数:', len(re.findall(r'def test_', core)))
