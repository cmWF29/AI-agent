"""Show unittest evidence once, alongside the matching acceptance declaration."""
from collections import defaultdict
from contextlib import AbstractContextManager, contextmanager, ExitStack
from functools import partial
import inspect
import shutil
import sys
import traceback
import unittest
from unittest.mock import patch


_STANDARD_RUNNERS = (unittest.TestCase._callTestMethod, unittest.IsolatedAsyncioTestCase._callTestMethod)


def runner_issue(test):
    """Check the bound method, including generated and inherited cases."""
    method = getattr(test, getattr(test, "_testMethodName", ""), None)
    runner = getattr(type(test), "_callTestMethod", None)
    if runner is unittest.TestCase._callTestMethod and inspect.iscoroutinefunction(method):
        return (f"{test.id()} is async but unittest.TestCase will not await it. "
                "Use unittest.IsolatedAsyncioTestCase or a runner that awaits the method.")
    if runner in _STANDARD_RUNNERS and (inspect.isgeneratorfunction(method) or inspect.isasyncgenfunction(method)):
        return f"{test.id()} returns a generator that unittest will not iterate. Run assertions inside the test."


class _DeferredTest(AssertionError):
    """The runner never executed the returned work, even if the test expected a failure."""


def _checked_return(value):
    if inspect.isawaitable(value):
        if inspect.iscoroutine(value):
            value.close()
        raise _DeferredTest("Test returned an awaitable that unittest will not await. "
                            "Await it inside an IsolatedAsyncioTestCase method.")
    if inspect.isgenerator(value) or inspect.isasyncgen(value):
        if inspect.isgenerator(value):
            value.close()
        raise _DeferredTest("Test returned a generator that unittest will not iterate. "
                            "Run the assertions inside the test.")
    return value


@contextmanager
def _frame_evidence(observed):
    """Check continuity across reductions, including a drained event list and a rebuilt request."""
    from ai_new.modules.agent.todos.private import _contract, _frames

    apply, rewind = _frames.transition, _frames.rewind_request
    # Frames are plain dicts. Keep one reference per identity until this case ends
    # to prevent id reuse. Never copy the frame, its event stream or prior turns.
    latest = {}
    failure = None

    def fail(message):
        nonlocal failure
        failure = failure or message
        raise AssertionError(message)

    def check(frame, boundary):
        state = frame.get("state")
        if id(frame) in latest:
            _, expected, previous = latest[id(frame)]
        elif frame.get("events"):
            # A frame read from storage can enter midway through its lifetime.
            expected, previous = frame["events"][-1]["target"], "the restored event"
        else:
            return state
        if state != expected:
            fail(f"Frame {frame.get('path') or '<root>'} before {boundary}. "
                 f"Expected {expected!r} after {previous}. Observed {state!r}. "
                 "Inspect state writes outside the transition or checked request rewind.")
        return state

    def watch(frame, event, **details):
        state, index = check(frame, event), len(frame["events"])
        expected = _contract.transitions().get(state, {}).get(event)
        target = apply(frame, event, **details)
        actual = frame["events"][index:]
        wanted = dict(state=state, event=event, target=expected, **details)
        if not expected or target != expected or frame["state"] != expected or actual != [wanted]:
            fail(f"Expected {wanted!r}. Observed {actual!r}, state={frame['state']!r}, "
                 f"returned={target!r}. Inspect the frame transition and rule binding.")
        edge = f"{state}.{event}"
        latest[id(frame)] = (frame, target, edge)
        observed.add(edge)
        return target

    def watch_rewind(frame, number):
        state = check(frame, "request rewind")
        count = len(frame["events"])
        event = frame["events"][-1] if count else {}
        previous = frame["events"][-2] if count > 1 else None
        source = event.get("state")
        matches = (event.get("event") == "request" and event.get("practice") == number
                   and event.get("target") == state == _contract.transitions().get(source, {}).get("request"))
        result = rewind(frame, number)
        if (not matches or len(frame["events"]) != count - 1 or frame["state"] != source
                or (count > 1 and frame["events"][-1] is not previous)):
            fail(f"Expected rewind of request {number} from {state!r} to {source!r}. "
                 f"Observed state={frame['state']!r}, events={len(frame['events'])}. "
                 "Inspect the pending request and the consumed event.")
        latest[id(frame)] = (frame, source, "request rewind")
        return result

    with patch.object(_frames, "transition", watch), patch.object(_frames, "rewind_request", watch_rewind):
        yield
    if failure:
        # A production error handler may have returned an ordinary failure receipt.
        raise AssertionError(failure)
    for frame, _, _ in latest.values():
        check(frame, "case completion")


