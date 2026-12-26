"""Show unittest evidence once, alongside the matching acceptance declaration."""
from collections import defaultdict
import shutil
import sys
import traceback
import unittest


def repeat_command(args):
    python = "python"
    if sys.platform == "win32" and sys.prefix == sys.base_prefix and shutil.which("py"):
        python = f"py -{sys.version_info.major}.{sys.version_info.minor}"
    return f"{python} -B test_start.py " + " ".join(args)


def command(row, selector=None, *, browser=False):
    args = ["--only", row["id"]]
    if selector:
        args.extend(["--case", selector])
    if browser:
        args.append("--browser")
    return repeat_command(args)


def run_extra(name, run, inspect, args):
    print(f"\n== {name}", flush=True)
    try:
        problems = run()
    except Exception:
        problems = [traceback.format_exc()]
    if problems:
        print("  Observed", "\n".join(problems))
        print(" ", inspect)
        print("  Repeat", repeat_command(args + ["--" + name]))
    print(f"  {name.capitalize()} result: {'FAIL' if problems else 'PASS'}")
    return not problems


def report(row, name, observed, case=None, selector=None):
    case = case or {}
    print(f"  FAIL case         {name}")
    print("  Observed         ", observed.rstrip())
    print("  Expected         ", case.get("asserts", row["expect"]))
    if case.get("demands"):
        print("  Affected demands ", ", ".join(case["demands"]))
    elif row["demands"]:
        print(f"  Suite only        [{row['id']}] in agent_test/data/checks.yaml (no case mapping)")
    print("  Inspect          ", case.get("on_failure", row["on_failure"]))
    print("  Avoid            ", case.get("forbidden_fix", row["forbidden_fix"]))
    print("  Repeat           ", command(row, selector))


class GateResult(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.passed = set()
        self.failed = False

    def addSuccess(self, test):
        self.passed.add(test.id())

    def _exc_info_to_string(self, err, test):
        # Lead with the exception and its diff. Keep unittest's filtered stack once.
        trace = super()._exc_info_to_string(err, test)
        detail = "".join(traceback.format_exception_only(*err[:2]))
        if trace.endswith(detail):
            return detail + trace.removesuffix(detail)
        return trace

    def problems(self, required):
        groups = defaultdict(list)

        def record(test, message):
            key = getattr(test, "test_case", test).id()
            params = test.id().removeprefix(key).strip()
            groups[key].append(f"{params} {message.rstrip()}".strip())

        for test, trace in self.failures + self.errors:
            record(test, trace)
        for test in self.unexpectedSuccesses:
            record(test, "Unexpected success under unittest.expectedFailure.")
        for test, trace in self.expectedFailures:
            if test.id() in required:
                record(test, f"Required case marked expectedFailure. {trace}")
        for test, reason in self.skipped:
            key = getattr(test, "test_case", test).id()
            if key in required or not self.passed or (required - self.passed and not isinstance(test, unittest.TestCase)):
                record(test, f"Skipped. {reason}")
        for key in sorted(required - self.passed - groups.keys()):
            groups[key].append("Required case did not run. Check suite and fixture setup.")
        return groups
