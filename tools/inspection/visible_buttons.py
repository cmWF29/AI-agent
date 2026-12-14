"""Read-only, offline Chromium observation. Run collect() from the repository root.

An instance is one rendered control per page/viewport/state, including repeated
labels and controls. A scroll probe updates that instance instead of cloning it.
No original inventory, server, credentials or business handlers are needed.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import yaml
from playwright.sync_api import Error as BrowserError, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "ai_new/modules/agent/web/data/console"
DATA = ROOT / "ai_new/modules/agent_common/demand_engine/data"
ORIGIN = "http://127.0.0.1:31978/"  # Intercepted, no listener or network fallback.
DEVICES = {"desktop": (1440, 960), "mobile": (390, 844)}
PARTS = ("assets/js-yaml.min.js", "app.js", "spec.js", "render.js",
         "recorder.js", "actions.js", "boot.js")
PARAMS = dict(project="demo", ticket="T-001", trace="tr-1",
              position="architect", layer="project", name="intro.md")


def read_yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def catalog(gaps):
    shell = read_yaml(DATA / "console.yaml")
    views, retired, forms, menus = {}, {}, [], []
    for path in sorted((DATA / "demands").glob("view-*.yaml")):
        doc = read_yaml(path)
        if doc.get("retired") and doc.get("view_key"):
            key = doc["view_key"]
            alt = doc.get("alternative", {})
            retired[key] = dict(key=key, reason=doc["retired"].get("reason"),
                                alternative=alt.get("view"), alternative_label=alt.get("label"))
            continue
        view = doc.get("how", doc).get("view") or {}
        if not view:
            continue  # view-spec has no view; it is a query.
        key = view.get("key")
        if doc.get("enabled") is False:
            gaps.append(f"{path.name} disabled and excluded from rendering")
        elif not key:
            forms.extend(view.get("forms", []))
            if not view.get("forms"):
                gaps.append(f"{path.name} missing view.key")
        elif key in views:
            gaps.append(f"{path.name} duplicate view.key={key}, later declaration skipped")
        else:
            views[key] = view
            if menu := view.get("menu"):
                group = menu.get("group", {})
                menus.append(dict(menu, key=key, group=group.get("name"),
                                  group_order=group.get("order"), tab_order=menu.get("tab", {}).get("order")))
    shell["menus"] = sorted(menus, key=lambda m: (m["group_order"] or 100, m.get("order", 100)))
    return views, retired, shell, forms


def fixtures(shell):
    """Small deterministic inputs keyed by demand. Never execute a demand."""
    member = dict(role="pm", display="Project manager", status="idle", id="pm")
    chat = dict(id="session-1", status="open", summary="Offline summary", members=[member],
                todos=[dict(id="1", status="doing", text="Read the notes")],
                messages=[dict(role="system", content="Offline notes"),
                          dict(role="assistant", name="pm", content="Project notes received.",
                               questions=[dict(text="Choose a view", options=["List", "Card"])])])
    project = dict(id="demo", name="Offline project", archived=False)
    ticket = dict(id="T-001", title="Offline ticket", project="demo", status="open")
    task = dict(id="job-1", name="Patrol", title="Patrol assignment", project="demo", status="active")
    item = dict(id="architect", name="Architect", cn="Architect", enabled=True, status="active")
    items = [item, dict(item, id="review", cn="Reviewer", name="Reviewer", enabled=False)]
    counts = dict(total=1, open=1, closed=0)
    row = dict(project=project, tickets=[ticket], counts=counts)
    tree = dict(items=[row, dict(row, project=dict(id="demo2", name="Second project"))],
                archived=[dict(row, project=dict(id="old", name="Archived project", archived=True))],
                counts=dict(counts, active_projects=2, archived_projects=1, tickets=1), orphans=[ticket])
    doc = dict(name="intro.md", layer="project", project="demo", text="Offline notes", path="intro.md")
    groups = [dict(label="Documents", children=[doc])]
    hierarchy = dict(groups=[dict(id="projects", title="Project", children=["demo"])],
                     nodes={"demo": dict(id="demo", title="Offline project", status="active", children=[])})
    timers = [task, dict(task, id="job-2", status="paused")]
    node = dict(id="node-1", health="alive", role="entry", projects=["demo"], load=dict(running=0))
    nodes = dict(nodes=[node], assignments=[dict(project="demo", node="node-1", state="held")])
    trace = dict(trace="tr-1", id="tr-1", route="local.read", ms=2, ok=True, samples=["tr-1"])
    result = {
        "project-tree": tree, "projects-get": project, "ticket-list": dict(items=[ticket]),
        "ticket-thread": dict(thread=chat, members=[member], ticket=ticket, locked=False, frozen=False),
        "session-draft": {}, "role-session-open": chat, "role-session-members": dict(items=[member]),
        "project-workspace": dict(layers=[doc]), "position-get": dict(item, prompt="Offline role", stages=[item]),
        "secretary-index": dict(chat, rows=[task], batches=[task], counts=dict(pending=1)),
        "timer-index": dict(groups=[dict(project="demo", total=2)], rows=timers, counts=dict(active=1, paused=1)),
        "secretary-timers": dict(items=timers), "knowledge-read": doc,
        "nodes-list": nodes, "nodes-backups": dict(backups=[dict(task, state="verified", entries=[])]),
        "nodes-migrations": dict(migrations=[dict(task, state="done")]),
        "cloud-status": dict(profile=dict(provider="offline"), last_run={}),
        "cloud-audit-list": dict(items=[task]), "auth-status": dict(username="demo"),
        "ops-overview": {}, "ops-logs": dict(events=[trace]), "trace-get": dict(spans=[trace]),
        "trace-list": dict(items=[trace]), "trace-slow": dict(items=[trace]),
        "decompose-index": dict(tasks=[task], audit_tree=groups, summary={}, counts=dict(total=1)),
        "demands-manifest": dict(groups=groups, hierarchy=hierarchy, items=[item],
                                 nodes=[dict(label="demo", children=[doc])], count=1, counts=dict(active=1)),
        "api-snapshot": dict(routes=1, items=[trace]), "runtime-params": dict(rows=[item]),
        "click-machine": dict(click_machine=shell["click_machine"], screen_machine=shell["screen_machine"]),
    }
    for key in ("knowledge-index", "artifacts-index", "logs-index"):
        result[key] = dict(tree=groups)
    for key in ("position-list", "project-positions", "project-skills", "project-tools",
                "skills-list", "tools-list", "tools-deps"):
        result[key] = dict(items=items)
    return result


class Offline:
    """All requests are answered in process or aborted. No route.continue_()."""

    def __init__(self, gaps):
        self.views, self.retired, self.shell, forms = catalog(gaps)
        self.index = [{"view": v} for v in [*self.views.values(), dict(forms=forms)]]
        self.data = fixtures(self.shell)
        self.assets = {"console.js": b"\n;\n".join((WEB / p).read_bytes() for p in PARTS)}
        self.gaps, self.scenario, self.at = gaps, "", ""
        self.requests = Counter()

    def api(self, path, args):
        if path == "api/rpc/demand_engine/resolve":
            key = args["view"]
            page = dict(view=key, shell=self.shell, views=self.index)
            if key in self.retired:
                return dict(page, retired=self.retired[key])
            spec = self.views[key]
            data = {}
            for dep in spec.get("data", []):
                demand = dep["demand"]
                if demand not in self.data:
                    self.gaps.append(f"{self.at} missing fixture for {demand}")
                value = self.data.get(demand, {})
                if self.scenario == "locked" and demand == "ticket-thread":
                    value = dict(value, locked=True, lock_reason="Ticket closed")
                data[dep["as"]] = {} if self.scenario == "empty" else value
            return dict(page, spec=spec, data=data)
        if path == "api/rpc/demand_engine/run" and args.get("id") == "console-chrome":
            return {"result": dict(brand=self.shell["brand"], login=self.shell["login"])}
        responses = {
            "api/auth/status": {"enabled": self.scenario != "open"},
            "api/rpc/auth/status": self.data["auth-status"],
            "api/rpc/nodes/nodes_view": self.data["nodes-list"],
            "api/rpc/nodes/assignments": self.data["nodes-list"],
            "api/rpc/nodes/backups": self.data["nodes-backups"],
            "api/rpc/nodes/migrations": self.data["nodes-migrations"],
            "api/rpc/cloud/status": self.data["cloud-status"],
            "api/rpc/cloud/providers": {"items": []},
            "api/rpc/secretary/status": {"statuses": ["pending", "processing"]},
            "api/rpc/archive/metrics": {},
        }
        return responses[path]

    def route(self, route):
        request = route.request
        path = urlsplit(request.url).path.lstrip("/")
        if not request.url.startswith(ORIGIN):
            self.gaps.append(f"{self.at} blocked external request to {urlsplit(request.url).hostname}")
            return route.abort()
        if path.startswith("api/sse/"):
            return route.fulfill(status=204)
        if path.startswith("api/"):
            args = yaml.safe_load(request.post_data or "{}")
            self.requests[path] += 1
            if path == "api/rpc/nodes/migrations" and self.scenario == "retry":
                return route.fulfill(json=dict(ok=False, error="Offline failure"))
            try:
                result = self.api(path, args)
            except KeyError as exc:
                self.gaps.append(f"{self.at} intercepted an unhandled endpoint {path} {args.get('id', '')} {exc}")
                return route.abort()
            return route.fulfill(content_type="application/json",
                                 body=json.dumps(dict(ok=True, result=result), ensure_ascii=False, default=str))
        file = (WEB / path).resolve()
        mime = {".js": "text/javascript", ".css": "text/css", ".html": "text/html",
                ".svg": "image/svg+xml", ".woff2": "font/woff2"}.get(file.suffix)
        if (request.method != "GET" or not file.is_relative_to(WEB) or not mime
                or (path not in self.assets and not file.is_file())):
            self.gaps.append(f"{self.at} blocked unknown resource {path}")
            return route.abort()
        if path not in self.assets:
            self.assets[path] = file.read_bytes()
        return route.fulfill(body=self.assets[path], content_type=mime)


# Locators use CSS within a tree and >>> across an open shadow boundary.
# Known Shoelace buttons expose a single inner button; count the host once.
SCAN = r"""() => {
  const parent = e => e.assignedSlot || e.parentElement || e.getRootNode().host;
  const path = e => {
    let out = "";
    while(e) {
      let n=1, s=e;
      while(s=s.previousElementSibling) n++;
      const step=e.localName+":nth-child("+n+")";
      out=step+(out ? " > "+out : "");
      if (!e.parentElement) {
        const host=e.getRootNode().host;
        return host ? path(host)+" >>> "+out : out;
      }
      e=e.parentElement;
    }
  };
  const has = (root,node) => {
    for(let e=node; e; e=parent(e)) if(e===root) return true;
    return false;
  };
  const rect = r => [r.x,r.y,r.width,r.height].map(v=>Math.round(v*10)/10);
  function classify(e) {
    if (e.matches("button,input:is([type=button],[type=submit],[type=reset],[type=image]),summary")) return "native";
    if (e.matches("sl-button,sl-icon-button,sl-tab,sl-switch,sl-checkbox")) return "custom";
    if (e.matches("[role=button],[role=tab],[role=menuitem],[role=switch]")) return "role";
    if (e.matches("[data-act],[data-clk],[data-go],[data-cube],[onclick],[data-action]") || e.onclick) return "binding";
    if (e.matches("a[href]")) return "link";
    if (e.matches("[tabindex='0'],.btn,.button,[class$='-btn']") ||
        (e.localName.includes("-") && e.localName.endsWith("button"))) return "suspect";
    const p=parent(e);
    if (p && getComputedStyle(e).cursor==="pointer" && getComputedStyle(p).cursor!=="pointer") return "pointer";
  }
  function* candidates(root) {
    for (const e of root.querySelectorAll("*")) {
      const kind=classify(e);
      if(kind) yield [e,kind];
      if(e.shadowRoot && !e.matches("sl-button,sl-icon-button,sl-tab,sl-checkbox,sl-switch"))
        yield* candidates(e.shadowRoot);
    }
  }
  // A painted overlay may pass pointer events through. Keep the unmodified
  // hit test and a second, local stacking probe as two different facts.
  const passthrough=[];
  function layers(root) {
    for (const e of root.querySelectorAll("*")) {
      if (getComputedStyle(e).pointerEvents==="none" && e.getClientRects().length)
        passthrough.push(e);
      if(e.shadowRoot) layers(e.shadowRoot);
    }
  }
  layers(document);
  function at(px,py) {
    let top=document.elementFromPoint(px,py);
    while(top?.shadowRoot) {
      const nested=top.shadowRoot.elementFromPoint(px,py);
      if(!nested || nested===top || !has(top,nested)) break;
      top=nested;
    }
    return top;
  }
  function measure(e) {
    const r=e.getBoundingClientRect(), cs=getComputedStyle(e);
    let x=Math.max(0,r.left), y=Math.max(0,r.top);
    let right=Math.min(innerWidth,r.right), bottom=Math.min(innerHeight,r.bottom);
    const result={box:rect(r),cursor:cs.cursor,pointerEvents:cs.pointerEvents};
    if (!r.width || !r.height || cs.visibility!=="visible" || !e.checkVisibility({contentVisibilityAuto:true}))
      return {...result,reason:"hidden"};
    let opacity=1;
    for(let a=e; a; a=parent(a)) {
      const st=getComputedStyle(a);
      opacity*=Number(st.opacity);
      if (!opacity || /opacity\(0(?:%|\.0+)?\)/.test(st.filter)) return {...result,reason:"transparent"};
      if (a===e || a===document.scrollingElement || st.display==="contents" || st.display==="inline") continue;
      const b=a.getBoundingClientRect();
      if(st.overflowX!=="visible") {
        const edge=b.left+a.clientLeft;
        x=Math.max(x,edge);right=Math.min(right,edge+a.clientWidth);
      }
      if(st.overflowY!=="visible") {
        const edge=b.top+a.clientTop;
        y=Math.max(y,edge);bottom=Math.min(bottom,edge+a.clientHeight);
      }
    }
    result.opacity=opacity;
    if (right<=x || bottom<=y)
      return {...result,reason:r.right<=0||r.bottom<=0||r.left>=innerWidth||r.top>=innerHeight?"outside":"clipped"};
    result.clip=rect({x,y,width:right-x,height:bottom-y});
    const points=[], blockers=new Map();
    for(const u of [.5,.12,.88]) for(const v of [.5,.12,.88])
      points.push([x+u*(right-x),y+v*(bottom-y)]);
    const original=points.map(([px,py])=>at(px,py));
    result.hits=original.filter(node=>has(e,node)).length;
    const changes=[];
    let exposed=0;
    try {
      for(const layer of passthrough) {
        const b=layer.getBoundingClientRect();
        if(b.right<=x || b.bottom<=y || b.left>=right || b.top>=bottom) continue;
        if(layer!==e && +getComputedStyle(layer).opacity===0) continue;
        changes.push([layer,layer.getAttribute("style")]);
        layer.style.setProperty("pointer-events","auto","important");
      }
      for(const [i,[px,py]] of points.entries()) {
        const top=changes.length ? at(px,py) : original[i];
        if(has(e,top)) exposed++;
        else if(top && !blockers.has(top)) blockers.set(top,{
          tag:top.localName,id:top.id,background:getComputedStyle(top).backgroundColor,
          opacity:getComputedStyle(top).opacity,passThrough:passthrough.includes(top)
        });
      }
    } finally {
      for(const [layer,old] of changes)
        old===null ? layer.removeAttribute("style") : layer.setAttribute("style",old);
    }
    Object.assign(result,{exposed,samples:points.length,blockers:[...blockers.values()]});
    result.reason=exposed ? "viewport" : (blockers.size ? "occlusion-review" : "unobserved");
    return result;
  }
  function scrollProbe(e,first) {
    const positions=[];
    try {
      for(let a=parent(e); a; a=parent(a)) {
        const st=getComputedStyle(a), doc=a===document.scrollingElement;
        const can=axis=>["scroll","auto","overlay"].includes(st["overflow"+axis]) ||
            (doc && st["overflow"+axis]==="visible");
        const dx=can("X") && a.scrollWidth>a.clientWidth;
        const dy=can("Y") && a.scrollHeight>a.clientHeight;
        if(!dx && !dy) continue;
        const r=e.getBoundingClientRect(), b=a.getBoundingClientRect();
        positions.push([a,a.scrollLeft,a.scrollTop]);
        a.scrollBy({left:dx?r.left+r.width/2-(doc?0:b.left)-a.clientWidth/2:0,
                    top:dy?r.top+r.height/2-(doc?0:b.top)-a.clientHeight/2:0,behavior:"instant"});
      }
      if(!positions.some(([a,l,t])=>a.scrollLeft!==l || a.scrollTop!==t)) return first;
      const after=measure(e);
      after.initial={box:first.box,reason:first.reason};
      after.scroll=positions.map(([a])=>[path(a),a.scrollLeft,a.scrollTop]);
      if(after.reason==="viewport") after.reason="scrolled";
      return after;
    } finally {
      for(const [a,l,t] of positions) a.scrollTo({left:l,top:t,behavior:"instant"});
    }
  }
  const rows=[];
  for(const [e,kind] of candidates(document)) {
    let ev=measure(e);
    if(["outside","clipped"].includes(ev.reason)) ev=scrollProbe(e,ev);
    const label=(e.getAttribute("aria-label") || e.getAttribute("label") ||
        (e.localName==="input" && (e.alt || e.value)) || e.innerText || e.textContent || e.title || "")
        .replace(/\s+/g," ").trim().slice(0,120);
    const disabled=!!(e.disabled || e.matches(":disabled,[disabled]") || e.closest("[aria-disabled=true],[inert]"));
    const {clk,ctl,ctlState}=e.dataset;
    const flags=[];
    if(!label) flags.push("no-label");
    if(["link","pointer","binding","suspect"].includes(kind)) flags.push("review-role");
    if(ev.hits<9) flags.push("hit-sample");
    if(ev.exposed<9) flags.push("occlusion");
    if(disabled && ev.cursor==="pointer") flags.push("disabled-pointer");
    if(Math.min(...ev.box.slice(2))<44) flags.push("under-44px");
    rows.push({locator:path(e),tag:e.localName,label,kind,disabled,clk,ctl,ctlState,
               role:e.getAttribute("role"),flags,evidence:ev});
  }
  return rows;
}"""


def observe(page, device, key, state, result):
    rows = page.evaluate(SCAN)
    counts = Counter()
    excluded = []
    page_url = page.url.removeprefix(ORIGIN)
    for row in rows:
        reason = row["evidence"]["reason"]
        counts[reason] += 1
        if reason not in ("viewport", "scrolled", "occlusion-review", "unobserved"):
            excluded.append(dict(locator=row["locator"], label=row["label"], evidence=row["evidence"]))
            continue
        row["visibility"] = "observed" if reason in ("viewport", "scrolled") else "review"
        if row["visibility"] == "review":
            row["flags"].append("review-visibility")
        signature = hashlib.sha256(row["locator"].encode("utf-8")).hexdigest()[:20]
        ident = f"{device}/{key}/{state}/{signature}"
        result["targets"].append(dict(row, id=ident, page=page_url, view=key, device=device,
                                      viewport=page.viewport_size, state=state))
    result["coverage"]["states"].append(dict(device=device, view=key, page=page_url, state=state,
                                             counts=dict(counts), excluded=excluded))


def settle(page):
    page.evaluate("""async () => {
      await document.fonts.ready;
      await Promise.all([...document.querySelectorAll("*")].map(e=>e.updateComplete));
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
      await Promise.allSettled(document.getAnimations().filter(a=>
        a.effect?.getTiming().iterations===1).map(a=>a.finished));
    }""")


def explore(page, key, device, capture, gaps):
    """Only expand local controls and open modals, never submit actions."""
    expanded = 0
    for _ in range(12):
        count = page.evaluate("""() => {
          const details=[...document.querySelectorAll("details:not([open])")];
          for(const e of details) e.open=true;
          return details.length;
        }""")
        if not count:
            break
        expanded += count
        settle(page)
    if page.locator("details:not([open])").count():
        gaps.append(f"{device}/{key} some nested or exclusive disclosures remained closed")
    decks = page.evaluate("""() => {
      const buttons=document.querySelectorAll("[data-deck-open]");
      for(const b of buttons) b.click();
      return buttons.length;
    }""")
    if expanded or decks:
        capture("expanded")
        if page.locator('[data-deck][data-open="0"]').count():
            gaps.append(f"{device}/{key} some decks could not be expanded")
    # Inspect distinct form definitions that this render actually bound.
    forms = page.evaluate("""() => {
      const forms=new Map();
      for(const el of document.querySelectorAll("[data-act]")) {
        const id=ACTS.get(el.dataset.act)?.act?.modal;
        if(id && !el.disabled && el.checkVisibility({visibilityProperty:true,opacityProperty:true}))
            forms.set(id,el.dataset.act);
      }
      return Array.from(forms);
    }""")
    for form, act in forms:
        page.locator(f'[data-act="{act}"]').evaluate("e=>e.click()")
        settle(page)
        if not page.locator("#modal").evaluate("e=>e.open"):
            gaps.append(f"{device}/{key} failed to open form {form}")
            continue
        capture("modal-" + form)
        page.locator("#modal-cancel").evaluate("e=>e.click()")
        settle(page)
    for trigger, panel, name in [
        ("[data-raw-id]", "#raw-modal[open]", "raw"),
        ("[data-member]", "#popover:not([hidden])", "member"),
    ]:
        if page.locator(trigger).count():
            page.locator(trigger).first.evaluate("e=>e.click()")
            settle(page)
            if page.locator(panel).count():
                capture(name)
                page.keyboard.press("Escape")
                settle(page)
            else:
                gaps.append(f"{device}/{key} {name} did not appear")


def shell_states(page, device, capture):
    mobile = device == "mobile"
    if mobile:
        page.locator("#menu-btn").click()
        page.wait_for_selector("#drawer.open")
        capture("drawer")
    else:
        page.locator("#side-collapse").click()
        page.wait_for_selector("#drawer.collapsed", state="attached")
        capture("rail")
        page.locator("#rail-open").click()
        settle(page)
    groups = page.locator("#side-nav [data-group]")
    for i in range(groups.count()):
        group = groups.nth(i)
        title = group.get_attribute("data-group")
        group.click()
        page.wait_for_selector("#drawer.group-open")
        capture("nav-" + title)
        if mobile:
            page.locator(".nav-back").click()
    page.locator("#tab-config-btn").click()
    page.wait_for_selector("#tab-config:not([hidden])")
    capture("tab-config")


def cases(offline):
    for mode in ("login", "open"):
        yield "login.html", "login.html", mode, "#open button" if mode == "open" else "#login-form button"
    for mode in ("retry", "ready"):
        yield "nodes.html", "nodes.html", mode, "#migrations-body sl-button" if mode == "retry" else "#migrations-body td"
    for key, view in offline.views.items():
        params = {k: PARAMS.get(k, "fixture") for k in view.get("params", [])}
        url = "manage.html?" + urlencode(dict(view=key, **params))
        ready = "#view-body .view-scroll"
        yield key, url, "default", ready
        if view.get("require"):
            yield key, "manage.html?" + urlencode(dict(view=key)), "missing", ".missing-page"
        if key == "ticket":
            yield key, url, "locked", ready
        if any(s.get("empty", {}).get("action") for s in view.get("sections", []) if isinstance(s.get("empty"), dict)):
            yield key, url, "empty", ready
    for key in offline.retired:
        yield key, "manage.html?" + urlencode(dict(view=key)), "retired", "[data-notice=retired]"


def sweep(browser, device, offline, result):
    width, height = DEVICES[device]
    mobile = device == "mobile"
    context = browser.new_context(viewport=dict(width=width, height=height), is_mobile=mobile,
                                  has_touch=mobile, reduced_motion="reduce", locale="zh-CN",
                                  service_workers="block", timezone_id="Asia/Shanghai")
    context.route("**/*", offline.route)
    context.route_web_socket("**/*", lambda ws: ws.close())
    page = context.new_page()
    page.set_default_timeout(4500)
    gaps = result["gaps"]
    page.on("pageerror", lambda exc: gaps.append(f"{offline.at} JS {exc}"))

    for key, url, scenario, selector in cases(offline):
        offline.scenario = scenario
        offline.at = f"{device}/{key}/{scenario}"

        def capture(state):
            offline.at = f"{device}/{key}/{state}"
            settle(page)
            observe(page, device, key, state, result)

        try:
            if page.url.startswith(ORIGIN):
                page.evaluate("localStorage.clear(); sessionStorage.clear()")
            page.goto(ORIGIN + url, wait_until="load", timeout=15000)
            if key == "login.html":
                page.wait_for_function("typeof CHROME !== 'undefined' && !!CHROME.brand.name")
            if key == "nodes.html":
                page.wait_for_function("document.querySelector('#nodes-body')?.innerText.includes('node-1')")
            if key in offline.views:
                page.wait_for_selector("#side-nav [data-clk=nav]", state="attached")
            page.wait_for_selector(selector, state="attached")
            if scenario in ("default", "locked", "empty"):
                if page.evaluate("document.body.dataset.view") != key or page.locator(".missing-page").count():
                    gaps.append(f"{offline.at} target view was not reached")
                    continue
                if key == "ops":
                    page.wait_for_selector("#ops-insight:not([hidden])")
            capture(scenario)
            if scenario == "default":
                explore(page, key, device, capture, gaps)
                if offline.views[key].get("default"):
                    shell_states(page, device, capture)
        except BrowserError as exc:
            gaps.append(f"{offline.at} incomplete {str(exc).splitlines()[0][:200]}")
    context.close()


def source_digest():
    digest = hashlib.sha256()
    sources = [DATA / "console.yaml", *(DATA / "demands").glob("view-*.yaml"),
               *(p for p in WEB.rglob("*") if p.is_file())]
    for path in sorted(sources):
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def summarize(result, offline):
    c = result["coverage"]
    rows = result["targets"]
    if len(rows) != len({r["id"] for r in rows}):
        raise ValueError("Duplicate instance IDs cannot be merged")
    forms = {f["id"]: it["view"].get("key", "view-forms")
             for it in offline.index for f in it["view"].get("forms", [])}
    totals = Counter()
    for state in c["states"]:
        totals.update(state["counts"])
    c.update(instances=len(rows), observed=totals["viewport"] + totals["scrolled"],
             review=totals["occlusion-review"] + totals["unobserved"],
             disabled=sum(r["disabled"] for r in rows), visibility=dict(totals),
             kinds=dict(Counter(r["kind"] for r in rows)), requests=dict(sorted(offline.requests.items())),
             forms=forms, by_device={})
    for device in DEVICES:
        states = [s for s in c["states"] if s["device"] == device]
        views = {k: [s["state"] for s in states if s["view"] == k] for k in offline.views}
        opened = {k: [s["view"] for s in states if s["state"] == "modal-" + k] for k in forms}
        c["by_device"][device] = dict(views=views, forms=opened)
        for k, variants in views.items():
            if "default" not in variants:
                result["gaps"].append(f"{device}/{k} default view did not settle, check errors and timeouts")
        for k, hosts in opened.items():
            if not hosts:
                result["gaps"].append(f"{device}/{k} the fixture did not expose the form or the dialog did not settle")


def collect():
    result = {
        "scope": "Local Chromium renders console views, retired routes, login and nodes from intercepted fixtures. Count each device, page, state and DOM instance separately.",
        "coverage": {"states": [], "source_sha256": source_digest()},
        "targets": [],
        "gaps": [
            "Fixtures cover the listed states only. No live login or submission. Permissions, hover, streaming, errors, filters and asynchronous states are not exhaustive.",
            "Two Chromium viewports. Nine samples cannot prove pixel visibility, transparent overlays, closed shadow contents, canvas internals, unmarked events or action outcomes.",
            "The click-machine view has no historical inventory. Reviewers must assess intent, wording, client parity and hit areas.",
        ],
    }
    coverage = result["coverage"]
    offline = Offline(result["gaps"])
    coverage.update(views=list(offline.views), retired=list(offline.retired), viewports=DEVICES)
    with sync_playwright() as pw, pw.chromium.launch(args=["--disable-background-networking"]) as browser:
        coverage["chromium"] = browser.version
        for device in DEVICES:
            sweep(browser, device, offline, result)
    if coverage["source_sha256"] != source_digest():
        raise ValueError("The frontend or its view definitions changed during collection. Run the inspection again.")
    summarize(result, offline)
    return result
