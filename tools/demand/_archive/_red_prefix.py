# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_red_prefix.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性需求答题/视图装配辅助，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""列某个前缀下仍红的需求、题量与路由，供分批答题。"""

import io
import os
import sys

sys.path.insert(0, r"E:/AI/hive-ai/scripts")
import yaml
import gate_demand_qa as g

bank = yaml.safe_load(io.open(g.BANK, encoding="utf-8"))["questions"]
prefix = sys.argv[1]
for name in sorted(os.listdir(g.DEM)):
    if not name.endswith(".yaml") or not name.startswith(prefix):
        continue
    rec = yaml.safe_load(io.open(os.path.join(g.DEM, name), encoding="utf-8")) or {}
    rs = g.routes(rec.get("do"))
    text = yaml.safe_dump(rec, allow_unicode=True)
    ans = rec.get("answers") or {}
    need = [q["id"] for q in bank if q.get("status") == "active" and g.applies(q, rec, rs, text)]
    miss = [q for q in need if q not in ans]
    if miss:
        print("%-24s need=%-3d miss=%-3d | %s" % (name[:-5], len(need), len(miss), ", ".join(rs[:14])))
