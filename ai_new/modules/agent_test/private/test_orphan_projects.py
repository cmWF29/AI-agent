"""Check that orphan cleanup removes only projects without profiles, including directories, indexes and tickets, idempotently."""
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from scripts import purge_orphan_projects as gc  # noqa: E402


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class PurgeOrphanProjectsTest(unittest.TestCase):
    def _tree(self) -> Path:
        root = Path(tempfile.mkdtemp())
        agent = root / "agent"
        _write(agent / "projects" / "live.yaml",
               yaml.safe_dump({"id": "live", "name": "存活项目"}))
        for module in gc.MODULES:
            _write(agent / module / "projects" / "orphan" / "keep.md", "x")
            _write(agent / module / "projects" / "live" / "keep.md", "x")
        _write(agent / "tickets" / "projects" / "orphan" / "tickets" / "t-1000" / "ticket.yaml",
               yaml.safe_dump({"id": "T-1000", "project": "orphan"}))
        _write(agent / "knowledge" / "tickets" / "t-1000" / "note.md", "x")
        _write(agent / "logs" / "sessions" / "pm-orphan.yaml",
               yaml.safe_dump({"id": "pm-orphan", "ticket": "T-1000"}))
        for module in gc.INDEXED_MODULES:
            _write(agent / module / "index.yaml", yaml.safe_dump({"entries": [
                {"path": "projects/orphan/a.md", "project": "orphan", "ticket": ""},
                {"path": "projects/live/a.md", "project": "live", "ticket": ""}]}))
        return root

    def test_plan_apply_and_idempotent(self):
        root = self._tree()
        plan_doc = gc.plan(root)
        self.assertEqual(set(plan_doc["orphans"]), {"orphan"})
        row = plan_doc["orphans"]["orphan"]
        self.assertIn("knowledge/projects/orphan", row["dirs"])
        self.assertIn("logs/sessions/pm-orphan.yaml", row["files"])
        self.assertIn("t-1000", row["tickets"])

        result = gc.apply(plan_doc, timestamp="20261129-120000")
        self.assertTrue(Path(result["manifest"]).is_file())
        for module in gc.MODULES:
            self.assertFalse((root / "agent" / module / "projects" / "orphan").exists())
            self.assertTrue((root / "agent" / module / "projects" / "live" / "keep.md").is_file())
        self.assertFalse((root / "agent" / "knowledge" / "tickets" / "t-1000").exists())
        self.assertFalse((root / "agent" / "logs" / "sessions" / "pm-orphan.yaml").exists())
        for module in gc.INDEXED_MODULES:
            doc = yaml.safe_load((root / "agent" / module / "index.yaml").read_text())
            self.assertEqual([e["path"] for e in doc["entries"]],
                             ["projects/live/a.md"])
        # The second inventory is empty, preventing repeated backup or deletion.
        self.assertEqual(gc.plan(root)["orphans"], {})

    def test_nested_module_data_layout(self):
        """Recognize deployed runtime data under <module>/data/."""
        root = Path(tempfile.mkdtemp())
        agent = root / "agent"
        _write(agent / "projects" / "data" / "live.yaml",
               yaml.safe_dump({"id": "live", "name": "存活项目"}))
        for module in gc.MODULES:
            _write(agent / module / "data" / "projects" / "orphan" / "keep.md", "x")
            _write(agent / module / "data" / "projects" / "live" / "keep.md", "x")
        for module in gc.INDEXED_MODULES:
            _write(agent / module / "data" / "index.yaml", yaml.safe_dump({"entries": [
                {"path": "projects/orphan/a.md", "project": "orphan", "ticket": ""},
                {"path": "projects/live/a.md", "project": "live", "ticket": ""}]}))
        plan_doc = gc.plan(root)
        self.assertEqual(set(plan_doc["orphans"]), {"orphan"})
        self.assertIn("knowledge/data/projects/orphan",
                      plan_doc["orphans"]["orphan"]["dirs"])
        gc.apply(plan_doc, timestamp="20261129-120001")
        for module in gc.MODULES:
            self.assertFalse((agent / module / "data" / "projects" / "orphan").exists())
            self.assertTrue((agent / module / "data" / "projects" / "live" / "keep.md").is_file())
        for module in gc.INDEXED_MODULES:
            doc = yaml.safe_load((agent / module / "data" / "index.yaml").read_text())
            self.assertEqual([e["path"] for e in doc["entries"]], ["projects/live/a.md"])

    def test_legacy_ticket_dirs_are_purged_even_without_project_orphans(self):
        """Use ticket records to detect live legacy <module>/tickets/<tid>/ entries. Preserve the tool/ audit directory."""
        root = Path(tempfile.mkdtemp())
        agent = root / "agent"
        _write(agent / "projects" / "live.yaml",
               yaml.safe_dump({"id": "live", "name": "存活项目"}))
        _write(agent / "tickets" / "projects" / "live" / "tickets" / "t-keep" / "ticket.yaml",
               yaml.safe_dump({"id": "T-KEEP", "project": "live"}))
        _write(agent / "logs" / "tickets" / "T-OLD" / "tool.log", "x")
        _write(agent / "knowledge" / "tickets" / "t-old" / "note.md", "x")
        _write(agent / "logs" / "tickets" / "tool" / "audit.log", "x")
        plan_doc = gc.plan(root)
        self.assertEqual(plan_doc["orphans"], {})
        self.assertEqual({(r["module"], r["ticket"]) for r in plan_doc["legacy_tickets"]},
                         {("logs", "T-OLD"), ("knowledge", "t-old")})
        gc.apply(plan_doc, timestamp="20261129-120002")
        self.assertFalse((agent / "logs" / "tickets" / "T-OLD").exists())
        self.assertFalse((agent / "knowledge" / "tickets" / "t-old").exists())
        self.assertTrue((agent / "logs" / "tickets" / "tool" / "audit.log").is_file())
        self.assertEqual(gc.plan(root)["legacy_tickets"], [])

    def test_plan_accepts_agent_root_and_ignores_non_record_yaml(self):
        root = self._tree()
        agent = root / "agent"
        _write(agent / "projects" / "api.yaml", "module: projects\n")
        _write(agent / "projects" / "messages.yaml", "missing: x\n")
        self.assertEqual(gc.plan(agent)["agent_root"], str(agent.resolve()))
        self.assertEqual(set(gc.plan(agent)["orphans"]), {"orphan"})


if __name__ == "__main__":
    unittest.main()
