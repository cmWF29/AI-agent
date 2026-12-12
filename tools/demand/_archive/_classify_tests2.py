# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_classify_tests2.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""按 import 真实来源分类测试函数（private 别名调用才算打私有）。"""
import ast
import collections
import io
import json
import os

T = r'E:\AI\hive-ai\ai_new\modules\agent_test\private'
files = sorted(f for f in os.listdir(T) if f.startswith('test_') and f.endswith('.py'))
PUB = ('api.call', 'ctx.api', '.setup(', 'register(')

rows = []
for f in files:
    s = io.open(os.path.join(T, f), encoding='utf-8', errors='ignore').read()
    try:
        tree = ast.parse(s)
    except SyntaxError:
        continue
    priv_alias, priv_names = set(), set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            mod = n.module or ''
            src = mod + '.' + '.' * n.level
            is_priv = '.private' in ('.' * n.level + mod) or mod.endswith('.private') or 'private' in mod.split('.')
            for a in n.names:
                if is_priv:
                    priv_alias.add(a.asname or a.name)
                    priv_names.add(a.name)
        elif isinstance(n, ast.Import):
            for a in n.names:
                if '.private' in a.name:
                    priv_alias.add(a.asname or a.name.split('.')[0])
    for n in ast.walk(tree):
        if not (isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_')):
            continue
        body = ast.get_source_segment(s, n) or ''
        priv = pub = False
        for m in ast.walk(n):
            if isinstance(m, ast.Call):
                fn = m.func
                if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in priv_alias:
                    priv = True
                if isinstance(fn, ast.Name) and fn.id in priv_names:
                    priv = True
                if isinstance(fn, ast.Attribute) and fn.attr in ('call', 'setup', 'register'):
                    pub = True
                if isinstance(fn, ast.Attribute) and fn.attr == 'call' and isinstance(fn.value, ast.Attribute):
                    pub = True
            if isinstance(m, ast.Attribute) and m.attr in ('api',) and isinstance(m.value, ast.Name) and m.value.id == 'ctx':
                pub = True
        kind = 'private_only' if (priv and not pub) else ('mixed' if (priv and pub) else 'neutral')
        rows.append({'file': f, 'func': n.name, 'kind': kind, 'start': n.lineno,
                     'end': getattr(n, 'end_lineno', n.lineno),
                     'lines': getattr(n, 'end_lineno', n.lineno) - n.lineno + 1})

c = collections.Counter(r['kind'] for r in rows)
print('funcs=%d %s' % (len(rows), dict(c)))
print('private_only 行数=%d' % sum(r['lines'] for r in rows if r['kind'] == 'private_only'))
by_file = collections.Counter(r['file'] for r in rows if r['kind'] == 'private_only')
allf = collections.Counter(r['file'] for r in rows)
whole = sorted(f for f in by_file if by_file[f] == allf[f])
part = sorted((f, by_file[f], allf[f]) for f in by_file if by_file[f] < allf[f])
print('整文件可删=%d: %s' % (len(whole), whole[:8]))
print('部分可删=%d: %s' % (len(part), part[:8]))
io.open(r'E:\AI\_test_classify.json', 'w', encoding='utf-8').write(json.dumps(rows, ensure_ascii=False))
