"""One durable, opt-in message schedule per ticket. Poll only the schedule directory."""
from contextlib import contextmanager
import math
import re

from hive_policy import module_text, policy, project_record_path

from . import _journal

PATTERN = "schedules/*.yaml"


def _call(ctx, route, **args):
    return ctx.api.call(route, args, caller=None)


def _error(code, text, status=409):
    return dict(ok=False, code=code, status=status, error=text)


def _changed():
    return _error("schedule_changed", module_text("agent/tickets", "schedule_changed"))


def _address(tid):
    return dict(module="agent/tickets", path=f"schedules/{tid}.yaml")


def _ticket(ctx, tid):
    if not re.fullmatch(rf"[\w.-]{{1,{policy.tickets.id_chars}}}", tid) or tid in (".", ".."):
        return None
    path = _call(ctx, "tickets.record_path", id=tid).get("path")
    if not path:
        return None
    rec = _call(ctx, "store.read", module="agent/tickets", path=path).get("value")
    if rec and rec.get("id") == tid and rec.get("project") and rec.get("pm"):
        return rec


def _active(ctx, project):
    path = project_record_path(ctx.cfg, project)
    rec = _call(ctx, "store.read", module="agent/projects", path=path).get("value") or {}
    return rec.get("id") == project and not rec.get("archived")


def _owner(ctx, ticket):
    sid = ticket["pm"]
    rec = _call(ctx, "store.read", module="agent/logs", path=_journal.path(ctx, sid)).get("value") or {}
    if ((rec.get("id"), rec.get("ticket"), rec.get("project")) == (sid, ticket["id"], ticket["project"])
            and rec.get("kind") == "ticket" and (rec.get("meta") or {}).get("todo_owner") is True):
        return rec


def _bound(row, ticket):
    return (row.get("id"), row.get("project"), row.get("owner"), row.get("created")) == (
        ticket["id"], ticket["project"], ticket["pm"], ticket.get("created"))


def clear(ctx, ticket):
    """A delayed cleanup must never erase another binding or a replacement version."""
    address = _address(ticket["id"])
    row = _call(ctx, "store.read", **address).get("value")
    if isinstance(row, dict) and _bound(row, ticket):
        _call(ctx, "store.remove", **address, expected=row)


@contextmanager
def _lock(ctx, project, tid, *, delivering=False):
    # Project deletion and archival take this same outer claim. The ticket
    # claim excludes pausing and closing through the nested message commit.
    key = _call(ctx, "store.id", value=project)["id"]
    # Identify delivery to the writer so manual input can still win the
    # journal race. Administrative and competing delivery claims stay exclusive.
    queue = dict(group="ticket-due") if delivering else None
    with ctx.storage.claim("agent/projects", key, queue=queue) as acquired:
        if not acquired:
            yield False
            return
        with ctx.storage.claim("agent/tickets", tid) as available:
            yield available


def _view(ctx, ticket, row):
    if not row:
        return dict(id=ticket["id"], revision="new-" + ticket["id"], enabled=False)
    view = {k: row[k] for k in ("id", "revision", "text", "llm_profile", "interval_seconds", "error") if k in row}
    view["enabled"] = "due" in row
    for field in ("due", "last"):
        if field in row:
            view[field + "_at"] = ctx.clock.iso(row[field])
    return view


def _token(ctx):
    return _call(ctx, "codec.nonce")["token"]


def _profile(ctx, name):
    return name in _journal.available_profiles(ctx) and (name != "default" or bool(ctx.cfg["llm"].get("model")))


def manage(ctx, payload):
    tid, action = payload["id"], payload["action"]
    if action not in ("get", "save", "cancel"):
        return _error("schedule_action", module_text("agent/tickets", "schedule_action"), status=400)
    ticket = _ticket(ctx, tid)
    if not ticket:
        return _error("not_found", module_text("agent/tickets", "schedule_missing"), status=404)
    if action == "get":
        # Ordinary reads need no claim. Recheck a lost progress write under
        # the same claims as delivery before repairing the schedule.
        snapshot = _manage(ctx, ticket, payload, locked=False)
        if snapshot is not None:
            return snapshot
    with _lock(ctx, ticket["project"], tid) as available:
        if not available:
            return _changed()
        fresh = _ticket(ctx, tid)
        if not fresh or any(fresh.get(k) != ticket.get(k) for k in ("project", "pm", "created")):
            return _changed()
        return _manage(ctx, fresh, payload, locked=True)


