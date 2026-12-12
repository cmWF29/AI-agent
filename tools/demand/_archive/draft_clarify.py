# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\draft_clarify.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：validate_req_draft.py / write_back_req.py

# -*- coding: utf-8 -*-
"""草案的四类计数对比：主文件（补写前）× 草案（补写后），逐条跑 --clarify。

做法：把 batches/req-draft/<id>.yaml 复制进 batches/req-draft-live/ 当 --dem-dir，
用 gate_demand_qa.py --clarify --only <id> --dem-dir 读草案；主文件计数取基线 CSV。

用法：python E:\\AI\\draft_clarify.py [<id> ...]
输出：E:\\AI\\batches\\req-draft-counts.md
"""
import csv
import io
import os
import re
import shutil
import subprocess
import sys

AI = r'E:\AI'
REPO = os.path.join(AI, 'hive-ai')
DRAFT = os.path.join(AI, 'batches', 'req-draft')
LIVE = os.path.join(AI, 'batches', 'req-draft-live')
BASE_CSV = os.path.join(AI, 'batches', 'gate-runs', '_all204-clarify-after.csv')
OUT = os.path.join(AI, 'batches', 'req-draft-counts.md')
COUNT = re.compile(r'answered=(\d+)\s+partial=(\d+)\s+na=(\d+)\s+unspecified=(\d+)')


def baseline():
    rows = {}
    for r in csv.DictReader(io.open(BASE_CSV, encoding='utf-8-sig')):
        rows[r['id']] = (r['answered'], r['partial'], r['na'], r['unspecified'])
    return rows


def run_gate(did):
    dem = LIVE
    cmd = [sys.executable, os.path.join(REPO, 'scripts', 'gate_demand_qa.py'),
           '--clarify', '--only', did, '--dem-dir', dem]
    p = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, encoding='utf-8',
                       errors='replace')
    out = (p.stdout or '') + (p.stderr or '')
    m = COUNT.search(out)
    counts = tuple(m.groups()) if m else ('?', '?', '?', '?')
    verdict = 'PASS' if p.returncode == 0 else 'FAIL'
    return counts, verdict, p.returncode


def main(argv):
    ids = argv or sorted(os.path.splitext(n)[0] for n in os.listdir(DRAFT)
                         if n.endswith('.yaml'))
    base = baseline()
    os.makedirs(LIVE, exist_ok=True)
    rows = []
    for did in ids:
        src = os.path.join(DRAFT, did + '.yaml')
        if not os.path.isfile(src):
            rows.append((did, 'NO-DRAFT', '-', '-', '-'))
            continue
        shutil.copy2(src, os.path.join(LIVE, did + '.yaml'))
        counts, verdict, code = run_gate(did)
        b = base.get(did, ('?',) * 4)
        rows.append((did, '%s/%s/%s/%s' % b, '%s/%s/%s/%s' % counts, verdict,
                     '一致' if tuple(b) == counts else '变动'))
    L = [u'# 需求草案：四类计数（补写前 → 补写后）', u'',
         u'口径：`--clarify`（answered 必须是完整答案、partial=0、unspecified=0 才算绿）。',
         u'草案跑法：`python scripts/gate_demand_qa.py --clarify --only <id> --dem-dir E:\\AI\\batches\\req-draft-live`。',
         u'注意：答案（answers/gaps）本批一个字未动，所以计数变动只可能来自「需求正文新增文本」改变了锚点/na 逐字命中。', u'',
         u'| id | 补写前 a/p/na/u | 补写后 a/p/na/u | 判定 | 计数 |', u'|---|---|---|---|---|']
    for did, before, after, verdict, delta in rows:
        L.append(u'| %s | %s | %s | %s | %s |' % (did, before, after, verdict, delta))
    io.open(OUT, 'w', encoding='utf-8').write(u'\n'.join(L) + u'\n')
    print(u'\n'.join(L[:8]))
    print('report: %s' % OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
