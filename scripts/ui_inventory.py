#!/usr/bin/env python3
"""可点实例清单：把页面上出现的每一个可点元素都登记成带状态机的一条记录。

逐页打开控制台，枚举真实 DOM 里的可点元素（button / data-clk / data-act / summary / 工具卡），
每条记录包含：页面、控件 id、点击种类、文案、点后去向、它自己的状态机。
结果写到 demand_engine/data/ui-inventory.json，供「点击状态机」页展示并由 gate_inventory.py 校验。
用法：python3 scripts/ui_inventory.py [--check] [base_url]
"""
import glob
import json
import os
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import yaml
from playwright.async_api import Error as BrowserError, async_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONSOLE = ROOT + "/ai_new/modules/agent_common/demand_engine/data/console.yaml"
DEMANDS = ROOT + "/ai_new/modules/agent_common/demand_engine/data/demands"
OUT = ROOT + "/ai_new/modules/agent_common/demand_engine/data/ui-inventory.json"

BASE = "http://127.0.0.1:8787"
CHECK = "--check" in sys.argv
for a in sys.argv[1:]:
    if a.startswith("http"):
        BASE = a

CHROME = os.environ.get("CHROME")  # 未指定时用 playwright 自带 chromium，跨平台同一份脚本

sys.path.insert(0, os.path.join(ROOT, "scripts"))
from lib.dom_sig import inventory_snapshot  # noqa: E402
import gate_inventory  # noqa: E402

def _demand_flat(rec):
    """需求 yaml 的 what/how 两段式合回平面记录：所有读取入口都从这里过。"""
    if not isinstance(rec, dict) or not ("what" in rec or "how" in rec):
        return rec
    cached = globals().get("_DEMAND_SCHEMA_MOD")
    if cached is None:
        import importlib.util as _ilu
        import os as _os
        _d = _os.path.dirname(_os.path.abspath(__file__))
        while _d and not _os.path.isdir(_os.path.join(_d, "ai_new")):
            _n = _os.path.dirname(_d)
            if _n == _d:
                break
            _d = _n
        _p = _os.path.join(_d, "ai_new", "modules", "agent_common",
                           "demand_engine", "private", "_schema.py")
        _spec = _ilu.spec_from_file_location("_demand_schema_flat", _p)
        cached = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(cached)
        globals()["_DEMAND_SCHEMA_MOD"] = cached
    return cached.flatten(rec)


def source_sig():
    return inventory_snapshot(ROOT)[0]


TOGGLE_KINDS = {"fold_text", "summary_fold", "wire_fold", "raw_fold", "tree_group",
                "section_fold", "deck_toggle", "member_chip", "popover_close",
                "filter", "dag_zoom", "deck_swipe", "stack_open"}
NAV_KINDS = {"nav", "crumb_up", "rail_open", "rail_close", "drawer_open", "drawer_scrim"}


def slug(label):
    import re
    s = re.sub(r"[\s+\uff0b]", "", str(label or ""))
    return re.sub(r"[^0-9A-Za-z_\-\u4e00-\u9fff]", "_", s) or "x"


def load_spec():
    shell = yaml.safe_load(Path(CONSOLE).read_text(encoding="utf-8")) or {}
    kinds = {k["key"]: k for k in (shell.get("click_machine") or {}).get("kinds") or []}
    controls = shell.get("controls") or {}
    views, acts = {}, {}
    for path in sorted(glob.glob(DEMANDS + "/view-*.yaml")):
        doc = _demand_flat(yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {})
        v = doc.get("view") or {}
        key = v.get("key")
        if not key:
            continue
        views[key] = v
        actmap = {}
        blobs = list(v.get("actions") or []) + [a for s in (v.get("sections") or []) for a in (s.get("actions") or [])]
        for s in (v.get("sections") or []):
            if s.get("submit"):
                blobs.append(s["submit"])
        for act in blobs:
            label = act.get("label") or act.get("text") or ""
            if not label:
                continue
            eff = "本页刷新"
            if act.get("view"):
                tv = act["view"]
                eff = "跳到 %s" % (tv if isinstance(tv, str) else (tv.get("key") or tv.get("view")))
            elif act.get("modal"):
                eff = "打开弹窗 %s" % act["modal"]
            elif act.get("confirm") or act.get("flash"):
                eff = "本页刷新"
            actmap[(key, label.replace("＋ ", ""))] = eff
        acts[key] = actmap
    return views, acts, kinds, controls


