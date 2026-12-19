"""Compute and assemble session records.

Return writes as effects for the demand to persist via runtime.apply. Demands orchestrate
follow-up demands. Ticket work remains under one PM session.
"""
from __future__ import annotations

import threading

from .private import _archive, _pure, _run_pure, _stats


def _route_wire_load(ctx, payload):
    """按指针回读报文原文；没有指针（旧内联报文）原样返回。"""
    w = payload.get("wire") or {}
    ref = str((w or {}).get("ref") or "")
    if not ref:
        return {"wire": w}
    try:
        row = ctx.api.call("store.read_text", {
            "module": "agent/logs", "path": ref}, caller=None)
    except Exception:  # noqa: BLE001 —— 旁路文件不可读时退回指针摘要，不让展开直接报错
        return {"wire": w}
    for line in str(row.get("value") or "").splitlines():
        if not line.strip():
            continue
        dec = ctx.api.call("codec.json_decode", {"text": line}, caller=None)
        val = dec.get("value") if dec.get("ok") else None
        if isinstance(val, dict) and str(val.get("id") or "") == str(w.get("id") or ""):
            return {"wire": val.get("wire") or w}
    return {"wire": w}


def _tool_session_recall(ctx, args, session):
    """回溯当前会话原始消息：压缩只压缩推理视图，原始流水必须可被模型按关键词检索。"""
    query = str((args or {}).get("query") or "").strip()
    if not query:
        return {"ok": False, "code": "query_required", "error": "Supply a nonempty query to search this session."}
    try:
        limit = max(1, min(int((args or {}).get("limit") or 8), 20))
    except (TypeError, ValueError):
        limit = 8
    sid = str((session or {}).get("id") or "")
    messages = (session or {}).get("messages") or []
    if sid and session.get("serial_executor"):
        saved = ctx.api.call("sessions.read", {"id": sid}, caller=None).get("value") or {}
        if (saved.get("id") != sid or saved.get("ticket") != session.get("ticket")
                or saved.get("project") != session.get("project")):
            return {"ok": False, "error": "Cannot read the bound session. No search ran."}
        session = saved = _expanded(ctx, saved)
        remaining = (saved.get("meta") or {}).get("human_count", 0)
        messages = []
        for message in saved.get("messages") or []:
            if message.get("kind") in ("human", "assignment") and message.get("content"):
                if remaining <= 0:
                    continue  # This input is still queued for the root.
                remaining -= 1
            messages.append(message)
        for practice in saved.get("practices") or []:
            messages.extend(dict(m, practice=practice.get("practice_id")) for m in practice.get("messages") or [])
    q = query.lower()
    hits, budget, matched = [], 4200, 0
    for i, m in enumerate(messages):
        text = str((m or {}).get("content") or "")
        calls = (m or {}).get("tool_calls") or []
        if calls:
            text += "\n" + str(calls)
        pos = text.lower().find(q)
        if pos < 0:
            continue
        matched += 1
        start = max(0, pos - 120)
        excerpt = ("..." if start else "") + text[start:start + 360]
        if start + 360 < len(text):
            excerpt += "..."
        if len(hits) >= limit or budget - len(excerpt) < 0:
            continue
        budget -= len(excerpt)
        hits.append({"index": i + 1, "role": m.get("role") or "", **_archive.identity(m),
                     "kind": m.get("kind") or "", "at": m.get("at") or "",
                     "content": excerpt})

    # 活跃段只留最近消息；早期原文在冷存档里，按同一关键词回查，保证“压缩不丢检索面”
    if len(hits) < limit and _archive_segments(session):
        row = ctx.api.call("sessions.archive_search", {
            "id": sid, "query": query, "limit": limit - len(hits)}, caller=None)
        for h in (row.get("hits") or []):
            hits.append({"index": h.get("index") + 1, "role": h.get("role") or "", **_archive.identity(h),
                         "kind": h.get("kind") or "", "at": h.get("at") or "",
                         "content": h.get("content") or "",
                         "archive": h.get("segment")})
        matched += int(row.get("matched") or 0)
    return {"ok": True, "session": sid, "query": query,
            "total": matched, "matches": hits,
            "truncated": len(hits) < matched}


def _session_rel(ctx, payload):
    """会话记录相对路径：显式 path 优先，否则按 id 用配置模板拼。"""
    rel = str((payload or {}).get("path") or "")
    if rel:
        return rel
    sid = str((payload or {}).get("id") or "")
    if not sid:
        raise ctx.ApiError("Supply a session path or ID.", code="bad_request", status=400)
    return _record_path(_cfg_logs(ctx), sid)


def _archive_segments(rec):
    """冷存档段清单：路径与条数都在记录 meta 里，读取方不做目录猜测。"""
    return list((((rec or {}).get("meta") or {}).get("archive") or {}).get("segments") or [])


