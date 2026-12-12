# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\b_reaudit.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：clarify_counts.py（四类计数）；复核报告生成仅供追溯

# -*- coding: utf-8 -*-
"""存量批澄清复核汇总：生成 E:\\AI\\batches\\clarify-reaudit.md（PROCESS-RULES §10.7 ③）。

输入：E:\\AI\\spec-out\\<id>.clarify.json（旧）+ <id>.clarify-review.json（复核）
输出：每条需求一行「旧 answered/partial/na/unspecified → 复核后」，加逐题退回清单
      （qid + 可推出的依据句 + 原答案为什么算废答）。
只读，不改任何 clarify.json / review.json / yaml。
"""
import io
import json
import os
import sys

ROOT = r"E:\AI"
SPEC = os.path.join(ROOT, "spec-out")

CAT_KEYS = ("reviewed_category", "reviewed_status", "review_status", "category", "re_status")
DEC_KEYS = ("decision", "keep_or_redo", "keep", "redo")
BASIS_KEYS = ("derivable_evidence", "derivable_basis", "derivable_summary", "derivable",
              "derivable_conclusion", "reviewed_answer", "conclusion", "evidence", "assessment")
WHY_KEYS = ("invalid_reason", "waste_reason", "original_invalid_reason",
            "original_answer_waste_reason", "original_answer_invalid_reason",
            "original_answer_failure_reason", "reason")


def old_counts(doc):
    c = {"answered": 0, "partial": 0, "na": 0, "unspecified": 0}
    for q, v in (doc.get("answers") or {}).items():
        if not isinstance(v, dict):
            v = {"value": v}
        val = v.get("value")
        gap = str(v.get("gap") or "").strip()
        derived = str(v.get("derived") or "").strip()
        if val == "na":
            c["na"] += 1
        elif val == "unknown" or val is None:
            c["partial" if derived else "unspecified"] += 1
        elif gap:
            c["partial"] += 1
        else:
            c["answered"] += 1
    return c


def norm_reviews(doc):
    """-> {qid: {"decision": ..., "cat": ..., "basis": str, "why": str, "raw": rec}}"""
    revs = doc.get("reviews")
    out = {}
    if isinstance(revs, dict):
        items = []
        for k, v in revs.items():
            if isinstance(v, dict):
                v = dict(v)
                v.setdefault("qid", k)
                items.append(v)
    else:
        items = [x for x in (revs or []) if isinstance(x, dict)]
    for rec in items:
        q = rec.get("qid") or rec.get("id")
        if not q:
            continue
        cat = next((rec[k] for k in CAT_KEYS if isinstance(rec.get(k), str)
                    and rec[k] in ("answered", "partial", "na", "unspecified")), None)
        dec = next((rec[k] for k in DEC_KEYS if isinstance(rec.get(k), (str, bool))), None)
        if isinstance(dec, bool):
            dec = "keep" if dec else "redo"
        basis = ""
        for k in BASIS_KEYS:
            v = rec.get(k)
            if not v:
                continue
            if isinstance(v, list):
                bits = []
                for e in v:
                    if isinstance(e, dict):
                        bits.append("L%s「%s」" % (e.get("line"), e.get("quote") or e.get("hit") or ""))
                    else:
                        bits.append(str(e))
                basis = "；".join(bits)[:300]
            elif isinstance(v, dict):
                basis = "L%s「%s」" % (v.get("line"), v.get("quote") or v.get("hit") or "")
            else:
                basis = str(v)[:300]
            if basis:
                break
        why = next((str(rec[k]) for k in WHY_KEYS if rec.get(k)), "")
        out[q] = {"decision": (dec or "").lower(), "cat": cat, "basis": basis,
                  "why": " ".join(why.split())[:300]}
    return out


