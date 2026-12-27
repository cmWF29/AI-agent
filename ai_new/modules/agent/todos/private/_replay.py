"""Read one bound ticket's timeline or a practice from its saved archives."""

from hive_policy import policy
import re

from . import _context as window
from . import _tool_labels, _journal, _contract


def _record(ctx, module, path):
    return window.call(ctx, "store.read", module=module, path=path).get("value") or {}


def tool_sources(turn):
    sources = turn.get("tool_sources")
    tools = {}
    for name in turn.get("offered", ()):
        reasons = sources.get(name) if isinstance(sources, dict) else None
        tools[name] = reasons if isinstance(reasons, list) and all(isinstance(r, dict) for r in reasons) else []
    return tools


def _origins(rec, detail, turn):
    mapping = turn.get("input_map")
    if not mapping:
        return {}
    number = turn["practice_id"]
    turns = rec.get("practices", [])
    records = {number: turn}
    if not isinstance(turns, _journal.Practices):
        records.update((t["practice_id"], t) for t in turns if t.get("practice_id", 0) < number)

    def record(key):
        if key not in records and type(key) is int and key < number and isinstance(turns, _journal.Practices):
            records[key] = turns.get(key, {})
        return records.get(key, {})

    first = mapping["first"]
    entry = record(first)
    history = [dict(number=h["number"], origin=h["origins"][i] if h.get("origins") else None)
               for h in mapping.get("history", []) for i in range(h["count"])]
    origins = []
    user = 2 if mapping.get("system_split") else 1
    for i, message in enumerate((detail.get("input") or {}).get("messages", [])):
        if i <= user:
            origins.append(dict(number=first if i == user else number))
            continue
        ref = history[i-user-1] if i-user-1 < len(history) else {}
        pieces = mapping.get("message_parts", {}).get(f"messages.{i}.{message['role']}")
        if pieces:
            result = next((p for p in pieces if p["kind"] == "result"), None)
            reply = next((p for p in pieces if p["kind"] == "done"), None)
            origins.append(dict(**ref, operation=message.get("tool_name"),
                                returned=reply.get("number") if reply else None,
                                outcome_unknown=bool(result and result.get("outcome_unknown")),
                                error=bool(result and not result.get("ok") and not result.get("outcome_unknown"))))
            continue
        item = record(ref.get("number"))
        dispatch = item.get("dispatch") or {}
        origins.append(dict(**ref, operation=item.get("operation"),
                            returned=dispatch.get("returned"), error=bool(item.get("error"))))
    note_at = number if turn.get("note_matches") else None
    return dict(parts=mapping.get("parts"), system_ends=mapping.get("system_ends"),
                system_order=mapping.get("system_order"), system_split=mapping.get("system_split"), messages=origins, tools=tool_sources(turn),
                modules=mapping.get("modules", {}), state=mapping.get("state"), first=first, entry=entry.get("entry_origin"),
                caller=entry.get("caller"), task=entry.get("task"), evidence_start=entry.get("evidence_start"),
                shortened=mapping.get("short_input"), checklist_read=mapping.get("checklist_read"),
                note_at=note_at)


def wires(ctx, turn, sid, issues):
    result = []
    path = turn.get("wire_path")
    if path:
        if path != f"wire/{sid}/practice-{turn['practice_id']}.jsonl":
            issues.append("The wire reference does not belong to this practice.")
        else:
            raw = window.call(ctx, "store.read_text", module="agent/logs", path=path)
            for line in (raw.get("value") or "").splitlines():
                try:
                    wire = ctx.codec.loads(line)["wire"]
                    result.append({k: wire[k] for k in (
                        "model", "request", "response", "status", "stream", "budget", "timing_ms", "inference", "local_tool_call_ids"
                    ) if k in wire})
                except (ValueError, TypeError, KeyError):
                    issues.append("Unreadable wire record.")
    return result


