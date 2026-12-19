"""Route natural language messages through a queue for each project's secretary.

When idle, the secretary processes a batch of queued fragments together. Later messages take precedence in conflicts.
The secretary combines them into one requirement and uses tickets.create to create and assign one ticket.

The module returns queue changes as a write effect for runtime.apply. The ticket-create
demand creates the ticket and secretary-flush links batch claiming to result handling.
"""
from __future__ import annotations

from copy import deepcopy
import functools
import threading

from .private import _pure

# 同一项目的批量处理必须串行：两条消息同时入队会各自触发一次 flush，并发读同一份
# pending 状态就会各建一张工单。锁在进程内按项目分段，不同项目照常并行。
_FLUSH_LOCKS = {}
_FLUSH_GUARD = threading.Lock()
# 同一项目从 claim 到 finish 之间只允许一个 flush 在飞：批次的 processing 已落盘，
# 但落盘与建单之间仍有窗口，进程内先挡住第二次进入，避免同一批被认领两次。
_FLUSH_ACTIVE = set()


def _flush_lock(project):
    with _FLUSH_GUARD:
        return _FLUSH_LOCKS.setdefault(project, threading.Lock())


def _serialized(fn):
    @functools.wraps(fn)
    def wrapped(ctx, payload):
        project = str((payload or {}).get("project") or "").strip()
        with _flush_lock(project):
            return fn(ctx, payload)
    return wrapped


def setup(ctx):
    # 入队即触发的延迟点：不阻塞发送请求，等响应写完再批量处理，避免用户发完没人管。
    ctx.hooks.point("secretary.queued", ("project", "msg_id"), defer=True)
    ctx.api.register("secretary.merge_queue", _pure.merge_queue, module="secretary", internal=True)
    ctx.api.register("secretary.push", _route_push,
                     "消息入队：项目守卫→幂等入队→回队列视图与落盘效果", module="secretary")
    ctx.api.register("secretary.flush", _route_flush,
                     "批量认领：取整批→后发优先合并→给出建单请求；建单由 secretary-flush 需求显式执行",
                     module="secretary")
    ctx.api.register("secretary.finish", _route_finish,
                     "批量收口：按建单结果回填或回滚队列，落盘由需求 runtime.apply",
                     module="secretary")
    ctx.api.register("secretary.list", _route_list,
                     "队列与批次只读视图数据", module="secretary")
    ctx.api.register("secretary.discard", _route_discard,
                     "撤回一条消息：pending/processing -> discarded", module="secretary")
    ctx.api.register("secretary.status", _route_status,
                     "队列状态机：状态枚举与合法迁移", module="secretary")
    ctx.api.register("secretary.timers", _route_timers,
                     "本项目定时器只读列表：project  scope 隔离，转调 timer.list",
                     module="secretary")
    _register_timer_tools(ctx)
    return True


# ---------------------------------------------------------------- 定时器工具接线

def _session_caller(session):
    """会话上下文 → 权限调用方。工单内岗位走 ticket 作用域；秘书/PM 走 project 作用域。

    project/ticket 只取会话记录，模型参数不可改写作用域或跨项目指向。
    """
    s = session or {}
    ticket = s.get("ticket") or ""
    scope = "ticket" if ticket else "project"
    return {"scope": scope, "project": s.get("project") or "", "ticket": ticket,
            "session": s.get("id") or "", "role": s.get("role") or "",
            "kind": s.get("kind") or ""}


def _timer_tool(route):
    def fn(ctx, args, session=None):
        caller = _session_caller(session)
        payload = dict(args or {})
        payload["project"] = caller["project"]
        payload["caller"] = caller
        result = ctx.api.call(route, payload, caller=None)
        if route == "timer.list" and {"items", "total", "project"} <= result.keys():
            return {"ok": True, **result}
        if not result.get("effects"):
            return result
        applied = ctx.api.call("runtime.apply", dict(effect=result["effects"], echo=dict(result)), caller=None)
        if applied.get("failed"):
            applied["error"] = "Timer effects failed. Read the stored timer state before retrying."
        return applied
    return fn


