# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_geom_probe.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""几何新题的爆红探针：逐条需求打印层 + 活跃题数 + 命中的 Q.ui.geom.*。

只做机械统计，不判断语义；口径与 demand_questions.active_questions 一致。
用法： python _geom_probe.py <out.json>
"""
import io
import json
import os
import sys

sys.path.insert(0, r"E:/AI")
import demand_questions as dq  # noqa: E402
import yaml  # noqa: E402

out = sys.argv[1] if len(sys.argv) > 1 else r"E:/AI/batches/geom-probe.json"
gate = dq.load_gate()
rows = []
for name in sorted(os.listdir(dq.DEM)):
    if not name.endswith(".yaml"):
        continue
    did = name[:-5]
    path = os.path.join(dq.DEM, name)
    rec = gate.load_record(path, dq.DEM)
    raw = yaml.safe_load(io.open(path, encoding="utf-8")) or {}
    gate.merge_inherit(raw, dq.DEM)
    layers, rs, qs = dq.active_questions(gate, rec)
    ids = [q["id"] for q in qs]
    rows.append({
        "id": did,
        "layers": sorted(layers),
        "n": len(qs),
        "geom": [i for i in ids if i.startswith("Q.ui.geom")],
        "retired": bool(raw.get("retired")) or raw.get("enabled") is False,
    })
io.open(out, "w", encoding="utf-8").write(
    json.dumps(rows, ensure_ascii=False, indent=1))

frontend = [r for r in rows if "frontend" in r["layers"]]
with_geom = [r for r in rows if r["geom"]]
backend_hit = [r for r in with_geom if "frontend" not in r["layers"]]
print("需求总数 %d，其中 frontend 层 %d 条" % (len(rows), len(frontend)))
print("命中 geom 题的需求 %d 条，其中非 frontend（后端）%d 条" % (len(with_geom), len(backend_hit)))
print("frontend 需求里未命中 geom 的 %d 条：%s" % (
    len([r for r in frontend if not r["geom"]]),
    ", ".join(r["id"] for r in frontend if not r["geom"])))
print("后端被拉红的：%s" % (", ".join(r["id"] for r in backend_hit) or "无"))
for r in with_geom:
    print("  %-26s layers=%-22s 题数=%d geom=%d" % (
        r["id"], ",".join(r["layers"]), r["n"], len(r["geom"])))
