"""Schedule timers across project and ticket lifecycles.

The LLM or secretary registers once or cron timers for a project or ticket role. The background loop scans every
tick_interval_s and fires due slots idempotently. notify queues a message for the project secretary and spawn_ticket
creates a ticket. Failures populate last_run and retain the slot for retry. Audit all unauthorized reads and writes.

The module returns new state as write or append effects for demands to persist via runtime.apply.
"""
from __future__ import annotations

import threading

from .private import _pure

_MODULE = "agent/timer"


def setup(ctx):
    pairs = [
        ("timer.create", _route_create),
        ("timer.list", _route_list),
        ("timer.index", _route_index),
        ("timer.update", _route_update),
        ("timer.pause", _route_pause),
        ("timer.resume", _route_resume),
        ("timer.toggle", _route_toggle),
        ("timer.delete", _route_delete),
        ("timer.tick", _route_tick),
        ("timer.plan", _route_plan),
        ("timer.record", _route_record),
        ("timer.budget", _route_budget),
        ("timer.report", _route_report),
        ("timer.history", _route_history),
    ]
    for name, fn in pairs:
        ctx.api.register(name, fn, _doc(name), module="timer")
    _register_tools(ctx)
    return True


def start(ctx):
    """上线入口：拉起后台扫描循环；启动即按 next_at 与 max_catchup 补触发漏跑槽位。"""
    cfg = _cfg(ctx)
    interval = int(cfg.get("tick_interval_s") or 30)

    def _loop():
        while True:
            try:
                # tick 是需求入口：编排与落盘都在 timer-tick 里显式完成。
                ctx.api.call("timer.tick", {}, caller=None)
            except Exception:  # noqa: BLE001 —— 扫描失败不得掀翻后台循环
                pass
            ctx.api.call("clock.sleep", {"seconds": interval}, caller=None)

    thread = threading.Thread(target=_loop, daemon=True, name="timer-tick")
    thread.start()
    return True


# ---------------------------------------------------------------- 配置与文案

_TIMER_TIME = ("next_at", "created", "updated")


def _shape_row(ctx, row):
    """定时器行对外时间口径：next_at/created/updated 与 last_run.at 一律 +08:00 ISO。

    落盘与调度比较仍用 epoch 秒（槽位幂等、补触发都按 epoch 直接算），
    只在这一层转文本；同一条记录在列表、详情、聚合里必须是同一种写法。
    """
    out = ctx.clock.iso_fields(row, _TIMER_TIME)
    # view_row/view_rows 保证每行都带 last_run 字典（未触发时 at/ok 为 None），
    # 所以这里不写「不是 dict 就跳过」的死分支：缺键说明成形层坏了，当场炸比静默漏转好。
    out["last_run"] = ctx.clock.iso_fields(out["last_run"], ("at",))
    return out


def _shape_rows(ctx, rows):
    return [_shape_row(ctx, row) for row in (rows or [])]


def _cfg(ctx):
    row = ctx.api.call("config.get", {"key": "timer"}, caller=None)
    return row.get("value") or {}


