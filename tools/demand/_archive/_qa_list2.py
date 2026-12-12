# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_qa_list2.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性需求答题/视图装配辅助，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""用门禁自己的 applies() 列某需求的题（与门禁同口径，避免手写判定偏差）。"""
import io
import os
import sys

sys.path.insert(0, r"E:/AI/hive-ai/scripts")
import yaml  # noqa: E402
import gate_demand_qa as g  # noqa: E402

bank = yaml.safe_load(io.open(g.BANK, encoding="utf-8"))["questions"]
name = sys.argv[1]
rec = yaml.safe_load(io.open(os.path.join(g.DEM, name + ".yaml"), encoding="utf-8")) or {}
rs = g.routes(rec.get("do"))
text = yaml.safe_dump(rec, allow_unicode=True)
for q in bank:
    if q.get("status") != "active":
        continue
    if not g.layer_match(q, rec) if hasattr(g, "layer_match") else False:
        continue
    if g.applies(q, rec, rs, text):
        print(q["id"])
