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

from ai_new.modules.agent_test import DEMANDS, checks, iter_tests


def _missing_case_links(ids, rows):
    linked = {
        demand
        for row in rows if row.get("enabled", True)
        for case in row.get("cases", []) if case.get("asserts", "").strip()
        for demand in case.get("demands", [])
    }
    return sorted(ids - linked)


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


def _discovery_issues(path, source, module):
    discovered = set()
    suite = unittest.TestLoader().loadTestsFromModule(module)
    for case in iter_tests(suite):
        key = case.id()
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
        missing = _missing_case_links(ids, checks())
        if missing:
            repair = ("In agent_test/data/checks.yaml, name the test under an enabled check's cases, "
                      "list its demands and describe the observable result in asserts. "
                      "Suite tags alone cannot establish this link.")
            self.fail(f"Missing case links for {', '.join(missing)}. {repair}")

    def test_suite_tags_and_unasserted_cases_do_not_count_as_links(self):
        ids = {"suite", "disabled", "unspecified", "blank", "linked"}
        case = dict(test="test_effect", demands=["linked"], asserts="The write returns its receipt.")
        rows = [
            dict(demands=sorted(ids), expect="Group expectation",
                 cases=[case, dict(test="test_other", demands=["unspecified"]),
                        dict(test="test_blank", demands=["blank"], asserts=" ")]),
            dict(enabled=False, demands=["disabled"], cases=[dict(case, demands=["disabled"])]),
        ]
        self.assertEqual(_missing_case_links(ids, rows), ["blank", "disabled", "suite", "unspecified"])

    def test_every_test_module_has_an_enabled_gate(self):
        enabled = {row["module"].rsplit(".", 1)[-1] for row in checks()}
        files = {path.stem for path in HERE.glob("test_*.py")}
        self.assertEqual(sorted(files - enabled), [], "Register each omitted module in checks.yaml.")

    def test_every_test_function_is_discovered_by_unittest(self):
        hidden = []
        for row in checks():
            name = row["module"]
            path = HERE / (name.rsplit(".", 1)[-1] + ".py")
            module = importlib.import_module(name)
            if Path(module.__file__).resolve() != path:
                hidden.append(f"{path.name} loaded {module.__file__}. Correct the module in checks.yaml.")
                continue
            hidden.extend(_discovery_issues(path, path.read_text(encoding="utf-8"), module))
        if hidden:
            self.fail("\n".join(hidden))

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


if __name__ == "__main__":
    unittest.main()
