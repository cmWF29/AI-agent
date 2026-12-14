/* app：基础设施 + 路由（不认识业务，只认传输与视图规格）
   这一层只认传输与渲染，不认识任何业务名词：
   - run()：按名跑一条需求
   - fill()/ref()：把规格里的取值表达式解析成实际数据
   - execute()：唯一的动作出口，动作 = 规格里写着的 demand / view / modal
*/
async function readYaml(resp){return jsyaml.load(await resp.text())||{};}
function yamlBody(o){return jsyaml.dump(o,{flowLevel:Infinity,noRefs:true,sortKeys:false});}
const $ = (id) => document.getElementById(id);

/* ---- 外壳词表：页面上所有"看得见的字"与配色都由后端下发（console-shell），
   这里只留空壳兜底，保证后端没给时页面还能起来，不存第二份业务。 ---- */
let UI = {};                 // 固定文案（空态、按钮、提示）
let BRAND = {};              // 品牌与浏览器标题
let ROLE_COLORS = {};        // 角色 -> 配色
let ROLE_LABELS = {};        // 角色 -> 称呼
let ROLE_PALETTE = [];       // 未登记角色的回退色板
let FIELD_LABELS = {};       // 工具结果字段 -> 显示名
let FIELD_ORDER = [];        // 字段展示顺序
let STATUS_META = { busy: [], offline: [], labels: {} };

function uiText(key, ...args) {
  let s = UI[key];
  if (s == null) return "";
  return String(s).replace(/\{\}/g, () => (args.length ? String(args.shift()) : ""));
}
function roleLabel(role) { return ROLE_LABELS[role] || role || ""; }

function applyShell(shell) {
  shell = shell || {};
  UI = shell.ui || {};
  BRAND = shell.brand || {};
  const roles = shell.roles || {};
  ROLE_COLORS = roles.colors || {};
  ROLE_LABELS = roles.labels || {};
  ROLE_PALETTE = roles.palette || [];
  const fields = shell.fields || {};
  FIELD_LABELS = fields.labels || {};
  FIELD_ORDER = fields.order || [];
  const st = shell.status || {};
  STATUS_META = { busy: st.busy || [], offline: st.offline || [], labels: st.labels || {} };
  if (typeof setClickMachine === "function") setClickMachine(shell.click_machine);
  // 静态外壳：品牌、标题、固定按钮与 aria 文案
  document.title = BRAND.title || document.title;
  document.querySelectorAll("[data-ui]").forEach((el) => {
    const txt = uiText(el.dataset.ui);
    if (txt) el.textContent = txt;
  });
  document.querySelectorAll("[data-ui-title]").forEach((el) => {
    const txt = uiText(el.dataset.uiTitle);
    if (txt) el.title = txt;
  });
  document.querySelectorAll("[data-ui-aria]").forEach((el) => {
    const txt = uiText(el.dataset.uiAria);
    if (!txt) return;
    el.setAttribute("aria-label", txt);
    if (el.tagName === "SL-ICON-BUTTON") el.label = txt;   // 图标按钮的可点名走内部按钮
  });
  document.querySelectorAll("[data-brand]").forEach((el) => {
    const txt = BRAND[el.dataset.brand];
    if (txt != null) el.textContent = txt;
  });
}
function readCookie(name) {
  const m = document.cookie.match(new RegExp("(?:^|; )" + name + "=([^;]*)"));
  return m ? decodeURIComponent(m[1]) : "";
}
const token = () => localStorage.getItem("ai_new_token") || readCookie("hive_token") || "";
function clearToken() {
  localStorage.removeItem("ai_new_token");
  sessionStorage.removeItem("hive.token");
  document.cookie = "hive_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT";
}
function headers() {
  const h = { "Content-Type": "application/yaml" };
  if (token()) h["X-Auth-Token"] = token();
  return h;
}
function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"]/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

