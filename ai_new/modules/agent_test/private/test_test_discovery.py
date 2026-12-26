"""Keep every declared test reachable by the unittest gate."""

import ast
import importlib
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
CHECKS = HERE.parent / "data/checks.yaml"
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


def discovered_names(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from discovered_names(item)
        else:
            yield item.id().rsplit(".", 1)[-1]


def declared_tests():
    for path in sorted(HERE.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        names = []
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                yield path.stem, node.name, path, node.lineno
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_"):
                        names.append(item.name)
        yield path.stem, names, path, None


def module_tests():
    for path in sorted(HERE.glob("test_*.py")):
        yield path.stem, path


class TestDiscoveryStructure(unittest.TestCase):
    def test_every_test_module_has_an_enabled_gate(self):
        rows = yaml.safe_load(CHECKS.read_text(encoding="utf-8"))["checks"]
        enabled = {
            row["module"].rsplit(".", 1)[-1]
            for row in rows
            if row.get("enabled", True)
        }
        files = {path.stem for path in HERE.glob("test_*.py")}
        self.assertEqual(sorted(files - enabled), [], "test modules omitted from checks.yaml")

    def test_every_test_function_is_discovered_by_unittest(self):
        hidden = []
        for module, item, path, line in declared_tests():
            if line is not None:
                hidden.append(f"{path.name}:{line} top-level {item}()")
                continue
            if not item:
                continue
            dotted = f"ai_new.modules.agent_test.private.{module}"
            if dotted not in sys.modules:
                importlib.import_module(dotted)
            loaded = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[dotted])
            names = set(discovered_names(loaded))
            missing = [name for name in item if name not in names]
            if missing:
                hidden.append(f"{path.name}: {', '.join(sorted(missing))}")
        self.assertEqual(hidden, [], "test methods not discovered by unittest")


if __name__ == "__main__":
    unittest.main()