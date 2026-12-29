"""Regression tests for the platform interpreter and dependency contract.

These tests cover two promises.
O11 rejects Python versions below 3.13 and prints the required version.
O12 freezes third-party dependencies to reproducible versions.
"""
from __future__ import annotations

import ast
import io
import re
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

import agent_start  # noqa: E402


class StartupVersionGuardTest(unittest.TestCase):
    def test_minimum_and_above_pass(self):
        for ver in ((3, 13, 0), (3, 13, 16), (3, 14, 0), (4, 0, 0)):
            self.assertTrue(agent_start._require_python(ver), ver)

    def test_main_returns_two_when_running_below_minimum(self):
        self.assertEqual(agent_start.MIN_PYTHON, (3, 13))
        for minor in (11, 12):
            with self.subTest(minor=minor):
                with redirect_stderr(io.StringIO()) as direct:
                    self.assertFalse(agent_start._require_python((3, minor, 0)))
                with patch.object(sys, "version_info", (3, minor, 0, "final", 0)):
                    with redirect_stderr(io.StringIO()) as entry:
                        self.assertEqual(agent_start.main(), 2)
                for diagnostic in (direct, entry):
                    self.assertIn("3.13", diagnostic.getvalue())
                    self.assertIn(f"3.{minor}", diagnostic.getvalue())


class RequirementsLockTest(unittest.TestCase):
    # Both repository files use distribution names and optional exact pins.
    # The lock requires pins even for dependencies absent from the core list.
    _entry = re.compile(r"([a-z0-9](?:[a-z0-9._-]*[a-z0-9])?)(?:\s*==\s*(\S+))?", re.I | re.ASCII)
    _version = re.compile(
        r"(?:\d+!)?\d+(?:\.\d+)*(?:(?:a|b|rc)\d+)?(?:\.post\d+)?(?:\.dev\d+)?"
        r"(?:\+[a-z0-9]+(?:[._-][a-z0-9]+)*)?", re.I | re.ASCII)

    def _pins(self, name, text, *, locked):
        out = {}
        for number, raw in enumerate(text.splitlines(), 1):
            line = re.split(r"(?:^|\s)#", raw, maxsplit=1)[0].strip()
            if not line:
                continue
            location = f"{name}:{number} {line!r}"
            match = self._entry.fullmatch(line)
            self.assertIsNotNone(match, f"{location} expected a distribution name or name==version")
            package, version = match.groups()
            key = re.sub(r"[-_.]+", "-", package.lower())
            self.assertNotIn(key, out, f"{location} duplicate dependency {key}")
            if locked or version is not None:
                self.assertTrue(version and self._version.fullmatch(version),
                                f"{location} needs an exact version")
            out[key] = version
        self.assertTrue(out, f"{name} must contain dependencies")
        return out

    def assert_pins(self, core, lock):
        expected = self._pins("requirements.txt", core, locked=False)
        pins = self._pins("requirements.lock", lock, locked=True)
        for name, version in expected.items():
            self.assertIn(name, pins, f"Missing core dependency {name} in requirements.lock")
            if version is not None:
                self.assertEqual(pins[name], version, f"Conflicting pins for {name} in requirements.txt and requirements.lock")

    def test_lock_pins_every_core_dependency_exactly(self):
        scripts = ROOT / "scripts"
        self.assert_pins((scripts / "requirements.txt").read_text(encoding="utf-8"),
                         (scripts / "requirements.lock").read_text(encoding="utf-8"))

    def test_direct_runtime_imports_have_requirements_and_release_pins(self):
        scripts = ROOT / "scripts"
        modules = ROOT / "ai_new/modules"
        core = (scripts / "requirements.txt").read_text(encoding="utf8")
        optional = (scripts / "requirements-optional.txt").read_text(encoding="utf8")
        declared = self._pins("runtime", core + "\n" + optional, locked=False)
        self.assert_pins(core + "\n" + optional, (scripts / "requirements.lock").read_text(encoding="utf8"))
        files = [*ROOT.glob("*.py"), *scripts.rglob("*.py"), *modules.joinpath("agent").rglob("*.py"),
                 *modules.joinpath("agent_common").rglob("*.py")]
        imports = {}
        for path in files:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
                    names = [node.module]
                else:
                    continue
                for name in names:
                    root = name.split(".")[0]
                    if root in sys.stdlib_module_names or any(
                            (base / (root + ".py")).is_file() or (base / root).is_dir()
                            for base in (ROOT, path.parent)):
                        continue
                    package = "pyyaml" if root == "yaml" else root.replace("_", "-").lower()
                    imports.setdefault(package, set()).add(str(path.relative_to(ROOT)))
        self.assertEqual({key: refs for key, refs in imports.items() if key not in declared}, {},
                         "Direct runtime imports missing from dependency declarations")

    def test_rejects_ambiguous_pins_and_conflicting_core_versions(self):
        self.assert_pins("# Core\nPyYaml\nTree_Sitter == 1.0rc1",
                         "pyyaml==6.0.4  # exact\ntree.sitter==1.0rc1\nextra==2!1.0.post1+local")
        for core, lock, reason in (
                ("yaml", "yaml==6.*", "exact version"),
                ("yaml", "yaml==*", "exact version"),
                ("yaml", "yaml==6oops", "exact version"),
                ("yaml", "yaml>=6", "name==version"),
                ("yaml~=6", "yaml==6", "name==version"),
                ("yaml", "yaml==6\nextra", "exact version"),
                ("yaml", "yaml==6\nYAML==5", "duplicate"),
                ("tree-sitter", "Tree.Sitter==1\ntree_sitter==1", "duplicate"),
                ("yaml\nYAML", "yaml==6", "duplicate"),
                ("yaml==6", "yaml==5", "Conflicting pins"),
                ("yaml", "other==6", "Missing core dependency")):
            with self.subTest(core=core, lock=lock), self.assertRaisesRegex(AssertionError, reason):
                self.assert_pins(core, lock)


if __name__ == "__main__":
    unittest.main()