// 轻量 Markdown 渲染：先整体转义杜绝原始 HTML 注入，再在安全文本上解析基础语法
// 支持：标题(#/##/###)、加粗、斜体、行内代码、有序/无序列表、链接(http/https/相对路径)、软换行。
function renderMarkdown(text) {
  const raw = String(text == null ? "" : text);
  if (!raw.trim()) return "";
  let s = esc(raw);
  // 抽出行内代码占位保护，避免代码内的 * _ ` 被当作语法解析
  const codes = [];
  s = s.replace(/`([^`]+)`/g, (_, c) => { codes.push(c); return "\u0000" + (codes.length - 1) + "\u0000"; });

  const inline = (t) => t
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>")
    .replace(/\[([^\]]+)\]\((https?:[^)\s]+|\/[^)\s]*)\)/g,
      '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');

  const lines = s.split(/\r?\n/);
  const out = [];
  let list = null;
  let para = [];
  const closeList = () => { if (list) { out.push(`</${list}>`); list = null; } };
  const flushPara = () => { if (para.length) { out.push(`<p>${para.join("<br>")}</p>`); para = []; } };
  // 表格按行切成单元格；首尾竖线可有可无，转义已做过，单元格走 inline 解析
  const cellsOf = (line) => {
    let t = String(line).trim();
    if (t.startsWith("|")) t = t.slice(1);
    if (t.endsWith("|")) t = t.slice(0, -1);
    return t.split("|").map((c) => c.trim());
  };
  const isTableHead = (line, next) => /\|/.test(line) &&
    /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(next || "");

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    let m;
    if (/^\s*```/.test(line)) {
      // 代码块：三反引号到闭合行原样收进 pre，避免模型给的代码被拆成段落
      flushPara(); closeList();
      const buf = [];
      i += 1;
      while (i < lines.length && !/^\s*```/.test(lines[i])) { buf.push(lines[i]); i += 1; }
      out.push(`<pre class="md-code"><code>${buf.join("\n")}</code></pre>`);
      continue;
    }
    if (isTableHead(line, lines[i + 1])) {
      flushPara(); closeList();
      const head = cellsOf(line);
      const rows = [];
      i += 2;
      while (i < lines.length && /\|/.test(lines[i]) && lines[i].trim()) { rows.push(cellsOf(lines[i])); i += 1; }
      i -= 1;
      const th = head.map((c) => `<th>${inline(c)}</th>`).join("");
      const tb = rows.map((r) => `<tr>${head.map((_, k) => `<td>${inline(r[k] == null ? "" : r[k])}</td>`).join("")}</tr>`).join("");
      out.push(`<div class="md-table"><table><thead><tr>${th}</tr></thead><tbody>${tb}</tbody></table></div>`);
      continue;
    }
    if (/^\s*#{1,3}\s+/.test(line)) {
      flushPara(); closeList();
      out.push(`<h5>${inline(line.replace(/^\s*#{1,3}\s+/, ""))}</h5>`);
    } else if ((m = line.match(/^\s*[-*]\s+(.*)$/))) {
      flushPara();
      if (list !== "ul") { closeList(); list = "ul"; out.push("<ul>"); }
      out.push(`<li>${inline(m[1])}</li>`);
    } else if ((m = line.match(/^\s*\d+[.)]\s+(.*)$/))) {
      flushPara();
      if (list !== "ol") { closeList(); list = "ol"; out.push("<ol>"); }
      out.push(`<li>${inline(m[1])}</li>`);
    } else if (!line.trim()) {
      flushPara(); closeList();
    } else {
      para.push(inline(line));
    }
  }
  flushPara(); closeList();

  let html = out.join("");
  html = html.replace(/\u0000(\d+)\u0000/g, (_, i) => `<code>${codes[+i]}</code>`);
  return html;
}

async function run(demand, input) {
  let resp, body;
  try {
    resp = await fetch("/api/rpc/demand_engine/run", {
      method: "POST", headers: headers(),
      body: yamlBody({ id: demand, input: input || {} })
    });
    body = await readYaml(resp).catch(() => ({ ok: false, error: uiText("bad_yaml"), code: "bad_yaml" }));
  } catch (e) {
    throw Object.assign(new Error(uiText("net_fail", e.message)), { status: 0, code: "network" });
  }
  if (!body.ok) {
    if (resp.status === 401 || body.code === "unauthorized") { clearToken(); location.href = "/login.html"; return; }
    throw Object.assign(new Error(body.error || ("HTTP " + resp.status)),
      { status: resp.status, code: body.code });
  }
  const inner = (body.result && body.result.result) || {};
  if (inner && inner.ok === false) {
    if (resp.status === 401 || inner.code === "unauthorized") { clearToken(); location.href = "/login.html"; return; }
    throw Object.assign(new Error(inner.error || inner.code || uiText("demand_fail")),
      { status: resp.status, code: inner.code });
  }
  return inner;
}

/* 同层多条需求一次往返：跨公网一条一个 RTT，翻一页发四五条就是四五次等待。
   calls = [{id, input}]；返回按顺序的 [{ok, data, error}]，单条失败不拖垮同批。 */
async function runBatch(calls) {
  let resp, body;
  try {
    resp = await fetch("/api/rpc/demand_engine/batch", {
      method: "POST", headers: headers(),
      body: yamlBody({ calls: calls.map((c) => ({ id: c.id, input: c.input || {} })) })
    });
    body = await readYaml(resp).catch(() => ({ ok: false, error: uiText("bad_yaml"), code: "bad_yaml" }));
  } catch (e) {
    throw Object.assign(new Error(uiText("net_fail", e.message)), { status: 0, code: "network" });
  }
  if (!body.ok) {
    if (resp.status === 401 || body.code === "unauthorized") { clearToken(); location.href = "/login.html"; return []; }
    throw Object.assign(new Error(body.error || ("HTTP " + resp.status)),
      { status: resp.status, code: body.code });
  }
  // /batch 直接回 {items}；/run 会多套一层 result.result，两种形状都认
  const payload = body.result || {};
  const items = payload.items || ((payload.result || {}).items) || [];
  return calls.map((c, i) => {
    const it = items[i] || {};
    const inner = (it.result && it.result.result) || {};
    if (!it.ok) return { ok: false, data: {}, error: it.error || uiText("demand_fail") };
    if (inner && inner.ok === false) return { ok: false, data: {}, error: inner.error || inner.code || uiText("demand_fail") };
    return { ok: true, data: inner || {} };
  });
}

let BANNER_TIMER = null;
/* 横幅：msg 为空即清空。带 autoMs 时定时自动收起，
   且上一次的定时器必须先清掉——否则旧定时器会把新横幅提前抹掉（复制成功/失败会连着弹）。 */
function banner(msg, kind, autoMs) {
  const el = $("banner");
  if (BANNER_TIMER) { clearTimeout(BANNER_TIMER); BANNER_TIMER = null; }
  if (!msg) { el.style.display = "none"; el.textContent = ""; el.className = ""; return; }
  el.className = kind === "ok" ? "ok" : (kind === "info" ? "info" : "err");
  el.textContent = msg;
  el.style.display = "block";  // 行内样式优先级最高，隐藏后必须显式改回来
  if (autoMs > 0) BANNER_TIMER = setTimeout(() => banner(""), autoMs);
}

/* 一键复制的剪贴板出口：优先异步 Clipboard API，不可用/被拒时退回 execCommand 选区复制。
   两条路都失败就返回 false（调用方负责提示手动选择），这里不抛错、不弹异常。 */
function copyText(text) {
  const s = String(text == null ? "" : text);
  const fallback = () => {
    try {
      const ta = document.createElement("textarea");
      ta.value = s;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.top = "-1000px";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      ta.setSelectionRange(0, s.length);
      const ok = document.execCommand && document.execCommand("copy");
      document.body.removeChild(ta);
      return !!ok;
    } catch (e) { return false; }
  };
  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      // 非安全上下文（http 内网）或权限被拒时 writeText 会 reject：接住再走回退
      return navigator.clipboard.writeText(s).then(() => true, fallback);
    }
  } catch (e) { /* 取剪贴板对象本身抛错（老浏览器/被策略拦）也走回退 */ }
  return Promise.resolve(fallback());
}
function gateMessage(err) {
  if (err && (err.status === 401 || err.code === "unauthorized")) return uiText("gate_expired");
  return (err && err.message) || uiText("gate_fail");
}
function when(ts) {
  if (!ts) return "—";
  const d = typeof ts === "number" ? new Date(ts * 1000) : new Date(ts);
  if (isNaN(d.getTime()) || d.getFullYear() < 2000) return "—";
  return d.toLocaleString("zh-CN", { year: "numeric", month: "2-digit", day: "2-digit",
                                     hour: "2-digit", minute: "2-digit" });
}


/* ---- 路由与视图 ---- */
let VIEWS = {}, FORMS = {}, state = { view: "" };
let ACTS = new Map(), ACT_SEQ = 0, FILTER = null, modalSubmit = null, MODAL_CTX = null;

