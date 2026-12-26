"""Run the independent acceptance manifest without loading live ticket data."""
import argparse
from pathlib import Path
import sys
import traceback
import unittest

import yaml

from .private._gate_feedback import GateResult, command, report, run_extra

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent / "private"
CHECKS = HERE.parent / "data/checks.yaml"
DEMANDS = HERE.parents[1] / "agent_common/demand_engine/data/demands"


def _validate_fields(entry, where, fields, demands):
    for key in fields:
        if not isinstance(entry.get(key), str) or not entry[key].strip():
            raise ValueError(f"{where}.{key} requires nonempty text")
    names = entry.get("demands", [])
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
        raise ValueError(f"{where}.demands requires a list of demand IDs")
    unknown = set(names) - demands
    if unknown:
        raise ValueError(f"{where}.demands outside the declared demands: {sorted(unknown)}")


def checks():
    manifest = yaml.safe_load(CHECKS.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or not isinstance(manifest.get("checks"), list):
        raise ValueError("checks must be a list")
    rows = manifest["checks"]
    demands = {path.stem for path in DEMANDS.glob("*.yaml")}
    seen = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or "demands" not in row:
            raise ValueError(f"checks[{index}] requires a check with demands")
        key = row.get("id", f"checks[{index}]")
        _validate_fields(row, key, ("id", "module", "title", "kind", "expect", "on_failure", "forbidden_fix"), demands)
        if key in seen:
            raise ValueError(f"duplicate check {key}")
        if "browser" in row and not isinstance(row["browser"], bool):
            raise ValueError(f"{key}.browser requires a boolean")
        seen.add(key)
        cases = row.get("cases", [])
        if not isinstance(cases, list):
            raise ValueError(f"{key}.cases must be a list")
        optional = {"asserts", "on_failure", "forbidden_fix"}
        for i, case in enumerate(cases):
            where = f"{key}.cases[{i}]"
            if not isinstance(case, dict):
                raise ValueError(f"{where} requires a case with a test name")
            extra = case.keys() - optional - {"test", "demands"}
            if extra:
                raise ValueError(f"{where} has unknown fields {extra}")
            _validate_fields(case, where, {"test"} | (case.keys() & optional), set(row["demands"]))
            if not all(part.isidentifier() for part in case["test"].split(".")):
                raise ValueError(f"{where}.test requires a method or qualified test name")
    return [row for row in rows if row.get("enabled", True)]


def iter_tests(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from iter_tests(item)
        else:
            yield item


def resolve_case(name, ids):
    matches = [key for key in ids if key == name or key.endswith("." + name)]
    if not matches:
        raise ValueError(f"No discovered case matches {name!r}")
    if len(matches) > 1:
        raise ValueError(f"Ambiguous case {name!r}. Choose a unique ID from {', '.join(matches)}")
    return matches[0]


def _inspect_demand(demand, rows):
    print(f"{demand} in {CHECKS.name} (declarations only, no tests run or coverage proven)")
    linked = [row for row in rows if demand in row["demands"]]
    if not linked:
        print(f"No enabled check declares demand {demand!r}.")
        return 2
    explicit = False
    for row in linked:
        browser = row.get("browser", False)
        cases = [case for case in row.get("cases", []) if demand in case.get("demands", [])]
        if not cases:
            print(f"  Suite only [{row['id']}] {row['title']}\n    {command(row, browser=browser)}")
        for case in cases:
            explicit = True
            print(f"  Case [{row['id']}] {case['test']}")
            print(f"    Expected  {case.get('asserts', row['expect'])}\n    {command(row, case['test'], browser=browser)}")
    if not explicit:
        print("No explicit case mapping for this demand.")
    return 0


def _run(row, selectors):
    loader = unittest.TestLoader()
    try:
        suite = loader.loadTestsFromName(row["module"])
    except Exception:
        report(row, row["module"], traceback.format_exc())
        return None
    if loader.errors:
        report(row, row["module"], "\n".join(loader.errors))
        return None

    tests = list(iter_tests(suite))
    ids = [test.id() for test in tests]
    bound = {}
    for case in row.get("cases", []):
        try:
            key = resolve_case(case["test"], ids)
            if key in bound:
                raise ValueError(f"Duplicate case binding for {key}")
        except ValueError as exc:
            report(row, case["test"], f"{CHECKS.name} in {row['module']}: {exc}", case)
            return None
        bound[key] = case
    required = set(bound)
    if selectors:
        required = set()
        try:
            for selector in selectors:
                key = resolve_case(selector, ids)
                if key in required:
                    raise ValueError(f"Duplicate selection for {key}")
                required.add(key)
        except ValueError as exc:
            print(f"{row['module']}: {exc}. Check --case against the discovered methods.")
            print("Run the whole check with", command(row))
            return None
        suite = unittest.TestSuite(test for test in tests if test.id() in required)
    if not tests:
        report(row, row["module"], "No unittest cases discovered.")
        return None

    result = GateResult()
    suite.run(result)
    problems = result.problems(required)
    if not problems and not result.testsRun:
        problems[row["module"]].append("No discovered test ran. Check the suite and fixture setup.")
    for key, details in problems.items():
        selector = ".".join(key.split(".")[-2:]) if key in ids else None
        if selector and sum(name.endswith("." + selector) for name in ids) > 1:
            selector = key
        report(row, key, "\n".join(details), bound.get(key), selector)
    result.failed = bool(problems)
    return result


def main(argv=None, *, extra=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    extra = extra or {}
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--only", action="append", help="Run an enabled check ID. Repeat to run several checks.")
    parser.add_argument("--case", action="append", help="With one --only, select a method or Class.method. Repeat for more.")
    parser.add_argument("--inspect-demand", help="Show declared links to this demand without running tests.")
    for name in extra:
        parser.add_argument("--" + name, action="store_true")
    args = parser.parse_args(argv)
    additional = [key for key in extra if getattr(args, key)]
    if args.inspect_demand is not None and (args.only or args.case or additional):
        print("--inspect-demand cannot be combined with test execution options.")
        return 2
    if args.case and len(args.only or []) != 1:
        print("--case requires exactly one --only CHECK.")
        return 2
    try:
        available = {row["id"]: row for row in checks()}
    except (ValueError, OSError, yaml.YAMLError) as exc:
        print(f"{CHECKS}: {exc}")
        return 2
    if args.inspect_demand is not None:
        return _inspect_demand(args.inspect_demand, available.values())
    for path in (ROOT, HERE):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    selected = args.only or list(available)
    if not selected or len(set(selected)) != len(selected) or set(selected) - available.keys():
        print("Select distinct enabled checks from", ", ".join(available))
        return 2
    failures = []
    outcomes = dict.fromkeys(extra, "not run")
    count = 0
    skipped = 0
    for key in selected:
        row = available[key]
        print(f"\n[{key}] {row['title']}", flush=True)
        if row.get("browser") and "browser" not in additional:
            print("  Browser acceptance not run. Include it with", command(row, browser=True))
            outcomes["browser"] = "not run"
        result = _run(row, args.case)
        if result is None and args.case:
            return 1
        if result is not None:
            count += result.testsRun
            skipped += len(result.skipped)
            if not result.failed:
                print(f"  PASS ({result.testsRun} unittest cases, {len(result.skipped)} skipped)")
                continue
        failures.append(key)
    extra_flags = {"--" + name for name in additional}
    repeat = [arg for arg in argv if arg not in extra_flags]
    for key in additional:
        passed = run_extra(key, *extra[key], repeat)
        outcomes[key] = "PASS" if passed else "FAIL"
        if not passed:
            failures.append(key)
    summary = [f"{len(selected)} checks", f"{count} unittest cases", f"{skipped} skipped"]
    summary.extend(f"{key} {status}" for key, status in outcomes.items())
    print(", ".join([*summary, f"failed {failures}"]))
    return int(bool(failures))
