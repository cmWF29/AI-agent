"""Compute ticket records. The ticket-* demands orchestrate the lifecycle."""
from __future__ import annotations

from hive_policy import (TicketRecords, creation_digest, ticket_owner, deletion_path, execution_lease_path, module_text,
                         native_port, policy, project_record_path, scope_directory, valid_execution_lease)

from .private import _journal, _poll, _pure, _schedule


def setup(ctx):
    ctx.ticket_polls = {
        "ticket-recover": _poll.Poll("agent/logs", _journal.path(ctx, "*")),
        "ticket-due": _poll.Poll("agent/tickets", _schedule.PATTERN),
    }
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


def _as_handler(fn):
    def handler(ctx, payload):
        payload = dict(payload or {})
        clock = getattr(ctx, "clock", None)
        if "iso" not in payload and clock is not None:
            payload["iso"] = clock.iso_value
        return fn(payload)
    return handler


def _lookup_project(ctx, tid):
    """Resolve a unique owner in the current storage context, including private forks."""
    if not tid or any(ch in tid for ch in "*/?[]\\%:") or tid in (".", ".."):
        return ""
    records = TicketRecords(ctx.cfg)
    listed = ctx.api.call("store.glob", dict(module="agent/tickets", pattern=records.path("*", tid)), caller=None)
    owners = [key[0] for path in listed["items"] if (key := records.identity(path)) and key[1] == tid]
    if len(owners) > 1:
        raise ctx.ApiError(module_text("agent/tickets", "ambiguous", ticket=tid, owners=", ".join(sorted(owners))),
                           code="ticket_ambiguous", status=409)
    return owners[0] if owners else ""


def _ticket_path(ctx, ticket_id, project=None):
    tid = str(ticket_id or "")
    owner = str(project or "").strip() or _lookup_project(ctx, tid)
    return TicketRecords(ctx.cfg).path(owner, tid) if owner else None


def _route_record_path(ctx, payload):
    path = _ticket_path(ctx, payload["id"], payload.get("project"))
    if not path:
        return _err(ctx, "not_found", 404, _msg_tpl(ctx)["missing"].format(id=payload["id"]))
    return {"path": path}


def _read_ticket(ctx, tid):
    path = _ticket_path(ctx, tid)
    if not path:
        return {}
    result = ctx.api.call("store.read", dict(module="agent/tickets", path=path), caller=None)
    if result.get("ok") is False:
        raise ctx.ApiError(result["error"], code=result["code"], status=result["status"])
    return result