function viewSpec(view) { return VIEWS[view] || {}; }
function viewParams(view) { return viewSpec(view).params || []; }
function defaultView() {
  const keys = Object.keys(VIEWS);
  const marked = keys.find((k) => VIEWS[k] && VIEWS[k].default);
  return marked || keys[0] || "";
}
/* URL 只由规格驱动：视图声明 params，前端不认识任何具体视图名。 */
function qsOf(s) {
  const q = new URLSearchParams();
  const ps = viewParams(s.view);
  const isDefault = s.view === defaultView() && !ps.some((p) => s[p]);
  if (!isDefault) q.set("view", s.view);
  for (const p of ps) { const v = s[p]; if (v != null && v !== "") q.set(p, v); }
  const str = q.toString();
  return str ? "/manage.html?" + str : "/manage.html";
}
function parseURL() {
  const q = new URLSearchParams(location.search);
  const v = q.get("view") || "";
  if (v && VIEWS[v]) {
    const s = { view: v };
    for (const p of viewParams(v)) s[p] = q.get(p) || "";
    return s;
  }
  // 旧链接兼容：挑"参数匹配最全"的视图（参数多的优先），不写死视图名。
  let best = null;
  for (const k of Object.keys(VIEWS)) {
    const ps = viewParams(k);
    if (!ps.length) continue;
    const got = ps.filter((p) => q.get(p));
    if (got.length === ps.length && (!best || ps.length > best.n)) best = { k, n: ps.length };
  }
  if (best) {
    const s = { view: best.k };
    for (const p of viewParams(best.k)) s[p] = q.get(p) || "";
    return s;
  }
  return { view: defaultView() };
}
function stashPage() {
  // 离开前把当前页的滚动位置与最新 DOM 存回实例：回来时连滚到哪儿都一样
  const p = PAGE_KEEP.get(keepKey(state));
  if (!p) return;
  const scroll = document.querySelector("#view-body .view-scroll");
  if (scroll) p.scroll = scroll.scrollTop;
  const body = $("view-body");
  if (body) p.html = body.innerHTML;
}

async function go(next, push) {
  stashPage();
  state = next;
  if (push) history.pushState(next, "", qsOf(next));
  // reload:true 是"刚写完的东西必须立刻看得见"：不走实例缓存，直接重取这一页
  const key = keepKey(next);
  if (next.reload) PAGE_KEEP.delete(key);
  const kept = PAGE_KEEP.get(key);
  if (kept && !kept.stale) { restorePage(kept); return; }
  await render().catch((err) => banner(gateMessage(err), "err"));
}

async function boot() {
  // 整页一次往返：服务端按视图规格把依赖算完、并发跑完，连外壳与视图清单一起回。
  // 前端只带 URL 上的参数，不知道这一页要几份数据、谁依赖谁。
  const q = new URLSearchParams(location.search);
  const params = {}; q.forEach((v, k) => { if (k !== "view") params[k] = v; });
  let page = {}, shell = {};
  try { page = await resolvePage(q.get("view") || "", params, true); }
  catch (err) { if (err && err.status === 401) return; page = {}; }
  if (page.views && page.views.length) {
    shell = page.shell || {};
    adoptViews(page.views);
  } else {
    // 兜底：视图名不认识或没回清单时，退回"外壳 + 清单"两件一起取
    const [viewsRes, shellRes] = await runBatch([
      { id: "views-list", input: {} }, { id: "console-shell", input: {} }]);
    if (!viewsRes.ok) throw new Error(viewsRes.error || uiText("no_views"));
    shell = shellRes.ok ? shellRes.data : {};
    adoptViews(viewsRes.data);
  }
  if (page.spec && page.spec.key) adoptViews([{ view: page.spec }]);
  applyShell(shell);
  renderMenus((shell && shell.menus && shell.menus.length) ? shell.menus : menusFromViews());
  // 退役视图与未知视图都不许静默回首页：地址保留，原地给一张说明卡（HTTP 仍是 200）。
  if (page && (page.retired || page.unknown)) {
    renderViewNotice(page);
    mountAuthBanner();
    return;
  }
  state = parseURL();
  let pre = page || null;
  if (page && page.view && state.view !== page.view) {
    // 服务端已经退回默认页（链接里的视图不认识）：同一次往返的数据就是这页的，
    // 把地址改成它，直接渲染，不再补第二次取数。
    state = Object.assign({}, state, { view: page.view });
    history.replaceState(state, "", qsOf(state));
  } else if (q.get("view") && !VIEWS[q.get("view")]) {
    history.replaceState(state, "", qsOf(state));   // 地址里的视图不认识：换成真实页，别留死链
  }
  await render({ pre });
  mountAuthBanner();
  openInvalidate();
}
/* 视图不可达的两种说明卡：退役（给替代入口）与未知（给回首页）。
   文案与替代入口都由后端下发，前端不内置视图名，也不猜"应该去哪一页"。 */
function renderViewNotice(page) {
  const host = $("view-body");
  if (!host) return;
  const retired = page.retired || null;
  const key = String((retired && retired.key) || page.view || "");
  const title = retired ? "该视图已退役" : "未知视图";
  const why = retired
    ? [retired.reason, retired.migration].filter(Boolean).join(" ")
    : `地址里的 view=${key} 不存在，可能是链接写错或版本不同步。`;
  const alt = retired && retired.alternative
    ? { view: retired.alternative, label: retired.alternative_label || retired.alternative }
    : { view: defaultView(), label: "回到首页" };
  const href = qsOf({ view: alt.view });
  host.innerHTML = `<div class="empty-card" data-notice="${retired ? "retired" : "unknown"}">
    <div class="empty"><span class="empty-mark">—</span>
      <strong>${esc(title)}</strong>
      <p>${esc(why)}</p>
      <a class="empty-act empty-link" href="${esc(href)}" data-nav="${esc(alt.view)}">替代入口：${esc(alt.label)}</a>
    </div></div>`;
  banner(`${title}：${key}`, "warn");
}

function adoptViews(items) {
  for (const it of items || []) {
    const v = it && it.view;
    if (!v) continue;
    // 表单目录没有 key：先收表单，再决定要不要当视图注册。
    if (v.labels) Object.assign(LABELS, v.labels);
    for (const f of v.forms || []) FORMS[f.id] = f;
    if (!v.key) continue;
    // 目录只回瘦身规格，当前页才回完整规格：局部补取时不能让瘦身版把
    // 已加载的 actions/sections 覆盖没了，否则页头会突然只剩标题。
    const prev = VIEWS[v.key];
    VIEWS[v.key] = prev ? Object.assign({}, prev, v) : v;
  }
  if (!Object.keys(VIEWS).length) throw new Error(uiText("no_views") || "没有任何视图规格，页面无法启动");
}
/* 菜单兜底：console-shell 不可用时，直接按视图规格里的 menu 汇总——
   同一份数据换个读法，不额外存清单。 */
