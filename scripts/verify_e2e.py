"""浏览器业务 E2E：真页面 → 真后端 → 真浏览器。

覆盖两条完整业务闭环，不是截图冒烟：
  project：新建项目 → 改名 → 归档 → 删除；
  ticket ：新建项目 → 新建工单 → 发消息 → PM 回复 → 结单 → 项目归档 → 删除；
  business：20 个真实业务操作，岗位/工具开关、建单、消息、备注、结单、定时器；
  business-extra：项目根保存/恢复、技能新建→禁用→启用→卸载、运维扫描→导出、
                  云端/节点配置者会话发消息；
  views  ：20 个页面级用例，15 个业务视图 + 项目详情 + 工单群聊 + 两页缺参兜底 + 移动端不横溢。

每一步都点真实 DOM、走真实 RPC；列表出现/状态迁移/只读回收都要看到，
失败直接非零退出。所有夹具在 finally 清理，不往用户数据里留垃圾。
"""
from __future__ import annotations
import argparse, asyncio, os, sys, time
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8787"
# 浏览器可执行文件：CHROME 环境变量优先（CI/容器里指到装好的 chromium），
# 没给就交给 playwright 自带浏览器。写死 /usr/local/bin/chromium 只在
# Linux 镜像里成立，Windows 上必然报 executable doesn't exist。
_CHROME = os.environ.get("CHROME", "").strip()
CHROME = _CHROME or None


async def new_page(b):
    c = await b.new_context(viewport={"width": 1100, "height": 1000}, ignore_https_errors=True)
    token = os.environ.get("HIVE_TOKEN", "")
    if token:
        await c.add_cookies([{"name": "hive_token", "value": token,
                              "domain": "127.0.0.1", "path": "/"}])
    return c, await c.new_page()


async def open_projects(pg):
    await pg.goto(BASE + "/manage.html?view=projects", wait_until="load", timeout=60000)
    await pg.wait_for_selector("#view-body .view-head", timeout=30000)
    await pg.wait_for_timeout(800)
    # 项目卡是"堆叠牌"：只有最上面那张可见，其余 data-front=0 的牌被 CSS 隐藏，
    # 隐藏节点的 innerText 是空串，按名字找卡会永远找不到。先点「铺开 N 张」
    # 让整叠进网格，卡才都在 DOM 里可读可点。
    await pg.evaluate("""() => {
      document.querySelectorAll('#view-body .deck .deck-more').forEach(b => b.click());
    }""")
    await pg.wait_for_timeout(400)


async def card_exists(pg, name):
    # textContent 不受 visibility 影响：堆叠态下未展开的牌也读得到名字。
    return await pg.evaluate(
        "n => [...document.querySelectorAll('#view-body .pcard')].some(c => c.textContent.includes(n))",
        name)


async def wait_card(pg, name, timeout=30000):
    try:
        await pg.wait_for_function(
            "n => [...document.querySelectorAll('#view-body .pcard')].some(c => c.textContent.includes(n))",
            arg=name, timeout=timeout)
    except Exception:
        seen = await pg.evaluate(
            "() => [...document.querySelectorAll('#view-body .pcard')].map(c => c.textContent.split('\\n')[0])")
        body = await pg.evaluate("() => (document.querySelector('#view-body')||{}).innerText||''")
        raise AssertionError("项目卡未出现: %s；当前卡=%r；正文前 200=%r"
                             % (name, seen, body[:200]))


async def _deck_front(pg, name):
    """把指定项目卡翻到最前：堆叠态只有 front 牌可见可点，背后的牌点了没反应。"""
    ok = await pg.evaluate("""name => {
      const stage=[...document.querySelectorAll('#view-body .deck-stage')]
        .find(s => [...s.querySelectorAll('.pcard')].some(c => c.textContent.includes(name)));
      if(!stage) return false;
      const deck=stage.closest('.deck');
      const cards=[...stage.querySelectorAll('.pcard')];
      const idx=cards.findIndex(c => c.textContent.includes(name));
      if(idx < 0) return false;
      if(deck && deck.dataset.open !== '1'){ deck.dataset.pos = String(idx);
        if (typeof deckLayout === 'function') deckLayout(deck); }
      return true;
    }""", name)
    return ok


async def click_card_action(pg, name, label):
    await _deck_front(pg, name)
    return await pg.evaluate("""([name,label]) => {
      const c=[...document.querySelectorAll('#view-body .pcard')].find(x=>x.textContent.includes(name));
      if(!c) return false;
      const b=[...c.querySelectorAll('.acts sl-button')].find(x=>x.textContent.trim()===label);
      if(!b || b.disabled) return false;
      b.click(); return true;
    }""", [name, label])


async def create_project(pg, name):
    await open_projects(pg)
    await pg.locator("#view-body .view-head sl-button", has_text="新建项目").first.click()
    await pg.wait_for_function("""() => {
      const d=document.querySelector('#modal');
      return !!(d && d.open && d.label === '新建项目'
                && document.querySelectorAll('#modal-form [name]').length >= 1);
    }""", timeout=20000)
    state = await pg.evaluate("""() => {
      const d=document.querySelector('#modal');
      return {open:!!(d&&d.open), label:(d&&d.label)||'',
              fields:document.querySelectorAll('#modal-form [name]').length};
    }""")
    if not (state["open"] and state["label"] == "新建项目" and state["fields"] >= 1):
        raise AssertionError("新建项目弹窗未打开: %s" % state)
    await pg.evaluate("""name => {
      const el=document.querySelector('#modal-form [name=name]');
      el.value=name; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('sl-input', {bubbles:true}));
      document.querySelector('#modal-ok').click();
    }""", name)
    await pg.wait_for_timeout(1200)
    diag = await pg.evaluate("""() => {
      const d=document.querySelector('#modal');
      const el=document.querySelector('#modal-form [name=name]');
      return {open:!!(d&&d.open), ok_disabled:(document.querySelector('#modal-ok')||{}).disabled,
              value:(el&&el.value)||'', toast:((document.querySelector('#toast')||{}).innerText||'').slice(0,120)};
    }""")
    if diag["value"] != name or diag["open"]:
        raise AssertionError("新建项目未提交: %s（name=%s）" % (diag, name))
    await wait_card(pg, name)
    return name


async def rename_project(pg, old, new):
    await open_projects(pg)
    clicked = await click_card_action(pg, old, "改名")
    if not clicked:
        raise AssertionError("项目卡没有可用的「改名」: %s" % old)
    await pg.wait_for_function(
        "() => { const d=document.querySelector('#modal'); return !!(d&&d.open&&d.label==='重命名项目'); }",
        timeout=20000)
    await pg.evaluate("""name => {
      const el=document.querySelector('#modal-form [name=name]');
      el.value=name; el.dispatchEvent(new Event('input',{bubbles:true})); el.dispatchEvent(new Event('sl-input', {bubbles:true}));
      document.querySelector('#modal-ok').click();
    }""", new)
    # 改名的 then 是进入项目详情，不是回列表：按详情标题核对，别拿列表当判据
    try:
        await pg.wait_for_function("""n => {
          const h=document.querySelector('#view-body .view-head h2');
          return !!(h && h.textContent.trim()===n);
        }""", arg=new, timeout=25000)
    except Exception:
        raise AssertionError("改名后详情标题未更新: %s" % new)
    return new


async def archive_project(pg, name):
    await open_projects(pg)
    clicked = await click_card_action(pg, name, "归档")
    if not clicked:
        raise AssertionError("项目卡没有可用的「归档」: %s" % name)
    try:
        await pg.wait_for_function("""n => {
          const c=[...document.querySelectorAll('#view-body .pcard')].find(x=>x.innerText.includes(n));
          return !!(c && /已归档/.test(c.innerText) && !/改名/.test(c.innerText));
        }""", arg=name, timeout=25000)
    except Exception:
        raise AssertionError("归档后项目卡未进入只读区: %s" % name)
    return True


async def delete_project_ui(pg, name):
    await open_projects(pg)
    clicked = await click_card_action(pg, name, "删除")
    if not clicked:
        raise AssertionError("项目卡没有可用的「删除」: %s" % name)
    try:
        await pg.wait_for_function(
            "n => ![...document.querySelectorAll('#view-body .pcard')].some(c => c.textContent.includes(n))",
            arg=name, timeout=25000)
    except Exception:
        raise AssertionError("删除后项目卡仍在列表中: %s" % name)
    return True


async def open_project(pg, name):
    clicked = await pg.evaluate("""name => {
      const c=[...document.querySelectorAll('#view-body .pcard')].find(x=>x.textContent.includes(name));
      if(!c) return false; c.click(); return true;
    }""", name)
    if not clicked:
        raise AssertionError("项目卡未找到: %s" % name)
    await pg.wait_for_selector("#view-body .view-head", timeout=20000)
    # 点卡片只改地址，详情数据还要异步取一轮；等标题真正换成项目名，别拿列表页的头当详情。
    await pg.wait_for_function(
        "n => { const h=document.querySelector('#view-body .view-head h2');"
        " return !!(h && h.textContent.trim()===n); }", arg=name, timeout=20000)
    await pg.wait_for_function(
        "() => [...document.querySelectorAll('#view-body .view-head sl-button')]"
        ".some(b => /新建工单/.test(b.textContent || ''))", timeout=20000)


async def create_ticket(pg, title, goal):
    # 页面刚 reload/切换视图时按钮可能被整页替换掉：按「按钮在且可用 → 点 → 弹窗真开」重试，
    # 单次 locator.click 会把这种时序抖动直接判成功能失败。
    opened = False
    # 视图头可能因项目数据重绘而换节点；先等 ui 状态机回 idle，再点一次真实按钮。
    # 旧实现每次没看到弹窗就重点，慢机上会把刚打开的弹窗又点乱。
    await click_head_action(pg, "新建工单")
    await wait_modal(pg, "新建工单")
    state = await pg.evaluate("""() => {
      const d=document.querySelector('#modal');
      return {open:!!(d&&d.open), label:(d&&d.label)||''};
    }""")
    if not state["open"] or state["label"] != "新建工单":
        raise AssertionError("新建工单弹窗未打开: %s" % state)
    await pg.evaluate("""p => {
      const t=document.querySelector('#modal-form [name=title]'); t.value=p.title;
      t.dispatchEvent(new Event('input',{bubbles:true})); t.dispatchEvent(new Event('sl-input', {bubbles:true}));
      const g=document.querySelector('#modal-form [name=goal]'); g.value=p.goal;
      g.dispatchEvent(new Event('input',{bubbles:true})); g.dispatchEvent(new Event('sl-input', {bubbles:true}));
      document.querySelector('#modal-ok').click();
    }""", {"title": title, "goal": goal})
    try:
        await pg.wait_for_selector("#view-body .composer textarea", timeout=30000)
    except Exception:
        dbg = await pg.evaluate("""() => ({
          url:location.href,
          modal:{open:!!(document.querySelector('#modal')||{}).open,
                 label:(document.querySelector('#modal')||{}).label||''},
          banner:(document.getElementById('banner')||{}).innerText||'',
          body:((document.querySelector('#view-body')||{}).innerText||'').slice(0,200)
        })""")
        raise AssertionError("新建工单提交后未进入群聊: %s" % dbg)
    return await pg.evaluate("() => new URLSearchParams(location.search).get('ticket')")


