# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\redo_plan.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性重答派单，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""从 12 份 spec-out/<id>.clarify-review.json 提取 redo 题号，生成重答派单清单。

兼容两种形态：
  1) {"reviews": [{"qid":..., "decision":"redo"|"keep", ...}, ...]}
  2) {"reviews": {"Q.x": {"decision": "redo"}, ...}}   （map 形态）
只读 review 产物的 decision，不读旧 clarify.json，不改任何文件（除 tmp-probe/redo 清单）。
用法：python E:\AI\redo_plan.py
"""
import glob
import io
import json
import os

SPEC = r'E:\AI\spec-out'
OUT = r'E:\AI\tmp-probe\redo'
IDS = ['click-machine', 'code-docs-group', 'code-docs-read', 'code-docs',
       'console-chrome', 'console-shell', 'cloud-audit-list', 'cloud-configure',
       'cloud-connection-test', 'cloud-probe-roundtrip', 'cloud-profile-delete',
       'cloud-profile-get']


def _decision(r):
    for k in ('decision', 'keep', 'keep_or_redo', 'verdict'):
        v = r.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip().lower()
    return ''


def redo_qids(path):
    d = json.load(io.open(path, encoding='utf-8'))
    rv = d.get('reviews')
    qids = []
    if isinstance(rv, list):
        for r in rv:
            if isinstance(r, dict) and _decision(r) == 'redo':
                q = r.get('qid') or r.get('id')
                if q:
                    qids.append(q)
    elif isinstance(rv, dict):
        for q, r in rv.items():
            if isinstance(r, dict) and _decision(r) == 'redo':
                qids.append(q)
    elif isinstance(d.get('redo'), list):
        qids = [x for x in d['redo'] if isinstance(x, str)]
    return sorted(set(qids))


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    total = 0
    for did in IDS:
        p = os.path.join(SPEC, did + '.clarify-review.json')
        qids = redo_qids(p) if os.path.isfile(p) else []
        with io.open(os.path.join(OUT, did + '.qids.json'), 'w', encoding='utf-8') as f:
            json.dump({'demand': did, 'redo_qids': qids, 'count': len(qids)},
                      f, ensure_ascii=False, indent=2)
        total += len(qids)
        print('%-24s redo=%2d  %s' % (did, len(qids), ','.join(qids)))
    print('TOTAL redo=%d' % total)


if __name__ == '__main__':
    main()