function menusFromViews() {
  const out = [];
  for (const k of Object.keys(VIEWS)) {
    const v = VIEWS[k] || {};
    const m = v.menu;
    if (!m) continue;
    const label = m.label || v.heading || k;
    out.push({ key: m.key || v.nav || v.key || k, label,
               short: m.short || label, order: Number(m.order || 100),
               mobile: m.mobile !== false });
  }
  return out.sort((a, b) => a.order - b.order || (a.key < b.key ? -1 : 1));
}

let POLL = null;   // 视图级低频兜底轮询句柄：只在 SSE 断连时兜底，增量靠 SSE 推送
let LAST_STATUS = "";  // 最近一次会话状态
let ES = null;       // 草稿长连接 EventSource
let ES_KEY = "";     // 当前订阅的会话 key
let LAST_CTX = null; // 最近一次渲染 ctx：供 SSE 局部更新取角色等数据
let LAST_DRAFT_RUNNING = false;

function typing() {
  const ta = document.querySelector("#view-body .composer textarea");
  return !!(ta && ta === document.activeElement && (ta.value || "").trim());
}

function schedulePoll(spec) {
  if (POLL) { clearTimeout(POLL); POLL = null; }
  if (!spec || !spec.poll) return;
  // 增量由 SSE 事件推送；这里只保留低频兜底，覆盖长连接断连/极端场景。
  const interval = Math.max(15000, Number(spec.poll) * 5);
  POLL = setTimeout(async () => {
    if (typing()) { schedulePoll(spec); return; }  // 用户正在写，不抢输入
    try { await render({ keepBanner: true }); } catch (e) {}
  }, interval);
}

function closeStream() {
  if (ES) { try { ES.close(); } catch (e) {} ES = null; }
  ES_KEY = "";
}

function applyDraft(snap) {
  const chat = document.querySelector("#view-body .chat");
  if (!chat) return;
  const roles = (LAST_CTX && LAST_CTX.data && LAST_CTX.data.thread && LAST_CTX.data.thread.members) || [];
  const was = LAST_DRAFT_RUNNING;
  const running = !!(snap && snap.running);
  const txt = String((snap && snap.text) || "");
  LAST_DRAFT_RUNNING = running;
  const existing = chat.querySelector(".draft-bubble");
  if (running && txt.trim()) {
    const html = draftBubbleHtml({ text: txt, running: true }, roles);
    if (existing) existing.outerHTML = html;
    else chat.insertAdjacentHTML("beforeend", html);
  } else {
    if (existing) existing.remove();
    if (was && !running) { render({ keepBanner: true }); }  // 定稿落盘：整页拉新消息
  }
}

function openStream(key) {
  if (!key) { closeStream(); return; }
  if (ES && ES_KEY === key) return;
  closeStream();
  ES_KEY = String(key);
  const q = new URLSearchParams({ key: ES_KEY, token: token() });
  ES = new EventSource("/api/sse/runtime/stream_events?" + q.toString());
  ES.onmessage = (ev) => {
    let snap;
    try { snap = jsyaml.load(ev.data) || {}; } catch (e) { return; }
    applyDraft(snap);
  };
  ES.onerror = () => { /* 浏览器自动重连；低频兜底轮询仍在 */ };
}

/* 整页取数：只报"看哪一页、什么参数"，依赖分层与并发都在服务端按视图规格做。
   前端不再猜哪份数据依赖哪份——那本来就不是前端该有的业务知识。 */
async function resolvePage(view, params, wantShell, only) {
  let resp, body;
  try {
    resp = await fetch("/api/rpc/demand_engine/resolve", {
      method: "POST", headers: headers(),
      body: yamlBody({ view: view || "", params: params || {}, shell: !!wantShell, only: only || [] })
    });
    body = await readYaml(resp).catch(() => ({ ok: false, error: uiText("bad_yaml"), code: "bad_yaml" }));
  } catch (e) {
    throw Object.assign(new Error(uiText("net_fail", e.message)), { status: 0, code: "network" });
  }
  if (!body.ok) {
    if (resp.status === 401 || body.code === "unauthorized") { clearToken(); location.href = "/login.html"; return {}; }
    throw Object.assign(new Error(body.error || ("HTTP " + resp.status)),
      { status: resp.status, code: body.code });
  }
  const p = body.result || {};
  return p.result || p;   // 兼容多套一层
}

/* 按需求 id 取一小段数据：树分组展开时才拉这一组的 119 条，不把 505 条塞进首屏。 */
async function runDemandId(id, input) {
  const resp = await fetch("/api/rpc/demand_engine/run", {
    method: "POST", headers: headers(),
    body: yamlBody({ id: id, input: input || {} })
  });
  const body = await readYaml(resp).catch(() => ({ ok: false }));
  const p = body.result || {};
  return p.result || p;
}

/* 秘书队列状态机：只读调用平台 secretary.status，渲染状态枚举与合法迁移。
   失败 / 非 ok / 无状态枚举时整块隐藏，不报错、不弹窗、不留错误横幅。 */
async function mountSecretaryStatus(ctx) {
  const host = $("view-body");
  let box = document.getElementById("secretary-status");
  if (state.view !== "secretary-info" || !state.project) { if (box) box.hidden = true; return; }
  const qc = (((ctx || {}).data || {}).queue || {}).counts || {};
  if (!qc.pending && !qc.processing && !qc.merged && !qc.discarded) {
    if (box) box.hidden = true;
    return;
  }
  let res = null;
  try {
    const resp = await fetch("/api/rpc/secretary/status", {
      method: "POST", headers: headers(),
      body: yamlBody({ project: state.project })
    });
    const body = await readYaml(resp).catch(() => ({ ok: false }));
    res = body.result || body;
    if (!body.ok || !res || !Array.isArray(res.statuses) || !res.statuses.length) {
      if (box) box.hidden = true;
      return;
    }
  } catch (e) {
    if (box) box.hidden = true;
    return;
  }
  if (!box) {
    box = document.createElement("aside");
    box.id = "secretary-status";
    box.className = "side-card";
    host.appendChild(box);
  }
  const name = (st) => LABELS[st] || st;
  const rows = res.statuses.map((st) => {
    const nexts = (res.transitions && res.transitions[st]) || [];
    const nextTxt = nexts.length ? nexts.map(name).join(" · ") : "—";
    return `<div class="kv"><span>${esc(name(st))}</span><div>${esc(nextTxt)}</div></div>`;
  }).join("");
  box.hidden = false;
  box.innerHTML = `<h3>${esc(uiText("secretary_status_title") || "队列状态")}</h3>${rows}`;
}

/* 直连模块只读路由：不走需求 id，外壳不存第二份需求清单；取数失败由调用方兜底空态。 */
async function rpcDirect(route) {
  const resp = await fetch("/api/rpc/" + route.replace(".", "/"), {
    method: "POST", headers: headers(), body: yamlBody({})
  });
  const body = await readYaml(resp).catch(() => ({ ok: false }));
  return body.result || body || {};
}

