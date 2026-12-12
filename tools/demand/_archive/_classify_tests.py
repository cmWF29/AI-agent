# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_classify_tests.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""分类测试函数：只打私有函数 / 走公共 API。并统计可删规模。

判定（保守）：
  私有调用点 = 引用 `.private`、`private.` 模块，或调用以下划线开头的模块级函数/属性
  公共调用点 = ctx.api.call( / api.call( / .setup( / route 名（含 .）的字符串
  一个函数若「有私有调用点 且 无公共调用点」→ private_only
  两者都有 → mixed（先不动）
  都没有 → neutral（多半是架构不变量，保留）
"""
import io
import json
import os
import re
import ast

T = r'E:\AI\hive-ai\ai_new\modules\agent_test\private'
files = sorted(f for f in os.listdir(T) if f.startswith('test_') and f.endswith('.py'))

PRIV_MOD = re.compile(r'(?:from\s+\.{1,3}private|import\s+\.*private|\bprivate\.)')
PRIV_CALL = re.compile(r'\b_?[a-z][a-z0-9_]*\._{0,2}[a-z][a-z0-9_]*\(')
PUB = re.compile(r'\.api\.call\(|api\.call\(|\.setup\(|ctx\.api\.|register\(')

rows = []
for f in files:
    s = io.open(os.path.join(T, f), encoding='utf-8', errors='ignore').read()
    lines = s.splitlines(True)
    try:
        tree = ast.parse(s)
    except SyntaxError:
        continue
    # 文件级是否 import private
    file_priv_import = bool(PRIV_MOD.search(s))
    for n in ast.walk(tree):
        if not (isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_')):
            continue
        body = ast.get_source_segment(s, n) or ''
        priv = bool(PRIV_MOD.search(body))
        # 通过 import 的符号直调（from ..private._x import _foo 后直接 _foo()）
        if not priv:
            priv = bool(re.search(r'\b_[a-z][a-z0-9_]*\(', body)) and file_priv_import
        pub = bool(PUB.search(body))
        kind = 'private_only' if (priv and not pub) else ('mixed' if (priv and pub) else 'neutral')
        rows.append({'file': f, 'func': n.name, 'kind': kind,
                     'start': n.lineno, 'end': getattr(n, 'end_lineno', n.lineno),
                     'lines': getattr(n, 'end_lineno', n.lineno) - n.lineno + 1})

import collections
c = collections.Counter(r['kind'] for r in rows)
print('funcs=%d  %s' % (len(rows), dict(c)))
print('可删行数=%d' % sum(r['lines'] for r in rows if r['kind'] == 'private_only'))

by_file = collections.Counter(r['file'] for r in rows if r['kind'] == 'private_only')
all_funcs = collections.Counter(r['file'] for r in rows)
whole = [f for f in by_file if by_file[f] == all_funcs[f]]
part = [f for f in by_file if by_file[f] < all_funcs[f]]
print('整文件可删=%d  部分可删=%d' % (len(whole), len(part)))
print('整文件删除清单（前 15）：', whole[:15])

io.open(r'E:\AI\_test_classify.json', 'w', encoding='utf-8').write(
    json.dumps(rows, ensure_ascii=False))