def _project_state(ctx, project):
    name = str(project or "").strip()
    if not name:
        return {"archived": False, "exists": False}
    row = ctx.api.call("store.read", dict(module="agent/projects", path=project_record_path(ctx.cfg, name)), caller=None)
    if row.get("ok") is False:
        raise ctx.ApiError(row["error"], code=row["code"], status=row["status"])
    rec = row.get("value")
    return {"archived": isinstance(rec, dict) and rec.get("archived") is True,
            "exists": isinstance(rec, dict) and rec.get("id") == name == project}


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
    row = _read_ticket(ctx, tid)
    rec = row.get("value")
    if rec is None:
        return _err(ctx, "not_found", 404, tpl.get("missing") or "")
    guard = _pure.guard_open({"rec": rec, "tpl": tpl})
    if payload.get("request_id") is not None and rec.get("pm"):
        saved = _journal.read(ctx, dict(id=rec["pm"]), ticket=rec)
        owner = saved["value"]
        if not _journal.bound(rec, owner):
            return _err(ctx, "journal_owner", 409, module_text("agent/tickets", "ownership_changed"))
        previous = _journal.retry(owner, payload)
        if previous is owner and (_journal.idle(owner, rec["project"]) or rec.get("status") == "closed"
                                  or rec.get("frozen")):
            return dict(_as_handler(_pure.view)(ctx, {"rec": rec}), effects=[])
        if previous is not None and previous is not owner:
            return previous
    else:
        saved = None
    if guard.get("ok") is False:
        return _err(ctx, guard.get("code"), guard.get("status"), guard.get("error"))
    if rec.get("frozen"):
        return _err(ctx, "ticket_frozen", 409, module_text("agent/tickets", "message_paused"))
    proj = _project_state(ctx, rec.get("project"))
    if proj.get("archived"):
        return _err(ctx, "project_archived", 409, tpl.get("project_archived") or "")
    sid = rec.get("pm")
    if not sid:
        return _err(ctx, "no_session", 409, tpl.get("pm_started") or "")
    # Verify the committed revision before the pure append enters the record lock.
    journal = saved or _journal.read(ctx, dict(id=sid), ticket=rec)
    if not _journal.bound(rec, journal["value"]):
        return _err(ctx, "journal_owner", 409, module_text("agent/tickets", "ownership_changed"))
    view = _as_handler(_pure.view)(ctx, {"rec": rec})
    profile = payload.get("llm_profile")
    idle_project = payload.get("idle_project")
    if idle_project is not None:
        if (not profile or payload.get("interrupt") or payload.get("acknowledge")
                or rec.get("id") != tid or rec.get("project") != idle_project or not proj["exists"]
                or rec.get("frozen") or not ctx.cluster.admit() or sid in ctx.runtime.active_keys()):
            return _err(ctx, "schedule_busy", 409, module_text("agent/tickets", "schedule_busy"))
    view["effects"] = [
        dict(kind="update", module="agent/logs", path=journal["path"], fn="tickets.append",
             args=dict(owner=sid, ticket=tid, project=rec["project"], text=text, request_id=payload.get("request_id"), llm_profile=profile,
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
                          claim=rec["id"],
                          fn="tickets.record_event", args=args), caller=None)
    if not result.get("ok"):
        return _err(ctx, result.get("code") or "ticket_changed", result.get("status") or 409,
                    result.get("error") or module_text("agent/tickets", "ticket_changed"))
    return result["value"]


def _route_note_write(ctx, payload):
    """追加备注：同一套守卫，追加后立即落盘并回视图。"""
    tid = payload.get("id") or ""
    tpl = _msg_tpl(ctx)
    row = _read_ticket(ctx, tid)
    rec = row.get("value")
    if rec is None:
        return _err(ctx, "not_found", 404, tpl.get("missing") or "")
    guard = _pure.guard_open({"rec": rec, "tpl": tpl})
    if guard.get("ok") is False:
        return _err(ctx, guard.get("code"), guard.get("status"), guard.get("error"))
    if _project_state(ctx, rec.get("project")).get("archived"):
        return _err(ctx, "project_archived", 409, tpl.get("project_archived") or "")
    shape = _pure.validate_text(dict(text=payload.get("text"), limit=policy.tickets.history_note_chars, tpl=tpl))
    if shape.get("ok") is False:
        return _err(ctx, shape.get("code"), shape.get("status"), shape.get("error"))
    text = (shape.get("text") or "").strip()
    if not text:
        return _err(ctx, "empty_text", 400, tpl["empty_note"])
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
    path = _journal.path(ctx, owner)
    item = ctx.api.call("store.read", dict(module="agent/logs", path=path), caller=None).get("value")
    if not item:
        return []
    if not _journal.bound(rec, item):
        raise ctx.ApiError(module_text("agent/tickets", "ownership_changed"),
                           code="journal_owner", status=409)
    return [(path, item)]


def _freeze_effects(ctx, out, sessions, now, frozen, text):
    ticket = out["rec"]
    tid = ticket["id"]
    update = dict(kind="update", fn="tickets.apply_freeze")
    effects = [dict(update, module="agent/tickets", path=_ticket_path(ctx, tid, ticket.get("project")),
                    claim=tid,
                    args=dict(project=ticket["project"], ticket=tid, frozen=frozen, now=now, text=text,
                              reason=(ticket.get("frozen") or {}).get("reason", ""),
                              released=bool(out.get("release"))))]
    affected = set(out["locked" if frozen else "release"])
    for path, session in sessions:
        if session["id"] in affected:
            effects.append(dict(update, module="agent/logs", path=path,
                                args=dict(project=ticket["project"], ticket=tid, session=session["id"],
                                          frozen=frozen, text=text, now=now)))
    return effects


def _stop_pending(ctx, sessions, origin, *, signal=True):
    """Report a pending stop separately from the saved ticket state."""
    pending = False
    for _, session in sessions:
        sid = session.get("id")
        if not sid or sid == origin:
            continue
        result = ctx.runtime.stop(sid) if signal else None
        if isinstance(result, dict) and result.get("ok") is False:
            pending = True
        elif hasattr(type(getattr(ctx, "storage", None)), "claim"):
            with ctx.storage.claim("agent/logs", sid, inspecting=True) as available:
                pending |= not available
    return pending


def _route_freeze(ctx, payload):
    """冻结工单：守卫 → frozen 位 + 会话 manual_freeze 锁 → 停在途 → 落盘清单。

    冻结是「人叫停」：停自动驱动、停续跑、停定时器，解冻或人工插话才解锁。
    在途的这一轮也停（同结单回收范式）；写盘交需求 runtime.apply。
    """
    tpl = _msg_tpl(ctx)
    row = _read_ticket(ctx, payload.get("id"))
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
    pending = _stop_pending(ctx, sess_rows, payload.get("origin"))
    effects = _freeze_effects(ctx, out, sess_rows, now["iso"], True,
                              out["rec"]["frozen"]["reason"] or tpl.get("frozen") or "")
    return {"ok": True, "ticket": out["rec"].get("id"),
            "project": out["rec"].get("project"), "frozen": True, "stop_pending": pending,
            "locked": out.get("locked") or [], "effects": effects}


def _route_unfreeze(ctx, payload):
    """解冻工单：清 frozen 位 + 清 manual_freeze 锁 → 放行会话立即自动续跑。

    只清冻结锁，运行期机制锁（同签名循环/绑定错位/环境损坏）不随解冻放开。
    放行即派发 ticket-run，解冻不等人再点一下。写盘交需求 runtime.apply。
    """
    tpl = _msg_tpl(ctx)
    row = _read_ticket(ctx, payload.get("id"))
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
        record = dict(project=project, ticket=view["rec"]["id"], signature=signature,
                      pending=_initial_binding(ctx, view))
        saved = ctx.api.call("store.cas", dict(address, expected=None, value=record), caller=None)
        if saved.get("ok"):
            return _reserved(view, address, record)
        first = saved.get("current")
    if not isinstance(first, dict) or not isinstance(first.get("ticket"), str) or not first["ticket"]:
        return _err(ctx, "request_read", 409, module_text("agent/tickets", "request_unavailable"))
    if first.get("project", project) != project or first.get("signature") != signature:
        return _err(ctx, "request_conflict", 409, module_text("agent/tickets", "request_conflict"))
    tid = first["ticket"]
    view = _reuse_created(ctx, tid, project)
    if first.get("pending"):
        if view:
            # The journal committed before the pending marker could be cleared.
            committed = {k: v for k, v in first.items() if k != "pending"}
            if not ctx.api.call("store.cas", dict(address, expected=first, value=committed), caller=None).get("ok"):
                view = None
        else:
            view = _resume_creation(ctx, payload, address, first)
    if not view:
        return _err(ctx, "request_incomplete", 409, module_text("agent/tickets", "request_incomplete", ticket=tid))
    return view


def _initial_binding(ctx, view):
    ticket = view["rec"]
    project = ctx.api.call("store.read", dict(module="agent/projects",
                           path=project_record_path(ctx.cfg, ticket["project"])), caller=None)["value"]
    return dict(created=ticket["created"], project_created=project.get("created"),
                ticket=creation_digest(ticket), journal=creation_digest(view["effects"][1]["value"]))


def _reserved(view, address, record):
    ticket, journal, _dispatch = view["effects"]
    for item in (ticket, journal):
        item["reservation"] = dict(path=address["path"], expected=record)
    return view


def _resume_creation(ctx, payload, address, record):
    """Only an explicit replay may complete a proven, still-empty initial destination."""
    pending = record["pending"]
    if not isinstance(pending, dict) or not isinstance(pending.get("created"), str):
        return
    tid, project = record["ticket"], record["project"]
    if ctx.api.call("store.exists", dict(module="agent/tickets", path=deletion_path(project)), caller=None)["exists"]:
        return
    ticket = ctx.api.call("store.read", dict(module="agent/tickets",
                          path=TicketRecords(ctx.cfg).path(project, tid)), caller=None)
    journal = ctx.api.call("store.read", dict(module="agent/logs",
                           path=_journal.path(ctx, ticket_owner(tid))), caller=None)
    if journal.get("exists") is not False or ticket.get("bad") or type(ticket.get("exists")) is not bool:
        return
    view = _create(ctx, payload, reserved=record)
    if not view.get("rec") or _initial_binding(ctx, view) != pending:
        return
    _reserved(view, address, record)
    if ticket["exists"]:
        if ticket.get("value") != view["rec"]:
            return
        view["effects"].pop(0)
    return view


def _digest(ctx, value):
    text = ctx.api.call("codec.json_encode", dict(value=_pure.ordered(value)), caller=None)["text"]
    return ctx.api.call("codec.digest", dict(text=text), caller=None)["hex"]


def _reuse_created(ctx, ticket_id, project=None):
    """重放：按票据 id 读回原单并出视图，不再落盘、不再派发。"""
    if not ticket_id:
        return None
    path = _ticket_path(ctx, ticket_id, project)
    if not path:
        return None
    row = ctx.api.call("store.read", dict(module="agent/tickets", path=path), caller=None)
    rec = row.get("value")
    if (not isinstance(rec, dict) or rec.get("id") != ticket_id or not isinstance(rec.get("pm"), str) or not rec["pm"]
            or rec.get("project") != project or row.get("bad")):
        return None
    owner = rec["pm"]
    saved = ctx.api.call("store.read", dict(module="agent/logs", path=_journal.path(ctx, owner)), caller=None)
    journal = saved.get("value")
    if (saved.get("bad") or not isinstance(journal, dict) or not _journal.bound(rec, journal)
            or not _journal.reusable(ctx, journal, ticket=rec)):
        return None
    view = _as_handler(_pure.view)(ctx, {"rec": rec})
    view["rec"] = rec
    view["path"] = path
    view["reused"] = True
    view["effects"] = []
    return view


def _create(ctx, payload, *, reserved=None):
    profile = (payload.get("meta") or {}).get("llm_profile", "default")
    if profile not in _journal.available_profiles(ctx):
        return _err(ctx, "invalid_llm_profile", 400, module_text("agent/tickets", "profile_required"))
    if payload.get("prerequisite_error"):
        return _err(ctx, "invalid_prerequisite", 400, payload["prerequisite_error"])
    vproj = _as_handler(_pure.validate_project)(ctx, {
        "project": payload.get("project"),
        "tpl": _msg_tpl(ctx).get("missing_project") or ""})
    if vproj.get("ok") is False:
        return _as_handler(_pure.err)(ctx, {
            "code": "missing_project", "status": 400,
            "message": vproj.get("error")})
    pname = payload["project"]
    pending = ctx.api.call("store.read", dict(module="agent/tickets", path=deletion_path(pname)), caller=None)
    if (pending.get("value") or {}).get("purge"):
        return _err(ctx, "delete_conflict", 409, module_text("agent/tickets", "deletion_pending"))
    state = _project_state(ctx, pname)
    if not state["exists"]:
        return ctx.api.call("projects.missing", dict(id=pname, tpl=_msg_tpl(ctx)["missing_project"]), caller=None)
    cguard = _pure.guard_create({
        "project_archived": state["archived"],
        "tpl": _msg_tpl(ctx)})
    if cguard.get("ok") is False:
        return _as_handler(_pure.err)(ctx, {
            "code": cguard.get("code"), "status": cguard.get("status"),
            "message": cguard.get("error")})
    records = TicketRecords(ctx.cfg)
    if reserved:
        now, fresh = dict(iso=reserved["pending"]["created"]), dict(id=reserved["ticket"])
    else:
        now = ctx.api.call("clock.now", {}, caller=None)
        day = str(now.get("iso") or "")[:10].replace("-", "")
        listed = ctx.api.call("store.glob", dict(module="agent/tickets", pattern=records.path("*", "T-*")), caller=None)
        ids = [key[1] for path in listed["items"] if (key := records.identity(path))]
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
    path = records.path(rec["project"], rec["id"])
    if not reserved and ctx.api.call("store.exists", dict(module="agent/tickets", path=path), caller=None).get("exists"):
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
    row = _read_ticket(ctx, payload.get("id"))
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
        if _stop_pending(ctx, _ticket_sessions(ctx, rec), payload.get("session"), signal=False):
            view["stop_pending"] = True
        return view
    if verdict not in ctx.tools.parameter("ticket_close", "verdict")["enum"]:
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
    view = _as_handler(_pure.view)(ctx, {"rec": closed})
    if _stop_pending(ctx, sessions, payload.get("session")):
        view["stop_pending"] = True
    return view


def _ownership(ctx):
    layout = TicketRecords(ctx.cfg)
    sessions = _journal.sessions(ctx)

    def records(module, pattern):
        paths = ctx.api.call("store.glob", dict(module=module, pattern=pattern), caller=None)["items"]
        for path in paths:
            result = ctx.api.call("store.read", dict(module=module, path=path), caller=None)
            row = result.get("value")
            if module == "agent/logs":
                sid = sessions.identity(path)
                if not isinstance(row, dict):
                    if not result.get("exists"):
                        raise ctx.ApiError("History changed. Reopen storage.", code="ownership", status=409)
                    raw = ctx.api.call("store.read_text", dict(module=module, path=path), caller=None)["value"]
                    row = dict(id=sid, history_issue="empty" if not raw.strip() else "unreadable")
                elif not row.get("id"):
                    row = dict(row, id=sid, history_issue="filename ID")
                elif row["id"] != sid:
                    row = dict(row, history_issue="different ID", filename_id=sid)
            elif not isinstance(row, dict) or layout.identity(path) != (row.get("project"), row.get("id")):
                raise ctx.ApiError(f"Unreadable ticket record: {path}", code="ownership", status=409)
            yield path, row

    tickets = [row for _, row in records("agent/tickets", layout.path("*", "*"))]
    bindings = {(row.get("project"), row["id"]) for row in tickets}
    protected = {row.get("pm") for row in tickets}
    protected.update(role.get("session") for row in tickets for role in row.get("roles") or [])
    owners = {sid: None for sid in protected if sid}
    records_by_path = dict(records("agent/logs", sessions.path("*")))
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
    counts, plan = ctx.storage.history_inventory(owners, rows, detached)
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
        if not sid or "/" in sid or "\\" in sid or sid in (".", "..") or path != _journal.path(ctx, sid):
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
        for sid in sorted(selected):
            if not held.enter_context(ctx.runtime.index_purge(sid)):
                changed()
        # The exact session purge below owns detached history until its binding is removed.
        ctx.storage.remove_unowned_history({
            key: [name for name in names if name not in selected]
            for key, names in plan.items()})
        _purge_session_records(ctx, selected)
        for path in unbound:
            if path != _journal.path(ctx, ""):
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
    if generation and (port := native_port(ctx.cfg, model)):
        base = f"http://127.0.0.1:{port}"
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
    records = TicketRecords(ctx.cfg)
    intent = dict(module="agent/tickets", path=deletion_path(project))
    previous = record(**intent)
    project_row = record("agent/projects", project_record_path(ctx.cfg, project))
    expected = payload.get("owners")
    if not isinstance(expected, dict) or set(expected) != set(ids):
        fail("Confirm each selected ticket owner.")
    selection = dict(project=project, created=project_row.get("created"), owners=expected, purge=project_purge)
    if previous and any(previous.get(key) != value for key, value in selection.items()):
        fail("A different deletion is pending. Retry its original selection.")
    paths = {tid: records.path(project, tid) for tid in ids}
    snapshots = {}
    owner = call("store.id", value=project)["id"]
    identifiers = {tid: call("store.id", value=tid)["id"] for tid in ids}
    if not owner or not all(identifiers.values()):
        fail("Invalid ticket path.")
    private = {tid: {module: scope_directory(ctx.cfg[module]["paths"], owner, identifier)
                     for module in ("artifacts", "logs")} for tid, identifier in identifiers.items()}
    owners = {}
    for tid, path in paths.items():
        ticket = record("agent/tickets", path)
        if previous and not ticket and not call("store.exists", module="agent/tickets", path=path)["exists"]:
            continue
        snapshots[tid] = ticket
        if previous and previous["tickets"].get(tid) != ticket.get("created"):
            fail("A ticket was replaced after deletion started.")
        if (ticket.get("id") != tid or ticket.get("project") != project
                or records.identity(path) != (project, tid)):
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
    for path in call("store.glob", module=logs, pattern=_journal.path(ctx, "*"))["items"]:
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
        for tid in sorted(ids):
            if not held.enter_context(ctx.storage.claim("agent/tickets", tid)):
                fail("A selected ticket is being changed. Retry after the operation finishes.")
        for sid in sorted(set(sessions) | set(owners)):
            if not valid(sid) or not held.enter_context(ctx.storage.claim(logs, sid)):
                fail("A selected ticket is active. Pause it and wait for the current operation to stop.")
        for tid, path in paths.items():
            current = record("agent/tickets", path)
            if current != snapshots.get(tid, {}):
                fail("Ticket binding changed. Refresh and try again.")
        for path, row in sessions.values():
            if record(logs, path) != row:
                fail("Activity changed. Refresh the selection.")
        _validate_sessions(ctx, sessions, retained)
        requests = {}
        for path in call("store.glob", module="agent/tickets", pattern="requests/*.yaml")["items"]:
            request = record("agent/tickets", path)
            if request.get("project") == project and (project_purge or request.get("ticket") in ids):
                requests[path] = request
        leases = {}
        selected_paths = {execution_lease_path(sid): sid for sid in set(sessions) | set(owners)}
        now = (ctx.storage.server_time() if hasattr(type(ctx.storage), "server_time")
               else call("clock.now")["ts"])
        for path in call("store.glob", module="agent/nodes", pattern="leases/*.yaml")["items"]:
            lease = record("agent/nodes", path)
            if path in selected_paths and (not valid_execution_lease(lease)
                    or lease["owner"] != selected_paths[path] or lease.get("project") not in (None, project)):
                fail(module_text("agent_common/store", "lease_corrupt"))
            if not isinstance(lease, dict):
                continue
            if (lease.get("project") in (None, project)
                    and (lease.get("ticket") in ids or lease.get("owner") in sessions
                         or (project_purge and lease.get("project") == project))):
                if not valid_execution_lease(lease):
                    fail(module_text("agent_common/store", "lease_corrupt"))
                if lease["state"] == "held" and lease["expires_at"] > now:
                    fail("A selected ticket has a live execution lease. Wait for it to stop.")
                leases[path] = lease
        bindings = {key: [row.get("ticket"), row.get("created"), (row.get("journal") or {}).get("id")]
                    for key, (_, row) in sessions.items()}
        if previous and any(previous["sessions"].get(key) != parts for key, parts in bindings.items()):
            fail("A selected journal changed while deletion was pending.")
        for sid in sorted(set(sessions) | set(owners)):
            if not held.enter_context(ctx.runtime.index_purge(sid)):
                fail("A selected ticket is still indexing. Retry after the current batch stops.")
        pending = previous or dict(selection, sessions=bindings,
                                   tickets={key: value.get("created") for key, value in snapshots.items()})
        if not previous and not call("store.cas", **intent, expected=None, value=pending).get("ok"):
            fail("Another deletion started. Refresh the selection.")
        purge = call("artifacts.purge", project=owner, tickets=list(identifiers.values()), project_purge=project_purge)
        for effect in purge["effects"]:
            result = call("store.update", **{k: v for k, v in effect.items() if k != "kind"})
            if not result.get("ok"):
                if not previous:
                    call("store.remove", **intent, expected=pending)
                fail(result.get("error") or module_text("agent/tickets", "index_failed"))
        for path, lease in leases.items():
            if call("store.remove", module="agent/nodes", path=path, expected=lease).get("conflict"):
                fail("An execution lease changed. Refresh before retrying.")
        _purge_session_records(ctx, sessions)
        for path, request in requests.items():
            if not call("store.remove", module="agent/tickets", path=path, expected=request).get("removed"):
                fail("A creation request changed. Retry its confirmed deletion.")
        for tid, path in paths.items():
            folder = records.directory(project, tid)
            if tid in snapshots:
                _schedule.clear(ctx, snapshots[tid])
            for module, directory in private[tid].items():
                call("store.remove_dir", module="agent/" + module, path=directory)
            call("store.remove_dir", module="agent/tickets", path=folder)
        if not project_purge:
            if not call("store.remove", **intent, expected=pending).get("removed"):
                fail("Deletion confirmation changed. Review the selection.")
    return {"deleted": ids}


def _edit(ctx, payload):
    tid = payload["id"]
    project = payload["project"]
    state = _project_state(ctx, project)
    if not state["exists"] or state["archived"]:
        raise ctx.ApiError(module_text("agent/tickets", "inactive_project"), code="project_read_only", status=409)
    args = dict(payload, now=ctx.api.call("clock.now", {}, caller=None)["iso"])
    result = ctx.api.call("store.update", dict(module="agent/tickets",
                          path=_ticket_path(ctx, tid, project), claim=tid, fn="tickets.edit_record", args=args), caller=None)
    if not result.get("ok"):
        raise ctx.ApiError(result.get("error") or module_text("agent/tickets", "ticket_changed"),
                           code=result.get("code") or "edit_conflict", status=result.get("status") or 409)
    return _pure.view({"rec": result["value"]})


def _screen(ctx, payload):
    result = _as_handler(_pure.screen)(ctx, payload)
    rows = [row for row in result["items"] if row.get("pm") and row["status"] != "closed"]
    if not rows:
        return result
    sessions = _journal.sessions(ctx)
    requests = [dict(path=sessions.path(row["pm"]), claim=row["pm"] if row.get("frozen") else None)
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
