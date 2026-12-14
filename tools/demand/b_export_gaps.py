# -*- coding: utf-8 -*-
"""Export gaps for any batch after B02.

Usage
    python tools/demand/b_export_gaps.py --batch B03 --ids cloud-profile-list,cloud-profile-save,...
    python tools/demand/b_export_gaps.py --batch B03 --ids-from 3

Write <ai-root>/batches/<BATCH>-gaps.md using the B01/B02 columns.
  - <qid> | <ask> | <missing requirement statement> | <target field>
Read inputs without changing YAML. Get questions from demand_questions.py --json.
Share FIELD_RULES with b02_export_gaps.py and fail on unknown prefixes.
"""
import argparse
import io
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _demand_common import prepare, selftest_ok  # noqa: E402
import b02_export_gaps as base  # noqa: E402

USAGE = """usage: b_export_gaps.py --batch BATCH [--ids IDS | --ids-from N]
                         [--root PATH] [--ai-root PATH] [--selftest]"""


def ids_from_plan(batch, ai_root):
    plan = json.load(io.open(os.path.join(str(ai_root), "batch-plan.json"), encoding="utf-8"))
    num = int(str(batch).lstrip("Bb"))
    for item in plan.get("batches") or []:
        if int(item.get("batch")) == num:
            return list(item.get("ids") or [])
    raise SystemExit("Batch %s is missing from batch-plan.json" % batch)


def main(root, ai_root, args):
    batch = str(args.batch).upper()
    if args.ids:
        ids = [x.strip() for x in args.ids.split(",") if x.strip()]
    elif args.ids_from:
        ids = ids_from_plan(args.ids_from, ai_root)
    else:
        raise SystemExit("Supply --ids or --ids-from")

    lines = ["# %s gaps by question (unspecified / unknown)" % batch, ""]
    stats, missing = [], []
    for did in ids:
        path = os.path.join(str(ai_root), "spec-out", did + ".clarify.json")
        if not os.path.exists(path):
            missing.append(did)
            continue
        doc = json.load(io.open(path, encoding="utf-8"))
        answers = doc.get("answers") or {}
        gaps = doc.get("gaps") or {}
        asks = base.ask_map(did, root, ai_root)

        unknown = [q for q, v in answers.items() if isinstance(v, dict) and v.get("value") == "unknown"]
        na = [q for q, v in answers.items() if isinstance(v, dict) and v.get("value") == "na"]
        answered = len(answers) - len(unknown) - len(na)

        # Prefer the answer gap (including residual gaps under `10.2), then top-level gaps.
        ans_gaps = {q: v.get("gap") for q, v in answers.items()
                    if isinstance(v, dict) and str(v.get("gap") or "").strip()}
        for q, g in gaps.items():
            ans_gaps.setdefault(q, g)
        if set(unknown) - set(ans_gaps.keys()):
            raise SystemExit("%s has unknown answers without a gap: %s"
                             % (did, sorted(set(unknown) - set(ans_gaps.keys()))))
        for q in answers:
            if q not in asks:
                raise SystemExit("%s contains inactive question %s" % (did, q))
        for q, v in answers.items():
            if isinstance(v, dict) and v.get("value") == "na" and not str(v.get("by") or "").strip():
                raise SystemExit("%s question %s is na without a verbatim by excerpt" % (did, q))

        lines.append("## %s (%d questions / answered %d / na %d / unspecified %d / with gaps %d)"
                     % (did, len(answers), answered, len(na), len(unknown), len(ans_gaps)))
        for q in sorted(ans_gaps):
            gap = ans_gaps[q]
            lines.append("- %s | %s | %s | %s" % (q, asks[q], " ".join(str(gap).split()), base.field_of(q)))
        lines.append("")

        stats.append({"id": did, "questions": len(answers), "answered": answered,
                      "na": len(na), "unknown": len(unknown), "na_qids": sorted(na)})

    if missing:
        raise SystemExit("Missing clarify.json for %s" % ", ".join(missing))

    out_path = os.path.join(str(ai_root), "batches", batch + "-gaps.md")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    io.open(out_path, "w", encoding="utf-8", newline="\n").write("\n".join(lines).rstrip("\n") + "\n")
    report = {
        "output": out_path,
        "batch": batch,
        "demands": stats,
        "total_questions": sum(s["questions"] for s in stats),
        "total_answered": sum(s["answered"] for s in stats),
        "total_na": sum(s["na"] for s in stats),
        "total_unspecified": sum(s["unknown"] for s in stats),
    }
    io.open(os.path.join(str(ai_root), "batches", batch + "-gaps.stats.json"), "w",
            encoding="utf-8", newline="\n").write(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix="d10-b-export-") as td:
        work = Path(td)
        (work / "batch-plan.json").write_text(json.dumps({
            "batches": [{"batch": 3, "ids": ["demo-a", "demo-b"]}]
        }), encoding="utf-8", newline="\n")
        assert ids_from_plan("B03", work) == ["demo-a", "demo-b"]
    return selftest_ok("b_export_gaps", "read batch IDs from the batch plan")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, ai_root = prepare(argv, USAGE, selftest)
    ap = argparse.ArgumentParser(description="Export batch gaps")
    ap.add_argument("--batch", required=True)
    ap.add_argument("--ids", default="")
    ap.add_argument("--ids-from", default="")
    args = ap.parse_args(argv)
    main(root, ai_root, args)
    return 0


if __name__ == "__main__":
    sys.exit(cli())