async def send_and_wait(pg, tid, text):
    before = await pg.evaluate("""async id => {
      const r=await run('ticket-thread',{id});
      const msgs=r.thread.messages||[];
      const sec=v=>{if(v==null||v==="")return 0;if(typeof v==="number")return v;const ms=Date.parse(v);return isNaN(ms)?0:ms/1000;};
      return {n:msgs.length, max_at:Math.max(0,...msgs.map(m=>sec(m.at)))};
    }""", tid)
    before_n = before["n"]
    before_max = before["max_at"]
    # 上一动作的 execute 会一直忙到 render 收尾；忙态下点击机门禁会吞掉这一下。
    # 先等界面真正 idle，再输入/点击，避免把“点击被吞”误判成“消息没落线程”。
    await pg.wait_for_function(
        "() => !window.uiSnapshot || window.uiSnapshot().state === 'idle'",
        timeout=30000)
    # 新建工单会立即拉起 PM 首轮。首轮还在排队/写盘时插人声，会和会话落盘抢同一份记录；
    # 先等这轮收口成 idle，再发真人消息——测的是“发得进、看得见”，不是并发写盘。
    for _ in range(60):
        st = await pg.evaluate("""async id => {
          const r=await run('ticket-thread',{id});
          return r.thread.status || '';
        }""", tid)
        if st == "idle":
            break
        await pg.wait_for_timeout(1000)
    async def click_send():
        return await pg.evaluate("""text => {
          const ta=document.querySelector('#view-body .composer textarea');
          const b=[...document.querySelectorAll('.composer-actions sl-button')]
            .find(x=>x.textContent.includes('发送'));
          if (!ta || !b || b.disabled) return false;
          ta.value=text; ta.dispatchEvent(new Event('input', {bubbles:true}));
          b.click();
          return true;
        }""", text)

    async def ui_probe():
        return await pg.evaluate("""() => {
          const b=[...document.querySelectorAll('.composer-actions sl-button')]
            .find(x=>x.textContent.includes('发送'));
          const ta=document.querySelector('#view-body .composer textarea');
          const bn=document.getElementById('banner');
          return {state:(window.uiSnapshot?window.uiSnapshot().state:'none'),
                  lastBad:(window.uiSnapshot?window.uiSnapshot().lastBad:''),
                  disabled:!!(b&&b.disabled), btn:!!b,
                  text:ta?ta.value:'', banner:bn?(bn.textContent||''):''};
        }""")
    clicked = await click_send()
    attempts = 1 if clicked else 0
    last = {}
    for i in range(120):
        await pg.wait_for_timeout(1000)
        last = await pg.evaluate("""async ([id,text]) => {
          const r=await run('ticket-thread',{id});
          const msgs=r.thread.messages||[];
          const hit=[...msgs].reverse().find(m=>m.kind==='human' && (m.content||'')===text);
          return {n:msgs.length, status:r.thread.status,
                  roles:(r.members||[]).length,
                  human_at:hit ? (typeof hit.at==="number"?hit.at:(Date.parse(hit.at)||0)/1000) : 0,
                  now:Date.now()/1000,
                  answered:msgs.some(m=>m.role==='assistant' && (m.content||'').trim())};
        }""", [tid, text])
        # 只认“真人这条消息已落盘且线程回 idle”；不能因为后台轮次先追加了别的消息就提前判定，
        # 否则会把 race 当成“消息没落线程”。超时仍未落盘才算失败。
        # 忙态门禁会把一次点击吞掉：等界面回到 idle 后像真人一样补点一次，
        # 最多补两次；动作一旦被接住，界面会一直忙到落盘，不会重复发。
        if (not last.get("human_at") and attempts < 3 and i >= 2
                and await pg.evaluate("() => !window.uiSnapshot || window.uiSnapshot().state === 'idle'")):
            clicked = await click_send()
            attempts += 1 if clicked else 0
            last["attempts"] = attempts
        if (last.get("human_at") and last.get("n", 0) > before_n
                and last.get("status") == "idle" and last.get("answered")):
            # 最基础的一条：人发的消息必须带真实发生时刻，且不能排到上一轮回复之前。
            # 旧实现不写 at，线程按会话创建时刻补，消息会跑到最前面，页面底部就像“被吞”。
            # ISO 对外只到秒：同秒内先后顺序无法区分，这里只拦「倒退回上一轮之前」。
            if float(last["human_at"]) < float(before_max):
                raise AssertionError(
                    "人发消息时间戳没有前进（会排到会话开头）: at=%s, before_max=%s"
                    % (last["human_at"], before_max))
            if abs(float(last["now"]) - float(last["human_at"])) > 120:
                raise AssertionError(
                    "人发消息时间戳不是发送时刻（疑似会话起始时间兜底）: at=%s, now=%s"
                    % (last["human_at"], last["now"]))
            # 不只看接口：右侧用户气泡必须真的进 DOM，不能“后端有、页面没渲染”。
            needle = text.strip()[:18]
            try:
                await pg.wait_for_function("""n => [...document.querySelectorAll('#view-body .msg.right')]
                  .some(m => (m.innerText || '').includes(n))""", arg=needle, timeout=25000)
            except Exception:
                raise AssertionError("发消息成功但右侧用户气泡没有渲染: %r" % needle)
            return before_n, last
    probe = await ui_probe()
    try:
        await pg.screenshot(path="/tmp/e2e-send-failure.png", full_page=False)
    except Exception:
        pass
    raise AssertionError("人发消息没有落到线程里: %s ui=%s attempts=%s"
                         % (last, probe, attempts))


async def assert_pm_surface(pg):
    """工单群聊必须让人一眼看懂 PM 在哪个阶段、下一步做什么，且气泡里没有协议报文。

    再加一张真实渲染的问题卡：选项可点、自由输入可填、提交能把结构化答复写回线程。
    这里不是接口断言，全部读页面 DOM，避免“后端有、前端看不见”。
    """
    await pg.wait_for_selector("#view-body .role-board", timeout=25000)
    vis = await pg.evaluate(r"""() => {
      const b=document.querySelector('#view-body .role-board');
      const p=document.querySelector('#view-body .pm-live');
      const r=b&&b.getBoundingClientRect(), pr=p&&p.getBoundingClientRect();
      return {board:r?r.width:0, live:pr?pr.width:0, text:(p&&p.innerText)||''
              , raw:[...document.querySelectorAll('#view-body .msg .bubble-body')]
                  .filter(x=>/^\s*\{\s*"reply"/.test((x.innerText||'').trim())).length};
    }""")
    if vis["board"] <= 0 or vis["live"] <= 0:
        raise AssertionError("PM 状态板没有真实占位: %s" % vis)
    if "PM" not in vis["text"] or not any(k in vis["text"] for k in ("下一步", "等你回复", "处理中", "空闲")):
        raise AssertionError("PM 状态板没有阶段/下一步: %s" % vis)
    if vis["raw"]:
        raise AssertionError("助手气泡仍在显示收口 JSON 原文: %s 条" % vis["raw"])
    # 手机宽度下也必须可见：旧样式在手机上把整条状态板 display:none，正是这次要修的坑。
    await pg.set_viewport_size({"width": 390, "height": 844})
    await pg.wait_for_timeout(300)
    mob = await pg.evaluate("""() => {
      const b=document.querySelector('#view-body .role-board');
      const p=document.querySelector('#view-body .pm-live');
      const r=b&&b.getBoundingClientRect(), pr=p&&p.getBoundingClientRect();
      return {board:r?r.height:0, live:pr?pr.height:0, disp:b?getComputedStyle(b).display:''};
    }""")
    if mob["board"] <= 0 or mob["live"] <= 0 or mob["disp"] == "none":
        raise AssertionError("手机宽度下 PM 状态板仍不可见: %s" % mob)
    await pg.set_viewport_size({"width": 1100, "height": 1000})


async def submit_clarify_card(pg, tid):
    """注入一张真实结构的问题卡，点选项+填自由文本+点提交，验证答案作为 human 消息落盘。"""
    card_qid = await pg.evaluate("""qid => {
      const card=questionCardHtml([
        {id:'q1',text:'交付物类型？',options:[{label:'只出代码',value:'code'},{label:'只出文档',value:'doc'}],multi:false,other:true},
        {id:'q2',text:'补充路径',options:[],multi:false,other:true}
      ], {at: qid});
      const host=document.querySelector('#view-body');
      const box=document.createElement('div');
      box.id='e2e-qhost'; box.style.cssText='position:fixed;left:10px;bottom:120px;z-index:99;width:360px;background:#fff';
      box.innerHTML=card; host.appendChild(box);
      const qcard=document.querySelector('#e2e-qhost .q-card');
      qcard.dataset.demand='ticket-message';   // 夹具显式给需求名：生产由视图规格下发
      return qcard.dataset.qid;
    }""", "e2e-" + str(int(time.time())))
    await pg.evaluate("""() => {
      const card=document.querySelector('#e2e-qhost .q-card');
      card.querySelector('.q-item[data-qi="0"] .q-opt').click();
      const box=card.querySelector('.q-item[data-qi="1"] .q-other');
      if (!box) throw new Error('问题卡缺少第二项自由输入');
      box.value='/opt/ai_new';
      box.dispatchEvent(new Event('input',{bubbles:true}));
      card.querySelector('.q-submit').click();
    }""")
    last = {}
    for _ in range(60):
        await pg.wait_for_timeout(1000)
        last = await pg.evaluate("""async ([id,qid]) => {
          const r=await run('ticket-thread',{id});
          const msgs=r.thread.messages||[];
          const hit=[...msgs].reverse().find(m=>m.kind==='human' && m.qid===qid);
          return {status:r.thread.status, hit:!!hit, answers:(hit&&hit.answers)||[],
                  content:(hit&&hit.content)||''};
        }""", [tid, card_qid])
        if last.get("status") == "idle" and last.get("hit"):
            if not last["answers"]:
                raise AssertionError("问题卡答复没有落结构化 answers: %s" % last)
            if "只出代码" not in last.get("content", ""):
                raise AssertionError("问题卡答复正文没有写人话选项标签: %s" % last.get("content"))
            return last
    raise AssertionError("问题卡提交后未在 60s 内落盘收口: %s" % last)


async def close_ticket(pg, tid):
    # 发送/回复后页面会 reload 一轮，控件与页面状态机都可能还没回到 idle；
    # 点击会被吞。这里按控件+页面状态重试，直到结单弹窗真的打开。
    opened = False
    for _ in range(4):
        try:
            await pg.wait_for_function("""() => {
              const b=[...document.querySelectorAll('.chat-head-actions sl-button')]
                .find(x=>/结单/.test(x.textContent || ''));
              const ui=window.uiSnapshot ? window.uiSnapshot() : {state:'idle'};
              return !!(b && !b.disabled && (b.dataset.ctlState || 'idle') === 'idle'
                        && (ui.state === 'idle' || ui.state === 'press'));
            }""", timeout=10000)
        except Exception:
            await pg.wait_for_timeout(500)
            continue
        clicked = await pg.evaluate("""() => {
          const b=[...document.querySelectorAll('.chat-head-actions sl-button')]
            .find(x=>/结单/.test(x.textContent || ''));
          if(!b || b.disabled) return false; b.click(); return true;
        }""")
        if not clicked:
            await pg.wait_for_timeout(500)
            continue
        for _ in range(12):
            await pg.wait_for_timeout(300)
            if await pg.evaluate("""() => {
              const d=document.querySelector('#modal');
              return !!(d && d.open && d.label === '结单');
            }"""):
                opened = True
                break
        if opened:
            break
        await pg.wait_for_timeout(500)
    if not opened:
        raise AssertionError("结单弹窗未打开（按钮/页面状态机未就绪）")
    await pg.evaluate("""() => {
      const s=document.querySelector('#modal-form [name=summary]');
      s.value='E2E 验收：建单、发消息、PM 回复、状态回 idle 全部通过。';
      s.dispatchEvent(new Event('input',{bubbles:true})); s.dispatchEvent(new Event('sl-input', {bubbles:true}));
      const v=document.querySelector('#modal-form [name=verdict]');
      if(v){ v.value='accepted'; v.dispatchEvent(new Event('sl-change', {bubbles:true})); }
      document.querySelector('#modal-ok').click();
    }""")
    last = {}
    for _ in range(60):
        await pg.wait_for_timeout(1000)
        last = await pg.evaluate("""async id => {
          const r=await run('ticket-thread',{id});
          return {session:r.thread.status, status:(r.ticket||{}).status,
                  locked:r.locked, lock:r.lock_reason||''};
        }""", tid)
        if last.get("status") == "closed" and last.get("locked") is True:
            break
    else:
        raise AssertionError("结单后状态未迁移为 closed: %s" % last)
    # 后端已 closed 后前端还要走一次 reload（then.reload），给它最多 10s 落地
    ui = {}
    for _ in range(20):
        await pg.wait_for_timeout(500)
        ui = await pg.evaluate("""() => ({
          badge:/已结单|closed/.test(document.querySelector('#view-body').innerText),
          controls:[...document.querySelectorAll('.composer-actions [data-ctl], .chat-head-actions [data-ctl]')]
            .filter(x=>/结单|发送|追加备注|语音/.test(x.textContent||''))
            .map(x=>({text:(x.textContent||'').trim(), disabled:!!x.disabled}))
        })""")
        if ui.get("badge") and ui.get("controls") and all(x["disabled"] for x in ui["controls"]):
            return last, ui
    raise AssertionError("结单后界面未进入只读: %s" % ui)


