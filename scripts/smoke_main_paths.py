"""四条主路径浏览器冒烟：登录页 → 控制台 → 需求页 → 工单页。

跑法（本机常驻服务已有 playwright 时会用系统 Chrome/Edge，不必再下 chromium）：

    set CHROME=C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe
    python scripts/smoke_main_paths.py http://127.0.0.1:8787 --out E:\\AI\\batches\\smoke

每步落一张截图 + 一条 {step, ok, detail, shot}，最后打印 JSON 与总判定；退出码 0 才算冒烟通过。
判据按"用户能看见的内容"给：有字、有区块、无 JS 异常、URL 不被静默改写。
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

from playwright.async_api import async_playwright

CHROME = os.environ.get("CHROME", "").strip() or None
BASE = "http://127.0.0.1:8787"


async def _settle(pg, selector="#view-body", tries=120):
    """等首屏退掉 loading（视图装配是异步的，冷启动可能慢）。"""
    for _ in range(tries):
        await pg.wait_for_timeout(250)
        try:
            done = await pg.evaluate(
                "(sel) => { const b=document.querySelector(sel); return !b || !b.querySelector('.loading,.skel'); }",
                selector)
        except Exception:  # noqa: BLE001
            return False
        if done:
            return True
    return False


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default=BASE)
    ap.add_argument("--out", default=str(Path("E:/AI/batches") / ("smoke-" + time.strftime("%Y%m%d-%H%M%S"))))
    args = ap.parse_args()
    base = args.base.rstrip("/")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    steps = []
    errs = []

    def mark(step, ok, detail, shot=""):
        steps.append({"step": step, "ok": bool(ok), "detail": detail, "shot": shot})
        print(("[PASS] " if ok else "[FAIL] ") + step + " — " + detail)

    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        ctx, pg = await browser.new_context(viewport={"width": 1440, "height": 900}), None
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        try:
            # 1 登录页：原生表单即可用（不再等 shoelace），静态文案在
            await pg.goto(base + "/login.html", wait_until="load", timeout=60000)
            login = await pg.evaluate("""() => ({
              user: !!document.querySelector('input#username'),
              pwd: !!document.querySelector('input#password'),
              btn: !!document.querySelector('button[data-chrome="login"],button'),
              shoelace: !!document.querySelector('script[src*="shoelace"]'),
              text: (document.body.innerText||'').trim().slice(0,60)})""")
            shot1 = str(out / "01-login.png")
            await pg.screenshot(path=shot1, full_page=True)
            mark("登录页", login["user"] and login["pwd"] and login["btn"] and not login["shoelace"],
                 "原生输入=%s/%s 按钮=%s 未引 shoelace=%s 文案=%r"
                 % (login["user"], login["pwd"], login["btn"], not login["shoelace"], login["text"]), shot1)

            # 2 控制台：外壳与视图体都要有内容
            await pg.goto(base + "/manage.html", wait_until="load", timeout=60000)
            await _settle(pg)
            shell = await pg.evaluate("""() => ({
              body: (document.querySelector('#view-body').innerText||'').trim().length,
              menus: document.querySelectorAll('#menus a,#menus button,.menu a,.menu button').length,
              title: (document.title||'')})""")
            shot2 = str(out / "02-console.png")
            await pg.screenshot(path=shot2, full_page=True)
            mark("控制台", shell["body"] > 0,
                 "视图体字数=%d 菜单项=%d 标题=%r" % (shell["body"], shell["menus"], shell["title"]), shot2)

            # 3 需求页：需求清单要出表格/卡片，且地址里的 view 键不被改写
            keys = await pg.evaluate("""async () => {
              const r = await run('views-list', {});
              const vs = r.filter(x => x.view && x.view.key).map(x => x.view);
              const pick = (want) => { for (const k of want) { const hit = vs.find(v => v.key === k); if (hit) return hit.key; } return ''; };
              const proj = vs.find(v => (v.params||[]).includes('project'));
              return {spec: pick(['arch', 'spec', 'demands']), project: proj ? proj.key : '',
                      all: vs.map(v => v.key)};
            }""")
            spec_key = keys["spec"] or "arch"
            await pg.goto(base + "/manage.html?view=" + spec_key, wait_until="load", timeout=60000)
            await _settle(pg)
            spec = await pg.evaluate("""() => ({
              view: new URLSearchParams(location.search).get('view'),
              body: (document.querySelector('#view-body').innerText||'').trim().length,
              rows: document.querySelectorAll('#view-body .vsec,#view-body .tbl-wrap,#view-body .pcard').length,
              notice: (document.querySelector('#view-body [data-notice]')||{}).dataset
                       ? document.querySelector('#view-body [data-notice]').dataset.notice : ''})""")
            shot3 = str(out / "03-demands.png")
            await pg.screenshot(path=shot3, full_page=True)
            mark("需求页", spec["view"] == spec_key and spec["body"] > 0 and spec["rows"] > 0,
                 "view=%s 字数=%d 区块=%d 说明卡=%r"
                 % (spec["view"], spec["body"], spec["rows"], spec["notice"]), shot3)

            # 4 工单页：先用界面同一套需求建一个项目，再进项目详情看秘书队列卡
            created = await pg.evaluate("""async () => {
              const r = await run('projects-create', {name: 'smoke-' + Date.now()});
              return {id: (r&&r.id)||'', ok: !!(r&&r.id)};
            }""")
            detail = {"id": created["id"], "queue": "", "body": 0}
            if created["ok"]:
                proj_key = keys["project"] or "project"
                await pg.goto(base + "/manage.html?view=" + proj_key + "&project=" + created["id"],
                              wait_until="load", timeout=60000)
                await _settle(pg)
                detail.update(await pg.evaluate("""() => {
                  const b=document.querySelector('#view-body');
                  const q=b&&b.querySelector('[data-queue-state]');
                  return {queue: q? q.dataset.queueState:'', body:(b&&b.innerText||'').trim().length};
                }"""))
            shot4 = str(out / "04-ticket.png")
            await pg.screenshot(path=shot4, full_page=True)
            mark("工单页", created["ok"] and detail["body"] > 0,
                 "项目=%s 视图体字数=%d 队列态=%r" % (detail["id"], detail["body"], detail["queue"]), shot4)
        finally:
            await browser.close()

    payload = {"base": base, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": steps,
               "js_errors": errs[:5], "green": sum(1 for s in steps if s["ok"]),
               "total": len(steps)}
    (out / "smoke.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n截图目录：%s" % out)
    print(json.dumps({"green": payload["green"], "total": payload["total"],
                      "js_errors": payload["js_errors"]}, ensure_ascii=False))
    ok = payload["green"] == len(steps) and not errs
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))