def machine_of(kind, ctx_ctl, controls):
    """每条记录自己的状态机：控件登记过就用登记的，没有就按点击种类给默认。"""
    if ctx_ctl in controls:
        row = controls[ctx_ctl]
        return {"states": list(row.get("states") or []), "transitions": dict(row.get("transitions") or {})}
    if kind in TOGGLE_KINDS:
        return {"states": ["idle", "done"], "transitions": {"idle": ["done"], "done": ["idle"]}}
    if kind in ("modal_cancel", "modal_backdrop"):
        return {"states": ["idle", "busy"], "transitions": {"idle": ["busy"], "busy": ["idle"]}}
    if kind in NAV_KINDS:
        return {"states": ["idle", "busy"], "transitions": {"idle": ["busy"], "busy": ["idle"]}}
    return {"states": ["idle", "busy", "done", "disabled"],
            "transitions": {"idle": ["busy"], "busy": ["done", "idle"], "done": ["idle"], "disabled": []}}


async def collect(pages):
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox"]}
        if CHROME:
            kw["executable_path"] = CHROME
        b = await p.chromium.launch(**kw)
        c = await b.new_context(viewport={"width": 430, "height": 900})
        # 控制台页面走 web.gate 鉴权（未登录 302 到 login.html）：清单要采真实 DOM，
        # 因此允许用环境变量传已授权令牌，写成 hive_token cookie；不传就按匿名采（会被打回登录页）。
        token = os.environ.get("HIVE_TOKEN") or ""
        if token:
            host = BASE.split("//", 1)[-1].split("/", 1)[0].split(":", 1)[0]
            await c.add_cookies([{"name": "hive_token", "value": token, "domain": host,
                                  "path": "/"}])

        async def same_origin(route):
            if route.request.url.startswith(BASE.rstrip("/") + "/"):
                await route.continue_()
            else:
                await route.abort()
        await c.route("**/*", same_origin)
        pg = await c.new_page()
        errors = []
        pg.on("pageerror", lambda err: errors.append(str(err)))
        rows, miss = [], []
        for view, q in pages:
            response = await pg.goto("%s/manage.html?view=%s" % (BASE, q), wait_until="load")
            if not response or not response.ok or urlsplit(pg.url).path != "/manage.html":
                raise ValueError(f"{view} 未进入管理页面，请检查登录和 HIVE_TOKEN")
            try:
                await pg.wait_for_function("""view => typeof state !== 'undefined' && state.view === view &&
                    document.querySelector('#view-body .view-scroll') &&
                    document.querySelector('hive-navigation [data-clk="nav"]')""", arg=view, timeout=15000)
            except BrowserError as exc:
                raise ValueError(f"{view} 页面或导航未就绪：{errors[:3]} {exc}") from exc
            await pg.wait_for_timeout(1200)
            if errors or await pg.query_selector("#view-body .missing-page"):
                raise ValueError(f"{view} 渲染异常或缺少详情数据：{errors[:3]}")
            items = await pg.evaluate("""() => {
              const sel = 'button,sl-button,sl-icon-button,sl-tab,[data-act],[data-clk],[data-cube],summary,details.tool-call';
              return [...document.querySelectorAll(sel)].filter((e) => {
                // 原生 details/summary 是浏览器自带的展开收起，不是需要状态机的动作控件；
                // 工具卡里的按钮仍会被单独枚举。
                if (e.tagName === 'SUMMARY' || e.tagName === 'DETAILS') return false;
                const r = e.getBoundingClientRect();
                return r.width > 0 && r.height > 0 && !e.closest('[hidden]');
              }).map((e) => ({ctl: e.dataset.ctl || '', clk: e.dataset.clk || '',
                              tag: e.tagName, label: (e.textContent || '').trim().slice(0, 18)}));
            }""")
            if not items:
                raise ValueError(f"{view} 没有可点元素，取消生成")
            for it in items:
                if not it["ctl"]:
                    miss.append((view, it["tag"], it["label"]))
                rows.append(dict(view=view, ctl=it["ctl"], kind=it["clk"] or "button",
                                 tag=it["tag"], label=it["label"]))
        await b.close()
        return rows, miss


