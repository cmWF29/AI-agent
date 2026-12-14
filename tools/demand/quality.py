"""Static quality demand discovery. A separate CLI runs one explicitly selected unittest."""
from __future__ import annotations

import ast
import importlib.util
import re
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import yaml

REGISTRY = "scripts/governance-registry.yaml"
CHECKS = "ai_new/modules/agent_test/data/checks.yaml"
DEMANDS = "ai_new/modules/agent_common/demand_engine/data/demands"
PRIVATE = "ai_new/modules/agent_test/private"
REVIEWS = "tools/demand/quality"
FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)
MUTATION_RUNNER = "scripts/lib/mutation_runner.py"

# Additional entry points are reviewed by path. A "check" substring or a main
# guard alone would also select staging, generators, stubs and data migration.
SCRIPTS = {
    # Browser acceptance, assembly, and live probes.
    "docs/acceptance/round5-im/accept_im.py": [],
    "scripts/audit_click_machine.py": [],
    "scripts/inventory_ui.py": [],
    "scripts/smoke_boot.py": [],
    "scripts/smoke_main_paths.py": [],
    "scripts/cloud_live_check.py": [],
    "scripts/win_probe.py": [],
    # Drills, load and model evaluations. Some require real external systems.
    "scripts/drill_matrix.py": [],
    "scripts/node_drill.py": [],
    "scripts/node_drill_net.py": [],
    "scripts/resilience_drill.py": [],
    "scripts/simulate_nodes.py": [],
    "scripts/perf_http.py": [],
    "scripts/eval_compressor.py": [],
    # Reproduce local and CI orchestration. Select comparison, never refresh.
    "scripts/gates.py": [],
    "scripts/run_tests.py": [],
    MUTATION_RUNNER: ["<module.Class.test_method>", "<result-json-path>"],
    "scripts/precheck.py": [],
    "scripts/local_governance_trace.py": [],
    "scripts/gen_governance_registry.py": ["--check"],
    "scripts/ui_inventory.py": ["--check"],
    "tools/demand/hierarchy.py": ["--check"],
}
CI_RUNNER = "scripts/ci_static.py"
CI = ".github/workflows/ci.yml"
E2E = ".github/workflows/e2e.yml"
GOLDEN = "scripts/eval/golden/compressor-cases.yaml"


def _rows(root, file, key, errors, text=None):
    try:
        if text is None:
            text = (root / file).read_text(encoding="utf-8")
        rows = yaml.safe_load(text)[key]
        if not isinstance(rows, list) or not rows:
            raise ValueError("expected a non-empty list")
        seen = set()
        for row in rows:
            name = row.get("id") if isinstance(row, dict) else None
            if not isinstance(name, str) or not name or name in seen:
                errors.append(f"{file}: missing or duplicate {key} id {name!r}")
                continue
            seen.add(name)
            yield row
    except (KeyError, TypeError, ValueError, OSError, yaml.YAMLError) as exc:
        errors.append(f"{file}: {exc}")


def _assertions(fn):
    """Keep the first predicate for navigation. A call site does not prove coverage."""
    for node in ast.walk(fn):
        if isinstance(node, (ast.Assert, ast.Raise)):
            yield ast.unparse(node)
        if isinstance(node, ast.Call):
            name = getattr(node.func, "attr", getattr(node.func, "id", ""))
            if name.startswith("assert") or name in ("must", "check", "fail", "raises", "sub",
                                                      "_check", "cell", "mark"):
                yield ast.unparse(node)


def _literal(call, index=0):
    if len(call.args) > index and isinstance(call.args[index], ast.Constant):
        return str(call.args[index].value)
    return ""


def _table_cases(fn):
    """The view and L2 probe tables use the first column as the reported name."""
    for node in ast.walk(fn):
        if (isinstance(node, ast.Assign) and isinstance(node.value, ast.List)
                and getattr(node.targets[0], "id", "") in ("cases", "attempts")):
            rows = node.value.elts
        elif (isinstance(node, ast.For) and isinstance(node.iter, ast.Tuple)
              and isinstance(node.target, ast.Tuple) and node.target.elts
              and getattr(node.target.elts[0], "id", "") == "cname"):
            rows = node.iter.elts
        else:
            continue
        for row in rows:
            if (isinstance(row, ast.Tuple) and row.elts and isinstance(row.elts[0], ast.Constant)
                    and isinstance(row.elts[0].value, str)):
                yield row.elts[0].value, row


