"""Supplementary source candidates and opt-in observations of trusted unittest suites."""
from __future__ import annotations

import argparse
import ast
from collections import Counter
from hashlib import sha256
import importlib.util
from itertools import product
import json
from math import prod
from pathlib import Path
import sys
import unittest

if __package__:
    from . import quality
else:
    import quality


def _sources(root, errors):
    for directory, dirs, names in root.walk(on_error=lambda exc: errors.append(
            {"file": exc.filename, "reason": str(exc)})):
        dirs[:] = sorted(d for d in dirs if d not in {".git", ".venv", "__pycache__", "node_modules"}
                         and directory / d != root / "tools/inspection/runs")
        for name in sorted(names):
            path = directory / name
            if name.endswith(".py") and (name.startswith("test") or name.endswith("_test.py")
                                         or name == "verify_governance.py"):
                yield path.relative_to(root)


def _bindings(body):
    """Resolve only unambiguous direct assignments. Do not interpret expressions."""
    bindings = {}
    for node in body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        elif isinstance(node, ast.AnnAssign):
            target = node.target
        else:
            continue
        if isinstance(target, ast.Name):
            bindings[target.id] = node.value if target.id not in bindings else None
    return bindings


def _table(expr, bindings, generators):
    """Return source rows, including unevaluated expressions inside a finite table."""
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id in generators:
        return generators[expr.func.id]
    if isinstance(expr, ast.Call) and ast.unparse(expr.func) == "enumerate" and expr.args:
        expr = expr.args[0]
    items = (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute)
             and expr.func.attr == "items" and not expr.args and not expr.keywords)
    if items:
        expr = expr.func.value
    if isinstance(expr, ast.Name):
        expr = bindings.get(expr.id)
    if items and isinstance(expr, ast.Dict) and all(expr.keys):
        return [ast.copy_location(ast.Tuple(elts=[k, v], ctx=ast.Load()), k)
                for k, v in zip(expr.keys, expr.values)]
    if not items and isinstance(expr, ast.Dict) and all(expr.keys):
        return expr.keys
    if isinstance(expr, (ast.Tuple, ast.List)) and not items:
        return expr.elts
    return None


def _direct_yields(tree):
    """Capture explicit top-level yield sites, e.g. _both_modes. Never invoke a factory."""
    result = {}
    for fn in tree.body:
        if not isinstance(fn, ast.FunctionDef):
            continue
        sites = [stmt.value for stmt in fn.body if isinstance(stmt, ast.Expr)
                 and isinstance(stmt.value, ast.Yield) and stmt.value.value is not None]
        if sites and len(sites) == sum(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in ast.walk(fn)):
            result[fn.name] = [site.value for site in sites]
    return result


def _ancestors(node, parents):
    while node in parents:
        node = parents[node]
        yield node


def _guarded_rows(call, parents, loops, tables):
    """Filter a finite matrix only when the branch selector is a literal loop binding."""
    if prod(map(len, tables)) > 10000:
        return None
    guards = []
    child = call
    for node in _ancestors(call, parents):
        if node is loops[-1]:
            break
        if isinstance(node, ast.If):
            test = node.test
            if not (isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.left, ast.Name)):
                return None
            choice = test.comparators[0]
            if isinstance(test.ops[0], (ast.Eq, ast.NotEq)) and isinstance(choice, ast.Constant):
                values = (choice.value,)
            elif (isinstance(test.ops[0], (ast.In, ast.NotIn)) and isinstance(choice, (ast.List, ast.Tuple))
                  and all(isinstance(v, ast.Constant) for v in choice.elts)):
                values = tuple(v.value for v in choice.elts)
            else:
                return None
            key = test.left.id
            writes = [n for n in ast.walk(loops[-1]) if isinstance(n, ast.Name)
                      and n.id == key and isinstance(n.ctx, (ast.Store, ast.Del))]
            if len(writes) != 1:
                return None
            for i, loop in enumerate(reversed(loops)):
                target = loop.target
                members = target.elts if isinstance(target, (ast.List, ast.Tuple)) else [target]
                if writes[0] in members and loop in set(_ancestors(node, parents)):
                    if isinstance(loop.iter, ast.Call) and ast.unparse(loop.iter.func) == "enumerate":
                        return None
                    index = None if target is writes[0] else members.index(writes[0])
                    equal = (child in node.body) == isinstance(test.ops[0], (ast.Eq, ast.In))
                    guards.append((i, index, values, equal))
                    break
            else:
                return None
        child = node
    result = []
    for entries in product(*tables):
        for i, index, expected, equal in guards:
            row = entries[i]
            if index is not None:
                if not isinstance(row, (ast.Tuple, ast.List)) or index >= len(row.elts):
                    return None
                row = row.elts[index]
            if not isinstance(row, ast.Constant):
                return None
            if (row.value in expected) != equal:
                break
        else:
            result.append(entries)
    return result


