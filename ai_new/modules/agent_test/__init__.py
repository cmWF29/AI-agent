"""Run the offline acceptance manifest or an explicitly selected console benchmark."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
import hashlib
import math
from io import StringIO
import multiprocessing
import os
import subprocess
from pathlib import Path
import sys
import traceback
import unittest

import yaml

from .private._gate_feedback import GateResult, command, repeat_command, report, run_extra, runner_issue

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent / "private"
CHECKS = HERE.parent / "data/checks.yaml"
DEMANDS = HERE.parents[1] / "agent_common/demand_engine/data/demands"
EXECUTION = HERE.parents[1] / "agent/todos/data/execution.yaml"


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


def _manifest():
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
        for flag in ("enabled", "browser", "parallel"):
            if flag in row and not isinstance(row[flag], bool):
                raise ValueError(f"{key}.{flag} requires a boolean")
        if row.get("parallel") and row.get("browser"):
            raise ValueError(f"{key}.parallel requires an offline check without browser acceptance")
        seen.add(key)
        cases = row.get("cases", [])
        if not isinstance(cases, list) or not cases:
            raise ValueError(f"{key}.cases must be a list of asserted cases and cannot be empty")
        optional = {"on_failure", "forbidden_fix"}
        for i, case in enumerate(cases):
            where = f"{key}.cases[{i}]"
            if not isinstance(case, dict):
                raise ValueError(f"{where} requires a case with a test name")
            extra = case.keys() - optional - {"test", "demands", "asserts", "observes"}
            if extra:
                raise ValueError(f"{where} has unknown fields {extra}")
            _validate_fields(case, where, ("test", "asserts", *(case.keys() & optional)), set(row["demands"]))
            if not case.get("demands") or len(set(case["demands"])) != len(case["demands"]):
                raise ValueError(f"{where}.demands requires one or more distinct demand IDs")
            if not all(part.isidentifier() for part in case["test"].split(".")):
                raise ValueError(f"{where}.test requires a method or qualified test name")
            if "observes" in case:
                events = case["observes"]
                if (not isinstance(events, list)
                        or not events or not all(isinstance(event, str) and event.strip() for event in events)
                        or len(set(events)) != len(events)):
                    raise ValueError(f"{where}.observes requires distinct events, demands and asserts")
    jobs = manifest.get("jobs")
    if "jobs" in manifest or any(row.get("parallel") for row in rows):
        if type(jobs) is not int or jobs < 1:
            raise ValueError("jobs requires a positive integer for parallel checks")
    return [row for row in rows if row.get("enabled", True)], jobs


def checks():
    return _manifest()[0]


def coverage_issues(rows, modules, demands, transitions):
    """Validate the enabled manifest before selection, including the discovery check itself."""
    active = [row for row in rows if row.get("enabled", True)]
    registered = Counter(row["module"].removeprefix("ai_new.modules.agent_test.private.") for row in active)
    for module in sorted(set(registered) | modules):
        if module not in modules or registered[module] != 1:
            yield (f"{module} has {registered[module]} enabled checks, source present={module in modules}. "
                   "Bind every test module exactly once.")
    cases = [case for row in active for case in row.get("cases", [])
             if case.get("demands") and case.get("asserts", "").strip()]
    missing = demands - {name for case in cases for name in case["demands"]}
    if missing:
        yield f"Missing asserted case links for {sorted(missing)}. Suite tags cannot cover a demand."
    declared = {f"{source}.{event}" for source, edges in transitions.items() for event in edges}
    observed = {event for case in cases for event in case.get("observes", [])}
    if declared != observed:
        yield (f"Frame event links differ from execution.yaml. Missing {sorted(declared - observed)}, "
               f"unknown {sorted(observed - declared)}. Bind each event to a case exercising its producer.")


def repository_issues(rows):
    modules = {".".join(path.relative_to(HERE).with_suffix("").parts) for path in HERE.rglob("test_*.py")}
    demands = {path.stem for path in DEMANDS.glob("*.yaml")}
    execution = yaml.safe_load(EXECUTION.read_bytes())
    transitions = execution.get("transitions") if isinstance(execution, dict) else None
    if not modules or not demands or not isinstance(transitions, dict) or not transitions:
        raise ValueError("Missing test modules, demands or execution.yaml transitions. Check the source tree.")
    for state, edges in transitions.items():
        if (not isinstance(state, str) or not isinstance(edges, dict)
                or any(not isinstance(v, str) or not v for v in (*edges.keys(), *edges.values()))):
            raise ValueError(f"{EXECUTION}: invalid transitions for {state!r}. Expected event and destination names.")
    return list(coverage_issues(rows, modules, demands, transitions))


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
    from ai_new.modules.agent_common.demand_engine.private import _lang, _schema
    path = DEMANDS / (demand + ".yaml")
    spec = _schema.flatten(yaml.safe_load(path.read_bytes()))
    print("  Source", path)
    print("  Declared calls", ", ".join(_lang.routes_of(spec["do"])) or "none")
    if nested := spec.get("effects", {}).get("demands"):
        print("  Effect demands", ", ".join(nested))
    explicit = False
    for row in linked:
        browser = row.get("browser", False)
        cases = [case for case in row.get("cases", []) if demand in case.get("demands", [])]
        if not cases:
            print(f"  Suite only [{row['id']}] {row['title']}\n    {command(row, browser=browser)}")
        for case in cases:
            explicit = True
            print(f"  Case [{row['id']}] {case['test']}")
            if case.get("observes"):
                print("    Frame events ", ", ".join(case["observes"]))
            print(f"    Expected  {case.get('asserts', row['expect'])}\n    {command(row, case['test'], browser=browser)}")
    if not explicit:
        print("No explicit case mapping for this demand.")
    return 0


class _BindingError(ValueError):
    def __init__(self, message, case=None):
        super().__init__(message)
        self.case = case


def bind_cases(row, ids):
    """Match the entire discovered suite before narrowing execution to --case."""
    duplicates = sorted(key for key, count in Counter(ids).items() if count > 1)
    if duplicates:
        raise _BindingError(f"Repeated unittest IDs in discovery: {duplicates}")
    bound = {}
    for case in row["cases"]:
        try:
            key = resolve_case(case["test"], ids)
        except ValueError as exc:
            raise _BindingError(str(exc), case) from exc
        if key in bound:
            raise _BindingError(f"Duplicate case binding for {key}", case)
        bound[key] = case
    if missing := sorted(set(ids) - bound.keys()):
        raise _BindingError(f"Unbound unittest cases: {missing}. Declare each test, its demands and its assertion.")
    return bound


@dataclass
class _Outcome:
    """Keep only counts and diagnostics. Test fixtures need not be pickleable."""
    testsRun: int = 0
    skipped: int = 0
    problems: dict = field(default_factory=lambda: defaultdict(list))

    @property
    def failed(self):
        return bool(self.problems)


def _execute(suite, bound):
    result = GateResult(bound)
    suite.run(result)
    return _Outcome(result.testsRun, len(result.skipped), result.problems(set(bound)))


def _worker(key, case):
    output = StringIO()
    with redirect_stdout(output), redirect_stderr(output):
        loader = unittest.TestLoader()
        suite = loader.loadTestsFromName(key)
        ids = [test.id() for test in iter_tests(suite)]
        if loader.errors or ids != [key]:
            raise ValueError(f"Worker expected {key}, discovered {ids}. " + "\n".join(loader.errors))
        outcome = _execute(suite, {key: case})
    return outcome, output.getvalue()


def _parallel(module, bound, jobs):
    total = _Outcome()
    # Spawn on every platform to keep parent patches and background threads out of workers.
    try:
        pool = ProcessPoolExecutor(max_workers=jobs, mp_context=multiprocessing.get_context("spawn"))
    except ValueError as exc:
        total.problems[module].append(
            f"Cannot start {jobs} workers. {exc}. Reduce --jobs or use --jobs 1 for serial execution.")
        return total
    print(f"  Running {len(bound)} cases in up to {jobs} worker processes.", flush=True)
    with pool:
        pending = {key: pool.submit(_worker, key, case) for key, case in bound.items()}
        # Collect in discovery order even if later cases finish first.
        for key, task in pending.items():
            try:
                outcome, output = task.result()
            except BrokenProcessPool as exc:
                # One worker exit can invalidate every pending future.
                total.problems[key].append(f"No worker result. BrokenProcessPool: {exc}")
                continue
            except Exception:
                total.problems[key].append("No worker result. " + traceback.format_exc())
                continue
            print(output, end="")
            total.testsRun += outcome.testsRun
            total.skipped += outcome.skipped
            for name, details in outcome.problems.items():
                total.problems[name].extend(details)
    return total


def _run(row, selectors, jobs=None):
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
    try:
        bound = bind_cases(row, ids)
    except _BindingError as exc:
        name = exc.case["test"] if exc.case else row["module"]
        report(row, name, f"{CHECKS.name} in {row['module']}: {exc}", exc.case)
        return None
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

    invalid = False
    for test in iter_tests(suite):
        if problem := runner_issue(test):
            report(row, test.id(), problem, bound.get(test.id()), test.id())
            invalid = True
    if invalid:
        return None

    selected = {key: bound[key] for key in ids if key in required}
    workers = min(jobs, len(selected)) if row.get("parallel") and jobs is not None else 1
    if workers > 1:
        try:
            result = _parallel(row["module"], selected, workers)
        except Exception:
            result = _Outcome()
            result.problems[row["module"]].append("Worker pool failed. " + traceback.format_exc())
    else:
        result = _execute(suite, selected)
    if not result.failed and not result.testsRun:
        result.problems[row["module"]].append("No discovered test ran. Check the suite and fixture setup.")
    for key, details in result.problems.items():
        selector = ".".join(key.split(".")[-2:]) if key in ids else None
        if selector and sum(name.endswith("." + selector) for name in ids) > 1:
            selector = key
        report(row, key, "\n".join(details), bound.get(key), selector)
    if result.failed and workers > 1:
        repeat = ["--only", row["id"]]
        for selector in selectors or ():
            repeat.extend(["--case", selector])
        print("  Repeat in parallel", repeat_command([*repeat, "--jobs", str(workers)]))
    return result


def source_snapshot(root):
    """Observe the worktree, including new source and checked-in release data."""
    if (root / ".git").exists():
        env = os.environ.copy()
        # Restoring os.environ on Windows can discard empty Git config values.
        for index in range(int(env.get("GIT_CONFIG_COUNT", 0))):
            env.setdefault(f"GIT_CONFIG_VALUE_{index}", "")
        files = subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=root, env=env)
        paths = (root / os.fsdecode(name) for name in files.split(b"\0") if name)
    else:
        # An unpacked tree has no index. Keep private runtime records out of the scan.
        paths = (path for path in root.rglob("*") if path.suffix in {".py", ".js", ".css", ".html", ".yaml"}
                 and ("data" not in path.parts or path.parent.name in {"data", "demands"}))
    snapshot = {}
    for path in paths:
        if path.is_symlink():
            payload = os.fsencode(path.readlink())
        elif path.is_file():
            payload = path.read_bytes()
        else:
            continue
        snapshot[path.relative_to(root).as_posix()] = (path.lstat().st_mtime_ns, hashlib.sha256(payload).hexdigest())
    return snapshot


def main(argv=None, *, extra=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    extra = extra or {}
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--only", action="append", help="Run an enabled check ID. Repeat to run several checks.")
    parser.add_argument("--case", action="append", help="With one --only, select a method or Class.method. Repeat for more.")
    parser.add_argument("--jobs", type=int, metavar="N",
                        help="Limit workers for parallel checks (checks.yaml default). Use 1 for serial execution.")
    parser.add_argument("--inspect-demand", help="Show declared links to this demand without running tests.")
    live = parser.add_argument_group("Live browser benchmark (separate from all offline checks)")
    live.add_argument("--benchmark", metavar="CASES.json", type=Path, help="Read fresh ticket goals, optional follow-ups and private delivery checks.")
    live.add_argument("--base-url", help="Hive console origin, including the scheme.")
    live.add_argument("--project", help="Project ID for every case.")
    live.add_argument("--profile", help="Model profile ID for every case.")
    live.add_argument("--budget-cny", type=float, help="Pause each new ticket at this estimated main-model cost in CNY.")
    live.add_argument("--results", metavar="RUN.json", type=Path, help="Save this batch or resume its acknowledged submissions.")
    live.add_argument("--allow-self-signed", action="store_true", help="Ignore TLS certificate errors for this run.")
    for name in extra:
        parser.add_argument("--" + name, action="store_true")
    args = parser.parse_args(argv)
    if args.jobs is not None and args.jobs < 1:
        print("--jobs requires a positive integer.")
        return 2
    additional = [key for key in extra if getattr(args, key)]
    offline = args.only or args.case or additional or args.jobs is not None
    required = (args.benchmark, args.base_url, args.project, args.profile, args.results)
    if args.budget_cny is not None and (not math.isfinite(args.budget_cny) or args.budget_cny <= 0):
        print("--budget-cny requires a finite positive amount.")
        return 2
    if any(value is not None for value in required) or args.allow_self_signed or args.budget_cny is not None:
        if not all(required) or offline or args.inspect_demand is not None:
            print("Use --benchmark CASES.json --base-url URL --project ID --profile PROFILE --results RUN.json "
                  "separately from offline checks. Use --allow-self-signed only for a trusted test endpoint.")
            return 2
        from .private import _benchmark
        return _benchmark.main(args)
    if args.inspect_demand is not None and offline:
        print("--inspect-demand cannot be combined with test execution options.")
        return 2
    if args.case and len(args.only or []) != 1:
        print("--case requires exactly one --only CHECK.")
        return 2
    try:
        before = None if args.inspect_demand is not None else source_snapshot(ROOT)
        rows, jobs = _manifest()
        available = {row["id"]: row for row in rows}
        if issues := repository_issues(available.values()):
            raise ValueError("\n".join(issues))
    except (ValueError, OSError, yaml.YAMLError, subprocess.CalledProcessError) as exc:
        print(f"{CHECKS}: {exc}")
        print("Expected a complete enabled manifest. Inspect the named source and case bindings.")
        print("Avoid disabling gates or adding unrelated links. Repeat with python -B test_start.py")
        return 2
    if args.inspect_demand is not None:
        return _inspect_demand(args.inspect_demand, available.values())
    print("Offline mechanism checks. The scripted browser uses simulated replies. Live tickets require --benchmark.")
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
        result = _run(row, args.case, args.jobs or jobs)
        if result is None and args.case:
            return 1
        if result is not None:
            count += result.testsRun
            skipped += result.skipped
            if not result.failed:
                print(f"  PASS ({result.testsRun} unittest cases, {result.skipped} skipped)")
                continue
        failures.append(key)
    extra_flags = {"--" + name for name in additional}
    repeat = [arg for arg in argv if arg not in extra_flags]
    for key in additional:
        passed = run_extra(key, *extra[key], repeat)
        outcomes[key] = "PASS" if passed else "FAIL"
        if not passed:
            failures.append(key)
    try:
        after = source_snapshot(ROOT)
        changed = sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))
    except (OSError, subprocess.CalledProcessError) as exc:
        changed = [str(exc)]
    if changed:
        failures.append("source-stability")
        print("FAIL source changed during acceptance. Expected a single stable revision.")
        print("Observed", *changed, sep="\n  ")
        print("Inspect concurrent edits and file access. Avoid combining results from different revisions.")
        print("Repeat", repeat_command(argv))
    summary = [f"{len(selected)} checks", f"{count} unittest cases", f"{skipped} skipped"]
    summary.extend(f"{key} {status}" for key, status in outcomes.items())
    print(", ".join([*summary, f"failed {failures}"]))
    return int(bool(failures))
