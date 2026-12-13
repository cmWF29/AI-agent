# -*- coding: utf-8 -*-
"""统一诊断契约：每条红都必须能让零上下文的执行者直接动手。

为什么：门禁红了但只给统计行或两个哈希，唯一可行的动作就是猜，或者改哈希骗过去。
所以每条红必须带六个字段，缺一即视为该闸未完成：

  rule           规则 ID + 一句话说明它在保护什么（因果，不是条文）
  where          file:line:col + 实体 ID（需求 ID / 步骤 ID / 路由名 / 字段名）
  expected/actual 结构化集合 diff（missing / unexpected / counts），禁止只有哈希或总数
  fix            最小修复动作（可执行命令或补丁片段）
  forbidden_fix  明确不许怎么修（改哈希、放宽判据、删断言、skip、只改签名文件）
  why            不修会导致什么后果

渲染两种形态，同一份内容：
  本地：人读的六段式
  CI  ：GitHub annotation（::error file=…,line=…,col=…,title=rule::message）

用法：
  from lib.diagnostics import Diagnostic, emit, set_diff, line_of
  emit(diags)                      # 本地；GITHUB_ACTIONS=true 时同时打 annotation
退出码由 emit 返回（有红 1，无红 0）。
"""
from __future__ import annotations

import io
import json
import os

FIELDS = ('rule', 'where', 'expected', 'actual', 'fix', 'forbidden_fix', 'why')


def line_of(path, needle, default=1):
    """把实体定位成行号：读文件找第一处逐字命中。找不到返回 default。"""
    try:
        text = io.open(path, encoding='utf-8', errors='ignore').read()
    except OSError:
        return default
    idx = text.find(needle)
    if idx < 0:
        return default
    return text.count('\n', 0, idx) + 1


def where(path, entity='', line=None, col=1, needle=None):
    if line is None:
        line = line_of(path, needle if needle is not None else entity, 1)
    rel = path.replace('\\', '/')
    return '%s:%s:%s %s' % (rel, line, col, entity)


def set_diff(expected, actual, label_expected='expected', label_actual='actual'):
    """结构化集合差：谁多了、谁少了、各多少。缺项永远带名字，不只给总数。"""
    exp, act = set(expected), set(actual)
    return {
        label_expected: sorted(exp),
        label_actual: sorted(act),
        'missing': sorted(exp - act),
        'unexpected': sorted(act - exp),
        'counts': {label_expected: len(exp), label_actual: len(act),
                   'missing': len(exp - act), 'unexpected': len(act - exp)},
    }


class Diagnostic:
    def __init__(self, rule, where, expected, actual, fix, forbidden_fix, why):
        self.rule = str(rule)
        self.where = str(where)
        self.expected = expected
        self.actual = actual
        self.fix = str(fix)
        self.forbidden_fix = str(forbidden_fix)
        self.why = str(why)

    def missing_fields(self):
        return [f for f in FIELDS if not getattr(self, f)]

    def _fmt(self, val):
        if isinstance(val, str):
            return val
        return json.dumps(val, ensure_ascii=False, sort_keys=True)

    def render(self):
        return [
            '✗ [%s] %s' % (self.rule.split(' ', 1)[0], self.rule),
            '  rule      : %s' % self.rule,
            '  where     : %s' % self.where,
            '  expected  : %s' % self._fmt(self.expected),
            '  actual    : %s' % self._fmt(self.actual),
            '  fix       : %s' % self.fix,
            '  forbidden : %s' % self.forbidden_fix,
            '  why       : %s' % self.why,
        ]

    def annotation(self):
        """GitHub annotation：本地与 CI 说的是同一句话。"""
        loc = self.where.split(' ', 1)[0]
        parts = loc.split(':')
        file = parts[0]
        line = parts[1] if len(parts) > 1 and parts[1].isdigit() else '1'
        col = parts[2] if len(parts) > 2 and parts[2].isdigit() else '1'
        title = self.rule.split(' ', 1)[0]
        msg = ('%s | expected=%s | actual=%s | fix: %s | forbidden: %s | why: %s'
               % (self.rule, self._fmt(self.expected), self._fmt(self.actual),
                  self.fix, self.forbidden_fix, self.why))
        msg = msg.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
        return '::error file=%s,line=%s,col=%s,title=%s::%s' % (file, line, col, title, msg)


def emit(diags, github=None, stream=None):
    """打印诊断（人读 + 可选 annotation），返回退出码。"""
    stream = stream or os.sys.stdout
    if github is None:
        github = os.environ.get('GITHUB_ACTIONS') == 'true' or '--github' in os.sys.argv
    for d in diags:
        for line in d.render():
            print(line, file=stream)
        if github:
            print(d.annotation(), file=stream)
        print('', file=stream)
    if diags:
        print('GATE FAIL：%d 条红。每条都带 rule/where/expected/actual/fix/forbidden/why；'
              '按 fix 改，别按 forbidden 改。' % len(diags), file=stream)
        return 1
    print('GATE PASS', file=stream)
    return 0


def assert_schema(diags):
    """自测用：返回缺字段的诊断，供 --selftest 断言"六字段齐全"。"""
    bad = []
    for d in diags:
        miss = d.missing_fields()
        if miss:
            bad.append((getattr(d, 'rule', '?'), miss))
    return bad