def _generated(fn, call):
    if len(call.args) != 3 or not any(isinstance(n, ast.Expr) and n.value is call for n in fn.body):
        return False
    owner, name, method = call.args
    return (isinstance(name, ast.Constant) and isinstance(name.value, str) and name.value.startswith("test")
            and isinstance(owner, ast.Name) and isinstance(method, ast.Name)
            and any(isinstance(n, ast.ClassDef) and n.name == owner.id and n.lineno < call.lineno
                    and any(ast.unparse(b) in ("unittest.TestCase", "TestCase") for b in n.bases)
                    for n in fn.body)
            and any(isinstance(n, quality.FUNCTION) and n.name == method.id and n.lineno < call.lineno
                    for n in fn.body))


def _prior_returns(node, parents):
    """Find direct return statements and simple return guards before a site.

    Only examine preceding siblings on the path to the enclosing function.
    A return inside an unrelated helper cannot prevent this call.
    """
    child = node
    for block in _ancestors(node, parents):
        if isinstance(child, ast.stmt):
            for field in ("body", "orelse", "finalbody"):
                statements = getattr(block, field, None)
                if not isinstance(statements, list) or child not in statements:
                    continue
                for prior in statements[:statements.index(child)]:
                    if isinstance(prior, ast.Return):
                        yield {"line": prior.lineno}
                    elif isinstance(prior, ast.If):
                        for when, branch in ((True, prior.body), (False, prior.orelse)):
                            for stmt in branch:
                                if isinstance(stmt, ast.Return):
                                    yield {"line": stmt.lineno, "condition": ast.unparse(prior.test),
                                           "when": when}
                break
        if isinstance(block, quality.FUNCTION):
            break
        child = block