def _register_timer_tools(ctx):
    # 直接读 ctx.tools（不用 getattr 字符串）：装配 DAG 静态扫描据此推导 tools 依赖边。
    tools = ctx.tools
    if tools is None:
        return
    tpl = _msg_tpl(ctx)
    specs = [
        ("timer_create", "timer.create", "tool_timer_create_desc", [
            {"name": "kind", "type": "string", "required": True,
             "desc": "Use once for a single trigger or cron for a recurring schedule."},
            {"name": "expr", "type": "string", "required": True,
             "desc": "Future ISO 8601 time for once or a five-field cron expression for cron."},
            {"name": "title", "type": "string", "required": True,
             "desc": "Nonempty timer title used as the default message or ticket goal."},
            {"name": "tz", "type": "string",
             "desc": "Specify an IANA time zone such as Asia/Shanghai to keep scheduling consistent."},
            {"name": "action", "type": "string", "required": True,
             "desc": "Use notify for the project secretary queue or spawn_ticket to request a ticket."},
            {"name": "ticket", "type": "string", "format": "scope-id",
             "desc": "Linked ticket ID. In a ticket session this defaults to and must match that ticket."},
            {"name": "role", "type": "string",
             "desc": "Role for spawn_ticket. Defaults to the session role."},
        ]),
        ("timer_list", "timer.list", "tool_timer_list_desc", [
            {"name": "id", "type": "string",
             "desc": "Optional exact timer ID. Omit to list all timers in scope."}]),
        ("timer_pause", "timer.pause", "tool_timer_pause_desc", [
            {"name": "id", "type": "string", "required": True, "desc": "Timer ID from timer_list."}]),
        ("timer_resume", "timer.resume", "tool_timer_resume_desc", [
            {"name": "id", "type": "string", "required": True, "desc": "Timer ID from timer_list."}]),
        ("timer_delete", "timer.delete", "tool_timer_delete_desc", [
            {"name": "id", "type": "string", "required": True, "desc": "Timer ID from timer_list."}]),
    ]
    for name, route, desc_key, params in specs:
        if tools.has(name):
            continue
        tools.register(name, tpl.get(desc_key) or "", params, _timer_tool(route),
                       module="secretary", kinds=["pm", "secretary"], builtin=True)


# ---------------------------------------------------------------- 配置与档案读取

def _msg_tpl(ctx):
    try:
        row = ctx.api.call("store.read", {
            "module": "agent/secretary", "path": "messages.yaml"}, caller=None)
        return row.get("value") or {}
    except Exception:  # noqa: BLE001 — 词表读不到不阻断结构化降级，退回空文案
        return {}


def _cfg_secretary_paths(ctx):
    row = ctx.api.call("config.get", {"key": "secretary.paths"}, caller=None)
    return row.get("value") or {}


def _cfg_project_paths(ctx):
    row = ctx.api.call("config.get", {"key": "projects.paths"}, caller=None)
    return row.get("value") or {}


def _path_for(ctx, project):
    tpl = _cfg_secretary_paths(ctx).get("record") or "projects/{project}/queue.yaml"
    return tpl.format(project=project)


def _project_state(ctx, project):
    name = str(project or "").strip()
    if not name:
        return {"archived": False, "exists": False, "roles": []}
    paths = _cfg_project_paths(ctx)
    tpl = paths.get("project_record") or paths.get("record") or ""
    rel = tpl.format(project=name, id=name) if tpl else name
    row = ctx.api.call("store.read", {
        "module": "agent/projects", "path": rel}, caller=None)
    raw = row.get("value")
    rec = raw if isinstance(raw, dict) else {}
    ov = (rec.get("overrides") or {})
    return {"archived": rec.get("archived") is True,
            "exists": raw is not None,
            "roles": [str(x) for x in (ov.get("roles") or [])]}


# ---------------------------------------------------------------- 状态读写

def _read_state(ctx, project):
    row = ctx.api.call("store.read", {
        "module": "agent/secretary", "path": _path_for(ctx, project)}, caller=None)
    rec = row.get("value")
    if not isinstance(rec, dict):
        rec = _pure.empty_state(project)
    rec.setdefault("project", project)
    rec.setdefault("messages", [])
    rec.setdefault("batches", [])
    return rec


