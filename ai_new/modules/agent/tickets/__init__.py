"""Compute ticket records. The ticket-* demands orchestrate the lifecycle."""
from __future__ import annotations

from .private import _pure


def setup(ctx):
    for name, fn in [
        ("tickets.newid", _pure.newid),
        ("tickets.build", _pure.build),
        ("tickets.validate_project", _pure.validate_project),
        ("tickets.thread", _pure.thread),
        ("tickets.present", _pure.present),
        ("tickets.view", _pure.view),
        ("tickets.screen", _pure.screen),
        ("tickets.roles", _pure.roles),
        ("tickets.bindrole", _pure.bindrole),
        ("tickets.bindpm", _pure.bindpm),
        ("tickets.bindchild", _pure.bindchild),
        ("tickets.finish_apply", _pure.finish_apply),
        ("tickets.closefin", _pure.closefin),
        ("tickets.freezep", _pure.freezep),
        ("tickets.unfreezep", _pure.unfreezep),
        ("tickets.collect_session_ids", _pure.collect_session_ids),
        ("tickets.archive_transcript", _pure.archive_transcript),
        ("tickets.pick", _pure.pick),
        ("tickets.task_receipt", _pure.task_receipt),
        ("tickets.files_filter", _pure.files_filter),
        ("tickets.paths", _pure.paths),
        ("tickets.msg", _pure.msg),
        ("tickets.err", _pure.err),
        ("tickets.stale", _pure.stale),
    ]:
        ctx.api.register(name, _as_handler(fn), module="tickets")
    ctx.api.register("tickets.record_path", _route_record_path, module="tickets")
    ctx.api.register("tickets.close", _route_close, "结单：子单守卫→关闭→落盘→通知父单 PM", module="tickets")
    ctx.api.register("tickets.split", _route_split, "拆子单规划：守上限→给出子单清单；建单与挂链由需求显式遍历", module="tickets")
    ctx.api.register("tickets.append_child", _route_append_child,
                     "挂子单：产出锁内原子更新 effect，不用旧快照整档回写", module="tickets")
    ctx.api.register("tickets.stall_scan", _route_stall_scan, "停滞扫描：遍历在途→判定→开审计单", module="tickets")
    ctx.api.register("tickets.create", _route_create, "建工单：校验项目→造记录→拉 PM→落盘", module="tickets")
    # 发消息会驱动岗位会话（岗位能执行命令）：只给需求树在进程内调用。
    ctx.api.register("tickets.send", _route_send, "发消息：工单/项目守卫→解析目标→追加→派发",
                     module="tickets", internal=True)
    ctx.api.register("tickets.note_write", _route_note_write, "追加备注：守卫→追加→落盘", module="tickets")
    ctx.api.register("tickets.freeze", _route_freeze, "冻结工单：守卫→frozen 位+会话冻结锁→停在途→落盘", module="tickets")
    ctx.api.register("tickets.unfreeze", _route_unfreeze, "解冻工单：清 frozen 位+清冻结锁→放行会话自动续跑", module="tickets")
    _register_tools(ctx)
    return True


