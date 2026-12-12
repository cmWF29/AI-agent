# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_qa_list.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性需求答题/视图装配辅助，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""列出某条需求要答的题（qid / ask / answer_at / answer_shape / domain），供逐题作答。"""
import sys
import yaml

ROOT = r"E:/AI/hive-ai"
BANK = ROOT + "/docs/demand-question-bank.yaml"
DEM = ROOT + "/ai_new/modules/agent_common/demand_engine/data/demands"

bank = yaml.safe_load(open(BANK, encoding="utf-8"))["questions"]
name = sys.argv[1]
rec = yaml.safe_load(open("%s/%s.yaml" % (DEM, name), encoding="utf-8"))

routes = [str(st["call"]) for st in (rec.get("do") or []) if isinstance(st, dict) and "call" in st]
has_write = bool(rec.get("effects")) or any(r == "runtime.apply" for r in routes)
has_view = bool(rec.get("view"))
layer = set(rec.get("layer") or (["frontend"] if has_view else []) + (["backend"] if routes else [])) | {"common"}
if has_view:
    layer.add("frontend")

for q in bank:
    if q.get("status") != "active":
        continue
    if not (set(q.get("layer") or ["common"]) & layer):
        continue
    at = q.get("applies_to") or ["all"]
    ok = False
    for a in at:
        if a == "all":
            ok = True
        elif a == "has_write" and has_write:
            ok = True
        elif a == "has_view" and has_view:
            ok = True
        elif a == "has_read":
            ok = True
        elif a.startswith("route_like:") and any(r.startswith(a.split(":", 1)[1].rstrip("*")) for r in routes):
            ok = True
        elif a.startswith("mentions:") and a.split(":", 1)[1] in yaml.safe_dump(rec, allow_unicode=True):
            ok = True
    if not ok:
        continue
    print("%s | at=%s | %s" % (q["id"], q.get("answer_at"), q["ask"]))
    print("    shape: %s" % q.get("answer_shape"))
    if q.get("domain"):
        print("    domain: %s" % q["domain"])