def _write_effect(ctx, project, state, before):
    changes = []
    for group, field in (("messages", "msg_id"), ("batches", "batch_id")):
        old = {entry[field]: entry for entry in before[group]}
        for entry in state[group]:
            prior = old.get(entry[field])
            if entry != prior:
                changes.append({"group": group, "prior": prior, "value": entry})
    return {"kind": "update", "module": "agent/secretary", "create": True,
            "path": _path_for(ctx, project), "fn": "secretary.merge_queue",
            "args": {"project": project, "changes": changes}}


def _err(code, status, message):
    return {"ok": False, "code": code, "status": status, "error": message}


def _caller_id(payload):
    """从调用方上下文取消息归属标识：优先 caller.session/id，其次显式 owner/actor。

    需求引擎直调（caller=None）时返回空串，撤回守卫退化为旧行为（不校验归属）；
    HTTP/会话链路把 caller 透传进来后即启用“只能撤回自己发的消息”。
    """
    caller = (payload or {}).get("caller")
    if isinstance(caller, dict):
        return str(caller.get("session") or caller.get("id") or caller.get("role") or "")
    return str((payload or {}).get("owner") or (payload or {}).get("actor") or "")


def _iso_queue_view(ctx, view):
    """读边界把队列视图里的 epoch 秒统一转 ISO8601（+08:00）；纯函数不持时钟，归一路由层做。"""
    for row in view.get("rows") or []:
        row["at"] = ctx.clock.iso_value(row.get("at"))
        row["merged_at"] = ctx.clock.iso_value(row.get("merged_at"))
    for batch in view.get("batches") or []:
        batch["claimed_at"] = ctx.clock.iso_value(batch.get("claimed_at"))
    for ev in view.get("events") or []:
        ev["at"] = ctx.clock.iso_value(ev.get("at"))
    return view


def _guard_project(ctx, project, tpl):
    if not project:
        return _err("missing_project", 400, tpl.get("missing_project") or "")
    proj = _project_state(ctx, project)
    if not proj["exists"]:
        return _err("missing_project", 404, tpl.get("missing_project") or "")
    if proj["archived"]:
        return _err("project_archived", 409, tpl.get("project_archived") or "")
    return None


# ---------------------------------------------------------------- 路由

def _route_push(ctx, payload):
    tpl = _msg_tpl(ctx)
    project = str(payload.get("project") or "").strip()
    guard = _guard_project(ctx, project, tpl)
    if guard is not None:
        return guard
    state = _read_state(ctx, project)
    before = deepcopy(state)
    now = ctx.api.call("clock.now", {}, caller=None)
    msg_id = str(payload.get("msg_id") or "").strip()
    if not msg_id:
        seq = ctx.api.call("store.next_seq", {
            "bucket": "secretary-msg:" + project, "baseline": 0}, caller=None).get("seq")
        msg_id = "m-%04d" % int(seq or 1)
    fields = payload.get("fields") or {}
    if "skills" in fields:
        request = fields["skills"]
        if (not isinstance(request, dict) or not isinstance(request.get("allow"), list)
                or not request["allow"] or not all(isinstance(k, str) for k in request["allow"])
                or set(request) - {"allow", "minimum", "public_query"}):
            return _err("invalid_skill_request", 400, "Supply a list of permitted skills.")
    res = _pure.enqueue({
        "state": state,
        "msg_id": msg_id,
        "text": payload.get("text"),
        "fields": payload.get("fields"),
        "source": payload.get("source"),
        "timer_id": payload.get("timer_id"),
        "slot": payload.get("slot"),
        "owner": _caller_id(payload),
        "at": now.get("ts"),
    })
    if not res["ok"]:
        tip = tpl.get("msg_id_missing") if res["code"] == "msg_id_missing" else tpl.get("empty_text")
        return _err(res["code"], 400, tip or "")
    view = _pure.queue_view({"state": state})
    # 落盘保持 epoch；动作回执是对外出参，在边界复制并成形为 ISO，避免回写状态对象。
    entry = dict(res["entry"])
    entry["at"] = ctx.clock.iso_value(entry.get("at"))
    # 入队只回写 effect；触发由需求在写盘之后调 hooks.emit，避免模块在 apply 前抢跑。
    return {"ok": True, "created": res["created"], "entry": entry,
            "counts": view["counts"], "effects": [_write_effect(ctx, project, state, before)]}