def _route_read(ctx, payload):
    """读会话记录：内联报文正文先换成指针再返回。

    历史记录把每轮完整上游报文写进消息，单文件到过 26MB；读路径不改盘，
    但要在进内存前瘦身——否则一次读盘就把整份报文正文留在进程里。
    """
    rel = _session_rel(ctx, payload)
    row = ctx.api.call("store.read", {"module": "agent/logs", "path": rel}, caller=None)
    rec = row.get("value")
    if not rec:
        return {"path": rel, "value": rec, "stripped": 0, "standard": True, "todo_owner": False}
    got = _archive.wire_strip({"rec": rec})
    owner = bool((rec.get("meta") or {}).get("todo_owner") and rec.get("kind") == "pm" and rec.get("ticket"))
    return {"path": rel, "value": got["rec"], "stripped": got["stripped"],
            "todo_owner": owner, "standard": not owner}


def _route_archive(ctx, payload):
    """收尾切分：最近消息留活跃段，更早的整段交出去写冷存档。

    条数上限、字节上限、路径模板都是显式配置；缺失就报配置错误，
    不做“永不归档”的静默降级——那正是会话涨到读不动的起点。
    """
    out = _archive.archive_split({
        "rec": (payload or {}).get("rec") or {},
        "keep": (payload or {}).get("keep"),
        "max_bytes": (payload or {}).get("max_bytes"),
        "now": (payload or {}).get("now") or "",
        "arc_tpl": _cfg_logs(ctx).get("session_archive") or ""})
    if not out.get("ok"):
        tpl = _msg_tpl(ctx)
        key = "archive_no_template" if out.get("reason") == "no_template" else "archive_bad_limit"
        text = tpl.get(key) or ""
        out["error"] = text.format(detail=out.get("detail") or "") if text else ""
    return out


def _route_archive_read(ctx, payload):
    """冷存档单段回读：按 seq 取一段，最多回 limit 条（默认 200、上限 500）。"""
    sid = str((payload or {}).get("id") or "")
    if not sid:
        raise ctx.ApiError("Supply a session ID for archive_read.", code="bad_request", status=400)
    try:
        seq = int((payload or {}).get("seq"))
        limit = max(1, min(int((payload or {}).get("limit") or 200), 500))
    except (TypeError, ValueError):
        raise ctx.ApiError("Expected integer seq and limit for archive_read.",
                           code="bad_request", status=400)
    rec = _route_read(ctx, {"id": sid}).get("value") or {}
    path = next((s.get("path") for s in _archive_segments(rec)
                 if int(s.get("seq") or 0) == seq), "")
    if not path:
        return {"ok": False, "code": "not_found", "status": 404,
                "error": "Session %s has no archive segment %d." % (sid, seq)}
    row = ctx.api.call("store.read", {"module": "agent/logs", "path": path}, caller=None)
    seg = row.get("value") or {}
    msgs = list(seg.get("messages") or [])
    return {"ok": True, "id": sid, "seq": seq, "path": path, "count": len(msgs),
            "from": seg.get("from") or "", "to": seg.get("to") or "",
            "messages": msgs[:limit], "truncated": len(msgs) > limit}


def _route_archive_search(ctx, payload):
    """冷存档检索：从最近一段往前找关键词片段，命中够数即停。

    会话压缩只压推理视图，原始流水必须还能按关键词找回；归档后由这里兜。
    """
    sid = str((payload or {}).get("id") or "")
    query = str((payload or {}).get("query") or "").strip()
    if not sid or not query:
        raise ctx.ApiError("Supply id and query for archive_search.", code="bad_request", status=400)
    try:
        limit = max(1, min(int((payload or {}).get("limit") or 8), 20))
    except (TypeError, ValueError):
        raise ctx.ApiError("Expected an integer limit for archive_search.",
                           code="bad_request", status=400)
    rec = _route_read(ctx, {"id": sid}).get("value") or {}
    segs = sorted(_archive_segments(rec),
                  key=lambda s: int(s.get("seq") or 0), reverse=True)
    hits, matched, scanned, budget = [], 0, 0, 4200
    for s in segs:
        row = ctx.api.call("store.read", {"module": "agent/logs",
                                          "path": (s or {}).get("path") or ""}, caller=None)
        seg = row.get("value") or {}
        got = _archive.archive_hits({"messages": seg.get("messages") or [],
                                     "query": query, "limit": limit - len(hits),
                                     "budget": budget})
        matched += int(got.get("matched") or 0)
        scanned += int(got.get("scanned") or 0)
        for h in got.get("hits") or []:
            hits.append(dict(h, segment=int(s.get("seq") or 0),
                             path=(s or {}).get("path") or ""))
        budget = max(200, budget - sum(len(str(h.get("content") or "")) for h in hits))
        if len(hits) >= limit:
            break
    return {"ok": True, "id": sid, "query": query, "matched": matched,
            "scanned": scanned, "hits": hits}