/* 云端通道只读区块：运维页展示提供方、连通状态、最近同步与校验结果。
   取数走 cloud 模块既有路由；未接入、缺字段或取数失败时渲染空态，不报错、不弹窗。 */
async function mountCloudChannel(ctx) {
  const host = $("view-body");
  if (!host) return;
  let box = document.getElementById("cloud-channel");
  if (state.view !== "ops") { if (box) box.hidden = true; return; }
  let status = null, providers = null;
  try {
    status = await rpcDirect("cloud.status");
    providers = await rpcDirect("cloud.providers");
  } catch (e) { status = null; providers = null; }
  if (!box) {
    box = document.createElement("aside");
    box.id = "cloud-channel";
    box.className = "side-card";
    host.appendChild(box);
  }
  const profile = (status && status.profile) || {};
  const lastRun = (status && status.last_run) || {};
  const firstProvider = (providers && providers.items && providers.items[0]) || {};
  const provider = profile.provider || profile.name || firstProvider.provider || firstProvider.name || "";
  const configured = !!(status && status.profile);  // 云端状态顶层已由 profile 表达（configured 键已删）
  const conn = configured ? "已配置" : "未接入";
  const lastSync = lastRun.at ? when(lastRun.at) : "—";
  const verify = lastRun.state || lastRun.reason || "—";
  const kv = (label, val) => `<div class="kv"><span>${esc(label)}</span><div>${esc(val)}</div></div>`;
  const title = uiText("cloud_channel_title") || "云端通道";
  if (!configured && !provider) {
    box.hidden = false;
    box.innerHTML = `<h3>${esc(title)}</h3><div class="muted">${esc(uiText("cloud_channel_empty") || "未接入云端通道")}</div>`;
    return;
  }
  box.hidden = false;
  box.innerHTML = `<h3>${esc(title)}</h3>` +
    kv("提供方", provider || "—") + kv("连通状态", conn) +
    kv("最近同步", lastSync) + kv("校验结果", verify);
}

/* 默认口令横幅：启动读一次账号状态；仍是默认/空口令时顶部横幅提示改密，取数失败不阻塞页面。 */
async function mountAuthBanner() {
  try {
    const me = await rpcDirect("auth.status");
    if (me && me.default_password && me.warning) banner(me.warning, "err");
  } catch (e) { /* 静默：不拿账号状态拦正常使用 */ }
}

/* 局部/整页重渲染会重建滚动容器，浏览器把 scrollTop 归零——表现就是「自己跳到最上面」。
   统一记账：渲染前记住每个可滚容器滚到哪、离底多远；渲染后按同类顺序还回去。
   贴底的（离底 ≤ 48px）继续贴底；用户上滑读历史的回到原位，不被打断。 */
const SCROLL_KEEP = "#view-body .view-scroll, #view-body .chat, #view-body .tbl-wrap, " +
  "#view-body .deck-stage, #view-body .flow-map, #drawer .drawer-body, [data-scroll-keep]";
const SCROLL_BOTTOM = 48;
function scrollKeyOf(el) { return el.tagName + "." + ((el.classList && el.classList[0]) || ""); }
function scrollMarks() {
  const out = [], seen = new Map();
  document.querySelectorAll(SCROLL_KEEP).forEach((el) => {
    if (el.scrollHeight <= el.clientHeight + 1) return;    // 不可滚的不记
    const key = scrollKeyOf(el);
    const nth = seen.get(key) || 0; seen.set(key, nth + 1);
    out.push({ key, nth, top: el.scrollTop, bottom: el.scrollHeight - el.scrollTop - el.clientHeight });
  });
  return out;
}
let SCROLL_USER_AT = 0;    // 用户自己滚动过的时刻：复核时让路，不跟手指抢
["pointerdown", "touchmove", "wheel"].forEach((ev) => {
  document.addEventListener(ev, () => { SCROLL_USER_AT = Date.now(); }, { passive: true, capture: true });
});
function scrollRestore(marks) {
  if (!marks || !marks.length) return;
  const find = () => {
    const seen = new Map(), now = new Map();
    document.querySelectorAll(SCROLL_KEEP).forEach((el) => {
      const key = scrollKeyOf(el);
      const nth = seen.get(key) || 0; seen.set(key, nth + 1);
      now.set(key + "#" + nth, el);
    });
    return now;
  };
  const todo = marks.map((m) => ({ m, done: false, want: null, stick: false }));
  let step = 0;
  const apply = () => {
    const now = find();
    let pending = false;
    for (const it of todo) {
      if (it.done) continue;
      const el = now.get(it.m.key + "#" + it.m.nth);
      if (!el || !el.isConnected) { it.done = true; continue; }
      it.stick = it.m.bottom <= SCROLL_BOTTOM;                 // 本来贴底就继续贴底
      const max = Math.max(0, el.scrollHeight - el.clientHeight);
      // 刚换上的节点常常还没撑开：要么完全不可滚，要么只撑到一半（目标位置放不下）。
      // 这时设 scrollTop 会被吞掉/夹小，留到下一轮再设，最多补 4 次。
      if ((max < it.m.top || !max) && step < 4) { pending = true; continue; }
      // 记「期望值」而不是设置后读回的值：浏览器可能当场把位置挪走，读回就成了错的目标
      it.want = it.stick ? max : Math.min(it.m.top, max);
      el.scrollTop = it.want;
      it.done = true;
    }
    if (pending && step < 4) {
      step += 1;
      setTimeout(apply, [0, 50, 150, 400][step] || 400);
    }
  };
  apply();
  // 浏览器重排会按自己的锚点把位置挪走（实测 106 被挪成 30）：隔一帧复核一次，只纠一次
  const verify = () => {
    if (Date.now() - SCROLL_USER_AT < 300) return;             // 用户正在滑，别插手
    const now = find();
    for (const it of todo) {
      if (it.want == null) continue;
      const el = now.get(it.m.key + "#" + it.m.nth);
      if (!el || !el.isConnected) continue;
      const max = Math.max(0, el.scrollHeight - el.clientHeight);   // 内容可能又长高了，目标跟着重算
      const target = it.stick ? max : Math.min(it.m.top, max);
      if (Math.abs(el.scrollTop - target) > 2) el.scrollTop = target;
    }
  };
  requestAnimationFrame(() => setTimeout(verify, 0));
  setTimeout(verify, 160);
}

