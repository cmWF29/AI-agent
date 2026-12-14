"""Check the language inventory with an isolated Git repository."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import language
else:
    import language


class LanguageTest(unittest.TestCase):
    def test_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            fixture = "English 汉語\r\n".encode("utf-8")
            (root / "tracked.md").write_bytes(fixture)
            (root / "missing").touch()
            subprocess.run(["git", "add", "tracked.md", "missing"], cwd=root, check=True)
            (root / "missing").unlink()
            (root / ".gitignore").write_bytes(b"ignored\ntracked.md\n")
            (root / "ignored").write_bytes(fixture)
            (root / "new file.py").write_bytes(fixture)
            (root / "invalid.bin").write_bytes(b"\xff")
            digest = hashlib.sha256(fixture).hexdigest()
            result = language.inventory(root)
            self.assertEqual(result["scanned"], 3)
            self.assertEqual(result["files"], [
                ["new file.py", 2, digest], ["tracked.md", 2, digest]])
            self.assertEqual(result["categories"], {
                "source": ["new file.py"], "documentation": ["tracked.md"]})
            self.assertEqual(result["skipped"], {
                "absent-or-not-file": ["missing"], "non-utf8": ["invalid.bin"]})

    def test_scope(self):
        for path, expected in [
            ("ai_new/modules/agent/tickets/data/projects/x/file", "project-data"),
            ("scripts/deploy.sh", "deployment-and-ci"),
            ("docs/demand-question-bank.yaml", "question-banks"),
            ("docs/demand-mutants/x.yaml", "metrics-evidence-and-baselines"),
            ("engine/data/demands/name.yaml", "requirements-and-demand-data"),
            ("tools/demand/quality.py", "tooling"),
            ("ai_new/modules/agent_test/private/test_x.py", "tests-and-fixtures"),
            ("web/data/console/render.js", "console"),
            ("sessions/data/messages.yaml", "runtime-config-prompts-and-messages"),
        ]:
            with self.subTest(path=path):
                self.assertEqual(language.category(path), expected)

    def test_git_failure(self):
        with patch.object(subprocess, "check_output",
                          side_effect=subprocess.CalledProcessError(1, "git")):
            with self.assertRaises(subprocess.CalledProcessError):
                language.inventory(Path.cwd())