def start(ctx):
    """上线入口：拉起周期自动恢复巡检（stuck 扫描 + 未完成会话续跑）。

    没干完的会话自动续跑是默认行为，不设人工确认门槛；机制锁/人工冻结不拉起。
    周期与开关在 config 的 sessions.reconcile 显式声明；巡检失败不得掀翻后台循环。
    """
    cfg = (ctx.api.call("config.get", {"key": "sessions.reconcile"},
                        caller=None).get("value") or {})
    interval = int(cfg.get("interval_s") or 900)

    def _loop():
        while True:
            ctx.api.call("clock.sleep", {"seconds": interval}, caller=None)
            try:
                # 都是需求入口：编排与落盘在 session-stuck-scan / session-resume 显式完成。
                if bool(cfg.get("enabled", True)):
                    ctx.demand_engine.run_callable("session-stuck-scan", {})
                    ctx.demand_engine.run_callable("session-resume", {})
            except Exception:  # noqa: BLE001 —— 巡检失败不得掀翻后台循环
                pass

    thread = threading.Thread(target=_loop, daemon=True, name="session-reconcile")
    thread.start()
    return True


def setup(ctx):
    # 只读回溯：压缩后要复述原始细节时走这里，不重新塞回整段历史
    ctx.tools.register("session_recall",
                       "Search this session's messages and tool calls, then archives if space remains. "
                       "Matches quote text around the term. Check the role and practice before relying on a claim. "
                       "Use Memory for tool results and complete practice inputs. Counts cover searched records only.",
                       [
                           {"name": "query", "type": "string",
                            "desc": "Nonblank case-insensitive substring of the original text.", "required": True},
                           {"name": "limit", "type": "integer",
                            "desc": "Maximum matches (default 8, up to 20). Text budgets can reduce this.",
                            "required": False},
                       ], _tool_session_recall, module="sessions")
    # 通知型：一轮收尾后的校验/回催/复盘不阻塞响应，写完再派发
    ctx.hooks.point("sessions.finished", ("id", "kind", "role", "ticket", "seq"), defer=True)
    pairs = [
        ("sessions.build", _pure.build),
        ("sessions.refresh_constraint_message", _pure.refresh_constraint_message),
        ("sessions.refresh_stage_message", _pure.refresh_stage_message),
        ("sessions.inject_assigned_message", _pure.inject_assigned_message),

        ("sessions.members", _pure.members),


        ("sessions.gone", _pure.gone),
        ("sessions.record_path", _pure.record_path),
        ("sessions.role_name", _pure.role_name),
        ("sessions.appendmsg", _run_pure.appendmsg),
        ("sessions.mark", _run_pure.mark),
        ("sessions.bind_sync", _run_pure.bind_sync),
        ("sessions.finish", _run_pure.finish),
        ("sessions.commit", _run_pure.commit),
        ("sessions.machine_apply", _pure.machine_applyp),
        ("sessions.reply", _run_pure.reply),
        ("sessions.statsp", _run_pure.statsp),
        ("sessions.resume_plan", _run_pure.resume_plan),
        ("sessions.stuck_plan", _run_pure.stuck_plan),
        ("sessions.active_same_role", _run_pure.active_same_role),
        ("sessions.reuse_target", _run_pure.reuse_target),
        ("sessions.wire_layout", _run_pure.wire_layout),
        ("sessions.wire_prune_p", _run_pure.wire_prune_p),
        ("sessions.wire_bundle", _run_pure.wire_bundle),
    ]
    for name, fn in pairs:
        ctx.api.register(name, _as_handler(fn), module="sessions")
    for name, fn in [
        # wire_at 自己成形时间（只转顶层 at），必须直接注册：它已经是 (ctx, payload) 两参 handler，
        # 再经 _as_handler 包一层会被用单参方式调用，公共路由一进来就 TypeError。
        ("sessions.wire_at", _timed_at(_pure.wire_at)),
        ("sessions.view", _timed(_pure.view)),
        ("sessions.present", _timed(_pure.present)),
        ("sessions.screen", _timed(_pure.screen)),
    ]:
        ctx.api.register(name, fn, module="sessions")
    ctx.api.register("sessions.flow_plan", _flow_plan_handler, module="sessions")
    ctx.api.register("sessions.wire_load", _route_wire_load,
                     "按指针回读旁路报文原文；读不到退回指针摘要", module="sessions")
    ctx.api.register("sessions.spawn", _route_spawn,
                     "造会话：取人设与知识拼记录，写入算成效果交出去", module="sessions")
    ctx.api.register("sessions.emit_finished", _route_emit_finished,
                     "一轮收尾落盘后触发 finished 钩子，后续业务由需求编排", module="sessions")
    ctx.api.register("sessions.ensure", _route_ensure,
                     "幂等造全局岗位会话：按 role+purpose 复用，没有才 spawn", module="sessions")
    ctx.api.register("sessions.talk", _route_talk,
                     "全局岗位会话对话：追加 human 并后台派发 session-run", module="sessions")
    ctx.api.register("sessions.by_ticket", _route_by_ticket,
                     "按工单归集全部会话视图：PM 与角色会话同一群聊流", module="sessions")
    ctx.api.register("sessions.resume", _route_resume,
                     "启动续跑：遍历残留 running → 分类成形落盘/派发效果清单", module="sessions")
    ctx.api.register("sessions.wire_stats", _route_wire_stats,
                     "只读诊断：按会话汇总报文指针/体积/缺件，不改 wire_load", module="sessions")
    # 读/归档入口只给进程内：读一条历史会话可能拉回整段报文正文，HTTP 不该是入口
    ctx.api.register("sessions.read", _route_read,
                     "读会话记录：内联报文先换成指针再返回", module="sessions", internal=True)
    ctx.api.register("sessions.archive", _route_archive,
                     "收尾切分：活跃段留最近消息，更早的整段交出去写冷存档",
                     module="sessions", internal=True)
    ctx.api.register("sessions.archive_read", _route_archive_read,
                     "冷存档单段回读：按 seq 取一段，条数上限 500", module="sessions")
    ctx.api.register("sessions.archive_search", _route_archive_search,
                     "冷存档关键词检索：压缩后仍能找回早期原文",
                     module="sessions", internal=True)
    ctx.api.register("sessions.scan_stuck", _route_scan_stuck,
                     "自愈扫描：僵死/停滞超阈值的 running 会话复位 idle，落盘效果交 apply",
                     module="sessions")
    return True