@contextmanager
def _evidence(test, case):
    """Observe the test body only. Setup and teardown assertions cannot certify an empty test."""
    if not case.get("asserts"):
        yield
        return
    asserted = set()
    observed = set()

    @contextmanager
    def completed(name, manager):
        # Unittest checks the exception, warning or log records on exit.
        with manager as evidence:
            yield evidence
        asserted.add(name)

    def record(name, original, *args, **kwargs):
        value = original(*args, **kwargs)
        if isinstance(value, AbstractContextManager):
            return completed(name, value)
        asserted.add(name)
        return value

    with ExitStack() as stack:
        for name in dir(unittest.TestCase):
            if name.startswith("assert") and callable(original := getattr(test, name, None)):
                stack.enter_context(patch.object(test, name, partial(record, name, original)))
        if events := case.get("observes"):
            stack.enter_context(_frame_evidence(observed))
        yield
    if not asserted:
        raise AssertionError("No unittest assertion ran in the bound test body. Check early exits and empty loops.")
    if events and not observed.issuperset(events):
        raise AssertionError(f"Missing frame events {sorted(set(events) - observed)}. "
                             f"Observed {sorted(observed)}. Trace the event producer and its frame.")


def _checked_call(runner, case, verified, method):
    """Observe the return before unittest discards it. Keep the runner's own async dispatch."""
    def sync():
        with _evidence(runner.__self__, case):
            result = _checked_return(method())
        verified.add(runner.__self__.id())
        return result

    async def awaited():
        with _evidence(runner.__self__, case):
            result = _checked_return(await method())
        verified.add(runner.__self__.id())
        return result

    isolated = runner.__func__ is unittest.IsolatedAsyncioTestCase._callTestMethod
    return runner(awaited if isolated and inspect.iscoroutinefunction(method) else sync)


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
    def __init__(self, bound=None):
        super().__init__()
        self.bound = bound or {}
        self.verified = set()
        self.passed = set()
        self.failed = False

    def startTest(self, test):
        super().startTest(test)
        runner = getattr(type(test), "_callTestMethod", None)
        if runner in _STANDARD_RUNNERS and "_callTestMethod" not in vars(test):
            test._callTestMethod = partial(_checked_call, test._callTestMethod, self.bound.get(test.id(), {}), self.verified)

    def stopTest(self, test):
        runner = getattr(test, "_callTestMethod", None)
        if isinstance(runner, partial) and runner.func is _checked_call:
            del test._callTestMethod
        super().stopTest(test)

    def _is_relevant_tb_level(self, tb):
        # Otherwise unittest truncates assertion traces at the outer call, hiding the test frame.
        return tb.tb_frame.f_code is _checked_call.__code__ or super()._is_relevant_tb_level(tb)

    def addExpectedFailure(self, test, err):
        if isinstance(err[1], _DeferredTest):
            self.addFailure(test, err)
        else:
            super().addExpectedFailure(test, err)

    def addSuccess(self, test):
        # A caller can also run a suite directly without the CLI preflight.
        if problem := runner_issue(test):
            self.failures.append((test, problem))
        elif self.bound.get(test.id(), {}).get("asserts") and test.id() not in self.verified:
            self.failures.append((test, "The bound case bypassed assertion and event observation. Check its runner."))
        else:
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

        def case_id(test):
            # A regular TestCase can also have a method named test_case.
            parent = getattr(test, "test_case", None)
            return parent.id() if isinstance(parent, unittest.TestCase) else test.id()

        def record(test, message):
            key = case_id(test)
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
            key = case_id(test)
            if key in required or not self.passed or (required - self.passed and not isinstance(test, unittest.TestCase)):
                record(test, f"Skipped. {reason}")
        for key in sorted(required - self.passed - groups.keys()):
            groups[key].append("Required case did not run. Check suite and fixture setup.")
        return groups
