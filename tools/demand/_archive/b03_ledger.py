# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\b03_ledger.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：write_back_spec.py（常规 drift 追加）；批次裁决脚本仅供追溯

# -*- coding: utf-8 -*-
"""B03 台账归并：把 B03 六条 verify 产物的 drift 追加进 drift-ledger.json（scope=B03）。

状态裁决（口径同 PROCESS-RULES §5）：
  needs-fix           实现没做到需求逐字写明的承诺
  needs-requirement   需求没写、实现自选 -> 挂 B03-gaps.md
写前备份 drift-ledger.json.b03-before；只改台账，不碰 yaml。
"""
import io
import json
import os
import shutil

ROOT = r"E:\AI"
LEDGER = os.path.join(ROOT, "drift-ledger.json")
BACKUP = LEDGER + ".b03-before"

IDS = ["cloud-profile-list", "cloud-profile-save", "cloud-profile-switch",
       "cloud-project-status", "cloud-provider-list", "cloud-status"]

# (id, file不重复片段, line) -> (status, reason, gap_qid)
DECISIONS = {
    ("cloud-profile-save", "_guard.py", 134): (
        "needs-fix",
        "需求 description 逐字要求「端点穿越校验」，实现 _parse_url 后丢弃 path，只校验 scheme/host/allowed_hosts，endpoint 的 .. 、编码穿越、绝对路径与 Windows 保留名均未校验，属实现未满足已声明承诺。",
        None),
    ("cloud-profile-save", "__init__.py", 203): (
        "needs-requirement",
        "需求未声明保存新 profile 时是否自动置为 active；实现自行写入 state[\"active\"]，属需求未声明的副作用。",
        "Q.act.hidden"),
    ("cloud-profile-save", "_pure.py", 151): (
        "needs-requirement",
        "需求 do 只列出 policy，未声明缺省取值；实现静默填入 3600/3/1/30/record/0，属需求未声明。",
        "Q.default.silent"),
    ("cloud-profile-save", "_pure.py", 123): (
        "needs-requirement",
        "需求未声明 company 的去空白与空值校验规则；实现自行追加 bad_company，属需求未声明。",
        "Q.bound.input"),
    ("cloud-profile-save", "_pure.py", 142): (
        "needs-requirement",
        "需求未声明 categories 的类型/枚举校验；实现要求非空 list 且属于 CATEGORY_SOURCES，属需求未声明。",
        "Q.bound.input"),
    ("cloud-profile-save", "_pure.py", 168): (
        "needs-requirement",
        "需求未声明 credential_ref 字段及其来源；实现从 payload 读取并落库，属需求未声明。",
        "Q.data.shape"),
    ("cloud-profile-save", "_pure.py", 174): (
        "needs-requirement",
        "需求未声明落盘目录 state_dir 的构造规则；实现自行拼 cloud/profiles/<id>，属需求未声明。",
        "Q.put.path"),
    ("cloud-profile-save", "__init__.py", 199): (
        "needs-requirement",
        "需求未声明 created/updated 时间戳字段与写入时机；实现自行写入，属需求未声明。",
        "Q.data.shape"),
}


def main():
    if not os.path.exists(BACKUP):
        shutil.copy2(LEDGER, BACKUP)
    ledger = json.load(io.open(LEDGER, encoding="utf-8"))
    per, unknown = [], []

    for did in IDS:
        path = os.path.join(ROOT, "spec-out", did + ".verify.json")
        if not os.path.exists(path):
            per.append({"id": did, "error": "缺 verify.json"})
            continue
        doc = json.load(io.open(path, encoding="utf-8"))
        entries = []
        for d in doc.get("drift") or []:
            f, ln = d.get("file") or "", d.get("line")
            hit = None
            for (i, fp, l), dec in DECISIONS.items():
                if i == did and fp in f and l == ln:
                    hit = dec
                    break
            if hit is None:
                unknown.append("%s %s:%s" % (did, f, ln))
                continue
            status, reason, gap_qid = hit
            row = {
                "kind": d.get("kind"), "question": d.get("question"),
                "promise": d.get("promise"), "impl": d.get("impl"),
                "file": f, "line": ln, "quote": d.get("quote"),
                "severity": d.get("severity"), "status": status, "reason": reason,
                "scope": "B03", "source": "spec-out/%s.verify.json" % did,
            }
            if gap_qid:
                row["gap_ref"] = "E:/AI/batches/B03-gaps.md#" + did
                row["gap_qid"] = gap_qid
            entries.append(row)
        cur = ledger.get(did) or {}
        keep = [x for x in (cur.get("drift") or []) if x.get("scope") != "B03"]
        cur["drift"] = keep + entries
        cur["batch"] = cur.get("batch") or "B03"
        ledger[did] = cur
        per.append({"id": did, "drift": len(entries),
                    "by_status": {s: sum(1 for e in entries if e["status"] == s)
                                  for s in sorted({e["status"] for e in entries})}})

    if unknown:
        raise SystemExit("有 drift 未配置裁决：%s" % unknown)

    io.open(LEDGER, "w", encoding="utf-8", newline="\n").write(
        json.dumps(ledger, ensure_ascii=False, indent=1) + "\n")
    all_b03 = [e for v in ledger.values() for e in (v.get("drift") or []) if e.get("scope") == "B03"]
    summary = {}
    for e in all_b03:
        summary[e["status"]] = summary.get(e["status"], 0) + 1
    print(json.dumps({"per_demand": per, "b03_total": len(all_b03),
                      "b03_by_status": summary}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