def _archive(ctx, turn, rec, *, input_only=False, pair=False):
    sid = rec["id"]
    detail = {k: turn[k] for k in (
        "practice_id", "input_kind", "page_from", "status", "previous_in_frame", "caller", "task", "operation",
        "error", "dispatch", "return_to", "delivery", "usage", "window", "timings_ms", "retrieval_ms",
        "file_count", "file_error", "note_matches", "note_omitted", "notes_outside_window", "count_probes",
        "note_response_indices", "note_questions", "note_responses",
        "guidance_omitted", "retrieval", "messages", "offered", "reused_contracts", "with_results",
        "note_error", "provider_error", "decision_mode", "repeated_suffix", "retry_after_repetition",
        "note_lookup", "memory_lookup", "tool_lookup", "operation_names", "inserted_note", "tool_sources", "matched_documents", "paged", "action",
        "transitions", "copied_receipt", "destination", "closure_transitions", "observations", "format_changes", "format_repairs", "dependencies", "todo"
    ) if k in turn}
    issues = []
    if turn.get("input_ref"):
        try:
            detail["input"] = ctx.codec.loads(window.resolve(ctx, turn["input_ref"]))
        except (ValueError, KeyError, RuntimeError) as exc:
            issues.append(str(exc))
    number = turn["practice_id"]
    search = (turn.get("retrieval") or {}).get("search")
    if search and not input_only and not pair:
        try:
            detail["input_search"] = _tool_labels.inspect_search(ctx, rec, search)
        except (KeyError, ValueError) as exc:
            issues.append(str(exc))
    if not input_only and not pair:
        for invocation, ref in turn.get("execution_records", {}).items():
            try:
                detail.setdefault("execution_records", {})[invocation] = ctx.codec.loads(window.resolve(ctx, ref))
            except (KeyError, ValueError, RuntimeError) as exc:
                issues.append(str(exc))
        searches = [r["search"] for r in turn.get("observations", {}).values() if "search" in r]
        for search_id in searches:
            try:
                saved = _tool_labels.inspect_search(ctx, rec, search_id)
                detail.setdefault("searches", []).append(saved)
                detail.setdefault("search", saved)
            except (KeyError, ValueError) as exc:
                issues.append(str(exc))
    detail["wire"] = wires(ctx, turn, sid, issues)
    if not detail.get("wire") and turn.get("status") != "doing":
        issues.append("No archived provider exchange for this practice.")
    detail["issues"] = issues
    if not input_only:
        detail["origins"] = _origins(rec, detail, turn)
    if pair:
        if delivery := detail.get("delivery"):
            output = next((m["content"] for m in rec["messages"] if m.get("practice") == number
                           and m.get("kind") == "delivery" and m.get("invocation") == delivery["invocation"]), None)
            if output is None:
                issues.append("The delivery has no matching recorded invocation.")
            else:
                detail["delivery"] = dict(delivery, output=output)
        raw_input = detail.get("input") or {}
        kept = {k: raw_input[k] for k in ("messages", "tools", "response_format") if k in raw_input}
        kept["messages"] = raw_input.get("messages", [])
        detail["input"] = kept
        for receipt in detail.get("observations", {}).values():
            if receipt.get("ref"):
                try:
                    receipt["output"] = window.resolve(ctx, receipt["ref"])
                except (KeyError, ValueError, RuntimeError) as exc:
                    issues.append(str(exc))
        return detail
    if input_only:
        for key in ("messages", "note_responses", "delivery", "operation", "error", "dispatch", "return_to", "usage"):
            detail.pop(key, None)
        detail["wire"] = [dict(request=w.get("request")) for w in detail.get("wire", [])]
        if any(w["request"] for w in detail["wire"]):
            detail.pop("input", None)
    return detail


def bound_session(ctx, payload):
    tid = payload.get("id")
    number = payload.get("number")
    if not isinstance(tid, str) or not re.fullmatch(rf"[\w-]{{1,{policy.tickets.id_chars}}}", tid):
        raise ctx.ApiError("Invalid ticket ID.", code="invalid_ticket", status=400)
    if number is not None and (type(number) is not int or number < 1):
        raise ctx.ApiError("Expected a positive practice number.", code="invalid_number", status=400)
    path = window.call(ctx, "tickets.record_path", id=tid)["path"]
    ticket = _record(ctx, "agent/tickets", path)
    sid = ticket.get("pm")
    if ticket.get("id") != tid or not isinstance(sid, str) or not re.fullmatch(r"[\w-]+", sid):
        raise ctx.ApiError("Ticket has no bound session.", code="missing_ticket", status=404)
    path = window.call(ctx, "config.get", key="logs.paths")["value"]["session"].format(id=sid)
    rec = _record(ctx, "agent/logs", path)
    if rec.get("id") != sid or rec.get("ticket") != tid or rec.get("project") != ticket.get("project"):
        raise ctx.ApiError("Ticket session binding mismatch.", code="wrong_owner", status=409)
    meta = rec.get("meta") or {}
    if (rec.keys() & {"stack", "sources", "practices"} or type(meta.get("note_responses")) is not bool
            or rec.get("kind") != "ticket" or meta.get("todo_owner") is not True
            or not isinstance(meta.get("llm_profile"), str)
            or (not rec.get("journal") and (meta.get("serial") or rec.get("status") != "queued"))):
        raise ctx.ApiError("The ticket needs a valid journal header and checkpoint.",
                           code="invalid_journal", status=409)
    return ticket, rec


