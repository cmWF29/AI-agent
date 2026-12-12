# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\flt_derived.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性 clarify 格式转换，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""把 §10.2 的 `value=unknown + derived` 写法机械转成 value=可推出部分（不动语义）：
value := derived，删除 derived 键，gap 保留。仅处理 becomes-answers，不改 yaml。
"""
import io
import json
import os

ROOT = r"E:\AI"
IDS = ["cloud-profile-list", "cloud-profile-save", "cloud-profile-switch",
       "cloud-project-status", "cloud-provider-list", "cloud-status"]

for did in IDS:
    p = os.path.join(ROOT, "spec-out", did + ".clarify.json")
    doc = json.load(io.open(p, encoding="utf-8"))
    n = 0
    for q, v in (doc.get("answers") or {}).items():
        if not isinstance(v, dict):
            continue
        d = str(v.get("derived") or "").strip()
        if d and (v.get("value") in (None, "unknown")):
            v["value"] = d
            v.pop("derived", None)
            n += 1
    if n:
        io.open(p, "w", encoding="utf-8", newline="\n").write(
            json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    print("%-28s converted=%d" % (did, n))
