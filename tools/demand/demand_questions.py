# -*- coding: utf-8 -*-
"""Print active questions and source files mapped from a requirement's do tree.

Usage
    python tools/demand/demand_questions.py <id>          # Human-readable text
    python tools/demand/demand_questions.py <id> --json  # Machine-readable output
    python tools/demand/demand_questions.py <id> --code  # Function scope from code_scope
    python tools/demand/demand_questions.py <id> --code --json  # Include scopes and platform keys

Use the same question set as scripts/gate_demand_qa.py without semantic judgment.
Apply applies, layer and followup rules. Keep followups active for unanswered prerequisites.
Workers may only read this output, the current YAML and the listed sources.

--code scope follows B01-fix I.1 and PROCESS-RULES.md §2/§3.
    Print only file:start-end func ranges from code_scope.scopes(rec). Exclude other functions
    in the same file and shared PLATFORM mechanisms from drift for this requirement.
"""
import glob
import importlib.util
import io
import json
import os
import sys
from pathlib import Path

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import code_scope  # noqa: E402
import pairing  # noqa: E402
from _demand_common import default_root, prepare, require_file, selftest_ok  # noqa: E402

ROOT = str(default_root())
DEM = os.path.join(ROOT, "ai_new/modules/agent_common/demand_engine/data/demands")
BANK = os.path.join(ROOT, "docs/demand-question-bank.yaml")
MODS = os.path.join(ROOT, "ai_new/modules")

USAGE = """usage: demand_questions.py <id> [--json] [--code] [--root PATH] [--ai-root PATH] [--selftest]"""