async def cleanup(pg, name):
    try:
        await pg.evaluate("""async name => {
          const r=await run('project-tree',{});
          const items=(r.items||[]).concat(r.archived||[]);
          const n=items.find(x=>((x.project||{}).name)===name);
          if(!n) return false;
          await run('projects-delete',{id:n.project.id,purge:true});
          return true;
        }""", name)
    except Exception:
        pass


async def scenario_project(pg):
    name = "e2e-project-%d" % int(time.time())
    renamed = None
    try:
        await create_project(pg, name)
        renamed = "e2e-renamed-%d" % int(time.time())
        await rename_project(pg, name, renamed)
        await archive_project(pg, renamed)
        await delete_project_ui(pg, renamed)
        return {"name": renamed, "created": True, "renamed": True,
                "archived": True, "deleted": True}
    finally:
        await cleanup(pg, name)
        if renamed:
            await cleanup(pg, renamed)


async def scenario_ticket(pg):
    name = "e2e-ticket-%d" % int(time.time())
    try:
        await create_project(pg, name)
        await open_project(pg, name)
        tid = await create_ticket(pg, "E2E 工单", "验证建单→发消息→岗位接收→模型回复→结单闭环")
        if not tid:
            raise AssertionError("建单后地址里没有 ticket 参数")
        before, after = await send_and_wait(pg, tid, "请给出这次工单的三步执行计划")
        if after["roles"] < 1:
            raise AssertionError("发消息后没有 PM 会话成员: %s" % after)
        await assert_pm_surface(pg)
        clarify = await submit_clarify_card(pg, tid)
        closed, ui = await close_ticket(pg, tid)
        await archive_project(pg, name)
        await delete_project_ui(pg, name)
        return {"name": name, "ticket": tid, "before": before, "after": after,
                "clarify": clarify, "closed": closed, "ui": ui}
    finally:
        await cleanup(pg, name)


async def scenario_ticket_multi(pg):
    """同一工单连续两轮追问：每轮都要重新回到 idle 并产生新回复。"""
    name = "e2e-multi-%d" % int(time.time())
    try:
        await create_project(pg, name)
        await open_project(pg, name)
        tid = await create_ticket(pg, "E2E 多轮工单",
                                  "验证同一工单连续两轮追问都能收口，不串轮、不丢消息")
        if not tid:
            raise AssertionError("建单后地址里没有 ticket 参数")
        b1, a1 = await send_and_wait(pg, tid, "第一轮：给出两条验收要点")
        b2, a2 = await send_and_wait(pg, tid, "第二轮：在上一轮基础上补一条风险")
        if not (a2["n"] > a1["n"] > b1):
            raise AssertionError("两轮消息数未单调增长: %s -> %s -> %s" % (b1, a1, a2))
        closed, ui = await close_ticket(pg, tid)
        await archive_project(pg, name)
        await delete_project_ui(pg, name)
        return {"name": name, "ticket": tid, "rounds": 2,
                "messages": [b1, a1["n"], b2, a2["n"]], "closed": closed, "ui": ui}
    finally:
        await cleanup(pg, name)


async def scenario_roles_dom(pg):
    """多岗位协作在真实 DOM 里：PM 发一轮 → 派发 developer → 群聊两路各自署名，不串名。

    前端没有「派发」按钮，角色由 PM 侧能力开出；这里通过页面自带的 run() 走真实
    RPC 派发，之后的渲染/成员卡/发言全部按 DOM 判定，盯的是「多会话能不能正确
    显示成一条带署名的群聊」，而不是接口有没有返回。
    """
    name = "e2e-roles-%d" % int(time.time())
    try:
        await create_project(pg, name)
        await open_project(pg, name)
        tid = await create_ticket(pg, "多岗位浏览器协作",
                                  "验证 PM 与开发两路消息在群聊里各自署名渲染")
        if not tid:
            raise AssertionError("建单后地址里没有 ticket 参数")
        mark_pm = "PM标记-%d" % time.time_ns()
        _, pm_last = await send_and_wait(pg, tid, mark_pm)

        spawned = await pg.evaluate("""async id => await run('ticket-role-spawn',
          {id, role: 'developer', task: '产出 docs/handoff/dev.md 并报验收点'})""", tid)
        # 回执是结论形状（含 session 十键），不是 roles 数组
        dev_sid = spawned.get("session") or ""
        if not dev_sid:
            raise AssertionError("派发 developer 没有回会话标识: %s" % spawned)
        if dev_sid == pm_last.get("session"):
            raise AssertionError("角色会话未独立开出: %s" % spawned)

        # 重新进页面：成员条与群聊要按新角色重渲染，不能只信旧快照
        await pg.reload(wait_until="load")
        await pg.wait_for_selector("#view-body .composer textarea", timeout=30000)
        # 成员条依赖 ticket-thread 的 role_threads，会话首轮落盘是异步的：
        # 刚 spawn 完就断言会把"还没写盘"判成"没渲染"，这里按最长 30s 等它成形。
        members = []
        for _ in range(15):
            members = await pg.evaluate("""() => (window.RENDER_MEMBERS || []).map(m => ({
              role: m.role || '', display: m.display || m.role || '',
              session: m.session || '', status: m.status || ''}))""")
            if len({m["session"] for m in members}) >= 2:
                break
            await pg.wait_for_timeout(2000)
        sids = {m["session"] for m in members}
        if len(sids) < 2 or dev_sid not in sids:
            raw = await pg.evaluate("""async id => await run('ticket-thread', {id})""", tid)
            raise AssertionError("成员条没有渲染出两路会话: %s；接口 members=%r"
                                 % (members, (raw or {}).get("members")))

        mark_dev = "开发标记-%d" % time.time_ns()
        await pg.evaluate("""p => run('role-session-message', {id: p.sid, text: p.text})""",
                          {"sid": dev_sid, "text": mark_dev})
        # 角色那一路在后台跑：等它真跑完（status 回 idle 且有 assistant 轮次）再重进页面，
        # 否则只是「消息发出去了」，群聊自然还看不到。
        dev_state = {}
        for _ in range(80):
            await pg.wait_for_timeout(1000)
            dev_state = await pg.evaluate("""async id => {
              const s = await run('session-get', {id});
              const msgs = s.messages || [];
              return {status: s.status, n: msgs.length,
                      answered: msgs.some(m => m.role === 'assistant' &&
                        (m.content || '').trim())};
            }""", dev_sid)
            if dev_state.get("status") == "idle" and dev_state.get("answered"):
                break
        if not (dev_state.get("status") == "idle" and dev_state.get("answered")):
            raise AssertionError("开发会话 80s 内没有收口回复: %s" % dev_state)
        await pg.reload(wait_until="load")
        await pg.wait_for_selector("#view-body .composer textarea", timeout=30000)
        # 群聊里用户消息本来就不署名，能证明「两路都渲染」的是 assistant 气泡的署名：
        # 等 developer 那一侧真长出带署名的气泡，而不是拿 human 原文当判据（会被压缩吃掉）。
        try:
            await pg.wait_for_function("""() => [...document.querySelectorAll('#view-body .msg')]
              .some(m => ((m.querySelector('.msg-name') || {}).textContent || '') === 'developer')""",
                                       timeout=40000)
        except Exception:
            raise AssertionError("群聊里没有出现 developer 署名的回复")

        bubbles = await pg.evaluate("""() => [...document.querySelectorAll('#view-body .msg')]
          .map(m => ({name: (m.querySelector('.msg-name') || {}).textContent || '',
                      text: m.innerText || ''}))""")
        pm_bubbles = [b for b in bubbles if b["name"] and b["name"] not in ("developer", "")]
        dev_bubbles = [b for b in bubbles if b["name"] == "developer"]
        if not pm_bubbles:
            raise AssertionError("群聊里没有 PM 署名气泡: %s" % bubbles)
        if not dev_bubbles:
            raise AssertionError("群聊里没有 developer 署名气泡: %s" % bubbles)
        if pm_bubbles[0]["name"] == dev_bubbles[0]["name"]:
            raise AssertionError("两路署名混成同一个名字")
        if any(mark_dev in b["text"] or mark_pm in b["text"] for b in dev_bubbles):
            raise AssertionError("人的消息串进了开发气泡（串扰）: %r" % dev_bubbles[0]["text"][:120])

        # 永久留档侧再核一次：工单 transcript 里必须有 role 会话的 assistant 轮次，
        # 会话被回收/压缩后仍能回看，这是「多岗位协作不丢账」的底线。
        thread_now = await pg.evaluate("""async id => await run('ticket-thread', {id})""", tid)
        role_msgs = [m for m in ((thread_now.get("thread") or {}).get("messages") or [])
                     if (m.get("session") or "") == dev_sid]
        if not any(m.get("role") == "assistant" for m in role_msgs):
            raise AssertionError("工单留档里没有开发会话的回复: %d 条" % len(role_msgs))

        # 成员卡是真实交互：点开 developer 那张，弹层里必须写着它的会话号
        idx = next(i for i, m in enumerate(members) if m["session"] == dev_sid)
        clicked = await pg.evaluate("""i => {
          const c = document.querySelector(`#view-body .members [data-clk="member_chip"][data-member="${i}"]`);
          if (!c) return false; c.click(); return true;
        }""", idx)
        if not clicked:
            raise AssertionError("developer 成员卡不存在，点不开")
        pop = await pg.evaluate("""() => { const p = document.querySelector('#popover');
          return {open: !!p && !p.hidden, text: (p && p.innerText) || ''}; }""")
        if not (pop["open"] and "developer" in pop["text"] and dev_sid in pop["text"]):
            raise AssertionError("成员卡没写出岗位与会话: %s" % pop)

        closed, _ = await close_ticket(pg, tid)
        await delete_project_ui(pg, name)
        pm_sid = next((m["session"] for m in members if m["session"] != dev_sid), "")
        return {"name": name, "ticket": tid, "pm": pm_sid,
                "developer": dev_sid, "members": len(members), "closed": closed}
    finally:
        await cleanup(pg, name)