class Deliveries:
    """Project recorded messages in one serial stack. Never rescan today's workspace."""
    def __init__(self, turns):
        self.spans = {}
        self.rejections = []
        last = None
        for turn in turns:
            number = turn["practice_id"]
            if last is None or number != last + 1 or turn.get("input_kind") in ("user", "reflection"):
                active = {}
            last = number
            previous = turn.get("previous_in_frame")
            if previous:
                span = active.get(previous)
            elif turn.get("input_kind") in ("user", "child", "reflection"):
                span = number, turn.get("caller"), len(self.rejections)
            else:
                span = None
            if span:
                if turn.get("status") == "rejected":
                    self.rejections.append(number)
                if turn.get("delivered") or turn.get("delivery"):
                    self.spans[number] = (*span, len(self.rejections))
                else:
                    active[number] = span

    def evidence(self, entry):
        number = entry.get("practice")
        operations = entry.get("operations")
        if number not in self.spans or not isinstance(operations, list):
            return None
        start, caller, first, end = self.spans[number]
        events = []
        seen = set()
        for operation in operations:
            invocation = operation.get("id")
            if not invocation or not operation.get("name"):
                return None
            if invocation in seen:
                continue
            seen.add(invocation)
            owner, sep, _ = invocation.partition("/")
            if not sep or not owner.isdecimal():
                return None
            practice = int(owner)
            # A child can be assigned a tool before its first model decision.
            if practice != caller and not start <= practice <= number:
                return None
            # The call may have been issued before several children, but its
            # receipt was collected only after they returned. Older records have
            # only the issuing round and the relative order of tool receipts.
            collected = operation.get("collected_after") or practice
            while first < end and self.rejections[first] < collected:
                events.append(dict(practice=self.rejections[first], state="rejected"))
                first += 1
            status = _contract.outcome(operation)
            state = "unconfirmed" if status is None else "succeeded" if status else "failed"
            event = dict(practice=practice, state=state, invocation=invocation, name=operation["name"])
            if status is True:
                event.update({key: operation[key] for key in ("publication", "attributes") if operation.get(key)})
            events.append(event)
        events.extend(dict(practice=n, state="rejected") for n in self.rejections[first:end])
        record = dict(events=events, succeeded=0, failed=0, unconfirmed=0, rejected=0)
        for event in events:
            record[event["state"]] += 1
        if "workspace" in entry:
            record["workspace"] = entry["workspace"]
        return record

    def message(self, entry, *, private=False):
        message = {k: entry[k] for k in ("kind", "content", "files", "practice", "invocation",
                                         "interrupt", "root_round", "superseded") if k in entry}
        if entry["kind"] == "delivery":
            if not private and entry.get("attachments"):
                message["attachments"] = entry["attachments"]
            if evidence := self.evidence(entry):
                message["evidence"] = evidence
                if isinstance(entry.get("files"), list):
                    message["published_count"] = len(set(entry["files"]))
        return message


