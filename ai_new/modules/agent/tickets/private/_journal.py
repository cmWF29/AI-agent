"""One durable execution journal per ticket. No standalone session or role dispatch."""
import threading


def path(ctx, owner):
    paths = ctx.api.call("config.get", {"key": "logs.paths"}, caller=None)["value"]
    return paths["session"].format(id=owner)


def create(ctx, ticket, request):
    owner = "run-" + ticket["id"]
    # pm is the durable owner key in ticket records and replay URLs.
    ticket.update(pm=owner, status="running")
    meta = ticket.get("meta") or {}
    journal = dict(id=owner, project=ticket["project"], ticket=ticket["id"],
                   kind="ticket", status="queued", created=ticket["created"],
                   updated=ticket["created"], messages=[], summary="",
                   meta=dict(todo_owner=True, request=request, llm_profile=meta.get("llm_profile", "default"),
                             tool_access=meta.get("tool_access"), before_done=meta.get("before_done", [])))
    return dict(kind="write", module="agent/logs", path=path(ctx, owner), value=journal)


def read(ctx, payload):
    sid = payload["id"]
    rel = path(ctx, sid)
    rec = ctx.api.call("store.read", dict(module="agent/logs", path=rel), caller=None).get("value")
    if not rec or rec.get("id") != sid or not (rec.get("meta") or {}).get("todo_owner") or not rec.get("ticket"):
        raise ctx.ApiError("Missing ticket journal. Check the owner ID.", code="journal_missing", status=404)
    return dict(path=rel, value=rec)


def append(ctx, payload):
    rec = payload.get("rec")
    if not rec or rec.get("id") != payload["owner"] or rec.get("ticket") != payload["ticket"]:
        return dict(ok=False, code="journal_changed", error="Reload the ticket before sending.")
    msg = dict(role="user", kind="human", content=payload["text"], at=payload["now"])
    if payload.get("interrupt"):
        msg["interrupt"] = True
        pending = rec.get("pending_tool")
        if pending and rec["meta"].get("recovery") and pending == payload.get("acknowledge"):
            msg["acknowledge"] = pending
    rec = dict(rec, messages=[*rec.get("messages", []), msg], updated=payload["now"])
    if rec.get("status") != "running":
        rec["status"] = "queued"
    return rec


def recover(ctx, payload):
    cfg = ctx.cfg["sessions"].get("context", {})
    if not cfg.get("resume_on_boot", True):
        return dict(effects=[], resumed=[])
    pattern = ctx.cfg["logs"]["paths"]["session_glob"]
    active = set(ctx.runtime.active_keys())
    effects = []
    for rel in ctx.api.call("store.glob", dict(module="agent/logs", pattern=pattern), caller=None)["items"]:
        rec = ctx.api.call("store.read", dict(module="agent/logs", path=rel), caller=None).get("value")
        if not rec or not rec.get("id") or not rec.get("ticket") or not rec.get("project"):
            continue
        meta = rec.get("meta") or {}
        sid = rec["id"]
        if not meta.get("todo_owner") or sid in active or meta.get("blocked") or path(ctx, sid) != rel:
            continue
        if rec.get("status") != "queued":
            if meta.get("recovery") and meta.get("role_state") == "blocked":
                continue
            if rec.get("status") != "running" and meta.get("role_state") != "working":
                continue
        bound = ctx.api.call("tickets.record_path", dict(project=rec["project"], id=rec["ticket"]), caller=None)
        ticket = ctx.api.call("store.read", dict(module="agent/tickets", path=bound["path"]), caller=None).get("value")
        if not ticket or ticket.get("pm") != sid or ticket.get("status") == "closed" or ticket.get("frozen"):
            continue
        with ctx.storage.claim("agent/logs", sid, inspecting=True) as available:
            if not available:
                continue
        fresh = dict(rec, status="queued", meta=dict(meta, resumed=meta.get("resumed", 0) + 1))
        effects.append(dict(kind="session_recover", module="agent/logs", path=rel, expected=rec,
                            key=sid, value=fresh, id="ticket-run"))
    return dict(effects=effects, resumed=[e["key"] for e in effects])


def start(ctx):
    cfg = ctx.cfg["sessions"].get("reconcile") or {}
    if not cfg.get("enabled"):
        return

    def reconcile():
        while True:
            ctx.api.call("clock.sleep", dict(seconds=cfg["interval_s"]), caller=None)
            ctx.demand_engine.run_callable("ticket-recover", {})

    threading.Thread(target=reconcile, daemon=True, name="ticket-recovery").start()
