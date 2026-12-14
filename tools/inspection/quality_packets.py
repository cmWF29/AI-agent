"""Export selected quality gaps through patrol's ordinary work assignments."""
import argparse
import json
import sys
from pathlib import Path

import yaml

if __package__:
    from . import patrol
else:
    import patrol
import quality  # patrol adds tools/demand to the import path


def work_id(did):
    return "work.quality." + did.split(":", 1)[0] + "." + patrol.pairing.sha(did)


def definition(record, gate, bank):
    rec = record.copy()
    errors = rec.pop("definition_errors", [])
    result = gate.evaluate_demand(rec, bank)
    reasons = [f"- DEFINITION {error}" for error in errors]
    questions = []
    for key, label in (("partial", "PARTIAL"), ("unspecified", "UNSPEC")):
        for item in result[key]:
            questions.append(item["qid"])
            why = " / ".join(filter(None, (item.get("gap"), item.get("why"))))
            reasons.append(f"- {label} {item['qid']} {why}")
    if not reasons:
        return None
    if not questions:
        # Patrol needs a bank question even for a definition-only repair.
        active = [q["id"] for q in bank if q.get("status", "active") == "active"]
        questions = ["Q.term.judge"] if "Q.term.judge" in active else active[:1]
        reasons.append("Definition only. The bank question below is a reference, not an open answer.")

    did, source = rec["id"], rec["source"]
    name = work_id(did)
    review = rec.get("review", f"{quality.REVIEWS}/{name}.yaml")
    inputs = [source["file"]]
    if "review" in rec:
        inputs.append(review)
    computed = {key: value for key, value in rec.get("answers", {}).items()
                if isinstance(value, dict) and value.get("origin") == "computed"}
    if computed:
        reasons.append("Recheck these machine observations against this exact selector. "
                       "Never copy them as reviewer decisions. Keep disputed answers open.")
        inputs.append("tools/demand/quality_facts.py")
        for key, value in sorted(computed.items()):
            reasons.append(f"- COMPUTED {key} {value['value']} [{value['verified_by']}]")
            inputs.append(value["verified_by"].split("::", 1)[0].removeprefix("quote:"))
            if value.get("registry_owner"):
                inputs.append(quality.REGISTRY)
        inputs = list(dict.fromkeys(inputs))
    runner = json.dumps(source["python_args"], ensure_ascii=False)
    quoted_id = did.replace("'", "''")
    return dict(
        id=name, inputs=inputs, questions=questions,
        purpose=f"Review only {did}\n- Source {source['file']}\n- Symbol {source['symbol'] or '(whole file)'}"
                f"\n- sha256 {source['sha256']}\n- cwd {source['cwd']} / python_args {runner}\n"
                + "\n".join(reasons),
        scope=f"Aside from patrol receipts, {'edit' if 'review' in rec else 'create'} only {review}. "
              "Read the assertions. Trace helpers only when a specific claim depends on them. "
              "Never edit source to pass. No target run is required. Avoid services and unsafe commands. "
              "`-m tools.demand.quality` runs tools/demand/quality.py. Runner arguments alone cannot prove "
              "a pass. A passing run covers only the executed checks.",
        acceptance=f"""Preserve valid decisions. Use UTF-8 YAML and verify the source before taking its hash.

```yaml
id: <exact quality ID above>
sha256: <record.source.sha256>
reason: <original intent>
reason_by: 'quote:<repo/path>::<verbatim text>'
check: <observable criterion>
on_failure: <response>
related: []  # dependency IDs, include an executable consumer for helpers
answers:
  <question ID>:
    value: <supported finding>
    verified_by: 'quote:<repo/path>::<verbatim text>'
    gap: <remaining uncertainty, only for partial answers>
```

Quote independent source text verbatim, at least {gate.evidence.MIN_QUOTE_CHARS} characters after trimming.
Never cite the review itself. Leave unknowns unanswered. Never invent N/A. Use na and by only
for an explicit exclusion quoted exactly from the demand body. Report path:line in the receipt.

```powershell
$target = '{quoted_id}'
py -3.13 -B scripts/gate_demand_qa.py --quality --explain $target
py -3.13 -B scripts/gate_demand_qa.py --quality --only $target
```

Use --explain for context. Return gap unless the --only audit passes and independent evidence supports closure.""")


def export(root, out, ids=(), kind=None, limit=None):
    if bool(ids) == bool(kind) or (kind and (limit is None or limit < 1)) or (ids and limit is not None):
        raise ValueError("Use --id ID or --kind gate|test with a positive --limit")
    bank = patrol.pairing.load_bank(root)
    gate = patrol.demand_questions.load_gate(root)
    records, errors = quality.load(root, gate, bank)
    if errors:
        raise ValueError("\n".join(errors))
    missing = set(ids) - records.keys()
    if missing:
        raise ValueError(f"Unknown quality IDs: {sorted(missing)}")
    targets = (sorted(d for d in records if d.startswith(kind + ":")) if kind else dict.fromkeys(ids))
    existing = patrol.definitions(out)
    retired, _ = patrol.lifecycle(out)
    pending = {}
    for did in targets:
        name = work_id(did)
        if "work" in retired or name in retired:
            if ids:
                print(f"{name}: retired")
            continue
        row = definition(records[did], gate, bank)
        if kind and not row:
            continue
        path = out / "definitions" / (name + ".yaml")
        task = out / "assignments" / (name + ".md")
        if path.exists():
            marker, _, body = patrol.read(path).partition("\n")
            if marker != "# quality_packets " + patrol.pairing.sha(body) or yaml.safe_load(body) != [existing.get(name)]:
                raise ValueError(f"Refusing to overwrite {path}")
        elif name in existing:
            raise ValueError(f"Conflicting definition for {name}")
        if task.exists():
            issued = patrol.issued_snapshot(task)
            if not issued or not path.exists():
                raise ValueError(f"Refusing to overwrite {task}")
            receipt = task.with_suffix(".preflight.json")
            preflight = json.loads(patrol.read(receipt)) if receipt.exists() else None
            if isinstance(preflight, dict) and preflight.get("snapshot") == issued:
                print(f"{name}: preserved active assignment")
                continue
        if row:
            patrol.assignment(root, row, bank)
        pending[name] = (path, task, row)
        if len(pending) == limit:
            break
    for name, (path, task, row) in pending.items():
        if row:
            body = yaml.safe_dump([row], allow_unicode=True, sort_keys=False)
            patrol.write(path, "# quality_packets " + patrol.pairing.sha(body) + "\n" + body)
        else:
            path.unlink(missing_ok=True)
        patrol.assign(root, out, only=name)
        print(task if task.exists() else f"{name}: no pending assignment")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--id", action="append", help="Exact quality ID. Repeat to select several.")
    mode.add_argument("--kind", choices=("gate", "test"))
    parser.add_argument("--limit", type=int, help="Required batch size for --kind.")
    parser.add_argument("--out", type=Path, default=patrol.HERE, help="Patrol directory (override for previews).")
    args = parser.parse_args()
    try:
        export(patrol.ROOT, args.out, args.id or (), args.kind, args.limit)
    except (ValueError, KeyError, OSError, yaml.YAMLError) as exc:
        sys.exit(str(exc))
