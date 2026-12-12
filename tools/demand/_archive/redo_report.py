# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\redo_report.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：clarify_counts.py；重答报告为一次性产物，仅供追溯

# -*- coding: utf-8 -*-
"""12 条需求重答前后四类计数对比 + 仍判 unknown 的题目清单。

四类判定与门禁同口径：answered 无 gap 且非 unknown、partial 有 gap 且非 unknown、
unspecified 为 unknown（无 value 也归此类）、na 为 {na,by}。
用法：python E:\AI\redo_report.py
"""
import io
import json
import os
import sys

sys.path.insert(0, r'E:\AI\hive-ai\scripts')
import yaml  # noqa: E402
import gate_demand_qa as G  # noqa: E402

DEM = r'E:\AI\hive-ai\ai_new\modules\agent_common\demand_engine\data\demands'
SPEC = r'E:\AI\spec-out'
BAK = os.path.join(SPEC, '_clarify-before-redo')
OUT_MD = r'E:\AI\batches\redo-107.md'
IDS = ['click-machine', 'code-docs-group', 'code-docs-read', 'code-docs',
       'console-chrome', 'console-shell', 'cloud-audit-list', 'cloud-configure',
       'cloud-connection-test', 'cloud-probe-roundtrip', 'cloud-profile-delete',
       'cloud-profile-get']


def classifier(did):
    """用门禁自己的 classify_answer + partial_gap 判定，保证与 GATE 计数同口径。"""
    rec = yaml.safe_load(io.open(os.path.join(DEM, did + '.yaml'), encoding='utf-8')) or {}
    body = G.demand_body_text(rec)

    def cls(v):
        c, _why, _bare = G.classify_answer('', v, rec, body)
        if c == 'answered' and G.partial_gap(v) is not None:
            return 'partial'
        return c
    return cls


def counts(path, did):
    d = json.load(io.open(path, encoding='utf-8'))
    f = classifier(did)
    c = {'answered': 0, 'partial': 0, 'na': 0, 'unspecified': 0}
    for v in (d.get('answers') or {}).values():
        c[f(v)] += 1
    return c, d


def fields_of(entry):
    """从 derivation 里抽出「扫过哪些字段」：取每条开头的字段名（到全角括号为止）。"""
    der = entry.get('derivation') or []
    names = []
    for step in der:
        s = step if isinstance(step, str) else str(
            (step or {}).get('field') or (step or {}).get('summary') or '') if step else ''
        if not s:
            continue
        head = s.split(u'（')[0].split('(')[0].split(u'：')[0].strip()
        if head and len(head) <= 40:
            names.append(head)
    seen, out = set(), []
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return u'、'.join(out) if out else u'（derivation 未列字段）'


def main():
    lines = [u'# 107 条废答重答回执（四分类门禁口径）', u'',
             u'范围：B01/B02 共 12 条需求、107 道复核判 redo 的题，逐题派全新澄清 Agent 重推（读 yaml 正文 + 题单 + templates/clarify-agent.md，不看旧 clarify.json 与旧判词）。',
             u'yaml 一律未写回；只替换 clarify.json 中被判 redo 的题，其余 keep 题一字未动。', u'',
             u'## 1. 重答前后四类计数', u'',
             u'| id | 重答题数 | 重答前 a/p/na/u | 重答后 a/p/na/u | 闭合增量 |',
             u'|---|---|---|---|---|']
    totals = {'before': [0, 0, 0, 0], 'after': [0, 0, 0, 0], 'redo': 0}
    unknown_rows = []
    for did in IDS:
        cpath = os.path.join(SPEC, did + '.clarify.json')
        bpath = os.path.join(BAK, did + '.json')
        clsv = classifier(did)
        ca, d = counts(cpath, did)
        cb, _ = counts(bpath, did) if os.path.isfile(bpath) else (ca, None)
        redo_q = json.load(
            io.open(os.path.join(r'E:\AI\tmp-probe\redo', did + '.qids.json'),
                    encoding='utf-8'))['redo_qids']
        redo = len(redo_q)
        b = [cb['answered'], cb['partial'], cb['na'], cb['unspecified']]
        a = [ca['answered'], ca['partial'], ca['na'], ca['unspecified']]
        for i in range(4):
            totals['before'][i] += b[i]
            totals['after'][i] += a[i]
        totals['redo'] += redo
        delta = (a[0] - b[0])
        lines.append(u'| %s | %d | %d/%d/%d/%d | %d/%d/%d/%d | answered %+d |'
                     % (did, redo, b[0], b[1], b[2], b[3], a[0], a[1], a[2], a[3], delta))
        for qid in redo_q:
            v = (d.get('answers') or {}).get(qid) or {}
            c = clsv(v)
            if c in ('unspecified', 'partial'):
                unknown_rows.append((did, qid, c, fields_of(v),
                                     str(v.get('gap') or '').strip()))
    tb, ta = totals['before'], totals['after']
    lines.append(u'| **合计** | **%d** | **%d/%d/%d/%d** | **%d/%d/%d/%d** | answered %+d |'
                 % (totals['redo'], tb[0], tb[1], tb[2], tb[3],
                    ta[0], ta[1], ta[2], ta[3], ta[0] - tb[0]))
    lines += [u'', u'## 2. 仍未闭合的题（unknown + 带缺口 partial）', u'',
              u'共 %d 条：unknown %d 条、partial %d 条。' % (
                  len(unknown_rows),
                  sum(1 for r in unknown_rows if r[2] == 'unspecified'),
                  sum(1 for r in unknown_rows if r[2] == 'partial')),
              u'', u'| id | qid | 门禁判 | 已穷尽字段 | 仍缺什么 |', u'|---|---|---|---|---|']
    for did, qid, c, f, g in unknown_rows:
        lines.append(u'| %s | %s | %s | %s | %s |'
                     % (did, qid, u'unknown' if c == 'unspecified' else u'partial',
                        f, g.replace('|', '/')))
    with io.open(OUT_MD, 'w', encoding='utf-8') as f:
        f.write(u'\n'.join(lines) + u'\n')
    print(u'before %d/%d/%d/%d  after %d/%d/%d/%d  redo=%d  open=%d (unknown %d)'
          % (tb[0], tb[1], tb[2], tb[3], ta[0], ta[1], ta[2], ta[3], totals['redo'],
             len(unknown_rows), sum(1 for r in unknown_rows if r[2] == 'unspecified')))
    print('report: %s' % OUT_MD)


if __name__ == '__main__':
    main()