def first(demand, key, field):
    """取一条真实数据的标识，让详情页也进清点范围。"""
    import urllib.request
    req = urllib.request.Request("%s/api/rpc/demand_engine/run" % BASE,
                                 data=json.dumps({"id": demand, "input": {}}).encode(),
                                 headers={"Content-Type": "application/json"})
    if os.environ.get("HIVE_TOKEN"):
        req.add_unredirected_header("X-Auth-Token", os.environ["HIVE_TOKEN"])
    with urllib.request.urlopen(req, timeout=15) as resp:
        raw = resp.read().decode()
        ctype = (resp.headers.get("Content-Type") or "").lower()
    r = json.loads(raw) if "json" in ctype else yaml.safe_load(raw)
    result = (r.get("result") or {}).get("result") or {}
    if not isinstance(result.get(key), list):
        raise ValueError(f"{demand} 未返回 {key} 列表，请核对登录和服务状态")
    for it in result[key]:
        value = it.get(field) or it.get("id") or it.get("name")
        if value:
            return value
    return ""


def main():
    try:
        return scan()
    except (OSError, ValueError, BrowserError, yaml.YAMLError) as exc:
        print(f"采集失败，已保留原清单：{exc}")
        return 1


def scan():
    before = inventory_snapshot(ROOT)
    views, acts, kinds, controls = load_spec()
    pages = [(k, k) for k, v in views.items() if v.get("menu")]
    proj = first("projects-list", "items", "id")
    tid = first("ticket-list", "items", "id")
    tproj = first("ticket-list", "items", "project")
    if proj:
        pages.append(("project", "project&" + urlencode({"project": proj})))
    if tid:
        pages.append(("ticket", "ticket&" + urlencode({"ticket": tid, "project": tproj})))
    pages.append(("position", "position&position=architect"))
    rows, miss = asyncio_run(collect(pages))
    missing = {view for view, _ in pages} - {r["view"] for r in rows}
    if missing or miss:
        print("拒绝不完整清单，空页面 %s，缺控件 id %d 个：%s" % (sorted(missing), len(miss), miss[:10]))
        return 1
    for r in rows:
        if not r["ctl"] or r["kind"] not in kinds:
            miss.append((r["view"], r["ctl"] or r["kind"], r["label"]))
            continue
        m = machine_of(r["kind"], r["ctl"], controls)
        r.update({"states": m["states"], "transitions": m["transitions"]})
        label = r["label"].replace("＋ ", "")
        r["effect"] = (acts.get(r["view"], {}) or {}).get(label, "本页刷新")
        if r["ctl"].startswith("ctl.nav."):
            r["effect"] = "导航（收起侧栏）"
        elif r["kind"] in TOGGLE_KINDS:
            r["effect"] = "只改本页显示"
    pages_sum = {}
    for r in rows:
        pages_sum[r["view"]] = pages_sum.get(r["view"], 0) + 1
    if miss:
        print("控件 id 或点击种类无效：%s" % miss[:10])
        return 1
    sig, sources = inventory_snapshot(ROOT)
    if before != (sig, sources):
        print("扫描期间 DOM 源码发生变化，取消生成，请重新扫描")
        return 1
    body = {"sig": sig, "sources": sources,
            "stats": {"instances": len(rows), "pages": len(pages_sum),
                      "kinds": len({r["kind"] for r in rows})},
            "pages": [{"view": k, "count": v} for k, v in sorted(pages_sum.items(), key=lambda x: -x[1])],
            "rows": rows}
    bad = gate_inventory.validate_inventory(body)
    if bad:
        return gate_inventory.emit(bad)
    if CHECK:
        bad = gate_inventory.problems(OUT)
        if bad:
            return gate_inventory.emit(bad)
        old = json.loads(Path(OUT).read_text(encoding="utf-8"))
        prev = len(old["rows"])
        drift = len(rows) - prev
        # 运行期数据可变，可点数量只提示。
        print("清单校验通过：签名一致，活扫描缺控件 id 0 个"
              + ("（可点实例 %d，清单记录 %d，差 %d 来自运行期数据差异）" % (len(rows), prev, drift) if drift else "，可点实例 %d" % len(rows)))
        return 0
    # 临时文件与目标同目录，写入失败或校验失败时保留原清单。
    with tempfile.NamedTemporaryFile(dir=Path(OUT).parent, delete=False) as temp:
        staged = Path(temp.name)
    try:
        staged.write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        os.replace(staged, OUT)
    finally:
        staged.unlink(missing_ok=True)
    print("已写入 %s：%d 个可点实例，覆盖 %d 个页面，缺控件 id %d 个"
          % (OUT, len(rows), len(pages_sum), len(miss)))
    return 0


def asyncio_run(coro):
    import asyncio
    return asyncio.run(coro)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())