def replay(ctx, payload):
    ticket, rec = bound_session(ctx, payload)
    sid = rec["id"]
    tid, number = payload["id"], payload.get("number")
    meta = rec.get("meta") or {}
    ref = rec.get("journal")
    if ref:
        log = ctx.storage.journal("agent/logs", ref)
        if number is not None:
            rec["practices"] = _journal.Practices(log, ref)
            if payload.get("pair") is True:
                rec["messages"] = [log.read("delivery", m["delivery_ref"])[str(m["delivery_ref"])]
                                   if m.get("practice") == number and "delivery_ref" in m else m
                                   for m in rec.get("messages", [])]
            else:
                rec["sources"] = log.read("source")
            turns = [rec["practices"].get(number)]
            if not payload.get("pair"):
                turns.append(rec["practices"].get(number + 1))
            turns = [t for t in turns if t]
        else:
            rec["messages"] = log.expand(rec.get("messages", []), "delivery", "delivery_ref")
            saved = log.read("timeline")
            turns = [saved[k] for k in sorted(saved, key=int)]
            if ref["depth"]:
                key = ref["depth"] - 1
                rec["stack"] = [log.read("frame", key)[str(key)]]
    else:
        turns = []
    if rec.get("in_flight"):
        turns.append(rec["in_flight"])
    if number is not None:
        index = next((i for i, t in enumerate(turns) if t.get("practice_id") == number), None)
        if index is None:
            raise ctx.ApiError("Practice is unavailable.", code="no_practice", status=404)
        if payload.get("pair") is True:
            return dict(detail=_archive(ctx, turns[index], rec, pair=True))
        detail = _archive(ctx, turns[index], rec)
        if index + 1 < len(turns):
            detail["following"] = _archive(ctx, turns[index + 1], rec, input_only=True)
        return dict(detail=detail)
    depths = {}
    timeline = []
    for t in turns:
        n = t["practice_id"]
        caller = t.get("caller")
        depth = depths.get(caller, -1) + 1
        depths[n] = depth
        timeline.append(dict(number=n, kind=t["input_kind"], status=t["status"], depth=depth,
                             todo=t.get("todo"),
                             started_at=ctx.clock.iso_value(t["started_at"]) if t.get("started_at") is not None else None,
                             responded_at=ctx.clock.iso_value(t["responded_at"]) if t.get("responded_at") is not None else None,
                             main_status=t.get("main_status"), recall_events=t.get("recall_events"),
                             dependencies=t.get("dependencies"), previous=t.get("previous_in_frame"), executed=t.get("executed"), usage=t.get("usage"), timings_ms=t.get("timings_ms"), retrieval_ms=t.get("retrieval_ms"),
                             inference=t.get("inference"), failures=t.get("failures"), unconfirmed=t.get("unconfirmed"),
                             slots=t.get("slots"), collected=t.get("collected"),
                             delivered=t.get("delivered"), caller=caller, operation=t.get("operation"),
                             returned=t.get("returned")))
    deliveries = Deliveries(turns)
    messages = [deliveries.message(entry) for entry in rec.get("messages", [])
                if entry.get("kind") in ("human", "delivery")]
    inbound = [m for m in messages if m["kind"] != "delivery" and m.get("content")]
    queue = inbound[meta.get("human_count", 0):]
    stack = [{k: frame.get(k) for k in ("state", "caller", "destination", "waiting", "events")}
             for frame in rec.get("stack", [])]
    profile = meta["llm_profile"]
    cfg = window.profile_config(ctx, profile) or {}
    pausing = False
    if ticket.get("frozen"):
        with ctx.storage.claim("agent/logs", sid, inspecting=True) as available:
            pausing = not available
    checkpoint = dict(revision=(ref or {}).get("revision"), depth=(ref or {}).get("depth", len(stack)),
                      resumed=meta.get("resumed", 0), phase=stack[-1].get("state") if stack else None,
                      waiting=rec.get("pending_tool") or (stack[-1].get("waiting") if stack else None),
                      runner=ctx.runtime.worker_state(sid), in_flight=(rec.get("in_flight") or {}).get("practice_id"))
    return dict(id=tid, title=ticket.get("title"), project=ticket.get("project"), stack=stack, checkpoint=checkpoint,
                queued=len(queue), interrupting=any(m.get("interrupt") for m in queue),
                uncertain=rec.get("pending_tool") if meta.get("recovery") else None,
                limits=meta.get("limits"), consumed=meta.get("consumed"), lifetime=meta.get("lifetime"),
                exceeded=meta.get("exceeded"), pause_reason=(ticket.get("frozen") or {}).get("reason"),
                pausing=pausing, workspace_note=ticket.get("workspace_note"), edit_version=ticket.get("edit_version", 0),
                profile=profile, model=cfg.get("model"), capacity=cfg.get("context_length"), goal=ticket.get("goal"),
                status="frozen" if ticket.get("frozen") and ticket.get("status") != "closed" else ticket.get("status"),
                state=meta.get("role_state"), issue=meta.get("blocked") or meta.get("recovery"),
                input=meta.get("request"), messages=messages, turns=timeline)