def load_gate(root=ROOT):
    spec = importlib.util.spec_from_file_location(
        "gate_demand_qa", os.path.join(str(root), "scripts", "gate_demand_qa.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def module_dir(cap, root=ROOT):
    head = (cap or "").split(".")[0].strip()
    if not head:
        return None
    mods = os.path.join(str(root), "ai_new", "modules")
    for sub in ("agent", "agent_common"):
        cand = os.path.join(mods, sub, head)
        if os.path.isdir(cand):
            return cand
    for cand in glob.glob(os.path.join(mods, "*", head)):
        if os.path.isdir(cand):
            return cand
    return None


def walk_caps(node, out):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in ("call", "send") and isinstance(v, str):
                out.append(v)
            walk_caps(v, out)
    elif isinstance(node, list):
        for x in node:
            walk_caps(x, out)


def source_files(rec, root=ROOT):
    caps = []
    walk_caps(rec.get("do") or [], caps)
    files, seen = [], set()
    for cap in caps:
        d = module_dir(cap, root)
        if not d or d in seen:
            continue
        seen.add(d)
        init = os.path.join(d, "__init__.py")
        if os.path.isfile(init):
            files.append(init)
        priv = os.path.join(d, "private")
        if os.path.isdir(priv):
            for name in sorted(os.listdir(priv)):
                if name.endswith(".py"):
                    files.append(os.path.join(priv, name))
    return [os.path.relpath(f, root).replace("\\", "/") for f in files]


def _mention_keywords_unused(bank):
    """Legacy list of X terms from applies_to: mentions:X. The gate reads the body alone.
    Do not inject these terms, which may occur only in answers."""
    kws = set()
    for q in bank:
        for pred in q.get("applies_to") or []:
            if pred.startswith("mentions:") and len(pred) > len("mentions:"):
                kws.add(pred.split(":", 1)[1])
    return kws


def active_questions(gate, rec, root=ROOT):
    """Use pairing.pairs for active questions across the gate and queue.

    Return (layers, routes, active questions, all pairs). Each exclusion carries its reason
    (status / applies / layer / followup) for consistent scheduling, display and QA.
    """
    bank_path = os.path.join(str(root), "docs", "demand-question-bank.yaml")
    bank = yaml.safe_load(io.open(bank_path, encoding="utf-8").read())["questions"]
    rs = gate.routes(rec.get("do"))
    layers = gate.demand_layers(rec, rs)
    rows = pairing.pairs(rec, bank, gate)
    by_id = {str(q.get("id")): q for q in bank}
    out = [by_id[row["qid"]] for row in rows if row["included"]]
    return layers, rs, out, rows


def selftest(root: Path, ai_root: Path) -> int:
    require_file(root / "scripts" / "gate_demand_qa.py", "gate script")
    require_file(root / "docs" / "demand-question-bank.yaml", "question bank")
    gate = load_gate(root)
    for name in ("routes", "applies", "in_layer", "followup_active", "demand_layers", "load_record"):
        assert callable(getattr(gate, name, None)), name
    assert code_scope.selftest(root, ai_root) == 0
    return selftest_ok("demand_questions", "load gate, question bank and code_scope")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, _ai_root = prepare(argv, USAGE, selftest)
    if len(argv) < 1:
        print("usage: demand_questions.py <id> [--json] [--code]")
        return 2
    did = argv[0]
    as_json = "--json" in argv
    with_code = "--code" in argv
    gate = load_gate(root)
    ypath = os.path.join(str(root), "ai_new/modules/agent_common/demand_engine/data/demands", did + ".yaml")
    # Match the gate by flattening what/how into do/expect before merging inheritance.
    # Reversing this order could omit questions by changing the layers or routes.
    rec = gate.load_record(ypath, os.path.dirname(ypath))
    _, missing = gate.merge_inherit(
        yaml.safe_load(io.open(ypath, encoding="utf-8")) or {}, os.path.dirname(ypath))
    if missing:
        print("# Warning: missing inherited requirements %s will fail the gate" % ",".join(missing),
              file=sys.stderr)
    layers, rs, qs, pair_rows = active_questions(gate, rec, root)
    files = source_files(rec, root) if with_code else []
    scopes = code_scope.scopes(rec, root) if with_code else []

    if as_json:
        payload = {
            "demand": did,
            "layers": sorted(layers),
            "routes": rs,
            "inputs": pairing.inputs_digest(rec, pairing.load_bank(root), gate),
            "excluded": {r["qid"]: r["exclusion"] for r in pair_rows if not r["included"]},
            "need": [r["qid"] for r in pair_rows if r["included"]],
            "questions": [{
                "id": q["id"],
                "layer": q.get("layer"),
                "ask": q.get("ask"),
                "answer_shape": q.get("answer_shape"),
                "bad": q.get("bad"),
            } for q in qs],
        }
        if with_code:
            # Retain source_files for compatibility. Use scopes for function boundaries.
            payload["source_files"] = files
            payload["scopes"] = scopes
            payload["platform"] = [
                {"name": name, "description": desc} for name, desc in code_scope.PLATFORM
            ]
            payload["scope_rule"] = (
                "Review only the function bodies in scopes (file:start-end func). "
                "Exclude other functions in the same file from this requirement. "
                "Record shared platform behavior once at platform level and exclude it from local drift."
            )
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return 0

    print("# %s  layers=%s  routes=%s" % (did, sorted(layers), rs))
    print("## %d active questions (ID / prompt / expected answer / invalid answer)" % len(qs))
    dropped = [r for r in pair_rows if not r["included"]]
    if dropped:
        print("## %d excluded questions with reasons" % len(dropped))
        for r in dropped:
            print("  - %s  %s" % (r["qid"], r["exclusion"]))
    for q in qs:
        print("- %s [%s]" % (q["id"], ",".join(q.get("layer") or ["common"])))
        print("  Prompt: %s" % str(q.get("ask") or "").replace("\n", " "))
        print("  Expected answer: %s" % str(q.get("answer_shape") or "—").replace("\n", " "))
        print("  Invalid answer: %s" % str(q.get("bad") or "—").replace("\n", " "))
    if with_code:
        print("## Requirement scope (file:start-end func)")
        print("Review only these function bodies. Exclude code outside these ranges from drift even in the same file.")
        if scopes:
            print("%d function scopes (route to registered handler to calls within the package)" % len(scopes))
            for s in scopes:
                via = s.get("via") or ""
                tail = "  via=%s" % via if via and via != s["route"] else ""
                print("  %s:%s-%s %s  (route=%s)%s" % (
                    s["file"], s["start"], s["end"], s["func"], s["route"], tail))
        else:
            print("  No function scope resolved. Check do routes and register names.")
        print("## Shared framework services (record once at platform level, exclude from local drift)")
        for name, desc in code_scope.PLATFORM:
            print("  - %s：%s" % (name, desc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
