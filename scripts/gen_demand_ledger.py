# -*- coding: utf-8 -*-
"""生成 docs/demand-answer-ledger.md：206 条需求逐条一行，作为"一个需求一个需求过关"的可审计台账。

列：需求ID / 模块 / do 步数 / 已答 / 真实断言数 / 状态 / 证据位置 / ghost / undeclared / 杀死变异数 / 变异点位置

口径：
- 已答 / 缺口：直接复用 gate_demand_qa.evaluate_demand（与门禁同一判定，避免两套逻辑）
- 真实断言数：verified_by 形如 test:/state:/quote: 的答案条数（expect:1 这类不计）
- ghost：该需求声明的 do 路由在行为面里不存在（来自 gate_spec_conformance 的 ghost 列表）
- undeclared：**模块口径**——该需求所属模块里"代码有、无任何需求声明"的行为实体数（全局口径见报告）
- 杀死变异数：docs/demand-mutants/results.json（gate_mutation_discrimination 产物），无则 0

用法：python scripts/gen_demand_ledger.py [--out docs/demand-answer-ledger.md]
"""
from __future__ import annotations

import argparse
import glob
import io
import json
import os
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import gate_demand_qa as qa  # noqa: E402

DEM = os.path.join(ROOT, 'ai_new/modules/agent_common/demand_engine/data/demands')
BANK = os.path.join(ROOT, 'docs/demand-question-bank.yaml')
MUT = os.path.join(ROOT, 'docs/demand-mutants/results.json')
PLAN = os.path.join(os.environ.get('TEMP', '/tmp'), 'hive-batch', 'plan.json')
OUT = os.path.join(ROOT, 'docs/demand-answer-ledger.md')


def load_bank():
    doc = yaml.safe_load(io.open(BANK, encoding='utf-8').read()) or {}
    return doc.get('questions') or doc.get('bank') or []


def module_of():
    """需求 → 模块（簇）：来自派发计划；缺计划时回退到 do 路由前缀。"""
    out = {}
    if os.path.isfile(PLAN):
        for host, ids in (json.load(io.open(PLAN, encoding='utf-8')) or {}).items():
            for did in ids:
                out[did] = host
    return out


def anomaly_counts():
    """ghost 列表与 undeclared（kind,name）列表：读 gate_spec_conformance 的基线。"""
    path = os.path.join(ROOT, 'scripts', 'spec-conformance-baseline.yaml')
    ghost, undecl = set(), []
    if os.path.isfile(path):
        doc = yaml.safe_load(io.open(path, encoding='utf-8').read()) or {}
        items = doc.get('items') or {}
        for key in ('ghost_route', 'ghost_claim'):
            for it in items.get(key) or []:
                ghost.add(str(it[1] if isinstance(it, list) else it))
        for it in items.get('undeclared') or []:
            if isinstance(it, list) and len(it) == 2:
                undecl.append((str(it[0]), str(it[1])))
    return ghost, undecl