def _recovery_rows(ctx, *, measure_idle=False):
    listed = ctx.api.call("store.glob", {
        "module": "agent/logs",
        "pattern": _cfg_logs(ctx).get("session_glob") or ""}, caller=None)
    rows, snapshots, owned = [], {}, []
    for rel in listed.get("items") or []:
        row = ctx.api.call("sessions.read", {"path": rel}, caller=None)
        rec = row.get("value")
        if not rec:
            continue
        if row.get("todo_owner"):
            sid = rec["id"]
            with ctx.storage.claim("agent/logs", sid, inspecting=True) as available:
                if not available:
                    owned.append(sid)
                    continue
            if row.get("stripped"):
                rec = ctx.api.call("store.read", {"module": "agent/logs", "path": rel}, caller=None)["value"]
                if not rec or rec.get("id") != sid:
                    continue
            snapshots[rel] = rec
        item = {"path": rel, "rec": rec}
        if measure_idle:
            idle = ctx.api.call("clock.since", {"iso": ctx.clock.iso_value(rec.get("updated"))}, caller=None)
            item["idle_seconds"] = idle.get("seconds") or 0
        rows.append(item)
    return rows, snapshots, owned


def _recovery_effect(item, snapshots, *, resume=False):
    path = item["path"]
    effect = {"kind": "write", "module": "agent/logs", "path": path, "value": item["rec"]}
    if path in snapshots:
        effect.update(kind="session_recover", expected=snapshots[path], key=item["id"], resume=resume)
    return effect


def _route_resume(ctx, payload):
    """启动续跑闭环：遍历残留 running 会话 → 纯函数分类 → 成形落盘/派发效果清单。

    遍历读盘在能力内；写盘与后台派发交需求 runtime.apply。配置与文案由需求层读好传入。
    """
    rows, snapshots, _ = _recovery_rows(ctx)
    now = ctx.api.call("clock.now", {}, caller=None)
    enabled = payload.get("enabled")
    enabled = True if enabled is None else bool(enabled)
    max_n = int(payload.get("max") or 5)
    plan = ctx.api.call("sessions.resume_plan", {
        "rows": rows, "now": now.get("ts"), "enabled": enabled, "max": max_n,
        "active": list(ctx.runtime.active_keys()),
        "resume_text": payload.get("resume_text"),
        "stale_text": payload.get("stale_text")}, caller=None)
    effects = [_recovery_effect(i, snapshots, resume=True) for i in plan.get("resume") or []]
    effects.extend(_recovery_effect(i, snapshots) for i in plan.get("stale") or [])
    for i in plan.get("resume") or []:
        sid = i.get("id")
        if sid and i["path"] not in snapshots:
            effects.append({"kind": "dispatch", "id": "session-run",
                            "key": sid, "input": {"id": sid}})
    return {"effects": effects,
            "resumed": [i.get("id") for i in plan.get("resume") or []],
            "stale": [i.get("id") for i in plan.get("stale") or []]}


