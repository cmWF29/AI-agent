# -*- coding: utf-8 -*-
"""Check <ai-root>/spec-out/<id>.json for coverage, verbatim evidence and valid structure.

Usage
    python tools/demand/verify_spec_out.py api-snapshot archive-gc ...
    python tools/demand/verify_spec_out.py            # Check all outputs when no arguments are given.
"""
import io
import json
import os
import sys
import tempfile
from pathlib import Path

import pairing

from _demand_common import default_root, prepare, selftest_ok  # noqa: E402

BANNED = ["按配置判定", "合理的阈值", "统一即可", "视情况", "按需处理", "同上"]
SEMANTIC = ("Q.term.", "Q.bound.", "Q.act.promise", "Q.act.reject")
USAGE = """usage: verify_spec_out.py [<id> ...] [--root PATH] [--ai-root PATH] [--selftest]"""


def load_lines(path):
    return io.open(path, encoding="utf-8", errors="replace").read().split("\n")


def check(demand_id, root, ai_root):
    # Keep POSIX separators for directory constants and os.sep for the filename in messages.
    dem = root.as_posix().rstrip("/") + "/ai_new/modules/agent_common/demand_engine/data/demands"
    out = ai_root.as_posix().rstrip("/") + "/spec-out"
    ypath = dem + os.sep + demand_id + ".yaml"
    jpath = out + os.sep + demand_id + ".json"
    problems, warns = [], []
    if not os.path.isfile(jpath):
        return ["Missing output file %s" % jpath], [], {}
    try:
        import write_back_safe
        data = write_back_safe.checked_json(Path(jpath).read_bytes())
    except Exception as exc:
        return ["JSON parsing failed: %s" % exc], [], {}

    import fresh_queue
    gate = fresh_queue.load_gate(root)
    rec = gate.load_record(ypath)
    bank = pairing.load_bank(root)
    if not isinstance(data, dict) or not isinstance(data.get('answers'), dict):
        return ['Output lacks an answers mapping'], [], {}
    if data.get('demand') != demand_id or rec.get('id', demand_id) != demand_id:
        problems.append('Requirement identity mismatch')
    if rec.get('missing_inherit') or rec.get('enabled', True) is False:
        problems.append('Missing inheritance or disabled requirement')
    if any(not d or not d['effective'] for d in pairing.decision_inputs(rec, root).values()):
        problems.append('Missing or invalid decision')
    got_ans = data['answers']
    want = pairing.need_ids(rec, bank, gate)
    candidate = dict(rec, answers=got_ans, gaps=data.get('gaps') or {})
    evaluation = gate.evaluate_demand(candidate, bank)
    if not want or evaluation['need'] != want:
        problems.append('No applicable questions or followups changed. Reissue the assignment.')
    if evaluation['partial'] or evaluation['unspecified'] or candidate['gaps']:
        problems.append('Partial or pending answers, gaps or invalid anchors')
    got = list(got_ans.keys())
    missing = [q for q in want if q not in got_ans]
    extra = [q for q in got if q not in want]
    if missing:
        problems.append("Missing %d questions: %s" % (len(missing), ",".join(missing)))
    if extra:
        problems.append("Extra %d questions: %s" % (len(extra), ",".join(extra)))
    if got != want:
        warns.append("Question order differs from YAML (nonfatal)")

    cache, ev_n, ok_ev = {}, 0, 0
    for qid, row in got_ans.items():
        if not isinstance(row, dict):
            problems.append("%s: expected an object" % qid)
            continue
        if qid in evaluation['na']:
            continue
        val = row.get("value")
        if not isinstance(val, str) or not val.strip():
            problems.append("%s: empty value" % qid)
        else:
            for b in BANNED:
                if val.strip() == b or (len(val) < 8 and b in val):
                    problems.append("%s: value looks generic: %s" % (qid, val))
            if val.strip() == "无关":
                problems.append("%s: value contains only 无关" % qid)
        evs = row.get("evidence")
        if evs in (None, [], {}):
            if not qid.startswith(SEMANTIC):
                problems.append("%s: contract question lacks evidence" % qid)
            else:
                warns.append("%s: semantic question lacks evidence (allowed but weak)" % qid)
            continue
        if isinstance(evs, dict):
            evs = [evs]
        if not isinstance(evs, list):
            problems.append("%s: expected an evidence array" % qid)
            continue
        for ev in evs:
            ev_n += 1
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
            if not Path(ap).resolve().is_relative_to(root.resolve() / 'ai_new') or not os.path.isfile(ap):
                problems.append("%s: missing file %s" % (qid, rel))
                continue
            if rel not in cache:
                cache[rel] = load_lines(ap)
            lines = cache[rel]
            if not (1 <= line <= len(lines)):
                problems.append("%s: line out of range %s:%d (%d lines)" % (qid, rel, line, len(lines)))
                continue
            if quote.strip() == lines[line - 1].strip():
                ok_ev += 1
                continue
            window = "\n".join(lines[max(0, line - 2):line + 1])
            if quote.strip() in window:
                problems.append("%s: quote near but absent from line %d at %s:%d “%s”"
                                % (qid, line, rel, line, quote.strip()[:30]))
            else:
                dist = [i + 1 for i, l in enumerate(lines) if quote.strip() in l]
                problems.append("%s: quote mismatch at %s:%d “%s”%s"
                                % (qid, rel, line, quote.strip()[:30],
                                   (" (found on lines %s)" % dist[:3]) if dist else ""))

    drift = data.get("drift")
    if drift is None:
        problems.append("Missing drift field")
    elif not isinstance(drift, list):
        problems.append("Expected a drift array")
    else:
        for i, d in enumerate(drift):
            if not isinstance(d, dict):
                problems.append("drift[%d] must be an object" % i)
                continue
            for k in ("question", "promise", "impl"):
                if not str(d.get(k) or "").strip():
                    problems.append("drift[%d] lacks %s" % (i, k))

    gaps = data.get("gaps")
    if gaps is not None and not isinstance(gaps, dict):
        problems.append("gaps must be an object")

    stat = {"答": len(got), "题集": len(want), "证据": ev_n, "证据命中": ok_ev,
            "漂移": len(drift or []), "缺口": len(gaps or {})}
    return problems, warns, stat


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix="d10-verify-spec-") as td:
        tmp = Path(td)
        repo = tmp / "repo"
        work = tmp / "ai"
        dem = repo / "ai_new/modules/agent_common/demand_engine/data/demands"
        out = work / "spec-out"
        src = repo / "ai_new" / "x.py"
        dem.mkdir(parents=True)
        out.mkdir(parents=True)
        src.parent.mkdir(parents=True, exist_ok=True)
        (repo / "docs").mkdir()
        (repo / "docs/demand-question-bank.yaml").write_text(
            'questions: [{id: Q.a, base: true}]', encoding='utf8')
        for rel in ['scripts/gate_demand_qa.py', 'scripts/gate_semantics.py',
                    'scripts/evidence.py', 'tools/demand/pairing.py']:
            (repo / rel).parent.mkdir(exist_ok=True, parents=True)
            (repo / rel).write_bytes((root / rel).read_bytes())
        dem.joinpath("demo.yaml").write_text("id: demo\nanswers: {Q.a: {}}\n", encoding="utf-8", newline="\n")
        src.write_text("def f():\n    return 123456789\n", encoding="utf-8", newline="\n")
        out.joinpath("demo.json").write_text(json.dumps({
            "demand": "demo", "answers": {"Q.a": {"value": "v", "verified_by": "quote:ai_new/x.py::return 123456789", "evidence": [
                {"file": "ai_new/x.py", "line": 2, "quote": "return 123456789"}]}},
            "drift": [], "gaps": {},
        }, ensure_ascii=False), encoding="utf-8", newline="\n")
        problems, warns, stat = check("demo", repo, work)
        assert not problems, problems
        assert stat["证据命中"] == 1, stat
    return selftest_ok("verify_spec_out", "verbatim evidence and structure checks")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ids, root, ai_root = prepare(argv, USAGE, selftest)
    if not ids:
        out_dir = os.path.join(str(ai_root), "spec-out")
        ids = [n[:-5] for n in sorted(os.listdir(out_dir))
               if n.endswith(".json") and not n.startswith("_")]
    bad = 0
    for i in ids:
        problems, warns, stat = check(i, root, ai_root)
        flag = "PASS" if not problems else "FAIL"
        print("[%s] %-26s %s" % (flag, i, " ".join("%s=%s" % (k, v) for k, v in stat.items())))
        for p in problems[:40]:
            print("   ✗", p)
        if len(problems) > 40:
            print("   ✗ …%d issues total" % len(problems))
        for w in warns[:6]:
            print("   ! ", w)
        bad += 1 if problems else 0
    print("---- %d/%d failed" % (bad, len(ids)))
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
