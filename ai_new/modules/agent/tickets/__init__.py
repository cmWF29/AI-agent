"""Compute ticket records. The ticket-* demands orchestrate the lifecycle."""
from __future__ import annotations

from hive_policy import module_text, policy

from .private import _journal, _pure, _schedule


def setup(ctx):
    ctx.api.register("tickets.journal", _journal.read, module="tickets", internal=True)
    ctx.api.register("tickets.append", _journal.append, module="tickets", internal=True)
    ctx.api.register("tickets.recover", _journal.recover, module="tickets", internal=True)
    ctx.api.register("tickets.schedule", _schedule.manage, module="tickets", internal=True)
    ctx.api.register("tickets.due", _schedule.due, module="tickets", internal=True)
    ctx.api.register("tickets.present", _as_handler(_pure.present), module="tickets")
    ctx.api.register("tickets.files_filter", _as_handler(_pure.files_filter), module="tickets")
    ctx.api.register("tickets.apply_freeze", lambda ctx, payload: _pure.apply_freeze(payload),
                     "Change the freeze fields on the current ticket or session under the record lock.",
                     module="tickets")
    ctx.api.register("tickets.record_path", _route_record_path, module="tickets")
    ctx.api.register("tickets.close", _route_close, "结单：子单守卫→关闭→落盘→通知父单 PM", module="tickets")
    ctx.api.register("tickets.create", _route_create, "建工单：校验项目→造记录→拉 PM→落盘", module="tickets")
    # 发消息会驱动岗位会话（岗位能执行命令）：只给需求树在进程内调用。
    ctx.api.register("tickets.send", _route_send, "发消息：工单/项目守卫→解析目标→追加→派发",
                     module="tickets", internal=True)
    ctx.api.register("tickets.note_write", _route_note_write, "追加备注：守卫→追加→落盘", module="tickets")
    ctx.api.register("tickets.freeze", _route_freeze, "冻结工单：守卫→frozen 位+会话冻结锁→停在途→落盘", module="tickets")
    ctx.api.register("tickets.unfreeze", _route_unfreeze, "解冻工单：清 frozen 位+清冻结锁→放行会话自动续跑", module="tickets")
    ctx.api.register("tickets.screen", _screen, module="tickets")
    ctx.api.register("tickets.edit", _edit, module="tickets")
    ctx.api.register("tickets.edit_record", _as_handler(_pure.edit_record), module="tickets")
    ctx.api.register("tickets.record_event", lambda ctx, payload: _pure.record_event(payload), module="tickets")
    ctx.api.register("tickets.cleanup", _cleanup, module="tickets", internal=True)
    ctx.api.register("tickets.storage_status", _storage_status, module="tickets", internal=True)
    ctx.api.register("tickets.models", _models, module="tickets")
    ctx.api.register("tickets.delete", _delete, module="tickets")
    ctx.tools.install("agent/tickets")
    return True


