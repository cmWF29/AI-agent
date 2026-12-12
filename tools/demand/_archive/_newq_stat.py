# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_newq_stat.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""新增题的爆红统计（机械口径）。

三件事：
1) 新增激活：21 道新题（geom 5 / term 3 / default 2 / plat 5 / dep 6）在在役需求上的激活条数；
2) 新增 unspecified：激活了但对应 _mech/<id>.clarify.json 里没有完整答案（不存在 / value 为空 / 仍带 gap）；
3) 误伤检查：纯后端、纯视图各自是否被不该激活的族命中。
"""
import io
import json
import os
import sys

sys.path.insert(0, r"E:/AI")
sys.path.insert(0, r"E:/AI/hive-ai/scripts")
import demand_questions as dq  # noqa: E402
import yaml  # noqa: E402

MECH = r"E:/AI/spec-out/_mech"
NEW = ("Q.ui.geom.", "Q.ui.term.", "Q.default.explicit", "Q.default.visible",
       "Q.plat.", "Q.dep.")
FAMILY = {"geom": "Q.ui.geom.", "term": "Q.ui.term.", "default": "Q.default.",
          "plat": "Q.plat.", "dep": "Q.dep."}

gate = dq.load_gate()
rows = []
for name in sorted(os.listdir(dq.DEM)):
    if not name.endswith(".yaml"):
        continue
    did = name[:-5]
    path = os.path.join(dq.DEM, name)
    raw = yaml.safe_load(io.open(path, encoding="utf-8")) or {}
    if raw.get("retired") or raw.get("enabled") is False:
        continue
    rec = gate.load_record(path, dq.DEM)
    gate.merge_inherit(yaml.safe_load(io.open(path, encoding="utf-8")) or {}, dq.DEM)
    layers, rs, qs = dq.active_questions(gate, rec)
    active = [q["id"] for q in qs]
    new_active = [i for i in active if i.startswith(NEW)]
    ans = {}
    cp = os.path.join(MECH, did + ".clarify.json")
    if os.path.isfile(cp):
        try:
            ans = (json.load(io.open(cp, encoding="utf-8")) or {}).get("answers") or {}
        except Exception:
            ans = {}
    missing = []
    for qid in new_active:
        a = ans.get(qid) or {}
        val = str(a.get("value") or "").strip()
        if not val or val in ("unknown", "tbd", "TBD") or a.get("gap") or a.get("na"):
            missing.append(qid)
    rows.append({"id": did, "layers": sorted(layers), "n": len(active),
                 "new": new_active, "missing": missing,
                 "view": "frontend" in layers})

json.dump(rows, io.open(r"E:/AI/batches/newq-stat.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

tot = len(rows)
print("在役需求 %d 条" % tot)
for fam, pre in FAMILY.items():
    hit = [r for r in rows if any(i.startswith(pre) for i in r["new"])]
    print("  %-8s 激活 %3d 条需求，新增题例 %4d，未作答 %4d" % (
        fam, len(hit), sum(len([i for i in r["new"] if i.startswith(pre)]) for r in rows),
        sum(len([i for i in r["missing"] if i.startswith(pre)]) for r in rows)))
allnew = sum(len(r["new"]) for r in rows)
allmiss = sum(len(r["missing"]) for r in rows)
print("新增题例合计 %d，其中未作答 %d" % (allnew, allmiss))
geom_backend = [r["id"] for r in rows if any(i.startswith(("Q.ui.geom.", "Q.ui.term.")) for i in r["new"]) and not r["view"]]
plat_frontend = [r["id"] for r in rows if any(i.startswith("Q.plat.") for i in r["new"]) and r["view"]]
print("geom/term 落到后端需求的：%s" % (", ".join(geom_backend) or "无"))
print("plat 落到纯视图需求的：%s" % (", ".join(plat_frontend) or "无"))
print("有 view 需求共 %d 条，其中被 geom/term 命中的 %d 条" % (
    len([r for r in rows if r["view"]]),
    len([r for r in rows if r["view"] and any(i.startswith(("Q.ui.geom.", "Q.ui.term.")) for i in r["new"])])))