async def scenario_archive_guard(pg):
    """归档后的项目：新建工单入口必须不可用，不能靠前端灰按钮后仍能点开弹窗。"""
    name = "e2e-arch-%d" % int(time.time())
    try:
        await create_project(pg, name)
        await archive_project(pg, name)
        clicked = await pg.evaluate("""name => {
          const c=[...document.querySelectorAll('#view-body .pcard')].find(x=>x.textContent.includes(name));
          if(!c) return false; c.click(); return true;
        }""", name)
        if not clicked:
            raise AssertionError("归档项目卡未找到: %s" % name)
        await pg.wait_for_timeout(3000)
        state = await pg.evaluate("""() => {
          const b=[...document.querySelectorAll('#view-body .view-head sl-button')]
            .find(x=>/新建工单/.test(x.textContent || ''));
          if(!b) return {exists:false, disabled:true};
          b.click();
          const d=document.querySelector('#modal');
          return {exists:true, disabled:!!b.disabled, opened:!!(d&&d.open)};
        }""" )
        if state.get("opened"):
            raise AssertionError("归档项目仍能打开新建工单弹窗: %s" % state)
        if state.get("exists") and not state.get("disabled"):
            raise AssertionError("归档项目的新建工单按钮未禁用: %s" % state)
        await delete_project_ui(pg, name)
        return {"name": name, "guard": True, "button": state}
    finally:
        await cleanup(pg, name)


async def scenario_ticket_rounds(pg):
    """同一工单在真实 DOM 里连发两轮：每轮都要收口、composer 回可用、消息单调增长。"""
    name = "e2e-rounds-%d" % int(time.time())
    try:
        await create_project(pg, name)
        await open_project(pg, name)
        tid = await create_ticket(pg, "E2E 两轮追问", "验证同单两轮追问在前端逐轮收口")
        if not tid:
            raise AssertionError("建单后地址里没有 ticket 参数")
        marks = []
        counts = []
        for i, text in enumerate(("第一轮：给出两条验收要点", "第二轮：在上一轮基础上补一条风险")):
            mark = "%s-%d" % (text[:4], int(time.time() * 1000))
            marks.append(mark)
            full = "%s（%s）" % (text, mark)
            before, after = await send_and_wait(pg, tid, full)
            if after["n"] <= before:
                raise AssertionError("第 %d 轮消息数没增长: %s -> %s" % (i + 1, before, after["n"]))
            counts.append(after["n"])
            composer = await pg.evaluate("""() => {
              const ta=document.querySelector('#view-body .composer textarea');
              const b=[...document.querySelectorAll('.composer-actions sl-button')]
                .find(x=>x.textContent.includes('发送'));
              return {ta:!!ta, empty:!!ta && !ta.value.trim(), send:!!b && !b.disabled};
            }""")
            if not (composer["ta"] and composer["empty"] and composer["send"]):
                raise AssertionError("第 %d 轮后 composer 未回到可用: %s" % (i + 1, composer))
        # 会话有压缩（compactp）会丢旧轮，别拿「原文永留」当断言：
        # 推进证据用轮次增长（上面已断言），这里只确认 transcript 至少含两轮 user + 两轮 assistant。
        thread = await pg.evaluate("""async id => (await run('ticket-thread',{id}))""", tid)
        msgs = (thread.get("thread") or {}).get("messages") or []
        users = [m for m in msgs if m.get("role") == "user"]
        bots = [m for m in msgs if m.get("role") == "assistant"]
        if len(users) < 2 or len(bots) < 2:
            raise AssertionError("transcript 轮次不足: user %d / assistant %d"
                                 % (len(users), len(bots)))
        closed, ui = await close_ticket(pg, tid)
        await archive_project(pg, name)
        await delete_project_ui(pg, name)
        return {"name": name, "ticket": tid, "rounds": 2,
                "messages": counts, "readonly": True, "ui": ui}
    finally:
        await cleanup(pg, name)


async def scenario_timer_ui(pg):
    """定时器页面走真实按钮：改表达式弹窗 → 暂停 → 恢复 → 删除，状态与禁用门槛都要对。"""
    name = "e2e-timer-ui-%d" % int(time.time())
    title = "ST 定时器 %d" % int(time.time())
    try:
        # 先落一次页面：run() 是页面里的全局 RPC，没加载过页面直接 evaluate 会 ReferenceError
        await open_projects(pg)
        project = await pg.evaluate("""async name => await run('projects-create',{name})""", name)
        pid = project.get("id") or name
        caller = {"scope": "project", "project": pid, "role": "pm"}
        created = await pg.evaluate("""async p => await run('timer-create', p)""", {
            "project": pid, "kind": "once",
            "expr": _iso_in(900), "tz": "UTC", "title": title,
            "action": "notify", "caller": caller})
        timer_id = created.get("id") or ""
        if not timer_id:
            raise AssertionError("后端建定时器失败: %s" % created)

        await pg.goto(BASE + "/manage.html?view=timers", wait_until="load", timeout=60000)
        await pg.wait_for_selector("#view-body .view-head", timeout=30000)
        await pg.wait_for_function(
            "t => document.querySelector('#view-body').innerText.includes(t)",
            arg=title, timeout=30000)

        # 行内按钮定位：按文案找按钮，再确认它的祖先里包含本次标题，避免点错别的行
        async def click_row(label):
            got = await pg.evaluate("""([t,label]) => {
              const btns=[...document.querySelectorAll('#view-body sl-button')]
                .filter(b => (b.textContent || '').trim() === label);
              for (const b of btns) {
                let p = b;
                for (let i = 0; i < 6 && p; i++, p = p.parentElement) {
                  if ((p.textContent || '').includes(t)) { if (b.disabled) return 'disabled'; b.click(); return 'ok'; }
                }
              }
              return 'missing';
            }""", [title, label])
            if got != "ok":
                raise AssertionError("行内按钮「%s」不可点: %s" % (label, got))
            return True

        async def timer_row():
            rows = await pg.evaluate("""async c => await run('timer-list', {caller: c})""", caller)
            return next((x for x in (rows.get("items") or []) if x.get("id") == timer_id), None)

        # 1) 改表达式：走弹窗表单，保存后下次触发时刻要按新表达式重排
        before = await timer_row() or {}
        await click_row("改表达式")
        await pg.wait_for_function(
            "() => { const d=document.querySelector('#modal');"
            " return !!(d && d.open && d.label === '改表达式'); }", timeout=20000)
        await pg.evaluate("""expr => {
          const el=document.querySelector('#modal-form [name=expr]');
          el.value=expr; el.dispatchEvent(new Event('input',{bubbles:true}));
          el.dispatchEvent(new Event('sl-input', {bubbles:true}));
          document.querySelector('#modal-ok').click();
        }""", _iso_in(1800))
        moved = {}
        for _ in range(20):
            await pg.wait_for_timeout(500)
            moved = await timer_row() or {}
            if moved.get("expr") and str(moved["expr"]) != str(before.get("expr")):
                break
        if not moved.get("expr") or str(moved["expr"]) == str(before.get("expr")):
            raise AssertionError("改表达式没有生效: %s -> %s" % (before.get("expr"), moved))
        if _ts(moved.get("next_at")) <= _ts(before.get("next_at")):
            raise AssertionError("改表达式后下次触发没往后排: %s -> %s"
                                 % (before.get("next_at"), moved.get("next_at")))

        # 2) 暂停：状态翻转 + 暂停按钮转禁用（门槛要真拦）
        await pg.wait_for_timeout(800)
        await click_row("暂停")
        paused = {}
        for _ in range(20):
            await pg.wait_for_timeout(400)
            paused = await timer_row() or {}
            if paused.get("status") == "paused":
                break
        if paused.get("status") != "paused":
            raise AssertionError("点暂停后状态未翻转: %s" % paused)
        guard = await pg.evaluate("""t => {
          const btns=[...document.querySelectorAll('#view-body sl-button')]
            .filter(b => (b.textContent || '').trim() === '暂停');
          for (const b of btns) {
            let p=b;
            for (let i=0;i<6 && p;i++,p=p.parentElement)
              if ((p.textContent||'').includes(t)) return !!b.disabled;
          }
          return null;
        }""", title)
        if guard is not True:
            raise AssertionError("暂停态下「暂停」按钮未禁用: %r" % guard)

        # 3) 恢复：状态回 active
        await click_row("恢复")
        resumed = {}
        for _ in range(20):
            await pg.wait_for_timeout(400)
            resumed = await timer_row() or {}
            if resumed.get("status") == "active":
                break
        if resumed.get("status") != "active":
            raise AssertionError("点恢复后状态未回到 active: %s" % resumed)

        # 4) 删除：确认框走真实 dialog，行要从列表消失
        await click_row("删除")
        gone = False
        # 共享 runner 上 confirm 事件回调、删除需求与审计清理都可能排队；给足收口时间，
        # 但只认后端 timer-list 里真的消失，不拿「按钮已点」冒充删除成功。
        for _ in range(30):
            await pg.wait_for_timeout(700)
            listed = await timer_row()
            if listed is None:
                gone = True
                break
        if not gone:
            raise AssertionError("删除后定时器仍在列表: %s" % (await timer_row()))
        return {"project": name, "timer": timer_id, "edit": True,
                "pause": True, "resume": True, "delete": True, "guard": True}
    finally:
        await pg.evaluate("""async name => {
          try {
            const r=await run('project-tree',{});
            const items=(r.items||[]).concat(r.archived||[]);
            const n=items.find(x=>((x.project||{}).name)===name);
            if(n) await run('projects-delete',{id:n.project.id,purge:true});
          } catch(e) {}
          return true;
        }""", name)