def _msg_tpl(ctx):
    """消息模板表：工单模块自己的 data，读不到就退化成空。"""
    row = ctx.api.call("store.read", {
        "module": "agent/tickets", "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def _cfg_paths(ctx):
    row = ctx.api.call("config.get", {"key": "tickets.paths"}, caller=None)
    return row.get("value") or {}


def _cfg_logs(ctx):
    row = ctx.api.call("config.get", {"key": "logs.paths"}, caller=None)
    return row.get("value") or {}


def _as_handler(fn):
    def handler(ctx, payload):
        payload = dict(payload or {})
        if "paths" not in payload:
            payload["paths"] = _cfg_paths(ctx)
        clock = getattr(ctx, "clock", None)
        if "iso" not in payload and clock is not None:
            payload["iso"] = clock.iso_value
        return fn(payload)
    return handler


_TICKET_PROJECT = {}   # 工单 id -> 项目；工单只增不换项目，进程内记住即可


def _lookup_project(ctx, tid):
    """按目录反查工单归属：唯一命中才算，多个项目下同时存在就拒绝猜。"""
    if not tid:
        return ""
    listed = ctx.api.call("store.glob", {
        "module": "agent/tickets",
        "pattern": "projects/*/tickets/%s/ticket.yaml" % tid}, caller=None)
    owners = [str(rel).split("/")[1] for rel in (listed.get("items") or [])]
    if len(owners) > 1:
        raise ctx.ApiError(module_text("agent/tickets", "ambiguous", ticket=tid, owners=", ".join(sorted(owners))), code="ticket_ambiguous", status=409)
    if owners:
        _TICKET_PROJECT[tid] = owners[0]
        return owners[0]
    return ""


def _ticket_path(ctx, ticket_id, project=None):
    """工单文件路径：项目目录下的 tickets/<id>/ticket.yaml。

    工单必属项目，路径就带项目。只给 id 时按目录反查归属；反查不到就退到"无项目
    前缀"的位置——那里迁移后一定是空的，所以读不到别人的单，不会串档。
    """
    tid = str(ticket_id or "")
    pj = str(project or "").strip() or _TICKET_PROJECT.get(tid, "")
    if not pj:
        pj = _lookup_project(ctx, tid)
        if pj:
            _TICKET_PROJECT[tid] = pj
    return _pure.record_path({"paths": _cfg_paths(ctx), "id": tid, "project": pj}).get("path") or ""


def _route_record_path(ctx, payload):
    """需求层取路径：给了项目就用，没给就按目录反查（反查不到的路径必然读不到东西）。"""
    p = dict(payload or {})
    p.setdefault("paths", _cfg_paths(ctx))
    tid = str(p.get("id") or "")
    pj = str(p.get("project") or "").strip()
    if not pj:
        pj = _TICKET_PROJECT.get(tid) or _lookup_project(ctx, tid)
    return _pure.record_path({"paths": p.get("paths") or {},
                              "id": p.get("id"), "project": pj})


def _project_state(ctx, project):
    name = str(project or "").strip()
    if not name:
        return {"archived": False, "exists": False}
    paths = _cfg_paths(ctx)
    pr = paths.get("project_record") or ""
    row = ctx.api.call("store.read", {
        "module": "agent/projects",
        "path": pr.format(project=name) if pr else name}, caller=None)
    rec = row.get("value") or {}
    return {"archived": rec.get("archived") is True,
            "exists": row.get("value") is not None}


def _err(ctx, code, status, message):
    return _as_handler(_pure.err)(ctx, {
        "code": code, "status": status, "message": message})


def _route_send(ctx, payload):
    """发消息闭环：工单守卫（结单只读）→ 项目守卫（归档只读）→ 解析目标 → 追加 → 派发。

    守卫必须放在写之前：前端把按钮灰掉是提示，这里才是真正拦得住的地方。
    """
    shape = _pure.validate_text(dict(text=payload.get("text"), tpl=_msg_tpl(ctx)))
    if shape.get("ok") is False:
        return _err(ctx, shape.get("code"), shape.get("status"), shape.get("error"))
    text = shape.get("text") or ""
    if not text.strip():
        return _err(ctx, "empty_text", 400, "")
    tid = payload.get("id") or ""
    tpl = _msg_tpl(ctx)
    row = ctx.api.call("store.read", {"module": "agent/tickets",
                                      "path": _ticket_path(ctx, tid)}, caller=None)
    rec = row.get("value")
    if rec is None:
        return _err(ctx, "not_found", 404, tpl.get("missing") or "")
    guard = _pure.guard_open({"rec": rec, "tpl": tpl})
    if guard.get("ok") is False:
        return _err(ctx, guard.get("code"), guard.get("status"), guard.get("error"))
    proj = _project_state(ctx, rec.get("project"))
    if proj.get("archived"):
        return _err(ctx, "project_archived", 409, tpl.get("project_archived") or "")
    sid = rec.get("pm")
    if not sid:
        return _err(ctx, "no_session", 409, tpl.get("pm_started") or "")
    view = _as_handler(_pure.view)(ctx, {"rec": rec})
    profile = payload.get("llm_profile")
    idle_project = payload.get("idle_project")
    if idle_project is not None:
        if (not profile or payload.get("interrupt") or payload.get("acknowledge")
                or rec.get("id") != tid or rec.get("project") != idle_project or not proj["exists"]
                or rec.get("frozen") or not ctx.cluster.admit() or sid in ctx.runtime.active_keys()):
            return _err(ctx, "schedule_busy", 409, module_text("agent/tickets", "schedule_busy"))
    view["effects"] = [
        dict(kind="update", module="agent/logs", path=_journal.path(ctx, sid), fn="tickets.append",
             args=dict(owner=sid, ticket=tid, text=text, request_id=payload.get("request_id"), llm_profile=profile,
                       available_profiles=_journal.available_profiles(ctx),
                       interrupt=payload.get("interrupt") is True,
                       acknowledge=payload.get("acknowledge"), now=ctx.api.call("clock.now", {}, caller=None)["ts"])),
        {"kind": "dispatch", "id": "ticket-run", "key": sid, "input": {"id": sid}, "queue": True},
    ]
    if idle_project is not None:
        view["effects"][0]["claim"] = sid
        view["effects"][0]["args"]["idle_project"] = idle_project
    return view


def _record_event(ctx, rec, tpl, **fields):
    args = dict(id=rec["id"], project=rec["project"], owner=rec.get("pm"),
                now=ctx.api.call("clock.now", {}, caller=None)["iso"],
                closed_text=tpl.get("ticket_closed") or "", **fields)
    result = ctx.api.call("store.update", dict(module="agent/tickets",
                          path=_ticket_path(ctx, rec["id"], rec["project"]),
                          claim=rec["id"] if fields.get("verdict") else None,
                          fn="tickets.record_event", args=args), caller=None)
    if not result.get("ok"):
        return _err(ctx, result.get("code") or "ticket_changed", result.get("status") or 409,
                    result.get("error") or module_text("agent/tickets", "ticket_changed"))
    return result["value"]


def _route_note_write(ctx, payload):
    """追加备注：同一套守卫，追加后立即落盘并回视图。"""
    tid = payload.get("id") or ""
    tpl = _msg_tpl(ctx)
    row = ctx.api.call("store.read", {"module": "agent/tickets",
                                      "path": _ticket_path(ctx, tid)}, caller=None)
    rec = row.get("value")
    if rec is None:
        return _err(ctx, "not_found", 404, tpl.get("missing") or "")
    guard = _pure.guard_open({"rec": rec, "tpl": tpl})
    if guard.get("ok") is False:
        return _err(ctx, guard.get("code"), guard.get("status"), guard.get("error"))
    if _project_state(ctx, rec.get("project")).get("archived"):
        return _err(ctx, "project_archived", 409, tpl.get("project_archived") or "")
    shape = _pure.validate_text(dict(text=payload.get("text"), limit=payload.get("limit"), tpl=tpl))
    if shape.get("ok") is False:
        return _err(ctx, shape.get("code"), shape.get("status"), shape.get("error"))
    text = (shape.get("text") or "").strip()
    if not text:
        return _err(ctx, "empty_text", 400, "")
    rec2 = _record_event(ctx, rec, tpl, text=text)
    if rec2.get("ok") is False:
        return rec2
    return {
        "ok": True,
        "ticket": rec2.get("id"),
        "project": rec2.get("project"),
        "note": text,
        "history_count": len(rec2.get("history") or []),
    }


def _ticket_sessions(ctx, rec):
    """Only the journal bound to this ticket may be paused or stopped."""
    owner = rec.get("pm")
    if not owner:
        return []
    path = _cfg_logs(ctx)["session"].format(id=owner)
    item = ctx.api.call("store.read", dict(module="agent/logs", path=path), caller=None).get("value")
    if not item:
        return []
    if (item.get("id"), item.get("ticket"), item.get("project")) != (owner, rec["id"], rec["project"]):
        raise ctx.ApiError(module_text("agent/tickets", "ownership_changed"),
                           code="journal_owner", status=409)
    return [(path, item)]


def _freeze_effects(ctx, out, sessions, now, frozen, text):
    ticket = out["rec"]
    tid = ticket["id"]
    update = dict(kind="update", fn="tickets.apply_freeze")
    effects = [dict(update, module="agent/tickets", path=_ticket_path(ctx, tid, ticket.get("project")),
                    claim=tid,
                    args=dict(ticket=tid, frozen=frozen, now=now, text=text,
                              reason=(ticket.get("frozen") or {}).get("reason", ""),
                              released=bool(out.get("release"))))]
    affected = set(out["locked" if frozen else "release"])
    for path, session in sessions:
        if session["id"] in affected:
            effects.append(dict(update, module="agent/logs", path=path,
                                args=dict(ticket=tid, session=session["id"], frozen=frozen, text=text, now=now)))
    return effects


def _route_freeze(ctx, payload):
    """冻结工单：守卫 → frozen 位 + 会话 manual_freeze 锁 → 停在途 → 落盘清单。

    冻结是「人叫停」：停自动驱动、停续跑、停定时器，解冻或人工插话才解锁。
    在途的这一轮也停（同结单回收范式）；写盘交需求 runtime.apply。
    """
    tpl = _msg_tpl(ctx)
    row = ctx.api.call("store.read", {"module": "agent/tickets",
                                      "path": _ticket_path(ctx, payload.get("id"))}, caller=None)
    rec = row.get("value")
    if rec is None:
        return _err(ctx, "not_found", 404, tpl.get("missing") or "")
    guard = _pure.guard_open({"rec": rec, "tpl": tpl})
    if guard.get("ok") is False:
        return _err(ctx, guard.get("code"), guard.get("status"), guard.get("error"))
    if _project_state(ctx, rec.get("project")).get("archived"):
        return _err(ctx, "project_archived", 409, tpl.get("project_archived") or "")
    sess_rows = _ticket_sessions(ctx, rec)
    now = ctx.api.call("clock.now", {}, caller=None)
    out = _as_handler(_pure.freezep)(ctx, {
        "rec": rec, "sessions": [r for _p, r in sess_rows], "now": now.get("iso"),
        "reason": payload.get("reason"), "tpl": tpl})
    origin = payload.get("origin")
    for _p, s in sess_rows:
        # The worker that hit its own limit is calling this pause; it returns as soon
        # as the freeze is written. Waiting for it here would wait for this call.
        if origin and s.get("id") == origin:
            continue
        ctx.runtime.stop(s.get("id") or "")
    effects = _freeze_effects(ctx, out, sess_rows, now["iso"], True,
                              out["rec"]["frozen"]["reason"] or tpl.get("frozen") or "")
    return {"ok": True, "ticket": out["rec"].get("id"),
            "project": out["rec"].get("project"), "frozen": True,
            "locked": out.get("locked") or [], "effects": effects}


def _route_unfreeze(ctx, payload):
    """解冻工单：清 frozen 位 + 清 manual_freeze 锁 → 放行会话立即自动续跑。

    只清冻结锁，运行期机制锁（同签名循环/绑定错位/环境损坏）不随解冻放开。
    放行即派发 ticket-run，解冻不等人再点一下。写盘交需求 runtime.apply。
    """
    tpl = _msg_tpl(ctx)
    row = ctx.api.call("store.read", {"module": "agent/tickets",
                                      "path": _ticket_path(ctx, payload.get("id"))}, caller=None)
    rec = row.get("value")
    if rec is None:
        return _err(ctx, "not_found", 404, tpl.get("missing") or "")
    guard = _pure.guard_open({"rec": rec, "tpl": tpl})
    if guard.get("ok") is False:
        return _err(ctx, guard.get("code"), guard.get("status"), guard.get("error"))
    if _project_state(ctx, rec.get("project")).get("archived"):
        return _err(ctx, "project_archived", 409, tpl.get("project_archived") or "")
    sess_rows = _ticket_sessions(ctx, rec)
    now = ctx.api.call("clock.now", {}, caller=None)
    for _, session in sess_rows:
        if session.get("id") and (session.get("meta") or {}).get("serial"):
            with ctx.storage.claim("agent/logs", session["id"], inspecting=True) as available:
                if not available:
                    return _err(ctx, "still_pausing", 409, module_text("agent/tickets", "wait_for_stop"))
    out = _as_handler(_pure.unfreezep)(ctx, {
        "rec": rec, "sessions": [r for _p, r in sess_rows], "now": now.get("iso"),
        "tpl": tpl})
    effects = _freeze_effects(ctx, out, sess_rows, now["iso"], False, tpl.get("unfrozen") or "")
    for sid in out.get("release") or []:
        effects.append({"kind": "dispatch", "id": "ticket-run",
                        "key": sid, "input": {"id": sid}})
    return {"ok": True, "ticket": out["rec"].get("id"),
            "project": out["rec"].get("project"), "frozen": False,
            "released": out.get("release") or [], "effects": effects}


def _route_create(ctx, payload):
    """Only a caller-supplied occurrence ID can identify a replay."""
    meta = payload.get("meta")
    if meta is not None and not isinstance(meta, dict):
        return _err(ctx, "invalid_ticket_meta", 400, module_text("agent/tickets", "invalid_meta"))
    shape = _pure.validate_create(dict(payload, tpl=_msg_tpl(ctx)))
    if shape.get("ok") is False:
        return _err(ctx, shape.get("code"), shape.get("status"), shape.get("error"))
    request_id = payload.get("request_id")
    if request_id is None:
        return _create(ctx, payload)
    if not isinstance(request_id, str) or not request_id.strip():
        return _err(ctx, "invalid_request_id", 400, module_text("agent/tickets", "invalid_request_id"))
    project = payload.get("project")
    key = _digest(ctx, [project, request_id])
    address = dict(module="agent/tickets", path="requests/" + key + ".yaml")
    signature = _digest(ctx, {k: v for k, v in payload.items() if k != "prerequisite_error"})
    existing = ctx.api.call("store.read", address, caller=None)
    if existing.get("bad") or existing.get("ok") is False:
        return _err(ctx, "request_read", 409, module_text("agent/tickets", "request_unavailable"))
    first = existing.get("value")
    if first is None:
        view = _create(ctx, payload)
        if not view.get("rec"):
            return view
        record = dict(ticket=view["rec"]["id"], signature=signature)
        saved = ctx.api.call("store.cas", dict(address, expected=None, value=record), caller=None)
        if saved.get("ok"):
            return view
        first = saved.get("current")
    if not isinstance(first, dict) or not isinstance(first.get("ticket"), str) or not first["ticket"]:
        return _err(ctx, "request_read", 409, module_text("agent/tickets", "request_unavailable"))
    if first.get("signature") != signature:
        return _err(ctx, "request_conflict", 409, module_text("agent/tickets", "request_conflict"))
    tid = first["ticket"]
    view = _reuse_created(ctx, tid, project)
    if not view:
        return _err(ctx, "request_incomplete", 409, module_text("agent/tickets", "request_incomplete", ticket=tid))
    return view


def _digest(ctx, value):
    text = ctx.api.call("codec.json_encode", dict(value=_pure.ordered(value)), caller=None)["text"]
    return ctx.api.call("codec.digest", dict(text=text), caller=None)["hex"]


def _reuse_created(ctx, ticket_id, project=None):
    """重放：按票据 id 读回原单并出视图，不再落盘、不再派发。"""
    if not ticket_id:
        return None
    row = ctx.api.call("store.read", {
        "module": "agent/tickets", "path": _ticket_path(ctx, ticket_id, project)}, caller=None)
    rec = row.get("value")
    if (not isinstance(rec, dict) or rec.get("id") != ticket_id or not isinstance(rec.get("pm"), str) or not rec["pm"]
            or rec.get("project") != project or row.get("bad")):
        return None
    owner = rec["pm"]
    saved = ctx.api.call("store.read", dict(module="agent/logs", path=_journal.path(ctx, owner)), caller=None)
    journal = saved.get("value")
    if (saved.get("bad") or not isinstance(journal, dict) or journal.get("id") != owner
            or journal.get("ticket") != ticket_id or journal.get("project") != project
            or not _journal.reusable(ctx, journal)):
        return None
    view = _as_handler(_pure.view)(ctx, {"rec": rec})
    view["rec"] = rec
    view["path"] = _ticket_path(ctx, rec.get("id"), rec.get("project"))
    view["reused"] = True
    view["effects"] = []
    return view


def _create(ctx, payload):
    profile = (payload.get("meta") or {}).get("llm_profile", "default")
    if profile not in _journal.available_profiles(ctx):
        return _err(ctx, "invalid_llm_profile", 400, module_text("agent/tickets", "profile_required"))
    if payload.get("prerequisite_error"):
        return _err(ctx, "invalid_prerequisite", 400, payload["prerequisite_error"])
    paths = _cfg_paths(ctx)
    vproj = _as_handler(_pure.validate_project)(ctx, {
        "project": payload.get("project"),
        "tpl": _msg_tpl(ctx).get("missing_project") or ""})
    if vproj.get("ok") is False:
        return _as_handler(_pure.err)(ctx, {
            "code": "missing_project", "status": 400,
            "message": vproj.get("error")})
    pr = paths.get("project_record") or ""
    pname = payload.get("project") or ""
    prow = ctx.api.call("store.read", {
        "module": "agent/projects",
        "path": pr.format(project=pname) if pr else pname}, caller=None)
    if prow.get("value") is None:
        return ctx.api.call("projects.missing", {"id": payload.get("project")}, caller=None)
    prec = prow.get("value") or {}
    if prec.get("id", pname) != pname:
        return ctx.api.call("projects.missing", {"id": pname}, caller=None)
    cguard = _pure.guard_create({
        "project_archived": prec.get("archived") is True,
        "tpl": _msg_tpl(ctx)})
    if cguard.get("ok") is False:
        return _as_handler(_pure.err)(ctx, {
            "code": cguard.get("code"), "status": cguard.get("status"),
            "message": cguard.get("error")})
    now = ctx.api.call("clock.now", {}, caller=None)
    day = str(now.get("iso") or "")[:10].replace("-", "")
    listed = ctx.api.call("store.glob", {
        "module": "agent/tickets", "pattern": paths.get("glob") or ""}, caller=None)
    ids = [str(i).split("/")[3] for i in (listed.get("items") or [])
           if str(i).count("/") == 4]
    baseline = _pure.next_n({"ids": ids, "day": day}).get("n") - 1
    n = ctx.api.call("store.next_seq", {
        "bucket": "ticket:" + day, "baseline": baseline}, caller=None).get("seq")
    fresh = _as_handler(_pure.newid)(ctx, {
        "today": now.get("iso"), "n": n})
    rec = _as_handler(_pure.build)(ctx, {
        "id": fresh.get("id"), "title": payload.get("title"),
        "goal": payload.get("goal"), "project": payload.get("project"),
        "meta": payload.get("meta"),
        "default_title": _msg_tpl(ctx).get("default_title") or "",
        "now": now.get("iso")})
    if ctx.api.call("store.exists", {
            "module": "agent/tickets",
            "path": _ticket_path(ctx, rec.get("id"), payload.get("project"))}, caller=None).get("exists"):
        tpl_conflict = _msg_tpl(ctx).get("ticket_conflict") or ""
        tid = rec.get("id") or ""
        return _as_handler(_pure.err)(ctx, {
            "code": "ticket_id_conflict", "status": 409,
            "message": tpl_conflict.format(id=tid) if tpl_conflict else ""})
    request = _pure.request_input(rec, payload.get("task"))
    if isinstance(request, dict):
        request = ctx.api.call("codec.json_encode", dict(value=request), caller=None)["text"]
    journal = _journal.create(ctx, rec, request)
    view = _as_handler(_pure.view)(ctx, {"rec": rec})
    _TICKET_PROJECT[str(rec.get("id") or "")] = str(rec.get("project") or "")
    path = _ticket_path(ctx, rec.get("id"), rec.get("project"))
    view["rec"] = rec
    view["path"] = path
    view["effects"] = [
        dict(kind="write", module="agent/tickets", path=path, value=rec),
        journal,
        dict(kind="dispatch", id="ticket-run", key=rec["pm"], input=dict(id=rec["pm"])),
    ]
    return view


def start(ctx):
    _journal.start(ctx)


def _route_close(ctx, payload):
    """Close the ticket and keep its journal as the sole transcript."""
    row = ctx.api.call("store.read", {"module": "agent/tickets",
                                      "path": _ticket_path(ctx, payload.get("id"))}, caller=None)
    rec = row.get("value") or {}
    if not rec:
        return _err(ctx, "not_found", 404, _msg_tpl(ctx).get("missing") or "")
    if _project_state(ctx, rec.get("project")).get("archived"):
        return _err(ctx, "project_archived", 409,
                    _msg_tpl(ctx).get("project_archived") or "")
    verdict = str(payload.get("verdict") or "").strip().lower()
    if rec.get("status") == "closed":
        _schedule.clear(ctx, rec)
        view = _as_handler(_pure.view)(ctx, {"rec": rec})
        if verdict != rec.get("verdict"):
            return _err(ctx, "ticket_closed", 409, module_text("agent/tickets", "closed_verdict"))
        return view
    if verdict not in ("accepted", "rejected"):
        return {"ok": False, "code": "verdict_required", "status": 400,
                "error": _msg_tpl(ctx).get("close_verdict_required") or module_text("agent/tickets", "missing_verdict")}
    sessions = _ticket_sessions(ctx, rec)
    tpl = _msg_tpl(ctx)
    closed = _record_event(ctx, rec, tpl, verdict=verdict, summary=payload.get("summary"),
                           accepted_text=tpl.get("close_accepted") or "",
                           rejected_text=tpl.get("close_rejected") or "")
    if closed.get("ok") is False:
        return closed
    _schedule.clear(ctx, closed)
    for _, owner in sessions:
        if owner["id"] != payload.get("session"):
            ctx.runtime.stop(owner["id"])
    return _as_handler(_pure.view)(ctx, {"rec": closed})


def _ownership(ctx):
    def records(module, pattern):
        paths = ctx.api.call("store.glob", dict(module=module, pattern=pattern), caller=None)["items"]
        for path in paths:
            result = ctx.api.call("store.read", dict(module=module, path=path), caller=None)
            row = result.get("value")
            if module == "agent/logs":
                sid = path.rsplit("/", 1)[-1].removesuffix(".yaml")
                if not isinstance(row, dict):
                    if not result.get("exists"):
                        raise ctx.ApiError("History changed. Reopen storage.", code="ownership", status=409)
                    raw = ctx.api.call("store.read_text", dict(module=module, path=path), caller=None)["value"]
                    row = dict(id=sid, unknown_history=raw, history_issue="empty" if not raw.strip() else "unreadable")
                elif not row.get("id"):
                    row = dict(row, id=sid, history_issue="filename ID")
                elif row["id"] != sid:
                    row = dict(row, history_issue="different ID", filename_id=sid)
            elif not isinstance(row, dict) or not row.get("id"):
                raise ctx.ApiError(f"Unreadable ticket record: {path}", code="ownership", status=409)
            yield path, row

    tickets = [row for _, row in records("agent/tickets", "projects/*/tickets/*/ticket.yaml")]
    bindings = {(row.get("project"), row["id"]) for row in tickets}
    protected = {row.get("pm") for row in tickets}
    protected.update(role.get("session") for row in tickets for role in row.get("roles") or [])
    owners = {sid: None for sid in protected if sid}
    records_by_path = dict(records("agent/logs", _cfg_logs(ctx)["session_glob"]))
    detached = {}
    seen = set()
    for path, row in records_by_path.items():
        sid = row["id"]
        if sid in seen:
            raise ctx.ApiError("Session ownership is ambiguous.", code="ownership", status=409)
        seen.add(sid)
        if sid in protected or (row.get("project"), row.get("ticket")) in bindings:
            owners[sid] = row
        elif row.get("ticket") and not row.get("filename_id"):
            detached[sid] = (path, row)
        if row.get("filename_id"):
            owners.setdefault(row["filename_id"], None)
    return tickets, records_by_path, owners, detached


def _history_plan(ctx):
    tickets, records, owners, detached = _ownership(ctx)
    rows = list(records.values())
    counts, plan = ctx.storage.history_inventory(owners, rows, detached, tickets)
    counts.update(ctx.runtime.model_activity(owners))
    counts.update(tickets=len(tickets), sessions=sum(bool(row) for row in owners.values()),
                  detached_sessions=len(detached), unfinished_requests=sum(bool(r.get("in_flight")) for r in rows))
    counts["record_notes"] = ", ".join(f"{path} ({r['history_issue']})" for path, r in records.items()
                                       if r.get("history_issue")) or "None"
    unbound = {path: row for path, row in records.items() if not row["id"] and row.get("history_issue") == "filename ID"
               and row.get("status") == "idle" and not any(row.get(k) for k in ("project", "ticket", "journal", "in_flight"))}
    counts["unbound"] = len(unbound)
    scope = dict(plan=plan, sessions=detached, owners=sorted(owners), unbound=unbound)
    review = _digest(ctx, scope) if detached or unbound or any(plan.values()) else ""
    return dict(counts=counts, review=review), plan, detached, records, unbound


async def _storage_status(ctx, payload):
    import asyncio
    return (await asyncio.to_thread(_history_plan, ctx))[0]


def _validate_sessions(ctx, selected, retained):
    kept = {r["journal"]["id"] for r in retained if r.get("journal")}
    if any(r.get("journal") and r["journal"]["id"] in kept for _, r in selected.values()):
        raise ctx.ApiError("Shared journal detected.", code="ownership", status=409)
    for sid, (path, row) in selected.items():
        if not sid or "/" in sid or "\\" in sid or sid in (".", "..") or path != _cfg_logs(ctx)["session"].format(id=sid):
            raise ctx.ApiError("Invalid session path.", code="ownership", status=409)


def _purge_session_records(ctx, selected):
    logs = "agent/logs"
    for sid, (path, row) in selected.items():
        ctx.storage.erase_session_indexes(row.get("project"), row.get("ticket"), sid, row.get("journal"))
        for folder in ("wire/", "sessions/archive/"):
            ctx.api.call("store.remove_dir", dict(module=logs, path=folder + sid), caller=None)
        ctx.api.call("store.remove", dict(module=logs, path=path), caller=None)


def _clean_reviewed(ctx, review):
    from contextlib import ExitStack

    def changed():
        raise ctx.ApiError("History or activity changed. Review storage again.", code="history_changed", status=409)

    if not review:
        changed()
    with ExitStack() as held:
        tickets, records, owners, detached = _ownership(ctx)
        for sid in sorted(set(owners) | {r["id"] for r in records.values()}):
            if not held.enter_context(ctx.storage.claim("agent/logs", sid)):
                changed()
        report, plan, selected, current, unbound = _history_plan(ctx)
        counts = report["counts"]
        if (review != report["review"] or current != records or ctx.runtime.active_keys()
                or counts["inference"] or counts["embeddings"] or counts["queued_runs"]
                or counts["unreadable_indexes"] or counts["orphan_journals"]):
            changed()
        retained = [r for r in current.values() if r["id"] not in selected]
        _validate_sessions(ctx, selected, retained)
        ctx.storage.remove_unowned_history(plan)
        _purge_session_records(ctx, selected)
        for path in unbound:
            if path != _cfg_logs(ctx)["session"].format(id=""):
                changed()
            ctx.api.call("store.remove", dict(module="agent/logs", path=path), caller=None)
    return dict(removed=len(selected) + len(unbound) + sum(map(len, plan.values())))


async def _cleanup(ctx, payload):
    import asyncio
    return await asyncio.to_thread(_clean_reviewed, ctx, payload.get("review"))


async def _probe(ctx, url, model, generation):
    if not model:
        return dict(state="unconfigured")
    suffix = "/v1" if generation else "/api/embed"
    local = (url or "").rstrip("/")
    base = local.removesuffix(suffix)
    ports = ctx.cfg["llm"].get("ollama_ports", ())
    endpoints = {f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in ports}
    if not local.endswith(suffix) or base not in endpoints:
        return dict(state="not_probed", model=model)
    endpoint = base + ("/api/ps" if generation else "/api/tags")
    start = ctx.api.call("clock.now", {}, caller=None)["ts"]
    state = "unreachable"
    try:
        response = await ctx.api.acall("net.request", dict(url=endpoint, timeout=policy.tickets.model_probe_seconds, method="GET"), caller=None)
        if response.get("ok") and response.get("status", 200) == 200:
            state = "invalid_response"
            body = ctx.api.call("codec.json_decode", {"text": response["text"]}, caller=None)["value"]
            rows = body.get("models")
            if isinstance(rows, list) and all(isinstance(r, dict) and (r.get("name") or r.get("model")) for r in rows):
                found = any(model in (r.get("name"), r.get("model")) for r in rows)
                if generation:
                    state = "resident" if found else "not_resident"
                else:
                    state = "installed" if found else "not_listed"
        elif response.get("status") == 404:
            state = "unsupported"
    except Exception:
        # Do not forward transport details or an upstream error body to the console.
        pass
    end = ctx.api.call("clock.now", {}, caller=None)["ts"]
    return dict(state=state, model=model, elapsed_ms=max(0, round((end-start)*1000)))


async def _models(ctx, payload):
    import asyncio
    config = ctx.cfg.get("llm") or {}
    profiles = {"default": config, **(config.get("profiles") or {})}
    items = [dict(profile=name, model=row["model"], capacity=row.get("context_length"))
             for name, row in profiles.items() if row.get("model")]
    efforts = config.get("ollama_reasoning_effort") or {}
    for item in items:
        if item["model"] in efforts:
            effort = efforts[item["model"]]
            item["reasoning"] = ("on" if effort else "off") if isinstance(effort, bool) else effort
    probe = payload.get("probe")
    if probe is None and ctx.cfg.get("pc_route") == "local" and any(i["profile"] == "pc" for i in items):
        items = [item for item in items if item["profile"] != "default"]
    if probe is not None:
        target = next((row for row in items if row["profile"] == probe), None)
        if target is None:
            return _err(ctx, "invalid_llm_profile", 400, module_text("agent/tickets", "unknown_profile"))
        vectors = ctx.cfg.get("todos") or {}
        generation, embedding = await asyncio.gather(
            _probe(ctx, profiles[probe].get("base_url"), target["model"], True),
            _probe(ctx, vectors.get("embedding_url"),
                   vectors.get("embedding_model"), False))
        target.update(generation=generation, embedding=embedding)
    return dict(items=items)


def _delete(ctx, payload):
    import re
    from contextlib import ExitStack

    def call(name, **args):
        return ctx.api.call(name, args, caller=None)

    def fail(message):
        raise ctx.ApiError(message, code="delete_conflict", status=409)

    def valid(value):
        return (isinstance(value, str) and re.fullmatch(rf"[\w.-]{{1,{policy.tickets.id_chars}}}", value)
                and value not in (".", ".."))

    def record(module, path):
        return call("store.read", module=module, path=path).get("value") or {}

    project, ids = payload.get("project"), payload.get("ids")
    project_purge = payload.get("project_purge") is True
    if (payload.get("permanent") is not True or not valid(project) or not isinstance(ids, list)
            or (not ids and not project_purge) or not all(valid(tid) for tid in ids) or len(set(ids)) != len(ids)):
        fail("Confirm the exact ticket selection and project.")
    paths = {tid: _ticket_path(ctx, tid, project) for tid in ids}
    owners = {}
    for tid, path in paths.items():
        ticket = record("agent/tickets", path)
        if (ticket.get("id") != tid or ticket.get("project") != project
                or not path.endswith("/" + tid + "/ticket.yaml")):
            fail("Ticket selection changed. Refresh the list.")
        expected = payload.get("owners")
        if not isinstance(expected, dict) or tid not in expected or expected[tid] != ticket.get("pm"):
            fail("The selected ticket has changed. Refresh and confirm the selection again.")
        if ticket.get("parent") and ticket["parent"] not in ids:
            fail("Select the parent ticket as well.")
        if any(child not in ids for child in ticket.get("children") or []):
            fail("Select the child tickets as well.")
        if ticket.get("pm"):
            owners[ticket["pm"]] = tid
    logs = "agent/logs"
    sessions = {}
    retained = []
    for path in call("store.glob", module=logs, pattern=_cfg_logs(ctx)["session_glob"])["items"]:
        row = record(logs, path)
        sid = row.get("id")
        same_project = row.get("project") == project
        if sid not in owners and not (same_project and (project_purge or row.get("ticket") in ids)):
            retained.append(row)
            continue
        if (not valid(sid) or not same_project or (not project_purge and row.get("ticket") not in ids)
                or owners.get(sid, row.get("ticket")) != row.get("ticket") or sid in sessions):
            fail("Conflicting session ownership. No tickets deleted.")
        sessions[sid] = (path, row)
    with ExitStack() as held:
        for sid in sorted(set(sessions) | set(owners)):
            if not valid(sid) or not held.enter_context(ctx.storage.claim(logs, sid)):
                fail("A selected ticket is active. Pause it and wait for the current operation to stop.")
        for tid, path in paths.items():
            current = record("agent/tickets", path)
            if current.get("id") != tid or current.get("pm") != payload["owners"][tid]:
                fail("Ticket binding changed. Refresh and try again.")
        for path, row in sessions.values():
            if record(logs, path) != row:
                fail("Activity changed. Refresh the selection.")
        removed = [row for _, row in sessions.values()]
        _validate_sessions(ctx, sessions, retained)
        unused = ctx.storage.unused_sources(removed, retained)
        requests = []
        for path in call("store.glob", module="agent/tickets", pattern="requests/*.yaml")["items"]:
            if record("agent/tickets", path).get("ticket") in ids:
                requests.append(path)
        for effect in call("artifacts.purge", tickets=ids)["effects"]:
            result = call("store.update", **{k: v for k, v in effect.items() if k != "kind"})
            if not result.get("ok"):
                fail(result.get("error") or module_text("agent/tickets", "index_failed"))
        _purge_session_records(ctx, sessions)
        for digest in unused:
            call("store.remove", module=logs, path="context/" + digest + ".json")
        for path in requests:
            call("store.remove", module="agent/tickets", path=path)
        for tid, path in paths.items():
            folder = path.rsplit("/", 1)[0]
            _schedule.clear(ctx, record("agent/tickets", path))
            identifier = call("store.id", value=tid)["id"]
            owner = call("store.id", value=project)["id"]
            if not identifier or not owner:
                fail("Invalid ticket path.")
            private = f"projects/{owner}/tickets/{identifier}"
            for module in ("agent/artifacts", logs):
                call("store.remove_dir", module=module, path=private)
            call("store.remove_dir", module="agent/tickets", path=folder)
            _TICKET_PROJECT.pop(tid, None)
        for path in call("store.glob", module="agent/nodes", pattern="leases/*.yaml")["items"]:
            lease = record("agent/nodes", path)
            if (lease.get("project") in (None, project)
                    and (lease.get("ticket") in ids or lease.get("owner") in sessions
                         or (project_purge and lease.get("project") == project))):
                call("store.remove", module="agent/nodes", path=path)
    return {"deleted": ids}


def _edit(ctx, payload):
    tid = payload["id"]
    project = payload["project"]
    state = _project_state(ctx, project)
    if not state["exists"] or state["archived"]:
        raise ctx.ApiError(module_text("agent/tickets", "inactive_project"), code="project_read_only", status=409)
    args = dict(payload, now=ctx.api.call("clock.now", {}, caller=None)["iso"])
    result = ctx.api.call("store.update", dict(module="agent/tickets",
                          path=_ticket_path(ctx, tid, project), fn="tickets.edit_record", args=args), caller=None)
    if not result.get("ok"):
        raise ctx.ApiError(result.get("error") or module_text("agent/tickets", "ticket_changed"),
                           code="edit_conflict", status=409)
    return _pure.view({"rec": result["value"]})


def _screen(ctx, payload):
    result = _as_handler(_pure.screen)(ctx, payload)
    path = _cfg_logs(ctx).get("session")
    rows = [row for row in result["items"] if path and row.get("pm") and row["status"] != "closed"]
    if not rows:
        return result
    requests = [dict(path=path.format(id=row["pm"]), claim=row["pm"] if row.get("frozen") else None)
                for row in rows]
    fields = ["id", "ticket", "project", "status", "meta.role_state", "meta.blocked.reason",
              "meta.recovery", "meta.practice_seq", "meta.llm_profile", "meta.interrupting"]
    heads = ctx.api.call("store.read_heads", dict(module="agent/logs", requests=requests, fields=fields), caller=None)
    for row, head in zip(rows, heads["items"], strict=True):
        record = head["fields"]
        if any(record.get(key) != row[name] for key, name in (("ticket", "id"), ("project", "project"), ("id", "pm"))):
            continue
        blocked = record.get("meta.blocked.reason") or record.get("meta.recovery")
        row.update(queued=record.get("status") == "queued", interrupting=bool(record.get("meta.interrupting")),
                   phase="blocked" if blocked else record.get("meta.role_state"),
                   rounds=record.get("meta.practice_seq"), profile=record.get("meta.llm_profile"))
        if row.get("frozen"):
            row["pausing"] = head["busy"]
    return result
