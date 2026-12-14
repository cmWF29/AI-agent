"""Regression tests for supplementary cases. Only in-memory fixtures are executed."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.demand import dynamic


class DynamicTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, rel, source):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")

    def test_tables_and_subtests(self):
        text = """IDS = ['one', 'two', 'two']
class T(unittest.TestCase):
    def test_rows(self):
        for i, name in enumerate(IDS):
            with self.subTest(i=i):
                self.assertTrue(name)
        cases = {'x': 1, 'y': 2}
        for key, expected in cases.items():
            assert expected
        with self.subTest("single"):
            assert True
"""
        self.write("test_rows.py", text)
        first = dynamic.scan(self.root)
        self.assertFalse(first["gaps"])
        self.assertEqual(first["counts"], {"subTest": 4, "table": 2})
        rows = first["candidates"]
        self.assertEqual({row["parent"] for row in rows}, {"test:test_rows.py::T.test_rows"})
        self.assertEqual(len({row["id"] for row in rows}), 6)
        self.assertIn("('x', 1)", [row["expression"] for row in rows])
        self.write("test_rows.py", "\n" + text)
        second = dynamic.scan(self.root)
        self.assertNotEqual(first["files"], second["files"])
        self.assertEqual([row["id"] for row in rows], [row["id"] for row in second["candidates"]])

    def test_governance_and_generators(self):
        self.write("scripts/verify_governance.py", """
def modes():
    yield "first", build()
    raise RuntimeError()
    yield "second", build()
@case("T", "W1")
def example(ctx):
    for name in ("a", "b"):
        for mode, args in modes():
            sub(name + mode, 0, 0, True)
    def replay(label):
        sub(label, 0, 0, True)
    replay('one')
    replay('two')
    return [sub(label, 0, 0, True) for label in ('x', 'y')]
""")
        report = dynamic.scan(self.root)
        self.assertEqual(report["counts"], {"governance": 8})
        self.assertFalse(report["gaps"])
        self.assertTrue(all(r["parent"].endswith("::example") for r in report["candidates"]))
        # Both yield sites are visible even though the second is unreachable.
        self.assertEqual(report["mode"], "static")
        self.assertNotIn("events", report)

    def test_empty_and_replaced_assertion_rows(self):
        path = "test_modes.py"
        source = """
def test_send():
    for kind in ("unix", "tcp", "shm"):
        assert send(kind)
    for known in ["direct"]:
        assert send(known)
    results = []
    results.append(observe())
    for value in results:
        assert value
"""
        self.write(path, source)
        original = dynamic.scan(self.root)["candidates"]
        self.write(path, source.replace('"shm"', '"tcp"'))
        changed = dynamic.scan(self.root)["candidates"]
        self.assertEqual(len(original), 4)
        self.assertEqual(len(changed), 4)
        self.assertEqual(len({r["id"] for r in changed}), 4)
        self.assertEqual([a["expression"] for a, b in zip(original, changed) if a["id"] != b["id"]],
                         ["'shm'"])
        self.assertEqual(changed[2]["duplicate_occurrence"], 2)
        self.write(path, source.replace('("unix", "tcp", "shm")', '()'))
        empty = dynamic.scan(self.root)
        self.assertEqual([r["expression"] for r in empty["candidates"]], ["'direct'"])
        self.assertEqual(len(empty["gaps"]), 1)
        self.assertEqual(empty["gaps"][0]["parent"], "test:test_modes.py::test_send")
        self.assertIn("empty assertion table", empty["gaps"][0]["reason"])
        self.assertEqual(empty["runtime_iterations"], [
            dict(file=path, line=9, parent="test:test_modes.py::test_send",
                 expression="results", writes=[8])])
        self.write(path, source.replace("results", "cases"))
        named = dynamic.scan(self.root)
        self.assertEqual(named["runtime_iterations"], [])
        self.assertIn("cases", named["gaps"][0]["reason"])

    def test_governance_replay_inputs_and_early_return(self):
        path = "scripts/verify_governance.py"
        source = """
@case("T", "W1")
def example(ctx):
    def replay(label, event, *, rc):
        sub(label, rc, run(event), True)
    def unrelated():
        return "ignored"
    sub('workflow', [], errors, not errors)
    if errors:
        return []
    sub('range', 0, 0, True)
    replay('push', 'push', rc=1)
    replay('first', 'push', rc=2)
"""
        self.write(path, source)
        rows = dynamic.scan(self.root)["candidates"]
        self.assertEqual(len(rows), 4)
        by_label = {r["label_expression"]: r for r in rows}
        self.assertNotIn("prior_returns", by_label["'workflow'"])
        self.assertEqual(by_label["'push'"]["expression"], "replay('push', 'push', rc=1)")
        self.assertEqual([r["prior_returns"] for r in rows if "prior_returns" in r],
                         [[{"line": 10, "condition": "errors", "when": True}]] * 3)
        for call in ("replay('push', 'other', rc=1)", "replay('push', 'push', rc=0)"):
            self.write(path, source.replace("replay('push', 'push', rc=1)", call))
            changed = dynamic.scan(self.root)["candidates"]
            self.assertEqual(len(changed), 4)
            self.assertEqual([r["label_expression"] for r in changed
                              if r["id"] != by_label[r["label_expression"]]["id"]], ["'push'"])

    def test_conditional_matrices(self):
        path = "scripts/verify_governance.py"
        source = """