async def scenario_console_nav(pg):
    """D23 控制台主导航：一级分组→二级叶子逐项真实点击，落点（body[data-view]/URL/高亮）正确。

    正常路径：侧栏每个分组展开后，逐一点击其导航叶子，#view-body 脱离 loading 且非空，
    目标视图键与 body[data-view]、URL ?view=、叶子 .on 高亮三者至少一处对上，且无 JS 异常。
    异常/中断路径：退役视图（enabled:false）与未知视图直链访问，前端必须可解释回退到默认页，
    文档响应不得为 5xx、不得白屏、不得残留 500 文案。
    """
    nav_errs = []
    pg.on("pageerror", lambda e: nav_errs.append(str(e)))
    await pg.goto(BASE + "/manage.html?view=projects", wait_until="load", timeout=60000)
    await pg.wait_for_selector("#side-nav .nav-group-btn", timeout=30000)
    await pg.wait_for_timeout(1000)

    groups = await pg.evaluate(
        "() => [...document.querySelectorAll('#side-nav .nav-group-btn')].map(b => b.dataset.group)")
    assert groups, "主导航没有渲染一级分组"
    visited = []
    for g in groups:
        # 切组前等全局点击状态机回到 idle：uiRun 用全局 UIS.state 做门禁（boot.js uiAllowed），
        # 上一导航 render 未收尾时点击会被直接丢弃；叶子自身 data-ctl-state 重渲染后是新 idle，
        # 不能作为同步依据，必须看 window.uiSnapshot().state。
        await pg.wait_for_function(
            """g => { const b=[...document.querySelectorAll('#side-nav .nav-group-btn')]
                      .find(x => x.dataset.group === g);
                     const s = window.uiSnapshot ? window.uiSnapshot().state : 'idle';
                     return b && s === 'idle'; }""", arg=g, timeout=15000)
        # 展开该分组（走真实 data-clk=nav_group 委托，等价用户点击）。
        await pg.evaluate(
            """g => { const b=[...document.querySelectorAll('#side-nav .nav-group-btn')]
                      .find(x => x.dataset.group === g); if (b) b.click(); }""", g)
        # 等该组真正激活且二级叶子渲染出来，防止切组点击被吞后仍读旧组。
        await pg.wait_for_function(
            """g => { const b=[...document.querySelectorAll('#side-nav .nav-group-btn')]
                      .find(x => x.dataset.group === g);
                     return b && b.classList.contains('on')
                            && document.querySelectorAll('#side-nav .nav-leaf').length > 0; }""",
            arg=g, timeout=15000)
        await pg.wait_for_timeout(150)
        keys = await pg.evaluate(
            "() => [...document.querySelectorAll('#side-nav .nav-leaf')].map(b => b.dataset.nav)")
        for key in keys:
            if not key:
                continue
            before = len(nav_errs)
            # 点击前等全局点击状态机 idle（理由同切组：忙时 uiAllowed 拒绝，点击被吞）。
            await pg.wait_for_function(
                """k => { const b=document.querySelector('#side-nav .nav-leaf[data-nav="'+k+'"]');
                         const s = window.uiSnapshot ? window.uiSnapshot().state : 'idle';
                         return b && s === 'idle'; }""", arg=key, timeout=15000)
            await pg.evaluate(
                """k => { const b=document.querySelector('#side-nav .nav-leaf[data-nav="'+k+'"]');
                        if (b) b.click(); }""", key)
            # 等真实导航发生：URL ?view= / body[data-view] / 叶子 .on 至少一处落到目标键。
            await pg.wait_for_function(
                """k => { const u=new URLSearchParams(location.search).get('view');
                         const b=document.body.dataset.view || '';
                         const act=[...document.querySelectorAll('#side-nav .nav-leaf.on')].map(x=>x.dataset.nav);
                         return u === k || b === k || act.indexOf(k) >= 0; }""",
                arg=key, timeout=20000)
            # 等落点视图体脱离 loading 且有正文。
            await pg.wait_for_function(
                """() => { const b=document.querySelector('#view-body');
                          return b && !b.querySelector('.loading') && (b.innerText||'').trim().length > 0; }""",
                timeout=20000)
            state = await pg.evaluate("""() => ({
                view: document.body.dataset.view || '',
                url: new URLSearchParams(location.search).get('view') || '',
                active: [...document.querySelectorAll('#side-nav .nav-leaf.on')].map(b => b.dataset.nav),
                len: (document.querySelector('#view-body').innerText || '').trim().length
            })""")
            target_ok = (state["url"] == key or state["view"] == key or key in state["active"])
            assert target_ok, "导航叶子 %s 落点不符: %s" % (key, state)
            assert state["view"], "导航叶子 %s 未落到任何视图（body[data-view] 为空）" % key
            assert state["len"] > 0, "导航叶子 %s 落点正文为空" % key
            assert len(nav_errs) == before, \
                "导航叶子 %s 触发 JS 异常: %s" % (key, nav_errs[before:])
            visited.append(key)
    assert len(visited) >= 12, "主导航可点叶子过少: %d" % len(visited)

    # 异常/中断：退役视图与未知视图直链——可解释回退，不允许 5xx/白屏。
    bad_links = ["view-code-doc", "view-architecture",
                  "view-does-not-exist-%d" % int(time.time() * 1000)]
    for bad in bad_links:
        resp = await pg.goto(BASE + "/manage.html?view=" + bad, wait_until="load", timeout=60000)
        assert resp is not None and resp.status < 500, \
            "直链 %s 文档 HTTP 状态异常: %s" % (bad, resp.status if resp else None)
        await pg.wait_for_function(
            """() => { const b=document.querySelector('#view-body');
                      return b && !b.querySelector('.loading') && (b.innerText||'').trim().length > 0; }""",
            timeout=30000)
        await pg.wait_for_timeout(300)
        st = await pg.evaluate("""() => ({
            view: document.body.dataset.view || '',
            url: new URLSearchParams(location.search).get('view') || '',
            txt: (document.querySelector('#view-body').innerText || '').slice(0, 240)
        })""")
        assert st["txt"].strip(), "退役/未知直链 %s 白屏" % bad
        assert "Internal Server Error" not in st["txt"], "直链 %s 出现 500 文案: %r" % (bad, st["txt"][:120])
    assert not nav_errs, "控制台导航过程出现 JS 异常: %s" % nav_errs[:4]
    return {"nav_visited": len(visited), "keys": visited, "fallback_links": len(bad_links)}


async def scenario_views(pg):
    """二十个页面级 E2E：每个视图都要真开、标题与关键区块真渲染、无错误横幅。

    纯渲染冒烟不算完：标题、正文关键段落、控件入口三样都要对上；
    另含项目详情/工单群聊两条带真实夹具的页，及项目/工单缺参兜底与移动端不横溢。
    """
    name = "e2e-views-%d" % int(time.time())
    cases = [
        ("projects", "projects", "项目", ["新建项目", "进行中"]),
        ("knowledge", "knowledge", "知识库", ["公共、项目、工单三级", "层级统计"]),
        ("artifacts", "artifacts", "文档", ["交付件按归属分组", "层级统计"]),
        ("logs", "logs", "日志", ["事件、工具输出", "层级统计"]),
        ("arch", "arch", "需求契约", ["一条需求怎么变成一次调用"]),
        ("positions", "positions", "岗位", ["状态机随岗位走"]),
        ("tools", "tools", "工具", ["工具总数", "就绪工具"]),
        ("skills", "skills", "技能", ["一个标识对应岗位、流程与工具"]),
        ("skill-decompose", "skill-decompose", "技能拆解", ["外部 Skill 包", "技能拆解者"]),
        ("cloud", "cloud", "云端资料库", ["云端配置者", "系统上下文"]),
        ("click-machine", "click-machine", "点击状态机", ["有哪些页面", "每行一页"]),
        ("ops", "ops", "运维", ["运行记录只读", "项目"]),
        ("nodes", "nodes", "节点", ["登记节点", "节点配置者"]),
        ("timers", "timers", "定时器", ["到点自动通知", "活动"]),
        ("architecture", "architecture", "架构", ["按源码真实目录", "源码 → 文档"]),
    ]
    passed = []
    try:
        async def view_case(case):
            cname, key, label, needles = case
            await pg.goto(BASE + "/manage.html?view=" + key, wait_until="load", timeout=60000)
            try:
                await pg.wait_for_function("""([label,needles]) => {
                  const h=document.querySelector('#view-body .view-head h2');
                  const body=(document.querySelector('#view-body')||{}).innerText||'';
                  return !!(h && h.textContent.trim()===label
                            && needles.every(n=>body.includes(n)));
                }""", arg=[label, needles], timeout=30000)
            except Exception:
                got = await pg.evaluate("""() => ({
                  h:(document.querySelector('#view-body .view-head h2')||{}).textContent||'',
                  body:((document.querySelector('#view-body')||{}).innerText||'').slice(0,300),
                  banner:(document.getElementById('banner')||{}).className||''})""")
                raise AssertionError("%s 视图未按规格渲染: %s" % (cname, got))
            bad = await pg.evaluate("""() => {
              const b=document.getElementById('banner');
              return !!(b && /err/.test(b.className||''));
            }""")
            if bad:
                raise AssertionError("%s 视图出现错误横幅" % cname)
            passed.append(cname)
            print("  OK  [%d/20] 视图 %s：%s" % (len(passed), cname, label))

        for case in cases:
            await view_case(case)

        # 16 项目详情：真实建项目后进入，标题/建单入口/会话区都在。
        await create_project(pg, name)
        await open_project(pg, name)
        try:
            await pg.wait_for_function("""n => {
              const h=document.querySelector('#view-body .view-head h2');
              const body=(document.querySelector('#view-body')||{}).innerText||'';
              return !!(h && h.textContent.trim()===n && body.includes('新建工单'));
            }""", arg=name, timeout=30000)
        except Exception:
            raise AssertionError("项目详情未渲染项目名与建单入口: %s" % name)
        passed.append("project-detail")
        print("  OK  [16/20] 视图 project-detail：%s" % name)

        # 17 工单群聊：建单后标题、composer、成员区都要在页面里。
        tid = await create_ticket(pg, "二十视图工单", "验证工单群聊页在浏览器里完整渲染")
        if not tid:
            raise AssertionError("建单后地址里没有 ticket 参数")
        try:
            await pg.wait_for_function("""([title]) => {
              const h=document.querySelector('#view-body .view-head h2');
              const body=(document.querySelector('#view-body')||{}).innerText||'';
              return !!(h && h.textContent.trim()===title
                        && body.includes('PM 当前')
                        && body.includes('发送')
                        && document.querySelector('#view-body .composer textarea'));
            }""", arg=["二十视图工单"], timeout=30000)
        except Exception:
            raise AssertionError("工单群聊页未渲染标题/输入卡: %s" % tid)
        passed.append("ticket-thread")
        print("  OK  [17/20] 视图 ticket-thread：%s" % tid)

        # 18/19 缺参兜底：项目页/工单页不许白屏，也不许把输入卡放出来。
        for cname, key in (("project-need-param", "project"), ("ticket-need-param", "ticket")):
            await pg.goto(BASE + "/manage.html?view=" + key, wait_until="load", timeout=60000)
            try:
                await pg.wait_for_function("""() => {
                  const body=(document.querySelector('#view-body')||{}).innerText||'';
                  return body.includes('从列表里点一个进来')
                         && !document.querySelector('#view-body .composer textarea');
                }""", timeout=30000)
            except Exception:
                raise AssertionError("%s 缺参页未给出可读兜底: %s" % (cname, key))
            passed.append(cname)
            print("  OK  [%d/20] 视图 %s：缺参不白屏" % (len(passed), cname))

        # 20 移动端：390 宽下项目页主操作可达，页面不许横向溢出。
        await pg.set_viewport_size({"width": 390, "height": 844})
        await pg.goto(BASE + "/manage.html?view=projects", wait_until="load", timeout=60000)
        try:
            await pg.wait_for_function("""() => {
              const body=(document.querySelector('#view-body')||{}).innerText||'';
              return body.includes('新建项目');
            }""", timeout=30000)
        except Exception:
            raise AssertionError("移动端项目页未渲染新建入口")
        overflow = await pg.evaluate("""() => {
          const d=document.documentElement;
          return {scroll:d.scrollWidth, client:d.clientWidth};
        }""")
        if overflow["scroll"] > overflow["client"] + 2:
            raise AssertionError("移动端页面横向溢出: %s" % overflow)
        await pg.set_viewport_size({"width": 1100, "height": 1000})
        passed.append("mobile-projects")
        print("  OK  [20/20] 视图 mobile-projects：390 宽无横溢")
        if len(passed) != 20:
            raise AssertionError("视图用例数不是 20：%s" % passed)
        return {"project": name, "ticket": tid, "cases": len(passed)}
    finally:
        try:
            await pg.set_viewport_size({"width": 1100, "height": 1000})
        except Exception:
            pass
        await cleanup(pg, name)


