"""从工作树重算需求闭合度。只读，签名输入须由调度者提供。"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts import gen_demand_ledger as ledger  # noqa: E402


def _unique(items):
    data = {}
    for key, value in items:
        if key in data:
            raise ValueError(f"重复回执键 {key}")
        data[key] = value
    return data


def _review_inputs(reviews, authority):
    if reviews is None and authority is None:
        return {}, None
    if reviews is None or authority is None:
        raise ValueError("须同时提供独立回执 JSON 和调度岗公钥文件")
    data = json.loads(Path(reviews).read_text(encoding="utf8"), object_pairs_hook=_unique)
    key = Path(authority).read_text(encoding="utf8").strip()
    if not key or not isinstance(data, dict) or not all(isinstance(v, dict) for v in data.values()):
        raise ValueError("需要非空公钥和按需求、题号索引的回执")
    return data, key


def _evaluate(rec, bank, decisions, reviews, key):
    ev = ledger.qa.evaluate_demand(rec, bank)
    counts = ledger.answer_counts(rec, bank, reviews, key, ev, decisions)
    details = counts["questions"]
    # 台账将豁免结论嵌在 review，不计入顶层的 pending/rejected。
    groups = {
        "unspecified": [q["qid"] for q in ev["unspecified"]],
        "partial": [q["qid"] for q in ev["partial"]],
        "pending": [], "unconfirmed_exemptions": [], "rejected": [],
        "approved_exemptions": [], "semantic": [],
    }
    evidence = {q["qid"]: {k: v for k, v in q.items() if k != "qid" and v}
                for q in ev["unspecified"] + ev["partial"]}
    for qid, result in details.items():
        entry = evidence.setdefault(qid, {})
        answer = (rec.get("answers") or {}).get(qid)
        if isinstance(answer, dict) and answer.get("verified_by"):
            entry["anchor"] = str(answer["verified_by"])
        verdict = result.get("review", result)
        state = verdict["state"]
        exempt = result["state"] == "exempt"
        if exempt:
            entry["by"] = str(result["by"])
        if state == "rejected":
            groups["rejected"].append(qid)
        elif state == "pending-adjudication":
            groups["unconfirmed_exemptions" if exempt else "pending"].append(qid)
        elif state == "semantic-pass":
            groups["approved_exemptions" if exempt else "semantic"].append(qid)
        if verdict.get("reasons"):
            entry["reasons"] = verdict["reasons"]
        if reviews.get(qid):
            entry["receipt_sha"] = ledger.sv.proof.digest(reviews[qid])
    need = len(ev["need"])
    if not rec.get("answers"):
        status = "unimplemented"
    elif groups["partial"] or groups["unspecified"]:
        status = "blocked"
    elif groups["rejected"]:
        status = "contested"
    elif ledger.complete(counts, need):
        status = "pass"
    else:
        status = "structural-pass"
    stats = {"need": need, "answered": len(ev["answered"]), "excluded": len(ev["excluded"]),
             "exemption": counts["exemption"], "references": counts["total"],
             "unique": len(counts["unique"]), "verified": counts["verified"],
             **{k: len(v) for k, v in groups.items()}}
    return {"status": status, "counts": stats, "questions": groups,
            "evidence": {"answers": evidence, "excluded": ev["excluded"]}}


def _next(row):
    actions = []
    if row["issues"]:
        actions.append("维护者核对来源、题集和继承，修复后重算")
    c = row.get("counts", {})
    if c.get("unspecified") or c.get("partial"):
        actions.append("答复岗补齐欠答、剩余缺口及可定位锚点")
    if c.get("rejected"):
        actions.append("独立岗复查驳回依据和反例，承诺冲突交需求负责人裁决")
    if c.get("unconfirmed_exemptions"):
        actions.append("独立岗逐题核对豁免原文及适用范围")
    if c.get("pending"):
        actions.append("独立岗对照承诺和有效决定，给出正反例、证据及失效条件并签署")
    if c.get("need") and c.get("approved_exemptions") == c["need"]:
        actions.append("需求负责人复核全豁免范围，缺少正向语义证据不能通过")
    return actions


def collect(*, reviews=None, authority=None):
    """reviews/authority 与台账参数同为路径。未提供时从零份独立回执开始。"""
    receipts, key = _review_inputs(reviews, authority)
    decisions = ledger.sv.load_decisions(ledger.ROOT)
    bank = ledger.load_bank()
    qids = [q.get("id") for q in bank]
    if any(not isinstance(q, str) or not q.strip() or q != q.strip() for q in qids) or len(set(qids)) != len(qids):
        raise ValueError("题库题号为空、含首尾空格或重复，无法逐题核对")
    base = Path(ledger.DEM)
    paths = sorted(base.glob("*.yaml"))
    gaps, disabled, records, targets = [], [], [], []
    sources = []
    for path in paths:
        rel = path.relative_to(ledger.ROOT).as_posix()
        try:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            rec = ledger.qa.load_record(str(path))
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError("读取期间源文件已变化")
        except (OSError, ValueError, TypeError, AttributeError, yaml.YAMLError) as exc:
            gaps.append(f"{rel} 无法判定启用状态或承诺：{exc}")
            continue
        if rec.get("enabled", True) is False:
            disabled.append(path.stem)
            continue
        sources.append((path.stem, rel, digest, rec))

    ids = Counter(str(rec.get("id") or "") for _, _, _, rec in sources)
    totals, statuses = Counter(), Counter()
    for did, rel, digest, rec in sources:
        declared = str(rec.get("id") or "")
        issues = []
        if declared != did:
            issues.append(f"声明 ID {declared!r} 与文件名不符")
        if ids[declared] > 1:
            issues.append(f"重复声明 ID {declared!r}")
        if rec.get("missing_inherit"):
            issues.append(f"继承缺失或循环 {rec['missing_inherit']}")
        row = {"id": did, "path": rel, "sha256": digest, "issues": issues,
               "title": str(rec.get("title") or ""), "evidence": {}}
        try:
            row["promise"] = str((rec.get("expect") or {}).get("promise") or rec.get("description") or "")
            if not row["promise"].strip():
                issues.append("缺少承诺或描述")
            row.update(_evaluate(rec, bank, decisions, {} if issues else receipts.get(did, {}), key))
            totals.update(row["counts"])
            if not row["counts"]["need"]:
                issues.append("没有适用题")
        except (OSError, ValueError, TypeError, AttributeError, KeyError, yaml.YAMLError) as exc:
            issues.append(f"无法完成评估：{exc}")
        if issues:
            gaps.extend(f"{rel} {msg}" for msg in issues)
            row["status"] = "unverifiable"
        statuses[row["status"]] += 1
        records.append({k: v for k, v in row.items() if k not in ("questions", "evidence")})
        if row["status"] != "pass":
            row["next"] = _next(row)
            targets.append(row)
    if not records:
        gaps.append("没有可巡检的启用需求")
    return {
        "scope": "当前工作树 demands/*.yaml 中启用的需求，按活跃适用题及独立签名回执判定",
        "coverage": {"files": len(paths), "disabled": len(disabled), "enabled": len(records),
                     "unreadable": len(paths) - len(disabled) - len(records),
                     "passed": statuses["pass"], "open": len(targets), "statuses": dict(statuses),
                     "questions": dict(totals), "reviews_supplied": key is not None},
        "gaps": gaps, "targets": targets, "records": records, "disabled": disabled,
    }