def _assemble_goal(brief_b, tpl):
    lines = []
    if brief_b.get("background"):
        lines.append(brief_b["background"])
    if brief_b.get("goal"):
        lines.append(brief_b["goal"])
    if brief_b.get("acceptance"):
        lines.append(brief_b["acceptance"])
    if brief_b.get("constraints"):
        lines.append(brief_b["constraints"])
    if brief_b.get("priority"):
        lines.append(brief_b["priority"])
    return "\n".join(x for x in lines if x) or tpl.get("fallback_goal") or ""


@_serialized
def _route_flush(ctx, payload):
    tpl = _msg_tpl(ctx)
    project = str(payload.get("project") or "").strip()
    guard = _guard_project(ctx, project, tpl)
    if guard is not None:
        return guard
    with _FLUSH_GUARD:
        if project in _FLUSH_ACTIVE:
            return {"ok": True, "empty": True, "busy": True,
                    "batch": {"batch_id": "", "msg_ids": []},
                    "request": None, "effects": []}
    state = _read_state(ctx, project)
    before = deepcopy(state)
    now = ctx.api.call("clock.now", {}, caller=None)
    now_iso = now.get("iso") or ctx.clock.iso(now.get("ts"))
    seq = ctx.api.call("store.next_seq", {
        "bucket": "secretary-batch:" + project,
        "baseline": _pure.last_batch_no({"state": state})}, caller=None).get("seq")
    batch_id = "B-%04d" % int(seq or 1)
    claimed = _pure.claim_batch({
        "state": state, "batch_id": batch_id, "claimed_at": now_iso,
        "roles_hint": payload.get("roles_hint")})
    if claimed["empty"]:
        _FLUSH_ACTIVE.discard(project)
        return {"ok": True, "empty": True, "batch": {"batch_id": batch_id, "msg_ids": []},
                "request": None, "effects": []}
    batch = claimed["batch"]
    entries = [m for m in state["messages"] if m.get("batch_id") == batch_id]
    merged = _pure.merge({"entries": entries})
    brief = _pure.to_brief({"merged": merged, "entries": entries})
    brief_b = brief["brief"]

    sig = project + "|" + batch_id
    key = str(ctx.api.call("codec.digest", {"text": sig}, caller=None).get("hex") or "")[:40]
    claim = ctx.api.call("store.claim", {
        "module": "agent/secretary", "bucket": "flush", "key": key,
        "route": "secretary.flush", "scope": project, "lease_seconds": 600}, caller=None)
    if not claim.get("claimed"):
        status = claim.get("status") or ""
        if status == "done":
            return {"ok": True, "reused": True, "batch": batch,
                    "ticket": claim.get("result_digest") or "", "effects": []}
        if status == "abandoned":
            return _err("idem_abandoned", 409, tpl.get("invalid_state") or "")
        return _err("idem_in_flight", 409, tpl.get("invalid_state") or "")

    title = _pure.title({"goal": brief_b.get("goal") or "",
                         "fallback": tpl.get("fallback_title") or "",
                         "limit": 120})
    goal_text = _assemble_goal(brief_b, tpl)
    meta = {"secretary": {
        "batch_id": batch_id,
        "msg_ids": brief["msg_ids"],
        "brief": brief_b,
        "sources": brief["sources"],
    }}
    if len(goal_text) > 4000:
        meta["secretary"]["full_goal"] = goal_text
        goal_text = title
    restrictions = [(entry.get("fields") or {}).get("tool_access") for entry in entries]
    if any(value is not None for value in restrictions):
        meta["tool_access"] = "read" if all(v in (None, "read") for v in restrictions) else "none"
    routing = (entries[0].get("fields") or {}).get("skills")
    if routing is not None:
        meta["skill_request"] = routing
    _FLUSH_ACTIVE.add(project)
    # 能力只认领并给出建单请求：批次 processing 已算成 effect 交需求先落盘，
    # 建单与结果回填由 secretary-flush 需求显式串起来。
    return {"ok": True, "empty": False, "batch": batch, "batch_id": batch_id,
            "key": key, "now": now_iso,
            "request": {"title": title, "goal": goal_text, "project": project,
                        "meta": meta, "auto_retrospective": False},
            "brief": brief_b, "sources": brief["sources"],
            "effects": [_write_effect(ctx, project, state, before)]}