async def scenario_business(pg):
    """二十个真业务操作：点真实按钮/表单，改后端状态，再按落盘结果断言。

    岗位/工具禁用、项目路径弹窗、建单、发消息等回复、追加备注、成员卡、
    结单取消/成功、定时器改表达式/暂停/恢复/删除——每一步都有可核对的副作用，
    不做“页面能打开”这种视图冒烟。
    """
    name = "e2e-business-%d" % int(time.time())
    passed = []
    tid = ""

    async def ok(label, detail=""):
        passed.append(label)
        print("  OK  [%d/20] 业务 %s%s" % (len(passed), label,
                                        ("：" + detail) if detail else ""))

    async def wait_ui_idle():
        await pg.wait_for_function(
            "() => !window.uiSnapshot || window.uiSnapshot().state === 'idle'",
            timeout=30000)

    async def card_buttons(pname):
        return await pg.evaluate("""n => {
          const cs=[...document.querySelectorAll('#view-body .pcard')]
            .filter(c => ((c.querySelector('.pname')||{}).textContent||'').trim() === n);
          if (!cs.length) return null;
          return [...cs[0].querySelectorAll('.acts sl-button')]
            .map(b => ({t:(b.textContent||'').trim(), d:!!b.disabled}));
        }""", pname)

    async def toggle_card(pname, label, expect_after):
        """点岗位/工具卡真实按钮，等按钮态翻转；忙态吞点击时重试，不把吞点击当业务失败。"""
        for _ in range(6):
            await wait_ui_idle()
            clicked = await pg.evaluate("""([n,label]) => {
              const c=[...document.querySelectorAll('#view-body .pcard')]
                .find(c => ((c.querySelector('.pname')||{}).textContent||'').trim() === n);
              if (!c) return 'missing';
              const b=[...c.querySelectorAll('.acts sl-button')]
                .find(x => (x.textContent||'').trim() === label);
              if (!b) return 'no-button';
              if (b.disabled) return 'disabled';
              b.click(); return 'ok';
            }""", [pname, label])
            if clicked == "ok":
                for _ in range(20):
                    await pg.wait_for_timeout(300)
                    btns = await card_buttons(pname)
                    if btns and all((x["t"], x["d"]) in expect_after for x in btns):
                        got = await pg.evaluate("""n => {
                          const c=[...document.querySelectorAll('#view-body .pcard')]
                            .find(c => ((c.querySelector('.pname')||{}).textContent||'').trim() === n);
                          return !!c;
                        }""", pname)
                        if got:
                            return
                # 点击被吞或状态没翻转：回到 idle 再补点
            await pg.wait_for_timeout(500)
        raise AssertionError("%s 的「%s」点了之后状态没翻转: %s"
                             % (pname, label, await card_buttons(pname)))

    try:
        await create_project(pg, name)
        await open_projects(pg)
        await open_project(pg, name)

        # 1/2 开发岗位：禁用 → 启用。按钮禁用门槛与后端覆盖都要回来。
        await toggle_card("开发", "禁用", [("禁用", True), ("启用", False)])
        await ok("dev-disable")
        await toggle_card("开发", "启用", [("禁用", False), ("启用", True)])
        await ok("dev-enable")

        # 3/4 测试岗位：同样走真实覆盖，不碰后端夹具。
        await toggle_card("测试", "禁用", [("禁用", True), ("启用", False)])
        await ok("tester-disable")
        await toggle_card("测试", "启用", [("禁用", False), ("启用", True)])
        await ok("tester-enable")

        # 5/6 timer_list 工具：禁用后工具卡按钮翻转，启用恢复。
        # 选 PM 不依赖的工具，避免工具依赖联动把 PM 一起停掉，影响后续建单。
        await toggle_card("timer_list", "禁用", [("禁用", True), ("启用", False)])
        await ok("timer-list-disable")
        await toggle_card("timer_list", "启用", [("禁用", False), ("启用", True)])
        await ok("timer-list-enable")

        # 7/8 ticket_status 工具：覆盖另一张工具卡，防止只在一个控件上碰巧通过。
        await toggle_card("ticket_status", "禁用", [("禁用", True), ("启用", False)])
        await ok("ticket-status-disable")
        await toggle_card("ticket_status", "启用", [("禁用", False), ("启用", True)])
        await ok("ticket-status-enable")

        # 9 点岗位卡进入岗位详情：真实路由 + 流程状态机正文。
        await wait_ui_idle()
        await pg.evaluate("""() => {
          const c=[...document.querySelectorAll('#view-body .pcard')]
            .find(c => ((c.querySelector('.pname')||{}).textContent||'').trim() === '架构');
          if (!c) throw new Error('架构卡不存在');
          c.click();
        }""")
        await pg.wait_for_function("""() => {
          const h=document.querySelector('#view-body .view-head h2');
          const body=(document.querySelector('#view-body')||{}).innerText||'';
          return !!(h && h.textContent.trim()==='架构'
                    && location.search.includes('view=position')
                    && location.search.includes('position=architect')
                    && body.includes('流程'));
        }""", timeout=30000)
        await ok("role-card-open", "架构岗位详情")

        # 10 项目路径弹窗：真实打开、读到 root 字段，取消后回项目详情且入口仍在。
        await open_projects(pg)
        await open_project(pg, name)
        await wait_ui_idle()
        await pg.evaluate("""() => {
          const b=[...document.querySelectorAll('#view-body .view-head sl-button')]
            .find(x => (x.textContent||'').includes('项目路径'));
          if (!b || b.disabled) throw new Error('项目路径按钮不可用');
          b.click();
        }""")
        await pg.wait_for_function("""() => {
          const d=document.querySelector('#modal');
          return !!(d && d.open && d.label === '配置项目路径'
                    && document.querySelector('#modal-form [name=root]'));
        }""", timeout=20000)
        root = await pg.evaluate("""() => (document.querySelector('#modal-form [name=root]')||{}).value||''""")
        if not root.strip():
            await assert_default_root_visible(pg)
        await pg.evaluate("() => document.querySelector('#modal-cancel').click()")
        await pg.wait_for_function("""() => {
          const d=document.querySelector('#modal');
          const body=(document.querySelector('#view-body')||{}).innerText||'';
          return !!(d && !d.open) && body.includes('新建工单');
        }""", timeout=20000)
        await ok("project-root-cancel", root)

        # 11 新建工单：真点“＋ 新建工单”，弹窗填标题/目标，建单后地址带 ticket。
        # 前面刚关过弹窗，重新落一次项目详情，避免模态收尾残态干扰点击机。
        await open_projects(pg)
        await open_project(pg, name)
        await wait_ui_idle()
        tid = await create_ticket(
            pg, "二十业务工单",
            "真实业务操作：建单、发消息、备注、成员卡、结单与取消都必须走界面并断言落盘。")
        if not tid:
            raise AssertionError("建单后地址里没有 ticket 参数")
        await ok("ticket-create", tid)

        # 12 发消息并等 PM 回复：落 human 消息 + assistant 回复 + 线程回 idle。
        before_n, reply = await send_and_wait(
            pg, tid, "E2E 业务操作：请确认工单已受理并回一句。")
        await ok("ticket-send", "消息 %s→%s" % (before_n, reply.get("n")))

        # 13 追加备注：输入备注 → 点同卡“追加备注” → history 里出现 note 事件。
        note_text = "E2E 业务备注 %d" % int(time.time())
        await wait_ui_idle()
        clicked = await pg.evaluate("""t => {
          const ta=document.querySelector('#view-body .composer textarea');
          const b=[...document.querySelectorAll('#view-body sl-button')]
            .find(x => (x.textContent||'').trim() === '追加备注');
          if (!ta || !b || b.disabled) return false;
          ta.value=t; ta.dispatchEvent(new Event('input',{bubbles:true}));
          b.click(); return true;
        }""", note_text)
        if not clicked:
            raise AssertionError("追加备注按钮/输入框不可用")
        note_hit = False
        for _ in range(30):
            await pg.wait_for_timeout(500)
            thread = await pg.evaluate("""async id => await run('ticket-thread',{id})""", tid)
            hist = (thread.get("ticket") or {}).get("history") or []
            if any(h.get("event") == "note" and note_text in (h.get("text") or "") for h in hist):
                note_hit = True
                break
        if not note_hit:
            raise AssertionError("追加备注未落到 ticket history.event=note")
        await ok("ticket-note", note_text)

        # 14 成员卡：点 PM 头像，弹层要带岗位/流程/会话，关闭后继续操作。
        await wait_ui_idle()
        await pg.evaluate("() => document.querySelector('#view-body .av-chip').click()")
        await pg.wait_for_function("""() => {
          const p=document.querySelector('#popover');
          return !!(p && !p.hidden && /PM/.test(p.innerText||'')
                    && /流程/.test(p.innerText||''));
        }""", timeout=20000)
        await pg.evaluate("() => { const p=document.querySelector('#popover'); if(p) p.hidden=true; }")
        await ok("member-card-open")

        # 15 结单弹窗取消：弹窗打开→取消→工单状态不变，发送控件仍可用。
        await wait_ui_idle()
        before_status = await pg.evaluate("""async id => {
          const r=await run('ticket-thread',{id});
          return (r.ticket||{}).status||'';
        }""", tid)
        opened = False
        for _ in range(5):
            clicked = await pg.evaluate("""() => {
              const b=[...document.querySelectorAll('.chat-head-actions sl-button')]
                .find(x => /结单/.test(x.textContent||''));
              if (!b || b.disabled) return false;
              b.click(); return true;
            }""")
            if clicked:
                for _ in range(10):
                    await pg.wait_for_timeout(300)
                    if await pg.evaluate("""() => {
                      const d=document.querySelector('#modal');
                      return !!(d && d.open && d.label === '结单');
                    }"""):
                        opened = True
                        break
            if opened:
                break
            await pg.wait_for_timeout(500)
        if not opened:
            raise AssertionError("结单弹窗未打开，无法验证取消")
        await pg.evaluate("() => document.querySelector('#modal-cancel').click()")
        await pg.wait_for_function("""async () => {
          const d=document.querySelector('#modal');
          return !!(d && !d.open);
        }""", timeout=20000)
        state = await pg.evaluate("""async id => {
          const r=await run('ticket-thread',{id});
          const b=[...document.querySelectorAll('.composer-actions sl-button')]
            .find(x => (x.textContent||'').includes('发送'));
          return {status:(r.ticket||{}).status, sendDisabled:!!(b && b.disabled)};
        }""", tid)
        if (state.get("status") != before_status
                or state.get("status") == "closed" or state.get("sendDisabled")):
            raise AssertionError("结单取消后状态/控件不对: %s -> %s"
                                 % (before_status, state))
        await ok("ticket-close-cancel")

        # 16 结单成功：真填摘要 verdict，等 ticket status=closed 且页面只读。
        closed, closed_ui = await close_ticket(pg, tid)
        if (closed or {}).get("status") != "closed" or not closed.get("locked"):
            raise AssertionError("结单未真正闭环: %s" % closed)
        await ok("ticket-close", "%s 只读控件 %s" % (tid, len(closed_ui.get("controls") or [])))

        # 17-20 定时器：后端夹具建一条，四个行内按钮逐个点，断言 status/表达式/列表。
        timer_title = "ST 业务定时器 %d" % int(time.time())
        await pg.goto(BASE + "/manage.html?view=timers", wait_until="load", timeout=60000)
        await pg.wait_for_selector("#view-body .view-head", timeout=30000)
        caller = {"scope": "project", "project": name, "role": "pm"}
        created = await pg.evaluate("""async p => await run('timer-create', p)""", {
            "project": name, "kind": "once", "expr": _iso_in(900),
            "tz": "UTC", "title": timer_title, "action": "notify",
            "caller": caller})
        timer_id = created.get("id") or ""
        if not timer_id:
            raise AssertionError("后端建定时器失败: %s" % created)
        await pg.wait_for_function(
            "t => document.querySelector('#view-body').innerText.includes(t)",
            arg=timer_title, timeout=30000)

        async def click_timer(label):
            got = await pg.evaluate("""([t,label]) => {
              const btns=[...document.querySelectorAll('#view-body sl-button')]
                .filter(b => (b.textContent||'').trim() === label);
              for (const b of btns) {
                let p=b;
                for (let i=0;i<6 && p;i++,p=p.parentElement)
                  if ((p.textContent||'').includes(t)) {
                    if (b.disabled) return 'disabled';
                    b.click(); return 'ok';
                  }
              }
              return 'missing';
            }""", [timer_title, label])
            if got != "ok":
                raise AssertionError("定时器行内按钮「%s」不可点: %s" % (label, got))

        async def timer_row():
            rows = await pg.evaluate("""async c => await run('timer-list', {caller: c})""", caller)
            return next((x for x in (rows.get("items") or [])
                         if x.get("id") == timer_id), None)

        # 17 改表达式：弹窗保存后 expr 变化且 next_at 往后排。
        before = await timer_row() or {}
        await click_timer("改表达式")
        await pg.wait_for_function("""() => {
          const d=document.querySelector('#modal');
          return !!(d && d.open && d.label === '改表达式');
        }""", timeout=20000)
        await pg.evaluate("""expr => {
          const el=document.querySelector('#modal-form [name=expr]');
          el.value=expr; el.dispatchEvent(new Event('input',{bubbles:true}));
          el.dispatchEvent(new Event('sl-input',{bubbles:true}));
          document.querySelector('#modal-ok').click();
        }""", _iso_in(1800))
        moved = {}
        for _ in range(20):
            await pg.wait_for_timeout(500)
            moved = await timer_row() or {}
            if str(moved.get("expr") or "") not in ("", str(before.get("expr") or "")):
                break
        if str(moved.get("expr") or "") == str(before.get("expr") or ""):
            raise AssertionError("改表达式没有生效: %s -> %s" % (before, moved))
        if _ts(moved.get("next_at")) <= _ts(before.get("next_at")):
            raise AssertionError("改表达式后 next_at 没往后排: %s -> %s"
                                 % (before.get("next_at"), moved.get("next_at")))
        await ok("timer-edit")

        # 18 暂停：status=paused，且“暂停”按钮自己转 disabled。
        await pg.wait_for_timeout(800)
        await click_timer("暂停")
        paused = {}
        for _ in range(20):
            await pg.wait_for_timeout(400)
            paused = await timer_row() or {}
            if paused.get("status") == "paused":
                break
        if paused.get("status") != "paused":
            raise AssertionError("点暂停后状态未翻转: %s" % paused)
        guard = await pg.evaluate("""t => {
          const btns=[...document.querySelectorAll('#view-body sl-button')]
            .filter(b => (b.textContent||'').trim() === '暂停');
          for (const b of btns) {
            let p=b;
            for (let i=0;i<6 && p;i++,p=p.parentElement)
              if ((p.textContent||'').includes(t)) return !!b.disabled;
          }
          return null;
        }""", timer_title)
        if guard is not True:
            raise AssertionError("暂停态下“暂停”按钮未禁用: %r" % guard)
        await ok("timer-pause")

        # 19 恢复：status 回 active。
        await click_timer("恢复")
        resumed = {}
        for _ in range(20):
            await pg.wait_for_timeout(400)
            resumed = await timer_row() or {}
            if resumed.get("status") == "active":
                break
        if resumed.get("status") != "active":
            raise AssertionError("点恢复后状态未回 active: %s" % resumed)
        await ok("timer-resume")

        # 20 删除：list 里真正消失。
        await click_timer("删除")
        gone = False
        for _ in range(30):
            await pg.wait_for_timeout(700)
            if await timer_row() is None:
                gone = True
                break
        if not gone:
            raise AssertionError("删除后定时器仍在列表: %s" % await timer_row())
        await ok("timer-delete")

        if len(passed) != 20:
            raise AssertionError("业务用例数不是 20：%s" % passed)
        return {"project": name, "ticket": tid, "cases": len(passed)}
    finally:
        await cleanup(pg, name)