def _inspect(tree, text, rel, report):
    digest = sha256(text.encode()).hexdigest()
    report["files"][rel] = digest
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    seen = Counter()
    module = _bindings(tree.body)
    generators = _direct_yields(tree)

    def gap(node, reason, parent=None):
        report["gaps"].append(dict(file=rel, line=node.lineno, parent=parent, reason=reason))

    def candidate(parent, family, site, row, *, forwarded=False):
        expression = ast.unparse(row)
        origin = row if forwarded else site
        label = ast.unparse(origin.args[0]) if family == "governance" and origin.args else (
            ast.unparse(site) if family in ("subTest", "generated") else ast.unparse(site.target))
        key = sha256((label + "\n" + expression).encode()).hexdigest()
        prefix = f"candidate:{parent}::{family}:{key}"
        seen[prefix] += 1
        item = dict(id=f"{prefix}:{seen[prefix]}", parent=parent, family=family, file=rel,
                    line=row.lineno, site=site.lineno, label_expression=label, expression=expression)
        if seen[prefix] > 1:
            item["duplicate_occurrence"] = seen[prefix]
        if returns := list(_prior_returns(origin, parents)):
            item["prior_returns"] = returns
        report["candidates"].append(item)

    setters = {}
    for node in ast.walk(tree):
        if isinstance(node, quality.FUNCTION) and node.name in {"load_tests", "pytest_generate_tests"}:
            gap(node, f"{node.name} requires a trusted loader")
        if isinstance(node, ast.Call):
            name = ast.unparse(node.func)
            if name.endswith((".parametrize", "parameterized.expand")) or name == "parameterized":
                gap(node, f"{name} requires framework collection")
            if name == "setattr" and len(node.args) >= 2 and (
                    "test" in ast.unparse(node.args[1]) or not any(
                        isinstance(a, quality.FUNCTION) for a in _ancestors(node, parents))):
                setters[node] = True

    for selector, fn, _, _ in quality._members(tree, rel, text):
        if not isinstance(fn, quality.FUNCTION):
            continue
        parent = f"test:{rel}::{selector}"
        bindings = module | _bindings(fn.body)
        governance = rel == "scripts/verify_governance.py"
        calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call)]
        covered = set()
        for call in calls:
            if call in setters and _generated(fn, call):
                candidate(parent, "generated", call, call.args[2])
                del setters[call]
                continue
            is_subtest = getattr(call.func, "attr", "") == "subTest"
            if not is_subtest and not (governance and getattr(call.func, "id", "") == "sub"):
                continue
            family = "subTest" if is_subtest else "governance"
            if governance and not call.args:
                gap(call, "missing governance label", parent)
                continue
            loops = []
            for ancestor in _ancestors(call, parents):
                if isinstance(ancestor, (ast.For, ast.AsyncFor, ast.While)):
                    loops.append(ancestor)
                if isinstance(ancestor, (ast.ListComp, ast.GeneratorExp)):
                    loops.extend(ancestor.generators)
            covered.update(loops)
            if not loops:
                if is_subtest or (call.args and isinstance(call.args[0], ast.Constant)):
                    candidate(parent, family, call, call if is_subtest else call.args[0])
                else:
                    # A local helper such as replay(label, ...) may forward its first argument.
                    helper = next(a for a in _ancestors(call, parents) if isinstance(a, quality.FUNCTION))
                    uses = [c for c in calls if getattr(c.func, "id", "") == helper.name]
                    if (helper is not fn and uses and helper.args.args and isinstance(call.args[0], ast.Name)
                            and call.args[0].id == helper.args.args[0].arg
                            and all(c.args and isinstance(c.args[0], ast.Constant) for c in uses)):
                        for use in uses:
                            # Same label with a different event, selector or keyword is a new case.
                            candidate(parent, family, call, use, forwarded=True)
                    else:
                        gap(call, "computed governance label", parent)
                continue
            if any(isinstance(loop, (ast.AsyncFor, ast.While)) for loop in loops):
                gap(call, f"runtime {family} iteration", parent)
                continue
            tables = [_table(loop.iter, bindings, generators) for loop in reversed(loops)]
            if not all(tables):
                gap(call, f"unresolved or empty {family} table: {ast.unparse(loops[0].iter)}", parent)
                continue
            rows = _guarded_rows(call, parents, loops, tables)
            if rows is None:
                gap(call, f"conditional or oversized {family} matrix", parent)
                continue
            for entries in rows:
                if any(isinstance(row, ast.Starred) for row in entries):
                    gap(call, f"unresolved {family} expansion", parent)
                    continue
                row = entries[0] if len(entries) == 1 else ast.copy_location(
                    ast.Tuple(elts=list(entries), ctx=ast.Load()), entries[0])
                candidate(parent, family, call, row)

        # Ordinary assertion loops do not emit subTest callbacks. Keep them separate.
        if governance:
            continue
        for loop in ast.walk(fn):
            if not isinstance(loop, ast.For) or loop in covered:
                continue
            named = any(isinstance(n, ast.Name) and n.id.lower() == "cases"
                        for n in ast.walk(loop.iter))
            if not named and not any(quality._assertions(loop)):
                continue
            rows = _table(loop.iter, bindings, generators)
            if not rows:
                if rows == []:
                    # An initially empty results buffer can have writes in local
                    # thread callbacks. Source alone cannot show the final rows.
                    if (not named and isinstance(loop.iter, ast.Name)
                            and isinstance(initial := bindings.get(loop.iter.id), ast.List)):
                        writes = sorted(c.lineno for c in calls
                                        if initial.lineno < c.lineno < loop.lineno and c.args
                                        and isinstance(c.func, ast.Attribute)
                                        and c.func.attr in {"append", "extend", "insert"}
                                        and isinstance(c.func.value, ast.Name)
                                        and c.func.value.id == loop.iter.id)
                        if writes:
                            report["runtime_iterations"].append(dict(
                                file=rel, line=loop.lineno, parent=parent,
                                expression=loop.iter.id, writes=writes))
                            continue
                    gap(loop, f"empty assertion table: {ast.unparse(loop.iter)}", parent)
                elif named:
                    gap(loop, "unresolved or empty cases table", parent)
                continue
            for row in rows:
                if isinstance(row, ast.Starred):
                    gap(row, "unresolved table expansion", parent)
                else:
                    candidate(parent, "table", loop, row)
    for node in setters:
        gap(node, "setattr may generate tests")


def scan(root, paths=None):
    """Read scoped source files as data. No test module imports or loader calls."""
    root = Path(root).resolve()
    report = {"mode": "static", "files": {}, "candidates": [], "gaps": [], "runtime_iterations": []}
    errors = report["gaps"]
    if paths is None:
        paths = _sources(root, errors)
    for name in paths:
        try:
            path = (root / name).resolve()
            rel = path.relative_to(root).as_posix()
            if rel in report["files"] or path.suffix != ".py":
                raise ValueError("expected unique Python source")
            text = path.read_text(encoding="utf-8-sig")
            _inspect(ast.parse(text, filename=rel), text, rel, report)
        except (OSError, SyntaxError, ValueError, RecursionError) as exc:
            errors.append({"file": str(name), "reason": str(exc)})
    if not report["files"] and not errors:
        errors.append({"reason": "no source files selected"})
    report["counts"] = dict(Counter(row["family"] for row in report["candidates"]))
    return report


