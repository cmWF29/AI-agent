# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\normalize_clarify.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性产物归一化，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""按 PROCESS-RULES §1 的锚点规范归一 clarify.json（只动路径前缀与非法 value，不动语义）：
  - verified_by / evidence[].file：去掉多余的前缀，统一为相对仓库根 E:\\AI\\hive-ai 的路径
    （§1 写明 `state:<yaml 相对路径>::<逐字片段>`）；
  - value 必须只有三种形态：具体值 / "unknown" / "na"；出现其它枚举词按 unknown 归一；
  - 同时逐条校验锚点片段是否能在该 yaml 里逐字命中，命中不了只报告，不擅自改。
用法：python E:\AI\normalize_clarify.py <id> [...]  或  --plan 3
"""
import argparse
import io
import json
import os
import sys

ROOT = r"E:\AI"
REPO = os.path.join(ROOT, "hive-ai")
BAD_PREFIXES = ["hive-ai/", "hvie-ai/", "E:/AI/hive-ai/", "E:\\AI\\hive-ai\\"]


def fix_path(p):
    p = str(p or "")
    for pre in BAD_PREFIXES:
        if p.startswith(pre):
            p = p[len(pre):]
    return p.replace("\\", "/")


def anchor_ok(frag, text):
    frag = " ".join(str(frag or "").split())
    return bool(frag) and frag in " ".join(text.split())


def norm_one(did, apply):
    path = os.path.join(ROOT, "spec-out", did + ".clarify.json")
    doc = json.load(io.open(path, encoding="utf-8"))
    answers = doc.get("answers") or {}
    ytexts = {}

    def ytext(rel):
        if rel not in ytexts:
            fp = os.path.join(REPO, rel)
            ytexts[rel] = io.open(fp, encoding="utf-8").read() if os.path.exists(fp) else None
        return ytexts[rel]

    changed, bad = 0, []
    for q, v in answers.items():
        if not isinstance(v, dict):
            continue
        vb = v.get("verified_by")
        if isinstance(vb, str) and vb.startswith("state:"):
            body = vb[len("state:"):]
            if "::" in body:
                rel, frag = body.split("::", 1)
                newrel = fix_path(rel)
                if newrel != rel:
                    v["verified_by"] = "state:%s::%s" % (newrel, frag)
                    changed += 1
                t = ytext(newrel)
                if t is None:
                    bad.append({"qid": q, "why": "锚点文件不存在", "file": newrel})
                elif not anchor_ok(frag, t):
                    bad.append({"qid": q, "why": "锚点片段未逐字命中", "file": newrel, "frag": frag[:60]})
        for ev in v.get("evidence") or []:
            if isinstance(ev, dict) and ev.get("file"):
                nf = fix_path(ev["file"])
                if nf != ev["file"]:
                    ev["file"] = nf
                    changed += 1
                t = ytext(nf)
                if t is None:
                    bad.append({"qid": q, "why": "evidence 文件不存在", "file": nf})
                elif not anchor_ok(ev.get("quote"), t):
                    bad.append({"qid": q, "why": "evidence quote 未逐字命中",
                                "file": nf, "line": ev.get("line")})
        val = v.get("value")
        if isinstance(val, str) and val.strip() in ("unspecified", "partial", "answered"):
            v["value"] = "unknown"
            changed += 1

    if apply and changed:
        io.open(path, "w", encoding="utf-8", newline="\n").write(
            json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    return {"id": did, "changed": changed, "bad": bad}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--plan", default="")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ids = a.ids
    if not ids and a.plan:
        plan = json.load(io.open(os.path.join(ROOT, "batch-plan.json"), encoding="utf-8"))
        for item in plan["batches"]:
            if int(item["batch"]) == int(a.plan):
                ids = item["ids"]
    reps = [norm_one(i, a.apply) for i in ids]
    for r in reps:
        print("%-28s changed=%-3d bad_anchor=%d" % (r["id"], r["changed"], len(r["bad"])))
        for b in r["bad"][:60]:
            print("    ! %s %s %s" % (b["qid"], b["why"], b.get("file", "")))
    print("TOTAL changed=%d bad=%d" % (sum(r["changed"] for r in reps),
                                       sum(len(r["bad"]) for r in reps)))
    if not a.apply:
        print("(dry-run；加 --apply 才写盘)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
