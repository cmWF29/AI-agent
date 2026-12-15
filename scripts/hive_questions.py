"""Review Hive's staged questions and publish only explicitly selected proposals."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile

import yaml


def inquiry_series(root, domains, requested=(), *, include_catalog=True):
    """Bind original English prompts, their conditions and source references to a project."""
    design = yaml.safe_load((root / "docs/design-questions.yaml").read_bytes())
    catalog, tree = design["catalog"], design["interview"]
    unknown = set(domains) - design["domains"].keys()
    if unknown:
        raise ValueError(f"Unknown question domains: {sorted(unknown)}")
    active = yaml.safe_load((root / "docs/demand-question-bank.yaml").read_bytes())
    retired = {q["id"] for q in active["questions"] if q.get("status", "active") != "active"}
    selected = {}
    visiting = set()

    def include(key):
        if key in visiting:
            raise ValueError("Circular interview question: " + key)
        if key in selected:
            return
        visiting.add(key)
        item = tree[key]
        condition = item.get("when")
        if condition:
            include(condition[0])
        refs = [r for r in item.get("sources", []) if r not in retired]
        background = " ".join(dict.fromkeys(catalog[r]["background"] for r in refs))
        entry = dict(id="I." + key, ask=item["ask"], scope=item["scope"], group=item["label"],
                     raised_while=background or item["label"] + " at " + item["scope"] + " scope.",
                     kind=item["kind"], refs=refs, domains=item["domain_labels"])
        if condition:
            entry["when"] = ["I." + condition[0], condition[1]]
        selected[key] = entry
        visiting.remove(key)

    for key, item in tree.items():
        if set(item["domain_labels"]).intersection(domains):
            include(key)
    records = list(selected.values())
    if include_catalog:
        selectors = {"has_view": "view", "has_write": "writes", "route_like:logs.*": "logging"}
        for key, item in catalog.items():
            if key in retired:
                continue
            entry = dict(id=key, ask=item["ask"], raised_while=item["background"],
                         scope=item["layer"], group="Design", origin=item["raised_while"],
                         selectors=item["applies_to"])
            conditions = [selectors[s] for s in item["applies_to"] if s in selectors]
            if len(conditions) == 1 and conditions[0] in selected and len(item["applies_to"]) == 1:
                entry["when"] = ["I." + conditions[0], True]
            records.append(entry)
    return dict(domains=sorted(domains), requested=list(requested), records=records)


def project_inquiry(root):
    domains = yaml.safe_load((root / "docs/design-questions.yaml").read_bytes())["domains"]
    profile = inquiry_series(root, domains)
    profile["domains"] = []
    return profile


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