def _idle_minutes(ctx, payload):
    """停滞阈值只认一处默认：config 的 sessions.stuck_check.idle_minutes。

    需求编排会把这个配置值显式传进来；直接调路由时未给参就回落到同一份配置，
    否则会出现「编排路径 30 分钟、直调路径 0 分钟」两套阈值。
    """
    got = payload.get("idle_minutes")
    if got is not None and got != "":
        return got
    row = ctx.api.call("config.get", {"key": "sessions.stuck_check.idle_minutes"},
                       caller=None) or {}
    value = row.get("value")
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def _route_scan_stuck(ctx, payload):
    """自愈扫描闭环：对照运行表活跃任务与停滞阈值，僵死/超阈值的 running 会话复位 idle。

    遍历读盘、时钟换算在能力内；复位写盘交需求 runtime.apply。只复位不重跑，
    续跑交启动 resume 或人工触发。
    """
    rows, snapshots, owned = _recovery_rows(ctx, measure_idle=True)
    now = ctx.api.call("clock.now", {}, caller=None)
    enabled = payload.get("enabled")
    enabled = True if enabled is None else bool(enabled)
    plan = ctx.api.call("sessions.stuck_plan", {
        "rows": rows, "active": list(ctx.runtime.active_keys()),
        "now": now.get("ts"), "enabled": enabled,
        "idle_seconds": int(_idle_minutes(ctx, payload)) * 60,
        "stale_text": payload.get("stale_text")}, caller=None)
    effects = [_recovery_effect(i, snapshots) for i in plan.get("stuck") or []]
    return {"effects": effects,
            "stuck": [i.get("id") for i in plan.get("stuck") or []],
            "keep": owned + (plan.get("keep") or [])}


def _route_ensure(ctx, payload):
    """全局岗位会话幂等入口：同 role + meta.purpose 已有记录就复用，否则走统一 spawn。

    配置岗位不挂项目/工单，不能靠 active_same_role 的在途窗口；purpose 是长期键。
    """
    role = payload.get("role") or ""
    purpose = (payload.get("meta") or {}).get("purpose") or ""
    if not role or not purpose:
        raise ctx.ApiError("Supply role and purpose for the global session.", code="bad_request", status=400)
    listed = ctx.api.call("store.glob", {
        "module": "agent/logs", "pattern": _cfg_logs(ctx).get("session_glob") or ""},
        caller=None)
    for rel in listed.get("items") or []:
        row = ctx.api.call("store.read", {"module": "agent/logs", "path": rel}, caller=None)
        rec = row.get("value") or {}
        meta = rec.get("meta") or {}
        if (rec.get("role") == role and rec.get("kind") == (payload.get("kind") or "role")
                and meta.get("purpose") == purpose and rec.get("status") != "gone"):
            view = ctx.api.call("sessions.view", {"rec": rec}, caller=None)
            view["rec"] = rec
            view["reused"] = True
            view["effects"] = []
            return view
    return _route_spawn(ctx, payload)


def _route_talk(ctx, payload):
    """配置者对话：人给的文本追加为 human，落盘后立即派发统一会话驱动。"""
    sid = str(payload.get("id") or "").strip()
    text = str(payload.get("text") or "")
    if not sid:
        raise ctx.ApiError("Supply the session ID.", code="bad_request", status=400)
    if not text.strip():
        raise ctx.ApiError("Supply a nonempty message.", code="bad_request", status=400)
    path = _record_path(_cfg_logs(ctx), sid)
    row = ctx.api.call("store.read", {"module": "agent/logs", "path": path}, caller=None)
    if not row.get("value"):
        raise ctx.ApiError("Unknown session ID " + sid, code="not_found", status=404)
    now = ctx.api.call("clock.now", {}, caller=None)
    args = dict(text=text, qid=payload.get("qid") or "", answers=payload.get("answers") or [],
                kind="human", stage=payload.get("stage"), now=now.get("ts"))
    return {"ok": True, "id": sid, "effects": [
        {"kind": "update", "module": "agent/logs", "path": path, "fn": "sessions.appendmsg", "args": args},
        {"kind": "dispatch", "id": "session-run", "key": sid, "input": {"id": sid}},
    ]}


def _route_by_ticket(ctx, payload):
    """按工单归集会话视图：有工单档案就只读已知的 PM/角色会话，不再扫全库日志。"""
    raw = payload.get("ticket")
    ticket = raw if isinstance(raw, dict) else {}
    tid = str(ticket.get("id") or ("" if ticket else raw) or "")
    known = []
    if ticket:
        known.append(ticket.get("pm"))
        known.extend((r or {}).get("session") or (r or {}).get("id")
                     for r in ticket.get("roles") or [])
        known = [str(x) for x in known if x]
    items, seen = [], set()
    if known:
        tpl = _cfg_logs(ctx).get("session") or "s/{id}.yaml"
        for sid in known:
            if sid in seen:
                continue
            seen.add(sid)
            row = ctx.api.call("store.read", {"module": "agent/logs",
                                              "path": tpl.format(id=sid)}, caller=None)
            rec = row.get("value")
            if not rec or (tid and rec.get("ticket") != tid):
                continue
            items.append(ctx.api.call("sessions.view", {"rec": rec}, caller=None))
        return {"items": items}
    listed = ctx.api.call("store.glob", {
        "module": "agent/logs",
        "pattern": _cfg_logs(ctx).get("session_glob") or ""}, caller=None)
    for rel in listed.get("items") or []:
        row = ctx.api.call("store.read", {"module": "agent/logs",
                                          "path": rel}, caller=None)
        rec = row.get("value")
        if not rec or rec.get("ticket") != tid:
            continue
        items.append(ctx.api.call("sessions.view", {"rec": rec}, caller=None))
    return {"items": items}