def _extra_members(tree, rel, layer):
    """Preserve literal labels. A child can require its whole parent run."""
    if rel in SCRIPTS:
        path = Path(rel).relative_to(PRIVATE, walk_up=True).as_posix() if rel == MUTATION_RUNNER else rel
        yield "<script>", tree, [path, *SCRIPTS[rel]], "<script>"
    if rel == "scripts/verify_visual.py":
        for node in tree.body:
            if (isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "VIEWS"
                    and isinstance(node.value, ast.Dict)):
                for key in node.value.keys:
                    if isinstance(key, ast.Constant) and isinstance(key.value, str):
                        yield "VIEWS." + key.value, key, [rel], key.value
    if rel == "scripts/simulate_nodes.py":
        for call in ast.walk(tree):
            if (isinstance(call, ast.Call) and call.args
                    and ast.unparse(call.func) == "report['steps'].append"):
                msg = call.args[0]
                if isinstance(msg, ast.BinOp) and isinstance(msg.op, ast.Mod):
                    msg = msg.left
                if isinstance(msg, ast.Constant) and isinstance(msg.value, str):
                    yield "steps." + msg.value, call, [rel], msg.value
    if layer:
        args = ["scripts/gates.py", "--only", layer]
        yield "run", tree, args, "run"
        for fn in tree.body:
            if not isinstance(fn, FUNCTION):
                continue
            # One check can have success and exception branches with the same
            # label. Bind the enclosing function so every branch is covered.
            labels = {_literal(c) for c in ast.walk(fn) if isinstance(c, ast.Call)
                      and ast.unparse(c.func) == "rec.check" and _literal(c)}
            for label in sorted(labels):
                yield fn.name + "." + label, fn, args, label
            if layer == "L2":
                for label, row in _table_cases(fn):
                    yield fn.name + "." + label, row, args, label
    for fn in tree.body:
        if not isinstance(fn, FUNCTION):
            continue
        if rel == "test_start.py" and fn.name == "smoke":
            yield "smoke", fn, [rel, "--smoke"], "smoke"
        if rel == "scripts/verify_governance.py" and fn.name == "prove":
            yield "prove", fn, [rel, "--prove"], "prove"
        if rel == "scripts/resilience_drill.py" and fn.name.startswith("scenario_"):
            yield fn.name, fn, [rel], fn.name
        if rel == "scripts/cloud_live_check.py" and fn.name in ("run_s3", "run_dav"):
            yield fn.name, fn, [rel], fn.name
    if rel in ("scripts/node_drill.py", "scripts/node_drill_net.py"):
        for cls in tree.body:
            if isinstance(cls, ast.ClassDef) and cls.name == "Drill":
                for fn in cls.body:
                    if isinstance(fn, FUNCTION) and fn.name.startswith("scenario_"):
                        yield cls.name + "." + fn.name, fn, [rel], fn.name
    # Recorder call and position of its literal label, specific to each driver.
    recorder = {
        "scripts/smoke_main_paths.py": ("mark", 0),
        "scripts/resilience_drill.py": ("_check", 1),
        "scripts/cloud_live_check.py": ("_check", 1),
        "scripts/drill_matrix.py": ("self.cell", 1),
        "scripts/node_drill.py": ("self.check", 1),
        "scripts/node_drill_net.py": ("self.check", 1),
    }.get(rel)
    if recorder:
        name, position = recorder
        for call in ast.walk(tree):
            if not isinstance(call, ast.Call) or ast.unparse(call.func) != name:
                continue
            label = _literal(call, position)
            if not label:
                continue
            group = _literal(call) if position else ""
            args = [rel, "--only", group] if name == "self.cell" and group else [rel]
            yield (group or name) + "." + label, call, args, label