/* 列表筛选：树按叶子命中回推父组并展开，stack 按整条文本命中；清空后恢复原本的展开态 */
function applyFilter(input) {
  const scope = input.closest("[data-filter-scope]");
  if (!scope) return;
  const q = input.value.trim().toLowerCase();
  const empty = scope.querySelector(".filter-empty");
  const leaves = [...scope.querySelectorAll(".tree-doc")];
  if (scope.classList.contains("tree")) {
    const groups = [...scope.querySelectorAll(".tree-node")];
    // A matching title keeps all its steps visible, while a matching step
    // reveals only its ancestor chain. Clear the query to restore open state.
    for (const group of groups) {
      if (q && !group.dataset.wasOpen) group.dataset.wasOpen = group.open ? "1" : "0";
      const title = group.querySelector(":scope > summary") || group;
      group.hidden = !!q && !title.textContent.toLowerCase().includes(q)
        && !group.parentElement.closest(".tree-node:not([hidden])");
    }
    for (const leaf of leaves) {
      leaf.hidden = !!q && !leaf.textContent.toLowerCase().includes(q)
        && !leaf.closest(".tree-node:not([hidden])");
    }
    for (const group of groups.reverse()) {
      if (q) {
        if (group.querySelector(".tree-doc:not([hidden]), .tree-node:not([hidden])")) group.hidden = false;
        if (!group.hidden) group.open = true;
      } else if (group.dataset.wasOpen) {
        group.open = group.dataset.wasOpen === "1";
        delete group.dataset.wasOpen;
      }
    }
    if (empty) empty.hidden = !q || groups.some(g => !g.hidden) || leaves.some(x => !x.hidden);
    return;
  }
  const items = [...scope.querySelectorAll(".stack-item")];
  items.forEach((el) => { el.hidden = !!q && !el.textContent.toLowerCase().includes(q); });
  const shown = items.filter((x) => !x.hidden).length;
  const bar = scope.querySelector(".stack-bar .muted");
  if (bar) {
    if (!bar.dataset.orig) bar.dataset.orig = bar.textContent;
    bar.textContent = q ? `筛选出 ${shown} / ${items.length} 条` : bar.dataset.orig;
  }
  if (empty) empty.hidden = !q || shown > 0;
}
document.addEventListener("input", (e) => {
  if (e.target && e.target.matches && e.target.matches("[data-list-filter]")) applyFilter(e.target);
});

function missingPageHtml(spec, ctx) {
  // 缺参页不是“坏页面”，是一个需要用户选对象的入口页：先保留页面身份，再说清原因、给一条回去的路。
  const parent = (spec || {}).parent;
  const label = (spec || {}).screen_label || (spec || {}).heading || uiText("need_param");
  const href = parent ? qsOf({ view: parent.view, ...(parent.params || {}) }) : "";
  const go = href ? `<a class="empty-act empty-link primary" href="${esc(href)}">${esc(uiText("back"))}</a>` : "";
  return `<div class="view-head"><div style="min-width:0"><h2>${esc(label)}</h2>
    <div class="desc">先选一个对象，页面才有可读内容</div></div></div>
    <div class="view-scroll"><div class="vsec"><div class="empty missing-page">
    <span class="empty-mark">—</span>
    <strong>${esc(spec.empty_hint || uiText("need_param"))}</strong>
    <p>${esc(uiText("need_param_hint"))}</p>${go}</div></div></div>`;
}

async function render(opts) {
  let spec = VIEWS[state.view] || VIEWS[defaultView()];
  const ctx = { route: state, data: {}, cache: {}, fields: {}, row: null };
  // 缺必填参数的页面（比如直接开 /?view=knowledge-doc）不发请求：
  // 请求必然失败、页面只剩空壳，看起来就是"卡住不动"
  const missing = (spec.require || []).filter((k) => !state[k]);
  if (missing.length) {
    renderCrumb(spec, { route: state, data: {}, cache: {}, fields: {}, row: null });
    $("view-body").innerHTML = missingPageHtml(spec, { route: state, data: {}, cache: {}, fields: {}, row: null });
    openStream("");
    return;
  }
  const pre = opts && opts.pre;
  if (pre && pre.data) {
    ctx.data = pre.data || {};
    ctx.cache = pre.cache || {};
  } else {
    const page = await resolvePage(state.view, state, false);
    // 首屏只带视图目录；当前页完整规格随这一页数据一起回，到这里才并入 VIEWS。
    if (page.spec && page.spec.key) {
      adoptViews([{ view: page.spec }]);
      spec = VIEWS[state.view] || spec;
    }
    ctx.data = page.data || {};
    ctx.cache = page.cache || {};
    if ((page.missing || []).length) {
      $("view-body").innerHTML = missingPageHtml(spec, ctx);
      return;
    }
  }
  if (!(opts && opts.keepBanner)) banner("");
  const draft = (document.querySelector("#view-body .composer textarea") || {}).value || "";
  renderCrumb(spec, ctx);
  const marks = scrollMarks();          // 整页重渲染前记账（15s 兜底轮询走的就是这条）
  // 堆叠牌位也是用户意图：重渲染前记账（展开态/当前在第几张），渲染后按原状恢复
  const deckStates = captureDecks($("view-body"));
  renderView(spec, ctx);
  if (typeof stampCtl === "function") stampCtl(document.querySelector("#view-body"));
  mountSecretaryStatus(ctx);
  mountCloudChannel(ctx);
  scrollRestore(marks);
  restoreDecks(deckStates);
  const ta = document.querySelector("#view-body .composer textarea");
  if (ta && draft) ta.value = draft;   // 轮询重建 DOM 时把用户草稿还回去
  const th = (ctx.data.thread && ctx.data.thread.thread) || {};
  LAST_STATUS = th.status || "";
  LAST_CTX = ctx;
  LAST_DRAFT_RUNNING = !!(ctx.data.draft && ctx.data.draft.running);
  openStream(th.id);
  schedulePoll(spec);
  if (typeof highlightNav === "function") highlightNav();
  // 运维洞察只在运维页重建：整页重渲染会连它的挂点一起换掉，这里补挂
  if (typeof window.opsInsightBoot === "function") window.opsInsightBoot();
  keepPage(ctx);
}

/* ---- 页面保活：每页留一个实例，离开不销毁，回来直接接管 ---- */
/* 堆叠牌位记账/恢复：按"牌所在区块(data-as)"对号，不按下标——归档可能让某个 deck
   退化成普通列表（只剩一张牌），下标会把展开态错配到下一个 deck（曾把已归档组误展开）。 */
