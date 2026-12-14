"""Static quality demand discovery. A separate CLI runs one explicitly selected unittest."""
from __future__ import annotations

import ast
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


def _rows(root, file, key, errors):
    try:
        rows = yaml.safe_load((root / file).read_text(encoding="utf-8"))[key]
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
            if name.startswith("assert") or name in ("must", "check", "fail", "raises", "sub"):
                yield ast.unparse(node)


def _literal(call):
    if call.args and isinstance(call.args[0], ast.Constant):
        return str(call.args[0].value)
    return ""


def _members(tree, rel, text):
    """Yield selector, node, runner arguments, case key. No line-based identities."""
    path = Path(rel)
    file_test = path.name.startswith("test") or path.stem.endswith("_test")
    verify = path.name.startswith("verify_")
    scenarios = {}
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
            yield node.name, node, [rel, *([flag.group()] if flag else [])], node.name
        if verify and node.name.startswith("scenario_"):
            args = [rel]
            if node.name in scenarios:
                args += ["--scenario", scenarios[node.name]]
            yield node.name, node, args, node.name
            for call in ast.walk(node):
                if (isinstance(call, ast.Call) and getattr(call.func, "id", "") == "ok"
                        and _literal(call)):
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
    if isinstance(node, FUNCTION):
        doc = ast.get_docstring(node) or doc
    predicates = list(_assertions(node)) if kind == "test" else []
    return {"id": did, "title": selector or Path(rel).stem, "tags": ["quality", kind],
            "description": (doc or "").strip()[:500], "source": evidence,
            "expect": {"promise": predicates[0][:400] if predicates else ""},
            "predicate_count": len(predicates) if kind == "test" else None}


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

    for directory, dirs, files in root.walk(on_error=lambda exc: errors.append(str(exc))):
        dirs[:] = sorted(d for d in dirs if d not in {".git", "__pycache__", ".venv", "node_modules"})
        for name in sorted(files):
            if not name.endswith(".py"):
                continue
            path = directory / name
            rel = path.relative_to(root).as_posix()
            gate = name.startswith("gate_") or rel in gates
            script = name.startswith(("test", "verify_")) or name.endswith("_test.py")
            try:
                raw = path.read_bytes()
                if not (gate or script or re.search(
                        rb"(?m)^[ \t]*(async\s+)?def\s+(test|\w*self_?test)", raw)):
                    continue
                text = raw.decode("utf-8-sig")
                tree = ast.parse(text, filename=rel)
            except (OSError, SyntaxError, ValueError) as exc:
                errors.append(f"{rel}: {exc}")
                continue
            lines, doc = text.splitlines(), ast.get_docstring(tree)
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
            if name.startswith(("test", "verify_")) and not members:
                members.append(("<script>", tree, [rel], "<script>"))
            for selector, node, argv, key in members:
                add(_record("test", rel, selector, node, lines, argv, doc), key)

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


class _ReviewLoader(yaml.SafeLoader):
    """Do not let duplicate IDs, questions or answer keys silently replace a gap."""

    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError("duplicate review key")
        return result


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
                problems.append("源码已变化或缺 sha256，复核定义及答案")
            for field in ("reason", "check", "on_failure"):
                value = review.get(field)
                if not isinstance(value, str) or not value.strip() or gate.is_unknown_value(value):
                    problems.append("缺 " + field)
                else:
                    rec[field] = value
            anchor = review.get("reason_by", "")
            if not isinstance(anchor, str) or not anchor.startswith("quote:"):
                problems.append("reason_by 需逐字引用原始依据")
            else:
                why = gate.resolve_anchor(anchor, rec)
                if why:
                    problems.append(f"reason_by: {why}")
                rec["reason_by"] = anchor
            related = review.get("related", [])
            if not isinstance(related, list) or any(
                    target == did or target not in records for target in related):
                problems.append(f"无效关联 related={related!r}")
            else:
                rec["related"] = related
            if not rec["source"]["python_args"] and not any(
                    records[target]["source"]["python_args"] for target in rec.get("related", [])):
                problems.append("缺可执行入口，辅助模块须关联调用方")
            answers = review.get("answers", {})
            if not isinstance(answers, dict) or set(answers) - qids:
                raise ValueError("invalid answers or unknown question id")
            for qid, answer in answers.items():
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
                problems.append("仍有 gaps，需逐题复核")
        except (OSError, ValueError, TypeError, KeyError, yaml.YAMLError) as exc:
            errors.append(f"{file}: {exc}")
    for did, rec in records.items():
        if did not in reviewed:
            rec["definition_errors"] = ["缺原始理由及依据、检查判据和失败处理，见 tools/demand/quality/README.md"]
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