def _members(tree, rel, text):
    """Yield selector, node, runner arguments, case key. No line-based identities."""
    path = Path(rel)
    file_test = path.name.startswith("test") or path.stem.endswith("_test")
    verify = path.name.startswith("verify_")
    self_flags = {_literal(c) for c in ast.walk(tree) if isinstance(c, ast.Call)
                  and getattr(c.func, "attr", "") == "add_argument"
                  and _literal(c) in ("--self-test", "--selftest")}
    has_named = any(isinstance(n, FUNCTION) and re.fullmatch(r"(?:run_|node_cond_|_)?self_?test", n.name)
                    for n in tree.body)
    if self_flags and not has_named:
        for flag in sorted(self_flags):
            attr = flag[2:].replace("-", "_")
            for branch in ast.walk(tree):
                if (isinstance(branch, ast.If) and isinstance(branch.test, ast.Attribute)
                        and branch.test.attr == attr):
                    yield flag, branch, [rel, flag], flag
                    break
    scenarios = {}
    if rel == "scripts/verify_e2e.py":
        # Unlike the API runner the browser CLI declares choices in argparse.
        for call in ast.walk(tree):
            if (isinstance(call, ast.Call) and getattr(call.func, "attr", "") == "add_argument"
                    and _literal(call) == "--scenario"):
                for kw in call.keywords:
                    if kw.arg == "choices" and isinstance(kw.value, (ast.List, ast.Tuple)):
                        for item in kw.value.elts:
                            if isinstance(item, ast.Constant) and isinstance(item.value, str):
                                scenarios["scenario_" + item.value.replace("-", "_")] = item.value
    for node in tree.body:
        if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict)
                and any(getattr(t, "id", "") == "SCENARIOS" for t in node.targets)):
            scenarios = {v.id: k.value for k, v in zip(node.value.keys, node.value.values)
                         if isinstance(k, ast.Constant) and isinstance(v, ast.Name)}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            unit = any(ast.unparse(b).endswith(("TestCase", "PublicApiCase", "ClosureBase"))
                       for b in node.bases)
            if (file_test and node.bases) or unit or node.name.startswith("Test"):
                for method in node.body:
                    if isinstance(method, FUNCTION) and method.name.startswith("test"):
                        selector = node.name + "." + method.name
                        if unit:
                            args = ["-m", "tools.demand.quality", rel, selector]
                        else:
                            args = ["-m", "pytest", rel + "::" + node.name + "::" + method.name]
                        yield selector, method, args, method.name
        if not isinstance(node, FUNCTION):
            continue
        if node.name.startswith("test_") or (file_test and node.name.startswith("test")):
            yield node.name, node, ["-m", "pytest", rel + "::" + node.name], node.name
        if re.fullmatch(r"(?:run_|node_cond_|_)?self_?test", node.name):
            # Some selftests are the normal script body. Others require an explicit flag.
            flag = re.search(r"--self-?test\b", text)
            options = sorted(self_flags) or ([flag.group()] if flag else [])
            yield node.name, node, [rel, *options[:1]], node.name
        if verify and node.name.startswith("scenario_"):
            args = [rel]
            if node.name in scenarios:
                args += ["--scenario", scenarios[node.name]]
            yield node.name, node, args, node.name
            views = rel == "scripts/verify_e2e.py" and node.name == "scenario_views"
            if views:
                for label, row in _table_cases(node):
                    yield node.name + "." + label, row, args, label
            for call in ast.walk(node):
                if (isinstance(call, ast.Call) and _literal(call)
                        and (getattr(call.func, "id", "") == "ok"
                             or (views and ast.unparse(call.func) == "passed.append"))):
                    yield node.name + "." + _literal(call), call, args, _literal(call)
        if verify:
            for dec in node.decorator_list:
                if isinstance(dec, ast.Call) and getattr(dec.func, "id", "") == "case":
                    yield node.name, node, [rel, "--case", _literal(dec)], _literal(dec)
    if file_test or verify:
        if any(isinstance(n, FUNCTION) and n.name == "check" and n.args.args
               and n.args.args[0].arg in ("name", "label") for n in tree.body):
            for call in ast.walk(tree):
                if (isinstance(call, ast.Call) and getattr(call.func, "id", "") == "check"
                        and _literal(call)):
                    yield "check." + _literal(call), call, [rel], _literal(call)


def _record(kind, rel, selector, node, lines, argv, doc):
    did = kind + ":" + rel + ("::" + selector if selector else "")
    start = min([getattr(node, "lineno", 1)]
                + [d.lineno for d in getattr(node, "decorator_list", [])])
    fragment = "\n".join(lines[start - 1:getattr(node, "end_lineno", None)])
    evidence = {"file": rel, "symbol": selector, "sha256": sha256(fragment.encode()).hexdigest(),
                "cwd": ".", "python_args": argv}
    if rel == MUTATION_RUNNER and selector == "<script>":
        # gate_mutation_discrimination.run_exact resolves the module in this directory.
        evidence["cwd"] = PRIVATE
    if isinstance(node, FUNCTION):
        doc = ast.get_docstring(node) or doc
    predicates = list(_assertions(node)) if kind == "test" and node else []
    return {"id": did, "title": selector or Path(rel).stem, "tags": ["quality", kind],
            "description": (doc or "").strip()[:500], "source": evidence,
            "expect": {"promise": predicates[0][:400] if predicates else ""},
            "predicate_count": len(predicates) if kind == "test" and node else None}


