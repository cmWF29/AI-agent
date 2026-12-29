"""One durable execution journal per ticket. No standalone session or role dispatch."""
import logging
import re
import threading

from hive_policy import (ticket_owner, deletion_path, project_record_path, InvalidCheckpoint, NamedRecords, can_wake, check_human_prefix, interrupt_allowed,
                         journal_bound as bound, journal_idle as idle, module_text,
                         pending_messages as pending, policy, resume_requested)


def available_profiles(ctx):
    profiles = (ctx.cfg.get("llm") or {}).get("profiles") or {}
    return ["default", *(name for name, row in profiles.items()
                         if name != "default" and (row or {}).get("model"))]


def sessions(ctx):
    return NamedRecords(ctx.cfg["logs"]["paths"]["session"])


def path(ctx, owner):
    return sessions(ctx).path(owner)


def create(ctx, ticket, request):
    owner = ticket_owner(ticket["id"])
    # pm is the durable owner key in ticket records and replay URLs.
    ticket.update(pm=owner, status="running")
    meta = ticket.get("meta") or {}
    journal = dict(id=owner, project=ticket["project"], ticket=ticket["id"],
                   kind="ticket", status="queued", created=ticket["created"],
                   updated=ticket["created"], messages=[], summary="",
                   meta=dict(todo_owner=True, request=request, llm_profile=meta.get("llm_profile", "default"),
                             tool_access=meta.get("tool_access"), before_done=meta.get("before_done", [])))
    if meta.get("limits"):
        journal["meta"]["limits"] = dict(meta["limits"])
    return dict(kind="write", module="agent/logs", path=path(ctx, owner), value=journal)