def _manage(ctx, ticket, payload, *, locked):
    tid, action = ticket["id"], payload["action"]
    if ticket.get("status") == "closed":
        return (_view(ctx, ticket, None) if action == "get"
                else _error("ticket_closed", module_text("agent/tickets", "ticket_closed")))
    address = _address(tid)
    stored = _call(ctx, "store.read", **address)
    old = stored.get("value")
    if stored.get("bad") or (stored.get("exists") and (not isinstance(old, dict) or not _bound(old, ticket))):
        return _error("schedule_invalid", module_text("agent/tickets", "schedule_invalid"))
    pending = old and "due" in old
    journal = _owner(ctx, ticket) if pending or action == "save" else None
    if pending:
        if not journal:
            return _error("journal_owner", module_text("agent/tickets", "ownership_changed"))
        previous = _accepted(journal, old)
        if previous:
            at, error = previous
            if error:
                return error
            if not locked:
                return None
            old = _progress(ctx, old, at, None, at)
            if not old:
                return _changed()
    current = _view(ctx, ticket, old)
    if action == "get":
        return current
    if payload.get("revision") != current["revision"]:
        return _changed()
    row = dict(id=tid, project=ticket["project"], owner=ticket["pm"], created=ticket["created"], revision=_token(ctx))
    if action == "save":
        if not _active(ctx, ticket["project"]):
            return _error("project_read_only", module_text("agent/tickets", "inactive_project"))
        if not journal:
            return _error("journal_owner", module_text("agent/tickets", "ownership_changed"))
        delay, interval = payload.get("after_seconds"), payload.get("interval_seconds")
        if (not (payload.get("text") or "").strip() or not delay or delay < 0
                or interval is not None and interval <= 0):
            return _error("invalid_schedule", module_text("agent/tickets", "invalid_schedule"), status=400)
        if not _profile(ctx, payload.get("llm_profile")):
            return _error("invalid_llm_profile", module_text("agent/tickets", "select_profile"), status=400)
        try:
            due = _call(ctx, "clock.now")["ts"] + delay
            ctx.clock.iso(due + interval if interval is not None else due)
        except (ValueError, OverflowError, OSError):
            return _error("invalid_schedule", module_text("agent/tickets", "invalid_schedule"), status=400)
        row.update(text=payload["text"], llm_profile=payload["llm_profile"], due=due, request_id=_token(ctx))
        if interval is not None:
            row["interval_seconds"] = interval
    if not _call(ctx, "store.cas", **address, expected=old, value=row).get("ok"):
        return _changed()
    return _view(ctx, ticket, row)


def _accepted(journal, row):
    """Check the committed message, including when it has already been consumed."""
    for msg in reversed(journal["messages"]):
        if msg.get("kind") == "human" and msg.get("request_id") == row["request_id"]:
            if (msg.get("content") != row["text"] or msg.get("llm_profile") != row["llm_profile"]
                    or msg.get("interrupt")):
                return None, _error("schedule_invalid", module_text("agent/tickets", "schedule_invalid"))
            return msg["at"], None


def _deliver(ctx, ticket, row):
    journal = _owner(ctx, ticket)
    if not journal:
        return None, _error("ownership_changed", module_text("agent/tickets", "ownership_changed"))
    previous = _accepted(journal, row)
    if previous:
        return previous
    if ticket.get("frozen"):
        return None, _error("frozen", module_text("agent/tickets", "frozen"))
    if not _active(ctx, row["project"]):
        return None, _error("project_archived", module_text("agent/tickets", "project_archived"))
    if not _journal.idle(journal, row["project"]) or row["owner"] in ctx.runtime.active_keys() or not ctx.cluster.admit():
        return None, _error("schedule_busy", module_text("agent/tickets", "schedule_busy"))
    if not _profile(ctx, row["llm_profile"]):
        return None, _error("invalid_llm_profile", module_text("agent/tickets", "select_profile"))
    reply = ctx.demand_engine.run_callable("ticket-message", dict(
        id=row["id"], text=row["text"], llm_profile=row["llm_profile"],
        request_id=row["request_id"], idle_project=row["project"]))
    for receipt in (reply.get("result") or {}).get("applied", ()):
        if receipt.get("written") and receipt.get("value"):
            accepted = _accepted(receipt["value"], row)
            if accepted and reply.get("ok"):
                return accepted
    return None, _error("schedule_failed", module_text("agent/tickets", "schedule_failed"))


