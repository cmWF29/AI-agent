# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\summary_gaps.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：clarify_counts.py 与 b_export_gaps.py

# -*- coding: utf-8 -*-
"""汇总 18 条需求的新答情况：逐条跑 --clarify，输出四类计数 + 缺口题号清单。

用法：python E:\\AI\\summary_gaps.py [<id> ...]
输出：E:\\AI\\batches\\req-clarify-matrix.md
"""
import io
import json
import os
import re
import subprocess
import sys

ROOT = r'E:\AI\hive-ai'
FRESH = r'E:\AI\spec-out\_fresh'
OUT = r'E:\AI\batches\req-clarify-matrix.md'
IDS = ['click-machine', 'cloud-audit-list', 'cloud-configure', 'cloud-connection-test',
       'cloud-probe-roundtrip', 'cloud-profile-delete', 'cloud-profile-get',
       'cloud-profile-list', 'cloud-profile-save', 'cloud-profile-switch',
       'cloud-project-status', 'cloud-provider-list', 'cloud-status', 'code-docs',
       'code-docs-group', 'code-docs-read', 'console-chrome', 'console-shell']
C = re.compile(r'answered=(\d+)\s+partial=(\d+)\s+na=(\d+)\s+unspecified=(\d+)')


def main(argv):
    ids = argv or IDS
    rows = []
    toc = {}
    for did in ids:
        fp = os.path.join(FRESH, did + '.clarify.json')
        if not os.path.isfile(fp):
            rows.append((did, '-', '-', '-', '-', 'NO-FRESH'))
            continue
        p = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'gate_demand_qa.py'),
                            '--clarify', '--only', did, '--clarify-dir', FRESH],
                           cwd=ROOT, capture_output=True, text=True, encoding='utf-8',
                           errors='replace')
        m = C.search(p.stdout or '')
        a, pa, n, u = m.groups() if m else ('?', '?', '?', '?')
        data = json.load(io.open(fp, encoding='utf-8'))
        gaps = data.get('gaps') or {}
        toc[did] = gaps
        rows.append((did, a, pa, n, u, 'PASS' if p.returncode == 0 else 'FAIL'))
    L = [u'# 18 条需求：按新正文重答后的四类计数', u'',
         u'口径：`gate_demand_qa.py --clarify --only <id> --clarify-dir E:\\AI\\spec-out\\_fresh`；',
         u'题集 = 该需求题单全集（漏答一题即算 unspecified），所以 gaps 会直接反映成 red。', u'',
         u'| id | answered | partial | na | unspecified | 判定 |', u'|---|---|---|---|---|---|']
    sa = sp = sn = su = 0
    for did, a, pa, n, u, v in rows:
        L.append(u'| %s | %s | %s | %s | %s | %s |' % (did, a, pa, n, u, v))
        for var, val in ((0, a), (1, pa), (2, n), (3, u)):
            try:
                iv = int(val)
            except Exception:
                continue
            if var == 0:
                sa += iv
            elif var == 1:
                sp += iv
            elif var == 2:
                sn += iv
            else:
                su += iv
    L.append(u'| **合计** | %d | %d | %d | %d | — |' % (sa, sp, sn, su))
    L += [u'', u'## 逐条缺口题号', u'']
    for did in ids:
        g = toc.get(did)
        if g is None:
            continue
        L.append(u'- **%s**（%d 项）：%s' % (did, len(g), u'、'.join(sorted(g))))
    io.open(OUT, 'w', encoding='utf-8').write(u'\n'.join(L) + u'\n')
    print(u'\n'.join(L[:26]))
    print('report: %s' % OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
