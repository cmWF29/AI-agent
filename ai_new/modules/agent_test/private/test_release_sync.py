"""Release updates reach an existing data root without replacing runtime state."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import yaml

from ai_new.modules.agent_common.boot.private import _release


def put(base: Path, relative: str, payload):
    path = base / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(payload, (dict, list)):
        payload = yaml.safe_dump(payload, sort_keys=False, allow_unicode=False).encode("utf-8")
    elif isinstance(payload, str):
        payload = payload.encode("utf-8")
    path.write_bytes(payload)
    return path


class ReleaseSyncTest(unittest.TestCase):
    def test_sync_updates_release_assets_and_preserves_runtime_state(self):
        with tempfile.TemporaryDirectory() as work:
            base = Path(work)
            checkout = base / "checkout"
            root = base / "data"
            put(checkout, "ai_new/modules/agent/web/data/console/practice.js", "release-2")
            put(checkout, "ai_new/modules/agent/todos/data/prompts.yaml", "prompt: new\n")
            put(checkout, "ai_new/modules/agent_common/config/data/config.default.yaml", "x: 1\n")
            put(root, "agent/web/console/practice.js", "release-1")
            put(root, "agent/todos/prompts.yaml", "prompt: new\n")
            put(root, "agent_common/config/config.yaml", "secret: keep\n")
            put(root, "agent/tickets/tickets.json", "{\"ticket\": 1}\n")
            put(root, "agent/artifacts/projects/p/out.txt", "user file\n")

            counts = _release.sync_root(root, checkout)

            self.assertEqual((root / "agent/web/console/practice.js").read_text("utf-8"), "release-2")
            self.assertEqual((root / "agent_common/config/config.yaml").read_text("utf-8"), "secret: keep\n")
            self.assertEqual((root / "agent/tickets/tickets.json").read_text("utf-8"), "{\"ticket\": 1}\n")
            self.assertEqual((root / "agent/artifacts/projects/p/out.txt").read_text("utf-8"), "user file\n")
            self.assertGreaterEqual(counts["written"], 1)
            self.assertTrue(json.loads((root / _release.STATE).read_text("utf-8"))["files"])

    def test_mutable_yaml_follows_release_only_when_unmodified_and_preserves_edits(self):
        with tempfile.TemporaryDirectory() as work:
            base = Path(work)
            checkout = base / "checkout"
            root = base / "data"
            rel = "ai_new/modules/agent/todos/data/prompts.yaml"
            target = "agent/todos/prompts.yaml"
            put(checkout, rel, "a: 1\n")
            put(root, target, "a: 1\n")
            _release.sync_root(root, checkout)

            put(checkout, rel, "a: 2\n")
            _release.sync_root(root, checkout)
            self.assertEqual((root / target).read_text("utf-8"), "a: 2\n")

            put(root, target, "a: 99\n")
            put(checkout, rel, "a: 3\n")
            _release.sync_root(root, checkout)
            self.assertEqual((root / target).read_text("utf-8"), "a: 99\n")

            put(checkout, rel, "a: 4\n")
            _release.sync_root(root, checkout)
            self.assertEqual((root / target).read_text("utf-8"), "a: 99\n")

    def test_label_tree_merge_keeps_runtime_methods_and_adds_release_methods(self):
        with tempfile.TemporaryDirectory() as work:
            base = Path(work)
            checkout = base / "checkout"
            root = base / "data"
            rel = "ai_new/modules/agent/todos/data/label-tree.yaml"
            target = "agent/todos/label-tree.yaml"
            shared = dict(path=["Shared"], overview="old", step="old step")
            runtime = dict(path=["Runtime"], overview="learned", step="local step")
            released = dict(path=["Release"], overview="new", step="new step")
            put(checkout, rel, dict(checklists={"shared": shared}))
            put(root, target, dict(checklists={"shared": shared}))
            _release.sync_root(root, checkout)

            local = yaml.safe_load((root / target).read_text("utf-8"))
            local["checklists"]["runtime"] = runtime
            local["checklists"]["shared"]["step"] = "runtime edit"
            put(root, target, local)
            updated = dict(shared, step="release step")
            put(checkout, rel, dict(checklists={"shared": updated, "released": released}))
            _release.sync_root(root, checkout)

            merged = yaml.safe_load((root / target).read_text("utf-8"))["checklists"]
            self.assertEqual(set(merged), {"shared", "runtime", "released"})
            self.assertEqual(merged["runtime"], runtime)
            self.assertEqual(merged["released"], released)
            self.assertEqual(merged["shared"]["step"], "runtime edit")

    def test_vector_seed_restores_missing_index_but_preserves_existing(self):
        with tempfile.TemporaryDirectory() as work:
            base = Path(work)
            checkout = base / "checkout"
            root = base / "data"
            put(checkout, "ai_new/modules/agent/logs/data/vectors/checklists/a.sqlite3", b"seed")
            put(root, "agent/logs/vectors/checklists/a.sqlite3", b"runtime")
            _release.sync_root(root, checkout)
            self.assertEqual((root / "agent/logs/vectors/checklists/a.sqlite3").read_bytes(), b"runtime")

            put(checkout, "ai_new/modules/agent/logs/data/vectors/checklists/b.sqlite3", b"seed-b")
            _release.sync_root(root, checkout)
            self.assertEqual((root / "agent/logs/vectors/checklists/b.sqlite3").read_bytes(), b"seed-b")


if __name__ == "__main__":
    unittest.main()