def _workflow_records(root, runner, errors):
    """Keep workflow jobs and shell wrappers separate from Python invocations."""
    for rel in (CI, E2E):
        if not (root / rel).is_file() and not (rel == CI and runner):
            continue
        try:
            text = (root / rel).read_text(encoding="utf-8")
            jobs = yaml.load(text, Loader=_ReviewLoader)["jobs"]
            if not isinstance(jobs, dict) or not jobs:
                raise ValueError("expected workflow jobs")
            for job, spec in jobs.items():
                if not isinstance(job, str) or not isinstance(spec, dict):
                    errors.append(f"{rel}: invalid job {job!r}")
                    continue
                # Actions owns setup, shell, environment, matrices and artifacts.
                yield _record("test", rel, "jobs." + job, None, text.splitlines(), [],
                              f"GitHub Actions job {job}")
            if rel == CI and runner:
                matrix = jobs["static"]["strategy"]["matrix"]
                if not isinstance(matrix, dict) or set(matrix) != {"gate"}:
                    raise ValueError("unsupported static matrix")
                if not isinstance(matrix["gate"], list) or not matrix["gate"]:
                    raise ValueError("missing static gates")
                for item in matrix["gate"]:
                    script = item.get("script") if isinstance(item, dict) else None
                    if not isinstance(script, str) or not re.fullmatch(r"[\w.-]+\.py", script):
                        errors.append(f"{rel}: invalid static script {script!r}")
                        continue
                    if not (root / "scripts" / script).is_file():
                        errors.append(f"{rel}: missing static script {script}")
                    tree, lines, doc = runner
                    yield _record("test", CI_RUNNER, "static." + script, tree, lines,
                                  [CI_RUNNER, script], doc)
        except (KeyError, TypeError, ValueError, OSError, yaml.YAMLError) as exc:
            errors.append(f"{rel}: {exc}")
    for rel, args in (("scripts/e2e_ci_scenario.sh", ["<scenario>", "<log-path>"]),
                      ("scripts/load_100x100x100.sh", [])):
        if (root / rel).is_file():
            try:
                text = (root / rel).read_text(encoding="utf-8")
            except (OSError, ValueError) as exc:
                errors.append(f"{rel}: {exc}")
                continue
            rec = _record("test", rel, "<script>", None, text.splitlines(), [], "Bash wrapper")
            rec["source"]["command"] = ["bash", rel, *args]
            yield rec


def _layers(tree, errors):
    """Use the actual LAYERS dispatch table, not every file under lib/layers."""
    for node in tree.body:
        if (isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "LAYERS"
                and isinstance(node.value, (ast.List, ast.Tuple))):
            for row in node.value.elts:
                if (isinstance(row, ast.Tuple) and len(row.elts) == 3
                        and isinstance(row.elts[0], ast.Constant)
                        and isinstance(row.elts[0].value, str)
                        and isinstance(row.elts[2], ast.Attribute) and row.elts[2].attr == "run"
                        and isinstance(row.elts[2].value, ast.Name)):
                    yield f"scripts/lib/layers/{row.elts[2].value.id}.py", row.elts[0].value
                else:
                    errors.append("scripts/gates.py: unsupported layer entry")


