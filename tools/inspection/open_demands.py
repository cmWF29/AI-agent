"""Recompute closure from the working tree using only the supplied signed inputs."""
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
            raise ValueError(f"Duplicate receipt key {key}")
        data[key] = value
    return data


def _review_inputs(reviews, authority):
    if reviews is None and authority is None:
        return {}, None
    if reviews is None or authority is None:
        raise ValueError("Supply both review JSON and the authority public key.")
    data = json.loads(Path(reviews).read_text(encoding="utf8"), object_pairs_hook=_unique)
    key = Path(authority).read_text(encoding="utf8").strip()
    if not key or not isinstance(data, dict) or not all(isinstance(v, dict) for v in data.values()):
        raise ValueError("Supply a public key and reviews keyed by requirement and question.")
    return data, key


def _evaluate(rec, bank, decisions, reviews, key):
    ev = ledger.qa.evaluate_demand(rec, bank)
    counts = ledger.answer_counts(rec, bank, reviews, key, ev, decisions)
    details = counts["questions"]
    # The ledger nests exemption verdicts in review, outside top-level pending and rejected counts.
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
        actions.append("Check sources, questions and inheritance before recomputing.")
    c = row.get("counts", {})
    if c.get("unspecified") or c.get("partial"):
        actions.append("Complete missing answers, gaps and resolvable evidence anchors.")
    if c.get("rejected"):
        actions.append("Review rejections and counterexamples. Refer conflicting promises to their owner.")
    if c.get("unconfirmed_exemptions"):
        actions.append("Review the source and scope of each exemption independently.")
    if c.get("pending"):
        actions.append("The authorized reviewer must check decisions, examples, evidence and expiry before signing.")
    if c.get("need") and c.get("approved_exemptions") == c["need"]:
        actions.append("Review blanket exemptions with the owner. Acceptance needs positive evidence.")
    return actions


def collect(*, reviews=None, authority=None):
    """Use ledger paths for reviews and authority. Assume no independent receipts when omitted."""
    receipts, key = _review_inputs(reviews, authority)
    decisions = ledger.sv.load_decisions(ledger.ROOT)
    bank = ledger.load_bank()
    qids = [q.get("id") for q in bank]
    if any(not isinstance(q, str) or not q.strip() or q != q.strip() for q in qids) or len(set(qids)) != len(qids):
        raise ValueError("Question IDs must be unique, nonempty and trimmed.")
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
                raise ValueError("Source changed while reading.")
        except (OSError, ValueError, TypeError, AttributeError, yaml.YAMLError) as exc:
            gaps.append(f"{rel} could not determine activation or promise: {exc}")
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
            issues.append(f"Declared ID {declared!r} differs from the filename.")
        if ids[declared] > 1:
            issues.append(f"Duplicate declared ID {declared!r}")
        if rec.get("missing_inherit"):
            issues.append(f"Missing or cyclic inheritance {rec['missing_inherit']}")
        row = {"id": did, "path": rel, "sha256": digest, "issues": issues,
               "title": str(rec.get("title") or ""), "evidence": {}}
        try:
            row["promise"] = str((rec.get("expect") or {}).get("promise") or rec.get("description") or "")
            if not row["promise"].strip():
                issues.append("Missing promise or description")
            row.update(_evaluate(rec, bank, decisions, {} if issues else receipts.get(did, {}), key))
            totals.update(row["counts"])
            if not row["counts"]["need"]:
                issues.append("No applicable questions")
        except (OSError, ValueError, TypeError, AttributeError, KeyError, yaml.YAMLError) as exc:
            issues.append(f"Evaluation failed: {exc}")
        if issues:
            gaps.extend(f"{rel} {msg}" for msg in issues)
            row["status"] = "unverifiable"
        statuses[row["status"]] += 1
        records.append({k: v for k, v in row.items() if k not in ("questions", "evidence")})
        if row["status"] != "pass":
            row["next"] = _next(row)
            targets.append(row)
    if not records:
        gaps.append("No enabled requirements to inspect")
    return {
        "scope": "Enabled working tree demands/*.yaml assessed against active applicable questions and independently signed reviews.",
        "coverage": {"files": len(paths), "disabled": len(disabled), "enabled": len(records),
                     "unreadable": len(paths) - len(disabled) - len(records),
                     "passed": statuses["pass"], "open": len(targets), "statuses": dict(statuses),
                     "questions": dict(totals), "reviews_supplied": key is not None},
        "gaps": gaps, "targets": targets, "records": records, "disabled": disabled,
    }