def _route_emit_finished(ctx, payload):
    rec = payload.get("rec") or {}
    # 收尾是这条需求链的最后一步，编排器只保留最后一个 call 的结果：会话视图与 effects
    # 必须在这里一并交回，否则前面的 sessions.view 会被丢掉，调用方拿不到收尾后的快照。
    view = ctx.api.call("sessions.view", {"rec": rec}, caller=None) or {}
    out = {"ok": True, "view": view, "effects": list(payload.get("effects") or [])}
    if getattr(ctx, "hooks", None) is not None:
        # seq 是同一会话每次收尾的唯一坐标：没有它，钩子幂等会把“同一个会话的
        # 第二次收尾”当成重复事件直接吞掉，自续闭环只能跑一轮。
        seq = rec.get("updated") or rec.get("turn") or len(rec.get("messages") or [])
        sent = ctx.hooks.emit("sessions.finished", {
            "id": rec.get("id"), "kind": rec.get("kind"),
            "role": rec.get("role"), "ticket": rec.get("ticket"),
            "seq": str(seq)})
        out["hooks"] = sent
        return out
    return out


def _seq_of(kind, items):
    """同一 kind 的会话序号：拿已有最大值 + 1，绝不复用已有会话 id。"""
    best = 0
    for rel in items or []:
        name = str(rel).rsplit("/", 1)[-1].rsplit(".", 1)[0]
        if not name.startswith((kind or "role") + "-"):
            continue
        tail = name[len(kind) + 1:]
        if tail.isdigit():
            best = max(best, int(tail))
    return best + 1


def _role_guard(ctx, payload):
    """项目覆盖层禁用岗位就不许再拉这条线：岗位启停必须与派单联动，否则禁用只是展示。

    内置只读/系统岗位恒定受保护，项目禁用标记对它们无效。
    """
    role = payload.get("role") or ""
    project = payload.get("project") or ""
    if not role or not project or (payload.get("kind") or "role") != "role":
        return ""
    # 项目档案由编排层读好传进来（sessions 不越权去碰 projects 目录），这里只做裁决。
    ov = payload.get("project_overrides") or {}
    if role not in set(ov.get("roles") or []):
        return ""
    # 内置系统/只读岗位恒定受保护：岗位属性由编排层从契约里取出传进来，模块不读库。
    if payload.get("role_system") or payload.get("role_readonly"):
        return ""
    tpl = _msg_tpl(ctx).get("role_disabled") or ""
    return tpl.format(role=role, project=project) if tpl else ""


def _route_spawn(ctx, payload):
    """造会话：幂等键只做互斥闸（同工单同岗同类型在并发时只放一个进去），
    重复/重放交给下面 `_spawn` 自带的在途复用判定，不在这里丢弃工作。"""
    sig = "|".join([str(payload.get("ticket") or ""), str(payload.get("role") or ""),
                    str(payload.get("kind") or "role")])
    key = str(ctx.api.call("codec.digest", {"text": sig}, caller=None).get("hex") or "")[:40]
    claim = ctx.api.call("store.claim", {
        "module": "agent/sessions", "bucket": "spawn", "key": key,
        "route": "sessions.spawn", "scope": str(payload.get("ticket") or ""),
        "lease_seconds": 300}, caller=None)
    if not claim.get("claimed") and claim.get("status") == "abandoned":
        raise ctx.ApiError("Session creation was abandoned. Check the existing record before retrying.", code="idem_abandoned", status=409)
    rec = _spawn(ctx, payload)
    if claim.get("claimed"):
        ctx.api.call("store.settle", {
            "module": "agent/sessions", "bucket": "spawn", "key": key,
            "status": "done", "result_digest": str(rec.get("id") or "")}, caller=None)
    return rec