def discover(root):
    """Return records keyed by stable identity and independent coverage errors."""
    root = Path(root)
    records, errors = {}, []
    gates, keys = {}, defaultdict(list)
    for row in _rows(root, REGISTRY, "gates", errors):
        entry = row.get("entry")
        if not isinstance(entry, str) or not entry or entry in gates:
            errors.append(f"{REGISTRY}: invalid or duplicate entry {entry!r}")
            continue
        gates[entry] = row

    def add(rec, key=None):
        did = rec["id"]
        if did in records:
            errors.append(f"duplicate source identity: {did}")
        records[did] = rec
        if key:
            keys[rec["source"]["file"], key].append(did)

    runner, layers = None, {}
    for directory, dirs, files in root.walk(on_error=lambda exc: errors.append(str(exc))):
        dirs[:] = sorted(d for d in dirs if d not in {".git", "__pycache__", ".venv", "node_modules"}
                         and directory / d != root / "tools/inspection/runs")
        for name in sorted(files):
            if not name.endswith(".py"):
                continue
            path = directory / name
            rel = path.relative_to(root).as_posix()
            gate = name.startswith("gate_") or rel in gates
            script = (name.startswith(("test", "verify_")) or name.endswith("_test.py")
                      or rel in SCRIPTS or rel == CI_RUNNER or rel in layers)
            try:
                raw = path.read_bytes()
                if not (gate or script or b"--self-test" in raw or b"--selftest" in raw or re.search(
                        rb"(?m)^[ \t]*(async\s+)?def\s+(test|\w*self_?test)", raw)):
                    continue
                text = raw.decode("utf-8-sig")
                tree = ast.parse(text, filename=rel)
            except (OSError, SyntaxError, ValueError) as exc:
                errors.append(f"{rel}: {exc}")
                continue
            lines, doc = text.splitlines(), ast.get_docstring(tree)
            if rel == CI_RUNNER:
                runner = tree, lines, doc
            if rel == "scripts/gates.py":
                # The top-down walk visits scripts before scripts/lib/layers.
                layers.update(_layers(tree, errors))
            if rel in layers and not any(isinstance(n, FUNCTION) and n.name == "run"
                                         for n in tree.body):
                errors.append(f"{rel}: missing layer run function")
                continue
            if gate:
                row = gates.get(rel, {})
                if not row and path.parent == root / "scripts":
                    errors.append(f"{rel}: missing gate registration in {REGISTRY}")
                argv = [rel, *(row.get("args") or [])] if row.get("kind") != "helper" else []
                rec = _record("gate", rel, "", tree, lines, argv, doc)
                rec["registry"] = {k: row.get(k) for k in (
                    "id", "kind", "owner", "level", "block", "requires", "positive", "negative",
                    "failure", "consumers", "cases")}
                rec["expect"]["promise"] = row.get("positive") or ""
                add(rec)
            members = list(_members(tree, rel, text))
            suffix_entry = name.endswith("_test.py") and any(
                isinstance(n, ast.If) and ast.unparse(n.test) == "__name__ == '__main__'"
                for n in tree.body)
            if (name.startswith(("test", "verify_")) or suffix_entry) and not members:
                members.append(("<script>", tree, [rel], "<script>"))
            if script:
                members.extend(_extra_members(tree, rel, layers.get(rel)))
            for selector, node, argv, key in members:
                add(_record("test", rel, selector, node, lines, argv, doc), key)

    for rel in layers:
        if f"test:{rel}::run" not in records:
            errors.append(f"scripts/gates.py: missing layer source {rel}")
    for rec in _workflow_records(root, runner, errors):
        add(rec)
    if "test:scripts/eval_compressor.py::<script>" in records:
        try:
            text = (root / GOLDEN).read_text(encoding="utf-8")
            for case in _rows(root, GOLDEN, "cases", errors, text):
                add(_record("test", GOLDEN, case["id"], None, text.splitlines(),
                            ["scripts/eval_compressor.py"], "Compressor evaluation"))
        except (OSError, ValueError) as exc:
            errors.append(f"{GOLDEN}: {exc}")

    for rel, row in gates.items():
        if "gate:" + rel not in records:
            errors.append(f"{REGISTRY}: missing gate source {rel}")
        for case in row.get("cases") or []:
            if len(keys["scripts/verify_governance.py", case]) != 1:
                errors.append(f"{rel}: missing or ambiguous governance case {case}")
        for consumer in row.get("consumers") or []:
            if not any(g["id"] == consumer for g in gates.values()):
                errors.append(f"{rel}: missing consumer {consumer}")
    by_file = defaultdict(list)
    for rec in records.values():
        if "test" in rec["tags"]:
            by_file[rec["source"]["file"]].append(rec)
    if not by_file:
        errors.append("no test identities discovered")
    demand_ids = {path.stem for path in (root / DEMANDS).glob("*.yaml")}
    for row in _rows(root, CHECKS, "checks", errors):
        rel = row.get("entry") or f"{PRIVATE}/{row.get('module')}.py"
        for claim in [row, *(row.get("cases") or [])]:
            for did in claim.get("demands") or []:
                if did not in demand_ids:
                    errors.append(f"{CHECKS}: {row['id']} missing demand {did}")
        if rel not in by_file:
            errors.append(f"{CHECKS}: {row['id']} has no test source {rel}")
        for rec in by_file[rel]:
            rec.setdefault("checks", []).append({"id": row["id"], "title": row.get("title")})
        for case in row.get("cases") or []:
            key = case.get("test") or case.get("id")
            targets = keys[rel, key]
            if len(targets) != 1:
                errors.append(f"{CHECKS}: missing or ambiguous case {rel}::{key}")
            else:
                records[targets[0]]["case"] = case
    return records, errors


