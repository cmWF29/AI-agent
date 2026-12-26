"""One durable execution journal per ticket. No standalone session or role dispatch."""
import logging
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
                             tool_access=meta.get("tool_access"), before_done=meta.get("before_done", []),
                             note_responses=meta.get("note_responses")))
    if meta.get("limits"):
        journal["meta"]["limits"] = dict(meta["limits"])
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
    if payload.get("llm_profile") is not None:
        msg["llm_profile"] = payload["llm_profile"]
    key = payload.get("request_id")
    if key is not None:
        if not isinstance(key, str) or not key.strip():
            return dict(ok=False, code="invalid_request_id", status=400,
                        error="Supply a nonblank request_id or omit it.")
        ack = payload.get("acknowledge") if payload.get("interrupt") else None
        for previous in rec.get("messages", []):
            if previous.get("kind") != "human" or previous.get("request_id") != key:
                continue
            if (previous["content"] == msg["content"]
                    and previous.get("llm_profile") == msg.get("llm_profile")
                    and bool(previous.get("interrupt")) == bool(payload.get("interrupt"))
                    and previous.get("requested_ack") == ack):
                return rec
            return dict(ok=False, code="message_conflict", status=409,
                        error="This request_id already identifies a different instruction in this ticket.")
        msg["request_id"] = key
        if ack is not None:
            msg["requested_ack"] = ack
    if payload.get("interrupt"):
        msg["interrupt"] = True
        rec = dict(rec, meta=dict(rec["meta"], interrupting=True))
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
    effects, issues = [], []
    for rel in ctx.api.call("store.glob", dict(module="agent/logs", pattern=pattern), caller=None)["items"]:
        try:
            effect = _candidate(ctx, rel, active)
            if effect:
                effects.append(effect)
        except Exception as exc:
            issues.append(dict(path=rel, reason=str(exc) or type(exc).__name__))
            logging.getLogger(__name__).warning("Recovery skipped %s: %s", rel, exc)
    return dict(effects=effects, resumed=[e["key"] for e in effects], issues=issues)


def _candidate(ctx, rel, active):
    snapshot = ctx.api.call("store.read", dict(module="agent/logs", path=rel), caller=None)
    rec = snapshot.get("value")
    if snapshot.get("bad") or (snapshot.get("exists") and not isinstance(rec, dict)):
        raise ValueError("Unreadable ticket journal")
    if not rec or not rec.get("id") or not rec.get("ticket") or not rec.get("project"):
        return
    meta = rec.get("meta") or {}
    sid = rec["id"]
    if not meta.get("todo_owner") or sid in active or meta.get("blocked") or path(ctx, sid) != rel:
        return
    if rec.get("status") != "queued":
        if meta.get("recovery") and meta.get("role_state") == "blocked":
            return
        if rec.get("status") != "running" and meta.get("role_state") != "working":
            return
    bound = ctx.api.call("tickets.record_path", dict(project=rec["project"], id=rec["ticket"]), caller=None)
    ticket = ctx.api.call("store.read", dict(module="agent/tickets", path=bound["path"]), caller=None).get("value")
    if not ticket or ticket.get("pm") != sid or ticket.get("status") == "closed" or ticket.get("frozen"):
        return
    with ctx.storage.claim("agent/logs", sid, inspecting=True) as available:
        if not available:
            return
    fresh = dict(rec, status="queued", meta=dict(meta, resumed=meta.get("resumed", 0) + 1))
    return dict(kind="session_recover", module="agent/logs", path=rel, expected=rec,
                        key=sid, value=fresh, id="ticket-run")



def start(ctx):
    cfg = ctx.cfg["sessions"].get("reconcile") or {}
    if not cfg.get("enabled"):
        return

    def reconcile():
        while True:
            ctx.api.call("clock.sleep", dict(seconds=cfg["interval_s"]), caller=None)
            try:
                result = ctx.demand_engine.run_callable("ticket-recover", {})
                if not result.get("ok"):
                    logging.getLogger(__name__).warning("Recovery pass failed: %s", result.get("code"))
            except Exception:
                logging.getLogger(__name__).exception("Recovery pass interrupted. The next scan remains scheduled.")

    threading.Thread(target=reconcile, daemon=True, name="ticket-recovery").start()
