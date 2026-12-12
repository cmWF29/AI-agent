# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_purge_private_tests.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""删除"只打私有函数"的用例；被 checks.yaml 点名的除外。

产物：
  - 直接改写测试文件（可回滚：git checkout -- ai_new/modules/agent_test/private）
  - docs/test-private-removal.md 记录删了什么、为什么、多少行
"""
import ast
import io
import json
import os

T = r'E:\AI\hive-ai\ai_new\modules\agent_test\private'
MANIFEST = r'E:\AI\hive-ai\docs\test-private-removal.md'
EXEMPT = {('test_run_pure', 'test_flow_repush_with_unknown_stage_goes_idle')}

rows = json.loads(io.open(r'E:\AI\_test_classify.json', encoding='utf-8').read())
dead = [r for r in rows if r['kind'] == 'private_only' and (r['file'][:-3], r['func']) not in EXEMPT]
by_file = {}
for r in dead:
    by_file.setdefault(r['file'], []).append(r)

removed_files, edited, removed_lines = [], [], 0
for f, items in sorted(by_file.items()):
    path = os.path.join(T, f)
    src = io.open(path, encoding='utf-8').read()
    lines = src.splitlines(True)
    for r in sorted(items, key=lambda x: -x['start']):
        a, b = r['start'] - 1, r['end']
        # 连带上方的装饰器与空行
        while a - 1 >= 0 and (lines[a - 1].lstrip().startswith('@') or lines[a - 1].strip() == ''):
            a -= 1
        removed_lines += b - a
        del lines[a:b]
    out = ''.join(lines)
    # 清掉空类壳
    try:
        tree = ast.parse(out)
    except SyntaxError:
        io.open(path, 'w', encoding='utf-8').write(out)
        edited.append((f, len(items), 'syntax-warn'))
        continue
    if not any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_')
               for n in ast.walk(tree)):
        os.remove(path)
        removed_files.append((f, len(items)))
        continue
    io.open(path, 'w', encoding='utf-8').write(out)
    edited.append((f, len(items), ''))

body = ['# 私有函数测试清理记录', '',
        '由 `E:\\AI\\_classify_tests2.py` + 本脚本生成。口径：**只测公共 API**（模块 `__init__.py` 注册的路由与公开函数）；',
        '直接调用 `private/**` 里函数的用例一律删除，因为私有函数只被模块 API 内部调用，',
        '入口处的公共 API 测试已经把数据筛过一遍，再对内部做点对点测试只是把实现细节冻住。', '',
        '- 删除用例函数：%d 个；删除行数：%d 行' % (len(dead), removed_lines),
        '- 整文件删除：%d 个；部分删除：%d 个文件' % (len(removed_files), len(edited)),
        '- 例外（被 checks.yaml 点名，保留）：%s' % (', '.join('%s::%s' % e for e in EXEMPT)), '',
        '## 整文件删除', '']
body += ['- `%s`（%d 个用例）' % (f, n) for f, n in removed_files]
body += ['', '## 部分删除', '']
body += ['- `%s`：删 %d 个%s' % (f, n, ('（%s）' % w if w else '')) for f, n, w in edited]
io.open(MANIFEST, 'w', encoding='utf-8').write('\n'.join(body) + '\n')

print('删除函数 %d 个 / %d 行；整文件 %d，部分 %d' % (len(dead), removed_lines, len(removed_files), len(edited)))
print('清单：docs/test-private-removal.md')
