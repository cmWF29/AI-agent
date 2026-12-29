"""Keep every declared test reachable by the unittest gate."""

import ast
import importlib
import sys
import unittest
from pathlib import Path
from types import ModuleType

import yaml

HERE = Path(__file__).resolve().parent
for path in (HERE.parents[3], HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from ai_new.modules.agent_test import DEMANDS, bind_cases, checks, coverage_issues, iter_tests, repository_issues
from ai_new.modules.agent_test.private._gate_feedback import runner_issue


def _declarations(parent, scope):
    for node in ast.iter_child_nodes(parent):
        if isinstance(node, ast.ClassDef):
            name = f"{scope}.{node.name}"
            members = list(_declarations(node, name))
            if members:
                yield name, node, parent
                yield from members
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            name = f"{scope}.{node.name}"
            if node.name.startswith("test_"):
                yield name, node, parent
            yield from _declarations(node, f"{name}.<locals>")
        else:
            yield from _declarations(node, scope)


def _discovery_issues(path, source, module, row=None):
    discovered = set()
    suite = unittest.TestLoader().loadTestsFromModule(module)
    if row is not None:
        try:
            bind_cases(row, [case.id() for case in iter_tests(suite)])
        except ValueError as exc:
            yield f"{path.name} {exc}"
    for case in iter_tests(suite):
        key = case.id()
        if problem := runner_issue(case):
            yield f"{path.name} {problem}"
        discovered.add(key)
        owner, _, name = key.rpartition(".")
        if owner != f"{module.__name__}.{type(case).__qualname__}":
            continue
        # A mixin can supply a method to a concrete TestCase. Follow the
        # actual binding so an unrelated method of the same name cannot count.
        method = getattr(case, name, None)
        if getattr(method, "__module__", None) == module.__name__ and hasattr(method, "__qualname__"):
            discovered.add(f"{module.__name__}.{method.__qualname__}")
    first = {}
    tree = ast.parse(source, filename=str(path))
    for name, node, parent in _declarations(tree, module.__name__):
        location = f"{path.name}:{node.lineno}"
        binding = (parent, node.name)
        if binding in first:
            yield (f"{location} duplicate {name} shadows {first[binding]}. "
                   "Give each test class and method a distinct name in its scope.")
        elif not isinstance(node, ast.ClassDef) and name not in discovered:
            yield (f"{location} unittest did not discover {name}. "
                   "Expose it as a TestCase method and check any load_tests filter.")
        first[binding] = location


def _probe(source):
    module = ModuleType("test_probe")
    module.TestCase = unittest.TestCase
    path = Path("test_probe.py")
    exec(compile(source, str(path), "exec"), vars(module))
    return list(_discovery_issues(path, source, module))


class TestDiscoveryStructure(unittest.TestCase):
    def test_every_demand_has_an_asserted_case(self):
        """Verify the declared links only. Execution and behavioral evidence are separate."""
        ids = {yaml.safe_load(path.read_bytes())["id"] for path in DEMANDS.glob("*.yaml")}
        self.assertTrue(ids, f"No demand YAML files found in {DEMANDS}")
        self.assertEqual(ids, {path.stem for path in DEMANDS.glob("*.yaml")})
        self.assertEqual(repository_issues(checks()), [])

    def test_suite_tags_and_unasserted_cases_do_not_count_as_links(self):
        ids = {"suite", "disabled", "unspecified", "blank", "linked"}
        case = dict(test="test_effect", demands=["linked"], asserts="The write returns its receipt.")
        rows = [
            dict(module="example", demands=sorted(ids), expect="Group expectation",
                 cases=[case, dict(test="test_other", demands=["unspecified"]),
                        dict(test="test_blank", demands=["blank"], asserts=" ")]),
            dict(enabled=False, demands=["disabled"], cases=[dict(case, demands=["disabled"])]),
        ]
        issues = list(coverage_issues(rows, {"example"}, ids, {}))
        self.assertEqual(len(issues), 1)
        self.assertIn("['blank', 'disabled', 'suite', 'unspecified']", issues[0])

    def test_disabled_duplicate_and_unbound_event_cannot_cover_the_gate(self):
        graph = {"preparing": {"request": "waiting_model"}}
        case = dict(demands=["ticket-run"], asserts="Submit once.", observes=["preparing.request"])
        row = dict(module="test_graph", cases=[case])

        def issues(*rows):
            return list(coverage_issues(rows, {"test_graph"}, {"ticket-run"}, graph))

        self.assertEqual(issues(row), [])
        self.assertIn("2 enabled checks", issues(row, row)[0])
        self.assertIn("0 enabled checks", issues(dict(row, enabled=False))[0])
        graph["other"] = {"request": "waiting_model"}
        self.assertIn("Missing ['other.request']", issues(row)[0])
        case["observes"].append("retired")
        self.assertIn("unknown ['retired']", issues(row)[0])

    def test_every_test_function_is_discovered_by_unittest(self):
        hidden = []
        for row in checks():
            name = row["module"]
            relative = name.removeprefix("ai_new.modules.agent_test.private.")
            path = HERE.joinpath(*relative.split(".")).with_suffix(".py")
            module = importlib.import_module(name)
            if Path(module.__file__).resolve() != path:
                hidden.append(f"{path.name} loaded {module.__file__}. Correct the module in checks.yaml.")
                continue
            hidden.extend(_discovery_issues(path, path.read_text(encoding="utf-8"), module, row))
        self.assertEqual(hidden, [], "\n".join(hidden))

    def test_omitted_and_shadowed_declarations_are_reported(self):
        visible = "class Visible(TestCase):\n    def test_value(self): pass\n"
        mutations = (
            ("def test_lost(): pass", 3, "test_probe.test_lost"),
            ("class Lost:\n    def test_value(self): pass", 4, "test_probe.Lost.test_value"),
            ("Visible.__module__ = 'elsewhere'", 2, "test_probe.Visible.test_value"),
            ("    def wrapper(self):\n        async def test_lost(): pass",
             4, "test_probe.Visible.wrapper.<locals>.test_lost"),
            ("    def test_value(self): pass", 3, "duplicate test_probe.Visible.test_value shadows test_probe.py:2"),
            (visible, 3, "duplicate test_probe.Visible shadows test_probe.py:1"),
        )
        for extra, line, problem in mutations:
            with self.subTest(extra=extra):
                report = "\n".join(_probe(visible + extra))
                self.assertIn(f"test_probe.py:{line}", report)
                self.assertIn(problem, report)
                self.assertIn("distinct name" if "duplicate" in problem else "TestCase method", report)

    def test_inherited_and_generated_cases_remain_reachable(self):
        self.assertEqual(_probe("""
class Shared:
    def test_value(self): pass
class Inherited(Shared, TestCase): pass
class Other(TestCase):
    def test_value(self): pass
setattr(Other, "test_generated", lambda self: None)
"""), [])

    def test_async_and_generator_methods_need_a_compatible_runner(self):
        shared = """
from unittest import IsolatedAsyncioTestCase
class Shared:
    async def test_probe(self): self.fail("must execute")
class Good(Shared, IsolatedAsyncioTestCase): pass
"""
        self.assertEqual(_probe(shared), [])
        bad = shared + """
class Bad(Shared, TestCase): pass
async def generated(self): self.fail("must execute")
setattr(Bad, "test_generated", generated)
class Generator(TestCase):
    def test_sync(self): yield self.fail("not run")
class AsyncGenerator(IsolatedAsyncioTestCase):
    async def test_async(self): yield self.fail("not run")
"""
        issues = _probe(bad)
        self.assertEqual(len(issues), 4, issues)
        for name in ("Bad.test_probe", "Bad.test_generated"):
            self.assertTrue(any(name in issue and "will not await" in issue for issue in issues), issues)
        for name in ("Generator.test_sync", "AsyncGenerator.test_async"):
            self.assertTrue(any(name in issue and "will not iterate" in issue for issue in issues), issues)


if __name__ == "__main__":
    unittest.main()
