# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_qa_missing.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性需求答题/视图装配辅助，仅供追溯，不再维护

# -*- coding: utf-8 -*-
import io
import os
import sys

sys.path.insert(0, r"E:/AI/hive-ai/scripts")
import yaml
import gate_demand_qa as g

name = sys.argv[1]
rec = yaml.safe_load(io.open(os.path.join(g.DEM, name + ".yaml"), encoding="utf-8")) or {}
bank = yaml.safe_load(io.open(g.BANK, encoding="utf-8"))["questions"]
rs = g.routes(rec.get("do"))
text = yaml.safe_dump(rec, allow_unicode=True)
ans = rec.get("answers") or {}
for q in bank:
    if q.get("status") != "active":
        continue
    if g.applies(q, rec, rs, text) and q["id"] not in ans:
        print(q["id"], "|", (q.get("ask") or "")[:60])
