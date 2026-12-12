# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_demand_stats.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

import glob, json, os, re, sys
import yaml

ROOT = r"E:\AI\hive-ai\ai_new\modules\agent_common\demand_engine\data\demands"
files = sorted(glob.glob(os.path.join(ROOT, "*.yaml")))

def walk(stmts, acc):
    for s in stmts or []:
        if not isinstance(s, dict):
            continue
        if "call" in s or "send" in s:
            acc["calls"].append(s.get("call") or s.get("send"))
            acc["required"] += 1 if s.get("required") else 0
            acc["optional"] += 1 if s.get("optional") else 0
        if "when" in s:
            acc["when"] += 1
            walk(s.get("do"), acc)
        if "foreach" in s:
            acc["foreach"] += 1
            walk(s.get("do"), acc)
        if "append" in s:
            acc["append"] += 1

rows = []
for f in files:
    d = yaml.safe_load(open(f, encoding="utf-8"))
    acc = {"calls": [], "required": 0, "optional": 0, "when": 0, "foreach": 0, "append": 0}
    walk(d.get("do"), acc)
    exp = d.get("expect") or {}
    desc = str(d.get("description") or "")
    title = str(d.get("title") or "")
    rows.append({
        "id": d.get("id"), "file": os.path.basename(f),
        "title": title, "desc_len": len(desc),
        "desc_eq_title": bool(desc and (desc.startswith(title) or title.startswith(desc.split("。")[0]))),
        "semis": desc.count("；") + desc.count("。"),
        "tags": d.get("tags") or [],
        "n_steps": len(acc["calls"]), "required": acc["required"], "optional": acc["optional"],
        "when": acc["when"], "foreach": acc["foreach"],
        "effects": bool(d.get("effects")), "touch": len(d.get("touch") or []),
        "callable": bool(d.get("callable")), "completion": d.get("completion"),
        "expect_keys": sorted(exp.keys()),
        "given_input_empty": (exp.get("given") or {}).get("input") in (None, {}, []) ,
        "promise_len": len(str(exp.get("promise") or "")),
        "nested": sum(1 for c in acc["calls"] if c == "demand_engine.run"),
        "on": d.get("on") or [],
    })

print("files:", len(rows))
import collections
print("with effects:", sum(1 for r in rows if r["effects"]))
print("with touch:", sum(1 for r in rows if r["touch"]))
print("required flags total:", sum(r["required"] for r in rows))
print("optional flags total:", sum(r["optional"] for r in rows))
print("when total:", sum(r["when"] for r in rows))
print("desc_eq_title:", sum(1 for r in rows if r["desc_eq_title"]))
print("promise empty:", sum(1 for r in rows if not r["promise_len"]))
print("given_input_empty:", sum(1 for r in rows if r["given_input_empty"]))
print("expect keys sets:", collections.Counter(tuple(r["expect_keys"]) for r in rows))
print("completion:", collections.Counter(str(r["completion"]) for r in rows))
print("steps distribution:", collections.Counter(r["n_steps"] // 5 * 5 for r in rows))
print("desc_len buckets:", collections.Counter(r["desc_len"] // 20 * 20 for r in rows))
json.dump(rows, open(r"E:\AI\_demand_stats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
