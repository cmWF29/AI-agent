# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_probe_ui2.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障探针，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""按 verify_e2e 的时序建项目，抓 RPC 响应与 toast。"""

import asyncio
import sys
import time
from pathlib import Path

ROOT = Path(r"E:/AI/hive-ai")
for p in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "lib"),
          str(ROOT / "scripts" / "lib" / "layers")):
    sys.path.insert(0, p)

import _bootstrap  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402


async def main():
    boot = _bootstrap.boot(overrides={"timer": {"tick_interval_s": 3600, "min_interval_s": 0}})
    base = "http://127.0.0.1:%d" % boot.port
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(args=["--no-sandbox"])
            c = await b.new_context()
            await c.add_cookies([{"name": "hive_token", "value": "t",
                                  "domain": "127.0.0.1", "path": "/"}])
            pg = await c.new_page()
            hits = []
            bodies = []

            async def _resp(r):
                if "/api/rpc/demand_engine/run" in r.url:
                    try:
                        bodies.append(await r.text())
                    except Exception as exc:  # noqa: BLE001
                        bodies.append("read_fail:%s" % exc)
                if "/api/" in r.url:
                    hits.append((r.status, r.url.split("/api/")[-1][:60]))

            pg.on("response", lambda r: asyncio.ensure_future(_resp(r)))
            pg.on("request", lambda r: hits.append(("REQ", (r.post_data or "")[:200]))
                  if "demand_engine/run" in r.url else None)
            pg.on("requestfailed", lambda r: hits.append(("FAIL", r.url[:80])))
            await pg.goto(base + "/manage.html?view=projects", wait_until="load", timeout=60000)
            await pg.wait_for_selector("#view-body .view-head", timeout=30000)
            await pg.wait_for_timeout(800)
            await pg.locator("#view-body .view-head sl-button", has_text="新建项目").first.click()
            await pg.wait_for_function("""() => {
              const d=document.querySelector('#modal');
              return !!(d && d.open && d.label === '新建项目'
                        && document.querySelectorAll('#modal-form [name]').length >= 1);
            }""", timeout=20000)
            name = "时序探针-%d" % int(time.time())
            await pg.evaluate("""name => {
              const el=document.querySelector('#modal-form [name=name]');
              el.value=name; el.dispatchEvent(new Event('input',{bubbles:true}));
              el.dispatchEvent(new Event('sl-input', {bubbles:true}));
              document.querySelector('#modal-ok').click();
            }""", name)
            await pg.wait_for_timeout(2000)
            print("hits:", hits[-6:])
            print("bodies:", (bodies[-1] or "")[:400] if bodies else "none")
            print("toast:", await pg.evaluate("((document.querySelector('#toast')||{}).innerText||'').slice(0,200)"))
            print("cards:", await pg.evaluate("[...document.querySelectorAll('#view-body .pcard')].map(c=>c.innerText.split('\\n')[0])"))
            await b.close()
    finally:
        boot.cleanup()


asyncio.run(main())