def _route_finish(ctx, payload):
    """批次收口：建单成功则 merged 回填，失败则回 pending 并记 last_error。"""
    tpl = _msg_tpl(ctx)
    project = str(payload.get("project") or "").strip()
    batch_id = str(payload.get("batch_id") or "").strip()
    key = str(payload.get("key") or "")
    resp = payload.get("resp") or {}
    state = _read_state(ctx, project)
    before = deepcopy(state)
    if not batch_id:
        _FLUSH_ACTIVE.discard(project)
        return _err("invalid_state", 400, tpl.get("invalid_state") or "")
    ticket = ""
    error = ""
    if isinstance(resp, dict) and resp.get("ok") is not False:
        out = resp.get("result") or {}
        ticket = str(out.get("id") or out.get("ticket") or "") if isinstance(out, dict) else ""
    if not ticket:
        failed = (resp.get("failed") or {}) if isinstance(resp, dict) else {}
        inner = failed.get("result") or {}
        error = (str(failed.get("error") or "") or str(failed.get("code") or "")
                 or (inner.get("error") if isinstance(inner, dict) else "")
                 or (resp.get("error") if isinstance(resp, dict) else "")
                 or "ticket-create failed")
    if ticket:
        merged_at = ctx.clock.iso_value(payload.get("now"))
        _pure.mark_merged({"state": state, "batch_id": batch_id,
                           "ticket": ticket, "merged_at": merged_at})
        batch_rec = next((b for b in state["batches"] if b.get("batch_id") == batch_id), None)
        if batch_rec is not None:
            batch_rec["brief"] = payload.get("brief") or {}
            batch_rec["sources"] = payload.get("sources") or {}
        ctx.api.call("store.settle", {
            "module": "agent/secretary", "bucket": "flush", "key": key,
            "status": "done", "result_digest": ticket, "error_code": ""}, caller=None)
        code = ""
    else:
        _pure.mark_failed({"state": state, "batch_id": batch_id, "error": error})
        ctx.api.call("store.settle", {
            "module": "agent/secretary", "bucket": "flush", "key": key,
            "status": "failed", "error_code": "create_failed"}, caller=None)
        code = "flush_failed"
    _FLUSH_ACTIVE.discard(project)
    view = _pure.queue_view({"state": state})
    pending = next((m["msg_id"] for m in state["messages"] if m["status"] == "pending"), "")
    out = {"ok": bool(ticket), "batch": payload.get("batch") or {},
           "continue_with": pending if ticket else "",
           "batch_id": batch_id, "ticket": ticket, "code": code,
           "error": error, "counts": view["counts"],
           "effects": [_write_effect(ctx, project, state, before)]}
    return out