async def open_view(pg, view):
    """打开一个控制台视图，并等视图头渲染完。"""
    await pg.goto(BASE + "/manage.html?view=" + view, wait_until="load", timeout=60000)
    await pg.wait_for_selector("#view-body .view-head", timeout=30000)
    await pg.wait_for_timeout(800)


async def run_demand(pg, demand, payload=None):
    return await pg.evaluate(
        "async ([id,input]) => await run(id, input || {})", [demand, payload or {}])


async def project_record(pg, name):
    tree = await run_demand(pg, "project-tree")
    for bucket in ("items", "archived"):
        for row in tree.get(bucket) or []:
            if ((row.get("project") or {}).get("name")) == name:
                return row["project"]
    return None


async def assert_default_root_visible(pg):
    """默认根必须在不展开折叠区时就可见；别再靠“点开才看得到”糊过去。"""
    try:
        await pg.wait_for_function(
            """() => {
              const s=(document.querySelector('#view-body')||{}).innerText||'';
              return s.includes('项目根') && s.includes('系统默认目录');
            }""", timeout=15000)
    except Exception:
        body = await pg.evaluate("""() => {
          const d=[...document.querySelectorAll('#view-body details')]
            .find(x => /工作区路径/.test((x.querySelector('summary')||{}).innerText||''));
          return {open:d?d.open:null,
                  body:(document.querySelector('#view-body')||{}).innerText||''};
        }""")
        raise AssertionError("默认目录未在折叠区外可见: open=%s body=%s"
                             % (body["open"], body["body"][:300]))


async def click_head_action(pg, label):
    """点视图头按钮；按钮可能因上一动作重绘，等到 idle 再精确找。"""
    state = None
    for attempt in range(12):
        await pg.wait_for_function(
            "() => !window.uiSnapshot || window.uiSnapshot().state === 'idle'",
            timeout=30000)
        # 共享 runner 上项目详情重绘可能晚于标题；先等按钮这轮 DOM 真出现，再点。
        try:
            await pg.wait_for_function(
                """label => [...document.querySelectorAll('#view-body .view-head sl-button')]
                     .some(x => (x.textContent||'').includes(label))""",
                arg=label, timeout=15000)
        except Exception:
            pass
        clicked = await pg.evaluate("""label => {
          const b=[...document.querySelectorAll('#view-body .view-head sl-button')]
            .find(x => (x.textContent||'').includes(label));
          if (!b) return 'missing';
          if (b.disabled) return 'disabled';
          b.click(); return 'ok';
        }""", label)
        if clicked == "ok":
            return
        state = await pg.evaluate("""() => ({
          url: location.href,
          h2: ((document.querySelector('#view-body .view-head h2')||{}).textContent||'').trim(),
          head: ((document.querySelector('#view-body .view-head')||{}).innerText||'').slice(0,160),
          buttons: [...document.querySelectorAll('#view-body .view-head sl-button')]
                     .map(x => (x.textContent||'').trim()),
          body: ((document.querySelector('#view-body')||{}).innerText||'').slice(0,160)
        })""")
        await pg.wait_for_timeout(1000)
    raise AssertionError("视图头没有可用的「%s」: %s · %s" % (label, clicked, state))


async def wait_modal(pg, label):
    try:
        await pg.wait_for_function("""label => {
          const m=document.querySelector('#modal');
          return !!(m && m.open && (m.label||'').includes(label));
        }""", arg=label, timeout=20000)
    except Exception:
        raise AssertionError("弹窗未打开: %s" % label)


async def fill_modal_and_submit(pg, values):
    """表单值写进真实控件并触发事件，再点提交；不依赖 Playwright actionability。"""
    await pg.evaluate("""values => {
      for (const [name,value] of Object.entries(values)) {
        const el=document.querySelector('#modal-form [name='+name+']');
        if (!el) throw new Error('字段不存在: '+name);
        el.value=value;
        el.dispatchEvent(new Event('input',{bubbles:true}));
        el.dispatchEvent(new Event('change',{bubbles:true}));
        el.dispatchEvent(new Event('sl-input',{bubbles:true}));
        el.dispatchEvent(new Event('sl-change',{bubbles:true}));
      }
      const ok=document.querySelector('#modal-ok');
      if (!ok || ok.disabled) throw new Error('提交按钮不可用');
      ok.click();
    }""", values)


async def wait_banner(pg, text, timeout=30000):
    try:
        await pg.wait_for_function("""text => {
          const b=document.getElementById('banner');
          return !!(b && (b.innerText||'').includes(text));
        }""", arg=text, timeout=timeout)
    except Exception:
        raise AssertionError("未看到提示「%s」" % text)


async def skill_item(pg, source):
    data = await run_demand(pg, "skills-list")
    for row in data.get("items") or []:
        if row.get("source") == source:
            return row
    return None


async def skill_button(pg, source, label):
    return await pg.evaluate("""([source,label]) => {
      const c=[...document.querySelectorAll('#view-body .pcard')]
        .find(x => (x.innerText||'').includes(source));
      if (!c) return 'missing-card';
      const b=[...c.querySelectorAll('.acts sl-button')]
        .find(x => (x.textContent||'').trim() === label);
      if (!b) return 'missing-button';
      if (b.disabled) return 'disabled';
      b.click(); return 'ok';
    }""", [source, label])


async def wait_skill_status(pg, source, status, timeout=25000):
    end = time.time() + timeout / 1000.0
    while time.time() < end:
        await pg.wait_for_timeout(500)
        row = await skill_item(pg, source)
        if status == "gone" and row is None:
            return None
        if row and row.get("status") == status:
            return row
    raise AssertionError("技能 %s 状态未到 %s: %s"
                         % (source, status, await skill_item(pg, source)))


async def send_role_chat(pg, view, role, purpose, name, track=None):
    """在全局岗位会话里发一条消息，按后端 messages 断言 human 落流且岗位有回复。"""
    await pg.goto(BASE + "/manage.html?view=" + view, wait_until="load", timeout=60000)
    await pg.wait_for_selector("#view-body .composer textarea", timeout=30000)
    sess = await run_demand(pg, "role-session-open",
                            {"role": role, "purpose": purpose,
                             "kind": "role", "name": name})
    if track is not None and sess.get("id"):
        track.append(sess["id"])
    text = "E2E %s 业务操作 %d" % (name, int(time.time() * 1000))
    clicked = await pg.evaluate("""text => {
      const ta=document.querySelector('#view-body .composer textarea');
      const b=[...document.querySelectorAll('#view-body .composer-actions sl-button')]
        .find(x => (x.textContent||'').trim() === '发送');
      if (!ta || !b || b.disabled) return false;
      ta.value=text;
      ta.dispatchEvent(new Event('input',{bubbles:true}));
      ta.dispatchEvent(new Event('change',{bubbles:true}));
      ta.dispatchEvent(new Event('sl-input',{bubbles:true}));
      b.click(); return true;
    }""", text)
    if not clicked:
        raise AssertionError("%s 的 composer 不可发送" % view)
    deadline = time.time() + 90
    last = sess
    while time.time() < deadline:
        await pg.wait_for_timeout(1000)
        last = await run_demand(pg, "role-session-open",
                                {"role": role, "purpose": purpose,
                                 "kind": "role", "name": name})
        msgs = last.get("messages") or []
        idx = next((i for i, m in enumerate(msgs)
                    if m.get("role") == "user" and m.get("content") == text), None)
        if idx is None:
            continue
        reply = next((m for m in msgs[idx + 1:]
                      if m.get("role") == "assistant"
                      and (m.get("content") or "").strip()), None)
        if reply and last.get("status") == "idle":
            return {"text": text, "reply": (reply.get("content") or "")[:80],
                    "messages": len(msgs)}
    raise AssertionError("%s 发消息后没有岗位回复: status=%s messages=%s"
                         % (view, last.get("status"), len(last.get("messages") or [])))