@case("T", "W1")
def example(ctx):
    for mode, value in [('skip', other()), ('run', 1)]:
        if mode == 'run':
            for arg in ['a', 'b', 'c']:
                sub(mode + arg, 0, 0, True)
        else:
            sub(mode, 0, 0, True)
        if mode in ('run', 'unknown'):
            sub('selected', 0, 0, True)
"""
        self.write(path, source)
        report = dynamic.scan(self.root)
        self.assertFalse(report["gaps"])
        self.assertEqual(report["counts"], {"governance": 5})
        self.assertEqual(sum("'skip'" in r["expression"] for r in report["candidates"]), 1)
        self.write(path, source.replace("mode == 'run'", "unresolved(mode)"))
        self.assertEqual(len(dynamic.scan(self.root)["gaps"]), 2)
        self.write(path, source.replace("if mode ==", "mode = other()\n        if mode =="))
        self.assertEqual(len(dynamic.scan(self.root)["gaps"]), 3)

    def test_generated_method_identity(self):
        path = "test_fixture.py"
        source = """
def test_parent():
    class Generated(unittest.TestCase):
        pass
    def run(test):
        pass
    setattr(Generated, 'test_local', run)
    setattr(Generated, 'test_other', external)
"""
        self.write(path, source)
        report = dynamic.scan(self.root)
        self.assertEqual(report["counts"], {"generated": 1})
        self.assertEqual(len(report["gaps"]), 1)
        self.assertIn("test_local", report["candidates"][0]["label_expression"])

    def test_partial_and_no_execution(self):
        sentinel = self.root / "executed"
        self.write("test_some.py", f"""
open({str(sentinel)!r}, 'w').close()
def load_tests(loader, standard, pattern):
    raise RuntimeError()
@pytest.mark.parametrize("case", external())
def test_unknown(case):
    for value in external():
        with self.subTest(value=value):
            assert value
    for value in [1, *other]:
        assert value
""")
        self.write("test_bad.py", "def test_invalid(:")
        self.write("tools/inspection/runs/old/test_invalid.py", "bad syntax")
        report = dynamic.scan(self.root)
        self.assertFalse(sentinel.exists())
        self.assertEqual(report["counts"], {"table": 1})
        self.assertEqual(len(report["gaps"]), 5)
        self.assertEqual({r["file"] for r in report["gaps"]}, {"test_some.py", "test_bad.py"})
        self.assertTrue(dynamic.scan(self.root, ["../test_invalid.py"])["gaps"])

    def test_runtime_collection_and_results(self):
        called = []

        class Generated(unittest.TestCase):
            pass

        def run_rows(test):
            called.append(1)
            for value in (0, 1, 2):
                with test.subTest(value=value):
                    if value == 2:
                        test.skipTest("unsupported")
                    test.assertEqual(value, 0)

        setattr(Generated, "test_generated", run_rows)
        suite = unittest.TestLoader().loadTestsFromTestCase(Generated)
        report = dynamic.collect_suite(suite, "memory")
        self.assertFalse(called)
        self.assertEqual(len(report["cases"]), 1)
        self.assertFalse(report["gaps"])
        case = report["cases"][0]["id"]
        result = dynamic.ObservedResult("memory")
        suite.run(result)
        self.assertEqual(called, [1])
        self.assertEqual(result.testsRun, 1)
        self.assertEqual([e["status"] for e in result.events], ["passed", "failed", "skipped"])
        self.assertEqual({e["parent"] for e in result.events}, {case})
        self.assertFalse(result.wasSuccessful())

    def test_shadowed_files_and_equal_count_replacement(self):
        source = "import unittest\nclass T(unittest.TestCase):\n    def test_case(self): raise AssertionError"
        paths = ["first/test_same.py", "second/test_same.py"]
        for path in paths:
            self.write(path, source)
        expected = [f"test:{path}::T.test_case" for path in paths]
        result = dynamic.collect_files(self.root, paths, expected)
        self.assertEqual(result["matched"], 2)
        self.assertFalse(result["gaps"])
        self.write(paths[0], source.replace("test_case", "test_other"))
        self.write("test_invalid.py", "raise ImportError('fixture')")
        result = dynamic.collect_files(self.root, paths + ["test_invalid.py"], expected)
        self.assertEqual(len(result["cases"]), 2)
        self.assertEqual(result["absent"], expected[:1])
        self.assertEqual(result["extra"], ["test:first/test_same.py::T.test_other"])
        self.assertIn("ImportError", result["gaps"][0])

    def test_runtime_loader_gap(self):
        loader = unittest.TestLoader()
        broken = loader.loadTestsFromName("absent", module=self)
        report = dynamic.collect_suite(broken, "memory", loader.errors)
        self.assertTrue(report["gaps"])
        self.assertFalse(report["cases"])
        repeated = dynamic.collect_suite(unittest.TestSuite([self, self]), "memory")
        self.assertEqual(len(repeated["cases"]), 1)
        self.assertIn("duplicate", repeated["gaps"][0])
        self.assertTrue(dynamic.collect_suite(unittest.TestSuite(), "memory")["gaps"])