def _progress(ctx, row, at, error, checked_at):
    """Persist one occurrence result without changing a repeating plan's revision."""
    fresh = dict(row)
    if error:
        fresh["error"] = error["error"]
    else:
        fresh.pop("error", None)
        fresh.update(last=at)
        interval = row.get("interval_seconds")
        if interval:
            elapsed = max(checked_at, at, _call(ctx, "clock.now")["ts"]) - row["due"]
            fresh.update(due=row["due"] + (elapsed // interval + 1) * interval, request_id=_token(ctx))
        else:
            fresh.pop("due")
            fresh.pop("request_id")
            fresh.update(revision=_token(ctx))
    if fresh == row or _call(ctx, "store.cas", **_address(row["id"]), expected=row, value=fresh).get("ok"):
        return fresh


def _check(ctx, path, project, tid, poll):
    with _lock(ctx, project, tid, delivering=True) as available:
        if not available or not ctx.cluster.admit():
            if poll:
                poll.retry(ctx, path)
            return
        address = _address(tid)
        if path != address["path"]:
            return "schedule_invalid"
        row = _call(ctx, "store.read", **address).get("value")
        now = _call(ctx, "clock.now")["ts"]
        if not row or "due" not in row or row["due"] > now:
            if poll:
                poll.settle(path, (row or {}).get("due"))
            return
        ticket = _ticket(ctx, tid)
        if not ticket or project != row["project"] or not _bound(row, ticket):
            return "ownership_changed"
        if ticket["status"] == "closed":
            clear(ctx, ticket)
            if poll:
                poll.settle(path)
            return
        at, error = _deliver(ctx, ticket, row)
        fresh = _progress(ctx, row, at, error, now)
        if not fresh:
            return "schedule_changed"
        if poll and error and fresh != row:
            # Recording an error changes the file identity. Do not treat our
            # own commit as an operator edit that cancels the retry delay.
            poll.observe_write(ctx, path)
        if poll and not error:
            poll.settle(path, fresh.get("due"))
        return error["code"] if error else "accepted"


def due(ctx, payload):
    accepted, issues = [], []
    result = dict(accepted=accepted, issues=issues)
    if not ctx.cluster.admit():
        return result
    poll = ctx.ticket_polls["ticket-due"] if payload.get("poll") else None
    paths = sorted(poll.pending) if poll else _call(ctx, "store.glob", module="agent/tickets", pattern=PATTERN)["items"]
    if not paths:
        return result
    heads = _call(ctx, "store.read_heads", module="agent/tickets", requests=[dict(path=p) for p in paths],
                  fields=["id", "project", "due"])["items"]
    now = _call(ctx, "clock.now")["ts"]
    for path, head in zip(paths, heads, strict=True):
        try:
            fields = head["fields"]
            due_at = fields.get("due")
            if (not fields.get("id") or not fields.get("project") or head.get("invalid")
                    or "due" in fields and (type(due_at) not in (int, float) or not math.isfinite(due_at))):
                state = "schedule_invalid"
            elif "due" not in fields or fields["due"] > now:
                if poll:
                    poll.settle(path, fields.get("due"))
                continue
            else:
                state = _check(ctx, path, fields["project"], fields["id"], poll)
            if state == "accepted":
                accepted.append(fields["id"])
            elif state:
                issues.append(dict(path=path, reason=state))
                if poll:
                    poll.retry(ctx, path)
        except Exception:
            # Storage and transport exceptions may contain the original submission.
            issues.append(dict(path=path, reason="schedule_failed"))
            if poll:
                poll.retry(ctx, path)
    return result
