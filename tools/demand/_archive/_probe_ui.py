# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_probe_ui.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障探针，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""打开项目页并打印控制台/网络失败，定位"项目卡不出现"。"""

import asyncio
import sys
from pathlib import Path

ROOT = Path(r"E:/AI/hive-ai")
for p in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "lib"), str(ROOT / "scripts" / "lib" / "layers")):
    sys.path.insert(0, p)

import _bootstrap  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402

BASE = ""


async def main():
    boot = _bootstrap.boot(overrides={"timer": {"tick_interval_s": 3600, "min_interval_s": 0}})
    try:
        base = "http://127.0.0.1:%d" % boot.port
        async with async_playwright() as p:
            b = await p.chromium.launch(args=["--no-sandbox"])
            c = await b.new_context()
            await c.add_cookies([{"name": "hive_token", "value": "t",
                                  "domain": "127.0.0.1", "path": "/"}])
            pg = await c.new_page()
            logs = []
            pg.on("console", lambda m: logs.append(("console", m.type, m.text[:200])))
            pg.on("pageerror", lambda e: logs.append(("pageerror", "", str(e)[:300])))
            pg.on("requestfailed", lambda r: logs.append(("reqfail", r.url[:120], r.failure)))
            pg.on("response", lambda r: logs.append(("resp", r.status, r.url[:120]))
                  if r.status >= 400 else None)
            await pg.goto(base + "/manage.html?view=projects", wait_until="load", timeout=60000)
            await pg.wait_for_selector("#view-body .view-head", timeout=30000)
            await pg.wait_for_timeout(2500)
            cards = await pg.evaluate("document.querySelectorAll('#view-body .pcard').length")
            print("cards0:", cards)
            # 走真实创建流程，抓 projects-create 的响应
            await pg.locator("#view-body .view-head sl-button", has_text="新建项目").first.click()
            await pg.wait_for_function("""() => {
              const d=document.querySelector('#modal');
              return !!(d && d.open && d.label === '新建项目');
            }""", timeout=20000)
            name = "探针项目-%d" % __import__("time").time_ns()
            await pg.evaluate("""name => {
              const el=document.querySelector('#modal-form [name=name]');
              el.value=name; el.dispatchEvent(new Event('input',{bubbles:true}));
              document.querySelector('#modal-ok').click();
            }""", name)
            await pg.wait_for_timeout(3000)
            cards2 = await pg.evaluate("document.querySelectorAll('#view-body .pcard').length")
            body2 = await pg.evaluate("document.querySelector('#view-body').innerText.slice(0,300)")
            print("cards1:", cards2, "name:", name)
            print("body1:", body2.replace("\n", " | ")[:300])
            body = await pg.evaluate("document.querySelector('#view-body').innerText.slice(0,400)")
            print("cards:", cards)
            print("body:", body.replace("\n", " | ")[:400])
            for row in logs[-25:]:
                print(row)
            await b.close()
    finally:
        boot.stop()


asyncio.run(main())
