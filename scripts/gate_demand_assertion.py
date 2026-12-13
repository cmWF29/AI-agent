# -*- coding: utf-8 -*-
"""写法式预筛（L0 快速闸）：万能断言出现即红，带棘轮基线。

定位：这是**预筛**，不是主判据。主判据是 `gate_mutation_discrimination.py` 的区分力
（断言必须杀死变异体）。预筛只拦最明显的退化写法，让 L0 在毫秒级发现问题；
绕过它也不代表过关——绕过它只说明你要去面对变异判据。

判红形状（每条逐字说明命中原因）：
  verified_by: expect:1                 单锚整条需求，未落到一真一假的具体用例
  verified_by: expect:true / :200        万能断言
  verified_by: state:...::<空>           空 state
  verified_by: state:demands|docs/...    自指（锚到需求 yaml/文档 = 没有证据）
  value 只有 "200"/"ok"/"true" 且无字段/码  空结论
棘轮：scripts/demand-assertion-baseline.yaml 记每个需求的命中数与总数，只许降不许升；
新需求必须 0。`--strict` 要求全库 0（D 验收用这条，不看棘轮）。

自测：python scripts/gate_demand_assertion.py --selftest   # 反例必须红
"""
from __future__ import annotations

import argparse
import ast
import glob
import io
import os
import re
import shutil
import sys
import tempfile

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEM = os.path.join(ROOT, 'ai_new', 'modules', 'agent_common', 'demand_engine', 'data', 'demands')
BASE = os.path.join(ROOT, 'scripts', 'demand-assertion-baseline.yaml')
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from lib.diagnostics import Diagnostic, emit, where  # noqa: E402
EMPTY_ANSWERS = {'200', 'ok', 'true', 'yes', 'success'}
EXPLAIN = {
    'expect:1': '单锚 expect:1：只锚整条需求的第 1 组，未落到具体用例；改挂 test:/state:/quote:',
    'universal': '万能断言（expect:true / 状态码 200）：不证明任何状态，改挂具体字段/错误码',
    'empty-state': '空 state：符号为空等于没锚，补实现里的字段/错误码/路径模板',
    'self-anchor': '自指锚点：锚到 demands/*.yaml 或 docs/ 不构成证据，必须锚实现或测试',
    'meta-anchor': '元断言锚点：该用例只验"yaml 能被 gate 读/能闭合"，改实现不会红；'
                   '行为题必须锚到会因实现改动而失败的用例',
    'empty-value': '空结论：value 只有 200/ok/true，没有可核对的字段/码/状态',
}


def scan_demand(path):
    rec = yaml.safe_load(io.open(path, encoding='utf-8').read()) or {}
    if rec.get('enabled', True) is False:
        return []
    hits = []
    for qid, val in (rec.get('answers') or {}).items():
        if not isinstance(val, dict) or 'na' in val:
            continue
        vb = str(val.get('verified_by') or '').strip()
        low = vb.lower()
        if re.fullmatch(r'expect:\s*1', low):
            hits.append((qid, 'expect:1', vb))
            continue
        if low in ('expect:true', 'expect:200', 'status:200', 'http:200', 'expect:ok'):
            hits.append((qid, 'universal', vb))
            continue
        if low.startswith('state:'):
            body = vb.split(':', 1)[1]
            rel, _, sym = body.partition('::')
            if not sym.strip():
                hits.append((qid, 'empty-state', vb))
            elif 'demand_engine/data/demands' in rel or rel.startswith('docs/'):
                hits.append((qid, 'self-anchor', vb))
            continue
        raw = str(val.get('value') or '').strip().lower()
        if low.startswith('test:'):
            if _is_meta_test(vb):
                hits.append((qid, 'meta-anchor', vb))
            continue
        if raw in EMPTY_ANSWERS and not vb.startswith(('test:', 'quote:')):
            hits.append((qid, 'empty-value', str(val.get('value'))))
    return hits


META_CALLS = ('evaluate_demand(', 'demand_body_text(', 'resolve_anchor(', 'classify_answer(')


