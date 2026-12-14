"""py -3.13 -B -m unittest tools.inspection.test_visible_buttons"""
import json
import unittest

from playwright.sync_api import sync_playwright

if __package__:
    from . import visible_buttons as buttons
else:
    import visible_buttons as buttons


class VisibilityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        browser = pw.chromium.launch()
        cls.addClassCleanup(browser.close)
        cls.page = browser.new_page(viewport=dict(width=400, height=300))
        cls.page.route("**/*", lambda route: route.abort())

    def inspect(self, html):
        self.page.set_content("<!doctype html>" + html)
        self.page.evaluate("window.scrollTo(0,0)")
        result = {"coverage": {"states": []}, "targets": []}
        buttons.observe(self.page, "fixture", "page", "default", result)
        return result["targets"], result["coverage"]["states"][0]

    def test_repeated_and_shadow_instances(self):
        html = """
          <button data-ctl="same">Same</button><button data-ctl="same">Same</button>
          <input type=submit value="Submit">
          <div role="button">Action</div><div data-go="1">Card</div>
          <span style="cursor:pointer">Possible<span>Text</span></span>
          <div id="panel"></div><sl-button>Custom</sl-button>
          <script>
          document.querySelector('#panel').attachShadow({mode:'open'}).innerHTML='<button>Inner</button>';
          document.querySelector('sl-button').attachShadow({mode:'open'}).innerHTML='<button><slot></slot></button>';
          </script>"""
        rows, state = self.inspect(html)
        self.assertEqual(len(rows), 8, state)
        self.assertEqual(len({r["id"] for r in rows}), 8)
        self.assertEqual([r["label"] for r in rows].count("Same"), 2)
        self.assertEqual({r["kind"] for r in rows}, {"native", "role", "binding", "pointer", "custom"})
        self.assertIn(" >>> ", next(r["locator"] for r in rows if r["label"] == "Inner"))
        self.assertEqual(rows, self.inspect(html)[0])

    def test_hidden_transparent_clipped_outside_and_disabled(self):
        rows, state = self.inspect("""
            <button hidden>Hidden</button><div style="visibility:hidden"><button>Hidden</button></div>
            <div style="opacity:0"><button>Clear</button></div>
            <div style="height:0;overflow:hidden"><button>Clipped</button></div>
            <button style="position:fixed;top:-100px">Offscreen</button>
            <fieldset disabled><button>Disabled</button></fieldset>
            <button disabled style="pointer-events:none">Disabled pass-through</button>
            <span role=button aria-disabled=true>Unavailable</span>
        """)
        self.assertEqual(state["counts"], dict(hidden=2, transparent=1, clipped=1, outside=1, viewport=3))
        self.assertTrue(all(r["disabled"] for r in rows))
        self.assertEqual(rows[1]["evidence"]["hits"], 0)

    def test_scroll_and_restore(self):
        rows, state = self.inspect("""
            <div style="height:75px;overflow-y:auto">
              <div style="height:400px"></div><button>Inner scroll</button>
            </div>
            <div style="height:500px"></div><button>Page scroll</button>
        """)
        self.assertEqual(state["counts"], dict(scrolled=2))
        self.assertTrue(all(r["evidence"]["scroll"] for r in rows))
        self.assertEqual(self.page.evaluate("[scrollY,document.querySelector('div').scrollTop]"), [0, 0])

    def check_overlay(self, style, hits):
        rows, state = self.inspect(f"""
            <style>button,#layer{{position:absolute;inset:0;width:150px;height:80px}}</style>
            <button>Below</button><div id=layer style="{style}"></div>""")
        self.assertEqual(len(rows), 1)
        self.assertEqual(state["counts"], {"occlusion-review": 1})
        row = rows[0]
        self.assertEqual(row["visibility"], "review")
        self.assertIn("review-visibility", row["flags"])
        self.assertEqual(row["evidence"]["hits"], hits)
        self.assertEqual(row["evidence"]["blockers"][0]["id"], "layer")
        self.assertEqual(self.page.locator("#layer").get_attribute("style"), style)
        self.assertEqual(self.page.evaluate("document.elementFromPoint(50,35).tagName"),
                         "BUTTON" if hits else "DIV")

    def test_transparent_blocker(self):
        self.check_overlay("position:absolute", 0)

    def test_translucent_blocker(self):
        self.check_overlay("background:rgba(0,0,0,.15)", 0)

    def test_white_pointer_passthrough(self):
        self.check_overlay("background:white;pointer-events:none", 9)

    def test_partial_coverage(self):
        rows, _ = self.inspect("""
            <button style="position:absolute;left:0;top:0;width:150px;height:70px">Partial</button>
            <div style="position:absolute;left:0;top:0;width:75px;height:70px;background:black"></div>""")
        self.assertEqual(rows[0]["visibility"], "observed")
        self.assertIn("occlusion", rows[0]["flags"])
        self.assertTrue(0 < rows[0]["evidence"]["hits"] < 9)


class ConsoleTest(unittest.TestCase):
    def test_actual_console(self):
        result = buttons.collect()
        json.dumps(result, allow_nan=False)
        c, rows = result["coverage"], result["targets"]
        self.assertEqual(c["source_sha256"], buttons.source_digest())
        self.assertEqual(len(c["views"]), 27)
        self.assertEqual(len(c["forms"]), 9)
        self.assertEqual(list(c["forms"].values()).count("view-forms"), 6)
        self.assertEqual(len({r["id"] for r in rows}), len(rows))
        self.assertEqual(c["observed"] + c["review"], len(rows))
        self.assertEqual(c["observed"], sum(r["visibility"] == "observed" for r in rows))
        self.assertGreater(c["review"], 0)
        self.assertEqual(len(result["gaps"]), 3, result["gaps"])
        for device in ("mobile", "desktop"):
            matrix = c["by_device"][device]
            self.assertEqual(set(matrix["views"]), set(c["views"]))
            self.assertTrue(all("default" in modes for modes in matrix["views"].values()))
            self.assertEqual(set(matrix["forms"]), set(c["forms"]))
            self.assertTrue(all(matrix["forms"].values()), matrix)
            observed = [r for r in rows if r["device"] == device and r["visibility"] == "observed"]
            self.assertTrue(all(r["evidence"] and r["locator"] and r["id"] for r in observed))
            self.assertTrue(any(r["state"] == "locked" and r["disabled"] for r in observed))
            self.assertTrue(any(r["state"] == "expanded" for r in observed))
            self.assertTrue(any(r["view"] == "nodes.html" and r["label"] == "Retry" for r in observed))
            self.assertTrue(any(r["view"] == "login.html" and r["state"] == "open" for r in observed))
            self.assertEqual({r["state"][6:] for r in observed if r.get("clk") == "modal_ok"}, set(c["forms"]))


if __name__ == "__main__":
    unittest.main()
