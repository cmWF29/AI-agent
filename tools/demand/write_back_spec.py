# -*- coding: utf-8 -*-
"""Back up YAML, apply spec-out/<id>.json to answers/gaps, verify, run the gate and record drift.

Usage
    python tools/demand/write_back_spec.py <id> [<id> ...] [--write]
                                        [--root PATH] [--ai-root PATH] [--selftest]

Rules from handover §4/§6 and pitfalls one and two
- Save versioned backups under <ai-root>/spec-out/_yaml-before/ before writing.
- Replace only answers and gaps. Preserve all other bytes.
- Require valid verified_by for non-na answers (expect:<n> / test:<f>::<fn> / state:<rel>::<sym>).
- Semantic questions (Q.term.*/Q.bound.*/Q.act.promise*/Q.act.reject*) need a specific state: line or symbol. Reject bare expect:1.
- For na supply value="na", na, by and at least one evidence item in JSON. Write only {na,by} to YAML.
- Run verify_spec_out.check and gate_demand_qa --only after writing. Roll back on either failure by default.
- Leave independent completion checks to mark_queue_done.py.
Delegate anchor validation to gate.resolve_anchor without making semantic judgments here.
"""
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _demand_common import default_root, prepare, selftest_ok  # noqa: E402
import verify_spec_out  # noqa: E402
import write_back_safe as safe  # noqa: E402

SEMANTIC = ("Q.term.", "Q.bound.", "Q.act.promise", "Q.act.reject")
USAGE = """usage: write_back_spec.py <id> [<id> ...] [--write]
                         [--root PATH] [--ai-root PATH] [--selftest]"""


