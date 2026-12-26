"""Exercise the acceptance entry point with isolated declarations and real unittest outcomes."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest.mock import patch

import yaml

from ai_new.modules import agent_test
import test_start


class GateFeedback(unittest.TestCase):
    def setUp(self):
        self.fixture = ModuleType("_feedback_probe")
        self.manifest = Path(self.enterContext(TemporaryDirectory())) / "checks.yaml"
        self.enterContext(patch.object(agent_test, "CHECKS", self.manifest))
        self.enterContext(patch.dict(sys.modules, {self.fixture.__name__: self.fixture}))
        self.row = dict(id="probe", module=self.fixture.__name__, title="Probe", kind="unit",
                        demands=["ticket-run", "todo-prompt"], expect="Group expectation",
                        on_failure="Group location", forbidden_fix="Group boundary", cases=[])
        self.rows = [self.row]
        self.calls = []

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