def _route_list(ctx, payload):
    project = str(payload.get("project") or "").strip()
    if not project:
        return _err("missing_project", 400, _msg_tpl(ctx).get("missing_project") or "")
    try:
        state = _read_state(ctx, project)
        view = _pure.queue_view({"state": state})
    except Exception as exc:  # noqa: BLE001 — 读档/成形异常不裸抛，结构化降级
        return {"ok": False, "code": "state_unavailable",
                "error": str(exc) or type(exc).__name__,
                "counts": {"pending": 0, "processing": 0, "merged": 0, "discarded": 0},
                "rows": [], "batches": [], "messages": [], "members": []}
    _iso_queue_view(ctx, view)
    tpl = _msg_tpl(ctx)
    msgs = []
    for ev in view.pop("events", []):
        if ev.get("kind") == "message":
            text = ev.get("text") or ""
            msgs.append({"role": "user", "actor": "user", "kind": "human",
                         "text": text, "content": text, "at": ev.get("at"),
                         "msg_id": ev.get("msg_id"), "status": ev.get("status")})
            continue
        if ev.get("error"):
            text = str(tpl.get("chat_merge_failed") or "").format(error=ev.get("error") or "")
            role = "system"
        else:
            text = str(tpl.get("chat_merged") or "").format(n=ev.get("count") or 0)
            if ev.get("ticket"):
                text += str(tpl.get("chat_ticket") or "").format(ticket=ev.get("ticket") or "")
            if ev.get("goal"):
                text += str(tpl.get("chat_goal") or "").format(goal=ev.get("goal") or "")
            role = "secretary"
        msgs.append({"role": role, "actor": role, "kind": "assistant",
                     "text": text, "content": text, "at": ev.get("at"),
                     "batch_id": ev.get("batch_id")})
    view["messages"] = msgs
    view["members"] = [
        {"role": "user", "display": tpl.get("member_me") or "", "status": "active"},
        {"role": "secretary", "display": tpl.get("member_secretary") or "", "status": "active"},
    ]
    return {"ok": True, **view}


def _route_timers(ctx, payload):
    """本项目定时器只读代理：project 作用域隔离，转调 timer.list；越权/未就位不静默。"""
    tpl = _msg_tpl(ctx)
    project = str(payload.get("project") or "").strip()
    if not project:
        return _err("missing_project", 400, tpl.get("missing_project") or "")
    caller = {"scope": "project", "project": project, "ticket": "",
              "session": payload.get("session") or "", "role": "", "kind": "secretary"}
    try:
        res = ctx.api.call("timer.list",
                           {"project": project, "caller": caller}, caller=None) or {}
    except Exception as exc:  # timer 能力未就位或越权：回可见错误，列表不冒充有数据
        code = getattr(exc, "code", "") or "timer_unavailable"
        return {"ok": False, "items": [], "code": code, "error": str(exc)}
    items = res.get("items") or []
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        item = ctx.clock.iso_fields(item, ["next_at", "created"])
        last_run = item.get("last_run")
        if isinstance(last_run, dict):
            item["last_run"] = ctx.clock.iso_fields(last_run, ["at"])
        items[idx] = item
    return {"ok": True, "project": project, "items": items}


def _route_discard(ctx, payload):
    tpl = _msg_tpl(ctx)
    project = str(payload.get("project") or "").strip()
    guard = _guard_project(ctx, project, tpl)
    if guard is not None:
        return guard
    state = _read_state(ctx, project)
    before = deepcopy(state)
    res = _pure.discard({"state": state, "msg_id": payload.get("msg_id"),
                         "owner": _caller_id(payload)})
    if not res["ok"]:
        if res["code"] == "not_found":
            tip = tpl.get("not_found", "").format(id=payload.get("msg_id") or "")
        elif res["code"] == "owner_mismatch":
            tip = tpl.get("owner_mismatch") or "You can only withdraw your own messages."
        else:
            tip = tpl.get("invalid_state")
        status = 403 if res["code"] == "owner_mismatch" else 409
        return _err(res["code"], status, tip or "")
    # 撤回回执与落盘条目时间统一 ISO（res["entry"] 即 state["messages"] 内同一对象）。
    res["entry"]["at"] = ctx.clock.iso_value(res["entry"].get("at"))
    view = _pure.queue_view({"state": state})
    return {"ok": True, "entry": res["entry"], "counts": view["counts"],
            "effects": [_write_effect(ctx, project, state, before)]}


def _route_status(ctx, payload):
    tpl = _msg_tpl(ctx)
    project = str(payload.get("project") or "").strip()
    if not project:
        return _err("missing_project", 400, tpl.get("missing_project") or "")
    try:
        state = _read_state(ctx, project)
        return _pure.status_machine({"state": state, "msg_id": payload.get("msg_id")})
    except Exception as exc:  # noqa: BLE001 — 读档/成形异常不裸抛，结构化降级回包
        return {"ok": False, "code": "state_unavailable",
                "error": str(exc) or type(exc).__name__}