function deckKeyOf(d) {
  // 视图里多个区块可能共用同一个 as（如进行中/已归档都吃 tree），as 会撞键；
  // 区块序号(data-sec)来自视图声明的 section 顺序，重渲染前后稳定，才是身份
  const sec = d.closest(".vsec");
  if (!sec) return "#";
  const n = sec.getAttribute("data-sec");
  return n != null ? "s" + n : "as:" + (sec.getAttribute("data-as") || "#");
}
function captureDecks(root) {
  const m = {};
  (root || document).querySelectorAll("[data-deck]").forEach((d) => {
    m[deckKeyOf(d)] = { open: d.dataset.open, pos: d.dataset.pos };
  });
  return m;
}
function restoreDecks(prev) {
  document.querySelectorAll("#view-body [data-deck]").forEach((d) => {
    const s = prev && prev[deckKeyOf(d)];
    if (!s) return;
    const cards = d.querySelectorAll(".deck-stage > .pcard").length;
    if (s.pos && Number(s.pos) < cards) d.dataset.pos = s.pos;
    if (s.open === "1") d.dataset.open = "1";
    // 恢复后必须重排：新 DOM 按收缩态摆好，不重排卡片会压到后面的分组（归档后曾两分组重叠）
    if (typeof deckLayout === "function") deckLayout(d);
  });
}
const PAGE_KEEP = new Map();
const KEEP_MAX = 8;
function keepKey(s) { return qsOf(s || state); }
function keepPage(ctx) {
  const body = $("view-body");
  if (!body) return;
  const scroll = document.querySelector("#view-body .view-scroll");
  const key = keepKey(state);
  PAGE_KEEP.delete(key);
  PAGE_KEEP.set(key, {
    view: state.view, params: Object.assign({}, state),
    html: body.innerHTML, crumb: $("crumb").innerHTML,
    scroll: scroll ? scroll.scrollTop : 0, marks: scrollMarks(), ctx, acts: ACTS
  });
  while (PAGE_KEEP.size > KEEP_MAX) PAGE_KEEP.delete(PAGE_KEEP.keys().next().value);
}
function restorePage(k) {
  DECK_DRAG = null;                       // 上一页没收尾的手势不能带进来
  if (typeof uiTo === "function") uiTo("idle", "keep:restore");
  $("crumb").innerHTML = k.crumb || "";
  $("view-body").innerHTML = k.html;
  // A cached HTML snapshot includes filtered rows but not a live input value.
  document.querySelectorAll(".tree [data-list-filter]").forEach(applyFilter);
  const scroll = document.querySelector("#view-body .view-scroll");
  if (scroll && k.scroll) scroll.scrollTop = k.scroll;
  scrollRestore(k.marks);                  // 聊天内部容器也要回到原位置，不只是整页
  LAST_CTX = k.ctx;
  // 保活页恢复不经过 renderView，IM 版式标记要跟着缓存页一起回来/清掉
  document.body.dataset.presentation = viewSpec(k.view).presentation === "im" ? "im" : "";
  document.body.dataset.view = k.view;
  ACTS = k.acts || new Map();   // 接管这一页自己的绑定表，按钮才点得动
  const th = (k.ctx.data.thread && k.ctx.data.thread.thread) || {};
  LAST_STATUS = th.status || "";
  LAST_DRAFT_RUNNING = !!(k.ctx.data.draft && k.ctx.data.draft.running);
  openStream(th.id);
  schedulePoll(viewSpec(k.view));
  if (typeof mountDecks === "function") mountDecks();
  if (typeof mountGraphs === "function") mountGraphs();
  if (typeof highlightNav === "function") highlightNav();
  banner("");
}

/* ---- 后端失效：只重取受影响的那份数据，只换吃它的那些区块 ---- */
let INV = null, INV_SEQ = 0, INV_TIMER = null, INV_BUSY = false, INV_AT = 0;
const INV_PENDING = new Set();
const INV_AGAIN = new Set();
const INV_MIN_GAP = 1000;   // 同一页面最短补取间隔：写链路抖动不该变成请求风暴
function openInvalidate() {
  if (INV) return;
  const q = new URLSearchParams({ key: "console.invalidate", token: token() });
  try { INV = new EventSource("/api/sse/runtime/stream_events?" + q.toString()); } catch (e) { INV = null; return; }
  INV.onmessage = (ev) => {
    let snap, msg;
    try { snap = jsyaml.load(ev.data) || {}; } catch (e) { return; }
    const rawText = String(snap.text || "");
    try { msg = JSON.parse(rawText); }            // 引擎推的是单行 JSON
    catch (e) { try { msg = jsyaml.load(rawText) || {}; } catch (e2) { return; } }
    const items = (msg.items || []).filter((x) => Number(x.seq || 0) > INV_SEQ);
    if (!items.length) return;
    INV_SEQ = Math.max.apply(null, items.map((x) => Number(x.seq || 0)));
    for (const it of items) for (const hit of (it.items || [])) hitInvalidate(hit);
  };
  INV.onerror = () => { /* 断线自动重连；保活页仍在，不会白屏 */ };
}
function hitInvalidate(hit) {
  if (!hit || !hit.view) return;
  if (hit.view !== state.view) {
    for (const p of PAGE_KEEP.values()) if (p.view === hit.view) p.stale = true;
    return;
  }
  if (hit.as) INV_PENDING.add(String(hit.as));
  if (INV_TIMER) clearTimeout(INV_TIMER);
  // 写链路会连发很多帧（同一份数据反复变），按 MIN_GAP 收口成一次补取，末帧数据一定取到
  const wait = Math.max(180, INV_MIN_GAP - (Date.now() - INV_AT));
  INV_TIMER = setTimeout(() => {
    const pend = [...INV_PENDING]; INV_PENDING.clear();
    refreshAs(pend);
  }, wait);
}
async function refreshAs(list) {
  if (!list || !list.length) return;
  if (INV_BUSY) { list.forEach((a) => INV_AGAIN.add(a)); return; }
  INV_BUSY = true;
  let page;
  try { page = await resolvePage(state.view, state, false, list); } catch (e) { page = null; }
  if (!page || !page.data) return doneRefresh();
  // 取数期间可能已经切到这一页并完成整页渲染：规格要在 await 之后按当前页重取，
  // 否则早先抓到的瘦身规格会把刚渲染好的 actions 从页头抹掉。
  const spec = (window.LAST_SPEC && window.LAST_SPEC.key === state.view)
    ? window.LAST_SPEC : viewSpec(state.view);
  const ctx = LAST_CTX || { route: state, data: {}, cache: {}, fields: {}, row: null };
  Object.assign(ctx.data, page.data);
  Object.assign(ctx.cache, page.cache || {});
  LAST_CTX = ctx;
  const head = document.querySelector("#view-body .view-head");
  if (head) {
    const t = document.createElement("div");
    t.innerHTML = headHtml(spec, ctx);
    if (t.firstElementChild) {
      head.replaceWith(t.firstElementChild);
      if (typeof stampCtl === "function") stampCtl(t.firstElementChild);
    }
  }
  renderCrumb(spec, ctx);
  const marks = scrollMarks();          // 失效补取会换掉区块（聊天滚动容器就在区块里）
  // 堆叠牌位也是用户意图：区块重渲染前记账，换完按原状恢复（启用/禁用后不跳回第一张）
  const deckStates = captureDecks($("view-body"));
  for (const as of list) {
    document.querySelectorAll('#view-body .vsec[data-as="' + as + '"]').forEach((node) => {
      const idx = Number(node.getAttribute("data-sec") || 0);
      const sec = (spec.sections || [])[idx];
      if (!sec) return;
      const t = document.createElement("div");
      t.innerHTML = sectionHtml(sec, ctx, idx);
      const el = t.firstElementChild;
      if (el) {
        node.replaceWith(el);
        // 替换出来的新区块也过一遍控件盖章：data-ctl 是点击门禁与清单的依据，漏盖就是裸奔
        if (typeof stampCtl === "function") stampCtl(el);
      }
    });
  }
  scrollRestore(marks);
  if (typeof mountDecks === "function") mountDecks();
  if (typeof mountGraphs === "function") mountGraphs();
  restoreDecks(deckStates);
  if (typeof expandFolds === "function") expandFolds();
  pruneActs();
  keepPage(ctx);
  doneRefresh();
}
/* 局部刷新替换了区块，旧区块的 id 会留在表里：按 DOM 反查删掉，表不会越用越大 */
function pruneActs() {
  if (typeof ACTS === "undefined" || !ACTS || !ACTS.forEach) return;
  const alive = new Set();
  document.querySelectorAll("#view-body [data-act], #view-body [data-go]").forEach((n) => {
    if (n.dataset.act) alive.add(n.dataset.act);
    if (n.dataset.go) alive.add(n.dataset.go);
  });
  for (const id of Array.from(ACTS.keys())) if (!alive.has(id)) ACTS.delete(id);
}
function doneRefresh() {
  INV_BUSY = false;
  INV_AT = Date.now();
  if (!INV_AGAIN.size) return;
  const more = [...INV_AGAIN]; INV_AGAIN.clear();
  const wait = Math.max(60, INV_MIN_GAP - (Date.now() - INV_AT));
  setTimeout(() => refreshAs(more), wait);   // 刷新期间又到的失效，补跑一次
}

