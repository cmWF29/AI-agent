# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_red_summary.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性需求答题/视图装配辅助，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""列红色需求，按 id 前缀分组计数，便于挑下一批。"""

import io
import os
import sys

sys.path.insert(0, r"E:/AI/hive-ai/scripts")
import yaml
import gate_demand_qa as g

bank = yaml.safe_load(io.open(g.BANK, encoding="utf-8"))["questions"]
rows = []
for name in sorted(os.listdir(g.DEM)):
    if not name.endswith(".yaml"):
        continue
    rec = yaml.safe_load(io.open(os.path.join(g.DEM, name), encoding="utf-8")) or {}
    rs = g.routes(rec.get("do"))
    text = yaml.safe_dump(rec, allow_unicode=True)
    ans = rec.get("answers") or {}
    need = [q["id"] for q in bank if q.get("status") == "active" and g.applies(q, rec, rs, text)]
    miss = [q for q in need if q not in ans]
    if miss:
        rows.append((name[:-5], len(need), len(miss)))

from collections import Counter  # noqa: E402

c = Counter(r[0].rsplit("-", 1)[0] for r in rows)
print("红色需求", len(rows), "待答", sum(r[2] for r in rows))
for k, v in c.most_common():
    print("%-22s %d 条" % (k, v))
