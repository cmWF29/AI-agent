"""Small isolated cases for the element patrol. No live console required."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import elements
else:
    import elements


class ElementPatrol(unittest.TestCase):
    def test_inventory(self):
        with elements.sync_playwright() as pw, pw.chromium.launch() as browser:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_content("""
                <div hidden>Hidden</div><span>Same</span><span>Same</span>
                <div style="width:30px;height:30px;overflow:hidden">
                  <p style="margin:0 0 0 60px;width:50px">Clipped</p>
                </div>
                <div style="position:absolute;top:999px">Below</div>
                <x-open>Sample</x-open><x-closed></x-closed>
                <script>
                document.querySelector("x-open").attachShadow({mode:"open"}).innerHTML =
                  "<button style='height:32px;padding:7px;line-height:28px'><slot></slot></button>";
                document.querySelector("x-closed").attachShadow({mode:"closed"}).innerHTML =
                  "<strong>Private</strong>";
                </script>""")
            frame = page.evaluate(elements.patrol.read(elements.SCRIPT))
            rows = frame["rows"]
            self.assertEqual(len(rows), page.locator("*").count())
        self.assertEqual(len({r["locator"] for r in rows}), len(rows))
        self.assertEqual(frame["roots"], 1)
        self.assertEqual([r["tag"] for r in rows if r["shadow"]], ["button", "slot"])
        self.assertEqual(sum(r.get("text") == "Same" for r in rows), 2)
        labels = {r["text"]: r for r in rows if "text" in r}
        self.assertEqual(labels["Hidden"]["reason"], "no-box")
        self.assertEqual(labels["Below"]["reason"], "outside")
        self.assertEqual(labels["Clipped"]["reason"], "clipped")
        self.assertTrue(labels["Clipped"]["clips"])
        self.assertEqual(rows[labels["Sample"]["reference"] - 1]["tag"], "button")
        self.assertGreater(labels["Sample"]["offset"][1], 0)

    def test_receipts(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(elements.ui, "ROOT", Path(tmp)):
            path = Path(tmp) / "version" / "mobile"
            path.mkdir(parents=True)
            spec = dict(questions=[dict(id="P.fit")], catalog={"Q.ui.click": {}}, interview={"activate": {}})
            findings = [dict(id=key, dispatch=key != "retired", screenshot="001.png") for key in ("a","retired","b")]
            (path / "findings.jsonl").write_text("".join(json.dumps(r)+"\n" for r in findings))
            (path / "review.md").write_text("Q.ui.click and activate")
            a, b = [dict(id=key, snapshot="version", status="gap", method="visual", answers={"P.fit":"Missing"},
                         evidence=[f"version/mobile/findings.jsonl:{i}"]) for key, i in (("a", 1), ("b", 3))]

            def verify(*rows):
                (path / "replies.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))
                return elements.check(path, dict(dispatch=2), spec)

            self.assertEqual(verify(b, a)[0]["gap"], 2)
            self.assertRaises(ValueError, verify, a)
            for invalid in (a, dict(b, id="retired"), dict(b, status="approved"), dict(b, snapshot="old"),
                            dict(b, answers={}), dict(b, method="guess"), dict(b, evidence=a["evidence"])):
                with self.subTest(invalid=invalid):
                    self.assertRaises(ValueError, verify, a, invalid)
            self.assertRaises(ValueError, elements.unique, [("status", "gap"), ("status", "drift")])


if __name__ == "__main__":
    unittest.main()
