# -*- coding: utf-8 -*-
"""Merge <id>.clarify.json (without code) and <id>.verify.json (code review) into <id>.json.

Merge and check structure without making semantic decisions.
- Take answers only from requirement clarification.
- Take drift only from implementation verification.
- Combine clarification gaps with answers[].gap.
- Check question counts, values, explanations for unknown/na and sources for gaps.

Usage: python tools/demand/merge_spec.py <id> [<id> ...] [--write] [--root PATH] [--ai-root PATH]
"""
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

import write_back_safe as safe
import pairing

from _demand_common import prepare, selftest_ok  # noqa: E402

USAGE = """usage: merge_spec.py <id> [<id> ...] [--write] [--root PATH] [--ai-root PATH] [--selftest]"""


def load_gate(root):
    spec = importlib.util.spec_from_file_location(
        "gate_demand_qa", os.path.join(str(root), "scripts", "gate_demand_qa.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def question_ids(gate, did, root):
    dem = os.path.join(str(root), "ai_new/modules/agent_common/demand_engine/data/demands")
    path = Path(dem) / (did + '.yaml')
    _, dups = safe.load_strict(path.read_text(encoding='utf-8'))
    if dups:
        raise safe.Refused('duplicate-key', str(dups), dups, 2)
    rec = gate.load_record(str(path))
    bank_path = Path(root) / 'docs' / 'demand-question-bank.yaml'
    bank, dups = safe.load_strict(bank_path.read_text(encoding='utf-8'))
    if dups:
        raise safe.Refused('duplicate-key', str(dups), dups, 2)
    return pairing.need_ids(rec, bank['questions'], gate)


def dispatch_fields(clar, ver):
    """Carry matching dispatch inputs only. Authority is checked separately at completion."""
    fields = ('dispatch_id', 'inputs')
    if not any(key in row for row in (clar, ver) for key in fields):
        return {}
    ident = clar.get('dispatch_id')
    inputs = clar.get('inputs')
    if (not isinstance(ident, str) or not ident.strip() or not isinstance(inputs, dict)
            or not inputs or ident != ver.get('dispatch_id')
            or json.dumps(inputs, sort_keys=True) != json.dumps(ver.get('inputs'), sort_keys=True)):
        raise safe.Refused('dispatch-mismatch', 'Both outputs require complete and matching dispatch_id and inputs',
                           exit_code=2)
    return {'dispatch_id': ident, 'inputs': inputs}


def merge(did, root, ai_root, write=False):
    out_dir = os.path.join(str(ai_root), "spec-out")
    cpath = os.path.join(out_dir, did + ".clarify.json")
    vpath = os.path.join(out_dir, did + ".verify.json")
    problems = []
    if not os.path.isfile(cpath):
        return None, ["缺澄清产出 %s" % cpath]
    target = Path(out_dir) / (did + '.json')
    previous = safe._snapshot(target)
    if previous is not None:
        safe.checked_json(previous)
    clar = safe.checked_json(Path(cpath).read_bytes())
    ver = {}
    if os.path.isfile(vpath):
        ver = safe.checked_json(Path(vpath).read_bytes())
    else:
        problems.append("Missing verification output %s. Drift is empty. Reissue verification." % vpath)

    for source in (clar, ver):
        if source.get('demand', did) != did:
            raise safe.Refused('wrong-demand', did, exit_code=2)
    dispatch = dispatch_fields(clar, ver)
    gate = load_gate(root)
    want = question_ids(gate, did, root)
    answers = clar.get("answers") or {}
    missing = [q for q in want if q not in answers]
    extra = [q for q in answers if q not in want]
    if missing:
        problems.append("Clarification missing %d questions: %s" % (len(missing), ",".join(missing[:8])))
    if extra:
        problems.append("Clarification contains %d extra questions: %s" % (len(extra), ",".join(extra[:8])))

    gaps = dict(clar.get("gaps") or {})
    for qid, row in answers.items():
        if not isinstance(row, dict):
            problems.append("%s must be an object" % qid)
            continue
        val = str(row.get("value") or "").strip()
        if not val:
            problems.append("%s lacks value" % qid)
        if val == "unknown" and not str(row.get("gap") or gaps.get(qid) or "").strip():
            problems.append("%s has unknown without gap" % qid)
        if val == "na" and not (str(row.get("na") or "").strip() and str(row.get("by") or "").strip()):
            problems.append("%s has na without na/by" % qid)
        if row.get("gap") and qid not in gaps:
            gaps[qid] = str(row["gap"])
        if not row.get("verified_by"):
            problems.append("%s lacks verified_by" % qid)

    drift = ver.get("drift") or []
    for i, d in enumerate(drift):
        if not isinstance(d, dict):
            problems.append("drift[%d] must be an object" % i)
            continue
        if not str(d.get("kind") or "").strip():
            problems.append("drift[%d] requires kind (conflict/undeclared/missing)" % i)

    merged = {
        **dispatch,
        "demand": did,
        "promise": clar.get("promise") or {},
        "answers": answers,
        "drift": drift,
        "gaps": gaps,
        "verify": {"checked_files": ver.get("checked_files") or [], "notes": ver.get("notes") or ""},
    }
    if write and not problems:
        safe.store_json(target, merged, previous)
    return merged, problems


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix="d10-merge-spec-") as td:
        work = Path(td)
        missing, problems = merge("missing-demo", root, work)
        assert missing is None and problems and "缺澄清产出" in problems[0], problems
    issued = {'dispatch_id': 'A', 'inputs': {'bank': 'current'}}
    assert dispatch_fields({}, {}) == {}
    assert dispatch_fields(issued, issued) == issued
    for peer in ({}, dict(issued, dispatch_id='B'), dict(issued, inputs={'bank': 'old'})):
        try:
            dispatch_fields(issued, peer)
        except safe.Refused as exc:
            assert exc.code == 'dispatch-mismatch'
        else:
            raise AssertionError('Accepted an incomplete or stale dispatch')
    return selftest_ok('merge_spec', 'reject missing clarification output and check dispatch consistency')


@safe.transactional
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ids, root, ai_root = prepare(argv, USAGE, selftest)
    safe.validate_cli(ids)
    write = '--write' in ids
    ids = [did for did in ids if not did.startswith('--')]
    if not ids:
        print("usage: merge_spec.py <id> [...]")
        return 2
    bad = 0
    for did in ids:
        merged, problems = merge(did, root, ai_root, write)
        if merged is None:
            print("[FAIL] %s %s" % (did, problems[0]))
            bad += 1
            continue
        n = len(merged["answers"])
        kinds = {}
        for d in merged["drift"]:
            kinds[d.get("kind", "?")] = kinds.get(d.get("kind", "?"), 0) + 1
        flag = "FAIL" if problems else ("PASS" if write else "DRY")
        print("[%s] %-22s questions=%d drift=%d%s gaps=%d" %
              (flag, did, n, len(merged["drift"]),
               ("(" + ",".join("%s=%d" % (k, v) for k, v in sorted(kinds.items())) + ")") if kinds else "",
               len(merged["gaps"])))
        for p in problems[:8]:
            print("   ✗", p)
        if problems:
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