def load_gate(root):
    spec = importlib.util.spec_from_file_location(
        "gate_demand_qa", os.path.join(str(root), "scripts", "gate_demand_qa.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def evidence_precheck(data, root):
    """Check evidence and structure like verify_spec_out without relying on old YAML questions."""
    problems = []
    for qid, row in (data.get("answers") or {}).items():
        if not isinstance(row, dict):
            problems.append("%s: expected an object" % qid)
            continue
        is_na = "na" in row
        if is_na:
            if not (str(row.get("na") or "").strip() and str(row.get("by") or "").strip()):
                problems.append("%s: na answer lacks na/by" % qid)
        val = str(row.get("value") or "").strip()
        if not val:
            problems.append("%s: empty value (use value=\"na\" for na)" % qid)
        evs = row.get("evidence")
        if evs in (None, [], {}):
            if not qid.startswith(SEMANTIC):
                problems.append("%s: contract or na question lacks evidence" % qid)
            continue
        if isinstance(evs, dict):
            evs = [evs]
        if not isinstance(evs, list):
            problems.append("%s: expected an evidence array" % qid)
            continue
        for ev in evs:
            if not isinstance(ev, dict):
                problems.append("%s: expected an evidence object" % qid)
                continue
            rel = str(ev.get("file") or "").replace("\\", "/")
            try:
                line = int(ev.get("line") or 0)
            except Exception:
                line = 0
            quote = str(ev.get("quote") or "")
            if not rel or line <= 0 or not quote.strip():
                problems.append("%s: incomplete evidence fields %r" % (qid, ev))
                continue
            if not rel.startswith("ai_new/"):
                problems.append("%s: file must start with ai_new/: %s" % (qid, rel))
                continue
            ap = os.path.join(str(root), rel)
            if not os.path.isfile(ap):
                problems.append("%s: missing file %s" % (qid, rel))
                continue
            lines = io.open(ap, encoding="utf-8", errors="replace").read().split("\n")
            if not (1 <= line <= len(lines)):
                problems.append("%s: line out of range %s:%d (%d lines)" % (qid, rel, line, len(lines)))
                continue
            if quote.strip() not in lines[line - 1]:
                problems.append("%s: quote mismatch at %s:%d “%s”"
                               % (qid, rel, line, quote.strip()[:30]))
    for d in data.get("drift") or []:
        if not isinstance(d, dict):
            problems.append("Expected a drift object")
            continue
        for k in ("question", "promise", "impl"):
            if not str(d.get(k) or "").strip():
                problems.append("drift lacks %s" % k)
        # Require verbatim evidence for drift with source locations too.
        rel = str(d.get("file") or "").replace("\\", "/")
        if rel:
            try:
                line = int(d.get("line") or 0)
            except Exception:
                line = 0
            quote = str(d.get("quote") or "")
            if not rel.startswith("ai_new/") or line <= 0 or not quote.strip():
                problems.append("Incomplete drift location %s:%s" % (rel, line))
            else:
                ap = os.path.join(str(root), rel)
                if not os.path.isfile(ap):
                    problems.append("Missing drift file %s" % rel)
                else:
                    lines = io.open(ap, encoding="utf-8", errors="replace").read().split("\n")
                    if not (1 <= line <= len(lines)):
                        problems.append("Drift line out of range %s:%d" % (rel, line))
                    elif quote.strip() not in lines[line - 1]:
                        problems.append("Drift quote mismatch at %s:%d “%s”" % (rel, line, quote.strip()[:30]))
    if data.get("gaps") is not None and not isinstance(data.get("gaps"), dict):
        problems.append("gaps must be an object")
    return problems


def indent_block(text, n=2):
    return "".join((" " * n + ln if ln.strip() else ln) for ln in text.splitlines(True))


def record_drift(did, data, ai_root):
    """Append drift to <ai-root>/drift-ledger.json while retaining the history."""
    led_path = os.path.join(str(ai_root), "drift-ledger.json")
    previous = safe._snapshot(led_path)
    led = safe.checked_json(previous) if previous is not None else {}
    row = {"drift": data.get("drift") or [], "gaps": data.get("gaps") or {}}
    old = led.get(did)
    if isinstance(old, dict) and all(old.get(k) == v for k, v in row.items()):
        return
    if old is not None and old != row:
        row["previous"] = old
    led[did] = row
    safe.store_json(led_path, led, previous)


ANCHOR_FORMS = (
    "  Choose one of three anchor formats and use a verbatim reference.\n"
    "    test:<case-file>::<function>     e.g. test:test_demand_closure_tickets.py::test_close_writes_status\n"
    "    state:<relative-path>::<symbol>  e.g. state:ai_new/modules/agent_tickets/private/_pure.py::closed_at\n"
    "    quote:<file>::<12+ characters>   e.g. quote:docs/requirements.md::工单关闭后不可再追加消息")


def _explain_anchor(qid, vb, why):
    """Explain the anchor defect, why it fails as evidence and how to replace it."""
    low = str(vb or "").strip().lower()
    if re.fullmatch(r"expect:\s*1", low):
        head = "Bare expect:1 selects the first expectation group without proving a field, error code or state"
    elif low in ("expect:true", "expect:200", "status:200", "http:200", "expect:ok"):
        head = "A universal assertion stays true even when the requirement changes"
    elif vb.startswith("state:") and not vb.split("::")[-1].strip():
        head = "An empty state symbol provides no evidence"
    elif vb.startswith("state:") and ("demands/" in vb or "docs/" in vb):
        head = "Self-reference to requirement YAML or docs. Cite implementation or tests"
    else:
        head = "Cannot resolve anchor: %s" % why
    return "%s invalid anchor %s -> %s\n%s\n  Do not rephrase expect:1, cite the requirement itself, delete questions or weaken criteria" % (
        qid, vb, head, ANCHOR_FORMS)


def _write_one(gate, did, root, ai_root, write=False):
    dem = os.path.join(str(root), "ai_new/modules/agent_common/demand_engine/data/demands")
    out_dir = os.path.join(str(ai_root), "spec-out")
    bak = os.path.join(out_dir, "_yaml-before")
    ypath = os.path.join(dem, did + ".yaml")
    jpath = os.path.join(out_dir, did + ".json")
    if not os.path.isfile(jpath):
        return False, "Missing output file %s" % jpath
    data = safe.checked_json(Path(jpath).read_bytes())

    if data.get('demand', did) != did:
        raise safe.Refused('wrong-demand', did, exit_code=2)
    pre = evidence_precheck(data, root)
    if pre:
        return False, "Preflight failed: " + "; ".join(pre[:10])

    raw = Path(ypath).read_bytes()
    doc, dups = safe.load_strict(raw.decode())
    if dups:
        return False, "duplicate-key %s" % dups
    rec = gate.load_record(ypath) if data.get('answers') else doc
    for qid, row in (data.get("answers") or {}).items():
        if not isinstance(row, dict) or "na" in row:
            continue
        vb = str(row.get("verified_by") or "").strip()
        if not vb:
            return False, "%s lacks verified_by" % qid
        why = gate.resolve_anchor(vb, rec)
        if why:
            return False, _explain_anchor(qid, vb, why)
        if qid.startswith(SEMANTIC) and vb.startswith("expect:"):
            return False, "%s requires a specific state: line or symbol under quality rule 2. Bare expect anchors are invalid for semantic questions" % qid

    updates = {}
    if data.get("answers"):
        updates["answers"] = data["answers"]  # Pass full answers to the shared plan so preflight sees every gap.
    if data.get("gaps"):
        updates["gaps"] = safe.merge_gaps((doc or {}).get("gaps"), data.get("gaps"))

    try:
        result = safe.write_one(ypath, updates, ("answers", "gaps"), write, bak, safe.sha_bytes(raw))
    except safe.Refused as exc:
        return False, "Write refused (%s): %s" % (exc.code, exc.detail)
    if not result["written"]:
        return True, "Preview changes %s (use --write to apply)" % (result["edits"] or "none")

    problems, _warns, stat = verify_spec_out.check(did, root, ai_root)
    if problems:
        return False, "Post-write verification failed: " + "; ".join(problems[:8])

    p = subprocess.run([sys.executable, os.path.join(str(root), "scripts", "gate_demand_qa.py"),
                        "--only", did], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    counts = gate.parse_summary(p.stdout)
    # §8.4 requires a passing gate with partial=0 and unspecified=0 for --mark to set done.
    # Partial answers retain gaps and block completion just like unspecified answers.
    # Fail closed if old or malformed gate output omits counts.
    gate_ok = (p.returncode == 0 and "GATE PASS" in p.stdout
               and counts is not None and counts["unspecified"] == 0
               and counts.get("partial", 0) == 0)
    if not gate_ok:
        # Forward gate stdout and stderr verbatim, including UNSPEC/PARTIAL lines.
        if p.stdout:
            print(p.stdout, end="")
        if p.stderr:
            print(p.stderr, end="", file=sys.stderr)
        if counts is None:
            return False, "Gate omitted answered/partial/na/unspecified counts. Cannot mark done"
        part_lines = [l for l in p.stdout.splitlines() if l.startswith("PARTIAL")]
        if counts.get("partial", 0) > 0:
            return False, "Gate reports partial=%d with remaining gaps. Cannot mark done: %s" % (
                counts["partial"], " | ".join(part_lines[:6]))
        unspec_lines = [l for l in p.stdout.splitlines() if l.startswith("UNSPEC")]
        return False, "Gate reports unspecified=%d. Cannot mark done: %s" % (
            counts["unspecified"], " | ".join(unspec_lines[:6]))

    record_drift(did, data, ai_root)
    return True, "OK answers=%d evidence=%d drift=%d gaps=%d" % (
        stat["答"], stat["证据"], stat["漂移"], stat["缺口"])


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix="d10-write-back-") as td:
        tmp = Path(td)
        src = tmp / "ai_new" / "x.py"
        src.parent.mkdir(parents=True)
        src.write_text("def f():\n    return 1\n", encoding="utf-8", newline="\n")
        data = {"answers": {"Q.x": {"value": "v", "evidence": [
            {"file": "ai_new/x.py", "line": 2, "quote": "return 1"}]}}}
        assert evidence_precheck(data, tmp) == []
        bad = dict(data)
        bad["answers"] = {"Q.x": {"value": "v", "evidence": [
            {"file": "ai_new/missing.py", "line": 1, "quote": "x"}]}}
        assert evidence_precheck(bad, tmp)
        assert safe.merge_answers({}, {"Q.a": {"value": "x"}, "Q.b": {"na": "n", "by": "b"}}) == {
            "Q.a": {"value": "x"}, "Q.b": {"na": "n", "by": "b"}}
    return selftest_ok("write_back_spec", "evidence preflight and answer rendering")


@safe.transactional
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    args, root, ai_root = prepare(argv, USAGE, selftest)
    safe.validate_cli(args, '--mark', '--keep-on-fail')
    ids = [a for a in args if not a.startswith("--")]
    mark = "--mark" in args
    keep = "--keep-on-fail" in args
    write = "--write" in args
    if mark or keep:
        print("Cannot bypass rollback or set done directly. Verify dispatch receipts with mark_queue_done.py")
        return 2
    if not ids:
        print("usage: write_back_spec.py <id> [<id> ...]")
        return 2
    gate = load_gate(root)
    bad = 0
    for did in ids:
        ok, msg = _write_one(gate, did, root, ai_root, write)
        print(("[PASS] " if ok else "[FAIL] ") + did + "  " + msg, flush=True)
        if not ok:
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
