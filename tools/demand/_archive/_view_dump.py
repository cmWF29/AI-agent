# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_view_dump.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性需求答题/视图装配辅助，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""把 view-*.yaml 的 view 区块压成一行摘要：sections/data/empty/actions/forms/menu。"""

import glob
import io
import os

import yaml

for p in sorted(glob.glob(r"E:/AI/hive-ai/ai_new/modules/agent_common/demand_engine/data/demands/view-*.yaml")):
    d = yaml.safe_load(io.open(p, encoding="utf-8")) or {}
    v = d.get("view") or {}
    print("==", os.path.basename(p)[:-5], "| key:", v.get("key"), "| menu:", v.get("menu"))
    print("   crumb:", v.get("crumb"), "| heading:", v.get("heading"))
    print("   sub:", v.get("subheading"))
    ds = [(x.get("as"), x.get("demand")) for x in (v.get("data") or []) if isinstance(x, dict)]
    print("   data:", ds)
    for s in v.get("sections") or []:
        keys = {k: s.get(k) for k in ("kind", "as", "source", "limit", "sort", "heading", "count_note") if s.get(k) is not None}
        e = s.get("empty")
        if isinstance(e, dict):
            e = e.get("text")
        print("   -", keys, "| empty:", e)
    acts = [(a.get("label"), a.get("demand") or a.get("modal")) for a in (v.get("actions") or []) if isinstance(a, dict)]
    print("   actions:", acts)
    for f in v.get("forms") or []:
        print("   form:", f.get("id"), f.get("title"), "| fields:", [(x.get("name"), x.get("label")) for x in (f.get("fields") or [])])
