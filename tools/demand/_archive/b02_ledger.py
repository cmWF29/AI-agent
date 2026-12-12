# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\b02_ledger.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：write_back_spec.py（常规 drift 追加）；批次裁决脚本仅供追溯

# -*- coding: utf-8 -*-
"""B02 台账归并：把六条 verify 产物的 drift 追加进 E:\\AI\\drift-ledger.json。

状态裁决（组织者口径，逐条给理由，不按条数预期）：
  needs-fix          实现不满足需求已逐字声明的承诺 -> 记 open，进后续修复批
  needs-requirement  实现做了需求未声明的事 / 需求未声明，通用原则不能当需求 -> 挂 B02-gaps.md
  false-positive-scope 落进作用域的通用层实现物，与本报需求声明物不是同一物 -> 不记
只读 verify 产物，不改任何 yaml；写台账前先备份 drift-ledger.json.b02-before。
"""
import io
import json
import os
import shutil

ROOT = r"E:\AI"
LEDGER = os.path.join(ROOT, "drift-ledger.json")
BACKUP = LEDGER + ".b02-before"

SOURCES = {
    "cloud-audit-list": "cloud-audit-list.verify2.json",
    "cloud-configure": "cloud-configure.verify2.json",
    "cloud-connection-test": "cloud-connection-test.verify2.json",
    "cloud-probe-roundtrip": "cloud-probe-roundtrip.verify2.json",
    "cloud-profile-delete": "cloud-profile-delete.verify.json",
    "cloud-profile-get": "cloud-profile-get.verify.json",
}

# (id, file 片段, line, 判定键) -> (status, reason, gap_qid)
DECISIONS = [
    # cloud-audit-list：需求只声明「只读、谁/何时/改了什么/结果与原因、不含凭证」
    ("cloud-audit-list", "__init__.py", 758, "default-limit",
     ("needs-requirement",
      "需求正文（L3/L10-12/L19-20）只声明 limit 由 input.limit 传入与返回条目不含凭证，未声明缺省 limit 的取值、来源与可改性；实现给了缺省 50 属未声明行为，按「需求未声明即缺口」登记。",
      "Q.default.silent")),
    ("cloud-audit-list", "__init__.py", 768, "truncate",
     ("needs-requirement",
      "需求未声明返回条数上限、超限是截断/分页/全量，也未声明调用方如何知晓被截断；实现 rows[-limit:] 的截断策略在需求中无对应声明，属需求缺口而非实现违背承诺。",
      "Q.bound.list")),
    ("cloud-audit-list", "__init__.py", 768, "order",
     ("needs-requirement",
      "需求未声明审计条目的排序键、升降序与键相同时次序；实现按文件追加顺序返回，属需求未声明的默认行为。",
      "Q.bound.sort")),
    ("cloud-audit-list", "__init__.py", 767, "reshape",
     ("needs-fix",
      "需求 L3 逐字声明审计条目要覆盖「谁、何时、改了什么、结果与原因」，实现把 json_decode 出的原始对象直接 append 返回，未成形为 actor/at/action/result/reason 字段，属实现未满足已声明承诺。",
      None)),
    ("cloud-audit-list", "__init__.py", 766, "swallow",
     ("needs-requirement",
      "需求未声明审计行解码失败时的处置（跳过/报错/计入异常）；实现静默跳过，属需求未声明。",
      "Q.fail.silent")),
    ("cloud-audit-list", "__init__.py", 767, "credential",
     ("needs-fix",
      "需求 L3 与 L20 逐字声明「不含凭证」「条目不含凭证」，实现未做任何凭证字段剔除或出参校验，属实现未满足已声明承诺。",
      None)),
    # cloud-connection-test：「不落盘」指探活结果，不是凭证密封层的主密钥
    ("cloud-connection-test", "_seal.py", 138, "seal-key",
     ("false-positive-scope",
      "需求 L3「不落盘」的宾语是探活结果（L3「结果写审计」对照），而该行是凭证密封层在缺失主密钥时原子写入密钥文件，属 agent/cloud 通用密封设施，不是本需求的探活结果；闭包把 _seal 拉进作用域导致的越界判定，不记为本条 drift。",
      None)),
    # cloud-probe-roundtrip：异常路径不补删探针，违背已声明的「用后即删」
    ("cloud-probe-roundtrip", "__init__.py", 357, "probe-cleanup",
     ("needs-fix",
      "promise（L22）逐字声明探针用后即删；配合 L3「真实往返」，实现正常路径 L347 delete，但 put 成功后 get/delete 抛三类异常时直接进 L357 只审计返回，无 finally 补删，异常与中断路径下探针可能残留远端，属实现未满足已声明承诺。",
      None)),
]