# The gate also loads this file by absolute path, outside a package.
_spec = importlib.util.spec_from_file_location("quality_facts", Path(__file__).with_name("quality_facts.py"))
facts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(facts)
_ReviewLoader = facts.ReviewLoader


def load(root, gate, bank):
    """Join opt-in human reviews to mandatory source records, never the reverse."""
    root = Path(root)
    records, errors = discover(root)
    reviewed = set()
    fields = {"id", "sha256", "reason", "reason_by", "check", "on_failure",
              "related", "answers", "gaps"}
    qids = {q["id"] for q in bank}
    for path in sorted((root / REVIEWS).glob("*.yaml")):
        file = path.relative_to(root).as_posix()
        try:
            review = yaml.load(path.read_text(encoding="utf-8"), Loader=_ReviewLoader)
            if not isinstance(review, dict) or set(review) - fields:
                raise ValueError("expected one review with known fields")
            did = review["id"]
            if did in reviewed or did not in records:
                raise ValueError(f"duplicate review or missing source: {did}")
            reviewed.add(did)
            rec = records[did]
            problems = rec["definition_errors"] = []
            rec["review"] = file
            if review.get("sha256") != rec["source"]["sha256"]:
                problems.append("Source changed or sha256 missing. Review the definition and answers again.")
            for field in ("reason", "check", "on_failure"):
                value = review.get(field)
                if not isinstance(value, str) or not value.strip() or gate.is_unknown_value(value):
                    problems.append("Missing " + field)
                else:
                    rec[field] = value
            anchor = review.get("reason_by", "")
            if not isinstance(anchor, str) or not anchor.startswith("quote:"):
                problems.append("reason_by must quote the original evidence verbatim")
            else:
                why = gate.resolve_anchor(anchor, rec)
                if why:
                    problems.append(f"reason_by: {why}")
                rec["reason_by"] = anchor
            related = review.get("related", [])
            if not isinstance(related, list) or any(
                    target == did or target not in records for target in related):
                problems.append(f"Invalid link related={related!r}")
            else:
                rec["related"] = related
            if not rec["source"]["python_args"] and not any(
                    records[target]["source"]["python_args"] for target in rec.get("related", [])):
                problems.append("Missing entry point. A helper requires an executable consumer.")
            answers = review.get("answers", {})
            if not isinstance(answers, dict) or set(answers) - qids:
                raise ValueError("invalid answers or unknown question id")
            for qid, answer in answers.items():
                if isinstance(answer, dict) and answer.get("origin") == "computed":
                    raise ValueError(f"{qid}: computed facts must come from the live scan")
                if isinstance(answer, dict) and "evidence" in answer and not isinstance(
                        answer["evidence"], list):
                    raise ValueError(f"{qid}: evidence must be a list")
                # A state anchor must hit source, not a copy of itself in the review.
                link = answer.get("verified_by") if isinstance(answer, dict) else None
                if isinstance(link, str) and link.strip().startswith("state:"):
                    why = gate.resolve_anchor(link, {})
                    if why:
                        problems.append(f"{qid}: {why}")
            rec["answers"] = answers
            if review.get("gaps"):
                rec["gaps"] = review["gaps"]
                problems.append("Open gaps require review by question.")
        except (OSError, ValueError, TypeError, KeyError, yaml.YAMLError) as exc:
            errors.append(f"{file}: {exc}")
    for did, rec in records.items():
        if did not in reviewed:
            rec["definition_errors"] = ["Missing rationale, evidence, criterion and repair guidance. See tools/demand/quality/README.md."]
    if not errors:
        facts.attach(root, records, bank)
    return records, errors


if __name__ == "__main__":
    # -m keeps the repository on sys.path. Hive tests also import sibling fixtures.
    import argparse
    import sys
    import unittest

    parser = argparse.ArgumentParser(description="Run a single Hive unittest from the repository root")
    parser.add_argument("file", type=Path)
    parser.add_argument("selector")
    args = parser.parse_args()
    if (not args.file.is_file() or args.file.suffix != ".py"
            or not args.file.resolve().is_relative_to(Path.cwd())
            or not re.fullmatch(r"\w+\.test\w*", args.selector)):
        parser.error("expected a repository Python file and a Class.test_method selector")
    sys.path.insert(0, str(args.file.resolve().parent))
    unittest.main(module=None, argv=["unittest", args.file.stem + "." + args.selector])