def mutants():
    if not os.path.isfile(MUT):
        return {}
    try:
        return json.load(io.open(MUT, encoding='utf-8')) or {}
    except ValueError:
        return {}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=OUT)
    args = ap.parse_args(argv)
    bank = load_bank()
    mods = module_of()
    ghost, undecl = anomaly_counts()
    muts = mutants()
    # contested：锚点集中度（>10 答/锚点）命中即不承认 pass——见 docs/contest-log.md C-001
    contested = set()
    try:
        import gate_assertion_diversity as div
        for p in div.scan_concentration(DEM):
            contested.add(p.split('：')[0])
    except Exception:  # noqa: BLE001 —— 探针缺失不应让台账生成失败
        pass
    rows, stats = [], {'pass': 0, 'contested': 0, 'unimplemented': 0, 'blocked': 0}
    total_need = total_ans = total_real = 0
    # 路由前缀 → 哪些簇在用它：用来把 undeclared 归到模块（数据驱动，不手写映射表）
    prefix_host = {}
    for path in sorted(glob.glob(os.path.join(DEM, '*.yaml'))):
        did = os.path.basename(path)[:-5]
        rec = qa.load_record(path)
        if rec.get('enabled', True) is False:
            continue
        for r in qa.routes(rec.get('do')):
            prefix_host.setdefault(r.split('.')[0], set()).add(mods.get(did, '-'))

    def undeclared_for(host):
        if host in ('-', ''):
            return 0
        return sum(1 for _kind, name in undecl
                   if host in prefix_host.get(name.split('.')[0], set()))
    for path in sorted(glob.glob(os.path.join(DEM, '*.yaml'))):
        did = os.path.basename(path)[:-5]
        rec = qa.load_record(path)
        if rec.get('enabled', True) is False:
            continue
        ev = qa.evaluate_demand(rec, bank)
        answers = rec.get('answers') or {}
        real = [k for k, v in answers.items()
                if isinstance(v, dict) and str(v.get('verified_by') or '').split(':')[0]
                in ('test', 'state', 'quote')]
        gaps = len(ev['unspecified']) + len(ev['partial'])
        if gaps == 0 and real:
            status = 'contested' if did in contested else 'pass'
        elif not answers:
            status = 'unimplemented'
        else:
            status = 'blocked'
        stats[status] += 1
        total_need += len(ev['need'])
        total_ans += len(ev['answered'])
        total_real += len(real)
        do = rec.get('do') or []
        mod = mods.get(did) or ((qa.routes(rec.get('do')) or ['-'])[0].split('.')[0])
        g = 1 if did in ghost else 0
        und = undeclared_for(mod) if undecl else 0
        m = muts.get(did) or {}
        killed = int(m.get('killed') or 0)
        points = ','.join(m.get('points') or []) or '-'
        evidence = '-'
        if real:
            first = answers[real[0]]
            evidence = '%s（%d 条）' % (str(first.get('verified_by')), len(real))
        rows.append('| %s | %s | %d | %d/%d | %d | %s | %s | %d | %d | %d | %s |' % (
            did, mod, len(do), len(ev['answered']), len(ev['need']), len(real),
            status, evidence.replace('|', '\\|'), g, und, killed, points))

    head = [
        '# 需求答案台账（demand-answer-ledger）',
        '',
        '> 本文件由 `python scripts/gen_demand_ledger.py` 生成，**不要手改**。',
        '> 它回答一个问题：每条需求"到底答了什么、证据在哪、有没有被变异杀死"。',
        '',
        '## 汇总',
        '',
        '| 指标 | 值 |',
        '|---|---:|',
        '| 需求总数 | %d |' % len(rows),
        '| 状态 pass | %d |' % stats['pass'],
        '| 状态 contested（判据命中：锚点复用凑数，见 contest-log C-001） | %d |' % stats['contested'],
        '| 状态 unimplemented（整条未答） | %d |' % stats['unimplemented'],
        '| 状态 blocked（有部分答案但缺口/锚点未清） | %d |' % stats['blocked'],
        '| 题量 need / 已答 / 真实断言 | %d / %d / %d |' % (total_need, total_ans, total_real),
        '| 未闭合题量（unspecified+partial） | %d |' % (total_need - total_ans),
        '| ghost（需求声明、代码无实现） | %d |' % len(ghost),
        '| undeclared（代码有、无需求声明） | %d |' % len(undecl),
        '',
        '`pass` 的判据是"缺口=0 且至少一条真实锚点"，不是"跑通了"。',
        '`ghost` / `undeclared` 两列是双向差集闸的直接证据：前者是纸上的需求，后者是没人管的行为。',
        '`杀死变异数` 只有在 `docs/demand-mutants/<id>.yaml` 存在时才非 0——'
        '断言能杀死变异体，才算真的断言（见 gate_mutation_discrimination.py）。',
        '',
        '## 逐条',
        '',
        '| 需求ID | 模块 | do 步数 | 已答/题量 | 真实断言数 | 状态 | 证据位置 | ghost | undeclared | 杀死变异数 | 变异点位置 |',
        '|---|---|---:|---:|---:|---|---|---:|---:|---:|---|',
    ]
    io.open(args.out, 'w', encoding='utf-8', newline='\n').write('\n'.join(head + rows) + '\n')
    print('wrote %s rows=%d pass=%d unimplemented=%d blocked=%d need=%d answered=%d real=%d'
          % (args.out, len(rows), stats['pass'], stats['unimplemented'], stats['blocked'],
             total_need, total_ans, total_real))
    return 0


if __name__ == '__main__':
    sys.exit(main())