def _spawn(ctx, payload):
    """Create a session without static position prompts."""
    kind = payload.get("kind") or "role"
    tpl = _msg_tpl(ctx)
    guard = _role_guard(ctx, payload)
    if guard:
        raise ctx.ApiError(guard, code="role_disabled", status=403)
    logs_paths = _cfg_logs(ctx)
    listed = ctx.api.call("store.glob", {
        "module": "agent/logs",
        "pattern": logs_paths.get("session_glob") or ""}, caller=None)
    records = []
    for rel in listed.get("items") or []:
        row = ctx.api.call("store.read", {"module": "agent/logs",
                                          "path": rel}, caller=None)
        if row.get("value"):
            records.append(row["value"])
    pick = ctx.api.call("sessions.reuse_target", {
        "ticket": payload.get("ticket"), "role": payload.get("role"),
        "records": records}, caller=None).get("item")
    if payload.get("ticket") and any(
            r.get("ticket") == payload["ticket"] and (r.get("meta") or {}).get("todo_owner")
            and (kind != "pm" or payload.get("role") != "pm" or not pick)
            for r in records):
        raise ctx.ApiError("Send this assignment to the PM Todo decision.", code="todo_owner", status=409)
    if pick:
        return _reuse(ctx, payload, pick)
    nid = ctx.api.call("store.id", {"value": payload.get("name")}, caller=None)
    baseline = _seq_of(kind, listed.get("items")) - 1
    seq = payload.get("seq") or ctx.api.call("store.next_seq", {
        "bucket": "session:" + kind, "baseline": baseline}, caller=None).get("seq")
    now = ctx.api.call("clock.now", {}, caller=None)
    meta = dict(payload.get("meta") or {})
    if payload.get("tools") and not meta.get("todo_owner"):
        meta["tools"] = payload.get("tools")
    if payload.get("machine"):
        meta["machine"] = payload.get("machine")
    if payload.get("flow"):
        meta["flow"] = payload.get("flow")
    if payload.get("active"):
        meta["active"] = payload.get("active")
    if payload.get("stages"):
        meta["stages"] = payload.get("stages")
    if payload.get("stage"):
        meta["stage"] = payload.get("stage")
    rec = ctx.api.call("sessions.build", {
        "kind": kind, "seq": seq,
        "name": nid.get("id"), "ticket": payload.get("ticket"),
        "role": payload.get("role"), "project": payload.get("project"),
        "max_steps": payload.get("max_steps"), "meta": meta,
        "prompt": "",
        "constraint": None if meta.get("todo_owner") else payload.get("constraint"),
        "injected": "" if meta.get("todo_owner") else payload.get("injected") or "",
        "prefix": "", "task": payload.get("task"), "intro": payload.get("intro"),
        "now": now.get("ts")}, caller=None)
    view = ctx.api.call("sessions.view", {"rec": rec}, caller=None)
    view["rec"] = rec
    rel_path = _record_path(logs_paths, rec.get("id") or "")
    body_effect = {"kind": "write", "module": "agent/logs",
                   "path": rel_path, "value": rec}
    log_rec = ctx.api.call("logs.record", {
        "path": rel_path, "kind": "session",
        "layer": "ticket" if rec.get("ticket") else "public",
        "project": rec.get("project") or "", "ticket": rec.get("ticket") or "",
        "name": rec.get("id") or ""}, caller=None)
    view["effects"] = [body_effect] + (log_rec.get("effects") or [])
    return view


def _reuse(ctx, payload, rec):
    """Send a task to an existing session.

    回执带 reused=True 与 reused_session=会话 id，调用方可据此区分复用/新建；
    任务文本按 user 消息追加进该会话（与 session-send 同一纯函数），状态由 idle 回到 queued，
    由需求侧原有的派发链路驱动它继续跑，避免同岗多条线并发覆盖结论。
    """
    view = ctx.api.call("sessions.view", {"rec": rec}, caller=None)
    sid = rec.get("id") or view.get("id") or ""
    effects = []
    task = str(payload.get("task") or "")
    if not task.strip():
        task = ""
    if task:
        owner = (rec.get("meta") or {}).get("todo_owner")
        if not owner:
            ctx.runtime.stop(sid)
        row = ctx.api.call("store.read", {
            "module": "agent/logs", "path": _record_path(_cfg_logs(ctx), sid)}, caller=None)
        base = row.get("value") or rec
        now = ctx.api.call("clock.now", {}, caller=None)
        # 复用同步绑定（T-20261207-0002）：项目归属只信工单，副本随写入归一，
        # 不让错项目带进沙箱。权威项目由调用方从工单侧显式传入。
        sync = ctx.api.call("sessions.bind_sync", {
            "rec": base, "project": payload.get("project"), "now": now.get("ts")},
            caller=None)
        base = sync.get("rec") or base
        args = dict(text=task, now=now.get("ts"), project=payload.get("project"))
        if owner:
            args["kind"] = "assignment"
        fresh = ctx.api.call("sessions.appendmsg", dict(rec=base, **args), caller=None)
        rel = _record_path(_cfg_logs(ctx), sid)
        effects.append({"kind": "update", "module": "agent/logs", "path": rel,
                        "fn": "sessions.appendmsg", "args": args})
        view = ctx.api.call("sessions.view", {"rec": fresh}, caller=None)
    view["rec"] = view.get("rec") or rec
    view["id"] = sid
    view["reused"] = True
    view["reused_session"] = sid
    view["delivered"] = bool(task)
    view["effects"] = effects
    return view


_SESSION_TIME = ("created", "updated")
_MESSAGE_TIME = ("at",)


def _timed_at(fn):
    """报文回读只带一个顶层时间点 at：按需点开时也得是 +08:00 ISO，别把 epoch 露给界面。"""
    def handler(ctx, payload):
        out = fn(payload)
        if isinstance(out, dict) and out.get("at") not in (None, ""):
            out = dict(out)
            out["at"] = ctx.clock.iso_value(out["at"])
        return out
    return handler


