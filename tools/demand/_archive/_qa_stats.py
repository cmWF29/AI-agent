# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_qa_stats.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性需求答题/视图装配辅助，仅供追溯，不再维护

# -*- coding: utf-8 -*-
import io
import os
import statistics
import sys

import yaml

sys.path.insert(0, r'E:\AI\hive-ai\scripts')
import gate_demand_qa as g

bank = yaml.safe_load(io.open(g.BANK, encoding='utf-8').read())['questions']
counts = []
put_hit = 0
for name in sorted(n for n in os.listdir(g.DEM) if n.endswith('.yaml')):
    rec = yaml.safe_load(io.open(os.path.join(g.DEM, name), encoding='utf-8')) or {}
    rs = g.routes(rec.get('do'))
    text = yaml.safe_dump(rec, allow_unicode=True)
    c = sum(1 for q in bank if q.get('base') or g.applies(q, rec, rs, text))
    counts.append(c)
    if g.has_write(rec, rs):
        put_hit += 1
print('min=%d max=%d median=%d mean=%.1f total=%d' %
      (min(counts), max(counts), statistics.median(counts), statistics.mean(counts), sum(counts)))
print('has_write demands=%d / %d（落点族 17 题命中面）' % (put_hit, len(counts)))
import collections
print(collections.Counter(counts).most_common())