def collect_suite(suite, origin, loader_errors=()):
    """List leaves of a trusted, already built unittest suite without running it."""
    report = {"mode": "collected", "origin": origin, "cases": [], "gaps": list(loader_errors)}
    seen = set()

    def visit(item):
        if isinstance(item, unittest.TestSuite):
            for child in item:
                visit(child)
        elif not isinstance(item, unittest.TestCase) or isinstance(item, unittest.loader._FailedTest):
            report["gaps"].append(f"invalid or failed test: {item}")
        elif item.id() in seen:
            report["gaps"].append(f"duplicate test: {item.id()}")
        else:
            seen.add(item.id())
            report["cases"].append({"id": item.id(), "origin": origin})

    visit(suite)
    if not report["cases"] and not report["gaps"]:
        report["gaps"].append("empty suite")
    return report


def collect_files(root, paths, selectors):
    """Import reviewed unittest files by exact path inside a disposable interpreter."""
    root = Path(root).resolve()
    files, seen, gaps, hashes = set(), set(), [], {}
    cases = []
    for item in paths:
        path = (root / item).resolve()
        if not path.is_relative_to(root) or not path.is_file() or path.suffix != ".py":
            gaps.append(f"invalid test source: {item}")
            continue
        rel = path.relative_to(root).as_posix()
        if rel in files:
            gaps.append(f"repeated file: {rel}")
            continue
        files.add(rel)
        name = path.stem
        previous = sys.modules.get(name)
        search = sys.path[:]
        try:
            digest = sha256(path.read_bytes()).hexdigest()
            hashes[rel] = digest
            spec = importlib.util.spec_from_file_location(name, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            sys.path.insert(0, str(path.parent))
            spec.loader.exec_module(module)
            loader = unittest.TestLoader()
            suite = loader.loadTestsFromModule(module)
            observation = collect_suite(suite, digest, loader.errors)
            if (Path(module.__file__).resolve() != path or sys.modules.get(name) is not module
                    or sha256(path.read_bytes()).hexdigest() != digest):
                gaps.append(f"source changed during collection: {rel}")
                continue
            gaps.extend(f"{rel}: {issue}" for issue in observation["gaps"])
            for row in observation["cases"]:
                prefix, _, suffix = row["id"].partition(".")
                if prefix != name or not suffix:
                    gaps.append(f"{rel}: foreign case {row['id']}")
                    continue
                key = f"test:{rel}::{suffix}"
                cases.append(dict(row, selector=key))
                seen.add(key)
        except (Exception, SystemExit) as exc:
            gaps.append(f"{rel}: {type(exc).__name__}: {exc}")
        finally:
            sys.path[:] = search
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous
    expected = {key for key in selectors if key.startswith("test:")
                and key[5:].partition("::")[0] in files}
    if not files:
        gaps.append("no reviewed files")
    return dict(mode="collected", files=hashes, cases=cases, matched=len(expected & seen),
                absent=sorted(expected - seen), extra=sorted(seen - expected), gaps=gaps)


class ObservedResult(unittest.TestResult):
    """Opt-in execution evidence, never used by the source scanner or suite collector."""

    def __init__(self, origin):
        super().__init__()
        self.origin = origin
        self.events = []

    def _event(self, test, status, parent=None):
        self.events.append(dict(id=test.id(), origin=self.origin, status=status,
                                parent=parent.id() if parent is not None else None))

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        status = "passed" if err is None else (
            "failed" if issubclass(err[0], test.failureException) else "error")
        self._event(subtest, status, test)

    def addSuccess(self, test):
        super().addSuccess(test)
        self._event(test, "passed")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._event(test, "failed")

    def addError(self, test, err):
        super().addError(test, err)
        self._event(test, "error")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self._event(test, "skipped", getattr(test, "test_case", None))

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self._event(test, "expected_failure")

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self._event(test, "unexpected_success")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", help="repository-relative Python source files")
    args = parser.parse_args()
    report = scan(Path.cwd(), args.files or None)
    print(json.dumps(report, sort_keys=True))
    return int(bool(report["gaps"]))


if __name__ == "__main__":
    raise SystemExit(main())