def _is_meta_test(anchor):
    """元断言识别：用例自己就是在验"yaml 能闭合/能被 gate 读"，不是验实现行为。

    判据：该 test 函数体里出现 gate_demand_qa 的判定入口、且没有调用任何 ai_new 实现符号。
    这种用例改实现不会红，把它当行为证据等于自指。
    """
    body = anchor.split(':', 1)[1]
    rel, _, func = body.partition('::')
    if not func:
        return False
    path = os.path.join(ROOT, 'ai_new', 'modules', 'agent_test', 'private', rel)
    if not os.path.isfile(path):
        return False
    try:
        src = io.open(path, encoding='utf-8').read()
        tree = ast.parse(src)
    except (OSError, SyntaxError):
        return False
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func:
            seg = ast.get_source_segment(src, node) or ''
            has_meta = any(c in seg for c in META_CALLS)
            has_impl = 'import agent_' in seg or 'agent_start' in seg or 'agent_common' in seg
            return has_meta and not has_impl
    return False


def scan(dem_dir):
    out, total = {}, 0
    for p in sorted(glob.glob(os.path.join(dem_dir, '*.yaml'))):
        did = os.path.basename(p)[:-5]
        hits = scan_demand(p)
        if hits:
            out[did] = hits
            total += len(hits)
    return out, total


def load_base(path=BASE):
    if not os.path.isfile(path):
        return None
    doc = yaml.safe_load(io.open(path, encoding='utf-8').read()) or {}
    return doc


def report(hits, base, strict):
    problems = []
    total = sum(len(v) for v in hits.values())

    def demand_diag(did, lst):
        kinds = sorted({k for _, k, _ in lst})
        return Diagnostic(
            'QA-01 万能断言：单锚 expect:1 / expect:true / 空 state / 自指锚点 不证明任何状态',
            where(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               'ai_new', 'modules', 'agent_common', 'demand_engine',
                               'data', 'demands', did + '.yaml'),
                  '%s %s %s' % (did, lst[0][0], lst[0][2]), needle=lst[0][0]),
            {'anchor_kind': ['test', 'state', 'quote'],
             'state_ref': '实现/测试文件 + 字段名/错误码/路径模板/幂等键',
             'sample_fix': 'verified_by: test:test_demand_closure_x.py::test_<step>'},
            {'hits': [{'qid': q, 'kind': k, 'anchor': a} for q, k, a in lst],
             'counts': {'hits': len(lst), 'kinds': kinds}},
            fix='逐题改锚点：行为类改 test:<用例文件>::<函数>（真断言该步）；'
                '状态类改 state:<实现相对路径>::<逐字存在的字段名/错误码/路径模板>；'
                '文案类改 quote:<路径>::<≥12 字逐字片段>',
            forbidden_fix='保留 expect:1 换个写法（expect:01 / expect:1.0）；把锚点指向需求 yaml 自身；'
                          '删题；放宽判据；只改 baseline 数字',
            why='这些答案看起来"有锚"，实际什么都没断言：需求改了它也不会红，'
                '等于把缺口伪装成已闭合')

    if strict:
        for did, lst in sorted(hits.items()):
            problems.append(demand_diag(did, lst))
        return problems, total
    if base is None:
        problems.append(Diagnostic(
            'QA-00 棘轮基线缺失：没有存量记录就无法判断是修复还是退化',
            'scripts/demand-assertion-baseline.yaml:1:1 baseline',
            {'baseline': '存在且 total/by_demand 与当前存量一致（只降不升）'},
            {'baseline': '不存在'},
            fix='python scripts/gate_demand_assertion.py --write-baseline 记录当前存量；'
                '若当前存量高于上一次，先解释为什么涨了',
            forbidden_fix='删掉基线文件让闸跳过；把 --strict 当默认绕开棘轮',
            why='没有基线时，任何"清零"都无法与"曾经更少"比较，退化会静默发生'))
        return problems, total
    prev = base.get('by_demand') or {}
    for did, lst in sorted(hits.items()):
        if did not in prev:
            d = demand_diag(did, lst)
            d.rule = 'QA-02 新需求带万能断言：新需求必须从第一条答案起就是具体锚点'
            problems.append(d)
        elif len(lst) > int(prev[did]):
            d = demand_diag(did, lst)
            d.rule = 'QA-03 万能断言回涨：棘轮只许降（%s → %d）' % (prev[did], len(lst))
            problems.append(d)
    if total > int(base.get('total') or 0):
        problems.append(Diagnostic(
            'QA-04 全库万能断言回涨：棘轮只许降',
            'scripts/demand-assertion-baseline.yaml:1:1 total',
            {'total': int(base.get('total') or 0)},
            {'total': total, 'delta': total - int(base.get('total') or 0)},
            fix='把新增的万能断言改成具体锚点（见 QA-01 的 fix），再 --write-baseline 下移基线',
            forbidden_fix='抬高 baseline 的 total；删掉某些需求的答案让它不计入',
            why='总量回涨说明有批量退化，单看某条需求看不出来'))
    return problems, total


