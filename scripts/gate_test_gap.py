# -*- coding: utf-8 -*-
"""反向检查：测试里断言了什么，题库里却没问。

做法（机器能做的部分）：
  1. 用 ast 扫 agent_test/private/test_*.py 的 assert 语句；
  2. 抽出被断言的“键名”（下标字符串、属性名）与比较方式；
  3. 与题库的 answer_key / ask 文本比对，落不到任何问题的键，就是题库缺口候选；
  4. 写 docs/test-gap.md（人/AI 再判哪些该成题）。

用法：python scripts/gate_test_gap.py [--top 40]
退出码恒为 0：这是体检报告，不是门禁。
"""
import argparse
import ast
import collections
import io
import os
import re

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(ROOT, 'ai_new', 'modules', 'agent_test', 'private')
BANK = os.path.join(ROOT, 'docs', 'demand-question-bank.yaml')
OUT = os.path.join(ROOT, 'docs', 'test-gap.md')

ALIAS = {
    'code': '码', 'status': '状态', 'content': '内容', 'messages': '消息', 'meta': '元数据',
    'effects': '副作用', 'stage': '阶段', 'reason': '原因', 'role': '角色', 'counts': '计数',
    'total': '总数', 'path': '路径', 'name': '名', 'text': '文本', 'time': '时间',
    'ts': '时间戳', 'kind': '种类', 'source': '来源', 'layer': '层', 'category': '分类',
    'enabled': '启用', 'input': '输入', 'output': '输出', 'error': '错误', 'retries': '重试',
    'attempts': '尝试', 'timeout': '超时', 'limit': '上限', 'size': '大小', 'bytes': '字节',
    'hash': '哈希', 'version': '版本', 'schema': '结构', 'tags': '标签', 'title': '标题',
    'desc': '描述', 'url': '地址', 'port': '端口', 'host': '主机', 'token': '令牌',
    'session': '会话', 'channel': '通道', 'ticket': '工单', 'demand': '需求', 'view': '视图',
    'form': '表单', 'param': '参数', 'default': '默认', 'required': '必填', 'next': '下一步',
    'missing': '缺失', 'diff': '差异', 'drift': '漂移', 'edges': '边', 'nodes': '节点',
    'groups': '分组', 'steps': '步骤', 'calls': '调用', 'given': '前置', 'expect': '预期',
}

STOP = {'ok', 'data', 'self', 'args', 'kwargs', 'payload', 'ctx', 'result', 'res',
        'err', 'error', 'items', 'out', 'in', 'id', 'name', 'value', 'text'}


def keys_in(node):
    """一条断言里被点名的数据键：x["k"] 与 x.get("k")，只认这两种，避免把方法名当键。"""
    got = []
    for n in ast.walk(node):
        if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant) \
                and isinstance(n.slice.value, str):
            got.append(n.slice.value)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                and n.func.attr in ('get', 'pop') and n.args \
                and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
            got.append(n.args[0].value)
    return got


def assertions_of(fn):
    """一条测试函数里的断言：bare assert + self.assertXxx(...)（本项目 99% 是后者）。"""
    out = []
    for node in ast.walk(fn):
        if isinstance(node, ast.Assert):
            out.append((node, 'assert', node.test))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and node.func.attr.startswith('assert'):
            out.append((node, node.func.attr, node))
    return out


def cmp_symbol(node):
    ops = []
    for n in ast.walk(node):
        if isinstance(n, ast.Compare):
            for op in n.ops:
                ops.append(type(op).__name__)
    return ops


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--top', type=int, default=40)
    args = ap.parse_args()

    bank = yaml.safe_load(io.open(BANK, encoding='utf-8').read())['questions']
    asked = set()
    for q in bank:
        if q.get('answer_key'):
            asked.add(str(q['answer_key']).lower())
        for tok in re.findall(r'[A-Za-z_]{3,}', '%s %s' % (q.get('ask', ''), q['id'])):
            asked.add(tok.lower())

    hit = collections.Counter()
    sample = {}
    n_tests = n_asserts = 0
    files = [f for f in sorted(os.listdir(TESTS)) if f.startswith('test_') and f.endswith('.py')]
    for f in files:
        src = io.open(os.path.join(TESTS, f), encoding='utf-8', errors='ignore').read()
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        lines = src.splitlines()
        for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                   if n.name.startswith('test_')]:
            n_tests += 1
            for node, kind, expr in assertions_of(fn):
                n_asserts += 1
                ops = cmp_symbol(expr) or [kind]
                for k in set(keys_in(expr)):
                    kk = k.lower()
                    if len(kk) < 3 or kk in STOP:
                        continue
                    hit[kk] += 1
                    if kk not in sample:
                        ln = getattr(node, 'lineno', 0)
                        snippet = lines[ln - 1].strip() if 0 < ln <= len(lines) else ''
                        sample[kk] = (f, fn.name, snippet[:90], ops)

    bank_text = ' '.join('%s %s %s' % (q.get('ask', ''), q.get('why', ''), q['id']) for q in bank)
    gap = [(k, c) for k, c in hit.most_common()
           if k not in asked and not (ALIAS.get(k) and ALIAS[k] in bank_text)]

    body = ['# 测试断言的题库缺口（机器初筛）', '',
            '由 `scripts/gate_test_gap.py` 生成。口径：测试里被断言、但题库里没有任何问题问到的键。',
            '机器只做聚类，**判定哪些该成题由 AI/人来做**，不自动入库。', '',
            '- 用例文件：%d 个；test 函数：%d 个；assert 语句：%d 条' % (len(files), n_tests, n_asserts),
            '- 被断言的键（去噪后）：%d 个；其中题库没有对应问题：%d 个' % (len(hit), len(gap)),
            '', '## 前 %d 个缺口候选' % min(args.top, len(gap)), '',
            '| 键 | 次数 | 样例 | 建议题号 |', '| --- | --- | --- | --- |']
    for k, c in gap[:args.top]:
        f, fn, snip, ops = sample[k]
        body.append('| `%s` | %d | %s :: %s `%s` | `Q.?%s` |'
                    % (k, c, f, fn, snip.replace('|', '\\|'), k))
    io.open(OUT, 'w', encoding='utf-8').write('\n'.join(body) + '\n')

    print('tests=%d asserts=%d keys=%d gap=%d  -> %s'
          % (n_tests, n_asserts, len(hit), len(gap), os.path.relpath(OUT, ROOT)))
    for k, c in gap[:12]:
        print('  %-28s %3d次  %s' % (k, c, sample[k][2][:60]))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
