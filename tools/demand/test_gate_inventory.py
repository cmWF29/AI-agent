"""可点清单回归。只用临时清单和源码副本，不连接服务。"""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import gate_inventory as gate
import ui_inventory as ui
from lib.diagnostics import assert_schema, emit
from lib.dom_sig import inventory_snapshot


class InventoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inv = self.root / "ui-inventory.json"
        self.web = self.root / "ai_new/modules/agent/web/data/console"
        self.console = self.root / "ai_new/modules/agent_common/demand_engine/data/console.yaml"
        self.console.parent.mkdir(parents=True)
        self.console.write_text("click_machine: {kinds: [{key: nav}]}", encoding="utf-8")
        for rel in gate.source_sources():
            if "/console/" in rel:
                dest = self.root / rel
                dest.parent.mkdir(exist_ok=True, parents=True)
                dest.write_bytes(b"original\r\n")
        self.enterContext(patch.multiple(gate, ROOT=str(self.root), INV=str(self.inv), CONSOLE=str(self.console)))
        self.enterContext(patch.multiple(ui, ROOT=str(self.root), OUT=str(self.inv), CHECK=False))
        sig, sources = inventory_snapshot(self.root)
        self.row = dict(view="projects", ctl="ctl.nav.test", kind="nav", label="test", states=["idle"],
                        transitions={"idle": ["idle"]}, effect="nav")
        self.doc = dict(sig=sig, sources=sources, rows=[self.row])

    def write(self, doc):
        self.inv.write_text(json.dumps(doc), encoding="utf-8")

    def failure(self, rule):
        errors = gate.problems()
        self.assertTrue(errors)
        self.assertEqual(assert_schema(errors), [])
        self.assertTrue(errors[0].rule.startswith(rule))
        log = io.StringIO()
        self.assertEqual(emit(errors, github=True, stream=log), 1)
        self.assertIn("::error file=", log.getvalue())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(gate.main(), 1)
        return errors

    def test_missing_empty_invalid_unsigned(self):
        self.failure("INV-01")
        self.inv.write_bytes(b"{")
        self.failure("INV-01")
        for doc in (None, {}, {"rows": []}, {"rows": [self.row]}):
            self.write(doc)
            self.failure("INV-01")

    def test_valid_navigation_change_and_hash_only(self):
        self.write(self.doc)
        self.assertEqual(gate.problems(), [])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(gate.main(), 0)
        self.assertEqual(ui.source_sig(), self.doc["sig"])
        sources = self.doc["sources"]
        prefix = "ai_new/modules/agent/web/data/console/"
        for name in ("navigation.js", "app.js", "boot.js", "render.js", "graph.js", "manage.html"):
            self.assertIn(prefix + name, sources)
        nav = self.web / "navigation.js"
        nav.write_bytes(b"original\n")
        self.assertEqual(gate.problems(), [])
        nav.write_bytes(b"updated")
        self.assertNotEqual(ui.source_sig(), self.doc["sig"])
        self.assertEqual(ui.source_sig(), gate.source_sig())
        self.assertEqual(self.failure("INV-02")[0].actual["changed_files"], [prefix + "navigation.js"])
        self.write(dict(self.doc, sig=ui.source_sig()))
        self.failure("INV-02")

    def test_view_diff_and_non_rendered_answers(self):
        path = self.console.parent / "demands/view-new.yaml"
        path.parent.mkdir()
        path.write_text("view: {key: new}", encoding="utf-8")
        self.write(self.doc)
        self.assertEqual(self.failure("INV-02")[0].actual["added_views"], ["new"])
        sig, sources = inventory_snapshot(self.root)
        self.write(dict(self.doc, sig=sig, sources=sources))
        path.write_text("view: {key: new}\nanswers: {}", encoding="utf-8")
        self.assertEqual(gate.problems(), [])
        path.unlink()
        self.assertEqual(self.failure("INV-02")[0].actual["removed_views"], ["new"])

    def test_one_bad_row_fails_whole_inventory(self):
        bad = dict(self.row, ctl="", effect="", kind="unknown", states=[], transitions={"bad": ["wrong"]})
        self.write(dict(self.doc, rows=[self.row, bad]))
        errors = self.failure("INV-03")
        self.assertEqual(len(errors), 6)
        self.assertTrue(all("rows[1]" in d.where for d in errors))

    def test_failed_scan_preserves_inventory(self):
        self.write(self.doc)
        original = self.inv.read_bytes()
        self.enterContext(patch.object(ui, "load_spec", return_value=({}, {}, {"nav": {}}, {})))
        self.enterContext(patch.object(ui, "first", return_value=""))
        self.enterContext(redirect_stdout(io.StringIO()))
        with patch.object(ui, "collect") as scan:
            scan.side_effect = ValueError("login.html")
            self.assertEqual(ui.main(), 1)
            scan.side_effect = None
            row = dict(self.row, view="position")
            for result in (([], []), ([row], ["missing"]), ([dict(row, kind="invalid")], [])):
                scan.return_value = result
                self.assertEqual(ui.main(), 1)

            async def changed(_pages):
                (self.web / "navigation.js").write_bytes(b"changed")
                return [row], []

            scan.side_effect = changed
            self.assertEqual(ui.main(), 1)
        self.assertEqual(self.inv.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
