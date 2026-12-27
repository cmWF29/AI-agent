"""Open a committed session or its selected waiting_model revision before any action."""
from hive_policy import check_human_prefix, check_inbox, check_ticket_snapshot, checkpoint_error

from . import _completion, _frames, _journal


def _selected(ctx, head, number):
    ref = head.get("journal")
    if not ref:
        raise ValueError("This ticket has no committed decision.")
    log = ctx.storage.journal("agent/logs", ref)
    response = log.first_revision("practice", number)
    if not response:
        raise ValueError("Select a decision with a recorded provider exchange.")
    first = ctx.storage.journal("agent/logs", dict(id=log.uid, revision=response))
    answer = first.read("practice", number)[str(number)]
    revision = answer.get("prepared_revision")
    if answer.get("practice_id") != number or type(revision) is not int or not 0 < revision < response:
        raise checkpoint_error("decision_mismatch", response)
    log = ctx.storage.journal("agent/logs", dict(id=log.uid, revision=revision))
    decision = _journal.prepared(log, answer)
    check = ctx.api.call("store.checkpoint_available", dict(
        module="agent/logs", ref=decision["journal"], owner=head["id"], ticket=head["ticket"],
        project=head["project"], human_count=decision["meta"].get("human_count", 0),
        waiting=number, prepared_revision=revision), caller=None)
    if not check["available"]:
        raise ValueError(check.get("issue") or str(checkpoint_error("checkpoint_mismatch", revision)))
    # Only immutable identity and the first response's wire reference cross the boundary.
    saved = {key: head[key] for key in ("id", "project", "ticket", "kind")}
    saved.update(journal=decision["journal"], meta=decision["meta"], messages=[], todos=[],
                 in_flight=decision["turn"])
    return saved, answer


def _conversation(rec, selected):
    log = rec.log
    inbox, deliveries = log.read("inbox"), log.read("delivery")
    cursor, request = inbox.pop("cursor", None), inbox.pop("request", None)
    check_inbox(cursor, request, log.revision)
    rows = {**inbox, **deliveries}
    if (inbox.keys() & deliveries.keys() or len(rows) != cursor["count"]
            or any(str(i) not in rows for i in range(len(rows)))):
        raise checkpoint_error("inbox_mismatch", log.revision)
    messages = [rows[str(i)] for i in range(len(rows))]
    if any(not isinstance(msg, dict) or msg.get("kind") != ("human" if str(i) in inbox else "delivery")
           or not isinstance(msg.get("content"), str) for i, msg in enumerate(messages)):
        raise checkpoint_error("inbox_mismatch", log.revision)
    consumed = rec["meta"].get("human_count", 0)
    if consumed != cursor["human_count"]:
        raise checkpoint_error("human_mismatch", log.revision)
    if cursor["queued"] != check_human_prefix(messages, consumed, log.revision):
        raise checkpoint_error("inbox_mismatch", log.revision)
    if selected:
        rec["messages"] = messages
        rec["meta"]["request"] = request
    else:
        # Input accepted after publication is still queued on the current header.
        prefix = [dict(kind="delivery", practice=msg["practice"], delivery_ref=i)
                  if str(i) in deliveries else msg for i, msg in enumerate(messages)]
        check_human_prefix(rec["messages"][len(prefix):], 0, log.revision)
        if (rec["messages"][:len(prefix)] != prefix or rec["meta"]["request"] != request
                or any(msg["kind"] != "human" for msg in rec["messages"][len(prefix):])):
            raise checkpoint_error("inbox_mismatch", log.revision)


def _ticket(ctx, rec):
    saved = rec.log.read("ticket")
    state = saved.get("state")
    check_ticket_snapshot(rec, state, rec.log.revision)
    if len(saved) != state["count"] + 1 or any(str(i) not in saved for i in range(state["count"])):
        raise checkpoint_error("ticket_snapshot_mismatch", rec.log.revision)
    row = dict(state["record"], history=[saved[str(i)] for i in range(state["count"])])
    ctx.api.structures.validate("Ticket", row, "checkpoint.ticket")
    if row["meta"]["note_responses"] != rec["meta"]["note_responses"]:
        raise checkpoint_error("ticket_snapshot_mismatch", rec.log.revision)
    return row


def _waiting(ctx, rec, ref, frame):
    active = rec.get("in_flight")
    if not active:
        if frame and frame["state"] == "waiting_model":
            raise checkpoint_error("decision_mismatch", rec.log.revision)
        return
    state = _journal.prepared(rec.log, active)
    ctx.api.structures.validate("PreparedDecision", state, "checkpoint.decision")
    number = active["practice_id"]
    origin = active.get("input_map", {}).get("state")
    if (state["journal"] != ref or state["turn"] != active or not frame
            or not _frames.pending_request(frame, number) or rec.get("pending_tool")
            or not active.get("input_ref") or not isinstance(origin, dict)
            or not frame.get("todo_id") or active.get("todo") != _frames.todo_identity(frame)
            or active.get("destination") != frame.get("destination") or active.get("caller") != frame.get("caller")
            or active.get("previous_in_frame") != frame.get("previous")
            or origin.get("caller") != frame.get("caller") or origin.get("previous") != frame.get("previous")
            or origin.get("event") != frame.get("prepared_by")
            or f"input/{number}" not in rec["sources"]
            or any(state["meta"].get(key) != rec["meta"].get(key) for key in
                   ("practice_seq", "request_number", "note_responses", "llm_profile", "before_done", "tool_access"))):
        raise checkpoint_error("decision_mismatch", rec.log.revision)
    return state["preparation"]


def open_session(ctx, head, number=None):
    """Only the storage view changes. Validate the same state before exposing any effects."""
    selected = number is not None
    head, answer = _selected(ctx, head, number) if selected else (head, None)
    rec = _journal.Session(ctx, head)
    if ref := head.get("journal"):
        _conversation(rec, selected)
        rec.ticket = _ticket(ctx, rec)
        stack = rec["stack"].load_active()
        for i, frame in enumerate(stack):
            ctx.api.structures.validate("Frame", frame, f"checkpoint.frame[{i}]")
        _frames.validate_stack(stack, rec.get("pending_tool"), rec.log.revision)
        rec.preparation = _waiting(ctx, rec, ref, stack[-1] if stack else None)
        if selected:
            # Detach before activating private storage. Local Memory and Archive may
            # read this prefix but cannot address any later version of the live log.
            rec["practices"] = list(rec["practices"])
            if [t["practice_id"] for t in rec["practices"]] != list(range(1, number)):
                raise ValueError("The checkpoint has no continuous practice prefix.")
            rec["stack"] = stack
    _completion.restore(rec)
    return rec, answer
