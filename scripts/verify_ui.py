"""控制台 UI 回归：把临时排查脚本固化成可重复的一条命令。

跑法：python3 scripts/verify_ui.py [base_url]
覆盖这几件事（都是这轮真出过问题的点）：
  1. 每个可点动作按钮都有控件状态机（data-ctl 不为空）
  2. 归档项目单独一摞，卡内只剩「删除」，没有改名/归档
  3. 已归档项目详情带「已归档·只读」，重命名/新建工单是 disabled
  4. 已结单工单：composer 内追加备注/语音/发送三个控件 + chat 头部结单项一起 disabled
  5. 消息时间带年月日
  6. 岗位流程是 DAG：有节点、有回边，缩放按钮能改百分比
  7. 报文/原文展开后重渲染不回收
  8. 项目列表是会话行，悬停仍能改名/归档/删除
  9. 工单页走 IM 版式：无 1970 假日期、聊天占主视口、返回后页头恢复
"""
from __future__ import annotations
import asyncio
import os
import re
import sys
import time

from playwright.async_api import async_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8787").rstrip("/")
# 浏览器可执行文件：CHROME 环境变量优先（CI/容器里指到装好的 chromium），
# 没给就交给 playwright 自带浏览器。写死 /usr/local/bin/chromium 只在
# Linux 镜像里成立，Windows 上必然报 executable doesn't exist。
_CHROME = os.environ.get("CHROME", "").strip()
CHROME = _CHROME or None
FAILS = []


def check(name, ok, detail=""):
    print(("  OK  " if ok else "  FAIL") + " " + name + ((" · " + str(detail)) if detail and not ok else ""))
    if not ok:
        msg = name + (" · " + str(detail) if detail else "")
        FAILS.append(msg)
        # CI 日志默认要登录才能看；把失败项打成注解，失败页直接可见。
        print("::error::UI 回归失败：" + msg.replace("\n", " "))


async def settle_view(pg, timeout=20000):
    """等视图内容落盘：外壳脚本异步取数后才渲染卡片/会话/表格；
    采样太早会拿到加载态或未置灰的控件。"""
    try:
        await pg.wait_for_selector(
            "#view-body .pcard, #view-body .chat, #view-body .tbl-wrap, "
            "#view-body .side-card, #view-body .vsec",
            timeout=timeout)
        # 取数落盘后还有一轮渲染；共享 runner 上固定 700ms 容易采到动画中间态。
        try:
            await pg.wait_for_load_state("networkidle", timeout=3000)
        except Exception:
            pass
        await pg.wait_for_timeout(1200)
    except Exception:
        await pg.wait_for_timeout(800)


async def open_view(pg, q):
    await pg.goto(BASE + "/manage.html?" + q, wait_until="load")
    await settle_view(pg)