def current_header(rec):
    """A queued request starts without a checkpoint. Every later header references one."""
    meta = rec.get("meta")
    if (rec.get("kind") != "ticket" or rec.get("status") not in ("queued", "running", "idle")
            or not isinstance(meta, dict) or meta.get("todo_owner") is not True
            or {"practices", "stack", "sources"} & rec.keys()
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


def read(ctx, payload, *, ticket=None):
    """Resolve the owner once, from either a worker ID or a ticket in the console."""
    sid, tid = payload.get("id"), payload.get("ticket_id")
    result = {}
    if tid is not None:
        if sid is not None or not re.fullmatch(rf"[\w-]{{1,{policy.tickets.id_chars}}}", tid):
            raise ctx.ApiError("Invalid ticket ID.", code="invalid_ticket", status=400)
        address = ctx.api.call("tickets.record_path", dict(id=tid), caller=None).get("path")
        ticket = address and ctx.api.call("store.read", dict(module="agent/tickets", path=address),
                                          caller=None).get("value")
        if not isinstance(ticket, dict) or ticket.get("id") != tid or not ticket.get("pm"):
            raise ctx.ApiError("Ticket has no bound session.", code="missing_ticket", status=404)
        sid = ticket["pm"]
        result.update(ticket=ticket, ticket_path=address)
    if not isinstance(sid, str) or not re.fullmatch(r"[\w-]+", sid):
        raise ctx.ApiError("Invalid journal owner.", code="journal_missing", status=400)
    rel = path(ctx, sid)
    rec = ctx.api.call("store.read", dict(module="agent/logs", path=rel), caller=None).get("value")
    if not isinstance(rec, dict) or rec.get("id") != sid or not rec.get("ticket") or not rec.get("project"):
        raise ctx.ApiError("Missing ticket journal. Check the owner ID.", code="journal_missing", status=404)
    if tid is not None and not bound(ticket, rec):
        raise ctx.ApiError(module_text("agent/tickets", "ownership_changed"), code="wrong_owner", status=409)
    issues = []
    if not reusable(ctx, rec, issues, ticket=ticket, inspection=payload.get("inspection") is True):
        reason = issues[0] if issues else module_text("agent/tickets", "invalid_journal")
        raise ctx.ApiError(reason, code="invalid_journal", status=409)
    return dict(result, path=rel, value=rec)


def reusable(ctx, rec, issues=None, *, ticket=None, inspection=False):
    """An unstarted owner needs its request. A started owner also needs its exact checkpoint."""
    if not current_header(rec):
        return False
    # Recovery and retries read opaque store documents before any typed route returns.
    try:
        ctx.api.structures.validate("Journal", rec, "journal")
        if ticket is not None:
            ctx.api.structures.validate("Ticket", ticket, "ticket")
    except ctx.ApiError as exc:
        if issues is not None:
            issues.append(str(exc))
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
    consumed = rec["meta"].get("human_count", 0)
    try:
        check_human_prefix(rec["messages"], consumed, rec.get("journal", {}).get("revision", 0))
    except InvalidCheckpoint as exc:
        if issues is not None:
            issues.append(str(exc))
        return False
    if "journal" not in rec:
        return delivery is None and not consumed
    pending_turn = rec.get("in_flight", {})
    if "in_flight" in rec and (not isinstance(pending_turn, dict)
            or type(pending_turn.get("practice_id")) is not int
            or type(pending_turn.get("prepared_revision")) is not int or "pending_tool" in rec):
        return False
    check = ctx.api.call("store.checkpoint_available", dict(
        module="agent/logs", ref=rec["journal"], owner=rec["id"], ticket=rec["ticket"], project=rec["project"],
        delivery=delivery, human_count=consumed, inspection=inspection,
        waiting=pending_turn.get("practice_id"), prepared_revision=pending_turn.get("prepared_revision")
    ), caller=None)
    if issues is not None and check.get("issue"):
        issues.append(check["issue"])
    return check["available"]


def retry(rec, payload):
    """Resolve an accepted request using the same identity before dispatch and under the lock."""
    key = payload.get("request_id")
    if key is None:
        return None
    if not isinstance(key, str) or not key.strip():
        return dict(ok=False, code="invalid_request_id", status=400,
                    error="Supply a nonblank request_id or omit it.")
    ack = payload.get("acknowledge") if payload.get("interrupt") else None
    for previous in rec["messages"]:
        if previous.get("kind") != "human" or previous.get("request_id") != key:
            continue
        if (previous["content"] == payload["text"]
                and previous.get("llm_profile") == payload.get("llm_profile")
                and bool(previous.get("interrupt")) == bool(payload.get("interrupt"))
                and previous.get("requested_ack") == ack):
            return rec
        return dict(ok=False, code="message_conflict", status=409,
                    error="This request_id already identifies a different instruction in this ticket.")
    return None


def append(ctx, payload):
    rec = payload.get("rec")
    if not rec or not bound(dict(pm=payload["owner"], id=payload["ticket"], project=payload["project"]), rec):
        return dict(ok=False, code="journal_changed", error="Reload the ticket before sending.")
    if not current_header(rec):
        return dict(ok=False, code="invalid_journal", status=409,
                    error=module_text("agent/tickets", "invalid_journal"))
    previous = retry(rec, payload)
    if previous is not None:
        return previous
    msg = dict(role="user", kind="human", content=payload["text"], at=payload["now"])
    if payload.get("llm_profile") is not None:
        msg["llm_profile"] = payload["llm_profile"]
    key = payload.get("request_id")
    if key is not None:
        msg["request_id"] = key
        if payload.get("interrupt") and payload.get("acknowledge") is not None:
            msg["requested_ack"] = payload["acknowledge"]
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
        invocation = rec.get("pending_tool")
        if invocation and rec["meta"].get("recovery") and invocation == payload.get("acknowledge"):
            msg["acknowledge"] = invocation
    rec = dict(rec, messages=[*rec.get("messages", []), msg], updated=payload["now"])
    if rec.get("status") != "running" and can_wake(rec):
        rec["status"] = "queued"
    return rec


def _resume_deletions(ctx):
    """Re-enter the confirmed demand. Never replay a list of file operations."""
    issues, blocked = [], set()
    module = "agent/tickets"
    for rel in ctx.api.call("store.glob", dict(module=module, pattern="deletions/*.yaml"), caller=None)["items"]:
        address = dict(module=module, path=rel)
        try:
            plan = ctx.api.call("store.read", address, caller=None).get("value")
            if not plan:
                continue
            project, owners = plan["project"], plan["owners"]
            blocked.update(owners.values())
            if deletion_path(project) != rel or not isinstance(plan["purge"], bool):
                raise ValueError("Deletion record does not match the project.")
            current = ctx.api.call("store.read", dict(module="agent/projects",
                                   path=project_record_path(ctx.cfg, project)), caller=None)
            if not current.get("exists") and plan["purge"]:
                ctx.api.call("store.remove", dict(address, expected=plan), caller=None)
                continue
            if (current.get("value") or {}).get("created") != plan["created"]:
                raise ValueError("The selected project was replaced.")
            if plan["purge"]:
                result = ctx.demand_engine.run_callable("projects-delete",
                         dict(id=project, confirm=project, owners=owners, purge=True))
            else:
                result = ctx.demand_engine.run_callable("ticket-delete",
                         dict(project=project, ids=list(owners), owners=owners, permanent=True))
            if not result.get("ok"):
                issues.append(dict(path=rel, reason=(result.get("result") or {}).get("code") or "delete_conflict"))
        except Exception as exc:
            issues.append(dict(path=rel, reason=str(exc) or type(exc).__name__))
    return issues, blocked


def recover(ctx, payload):
    issues, blocked = _resume_deletions(ctx)
    if not ctx.cfg["sessions"]["context"]["resume_on_boot"]:
        return dict(effects=[], resumed=[], issues=issues)
    poll = ctx.ticket_polls["ticket-recover"] if payload.get("poll") else None
    active = set(ctx.runtime.active_keys()) | blocked
    if poll:
        # Filter this snapshot only. An owner can exit without writing anything.
        records = sessions(ctx)
        paths = sorted(poll.pending.difference(records.path(sid) for sid in active))
    else:
        paths = ctx.api.call("store.glob", dict(module="agent/logs", pattern=path(ctx, "*")), caller=None)["items"]
    effects = []
    for rel in paths:
        try:
            effect = _candidate(ctx, rel, active, poll)
            if effect:
                effects.append(effect)
        except Exception as exc:
            issues.append(dict(path=rel, reason=str(exc) or type(exc).__name__))
            if poll:
                poll.retry(ctx, rel)
            logging.getLogger(__name__).warning("Recovery skipped %s (%s)", rel, type(exc).__name__)
    return dict(effects=effects, resumed=[e["key"] for e in effects], issues=issues)


def _candidate(ctx, rel, active, poll):
    snapshot = ctx.api.call("store.read", dict(module="agent/logs", path=rel), caller=None)
    rec = snapshot.get("value")
    if snapshot.get("bad") or (snapshot.get("exists") and not isinstance(rec, dict)):
        raise ValueError("Unreadable ticket journal")
    if not rec or not rec.get("id") or not rec.get("ticket") or not rec.get("project"):
        if poll and snapshot.get("exists"):
            poll.settle(rel)
        return
    meta = rec.get("meta") or {}
    sid = rec["id"]
    if (not meta.get("todo_owner") or path(ctx, sid) != rel
            or rec.get("status") not in ("queued", "running") and meta.get("role_state") != "working"
            and not resume_requested(rec)):
        if poll:
            poll.settle(rel)
        return
    if sid in active:
        return
    address = ctx.api.call("tickets.record_path", dict(project=rec["project"], id=rec["ticket"]), caller=None)
    ticket = ctx.api.call("store.read", dict(module="agent/tickets", path=address["path"]), caller=None).get("value")
    if not ticket or not bound(ticket, rec):
        raise ValueError(module_text("agent/tickets", "ownership_changed"))
    if ticket.get("status") == "closed" or ticket.get("frozen"):
        # A manual journal block must be removed before the worker can wake.
        # A crash between the ticket and journal writes can leave just the
        # ticket frozen. Keep checking that binding until both agree.
        if poll and (ticket.get("status") == "closed" or not can_wake(rec)):
            poll.settle(rel)
        return
    with ctx.storage.claim("agent/logs", sid, inspecting=True) as available:
        if not available:
            return
    issues = []
    if not reusable(ctx, rec, issues, ticket=ticket):
        raise ValueError(issues[0] if issues else module_text("agent/tickets", "invalid_journal"))
    if not can_wake(rec):
        if poll:
            poll.settle(rel)
        return
    fresh = dict(rec, status="queued", meta=dict(meta, resumed=meta.get("resumed", 0) + 1))
    return dict(kind="session_recover", module="agent/logs", path=rel, expected=rec,
                        key=sid, value=fresh, id="ticket-run")



def start(ctx):
    cfg = ctx.cfg["sessions"].get("reconcile") or {}
    if not cfg.get("enabled"):
        return

    def reconcile():
        while not ctx.cluster.wait_for_stop(cfg["interval_s"]):
            if not ctx.cluster.admit():
                continue
            try:
                result = ctx.demand_engine.run_callable("ticket-recover", {})
                if not result.get("ok"):
                    logging.getLogger(__name__).warning("Recovery pass failed: %s", result.get("code"))
            except Exception:
                logging.getLogger(__name__).exception("Recovery pass interrupted. The next scan remains scheduled.")

    threading.Thread(target=reconcile, daemon=True, name="ticket-recovery").start()