def _register_tools(ctx):
    """编排工具就是需求桥接：PM 握分单/派角色/结单，角色只读文档与记备注。

    kinds 按会话类型放行；岗位 tools 名单在 library 成形时再做第二道裁剪。
    """
    pm, role = ["pm"], ["role"]
    tools = [
        ("role_spawn", "Request a discipline at the next PM Todo decision. Use role_task for a correction. The PM session is reused. delivered confirms intake only. Check role_state for progress.",
         [{"name": "role", "type": "string", "desc": "Exact role ID, e.g. developer or tester-api.", "required": True},
          {"name": "display", "type": "string", "desc": "Ticket label. Defaults to the role ID for a new role.", "required": False},
          {"name": "task", "type": "string", "desc": "Goal, input and output paths, scope and acceptance criteria.", "required": True}],
         "ticket-role-spawn", pm),
        ("role_task", "Queue a correction for the PM Todo decision. Check the PM session, role_state and blocked_reason before retrying.",
         [{"name": "role", "type": "string", "desc": "Requested discipline ID.", "required": True},
          {"name": "text", "type": "string", "desc": "Only the gap and acceptance criteria for this correction.", "required": True},
          {"name": "stage", "type": "string", "desc": "Optional stage for PM consideration. This does not force a transition.", "required": False}],
         "ticket-role-task", pm),
        ("ticket_split", "PM only. Create independently verifiable children of this ticket in order. "
         "Verify child IDs in children on the parent, even after a failure. Retry only missing children.",
         [{"name": "children", "type": "list", "items": {"type": "object"}, "required": True,
           "desc": "Give each child a title (up to 200 characters) and goal (up to 4000 characters)."},
          {"name": "force", "type": "boolean", "desc": "Defaults to false. True overrides the existing child count limit.", "required": False}],
         "ticket-split", pm),
        ("ticket_close", "PM only. Close this ticket after checking acceptance criteria. "
         "Verify ok, status=closed and verdict. For children_open, resolve open children first. "
         "On partial failure check applied and failed before retrying.",
         [{"name": "summary", "type": "string", "desc": "Optional closure summary.", "required": False},
          {"name": "verdict", "type": "string", "desc": "accepted or rejected. Both close the ticket without automatic reopening.", "required": True}],
         "ticket-close", pm),
        ("ticket_read_doc", "Read a file on the session ticket. Even with ok=true, result.exists=false means missing. "
         "Confirm missing paths with the author. If result.truncated, result.text is incomplete. "
         "For oversized replies use artifact_read with a limit if available.",
         [{"name": "path", "type": "string", "desc": "Path relative to the ticket artifact directory, e.g. docs/pm/plan.md. No .. segments.", "required": True}],
         "ticket-file", pm + role),
        ("ticket_note", "Append one note to an open ticket's history. Deliverables stay unchanged. "
         "Check ok, ticket, note and history_count. On failure verify the ID and ticket state before retrying.",
         [{"name": "text", "type": "string", "desc": "Nonblank note of up to 20000 characters. Record each conclusion once.", "required": True},
          {"name": "id", "type": "string", "format": "scope-id",
           "desc": "Exact ticket ID. Defaults to the session ticket. Required for an unbound session.", "required": False}],
         "ticket-note", pm + role),
        ("ticket_status", "Read the session ticket's status, roles, children and history. "
         "Use roles[].role_state to check progress. On not_found, verify the session's ticket binding.",
         [], "ticket-get", role),
    ]
    for name, desc, params, demand, kinds in tools:
        ctx.tools.register_demand(name, desc, params, demand=demand,
                                  module="tickets", kinds=kinds)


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
        raise ctx.ApiError("工单 %s 同时挂在多个项目下（%s），拒绝按猜测定位"
                           % (tid, "、".join(sorted(owners))), code="ticket_ambiguous", status=409)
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
    """项目档案里的两件事实：是否归档、哪些岗位被项目禁用。

    写在工单侧是因为这里的每个写入口都要用；不做缓存，一次点击一次读盘就够。
    """
    name = str(project or "").strip()
    if not name:
        return {"archived": False, "roles": [], "exists": False}
    paths = _cfg_paths(ctx)
    pr = paths.get("project_record") or ""
    row = ctx.api.call("store.read", {
        "module": "agent/projects",
        "path": pr.format(project=name) if pr else name}, caller=None)
    rec = row.get("value") or {}
    ov = (rec.get("overrides") or {}) if isinstance(rec, dict) else {}
    return {"archived": rec.get("archived") is True,
            "roles": [str(x) for x in (ov.get("roles") or [])],
            "exists": row.get("value") is not None}


def _err(ctx, code, status, message):
    return ctx.api.call("tickets.err", {
        "code": code, "status": status, "message": message}, caller=None)


