# -*- coding: utf-8 -*-
"""生成 docs/demand-answer-ledger.md：逐条需求一行，作为"一条一条过关"的可审计台账。

W5 改写（S05/S06）：旧台账把 `verified_by` 前缀命中直接加进"真实断言数"，等于
"引用成功 = 判据成立"。审计里同一条承诺被写成相反两种说法、两边都算 answered，
根子就在这一列。现在拆成互不替代的五列：

  引 用 总 数  ——answers 里带 verified_by 的条数（含复用同一锚点）
  唯 一 引 用  ——去重后的锚点数（同一锚点复 10 次仍是 1 条证据）
  已 核 验    ——锚点真的解析得到（quote 逐字命中 / test 函数存在 / state 符号存在）
  语 义 成 立  ——带独立岗位回执且四项齐全（tools/demand/semantic_verdict）
  待 裁 决    ——结构有锚点但语义没人裁，或锚点可定位却不在本条作用域

状态词严格区分：
  unimplemented    整条没答
  blocked          还有欠答（pairing 口径，退休题不计）
  structural-pass  欠答=0 且至少一条已核验锚点，但语义未裁 → 不许叫 pass
  pass             语义成立 >0 且 待裁=0
  contested        存在独立驳回

用法：python scripts/gen_demand_ledger.py [--out PATH] [--json PATH]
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
sys.path.insert(0, os.path.join(ROOT, 'tools', 'demand'))
import gate_demand_qa as qa  # noqa: E402
import pairing  # noqa: E402
import semantic_verdict as sv  # noqa: E402

DEM = os.path.join(ROOT, 'ai_new/modules/agent_common/demand_engine/data/demands')
BANK = os.path.join(ROOT, 'docs/demand-question-bank.yaml')
MUT = os.path.join(ROOT, 'docs/demand-mutants/results.json')
PLAN = os.path.join(os.environ.get('TEMP', '/tmp'), 'hive-batch', 'plan.json')
OUT = os.path.join(ROOT, 'docs/demand-answer-ledger.md')

HEAD = ('| 需求ID | 模块 | do 步数 | 题量 | 欠答 | 豁免 | 引用总数 | 唯一引用 | 已核验 | '
        '语义成立 | 待裁决 | 状态 | ghost | undeclared | 杀死变异数 | 变异点 |')
RULE = ('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|')


def load_bank():
    doc = yaml.safe_load(io.open(BANK, encoding='utf-8').read()) or {}
    return doc.get('questions') or doc.get('bank') or []


def module_of():
    out = {}
    if os.path.isfile(PLAN):
        for host, ids in (json.load(io.open(PLAN, encoding='utf-8')) or {}).items():
            for did in ids:
                out[did] = host
    return out


def anomaly_counts():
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


def answer_counts(rec, bank, reviews=None, authority=None, ev=None, decisions=None):
    """Only applicable questions count. A located quote has no adjudication authority."""
    ev = ev or qa.evaluate_demand(rec, bank)
    answers = rec.get('answers') or {}
    by_id = {q['id']: q for q in bank}
    anchors, verified, detail = [], set(), {}
    if decisions is None:
        decisions = sv.load_decisions(ROOT)
    for qid in ev['need']:
        ans = answers.get(qid)
        if isinstance(ans, dict):
            anchor = str(ans.get('verified_by') or '').strip()
            if anchor:
                anchors.append(anchor)
                if qa.resolve_anchor(anchor, rec, ans.get('evidence')) is None:
                    verified.add(anchor)
        if qid in ev['na']:
            review = sv.verdict(ans, (reviews or {}).get(qid), rec, ROOT, decisions,
                                question=by_id[qid], authority=authority)
            result = {'state': 'exempt', 'by': ans['by'], 'review': review}
        elif qid not in ev['answered']:
            state = 'partial' if any(i['qid'] == qid for i in ev['partial']) else 'unspecified'
            result = {'state': state}
        else:
            receipt = (reviews or {}).get(qid)
            result = sv.verdict(ans, receipt, rec, ROOT, decisions, question=by_id[qid],
                                authority=authority)
            if receipt:
                result['receipt_sha'] = sv.proof.digest(receipt)
        detail[qid] = result
    counts = sv.summarize(detail.values())
    return {'total': len(anchors), 'unique': sorted(set(anchors)), 'verified': len(verified),
            'exemption': counts['exempt'],
            'approved_exemptions': sum(r.get('review', {}).get('state') == 'semantic-pass'
                                       for r in detail.values()), 'semantic': counts['semantic-pass'],
            'pending': counts['pending-adjudication'], 'rejected': counts['rejected'],
            'partial': len(ev['partial']), 'unspecified': len(ev['unspecified']), 'questions': detail}


def complete(counts, need):
    return (counts['semantic'] > 0 and counts['semantic'] + counts['approved_exemptions'] == need
            and not any(counts[k] for k in ('pending', 'rejected', 'partial', 'unspecified')))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=OUT)
    ap.add_argument('--json', default=None)
    ap.add_argument('--reviews', help='独立回执 JSON，按需求和题号索引')
    ap.add_argument('--authority', help='独立渠道取得的调度岗 Ed25519 公钥文件，base64')
    args = ap.parse_args(argv)
    if bool(args.reviews) != bool(args.authority):
        ap.error('回执和外部信任公钥须同时提供')
    authority = io.open(args.authority, encoding='utf8').read().strip() if args.authority else None
    reviews = json.load(io.open(args.reviews, encoding='utf8')) if args.reviews else {}
    decisions = sv.load_decisions(ROOT)
    bank = load_bank()
    mods = module_of()
    ghost, undecl = anomaly_counts()
    muts = mutants()
    contested = set()
    try:
        import gate_assertion_diversity as div
        for p in div.scan_concentration(DEM):
            contested.add(p.split('：')[0])
    except Exception:  # noqa: BLE001 —— 探针缺失不应让台账生成失败
        pass
    rows = []
    stats = {'pass': 0, 'structural-pass': 0, 'contested': 0, 'unimplemented': 0,
             'blocked': 0}
    total = {'need': 0, 'answered': 0, 'total': 0, 'unique': 0, 'verified': 0,
             'exemption': 0, 'approved_exemptions': 0, 'semantic': 0, 'pending': 0, 'rejected': 0,
             'partial': 0, 'unspecified': 0}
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

    detail = []
    for path in sorted(glob.glob(os.path.join(DEM, '*.yaml'))):
        did = os.path.basename(path)[:-5]
        rec = qa.load_record(path)
        if rec.get('enabled', True) is False:
            continue
        ev = qa.evaluate_demand(rec, bank)
        counts = answer_counts(rec, bank, reviews.get(did), authority, ev, decisions)
        # 欠答 = 未答 + 半答 + 裸答；na（声明不适用）单列豁免，不算欠答
        missing = len(ev['unspecified']) + len(ev['partial'])
        if not rec.get('answers'):
            status = 'unimplemented'
        elif missing > 0:
            status = 'blocked'
        elif complete(counts, len(ev['need'])):
            status = 'pass'
        else:
            status = 'structural-pass'
        if counts['rejected'] and not missing:
            status = 'contested'
        stats[status] += 1
        total['need'] += len(ev['need'])
        total['answered'] += len(ev['answered'])
        for key in ('total', 'unique', 'verified', 'exemption', 'semantic', 'pending',
                    'rejected', 'partial', 'unspecified', 'approved_exemptions'):
            total[key] += counts[key] if key != 'unique' else len(counts['unique'])
        mod = mods.get(did) or ((qa.routes(rec.get('do')) or ['-'])[0].split('.')[0])
        m = muts.get(did) or {}
        first = counts['unique'][0] if counts['unique'] else '-'
        rows.append('| %s | %s | %d | %d | %d | %d | %d | %d | %d | %d | %d | %s | %d | %d '
                    '| %d | %s |' % (
                        did, mod, len(rec.get('do') or []), len(ev['need']), missing,
                        counts['exemption'], counts['total'], len(counts['unique']),
                        counts['verified'], counts['semantic'], counts['pending'], status,
                        1 if did in ghost else 0,
                        undeclared_for(mod) if undecl else 0,
                        int(m.get('killed') or 0),
                        ','.join(m.get('points') or []) or '-'))
        detail.append({'demand': did, 'status': status, 'need': len(ev['need']),
                       'missing': missing, 'concentrated': did in contested, 'first_anchor': first, 'counts': counts})
    head = [
        '# 需求答案台账（demand-answer-ledger）',
        '',
        '> 本文件由 `python scripts/gen_demand_ledger.py` 生成，**不要手改**。',
        '> 它回答一个问题：每条需求"到底答了什么、证据在哪、能不能被独立裁决"。',
        '',
        '## 汇总',
        '',
        '| 指标 | 值 |',
        '|---|---:|',
        '| 需求总数 | %d |' % len(rows),
        '| 状态 pass（语义成立 >0 且无待裁） | %d |' % stats['pass'],
        '| 状态 structural-pass（结构合规、语义未裁，**不算 pass**） | %d |'
        % stats['structural-pass'],
        '| 状态 contested（存在独立驳回） | %d |' % stats['contested'],
        '| 状态 unimplemented（整条未答） | %d |' % stats['unimplemented'],
        '| 状态 blocked（仍有欠答） | %d |' % stats['blocked'],
        '| 题量 / 已答 | %d / %d |' % (total['need'], total['answered']),
        '| 部分 / 未指定 / 独立确认豁免 | %d / %d / %d |'
        % (total['partial'], total['unspecified'], total['approved_exemptions']),
        '| 引用总数 / 唯一引用 / 已核验 | %d / %d / %d |'
        % (total['total'], total['unique'], total['verified']),
        '| 豁免（na）/ 语义成立 / 待裁决 / 驳回 | %d / %d / %d / %d |'
        % (total['exemption'], total['semantic'], total['pending'], total['rejected']),
        '| ghost（需求声明、代码无实现） | %d |' % len(ghost),
        '| undeclared（代码有、无需求声明） | %d |' % len(undecl),
        '',
        '**口径**：',
        '- 欠答来自 `tools/demand/pairing.py`，与门禁、队列同一计算；退休题不计欠答。',
        '- 已核验只说明"锚点解析得到"，不说明判据忠于承诺；语义成立要独立岗位回执'
        '（`tools/demand/semantic_verdict.py`），缺回执一律进"待裁决"。',
        '- 唯一引用按每项需求去重后求和。集中复用仅作抽查线索。结构豁免单列，',
        '  不计通过。',
        '- `ghost` / `undeclared` 是双向差集闸的证据列；杀死变异数只有清单存在时才非 0。',
        '',
        '## 逐条',
        '',
        HEAD,
        RULE,
    ]
    io.open(args.out, 'w', encoding='utf-8', newline='\n').write('\n'.join(head + rows) + '\n')
    print('wrote %s rows=%d pass=%d structural-pass=%d blocked=%d unimplemented=%d '
          'refs=%d unique=%d verified=%d semantic=%d pending=%d'
          % (args.out, len(rows), stats['pass'], stats['structural-pass'], stats['blocked'],
             stats['unimplemented'], total['total'], total['unique'], total['verified'],
             total['semantic'], total['pending']))
    if args.json:
        io.open(args.json, 'w', encoding='utf-8', newline='\n').write(json.dumps(
            {'summary': stats, 'totals': total, 'rows': detail}, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
