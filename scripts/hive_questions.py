"""Review Hive's staged questions and publish only explicitly selected proposals."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile

import yaml


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inspect_proposal(session):
    nodes = session["todos"]
    if (session["meta"]["role_state"] != "completed" or any(n["status"] != "done" for n in nodes)
            or session["meta"]["retrieval"]["skill"]["id"] != "question-bank"):
        raise ValueError("Review only a completed question-bank procedure.")
    proposal = nodes[-1]["result"]
    if (nodes[-1].get("tool") != "stage_questions" or proposal["ticket"] != session["ticket"]
            or proposal["status"] != "awaiting_review"):
        raise ValueError("Expected a pending proposal for this ticket.")
    reviews = [n["result"] for n in nodes if n.get("step") == "critique"]
    for item, check in zip(proposal["questions"], reviews, strict=True):
        if (check["ask"] != item["ask"] or not all(check.get(k) for k in ("failure", "control", "limitation"))
                or not re.fullmatch(r"P\.[a-z0-9.-]+", item["id"])):
            raise ValueError("Missing counterexample or inconsistent proposal.")
    return proposal["questions"], reviews


def review(bank_path, session_path, selection, expected):
    raw = bank_path.read_bytes()
    evidence = session_path.read_bytes()
    bank = yaml.safe_load(raw)
    rows, checks = inspect_proposal(json.loads(evidence))
    current = bank["questions"]
    version = digest(raw + evidence)
    if not selection:
        return dict(review=version, proposals=rows, checks=checks)
    if expected != version:
        raise ValueError("Bank or proposal changed. Review again.")
    chosen = [q for q in rows if q["id"] in selection]
    if len(chosen) != len(selection) or set(selection) != {q["id"] for q in chosen}:
        raise ValueError("Select unique question IDs from this proposal.")
    for key in ("id", "ask"):
        values = [q[key].strip().casefold() for q in current + chosen]
        if len(set(values)) != len(values):
            raise ValueError("Resolve duplicate " + key)
    for item in chosen:
        if not all(item.get(k) for k in ("machine", "human", "agent", "raised_while", "refs", "applies_to")):
            raise ValueError("Incomplete record " + item["id"])
    text = re.sub(r"(?m)^version: \d+$", "version: " + str(bank["version"] + 1), raw.decode().replace("\r\n", "\n"))
    addition = yaml.safe_dump(chosen, sort_keys=False, allow_unicode=True, width=108)
    content = text.rstrip() + "\n" + "".join("  " + line for line in addition.splitlines(True))
    if yaml.safe_load(content) != dict(bank, version=bank["version"] + 1, questions=current + chosen):
        raise ValueError("Review the bank structure before publishing.")
    with tempfile.NamedTemporaryFile(dir=bank_path.parent, delete=False) as out:
        out.write(content.encode())
    pending = Path(out.name)
    try:
        if bank_path.read_bytes() != raw:
            raise ValueError("Bank changed while reviewing.")
        pending.replace(bank_path)
    finally:
        pending.unlink(missing_ok=True)
    return dict(review=version, accepted=selection, version=bank["version"] + 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("session", type=Path)
    parser.add_argument("--bank", type=Path, default=Path("ai_new/modules/agent/todos/data/questions.yaml"))
    parser.add_argument("--accept", nargs="+")
    parser.add_argument("--review")
    args = parser.parse_args()
    print(json.dumps(review(args.bank, args.session, args.accept, args.review), indent=2))