async def scenario_business_extra(pg):
    """第二批真实业务操作：项目根、技能生命周期、运维导出、云端/节点会话。

    不拿“页面能打开”充数：项目根要后端写到 project.root，技能要 skills-list
    状态翻转或条目消失，导出要 store.glob 真看到压缩包，云端/节点要会话
    messages 里出现 human 与岗位回复。
    """
    name = "e2e-extra-%d" % int(time.time())
    passed = []
    root_dir = "/tmp/e2e-root-%d" % int(time.time())
    export_name = "e2e-export-%d.zip" % int(time.time())
    skill_source = "e2e-skill-extra-%d" % int(time.time())
    skill_row = None
    role_sessions = []

    async def ok(label, detail=""):
        passed.append(label)
        print("  OK  [%d/10] 补充业务 %s%s" % (len(passed), label,
                                            ("：" + detail) if detail else ""))

    try:
        os.makedirs(root_dir, exist_ok=True)

        # 1/2 项目根：真实保存自定义根，再从弹窗恢复系统默认目录。
        await create_project(pg, name)
        await open_projects(pg)
        await open_project(pg, name)
        await click_head_action(pg, "项目路径")
        await wait_modal(pg, "配置项目路径")
        await fill_modal_and_submit(pg, {"root": root_dir})
        await wait_banner(pg, "项目路径已更新")
        rec = await project_record(pg, name)
        if not rec or rec.get("root") != root_dir:
            raise AssertionError("保存后 project.root 不对: %s" % rec)
        await ok("project-root-save", root_dir)

        await click_head_action(pg, "项目路径")
        await wait_modal(pg, "配置项目路径")
        await fill_modal_and_submit(pg, {"root": ""})
        await wait_banner(pg, "项目路径已更新")
        rec = await project_record(pg, name)
        if not rec or rec.get("root"):
            raise AssertionError("恢复默认后 project.root 仍有值: %s" % rec)
        await assert_default_root_visible(pg)
        await ok("project-root-default")

        # 3/4/5/6 技能：新建拆解 → 禁用 → 启用 → 卸载；每次状态从 skills-list 核对。
        await open_view(pg, "skills")
        await click_head_action(pg, "新建拆解")
        await wait_modal(pg, "拆解 Skill.md 包")
        skill_md = ("---\nname: E2E拆解员%d\ndescription: E2E 技能生命周期夹具\n"
                    "tools: [skill_audit]\n---\n\n# E2E\n只用于浏览器业务用例。"
                    % int(time.time()))
        await fill_modal_and_submit(pg, {"source": skill_source,
                                         "skill_md": skill_md})
        deadline = time.time() + 60
        while time.time() < deadline:
            await pg.wait_for_timeout(1000)
            skill_row = await skill_item(pg, skill_source)
            if skill_row:
                break
        if not skill_row or skill_row.get("status") != "enabled":
            raise AssertionError("新建拆解后技能未启用: %s" % skill_row)
        await pg.wait_for_function(
            "s => [...document.querySelectorAll('#view-body .pcard')]"
            ".some(c => (c.innerText||'').includes(s))",
            arg=skill_source, timeout=20000)
        await ok("skill-create", skill_source)

        clicked = await skill_button(pg, skill_source, "禁用")
        if clicked != "ok":
            raise AssertionError("技能禁用按钮不可用: %s" % clicked)
        await wait_skill_status(pg, skill_source, "disabled")
        await ok("skill-disable")

        clicked = await skill_button(pg, skill_source, "启用")
        if clicked != "ok":
            raise AssertionError("技能启用按钮不可用: %s" % clicked)
        await wait_skill_status(pg, skill_source, "enabled")
        await ok("skill-enable")

        clicked = await skill_button(pg, skill_source, "卸载")
        if clicked != "ok":
            raise AssertionError("技能卸载按钮不可用: %s" % clicked)
        await wait_skill_status(pg, skill_source, "gone")
        skill_row = None
        await ok("skill-uninstall")

        # 7 运维扫停滞：真实触发 ticket-stall-scan，页面提示扫描完成。
        await open_view(pg, "ops")
        await click_head_action(pg, "扫停滞")
        await wait_banner(pg, "扫描完成", timeout=40000)
        await ok("ops-scan")

        # 8 运维导出：走真实弹窗提交，store.glob 看到刚压出来的包。
        await click_head_action(pg, "导出数据")
        await wait_modal(pg, "导出模块数据")
        await fill_modal_and_submit(pg, {"name": export_name})
        await wait_banner(pg, "已导出", timeout=40000)
        glob_text = await pg.evaluate("""async name => {
          const r=await fetch('/api/rpc/store/glob', {method:'POST',
            headers:headers(), body:yamlBody({module:'agent_common/ops',
            pattern:'exports/'+name})});
          return await r.text();
        }""", export_name)
        if export_name not in glob_text:
            raise AssertionError("导出后 store.glob 看不到文件: %s" % glob_text[:300])
        await ok("ops-export", export_name)

        # 9/10 云端与节点：全局岗位会话里真发消息，再按 messages 等岗位回复。
        cloud = await send_role_chat(pg, "cloud", "cloud-configurer",
                                     "cloud-config", "云端配置者",
                                     track=role_sessions)
        await ok("cloud-send", "消息 %s→%s" % (cloud["text"], cloud["reply"]))
        node = await send_role_chat(pg, "node-chat", "node-configurer",
                                    "node-config", "节点配置者",
                                    track=role_sessions)
        await ok("node-send", "消息 %s→%s" % (node["text"], node["reply"]))

        if len(passed) != 10:
            raise AssertionError("补充业务用例数不是 10：%s" % passed)
        return {"project": name, "cases": len(passed)}
    finally:
        for sid in role_sessions:
            try:
                await run_demand(pg, "session-destroy", {"id": sid})
            except Exception:
                pass
        if skill_row:
            try:
                await run_demand(pg, "skill-uninstall", {"id": skill_row["id"]})
            except Exception:
                pass
        try:
            await pg.evaluate("""async name => {
              await fetch('/api/rpc/store/remove', {method:'POST',
                headers:headers(), body:yamlBody({module:'agent_common/ops',
                path:'exports/'+name})});
            }""", export_name)
        except Exception:
            pass
        try:
            import shutil
            shutil.rmtree(root_dir, ignore_errors=True)
        except Exception:
            pass
        await cleanup(pg, name)


def _ts(value):
    """时间点统一成 epoch 秒：后端对外是 +08:00 ISO，老断言按 epoch 比。"""
    if value in (None, ""):
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    import datetime
    return datetime.datetime.fromisoformat(str(value)).timestamp()


def _iso_in(seconds):
    """相对当前 UTC 的 ISO 时刻：浏览器侧定时器表达式要显式给未来时间。"""
    import datetime
    return (datetime.datetime.now(datetime.timezone.utc)
            + datetime.timedelta(seconds=seconds)).isoformat()


async def main() -> int:
    global BASE
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default=BASE)
    ap.add_argument("--scenario", choices=("project", "ticket", "ticket-multi",
                                           "archive-guard", "ticket-rounds",
                                           "timer-ui", "roles-dom", "console-nav",
                                           "business",
                                           "business-extra",
                                           "views", "all"),
                            default="all")
    args = ap.parse_args()
    BASE = args.base.rstrip("/")
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        c, pg = await new_page(b)
        pg.on("dialog", lambda d: asyncio.create_task(d.accept()))
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        try:
            if args.scenario in ("project", "all"):
                out = await scenario_project(pg)
                print("  OK  项目 E2E：新建→改名→归档→删除 %s" % out["name"])
            if args.scenario in ("ticket", "all"):
                out = await scenario_ticket(pg)
                print("  OK  工单 E2E：建单→发消息→PM 回复→结单→项目归档→删除 %s %s"
                      "（消息 %s→%s，会话成员 %s）"
                      % (out["name"], out["ticket"], out["before"], out["after"]["n"],
                         out["after"]["roles"]))
            if args.scenario in ("archive-guard", "all"):
                out = await scenario_archive_guard(pg)
                print("  OK  归档只读 E2E：归档后新建工单入口不可用 %s %s"
                      % (out["name"], out["button"]))
            if args.scenario in ("ticket-multi", "all"):
                out = await scenario_ticket_multi(pg)
                print("  OK  多轮工单 E2E：两轮追问→逐轮收口→结单→归档→删除 %s %s（消息 %s）"
                      % (out["name"], out["ticket"], out["messages"]))
            if args.scenario in ("ticket-rounds", "all"):
                out = await scenario_ticket_rounds(pg)
                print("  OK  两轮追问 E2E：同单连发两轮→逐轮收口→composer 回可用→结单只读 %s %s（消息 %s）"
                      % (out["name"], out["ticket"], out["messages"]))
            if args.scenario in ("timer-ui", "all"):
                out = await scenario_timer_ui(pg)
                print("  OK  定时器页面 E2E：改表达式→暂停→恢复→删除 %s %s（禁用门槛成立）"
                      % (out["project"], out["timer"]))
            if args.scenario in ("roles-dom", "all"):
                out = await scenario_roles_dom(pg)
                print("  OK  多岗位渲染 E2E：PM→派开发→两路各自署名→成员卡可见→结单 %s %s"
                      "（成员 %s，PM %s，开发 %s）"
                      % (out["name"], out["ticket"], out["members"], out["pm"],
                         out["developer"]))
            if args.scenario in ("console-nav", "all"):
                out = await scenario_console_nav(pg)
                print("  OK  控制台导航 E2E：主导航 %d 个叶子逐项点击落点正确，退役/未知直链可解释回退 %s"
                      % (out["nav_visited"], out["keys"]))
            if args.scenario in ("business", "all"):
                out = await scenario_business(pg)
                print("  OK  二十业务操作 E2E：20/20 按钮/表单真实操作与后端状态断言全部成立 %s %s"
                      % (out["project"], out["ticket"]))
            if args.scenario in ("business-extra", "all"):
                out = await scenario_business_extra(pg)
                print("  OK  补充业务操作 E2E：10/10 项目根/技能/运维/云端/节点真实操作成立 %s"
                      % out["project"])
            if args.scenario in ("views", "all"):
                out = await scenario_views(pg)
                print("  OK  二十视图 E2E：20/20 页面标题、关键区块、缺参兜底与移动端全部成立 %s %s"
                      % (out["project"], out["ticket"]))
            if errs:
                print("  FAIL 页面 JS 异常: %s" % errs)
                return 1
            return 0
        except Exception as exc:
            print("  FAIL %s" % exc)
            if os.environ.get("E2E_TRACE"):
                import traceback
                traceback.print_exc()
            if args.scenario in ("ticket-rounds", "all"):
                out = await scenario_ticket_rounds(pg)
                print("  OK  两轮追问 E2E：同单连发两轮→逐轮收口→composer 回可用→结单只读 %s %s（消息 %s）"
                      % (out["name"], out["ticket"], out["messages"]))
            if args.scenario in ("timer-ui", "all"):
                out = await scenario_timer_ui(pg)
                print("  OK  定时器页面 E2E：改表达式→暂停→恢复→删除 %s %s（禁用门槛成立）"
                      % (out["project"], out["timer"]))
            if args.scenario in ("roles-dom", "all"):
                out = await scenario_roles_dom(pg)
                print("  OK  多岗位渲染 E2E：PM→派开发→两路各自署名→成员卡可见→结单 %s %s"
                      "（成员 %s，PM %s，开发 %s）"
                      % (out["name"], out["ticket"], out["members"], out["pm"],
                         out["developer"]))
            if errs:
                print("  FAIL 页面 JS 异常: %s" % errs)
            return 1
        finally:
            await b.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