CANDIDATE_KEYS = set()


def pick(drift, line):
    """多条 drift 同文件同行时，按 impl/question 文本分派判定键。"""
    text = (drift.get("impl") or "") + (drift.get("question") or "") + (drift.get("promise") or "")
    lowered = text.lower()
    rules = [
        ("default-limit", ("默认", "缺省")),
        ("truncate", ("截断",)),
        ("order", ("排序", "倒序", "时间序")),
        ("reshape", ("成形", "at/actor", "字段成形", "未成形")),
        ("credential", ("凭证", "脱敏", "剔除")),
        ("swallow", ("吞", "跳过")),
        ("seal-key", ("密钥",)),
        ("probe-cleanup", ("补删", "残留", "finally")),
    ]
    hits = [key for key, words in rules if any(w in text or w in lowered for w in words)]
    # 同一行可能有两条 drift（如 audit-list 767 的「字段成形」与「凭证剔除」），取能对上判定表的那条
    for key in hits:
        if (drift.get("_did"), line, key) in CANDIDATE_KEYS:
            return key
    if len(hits) == 1:
        return hits[0]
    raise SystemExit("无法裁决的 drift（无判定键）：%r @ %s:%s hits=%s" % (drift.get("kind"), drift.get("file"), line, hits))


def main():
    if not os.path.exists(BACKUP):
        shutil.copy2(LEDGER, BACKUP)

    ledger = json.load(io.open(LEDGER, encoding="utf-8"))
    table = {(i, f, ln, k): v for (i, f, ln, k, v) in DECISIONS}
    CANDIDATE_KEYS.clear()
    CANDIDATE_KEYS.update({(i, ln, k) for (i, f, ln, k, v) in DECISIONS})

    added = []
    for did, fname in SOURCES.items():
        path = os.path.join(ROOT, "spec-out", fname)
        if not os.path.exists(path):
            added.append({"id": did, "status": "no-verify-artifact", "path": path})
            continue
        doc = json.load(io.open(path, encoding="utf-8"))
        drifts = doc.get("drift") or []
        entries = []
        for d in drifts:
            file_ = d.get("file") or ""
            line = d.get("line")
            d["_did"] = did
            key = pick(d, line)
            file_piece = next((x[1] for x in DECISIONS if x[0] == did and x[1] in file_), None)
            if file_piece is None:
                raise SystemExit("%s 的 drift 文件不在判定表: %s" % (did, file_))
            dec = table.get((did, file_piece, line, key))
            if dec is None:
                raise SystemExit("%s 的 drift 无判定: %s:%s %s" % (did, file_, line, key))
            status, reason, gap_qid = dec
            row = {
                "kind": d.get("kind"),
                "question": d.get("question"),
                "promise": d.get("promise"),
                "impl": d.get("impl"),
                "file": file_,
                "line": line,
                "quote": d.get("quote"),
                "severity": d.get("severity"),
                "status": status,
                "reason": reason,
                "scope": "B02",
                "source": "spec-out/" + fname,
            }
            if gap_qid:
                row["gap_ref"] = "E:/AI/batches/B02-gaps.md#" + did
                row["gap_qid"] = gap_qid
            entries.append(row)

        existing = ledger.get(did) or {}
        old = existing.get("drift") or []
        b02_old = [x for x in old if x.get("scope") != "B02"]
        existing["drift"] = b02_old + entries
        existing["batch"] = existing.get("batch") or "B02"
        ledger[did] = existing
        added.append({
            "id": did, "source": fname, "drift": len(entries),
            "by_status": {s: sum(1 for e in entries if e["status"] == s)
                          for s in sorted({e["status"] for e in entries})},
        })

    io.open(LEDGER, "w", encoding="utf-8", newline="\n").write(
        json.dumps(ledger, ensure_ascii=False, indent=1) + "\n")

    all_b02 = [e for k, v in ledger.items() for e in (v.get("drift") or []) if e.get("scope") == "B02"]
    summary = {}
    for e in all_b02:
        summary[e["status"]] = summary.get(e["status"], 0) + 1
    print(json.dumps({"per_demand": added, "b02_total": len(all_b02), "b02_by_status": summary},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
