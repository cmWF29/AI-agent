"""Exercise the acceptance entry point with isolated declarations and real unittest outcomes."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import sys
import logging
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest.mock import patch
import warnings

import yaml

from ai_new.modules import agent_test
from ai_new.modules.agent_test import source_snapshot
import test_start


class ExecutionMutations(unittest.TestCase):
    def verify_failure(self, name, *observations, check="ticket-execution", owner="TicketExecution"):
        """Run the real acceptance case against an in-memory production fault."""
        row, = [row for row in agent_test.checks() if row["id"] == check]
        case, = [case for case in row["cases"] if case["test"] == name]
        output = StringIO()
        with redirect_stdout(output):
            result = agent_test._run(row, [name])
        report = output.getvalue()
        self.assertIsNotNone(result, report)
        self.assertEqual((result.testsRun, result.failed), (1, True), report)
        for fragment in (*observations, case["asserts"], case["on_failure"], case["forbidden_fix"],
                         ", ".join(case["demands"]), f"test_start.py --only {check} --case {owner}.{name}"):
            self.assertIn(fragment, report)

    def test_line_clipping_fails_the_assignment_range_check(self):
        from ai_new.modules.agent.todos.private import _context
        project = _context.assignment_excerpt

        def clip(text, part):
            excerpt, spans = project(text, part)
            return excerpt.split("\n", 1)[0], spans

        with patch.object(_context, "assignment_excerpt", clip):
            self.verify_failure("test_multiline_assignment_excerpts_keep_configured_edges_and_source_offsets",
                                "Assignment excerpt differs from the configured character ranges.",
                                check="todo-format", owner="TodoToolSuggestionTest")

    def test_detached_checkpoint_fallback_fails_the_selected_revision_check(self):
        from contextlib import closing
        import sqlite3
        from ai_new.modules.agent_common.store.private._journal import Journal

        name = "test_missing_historical_rows_cannot_use_the_current_revision"
        read, available = Journal.read, Journal.available
        substituted, admitted = set(), set()

        def substitute(log, bucket, key=None):
            rows = read(log, bucket, key)
            if bucket == "decision" and not rows:
                rows = read(log, "detached", key)
                if rows:
                    substituted.add(bucket)
            if bucket == "ticket" and key is None and "state" not in rows:
                rows.update(read(log, "detached", "state"))
                if "state" in rows:
                    substituted.add(bucket)
            return rows

        def admit_detached(log, payload):
            # Simulate the same namespace error in the independent admission lookup.
            # Check the real anchors on an isolated copy. Never change the source journal.
            waiting = payload.get("waiting")
            if waiting is None or not read(log, "detached"):
                return available(log, payload)
            with TemporaryDirectory() as directory:
                shadow = Journal(Path(directory), payload["ref"])
                moved = set()
                with closing(sqlite3.connect(log.path)) as source, closing(sqlite3.connect(shadow.path)) as db:
                    source.backup(db)
                    with db:
                        for bucket, key in (("decision", str(waiting)), ("ticket", "state")):
                            if db.execute("UPDATE rows SET bucket=? WHERE bucket='detached' AND name=? AND rev=?",
                                          (bucket, key, log.revision)).rowcount:
                                moved.add(bucket)
                accepted = available(shadow, payload)
                if accepted:
                    admitted.update(moved)
                return accepted

        with patch.object(Journal, "read", substitute):
            # A faulty read alone cannot satisfy the independent commit check.
            row, = [row for row in agent_test.checks() if row["id"] == "ticket-execution"]
            output = StringIO()
            with redirect_stdout(output):
                result = agent_test._run(row, [name])
            self.assertIsNotNone(result, output.getvalue())
            self.assertEqual((result.testsRun, result.failed), (1, False), output.getvalue())
            self.assertEqual(substituted, {"decision"})
            substituted.clear()
            with patch.object(Journal, "available", admit_detached):
                self.verify_failure(name, "Fork accepted missing decision", "Fork accepted missing ticket")
            self.assertEqual(admitted, {"decision", "ticket"})
            self.assertEqual(substituted, admitted)

    def test_reordered_step_replies_fail_at_the_callers_request(self):
        from ai_new.modules.agent.todos.private import _frames
        collect = _frames.checklist_output

        def reverse(ctx, frame):
            return collect(ctx, dict(frame, returns=list(reversed(frame["returns"]))))

        with patch.object(_frames, "checklist_output", reverse):
            self.verify_failure("test_one_revision_through_run_recovery_and_forks",
                                "Initiating Checklist call collected replies out of order")


class GateFeedback(unittest.TestCase):
    def setUp(self):
        self.fixture = ModuleType("_feedback_probe")
        self.manifest = Path(self.enterContext(TemporaryDirectory())) / "checks.yaml"
        self.enterContext(patch.object(agent_test, "CHECKS", self.manifest))
        self.coverage = self.enterContext(patch.object(agent_test, "repository_issues", return_value=[]))
        self.snapshot = self.enterContext(patch.object(agent_test, "source_snapshot", return_value={}))
        self.enterContext(patch.dict(sys.modules, {self.fixture.__name__: self.fixture}))
        self.row = dict(id="probe", module=self.fixture.__name__, title="Probe", kind="unit",
                        demands=["ticket-run", "todo-prompt"], expect="Group expectation",
                        on_failure="Group location", forbidden_fix="Group boundary", cases=[])
        self.rows = [self.row]
        self.calls = []

    def test_preflight_cannot_be_disabled_by_removing_its_own_entry(self):
        self.suite(test_ok=lambda case: self.calls.append(case.id()))
        self.coverage.side_effect = lambda rows: list(agent_test.coverage_issues(
            rows, {self.fixture.__name__, "test_discovery"}, {"ticket-run"}, {"slots": {"assembled": "preparing"}}))
        for args in ((), ("--only", "probe"), ("--inspect-demand", "ticket-run")):
            with self.subTest(args=args):
                code, output = self.cli(*args)
                self.assertEqual(code, 2, output)
                for fragment in ("test_discovery has 0", "ticket-run", "assembled", "Expected", "Avoid", "test_start.py"):
                    self.assertIn(fragment, output)
        self.assertEqual(self.calls, [])

    def test_required_case_needs_an_executed_assertion_and_its_declared_events(self):
        from ai_new.modules.agent.todos.private import _frames
        from _prompt_fixture import bind_case

        def probe(case):
            bind_case(case)
            frame = _frames.create(dict(input="assignment"))
            _frames.transition(frame, "assembled")
            case.assertEqual(frame["state"], "preparing")

        self.suite(test_probe=probe, setUp=lambda case: case.assertTrue(True))
        link = dict(test="test_probe", demands=["ticket-run"], asserts="Enter preparation.", observes=["slots.assembled"])
        self.row["cases"] = [link]
        self.assertEqual(self.cli()[0], 0)
        apply = _frames.transition

        def change_target(frame, event, **details):
            target = apply(frame, event, **details)
            frame["events"][-1]["target"] = "different"
            return target

        with patch.object(_frames, "transition", change_target):
            code, text = self.cli()
        self.assertEqual(code, 1, text)
        for fragment in ("different", "preparing", "Inspect the frame transition", "Enter preparation."):
            self.assertIn(fragment, text)
        link["observes"] = ["preparing.request"]
        code, text = self.cli("--only", "probe", "--case", "test_probe")
        self.assertEqual(code, 1, text)
        for fragment in ("Missing frame events ['preparing.request']", "Observed ['slots.assembled']", "Enter preparation.",
                         "Group boundary", "test_start.py --only probe --case Probe.test_probe"):
            self.assertIn(fragment, text)
        del link["observes"]
        self.fixture.Probe.test_probe = lambda case: None
        code, text = self.cli()
        self.assertEqual(code, 1, text)
        self.assertIn("No unittest assertion ran", text)

    def test_context_assertions_require_a_successful_exit(self):
        def unused(case):
            case.assertRaises(ValueError)
            case.assertRaisesRegex(ValueError, "number")
            case.assertLogs()
            case.assertNoLogs()
            case.assertWarns(RuntimeWarning)

        def failed(case):
            try:
                with case.assertRaises(ValueError):
                    pass
            except AssertionError:
                pass

        def interrupted(case):
            try:
                with case.assertLogs():
                    raise RuntimeError("interrupted")
            except RuntimeError:
                pass

        def completed(case):
            with case.assertRaises(ValueError) as caught:
                raise ValueError("number")
            if str(caught.exception) != "number":
                case.fail("Lost the original context result")

        def logged(case):
            with case.assertLogs("probe") as records:
                logging.getLogger("probe").warning("warning")
            if records.output != ["WARNING:probe:warning"]:
                case.fail("Lost the recorded log message")

        self.row["cases"] = [dict(test="test_case", asserts="Check the observed failure.")]
        for method in (unused, failed, interrupted):
            with self.subTest(method=method.__name__):
                self.suite(test_case=method)
                code, text = self.cli()
                self.assertEqual(code, 1, text)
                for detail in ("No unittest assertion ran", "Check the observed failure.", "Group boundary",
                               "test_start.py --only probe --case Probe.test_case"):
                    self.assertIn(detail, text)
        for method in (completed, logged, lambda case: case.assertRaises(ValueError, int, "invalid")):
            with self.subTest(method=method.__name__):
                self.suite(test_case=method)
                code, text = self.cli()
                self.assertEqual(code, 0, text)

    def test_frame_continuity_catches_dynamic_alias_writes_and_allows_request_rewind(self):
        from ai_new.modules.agent.todos.private import _frames
        from _prompt_fixture import bind_case

        def choose():
            return "waiting_model"

        def f(a):
            a["state"] = choose()

        def probe(case):
            bind_case(case)
            # Same path, distinct objects. Both source states accept block.
            first = _frames.create(dict(input="first"))
            second = _frames.create(dict(input="second"))
            _frames.transition(first, "assembled")
            _frames.take_events(first, {})
            _frames.transition(second, "assembled")
            _frames.transition(second, "request", practice=3)
            _frames.rewind_request(second, 3)
            _frames.transition(second, "request", practice=3)
            _frames.block(dict(stack=[second]))
            if mutation in {"between", "caught"}:
                f(first)
            if mutation == "caught":
                try:
                    _frames.block(dict(stack=[first]))
                except AssertionError:
                    first["state"] = "preparing"
            _frames.block(dict(stack=[first]))
            case.assertEqual(first["state"], second["state"])
            if mutation == "tail":
                f(second)

        self.suite(test_probe=probe)
        self.row["cases"] = [dict(test="test_probe", demands=["ticket-run"], asserts="Preserve frame ownership.",
                                  observes=["slots.assembled", "preparing.request", "waiting_model.block"])]
        mutation = None
        code, text = self.cli()
        self.assertEqual(code, 0, text)
        for mutation, expected in (("between", "Expected 'preparing' after slots.assembled"),
                                   ("caught", "Expected 'preparing' after slots.assembled"),
                                   ("tail", "Expected 'blocked' after waiting_model.block")):
            with self.subTest(mutation=mutation):
                code, text = self.cli("--only", "probe")
                self.assertEqual(code, 1, text)
                for fragment in (expected, "Observed 'waiting_model'", "Preserve frame ownership.",
                                 "Group boundary", "test_start.py --only probe --case Probe.test_probe"):
                    self.assertIn(fragment, text)
        mutation = None
        rewind = _frames.rewind_request

        def wrong_rewind(frame, number):
            rewind(frame, number)
            f(frame)

        with patch.object(_frames, "rewind_request", wrong_rewind):
            code, text = self.cli()
        self.assertEqual(code, 1, text)
        self.assertIn("Expected rewind of request 3", text)

    def test_changed_source_invalidates_the_final_result(self):
        directory = self.manifest.parent / "source"
        directory.mkdir()
        policy = directory / "rules.yaml"
        policy.write_text("version: original")

        def change_source(case):
            policy.write_text("version: changed")
            (directory / "new.py").write_text("pass")

        self.snapshot.side_effect = lambda root: source_snapshot(directory)
        self.suite(test_change=change_source)
        code, text = self.cli("--only", "probe")
        self.assertEqual(code, 1, text)
        self.assertIn("failed ['source-stability']", text.splitlines()[-1])
        for fragment in ("rules.yaml", "new.py", "Expected", "Inspect", "Avoid", "test_start.py --only probe"):
            self.assertIn(fragment, text)

    def suite(self, name="Probe", **methods):
        methods["__module__"] = self.fixture.__name__
        setattr(self.fixture, name, type(name, (unittest.TestCase,), methods))

    def cli(self, *args):
        self.manifest.write_text(yaml.safe_dump(dict(checks=self.rows)), encoding="utf-8")
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            code = test_start.main(args)
        return code, output.getvalue()

    def test_subtests_keep_diff_and_case_guidance_once(self):
        def mismatch(case):
            with case.subTest(stage="write"):
                for name in ("first", "second"):
                    with case.subTest(name=name):
                        case.assertEqual("actual\nbody", "wanted\nbody")

        self.suite(test_compare=mismatch)
        self.row["cases"] = [dict(test="test_compare", demands=["ticket-run"], asserts="Case expectation",
                                  on_failure="Case location", forbidden_fix="Case boundary")]
        code, text = self.cli()
        self.assertEqual(code, 1, text)
        for fragment in ("Probe.test_compare", "stage='write'", "name='first'", "name='second'",
                         "- actual", "+ wanted", "Case location", "Case boundary", "ticket-run",
                         "-B test_start.py --only probe --case Probe.test_compare"):
            self.assertIn(fragment, text)
        self.assertEqual(text.count("Traceback (most recent call last)"), 2)
        self.assertEqual(text.count("Case expectation"), 1)
        self.assertNotIn("todo-prompt", text)
        self.assertNotIn("Group", text)
        self.assertLess(text.index("AssertionError"), text.index("Traceback"))

    def test_errors_use_partial_or_group_guidance_and_repeat_exactly(self):
        def broken(case):
            self.calls.append(case.id())
            raise RuntimeError("original cause")

        self.suite(test_one=broken, test_two=broken)
        self.row["cases"] = [dict(test="Probe.test_one", asserts="One expectation")]
        code, text = self.cli("--only", "probe")
        self.assertEqual(code, 1, text)
        self.assertEqual(len(self.calls), 2)
        for fragment in ("One expectation", "Group expectation", "Group location", "Group boundary",
                         "Suite only", "RuntimeError: original cause", "Traceback"):
            self.assertIn(fragment, text)
        self.assertNotIn("Affected demands", text)
        self.assertNotIn("todo-prompt", text)
        self.assertNotIn("ticket-run", text)
        self.assertIn("[probe] in agent_test/data/checks.yaml", text)
        repeat = next(line for line in text.splitlines() if " --case Probe.test_two" in line)
        self.calls.clear()
        self.assertEqual(self.cli(*repeat.split("test_start.py ")[1].split())[0], 1)
        self.assertEqual(self.calls, ["_feedback_probe.Probe.test_two"])

    def test_only_unique_selected_cases_run(self):
        def collect(case):
            self.calls.append(case.id())

        self.suite(test_shared=collect, test_distinct=collect)
        self.suite("Other", test_shared=collect)
        self.row["cases"] = [dict(test="Other.test_shared")]
        for selectors, reason in ((["missing"], "No discovered case"), (["test_shared"], "Ambiguous"),
                                  (["test_distinct", "Probe.test_distinct"], "Duplicate")):
            with self.subTest(selectors=selectors):
                args = [arg for selector in selectors for arg in ("--case", selector)]
                code, text = self.cli("--only", "probe", *args)
                self.assertNotEqual(code, 0)
                self.assertIn(reason, text)
        self.assertEqual(self.cli("--case", "test_distinct")[0], 2)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.cli("--only", "probe", "--case", "Probe.test_shared", "--case", "test_distinct")[0], 0)
        self.assertCountEqual(self.calls, ["_feedback_probe.Probe.test_shared", "_feedback_probe.Probe.test_distinct"])

    def test_async_cases_cannot_pass_without_execution(self):
        async def probe(case):
            self.calls.append(case.id())
            case.fail("executed failure")

        def fail_sync(case):
            case.fail("sync failure")

        self.suite(test_async=probe, test_sync=lambda case: self.calls.append(case.id()), test_fail=fail_sync)
        for args in ((), ("--only", "probe", "--case", "Probe.test_async")):
            code, text = self.cli(*args)
            self.assertEqual(code, 1, text)
            for phrase in ("will not await", "IsolatedAsyncioTestCase", "Expected", "Inspect", "Avoid",
                           "--only probe --case _feedback_probe.Probe.test_async"):
                self.assertIn(phrase, text)
            self.assertNotIn("was never awaited", text)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.cli("--only", "probe", "--case", "Probe.test_sync")[0], 0)
        code, text = self.cli("--only", "probe", "--case", "Probe.test_fail")
        self.assertEqual(code, 1, text)
        self.assertIn("in fail_sync", text)
        self.fixture.Probe = type("Probe", (unittest.IsolatedAsyncioTestCase,),
                                  dict(__module__=self.fixture.__name__, test_async=probe))
        code, text = self.cli()
        self.assertEqual(code, 1, text)
        self.assertIn("executed failure", text)
        self.assertIn("in probe", text)
        self.assertEqual(self.calls, ["_feedback_probe.Probe.test_sync", "_feedback_probe.Probe.test_async"])

        async def stream(case):
            yield case.fail("unconsumed stream")

        async def nested(case):
            return probe(case)

        async def complete(case):
            self.calls.append(case.id())

        self.calls.clear()
        for base in (unittest.TestCase, unittest.IsolatedAsyncioTestCase):
            methods = dict(test_deferred=lambda case: probe(case),
                           test_lazy=lambda case: (case.fail("unconsumed") for _ in range(1)),
                           test_expected=unittest.expectedFailure(lambda case: probe(case)),
                           test_stream=lambda case: stream(case))
            if base is unittest.IsolatedAsyncioTestCase:
                methods.update(test_nested=nested, test_complete=complete)
            self.fixture.Probe = type("Probe", (base,), dict(__module__=self.fixture.__name__, **methods))
            with self.subTest(runner=base.__name__), warnings.catch_warnings(record=True) as seen:
                warnings.simplefilter("always", RuntimeWarning)
                code, text = self.cli("--only", "probe")
                self.assertEqual(code, 1, text)
                for name in sorted(methods.keys() - {"test_complete"}):
                    reason = "returned a generator" if name in ("test_lazy", "test_stream") else "returned an awaitable"
                    self.assertIn(f"--only probe --case Probe.{name}", text)
                    case = self.fixture.Probe(name)
                    result = agent_test.GateResult()
                    case.run(result)
                    self.assertFalse(result.passed)
                    self.assertIn(reason, "\n".join(result.problems(set())[case.id()]))
                    self.assertNotIn("_callTestMethod", vars(case))
                self.assertFalse([w for w in seen if "was never awaited" in str(w.message)])
        self.assertEqual(self.calls, ["_feedback_probe.Probe.test_complete"])

    def test_required_skip_never_passes_beside_a_success(self):
        def skip(case):
            raise unittest.SkipTest("fixture unavailable")

        def partial(case):
            with case.subTest(step="open"):
                skip(case)

        self.suite(test_pass=lambda case: None, test_skip=skip, test_partial=partial)
        self.suite("Blocked", setUpClass=classmethod(skip), test_blocked=lambda case: None)
        self.assertEqual(self.cli()[0], 0)
        for name in ("test_skip", "test_partial", "test_blocked"):
            with self.subTest(name=name):
                self.row["cases"] = [dict(test=name, asserts="Required evidence")]
                code, text = self.cli()
                self.assertEqual(code, 1, text)
                for fragment in (name, "Required evidence", "fixture unavailable", "--case"):
                    self.assertIn(fragment, text)
        self.row["cases"] = []
        self.assertEqual(self.cli("--only", "probe", "--case", "test_skip")[0], 1)

    def test_bad_manifest_and_loader_errors_are_actionable(self):
        self.suite(test_duplicate=lambda case: self.calls.append(case.id()))
        self.suite("Other", test_duplicate=lambda case: None)
        for cases, reason in (
            ("test_typo", "must be a list"), ([None], "requires a case"), ([{}], ".test"),
            ([dict(test="x", assertz="typo")], "assertz"), ([dict(test="x", asserts=[])], ".asserts"),
            ([dict(test="x", demands="ticket-run")], ".demands"),
            ([dict(test="x", demands=["ticket-fork"])], "ticket-fork"),
            ([dict(test="missing", asserts="Lost expectation")], "Lost expectation"),
            ([dict(test="test_duplicate")], "Ambiguous case"),
            ([dict(test="Other.test_duplicate")] * 2, "Duplicate case binding"),
        ):
            with self.subTest(cases=cases):
                self.row["cases"] = cases
                code, text = self.cli()
                self.assertNotEqual(code, 0, text)
                self.assertIn(reason, text)
                self.assertIn("checks.yaml", text)
        self.row.update(module="_absent_probe_module", cases=[dict(test="test_missing")])
        code, text = self.cli()
        self.assertEqual(code, 1)
        self.assertIn("ModuleNotFoundError", text)
        self.assertIn("--only probe", text)
        self.assertEqual(self.calls, [])

    def test_inspection_reads_only_declared_links(self):
        self.row["cases"] = [dict(test="test_mapped", demands=["ticket-run"], asserts="Explicit expectation"),
                             dict(test="test_unmapped")]
        self.rows.append(dict(self.row, id="broad", cases=[]))
        with patch.object(unittest.TestLoader, "loadTestsFromName", side_effect=AssertionError), \
                patch.object(test_start, "smoke") as smoke, patch.object(test_start, "browser") as browser:
            code, text = self.cli("--inspect-demand", "ticket-run")
            self.assertEqual(code, 0)
            for fragment in ("no tests run", "Explicit expectation", "--only probe --case test_mapped",
                             "Suite only [broad]", "--only broad"):
                self.assertIn(fragment, text)
            self.assertNotIn("test_unmapped", text)
            self.assertIn("No explicit case mapping", self.cli("--inspect-demand=todo-prompt")[1])
            for args in (["--only", "probe"], ["--case", "test_mapped"], ["--smoke"], ["--browser"]):
                self.assertEqual(self.cli("--inspect-demand=ticket-run", *args)[0], 2)
            for name in ("ticket-fork", "unknown"):
                self.assertEqual(self.cli("--inspect-demand", name)[0], 2)
            smoke.assert_not_called()
            browser.assert_not_called()

    def test_browser_declaration_prints_a_runnable_command_and_separate_result(self):
        self.suite(test_ok=lambda case: self.calls.append(case.id()))
        self.row.update(browser=True, cases=[dict(test="test_ok", demands=["ticket-run"])])
        self.rows.append(dict(self.row, id="offline", browser=False))
        with patch.object(test_start, "browser") as browser, patch.object(test_start, "smoke") as smoke:
            browser.return_value = None
            for demand, selection in (("ticket-run", " --case test_ok"), ("todo-prompt", "")):
                code, text = self.cli("--inspect-demand", demand)
                self.assertEqual(code, 0, text)
                lines = [line for line in text.splitlines() if "test_start.py " in line]
                self.assertTrue(lines[0].endswith("--only probe" + selection + " --browser"), text)
                self.assertTrue(lines[1].endswith("--only offline" + selection), text)
            self.assertEqual(self.calls, [])
            code, text = self.cli("--only", "probe")
            self.assertEqual(code, 0, text)
            self.assertIn("unittest", text)
            self.assertIn("browser not run", text)
            browser.assert_not_called()
            code, text = self.cli(*lines[0].split("test_start.py ")[1].split())
            self.assertEqual(code, 0, text)
            browser.assert_called_once_with()
            smoke.assert_not_called()
            self.assertIn("browser PASS", text.splitlines()[-1])
            self.assertEqual(self.calls, ["_feedback_probe.Probe.test_ok"] * 2)
        self.row["browser"] = "false"
        code, text = self.cli("--inspect-demand", "ticket-run")
        self.assertEqual(code, 2)
        self.assertIn("probe.browser", text)

    def test_smoke_and_browser_failures_preserve_their_boundary(self):
        self.suite(test_ok=lambda case: None)
        with patch.object(test_start, "smoke", return_value=["missing bootstrap"]), \
                patch.object(test_start, "browser", side_effect=RuntimeError("browser error")):
            code, text = self.cli("--only", "probe", "--case", "test_ok", "--smoke", "--browser")
        self.assertEqual(code, 1)
        self.assertNotIn("failed []", text)
        self.assertIn("failed ['smoke', 'browser']", text.splitlines()[-1])
        for name in ("smoke", "browser"):
            self.assertIn(name + " FAIL", text.splitlines()[-1])
        for fragment in ("missing bootstrap", "RuntimeError: browser error", "Traceback", "agent_start.py",
                         "test_web_panel.py", "--only probe --case test_ok --smoke", "--only probe --case test_ok --browser"):
            self.assertIn(fragment, text)

    def test_extra_pass_does_not_clear_failed_unittest_or_other_checks(self):
        self.suite(test_ok=lambda case: None, test_failed=lambda case: case.fail("failed probe"))
        with patch.object(test_start, "smoke", return_value=[]), \
                patch.object(test_start, "browser", side_effect=RuntimeError("failed interaction")):
            code, text = self.cli("--only", "probe", "--smoke", "--browser")
        self.assertEqual(code, 1)
        last = text.splitlines()[-1]
        self.assertIn("failed ['probe', 'browser']", last)
        self.assertIn("smoke PASS", last)
        self.assertIn("browser FAIL", last)