async def ensure_active_project(pg):
    """列表版式断言需要一行真实项目；空数据根上先走产品自己的建项目/建工单需求补数据。"""
    have = await pg.evaluate("""() => !!document.querySelector('.vsec .cards.deck .pcard')""")
    if have:
        return True
    name = "UI回归项目-%d" % int(time.time())
    try:
        seeded = await pg.evaluate("""async (name) => {
          const made = await run('projects-create', {name, root: ''});
          const pid = made && made.id;
          if (!pid) return null;
          await run('ticket-create', {title: 'UI回归工单', goal: '', project: pid, kind: 'normal'});
          return pid;
        }""", name)
    except Exception:
        seeded = None
    await open_view(pg, "view=projects")
    ok = await pg.evaluate("""() => !!document.querySelector('.vsec .cards.deck .pcard')""")
    if not ok:
        raise RuntimeError("项目列表为空且自动补数据失败（project=%s）" % seeded)
    return ok


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        c = await b.new_context(viewport={"width": 1100, "height": 1000})
        pg = await c.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))

        # 1. 控件状态机
        await open_view(pg, "view=projects")
        await ensure_active_project(pg)
        bad = await pg.evaluate("""() => [...document.querySelectorAll('[data-act]')]
          .filter((e) => !e.dataset.ctl).map((e) => e.textContent.trim())""")
        check("每个动作按钮都有 data-ctl", not bad, bad)

        # 1c. render 生成的卡片/头部动作必须是 sl-button，不回退原生 button
        renderBtns = await pg.evaluate("""() => ({
          sl: document.querySelectorAll('.acts sl-button, .chat-head-actions sl-button, .view-head sl-button').length,
          native: document.querySelectorAll('.acts button, .chat-head-actions button, .view-head button').length
        })""")
        check("render 卡片/头部动作是 sl-button", renderBtns["sl"] > 0 and renderBtns["native"] == 0, renderBtns)

        # 1a. 项目列表是堆叠卡版式；管理动作不能被版式吞掉（展开后每张都有）
        listed = await pg.evaluate("""() => {
          const cards = document.querySelector('.vsec .cards');
          const card = document.querySelector('.pcard');
          const btn = document.querySelector('[data-deck-open]');
          return {deck: !!cards && cards.classList.contains('deck'), card: !!card, toggle: !!btn};
        }""")
        check("项目列表用堆叠卡版式", listed["deck"] and listed["card"] and listed["toggle"], listed)
        if listed["card"]:
            await pg.click("[data-deck-open]")
            await pg.wait_for_timeout(350)
            await pg.hover(".pcard")
            # 共享 runner 上过渡可能被主线程拖慢：等到不透明度真正上来再采样，别靠固定 220ms。
            try:
                await pg.wait_for_function(
                    """() => { const a=document.querySelector('.pcard .acts');
                       return a && parseFloat(getComputedStyle(a).opacity) > 0.9; }""",
                    timeout=4000)
            except Exception:
                pass
            vis = await pg.evaluate("""() => {
              const a = document.querySelector('.pcard .acts');
              if (!a) return null;
              const s = getComputedStyle(a);
              return {opacity: s.opacity, display: s.display, buttons: a.querySelectorAll('sl-button').length};
            }""")
            check("堆叠卡展开后仍可改名/归档/删除", bool(vis) and float(vis["opacity"]) > 0.9
                  and vis["display"] != "none" and vis["buttons"] >= 3, vis)

        # 1b. Shoelace 组件真的接入：外壳按钮/图标按钮/弹窗/加载器都在
        sl = await pg.evaluate("""() => ({
          buttons: document.querySelectorAll('sl-button,sl-icon-button').length,
          dialog: !!document.querySelector('sl-dialog'),
          spinner: !!customElements.get('sl-spinner')
        })""")
        check("页面接入 Shoelace 按钮/弹窗/加载组件", sl["buttons"] > 0 and sl["dialog"] and sl["spinner"], sl)
        dlg = await pg.evaluate("""() => {
          const d = document.querySelector('#modal');
          return d ? {tag: d.tagName, show: typeof d.show, hide: typeof d.hide} : null;
        }""")
        check("通用弹窗为 sl-dialog 且带 show/hide",
              bool(dlg) and dlg["tag"] == "SL-DIALOG" and dlg["show"] == "function" and dlg["hide"] == "function", dlg)

        # 1d. 弹窗入口必须真的能打开表单（只检查 <sl-dialog> 存在挡不住 FORMS 为空）
        opened = await pg.evaluate("""() => {
          const b=[...document.querySelectorAll('#view-body .view-head sl-button')]
            .find(x=>/新建项目/.test(x.textContent));
          if(!b) return {clicked:false};
          b.click(); return {clicked:true};
        }""")
        await pg.wait_for_timeout(500)
        try:
            await pg.wait_for_function("() => { const d=document.querySelector('#modal'); return !!(d && d.open); }",
                                       timeout=4000)
        except Exception:
            pass
        modal = await pg.evaluate("""() => {
          const d=document.querySelector('#modal');
          return {open:!!(d&&d.open), label:(d&&d.label)||'',
                  fields:document.querySelectorAll('#modal-form sl-input,#modal-form sl-textarea').length,
                  err:(document.querySelector('#modal-err')||{}).textContent||''};
        }""")
        check("「新建项目」能打开表单",
              opened["clicked"] and modal["open"] and modal["label"] == "新建项目"
              and modal["fields"] >= 1, {"clicked": opened, "modal": modal})
        if modal["open"]:
            await pg.evaluate("() => document.querySelector('#modal-cancel').click()")
            await pg.wait_for_timeout(150)

        # 2. 归档项目独立堆叠区
        sec = await pg.evaluate("""() => {
          const hs=[...document.querySelectorAll('.vsec')].filter(s=>{
            const cards=[...s.querySelectorAll('.pcard')];
            return cards.length && cards.every(c=>[...c.querySelectorAll('.acts sl-button')].every(b=>b.textContent.trim()==='删除'));
          });
          if(!hs.length) return null;
          const cards=[...hs[0].querySelectorAll('.pcard')];
          return {n: cards.length,
                  acts: cards.map(c=>[...c.querySelectorAll('.acts sl-button')].map(b=>b.textContent.trim()))};
        }""")
        if sec:
            only_del = all(a == ["删除"] for a in sec["acts"])
            check("归档区卡片只有「删除」", only_del, sec["acts"])
        else:
            print("  SKIP 归档区（当前没有已归档项目）")

        # 3. 已归档项目详情只读
        if sec:
            # data-go 存的是本页动作索引（ACTS 键），不是项目 id；直接点卡片最贴近真实操作
            picked = await pg.evaluate("""() => {
              const hs=[...document.querySelectorAll('.vsec')].filter(s=>{
                const cards=[...s.querySelectorAll('.pcard')];
                return cards.length && cards.every(c=>[...c.querySelectorAll('.acts sl-button')].every(b=>b.textContent.trim()==='删除'));
              });
              const card=hs[0] && hs[0].querySelector('.pcard');
              if (!card) return false; card.click(); return true; }""")
            if picked:
                await pg.wait_for_timeout(1200)
                await settle_view(pg)
                for _ in range(12):
                    loaded = await pg.evaluate("() => !document.querySelector('#view-body .vsec') && (document.querySelector('#view-body .view-head')||{}).innerText.trim().length > 0")
                    if loaded:
                        break
                    await pg.wait_for_timeout(800)
                info = await pg.evaluate("""() => ({url: location.search, body: document.querySelector('#view-body').innerText.slice(0,80), badge: /已归档·只读/.test(document.querySelector('#view-body').innerText),
                  rename: (()=>{const b=[...document.querySelectorAll('#view-body .view-head sl-button')].find(x=>/重命名/.test(x.textContent)); return b?b.disabled:null;})(),
                  create: (()=>{const b=[...document.querySelectorAll('#view-body .view-head sl-button')].find(x=>/新建工单/.test(x.textContent)); return b?b.disabled:null;})()})""")
                check("归档项目详情带只读徽章", info["badge"], info)
                check("归档项目：重命名 disabled", info["rename"] is True, info["rename"])
                check("归档项目：新建工单 disabled", info["create"] is True, info["create"])

        # 4/5/7. 已结单工单会话
        tid = None
        await open_view(pg, "view=projects")
        tid = await pg.evaluate("""async () => {
          const r = await run('ticket-list', {});
          const d = r.result && r.result.result ? r.result.result : (r.result || {});
          const items = d.items || (r.items || []) || [];
          const t = items.find(x => x.status === 'closed') || items[0];
          return t ? {id: t.id, project: t.project, closed: t.status === 'closed'} : null;
        }""")
        if tid:
            await open_view(pg, "view=ticket&ticket=%s&project=%s" % (tid["id"], tid["project"]))
            im = await pg.evaluate("""() => {
              const chat = document.querySelector('.chat');
              const comp = document.querySelector('.composer');
              const box = chat ? chat.getBoundingClientRect() : null;
              return {
                presentation: document.body.dataset.presentation || '',
                head: document.querySelectorAll('#view-body .view-head').length,
                has1970: /1970/.test(document.querySelector('#view-body').innerText),
                chatRatio: box ? box.height / innerHeight : 0,
                composerVisible: !!(comp && comp.getBoundingClientRect().bottom <= innerHeight + 1)
              };
            }""")
            check("工单页走 IM 版式（无后台页头）", im["presentation"] == "im" and im["head"] == 0, im)
            check("IM 会话里没有 1970 假日期", not im["has1970"], im)
            check("聊天区占视口主要高度", im["chatRatio"] >= 0.55, im)
            check("输入区在首屏可见", im["composerVisible"], im)
            # 从 IM 会话返回上一级：版式标记必须随页面清掉，不能把项目页也当成聊天页
            await pg.click(".chat-back")
            try:
                await pg.wait_for_function(
                    "() => document.querySelectorAll('#view-body .view-head').length === 1",
                    timeout=5000)
            except Exception:
                pass
            await settle_view(pg)
            back = await pg.evaluate("""() => ({p: document.body.dataset.presentation || '',
              head: document.querySelectorAll('#view-body .view-head').length})""")
            check("IM 会话返回后恢复普通页头", back["p"] == "" and back["head"] == 1, back)
            if tid.get("closed"):
                composer = await pg.evaluate("""() => [...document.querySelectorAll('.composer-actions [data-ctl]')]
                  .map((e) => ({ctl: e.dataset.ctl, off: e.disabled, st: e.dataset.ctlState}))""")
                check("结单后 composer 三个控件一起灰", len(composer) == 3 and all(x["off"] for x in composer), composer)
                closeBtn = await pg.evaluate("""() => {
                  const b = [...document.querySelectorAll('.chat-head-actions [data-ctl]')]
                    .find((x) => /结单/.test(x.textContent || ""));
                  return b ? {ctl: b.dataset.ctl, off: b.disabled, st: b.dataset.ctlState} : null;
                }""")
                check("chat 头部结单项置灰", bool(closeBtn) and closeBtn["off"] is True, closeBtn)
            else:
                print("  SKIP 结单禁用（当前工单未结单，IM 版式已用开放工单验证）")
            # 5. 时间口径：气泡内 HH:MM（悬停 title 带完整年月日）；纯工具组退回组尾 .msg-ts
            tss = await pg.evaluate("""() => [...document.querySelectorAll('.msg-time,.msg-ts')]
              .map(e => ({t: e.textContent, title: e.getAttribute('title') || ''}))""")
            if tss:
                def _ok(x):
                    if not re.search(r"\d{1,2}:\d{2}", x.get("t") or ""):
                        return False
                    if x.get("title"):
                        return bool(re.search(r"\d{4}", x["title"]))
                    return True
                check("消息时间带年月日", all(_ok(x) for x in tss), [x["t"] for x in tss[:3]])
            else:
                print("  SKIP 消息时间（该工单消息没有时间戳）")
            # 7. 展开原文后重渲染仍展开
            opened = await pg.evaluate("""() => {
              const d = document.querySelector('.raw-box'); if (!d) return null;
              d.open = true; d.dispatchEvent(new Event('toggle'));
              return d.dataset.fold || '';
            }""")
            if opened:
                await pg.evaluate("async () => { await render({keepBanner:true}); }")
                await pg.wait_for_timeout(600)
                still = await pg.evaluate("""() => { const d=document.querySelector('.raw-box');
                  return !!(d && d.open); }""")
                check("原文展开态重渲染后保持", still)
                # 7b. 刷新页面（不是重渲染）后，折叠态必须还在——这条专堵"刷新自动收回去"
                await pg.reload(wait_until="load")
                await pg.wait_for_timeout(1500)
                after = await pg.evaluate("""(k) => { const d = document.querySelector('details[data-fold="' + k + '"]');
                  return d ? d.open : null; }""", opened)
                if after is None:
                    print("  SKIP 刷新保持（刷新后找不到同一折叠块）")
                else:
                    check("刷新后折叠态保持", after is True)
            else:
                print("  SKIP 折叠持久化（该工单没有原文块）")
        else:
            print("  SKIP 结单会话（当前没有已结单工单）")

        # 6. DAG
        await open_view(pg, "view=position&position=architect")
        dag = await pg.evaluate("""() => {
          const w = document.querySelector('.graph-wrap');
          if (!w) return {n: 0, e: 0, b: 0};
          return {n: Number(w.dataset.graphNodes || 0),
                  e: Number(w.dataset.graphEdges || 0),
                  b: Number(w.dataset.graphBack || 0)};
        }""")
        check("岗位流程渲染成 DAG", dag["n"] > 0 and dag["e"] > 0, dag)
        check("DAG 有回边（不是纯顺序）", dag["b"] > 0, dag)
        if dag["n"]:
            # 初始比例是按容器自适应算出来的，不保证正好 100%；只看“点一下确实变了”。
            before = (await pg.evaluate("() => document.querySelector('.dag-pct').textContent")).strip()
            await pg.click('.flow-card .graph-zoom sl-button[data-dag="in"]')
            pct = (await pg.evaluate("() => document.querySelector('.dag-pct').textContent")).strip()
            check("DAG 缩放生效", pct != before, {"before": before, "after": pct})

        # 7. 知识树叶子必须能点进正文：知识节点只有 path/layer，没有 doc 镜像字段
        await open_view(pg, "view=knowledge")
        doc = await pg.evaluate("""() => {
          document.querySelectorAll('details').forEach((d) => { d.open = true; });
          const leaves = [...document.querySelectorAll('.tree-doc')];
          return {total: leaves.length,
                  clickable: leaves.filter((e) => e.dataset.clk === 'tree_doc' && e.dataset.go).length};
        }""")
        check("知识文档叶子可点", doc["clickable"] > 0 and doc["clickable"] <= doc["total"], doc)
        if doc["clickable"]:
            await pg.locator('.tree-doc[data-clk="tree_doc"]').first.click()
            await pg.wait_for_timeout(900)
            body = await pg.locator("#view-body").inner_text()
            check("点开知识文档看到正文", "knowledge-doc" in pg.url or "/repo-context" in pg.url, pg.url)
            check("知识正文非空", len(body.strip()) > 80, len(body))

        check("页面无 JS 异常", not errors, errors[:4])
        await b.close()
    if FAILS:
        print("\nUI 回归未通过：%d 项" % len(FAILS))
        return 1
    print("\nUI 回归全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