def main():
    plan = json.load(io.open(os.path.join(ROOT, "batch-plan.json"), encoding="utf-8"))
    batches = []
    for b in plan["batches"]:
        if int(b["batch"]) in (1, 2):
            batches.append((int(b["batch"]), b["ids"]))

    lines = ["# B01 / B02 澄清复核（§10.7 ③）", "",
             "口径：旧 = 该条 clarify.json 现状四类计数；复核后 = 复核 Agent 逐题判定后的四类计数。",
             "废答 = 复核判 redo 的题（需求文本原本能推出更多却整题 unknown，或已答但与需求原文不符）。", ""]
    rows = []
    detail = []
    totals = {"old": {"answered": 0, "partial": 0, "na": 0, "unspecified": 0},
              "new": {"answered": 0, "partial": 0, "na": 0, "unspecified": 0}, "redo": 0}

    for num, ids in batches:
        for did in ids:
            cpath = os.path.join(SPEC, did + ".clarify.json")
            rpath = os.path.join(SPEC, did + ".clarify-review.json")
            doc = json.load(io.open(cpath, encoding="utf-8"))
            old = old_counts(doc)
            if not os.path.exists(rpath):
                rows.append((num, did, old, None, None, "缺复核产物"))
                continue
            rdoc = json.load(io.open(rpath, encoding="utf-8"))
            revs = norm_reviews(rdoc)
            new = {"answered": 0, "partial": 0, "na": 0, "unspecified": 0}
            redo = []
            for q, v in (doc.get("answers") or {}).items():
                r = revs.get(q)
                cat = (r or {}).get("cat")
                if not cat:
                    # 复核没给类别：按旧类 + redo 是否成立兜底
                    val = v.get("value") if isinstance(v, dict) else v
                    cat = ("na" if val == "na" else
                           "unspecified" if (val == "unknown" or val is None) else "partial")
                new[cat] = new.get(cat, 0) + 1
                if r and r["decision"] == "redo":
                    redo.append((q, r))
            for k in totals["old"]:
                totals["old"][k] += old[k]
                totals["new"][k] += new.get(k, 0)
            totals["redo"] += len(redo)
            rows.append((num, did, old, new, redo, ""))

            if redo:
                detail.append("## %s（redo %d 题）" % (did, len(redo)))
                for q, r in redo:
                    detail.append("- **%s** 依据：%s —— 原答案废答：%s"
                                  % (q, r["basis"] or "（复核未给依据句）", r["why"] or "（未给原因）"))
                detail.append("")

    lines.append("| 批 | id | 旧 answered/partial/na/unspecified | 复核后 answered/partial/na/unspecified | redo |")
    lines.append("|---|---|---|---|---|")
    for num, did, old, new, redo, note in rows:
        if new is None:
            lines.append("| B%02d | %s | %d/%d/%d/%d | — | — | %s |"
                         % (num, did, old["answered"], old["partial"], old["na"], old["unspecified"], note))
        else:
            lines.append("| B%02d | %s | %d/%d/%d/%d | %d/%d/%d/%d | %d |"
                         % (num, did, old["answered"], old["partial"], old["na"], old["unspecified"],
                            new["answered"], new["partial"], new["na"], new["unspecified"], len(redo)))
    lines.append("| 合计 | 12 条 | %d/%d/%d/%d | %d/%d/%d/%d | %d |"
                 % (totals["old"]["answered"], totals["old"]["partial"], totals["old"]["na"],
                    totals["old"]["unspecified"], totals["new"]["answered"], totals["new"]["partial"],
                    totals["new"]["na"], totals["new"]["unspecified"], totals["redo"]))
    lines.append("")
    lines.append("## 逐题退回清单")
    lines.append("")
    lines.extend(detail)
    out = os.path.join(ROOT, "batches", "clarify-reaudit.md")
    io.open(out, "w", encoding="utf-8", newline="\n").write("\n".join(lines).rstrip("\n") + "\n")
    print("wrote", out)
    print(json.dumps({"old": totals["old"], "new": totals["new"], "redo": totals["redo"]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