function crumbUp() {
  const spec = viewSpec(state.view);
  if (spec.parent) return resolveView(spec.parent, { route: state, data: {}, cache: {}, fields: {} });
  return { view: defaultView() };
}
function renderCrumb(spec, ctx) {
  // 路径只有一套：根词由词表下发（console.yaml ui.crumb_root），视图只声明"导航名 + 各级"，
  // 所以任何页面第一级都是同一个根，不管从哪进都不会冒出第二个根。
  const root = uiText("crumb_root");
  const parts = (spec.crumb || []).map((x) => fill(x, ctx)).filter(Boolean);
  let trail = parts;
  if (root) trail = [root].concat(parts);
  if (!trail.length) { $("crumb").innerHTML = ""; return; }
  // 末段=当前页（不可点）；倒数第二段=上一级（点了回上级）；更上面的只是层级标识
  $("crumb").innerHTML = trail.map((text, i) => {
    if (i === trail.length - 1) return `<span class="now">${esc(text)}</span>`;
    if (i === trail.length - 2) return `<button data-crumb="1" data-clk="crumb_up" data-ctl="ctl.crumb_up" data-ctl-state="idle">${esc(text)}</button><span class="sep">/</span>`;
    return `<span class="up">${esc(text)}</span><span class="sep">/</span>`;
  }).join("");
}

/* 网络报文按需回读：视图只带摘要，展开时才去取请求体与响应原文。
   toggle 不冒泡，必须捕获阶段监听。 */
function wireText(w, cap) {
  const cut = (v) => {
    const t = typeof v === "string" ? v : JSON.stringify(v == null ? "" : v, null, 1);
    return cap > 0 && t.length > cap ? t.slice(0, cap) + "\n" + uiText("trunc_note", t.length) : t;
  };
  return "POST " + (w.url || "") + "\n" + uiText("wire_model") + "：" + (w.model || "—")
    + " · " + uiText("wire_stream") + "：" + (w.stream ? uiText("stamp_yes") : uiText("stamp_no")) +
    "\n\n▸ " + uiText("wire_req_body") + "\n" + cut(w.request)
    + "\n\n▸ " + uiText("wire_resp_body") + "\n" + cut(w.response);
}
document.addEventListener("toggle", async (e) => {
  const box = e.target;
  if (!box || !box.classList || !box.classList.contains("wire-box")) return;
  const pre = box.querySelector(".wire-body");
  if (!pre || !box.open) return;
  if (pre.getAttribute("data-loaded")) return;
  pre.textContent = uiText("wire_loading");
  try {
    const demand = box.getAttribute("data-demand") || "";
    if (!demand) { pre.textContent = uiText("wire_no_entry"); return; }
    const out = await run(demand, {
      session: box.getAttribute("data-session") || "",
      seq: Number(box.getAttribute("data-seq") || -1)
    });
    pre.textContent = wireText(out.wire || {}, Number(box.getAttribute("data-chars") || 0));
    pre.setAttribute("data-loaded", "1");
  } catch (err) {
    pre.textContent = uiText("wire_fail", (err && err.message ? err.message : err));
  }
}, true);

/* ---- 设计令牌自检（platform-ui-contract UN4）----
   令牌升级后旧页面不许静默沿用旧值：版本落后或缺变量时给出 console 告警并说明回退口径。 */
const TOKEN_SCHEMA = 2;
const TOKEN_REQUIRED = ["--radius", "--accent", "--bg", "--card", "--line", "--pcard-pad"];
function checkTokens(){
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  const declared = parseInt(root.getAttribute("data-token-version") || "0", 10);
  if (!declared){ console.warn("[tokens] 页面未声明 data-token-version，按旧令牌回退渲染"); return; }
  if (declared !== TOKEN_SCHEMA){
    console.warn("[tokens] 页面令牌版本 " + declared + " 落后于脚本 " + TOKEN_SCHEMA + "，按页面版本回退渲染");
  }
  const css = window.getComputedStyle(root);
  const missing = TOKEN_REQUIRED.filter((n) => !String(css.getPropertyValue(n) || "").trim());
  if (missing.length) console.warn("[tokens] 缺少令牌变量：" + missing.join("、"));
}
if (typeof window !== "undefined" && window.document) checkTokens();