def _expanded(ctx, rec):
    ref = (rec or {}).get("journal")
    if not ref:
        return rec
    log = ctx.storage.journal("agent/logs", ref)
    practices = log.read("practice")
    frames = log.read("frame") if ref["depth"] else {}
    messages = log.expand(rec.get("messages", []), "delivery", "delivery_ref")
    return dict(rec, messages=messages, practices=[practices[k] for k in sorted(practices, key=int)],
                stack=[frames[str(i)] for i in range(ref["depth"])])


def _timed(fn):
    """会话视图成形后统一时间口径：created/updated 与每条消息的 at 一律 +08:00 ISO。

    落盘记录仍存 epoch（排序、fencing、空闲秒数都按 epoch 直接比），
    只在对外这一层转文本，免得页面、接口、下游需求各拿一种写法。
    """
    base = _as_handler(fn)

    def handler(ctx, payload):
        if fn in (_pure.view, _pure.present) and payload.get("rec"):
            payload = dict(payload, rec=_expanded(ctx, payload["rec"]))
        elif fn is _pure.screen:
            payload = dict(payload, rows=[_expanded(ctx, r) for r in payload.get("rows") or ()])
        out = ctx.clock.iso_fields(base(ctx, payload), _SESSION_TIME)
        msgs = out.get("messages")
        if isinstance(msgs, list):
            out["messages"] = [ctx.clock.iso_fields(m, _MESSAGE_TIME) for m in msgs]
        items = out.get("items")
        if isinstance(items, list):
            out["items"] = [ctx.clock.iso_fields(i, _SESSION_TIME) for i in items]
        return out
    return handler


def _as_handler(fn):
    def handler(ctx, payload):
        payload = dict(payload or {})
        if "tpl" not in payload:
            payload["tpl"] = _msg_tpl(ctx)
        if "paths" not in payload:
            payload["paths"] = _cfg_logs(ctx)
        return fn(payload)
    return handler


def _flow_plan_handler(ctx, payload):
    """flow_plan 注册壳：末条正文指纹经 codec.digest 注入后进纯函数。

    摘要也是能力（capability-routes 契约），纯函数不自带 hashlib：
    这里取末条模型正文、算指纹，纯函数只做进度签名比对。"""
    payload = dict(payload or {})
    text = _run_pure._tail_text(payload.get("rec") or {})
    hexd = (ctx.api.call("codec.digest", {"text": text, "algorithm": "md5"},
                         caller=None) or {}).get("hex") or ""
    payload["tail_sig"] = _run_pure._tail_sig(text, hexd)
    return _as_handler(_run_pure.flow_plan)(ctx, payload)


def _msg_tpl(ctx):
    row = ctx.api.call("store.read", {
        "module": "agent/sessions", "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def _cfg_logs(ctx):
    row = ctx.api.call("config.get", {"key": "logs.paths"}, caller=None)
    return row.get("value") or {}


def _record_path(paths, sid):
    t = (paths or {}).get("session") or ""
    return t.format(id=sid) if t else sid


def _route_wire_stats(ctx, payload):
    """只读诊断：按 session_id 汇总报文健康度（T-20261202-0017 AC1/AC2/AC5）。

    数据源与 wire_load 同源（rec.messages[].wire 的 ref + agent/logs 原文），但走独立分支：
    ref 读不到时记为缺失而不是静默退回摘要，故两个路由的容错语义不同、互不影响。
    本路由不写盘、不发通知、不改任何既有记录。
    """
    sid = str(payload.get("session_id") or "")
    rec = None
    if sid:
        tpl = _cfg_logs(ctx).get("session_glob") or ""
        path = _record_path(_cfg_logs(ctx), sid)
        listed = ctx.api.call("store.glob", {
            "module": "agent/logs", "pattern": tpl}, caller=None)
        items = listed.get("items") or []
        if path in items:
            row = ctx.api.call("store.read", {
                "module": "agent/logs", "path": path}, caller=None)
            far = row.get("value")
            if isinstance(far, dict) and str(far.get("id") or sid) == sid:
                rec = far
    if rec is None:  # 会话不存在/无报文：零值 + found=False，不抛异常（AC5）
        return _stats.wire_stats_p({"session_id": sid, "rec": None})
    refs = []
    for m in rec.get("messages") or []:
        w = (m or {}).get("wire")
        ref = str(w.get("ref") or "") if isinstance(w, dict) else ""
        if ref and ref not in refs:
            refs.append(ref)
    docs = {}
    for ref in refs:
        try:
            row = ctx.api.call("store.read_text", {
                "module": "agent/logs", "path": ref}, caller=None)
        except Exception:  # noqa: BLE001 —— 读不到即缺失，交由纯函数计入 missing_files
            docs[ref] = None
            continue
        docs[ref] = row.get("value")
    return _stats.wire_stats_p({"session_id": sid, "rec": rec, "docs": docs})
