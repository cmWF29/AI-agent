# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_fill_geom_answers.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""给 3 条示范视图需求补 Q.ui.geom.* / Q.ui.term.* 的 clarify 答案。

value 直接取自需求 observable 的逐字断言（拼成可代入求值的结论），
verified_by + evidence 锚回 yaml 行号，保证「结论来自正文，不是编的」。
只动 spec-out/_mech 下这三条，幂等（已有完整答案的题跳过）。
"""
import io
import json
import os
import re

DEM = r"E:/AI/hive-ai/ai_new/modules/agent_common/demand_engine/data/demands"
MECH = r"E:/AI/spec-out/_mech"
REL = "ai_new/modules/agent_common/demand_engine/data/demands"

KEYS = {
    "Q.ui.geom.pos": ["槽位"],
    "Q.ui.geom.size": ["尺寸"],
    "Q.ui.geom.shape": ["形态"],
    "Q.ui.geom.hit": ["命中区"],
    "Q.ui.geom.overflow": ["溢出", "截断"],
    "Q.ui.term.coverage": ["端覆盖"],
    "Q.ui.term.variant": ["端矩阵"],
    "Q.ui.term.parity": ["跨端一致性"],
}


def rows_with(lines, keywords):
    """返回 [(lineno, text)]：observable 里含任一关键词的行（只取 observable 段）。"""
    in_obs = False
    out = []
    for i, line in enumerate(lines, 1):
        if re.match(r"^\s+observable:", line):
            in_obs = True
            continue
        if in_obs and re.match(r"^\s+[a-z_]+:", line) and not line.strip().startswith("-"):
            in_obs = False
        if not in_obs:
            continue
        s = line.strip()
        if not s.startswith("-"):
            continue
        body = s[1:].strip()
        if body.startswith("'"):
            body = body[1:].split("'", 1)[0]
        if any(k in body for k in keywords):
            out.append((i, body))
    return out


for did in ("view-projects-list", "view-ops", "view-cloud"):
    ypath = os.path.join(DEM, did + ".yaml")
    lines = io.open(ypath, encoding="utf-8").read().splitlines()
    cpath = os.path.join(MECH, did + ".clarify.json")
    doc = json.load(io.open(cpath, encoding="utf-8"))
    ans = doc.setdefault("answers", {})
    added = 0
    for qid, kws in KEYS.items():
        old = ans.get(qid) or {}
        if str(old.get("value") or "").strip() and not old.get("gap"):
            continue
        hits = rows_with(lines, kws)
        if not hits:
            print("  缺依据，跳过", did, qid)
            continue
        value = "；".join("(%d) %s" % (n, t) for n, t in hits)
        ans[qid] = {
            "value": value,
            "verified_by": "state:%s/%s.yaml::%s" % (REL, did, hits[0][1][:24]),
            "evidence": [{"file": "%s/%s.yaml" % (REL, did), "line": n, "quote": t}
                         for n, t in hits],
        }
        added += 1
    io.open(cpath, "w", encoding="utf-8", newline="\n").write(
        json.dumps(doc, ensure_ascii=False, indent=1))
    print("%s 补 %d 题" % (did, added))