def _selftest():
    tmp = tempfile.mkdtemp(prefix='hive-assert-selftest-')
    dem = os.path.join(tmp, 'demands')
    os.makedirs(dem)
    good = {'id': 'good', 'answers': {'Q.x': {'value': '写入 tickets/1/ticket.yaml 的 status',
                                             'verified_by': 'test:t.py::test_x'}}}
    bad = {'id': 'bad', 'answers': {
        'Q.a': {'value': '任意', 'verified_by': 'expect:1'},
        'Q.b': {'value': 'ok', 'verified_by': 'expect:true'},
        'Q.c': {'value': '写了', 'verified_by': 'state:ai_new/x.py::'},
        'Q.d': {'value': '200', 'verified_by': ''}}}
    for name, doc in (('good.yaml', good), ('bad.yaml', bad)):
        io.open(os.path.join(dem, name), 'w', encoding='utf-8', newline='\n').write(
            yaml.safe_dump(doc, allow_unicode=True))
    hits, total = scan(dem)
    ok = True
    if 'good' in hits:
        ok = False
        print('selftest-good FAIL：干净需求被判红 %s' % hits.get('good'))
    else:
        print('selftest-good PASS：干净需求不红')
    probs, _ = report(hits, None, strict=True)
    if total != 4 or not any('bad' in d.where for d in probs):
        ok = False
        print('selftest-bad FAIL：退化输入没被判红 total=%d probs=%s' % (total, probs))
    else:
        print('selftest-bad PASS：expect:1 / expect:true / 空 state / 空结论 全部命中并判红')
    shutil.rmtree(tmp, ignore_errors=True)
    print('selftest %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--dem-dir', default=DEM)
    ap.add_argument('--strict', action='store_true')
    ap.add_argument('--write-baseline', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    if not os.path.isdir(args.dem_dir):
        print('ERROR 需求目录不存在：%s' % args.dem_dir)
        return 2
    hits, total = scan(args.dem_dir)
    if args.write_baseline:
        doc = {'note': '万能断言的存量棘轮：只许降。改写/新增不许抬高；--strict 要求全库 0。',
               'total': total,
               'by_demand': {k: len(v) for k, v in sorted(hits.items())}}
        io.open(BASE, 'w', encoding='utf-8', newline='\n').write(
            yaml.safe_dump(doc, allow_unicode=True, sort_keys=False))
        print('wrote %s total=%d demands=%d' % (BASE, total, len(hits)))
        return 0
    problems, total = report(hits, load_base(), args.strict)
    for did, lst in sorted(hits.items())[:12]:
        kinds = sorted({k for _, k, _ in lst})
        print('HIT %-28s %d 处 %s  例:%s' % (did, len(lst), ','.join(kinds), lst[0][0]))
    print('')
    print('万能断言：demands=%d total=%d  %s' % (len(hits), total,
                                           'STRICT(要求0)' if args.strict else 'RATCHET'))
    return emit(problems)


if __name__ == '__main__':
    sys.exit(main())