def _msg(ctx):
    row = ctx.api.call("store.read", {"module": _MODULE, "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def _doc(name):
    return {
        "timer.create": "Check scope, quota and duplicate requests before scheduling the next trigger.",
        "timer.list": "List timers within the current scope.",
        "timer.index": "Return timer counts and rows.",
        "timer.update": "Update timer settings and reschedule the next trigger.",
        "timer.pause": "Pause an active timer.",
        "timer.resume": "Resume a paused timer and reschedule it.",
        "timer.toggle": "Pause or resume according to the current state.",
        "timer.delete": "Remove a timer and its execution audit.",
        "timer.tick": "Run timer-tick to process and persist due slots.",
        "timer.plan": "Plan due notifications and tickets without firing or writing.",
        "timer.record": "Record the trigger outcome and update attempts, fired and last_run.",
        "timer.budget": "Audit tracked progress and pause after repeated idle checks.",
        "timer.report": "Summarize fired and skipped slots.",
        "timer.history": "Return recent results and audit entries for one timer.",
    }.get(name, "")


# ---------------------------------------------------------------- 存储读写

def _record_path(project, tid):
    return "projects/%s/timers.yaml" % project


def _runs_path(project, tid):
    return "projects/%s/runs/%s.jsonl" % (project, tid)


def _load_records(ctx, project=None):
    listed = ctx.api.call("store.glob", {"module": _MODULE,
                                         "pattern": "projects/*/timers.yaml"}, caller=None)
    records = []
    for rel in listed.get("items") or []:
        row = ctx.api.call("store.read", {"module": _MODULE, "path": rel}, caller=None)
        items = (row.get("value") or {}).get("items") or []
        for rec in items:
            if project and rec.get("project") != project:
                continue
            records.append(rec)
    return records


def _find(ctx, tid):
    for rec in _load_records(ctx):
        if rec.get("id") == tid:
            return rec
    return None


def _write_effect(project, records):
    return {"kind": "write", "module": _MODULE,
            "path": _record_path(project, records[0].get("id") if records else ""),
            "value": {"items": records}}


def _json_line(ctx, entry):
    out = ctx.api.call("codec.json_encode", {"value": entry}, caller=None)
    return (out.get("text") or "") + "\n"


def _audit_effect(ctx, entry):
    return {"kind": "append_text", "module": _MODULE, "path": "audit.jsonl",
            "text": _json_line(ctx, entry)}


def _audit(ctx, caller, action, rec, decision, reason):
    now = ctx.api.call("clock.now", {}, caller=None).get("ts")
    entry = {
        "at": now,
        "caller_scope": caller.get("scope"),
        "caller_session": caller.get("session"),
        "role": caller.get("role"),
        "action": action,
        "target_id": (rec or {}).get("id") or "",
        "target_project": (rec or {}).get("project") or caller.get("project"),
        "target_ticket": (rec or {}).get("ticket") or caller.get("ticket"),
        "decision": decision,
        "reason": reason or "",
    }
    return [_audit_effect(ctx, entry)]


def _err(code, status, message):
    return {"ok": False, "code": code, "status": status, "error": message}


# ---------------------------------------------------------------- 路由

def _route_create(ctx, payload):
    payload = dict(payload or {})
    caller = _pure.normalize_caller(payload)
    tpl = _msg(ctx)
    cfg = _cfg(ctx)

    # 作用域守卫：global 可跨项目；project/ticket 只能落自己名下
    if caller["scope"] != "global":
        if caller["project"] != str(payload.get("project") or ""):
            effects = _audit(ctx, caller, "create", None, "deny", "cross_project")
            return {**_err("forbidden_scope", 403, tpl.get("forbidden_scope") or ""),
                    "effects": effects}
        if caller["scope"] == "ticket" and caller["ticket"] != str(payload.get("ticket") or ""):
            effects = _audit(ctx, caller, "create", None, "deny", "cross_ticket")
            return {**_err("forbidden_scope", 403, tpl.get("forbidden_scope") or ""),
                    "effects": effects}

    all_records = _load_records(ctx)
    records = [r for r in all_records if r.get("project") == payload.get("project")]
    quota = _pure.quota_check(records, cfg)
    if quota["ok"] is False:
        effects = _audit(ctx, caller, "create", None, "deny", quota["code"])
        return {**_err(quota["code"], 409, tpl.get("quota_exceeded") or ""), "effects": effects}

    signature = _pure.idem_signature(payload)
    for rec in records:
        if rec.get("signature") == signature:
            effects = _audit(ctx, caller, "create", rec, "allow", "deduped")
            view = _shape_row(ctx, _pure.view_row(rec))
            return {"ok": True, "id": rec.get("id"), "next_at": ctx.clock.iso_value(rec.get("next_at")),
                    "tz": rec.get("tz"), "status": rec.get("status"),
                    "deduped": True, "view": view, "effects": effects}

    now = ctx.api.call("clock.now", {}, caller=None).get("ts")
    schedule = ctx.clock.schedule_next({
        "kind": payload.get("kind"), "expr": payload.get("expr"),
        "tz": payload.get("tz"), "after": now,
        "min_interval_s": cfg.get("min_interval_s")})
    spec = _pure.validate_spec(payload, schedule)
    if spec["ok"] is False:
        effects = _audit(ctx, caller, "create", None, "deny", spec["code"])
        return {**_err(spec["code"], 400, tpl.get(spec["code"]) or ""), "effects": effects}

    seq = ctx.api.call("store.next_seq", {
        "bucket": "timer", "baseline": _baseline(all_records)},
        caller=None).get("seq")
    tid = "tm-%04d" % int(seq or 1)
    rec = {
        "id": tid,
        "project": payload.get("project"),
        "ticket": payload.get("ticket") or "",
        "title": payload.get("title"),
        "kind": payload.get("kind"),
        "expr": payload.get("expr"),
        "tz": payload.get("tz") or cfg.get("default_tz") or "Asia/Shanghai",
        "action": payload.get("action"),
        "role": payload.get("role") or "",
        "payload": payload.get("payload") or {},
        "creator_session": caller["session"],
        "created_by": caller["role"],
        "creator": payload.get("creator") or caller["role"],
        "source_session": payload.get("source_session") or caller["session"],
        "status": "active",
        "next_at": spec.get("next_at"),
        "last_run": None,
        "attempts": 0,
        "fired": [],
        "signature": signature,
        "created": now,
        "updated": now,
    }
    records.append(rec)
    effects = [_write_effect(rec["project"], records)]
    effects += _audit(ctx, caller, "create", rec, "allow", "create")
    return {"ok": True, "id": tid, "next_at": rec["next_at"], "tz": rec["tz"],
            "status": rec["status"], "deduped": False,
            "view": _shape_row(ctx, _pure.view_row(rec)), "effects": effects}


def _baseline(records):
    best = 0
    for rec in records or []:
        name = str(rec.get("id") or "")
        if name.startswith("tm-"):
            tail = name[3:]
            if tail.isdigit():
                best = max(best, int(tail))
    return best


def _route_list(ctx, payload):
    payload = dict(payload or {})
    caller = _pure.normalize_caller(payload)
    records = _pure.filter_scope(_load_records(ctx, payload.get("project")), caller)
    if payload.get("id"):
        records = [r for r in records if r.get("id") == payload["id"]]
    rows = _shape_rows(ctx, _pure.view_rows(records))
    return {"project": payload.get("project") or "", "total": len(rows), "items": rows}


def _route_index(ctx, payload):
    payload = dict(payload or {})
    caller = _pure.normalize_caller(payload)
    records = _pure.filter_scope(_load_records(ctx, payload.get("project")), caller)
    rows = _shape_rows(ctx, _pure.view_rows(records))
    now = ctx.api.call("clock.now", {}, caller=None).get("ts")
    # 行里的时间点已经成 ISO，自然日口径也必须用本地日期串：拿 epoch 直接切前 10 位
    # 只会得到一串数字前缀，今天触发数恒为 0。
    today = ctx.clock.iso(now)[:10] if now else ""
    return {"total": len(rows), "rows": rows,
            "counts": _pure.index_stats(rows, today),
            "groups": _pure.project_groups(rows, today)}


def _authorize_load(ctx, payload, action):
    caller = _pure.normalize_caller(payload)
    rec = _find(ctx, payload.get("id"))
    if rec is None:
        message = _msg(ctx).get("missing") or "Timer not found: {id}"
        return caller, None, _err("not_found", 404, message.format(id=payload.get("id") or ""))
    verdict = _pure.authorize(caller, rec, action)
    if verdict["ok"] is False:
        effects = _audit(ctx, caller, action, rec, "deny", verdict["reason"])
        return caller, rec, {**_err(verdict["code"], 403, _msg(ctx).get("forbidden_scope") or ""),
                             "effects": effects}
    return caller, rec, None


def _route_update(ctx, payload):
    payload = dict(payload or {})
    caller, rec, denied = _authorize_load(ctx, payload, "update")
    if denied:
        return denied
    cfg = _cfg(ctx)
    now = ctx.api.call("clock.now", {}, caller=None).get("ts")
    before = (rec.get("kind"), rec.get("expr"), rec.get("tz"))
    edits = ("title", "expr", "tz", "action", "ticket", "role")
    for key in edits:
        # 表单留空表示「沿用原值」（如 tz 提示语），空串不能当成清空时区。
        if payload.get(key) not in (None, ""):
            rec[key] = payload[key]
    if (rec.get("kind"), rec.get("expr"), rec.get("tz")) == before:
        # 只改标题/动作/挂靠对象时调度没变，重排会白白推后下一次触发。
        rec["updated"] = now
        records = _load_records(ctx, rec["project"])
        records = [r for r in records if r.get("id") != rec["id"]] + [rec]
        effects = [_write_effect(rec["project"], records)]
        effects += _audit(ctx, caller, "update", rec, "allow", "update")
        return {"ok": True, "id": rec["id"], "next_at": ctx.clock.iso_value(rec.get("next_at")),
                "status": rec.get("status"), "effects": effects}
    schedule = ctx.clock.schedule_next({
        "kind": rec.get("kind"), "expr": rec.get("expr"), "tz": rec.get("tz"),
        "after": now, "min_interval_s": cfg.get("min_interval_s")})
    spec = _pure.validate_spec(rec, schedule)
    if spec["ok"] is False:
        effects = _audit(ctx, caller, "update", rec, "deny", spec["code"])
        return {**_err(spec["code"], 400, _msg(ctx).get(spec["code"]) or ""), "effects": effects}
    rec["next_at"] = spec.get("next_at")
    rec["updated"] = now
    records = _load_records(ctx, rec["project"])
    records = [r for r in records if r.get("id") != rec["id"]] + [rec]
    effects = [_write_effect(rec["project"], records)]
    effects += _audit(ctx, caller, "update", rec, "allow", "update")
    return {"ok": True, "id": rec["id"], "next_at": ctx.clock.iso_value(rec.get("next_at")),
            "status": rec["status"], "effects": effects}


def _route_pause(ctx, payload):
    caller, rec, denied = _authorize_load(ctx, payload, "pause")
    if denied:
        return denied
    if rec.get("status") == "paused":
        # 已是暂停态再 pause 属重复动作：不静默成功，避免调用方以为状态被刷新。
        return _err("bad_state", 409, _msg(ctx).get("bad_state") or "")
    now = ctx.api.call("clock.now", {}, caller=None).get("ts")
    rec["status"] = "paused"
    rec["updated"] = now
    records = _load_records(ctx, rec["project"])
    records = [r for r in records if r.get("id") != rec["id"]] + [rec]
    effects = [_write_effect(rec["project"], records)]
    effects += _audit(ctx, caller, "pause", rec, "allow", "pause")
    return {"ok": True, "id": rec["id"], "status": rec["status"],
            "next_at": ctx.clock.iso_value(rec.get("next_at")), "effects": effects}


def _route_resume(ctx, payload):
    caller, rec, denied = _authorize_load(ctx, payload, "resume")
    if denied:
        return denied
    if rec.get("status") == "active":
        return _err("bad_state", 409, _msg(ctx).get("bad_state") or "")
    cfg = _cfg(ctx)
    now = ctx.api.call("clock.now", {}, caller=None).get("ts")
    schedule = ctx.clock.schedule_next({
        "kind": rec.get("kind"), "expr": rec.get("expr"), "tz": rec.get("tz"),
        "after": now, "min_interval_s": cfg.get("min_interval_s")})
    if schedule.get("ok"):
        rec["next_at"] = schedule.get("ts")
    rec["status"] = "active"
    rec["updated"] = now
    records = _load_records(ctx, rec["project"])
    records = [r for r in records if r.get("id") != rec["id"]] + [rec]
    effects = [_write_effect(rec["project"], records)]
    effects += _audit(ctx, caller, "resume", rec, "allow", "resume")
    return {"ok": True, "id": rec["id"], "status": rec["status"], "effects": effects}


def _route_toggle(ctx, payload):
    action = str(payload.get("action") or "")
    if action == "pause":
        return _route_pause(ctx, payload)
    if action == "resume":
        return _route_resume(ctx, payload)
    return _err("bad_action", 400, _msg(ctx).get("bad_action") or "")


def _route_delete(ctx, payload):
    caller, rec, denied = _authorize_load(ctx, payload, "delete")
    if denied:
        return denied
    # 定时器按项目聚合成一份 timers.yaml：删一条要重写聚合档，删整档会把同项目其它定时器一起删掉。
    # 执行明细是单条 jsonl 文件，按文件删，别用 remove_dir 去删一个文件路径。
    remain = [r for r in _load_records(ctx, rec["project"]) if r.get("id") != rec["id"]]
    effects = [
        _write_effect(rec["project"], remain),
        {"kind": "remove", "module": _MODULE, "path": _runs_path(rec["project"], rec["id"])},
    ]
    effects += _audit(ctx, caller, "delete", rec, "allow", "delete")
    return {"ok": True, "id": rec["id"], "status": "deleted", "effects": effects}


def _route_tick(ctx, payload):
    """扫描入口：只按名跑 timer-tick 需求，触发与状态收口都在需求树里显式写。"""
    resp = ctx.demand_engine.run_callable("timer-tick", dict(payload or {})) or {}
    out = resp.get("result") or {}
    if isinstance(out, dict):
        out = dict(out)
        out["ok"] = bool(resp["ok"])
        lr = out.get("last_run")
        if isinstance(lr, dict) and lr.get("at") is not None:
            lr = dict(lr)
            lr["at"] = ctx.clock.iso_value(lr.get("at"))
            out["last_run"] = lr
        if resp.get("failed"):
            out["failed"] = resp.get("failed")
        return out
    return {"ok": bool(resp["ok"]), "result": out}


def _route_plan(ctx, payload):
    """扫描规划：算出到期槽位并分成 notify/spawn 两路任务，不改状态、不触发。"""
    payload = dict(payload or {})
    cfg = _cfg(ctx)
    max_catchup = int(cfg.get("max_catchup") or 5)
    now = payload.get("now") or ctx.api.call("clock.now", {}, caller=None).get("ts")
    records = [r for r in _load_records(ctx) if r.get("status") == "active"]
    skipped, notify, spawn = [], [], []
    for rec in records:
        last = rec.get("last_run") or {}
        after = last.get("at") or rec.get("created") or 0
        if last and not last.get("ok", True):
            # 失败槽位不记 fired：游标退回该槽位前一刻，下一次扫描还能把它取到重试，
            # 否则 after 正好落在槽位上，被区间判成已过，失败就成了漏跑。
            after = max(0.0, float(after) - 1.0)
        due = ctx.clock.due_slots({
            "kind": rec.get("kind"), "expr": rec.get("expr"), "tz": rec.get("tz"),
            "after": after, "now": now, "limit": max_catchup})
        if not due.get("ok"):
            skipped.append({"id": rec.get("id"), "slot": None, "reason": due.get("code")})
            continue
        pending = _pure.due_select(rec, due.get("slots"), rec.get("fired"), max_catchup)
        for slot in pending:
            base = {"id": rec.get("id"), "project": rec.get("project"),
                    "slot": slot, "action": rec.get("action"), "now": now}
            if rec.get("action") == "notify":
                notify.append({**base, "msg_id": "timer:%s:%s" % (rec["id"], slot),
                               "title": rec.get("title"),
                               "text": (rec.get("payload") or {}).get("text") or rec.get("title")})
            else:
                spawn.append({**base,
                              "request": {
                                  "title": (rec.get("payload") or {}).get("title") or rec.get("title"),
                                  "goal": (rec.get("payload") or {}).get("goal") or rec.get("title"),
                                  "project": rec["project"], "role": rec.get("role"),
                                  "meta": {"source": "timer", "timer_id": rec["id"], "slot": slot}}})
    return {"ok": True, "now": now, "notify": notify, "spawn": spawn,
            "skipped": skipped, "effects": []}


def _route_record(ctx, payload):
    """槽位收口：按一次触发的实际结果更新定时器状态并产出运行审计。"""
    item = dict(payload.get("item") or {})
    result = payload.get("result") or {}
    now = payload.get("now")
    tpl = _msg(ctx)
    project = str(item.get("project") or "")
    slot = item.get("slot")
    tid = str(item.get("id") or "")
    records = _load_records(ctx, project)
    rec = next((r for r in records if r.get("id") == tid), None)
    if rec is None:
        return {"ok": True, "fired": [], "skipped": [{"id": tid, "slot": slot,
                                                     "reason": "missing"}], "effects": []}
    if slot in (rec.get("fired") or []):
        return {"ok": True, "fired": [], "skipped": [{"id": tid, "slot": slot,
                                                     "reason": "already_fired"}], "effects": []}
    overnight = rec.get("action") != "notify"
    if overnight:
        out = result.get("result") or {}
        ticket = str(out.get("id") or out.get("ticket") or "") if isinstance(out, dict) else ""
        ok = bool(result.get("ok", True)) and bool(ticket)
        detail = ticket if ok else (str(result.get("error") or "")
                                    or (tpl.get("trigger_failed") or "Ticket creation failed."))
        outcome = "ticket_created"
    else:
        ok = bool(result.get("ok", True))
        detail = "" if ok else (str(result.get("error") or "")
                                or (tpl.get("trigger_failed") or "Failed to queue the notification."))
        outcome = "notify_pushed"
    rec["attempts"] = int(rec.get("attempts") or 0) + 1
    rec["last_run"] = {"at": now, "ok": ok, "detail": detail,
                       "attempt": rec["attempts"]}
    entry = _pure.run_record(rec, slot, ok, detail, rec["attempts"], now,
                             rec.get("action"))
    effects = [{"kind": "append_text", "module": _MODULE,
                "path": _runs_path(project, rec["id"]),
                "text": _json_line(ctx, entry)}]
    if ok:
        rec["fired"].append(slot)
        if rec.get("kind") == "once":
            rec["status"] = "done"
        else:
            cfg = _cfg(ctx)
            nxt = ctx.clock.schedule_next({
                "kind": rec.get("kind"), "expr": rec.get("expr"),
                "tz": rec.get("tz"), "after": now,
                "min_interval_s": cfg.get("min_interval_s")})
            if nxt.get("ok"):
                rec["next_at"] = nxt.get("ts")
        fired = [{"id": rec["id"], "slot": slot, "outcome": outcome}]
        skipped = []
    else:
        fired = []
        skipped = [{"id": rec["id"], "slot": slot, "reason": detail}]
    records_all = _load_records(ctx, project)
    records_all = [r for r in records_all if r.get("id") != rec["id"]] + [rec]
    effects.append(_write_effect(project, records_all))
    return {"ok": True, "fired": fired, "skipped": skipped, "effects": effects}


def _route_budget(ctx, payload):
    """进展预算：触发后核对跟踪目标有没有动，连续无进展超阈值自动暂停并留痕。

    进展签名 = 跟踪目标（工单/项目）会话的岗位状态、阶段、清单/动作/产出计数与消息
    条数集合；读会话与拼签名在能力内，闲置计数与暂停判定交纯函数，落盘与审计
    交需求 runtime.apply。目标没有会话 = 没有跟踪对象，不计闲置。
    """
    rec = _find(ctx, str(payload.get("id") or ""))
    if rec is None:
        return {"ok": True, "missing": True, "idle_ticks": 0, "pause": False, "effects": []}
    project = str(rec.get("project") or "")
    ticket = str(rec.get("ticket") or "")
    logs_cfg = (ctx.api.call("config.get", {"key": "logs.paths"}, caller=None)
                .get("value") or {})
    listed = ctx.api.call("store.glob", {"module": "agent/logs",
                                         "pattern": logs_cfg.get("session_glob") or ""},
                          caller=None)
    sessions = []
    for rel in listed.get("items") or []:
        row = ctx.api.call("sessions.read", {"path": rel}, caller=None)
        s = row.get("value")
        if not s:
            continue
        if ticket:
            if str(s.get("ticket") or "") == ticket:
                sessions.append(s)
        elif str(s.get("project") or "") == project:
            sessions.append(s)
    if not sessions:
        return {"ok": True, "scope_empty": True,
                "idle_ticks": int(rec.get("idle_ticks") or 0),
                "pause": False, "effects": []}
    sig = ctx.api.call("codec.digest", {
        "text": _pure.progress_sig({"sessions": sessions}).get("text") or ""},
        caller=None).get("hex") or ""
    now = ctx.api.call("clock.now", {}, caller=None)
    out = _pure.budget_step({
        "last_sig": rec.get("last_sig"), "sig": sig,
        "idle_ticks": rec.get("idle_ticks"),
        "max_idle_ticks": payload.get("max_idle_ticks"),
        "now": now.get("ts"),
        "pause_text": (_msg(ctx) or {}).get("idle_budget") or ""})
    rec2 = dict(rec)
    rec2["idle_ticks"] = out["idle_ticks"]
    rec2["last_sig"] = sig
    effects = []
    if out.get("pause"):
        rec2["status"] = "paused"
        rec2["paused_reason"] = out.get("reason") or ""
        effects.append({"kind": "append_text", "module": _MODULE,
                        "path": _runs_path(project, rec2.get("id")),
                        "text": _json_line(ctx, out.get("entry") or {})})
    records_all = _load_records(ctx, project)
    records_all = [r for r in records_all if r.get("id") != rec2["id"]] + [rec2]
    effects.append(_write_effect(project, records_all))
    return {"ok": True, "idle_ticks": out["idle_ticks"], "pause": out["pause"],
            "effects": effects}


def _route_report(ctx, payload):
    """扫描汇总：把规划期跳过与逐槽位收口结果汇成对外 fired/skipped。"""
    plan = payload.get("plan") or {}
    rows = payload.get("results") or []
    fired, skipped = [], list(plan.get("skipped") or [])
    for row in rows:
        if not isinstance(row, dict):
            continue
        fired.extend(row.get("fired") or [])
        skipped.extend(row.get("skipped") or [])
    return {"ok": True, "fired": fired, "skipped": skipped, "effects": []}


def _route_history(ctx, payload):
    payload = dict(payload or {})
    caller, rec, denied = _authorize_load(ctx, payload, "history")
    if denied:
        return denied
    limit = int(payload.get("limit") or 20)
    row = ctx.api.call("store.read_text", {"module": _MODULE,
                                           "path": _runs_path(rec["project"], rec["id"])},
                       caller=None)
    history = []
    for line in str(row.get("value") or "").splitlines():
        if not line.strip():
            continue
        dec = ctx.api.call("codec.json_decode", {"text": line}, caller=None)
        if dec.get("ok"):
            history.append(dec["value"])
    history = history[-limit:]
    return {"id": rec["id"], "project": rec["project"],
            "last_run": rec.get("last_run"), "history": history}


# ---------------------------------------------------------------- 工具接线

def _register_tools(ctx):
    tools = ctx.tools if hasattr(ctx, "tools") else None
    if tools is None:
        return
    tpl = _msg(ctx)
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
        tools.register(name, tpl.get(desc_key) or "", params,
                       _tool_fn(route), module="timer", kinds=["pm", "secretary"],
                       builtin=True)


def _tool_fn(route):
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


def _session_caller(session):
    """会话上下文 → 权限调用方；作用域与项目/工单取会话记录，模型参数不可改写。"""
    s = session or {}
    ticket = s.get("ticket") or ""
    scope = "ticket" if ticket else "project"
    return {"scope": scope, "project": s.get("project") or "", "ticket": ticket,
            "session": s.get("id") or "", "role": s.get("role") or "",
            "kind": s.get("kind") or ""}