def _route_send(ctx, payload):
    """发消息闭环：工单守卫（结单只读）→ 项目守卫（归档只读）→ 解析目标 → 追加 → 派发。

    守卫必须放在写之前：前端把按钮灰掉是提示，这里才是真正拦得住的地方。
    """
    shape = _pure.validate_text(dict(payload, tpl=_msg_tpl(ctx)))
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
    tgt = _pure.resolve_target({"rec": rec, "target": payload.get("target") or "pm"})
    sid = tgt.get("session") or ""
    if not sid:
        return _err(ctx, "no_session", 409, tpl.get("pm_started") or "")
    view = ctx.api.call("tickets.view", {"rec": rec}, caller=None)
    view["effects"] = [
        {"kind": "demand", "id": "session-send",
         "input": {"id": sid, "text": text, "qid": payload.get("qid") or "",
                   "answers": payload.get("answers") or []}},
        {"kind": "dispatch", "id": "session-run", "key": sid, "input": {"id": sid}},
    ]
    return view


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
    shape = _pure.validate_text(dict(payload, tpl=_msg_tpl(ctx)))
    if shape.get("ok") is False:
        return _err(ctx, shape.get("code"), shape.get("status"), shape.get("error"))
    text = (shape.get("text") or "").strip()
    if not text:
        return _err(ctx, "empty_text", 400, "")
    now = ctx.api.call("clock.now", {}, caller=None)
    rec2 = _pure.note({"rec": rec, "text": text, "now": now.get("iso")})
    # 写盘不在能力里做：能力只声明 effect，由需求层统一落盘（架构闸会盯这一条）
    # 回执只留本次备注与条数：整张工单含全部历史，回给模型会被截断成伪失败，
    # 需要全貌的调用方走 tickets.get / 工单页。
    return {
        "ok": True,
        "ticket": rec2.get("id"),
        "project": rec2.get("project"),
        "note": text,
        "history_count": len(rec2.get("history") or []),
        "effects": [{"kind": "write", "module": "agent/tickets",
                     "path": _ticket_path(ctx, rec2.get("id"), rec2.get("project")),
                     "merge_lists": ["children", "history"], "value": rec2}],
    }


def _ticket_sessions(ctx, rec):
    """冻结/解冻要动的会话：工单登记的 PM/角色会话 ∪ 挂在本工单上的记录，带文件路径。"""
    listed = ctx.api.call("store.glob", {
        "module": "agent/logs",
        "pattern": _cfg_logs(ctx).get("session_glob") or ""}, caller=None)
    rows, by_sid = [], {}
    for rel in listed.get("items") or []:
        row = ctx.api.call("store.read", {"module": "agent/logs", "path": rel}, caller=None)
        rec_s = row.get("value")
        if rec_s:
            rows.append(rec_s)
            by_sid[rec_s.get("id") or ""] = (rel, rec_s)
    sids = ctx.api.call("tickets.collect_session_ids", {
        "rec": rec, "rows": rows}, caller=None).get("sids") or []
    return [by_sid[sid] for sid in sids if sid in by_sid]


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
    out = ctx.api.call("tickets.freezep", {
        "rec": rec, "sessions": [r for _p, r in sess_rows], "now": now.get("iso"),
        "reason": payload.get("reason"), "tpl": tpl}, caller=None)
    for _p, s in sess_rows:
        ctx.runtime.stop(s.get("id") or "")
    effects = [{"kind": "write", "module": "agent/tickets",
                "path": _ticket_path(ctx, out["rec"].get("id"), out["rec"].get("project")),
                "merge_lists": ["children", "history"], "value": out["rec"]}]
    by_id = {s.get("id"): s for s in out.get("sessions") or []}
    for path, s in sess_rows:
        effects.append({"kind": "write", "module": "agent/logs",
                        "path": path, "value": by_id.get(s.get("id"), s)})
    return {"ok": True, "ticket": out["rec"].get("id"),
            "project": out["rec"].get("project"), "frozen": True,
            "locked": out.get("locked") or [], "effects": effects}


