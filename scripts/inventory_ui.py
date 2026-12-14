#!/usr/bin/env python3
"""Inventory every clickable console element page by page and check for a control ID.

Count instances, including button, data-act, data-clk, summary and details. total
counts all clickable elements, ctl counts those with data-ctl in the state machine
and no_ctl identifies gate failures. Print each missing control's selector and text.

Run python3 scripts/inventory_ui.py [base_url]
"""
import asyncio
import os
import re
import sys

from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8787"
# Use CHROME first for the browser path in CI and containers.
# Otherwise use the browser bundled with Playwright. A fixed path such as /usr/local/bin/chromium
# works only in the Linux image and fails on Windows with executable doesn't exist.
_CHROME = os.environ.get("CHROME", "").strip()
CHROME = _CHROME or None
PAGES = ["projects", "project&project=%s" % os.environ.get("P", "验收项目"), "positions",
         "position&position=architect", "skills", "tools", "user", "ops", "arch",
         "click-machine", "traces", "knowledge", "logs", "artifacts"]


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        c = await b.new_context(viewport={"width": 430, "height": 900})
        pg = await c.new_page()
        total = ctl = 0
        bad = []
        for q in PAGES:
            await pg.goto("%s/manage.html?view=%s" % (BASE, q), wait_until="load")
            await pg.wait_for_timeout(1200)
            row = await pg.evaluate("""() => {
              const sel = 'button,[data-act],[data-clk],[data-cube],summary,details.tool-call';
              const els = [...document.querySelectorAll(sel)].filter((e) => {
                if (e.closest('[hidden]')) return false;
                const r = e.getBoundingClientRect();
                return r.width > 0 && r.height > 0;
              });
              return {total: els.length,
                      ctl: els.filter((e) => e.dataset && e.dataset.ctl).length,
                      no: els.filter((e) => !(e.dataset && e.dataset.ctl))
                        .map((e) => '#' + (e.id || e.tagName) + ':' + (e.textContent || '').trim().slice(0, 12)).slice(0, 8)};
            }""")
            total += row["total"]; ctl += row["ctl"]
            print("  %-28s 可点 %3d 有控件id %3d 缺 %2d" % (q, row["total"], row["ctl"], len(row["no"])))
            if row["no"]:
                bad.append((q, row["no"]))
        print("合计：可点元素 %d，其中进状态机 %d" % (total, ctl))
        await b.close()
        if bad:
            print("没有控件 id 的可点元素（必须补 data-ctl 或在 controls 登记）：")
            for q, items in bad:
                print("  %s -> %s" % (q, items))
            return 1
        return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
