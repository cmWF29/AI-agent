"""One durable execution journal per ticket. No standalone session or role dispatch."""
import logging
import threading

from hive_policy import module_text


def available_profiles(ctx):
    profiles = (ctx.cfg.get("llm") or {}).get("profiles") or {}
    return ["default", *(name for name, row in profiles.items()
                         if name != "default" and (row or {}).get("model"))]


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
                             note_responses=meta["note_responses"]))
    if meta.get("limits"):
        journal["meta"]["limits"] = dict(meta["limits"])
    return dict(kind="write", module="agent/logs", path=path(ctx, owner), value=journal)


def current_header(rec):
    """A queued request starts without a checkpoint. Every later header references one."""
    meta = rec.get("meta")
    if (rec.get("kind") != "ticket" or rec.get("status") not in ("queued", "running", "idle")
            or not isinstance(meta, dict) or meta.get("todo_owner") is not True
            or type(meta.get("note_responses")) is not bool or {"practices", "stack", "sources"} & rec.keys()
            or not isinstance(meta.get("request"), str) or not isinstance(meta.get("llm_profile"), str)
            or not isinstance(rec.get("messages"), list)):
        return False
    if "journal" not in rec:
        return (rec["status"] == "queued" and not meta.get("serial")
                and not any(k in rec for k in ("in_flight", "pending_tool", "next_input")))
    ref = rec["journal"]
    return (meta.get("serial") is True and isinstance(ref, dict) and isinstance(ref.get("id"), str)
            and type(ref.get("revision")) is int and ref["revision"] > 0
            and type(ref.get("depth")) is int and ref["depth"] >= 0
            and (ref.get("last") is None or type(ref["last"]) is int and ref["last"] > 0))


def read(ctx, payload):
    sid = payload["id"]
    rel = path(ctx, sid)
    rec = ctx.api.call("store.read", dict(module="agent/logs", path=rel), caller=None).get("value")
    if not rec or rec.get("id") != sid or not (rec.get("meta") or {}).get("todo_owner") or not rec.get("ticket"):
        raise ctx.ApiError("Missing ticket journal. Check the owner ID.", code="journal_missing", status=404)
    if not current_header(rec):
        raise ctx.ApiError(module_text("agent/tickets", "invalid_journal"), code="invalid_journal", status=409)
    return dict(path=rel, value=rec)


def reusable(ctx, rec):
    """An unstarted owner needs its request. A started owner also needs its exact checkpoint."""
    if not current_header(rec):
        return False
    delivery = None
    for index, message in enumerate(rec["messages"]):
        if not isinstance(message, dict):
            return False
        if message.get("kind") == "delivery":
            if type(message.get("delivery_ref")) is not int or message["delivery_ref"] != index:
                return False
            delivery = index
        elif message.get("kind") != "human" or not isinstance(message.get("content"), str):
            return False
    if "journal" not in rec:
        return delivery is None
    return ctx.api.call("store.checkpoint_available", dict(module="agent/logs", ref=rec["journal"], owner=rec["id"],
                        ticket=rec["ticket"], project=rec["project"], delivery=delivery), caller=None)["available"]


def idle(rec, project):
    """Match the completed owner and the inbound cursor at the point of append."""
    meta = rec.get("meta") or {}
    return (rec.get("project") == project and rec.get("kind") == "ticket" and rec.get("status") == "idle"
            and meta.get("todo_owner") is True and meta.get("role_state") == "completed"
            and not any(rec.get(key) for key in ("stack", "in_flight", "pending_tool", "next_input"))
            and not any(meta.get(key) for key in ("blocked", "recovery", "ticket_closed", "interrupting", "exceeded"))
            and meta.get("human_count", 0) == sum(1 for message in rec["messages"]
                                                  if message.get("kind") == "human"
                                                  and message.get("content")))


def append(ctx, payload):
    rec = payload.get("rec")
    if not rec or rec.get("id") != payload["owner"] or rec.get("ticket") != payload["ticket"]:
        return dict(ok=False, code="journal_changed", error="Reload the ticket before sending.")
    if not current_header(rec):
        return dict(ok=False, code="invalid_journal", status=409,
                    error=module_text("agent/tickets", "invalid_journal"))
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
    if payload.get("idle_project") is not None and not idle(rec, payload["idle_project"]):
        return dict(ok=False, code="schedule_busy", status=409,
                    error=module_text("agent/tickets", "schedule_busy"))
    profile = msg.get("llm_profile", rec["meta"]["llm_profile"])
    if profile not in payload["available_profiles"]:
        return dict(ok=False, code="invalid_llm_profile", status=400,
                    error=module_text("agent/tickets", "select_profile"))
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
    if not current_header(rec):
        raise ValueError(module_text("agent/tickets", "invalid_journal"))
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