def _route_unfreeze(ctx, payload):
    """解冻工单：清 frozen 位 + 清 manual_freeze 锁 → 放行会话立即自动续跑。

    只清冻结锁，运行期机制锁（同签名循环/绑定错位/环境损坏）不随解冻放开。
    放行即派发 session-run，解冻不等人再点一下。写盘交需求 runtime.apply。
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
    sess_rows = _ticket_sessions(ctx, rec)
    now = ctx.api.call("clock.now", {}, caller=None)
    out = ctx.api.call("tickets.unfreezep", {
        "rec": rec, "sessions": [r for _p, r in sess_rows], "now": now.get("iso"),
        "tpl": tpl}, caller=None)
    effects = [{"kind": "write", "module": "agent/tickets",
                "path": _ticket_path(ctx, out["rec"].get("id"), out["rec"].get("project")),
                "merge_lists": ["children", "history"], "value": out["rec"]}]
    by_id = {s.get("id"): s for s in out.get("sessions") or []}
    for path, s in sess_rows:
        effects.append({"kind": "write", "module": "agent/logs",
                        "path": path, "value": by_id.get(s.get("id"), s)})
    for sid in out.get("release") or []:
        effects.append({"kind": "dispatch", "id": "session-run",
                        "key": sid, "input": {"id": sid}})
    return {"ok": True, "ticket": out["rec"].get("id"),
            "project": out["rec"].get("project"), "frozen": False,
            "released": out.get("release") or [], "effects": effects}


def _route_create(ctx, payload):
    """建单：幂等键 = 项目 + 标题 + 目标。重放直接回原单，不建第二张。

    键里没有时间戳，也没有随机数，所以"同一件事重投/崩溃重放"算出来的键必然相同；
    想真的再建一张，改标题或目标即可（那本来就是另一件事）。
    """
    shape = _pure.validate_create(dict(payload, tpl=_msg_tpl(ctx)))
    if shape.get("ok") is False:
        return _err(ctx, shape.get("code"), shape.get("status"), shape.get("error"))
    sig = "\n".join([str(payload.get("project") or ""), str(payload.get("title") or ""),
                      str(payload.get("goal") or "")])
    key = str(ctx.api.call("codec.digest", {"text": sig}, caller=None).get("hex") or "")[:40]
    claim = ctx.api.call("store.claim", {
        "module": "agent/tickets", "bucket": "create", "key": key,
        "route": "tickets.create", "scope": str(payload.get("project") or ""),
        "lease_seconds": 600}, caller=None)
    if not claim.get("claimed"):
        status = claim.get("status") or ""
        if status == "done":
            view = _reuse_created(ctx, claim.get("result_digest") or "")
            if view:
                return view
            raise ctx.ApiError("原单已不在，需人工核对", code="idem_ghost", status=409)
        if status == "abandoned":
            raise ctx.ApiError("建单已中止，需人工处置", code="idem_abandoned", status=409)
        raise ctx.ApiError("同一建单请求正在进行", code="idem_in_flight", status=409)
    try:
        view = _create(ctx, payload)
    except Exception as exc:
        ctx.api.call("store.settle", {
            "module": "agent/tickets", "bucket": "create", "key": key,
            "status": "failed", "error_code": type(exc).__name__}, caller=None)
        raise
    ok = not (isinstance(view, dict) and view.get("ok") is False)
    tid = str((view or {}).get("id") or (view or {}).get("ticket") or "")
    ctx.api.call("store.settle", {
        "module": "agent/tickets", "bucket": "create", "key": key,
        "status": "done" if (ok and tid) else "failed",
        "result_digest": tid if (ok and tid) else "",
        "error_code": "" if (ok and tid) else str((view or {}).get("code") or "unresolved")},
        caller=None)
    return view


def _reuse_created(ctx, ticket_id):
    """重放：按票据 id 读回原单并出视图，不再落盘、不再派发。"""
    if not ticket_id:
        return None
    row = ctx.api.call("store.read", {
        "module": "agent/tickets", "path": _ticket_path(ctx, ticket_id)}, caller=None)
    rec = row.get("value")
    if not rec:
        return None
    view = ctx.api.call("tickets.view", {"rec": rec}, caller=None)
    view["rec"] = rec
    view["path"] = _ticket_path(ctx, rec.get("id"), rec.get("project"))
    view["spawn"] = None
    view["bind"] = None
    view["reused"] = True
    view["effects"] = []
    return view


def _create(ctx, payload):
    """建单造档：项目守卫、查档、造记录，给出 PM spawn 规格与落盘 effects。"""
    skip_pm = payload.get("kind") == "stall-audit"
    paths = _cfg_paths(ctx)
    vproj = ctx.api.call("tickets.validate_project", {
        "project": payload.get("project"),
        "tpl": _msg_tpl(ctx).get("missing_project") or ""}, caller=None)
    if vproj.get("ok") is False:
        return ctx.api.call("tickets.err", {
            "code": "missing_project", "status": 400,
            "message": vproj.get("error")}, caller=None)
    pr = paths.get("project_record") or ""
    pname = payload.get("project") or ""
    prow = ctx.api.call("store.read", {
        "module": "agent/projects",
        "path": pr.format(project=pname) if pr else pname}, caller=None)
    if prow.get("value") is None:
        return ctx.api.call("projects.missing", {"id": payload.get("project")}, caller=None)
    prec = prow.get("value") or {}
    proles = [str(x) for x in ((prec.get("overrides") or {}).get("roles") or [])]
    cguard = _pure.guard_create({
        "project_archived": prec.get("archived") is True,
        "pm_disabled": "pm" in proles,
        "tpl": _msg_tpl(ctx)})
    if cguard.get("ok") is False:
        return ctx.api.call("tickets.err", {
            "code": cguard.get("code"), "status": cguard.get("status"),
            "message": cguard.get("error")}, caller=None)
    now = ctx.api.call("clock.now", {}, caller=None)
    day = str(now.get("iso") or "")[:10].replace("-", "")
    listed = ctx.api.call("store.glob", {
        "module": "agent/tickets", "pattern": paths.get("glob") or ""}, caller=None)
    ids = [str(i).split("/")[3] for i in (listed.get("items") or [])
           if str(i).count("/") == 4]
    baseline = _pure.next_n({"ids": ids, "day": day}).get("n") - 1
    n = payload.get("n") or ctx.api.call("store.next_seq", {
        "bucket": "ticket:" + day, "baseline": baseline}, caller=None).get("seq")
    fresh = ctx.api.call("tickets.newid", {
        "today": now.get("iso"), "n": n}, caller=None)
    rec = ctx.api.call("tickets.build", {
        "id": fresh.get("id"), "title": payload.get("title"),
        "goal": payload.get("goal"), "project": payload.get("project"),
        "kind": payload.get("kind"), "parent": payload.get("parent"),
        "meta": payload.get("meta"),
        "auto_retrospective": payload.get("auto_retrospective"),
        "default_title": _msg_tpl(ctx).get("default_title") or "",
        "now": now.get("iso")}, caller=None)
    if ctx.api.call("store.exists", {
            "module": "agent/tickets",
            "path": _ticket_path(ctx, rec.get("id"), payload.get("project"))}, caller=None).get("exists"):
        tpl_conflict = _msg_tpl(ctx).get("ticket_conflict") or ""
        tid = rec.get("id") or ""
        return ctx.api.call("tickets.err", {
            "code": "ticket_id_conflict", "status": 409,
            "message": tpl_conflict.format(id=tid) if tpl_conflict else ""}, caller=None)
    spawn = None
    bind = None
    if not skip_pm:
        intro = _pure.msg({
            "tpl": (_msg_tpl(ctx).get("pm_intro") or ""),
            "vars": {"ticket": fresh.get("id") or "", "title": rec.get("title") or "",
                     "goal": rec.get("goal") or ""}}).get("text") or ""
        spawn = {
            "kind": "pm", "role": "pm",
            "name": "PM-%s" % (fresh.get("id") or ""),
            "ticket": fresh.get("id"),
            "project": payload.get("project"),
            "max_steps": payload.get("pm_max_steps"),
            "task": payload.get("task"),
            "intro": intro,
            "meta": {"todo_owner": True, "skill_request": (rec.get("meta") or {}).get("skill_request"),
                     "tool_access": (rec.get("meta") or {}).get("tool_access"),
                     "patrol_target": (rec.get("meta") or {}).get("patrol"),
                     "request": payload.get("task") or rec.get("goal") or rec.get("title")}}
        bind = {"pm_text": _msg_tpl(ctx).get("pm_started") or "",
                "now": now.get("iso")}
    view = ctx.api.call("tickets.view", {"rec": rec}, caller=None)
    _TICKET_PROJECT[str(rec.get("id") or "")] = str(rec.get("project") or "")
    path = _ticket_path(ctx, rec.get("id"), rec.get("project"))
    view["rec"] = rec
    view["path"] = path
    view["spawn"] = spawn
    view["patrol"] = (rec.get("meta") or {}).get("patrol")
    view["standard"] = not view["patrol"]
    view["bind"] = bind
    # 建单能力只造档；PM 会话与首轮派发由 ticket-create 需求显式编排。
    view["effects"] = [{"kind": "write", "module": "agent/tickets",
                        "path": path, "value": rec}]
    return view


def _session_snapshot(ctx, sid):
    """读会话留档快照；会话已不在则返 None。消息原文交纯函数裁剪。"""
    if not sid:
        return None
    st = _cfg_logs(ctx).get("session") or ""
    row = ctx.api.call("store.read", {"module": "agent/logs",
        "path": st.format(id=sid) if st else sid}, caller=None)
    rec = row.get("value")
    if not rec:
        return None
    return {"session": sid, "name": rec.get("name") or "",
            "messages": rec.get("messages") or []}


def _route_close(ctx, payload):
    """结单闭环：守子单 → 关闭落盘 → 对话固化进工单 → 回收 PM/角色会话 → 通知父单。

    会话文件回收前先 stop 等收尾（同 purge 范式）；往来对话已固化进工单 transcript，
    删文件后仍可从工单回看。守卫、固化、回收都在能力内部。
    """
    row = ctx.api.call("store.read", {"module": "agent/tickets",
                                      "path": _ticket_path(ctx, payload.get("id"))}, caller=None)
    rec = row.get("value") or {}
    if not rec:
        return _err(ctx, "not_found", 404, _msg_tpl(ctx).get("missing") or "")
    if _project_state(ctx, rec.get("project")).get("archived"):
        return _err(ctx, "project_archived", 409,
                    _msg_tpl(ctx).get("project_archived") or "")
    tpl_child_open = _msg_tpl(ctx).get("child_open") or ""
    children = []
    for cid in rec.get("children") or []:
        child = ctx.api.call("store.read", {"module": "agent/tickets",
                                            "path": _ticket_path(ctx, cid)}, caller=None)
        if child.get("value") is not None:
            children.append(child.get("value"))
    guard = _pure.branch({"children": children})
    if not guard["all_closed"]:
        open_child = guard["open"][0]
        msg_open = tpl_child_open.format(id=open_child.get("id") or "") if tpl_child_open else ""
        return {"ok": False, "code": "children_open", "status": 409, "error": msg_open}
    # 结单结论必须结构化：工具 schema 与 UI 表单都必填 verdict，能力层再守一道。
    verdict = str(payload.get("verdict") or "").strip().lower()
    if verdict not in ("accepted", "rejected"):
        return {"ok": False, "code": "verdict_required", "status": 400,
                "error": _msg_tpl(ctx).get("close_verdict_required") or "结单必须带 verdict"}
    now = ctx.api.call("clock.now", {}, caller=None)
    closed = ctx.api.call("tickets.closefin", {
        "rec": rec, "summary": payload.get("summary"),
        "verdict": verdict, "now": now.get("iso"),
        "accepted_text": _msg_tpl(ctx).get("close_accepted") or "",
        "rejected_text": _msg_tpl(ctx).get("close_rejected") or ""}, caller=None)
    listed = ctx.api.call("store.glob", {
        "module": "agent/logs", "pattern": _cfg_logs(ctx).get("session_glob") or ""}, caller=None)
    session_rows, session_by_sid = [], {}
    for rel in listed.get("items") or []:
        row = ctx.api.call("store.read", {"module": "agent/logs",
                                          "path": rel}, caller=None)
        rec_s = row.get("value")
        if rec_s:
            session_rows.append(rec_s)
            session_by_sid[rec_s.get("id") or ""] = rec_s
    sids = ctx.api.call("tickets.collect_session_ids", {
        "rec": closed, "rows": session_rows}, caller=None).get("sids") or []
    # 先停后台线程并等收尾，避免定稿落盘把已删会话又写回
    for sid in sids:
        ctx.runtime.stop(sid)
    pm_snap = _session_snapshot(ctx, closed.get("pm"))
    role_snaps = []
    known = {closed.get("pm")}
    for r in closed.get("roles") or []:
        snap = _session_snapshot(ctx, r.get("session"))
        if snap:
            snap["role"] = r.get("role") or ""
            snap["display"] = r.get("display") or r.get("role") or ""
            role_snaps.append(snap)
        known.add(r.get("session"))
    # 兜底归集：目录里挂在本工单、却没登记回 roles 的会话，往来对话一并留档再删
    for sid in sids:
        if sid in known:
            continue
        extra = session_by_sid.get(sid) or {}
        snap = _session_snapshot(ctx, sid)
        if snap:
            snap["role"] = extra.get("role") or ""
            snap["display"] = extra.get("display") or extra.get("role") or sid
            role_snaps.append(snap)
    archived = ctx.api.call("tickets.archive_transcript", {
        "rec": closed, "pm": pm_snap, "roles": role_snaps}, caller=None)
    view = ctx.api.call("tickets.view", {"rec": archived}, caller=None)
    effects = [{"kind": "write", "module": "agent/tickets",
                "path": _ticket_path(ctx, archived.get("id"), archived.get("project")),
                "merge_lists": ["children", "history"], "value": archived}]
    st = _cfg_logs(ctx).get("session") or ""
    removed_paths = [st.format(id=sid) if st else sid for sid in sids]
    for rel in removed_paths:
        effects.append({"kind": "remove", "module": "agent/logs", "path": rel})
    purge = ctx.api.call("logs.purge", {"paths": removed_paths}, caller=None)
    effects += purge.get("effects") or []
    if archived.get("parent"):
        tpl_closed = _msg_tpl(ctx).get("child_closed") or ""
        aid = archived.get("id") or ""
        effects.append({"kind": "demand", "id": "ticket-message",
                        "input": {"id": archived.get("parent"),
                                  "text": tpl_closed.format(id=aid) if tpl_closed else "",
                                  "target": "pm"}})
    view["effects"] = effects
    return view


def _route_append_child(ctx, payload):
    """挂子单：给原子更新 effect，不拿旧快照回写整档。

    父单会被 PM 收尾、角色记账、备注等多路并发修改；先读父单再整份写回，
    期间别人的追加会被旧快照抹掉。这里只表达“当前盘上记录追加一个 child”，
    由 store.update 在锁内读最新档再调 tickets.bindchild。
    """
    path = str(payload.get("path") or "").strip()
    child = str(payload.get("child") or "").strip()
    if not path or not child:
        return {"ok": False, "code": "bad_input", "status": 400}
    return {"ok": True, "effects": [{
        "kind": "update", "module": "agent/tickets", "path": path,
        "fn": "tickets.bindchild",
        "args": {"child": child, "tpl": payload.get("tpl") or "",
                 "now": payload.get("now") or 0}}]}


def _route_split(ctx, payload):
    """拆单规划：只做上限守卫与子单清单，建单/挂链由 ticket-split 需求显式遍历。"""
    shape = _pure.validate_split(dict(payload, tpl=_msg_tpl(ctx)))
    if shape.get("ok") is False:
        return _err(ctx, shape.get("code"), shape.get("status"), shape.get("error"))
    row = ctx.api.call("store.read", {"module": "agent/tickets",
                                      "path": _ticket_path(ctx, payload.get("id"))}, caller=None)
    cur = row.get("value") or {}
    max_children = payload.get("max_children")
    if max_children is None:
        # 需求层会注入配置值；直接调用能力时也必须守住全局上限，不能绕开。
        cfg = ctx.api.call("config.get", {"key": "tickets.max_children"}, caller=None)
        max_children = cfg.get("value") if isinstance(cfg, dict) else None
    # 已拆几个以磁盘实况为准：父单档案里的 children 可能被并发收尾写回旧快照抹掉，
    # 只看它会把上限守卫放过去。walk 一遍按 parent 计数，取两者大的那个。
    on_disk = [r for r in (ctx.api.call("store.walk", {
        "module": "agent/tickets",
        "root": _cfg_paths(ctx).get("root") or "",
        "pattern": _cfg_paths(ctx).get("walk_glob") or ""}, caller=None).get("rows") or [])
        if str((r or {}).get("parent") or "") == str(payload.get("id") or "")]
    used = max(len(cur.get("children") or []), len(on_disk))
    if max_children is not None and used >= max_children \
            and payload.get("force") is not True:
        tpl_max = _msg_tpl(ctx).get("too_many_children") or ""
        return {"ok": False, "code": "too_many_children", "status": 409,
                "error": tpl_max.format(max=max_children) if tpl_max else ""}
    children = [{"title": (child or {}).get("title"), "goal": (child or {}).get("goal")}
                for child in (payload.get("children") or [])]
    return {"ok": True, "parent": str(cur.get("id") or payload.get("id") or ""),
            "project": cur.get("project") or "",
            "path": _ticket_path(ctx, cur.get("id"), cur.get("project")),
            "children": children,
            "bind_text": _msg_tpl(ctx).get("child_split") or "",
            "effects": []}


def _route_stall_scan(ctx, payload):
    """停滞扫描闭环：开关/阈值/上限/是否开单由需求层从配置传入；遍历判定归本能力。"""
    now = ctx.api.call("clock.now", {}, caller=None)
    if not bool(payload.get("enabled")):
        return ctx.api.call("ops.assemble", {"parts": {"scan": [], "at": now.get("iso")}},
                            caller=None)
    paths = _cfg_paths(ctx)
    rows = ctx.api.call("store.walk", {"module": "agent/tickets", "root": paths.get("root") or "",
                                       "pattern": paths.get("walk_glob") or ""}, caller=None)
    limit_seconds = int(payload.get("idle_minutes")) * 60
    max_per_scan = int(payload.get("max_per_scan"))
    create_audit = bool(payload.get("create_audit"))
    hot = []
    hot_recs = []
    for rec in rows.get("rows") or []:
        rec = rec or {}
        idle = ctx.api.call("clock.since", {"iso": rec.get("updated")}, caller=None)
        verdict = ctx.api.call("tickets.stale", {
            "rec": rec, "idle_seconds": idle.get("seconds"),
            "limit_seconds": limit_seconds}, caller=None)
        if verdict.get("stale") is True:
            hot.append(rec.get("id"))
            hot_recs.append(rec)
    effects = []
    if create_audit:
        tpl_title = _msg_tpl(ctx).get("audit_title") or ""
        tpl_goal = _msg_tpl(ctx).get("audit_goal") or ""
        for rec in hot_recs[:max_per_scan]:
            tid = rec.get("id")
            # 审计单不是扫描能力偷偷开的：派发意图作为 effect 交需求层落。
            effects.append({
                "kind": "dispatch", "id": "ticket-create-audit",
                "key": "audit-" + str(tid),
                "input": {
                    "title": tpl_title.format(id=tid) if tpl_title else "",
                    "goal": tpl_goal.format(id=tid) if tpl_goal else "",
                    "project": rec.get("project"),
                    "kind": "stall-audit", "auto_retrospective": False}})
    out = ctx.api.call("ops.assemble", {"parts": {"scan": hot, "at": now.get("iso")}},
                       caller=None)
    out["effects"] = effects
    return out

