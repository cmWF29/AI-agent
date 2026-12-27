"""Separate authored meanings from archived provider and Todo protocol bytes."""

from hive_policy import policy

from . import _contract as contract


def join(values):
    return "\n".join(x for x in values if x and x.strip())


def values(value):
    if isinstance(value, dict):
        return join(values(x) for x in value.values())
    if isinstance(value, list):
        return join(values(x) for x in value)
    if value is None:
        return ""
    return value if isinstance(value, str) else contract.codec().dumps(value, ensure_ascii=False)


def operation(item):
    if item.get("continued_from"):
        return "next_page"
    return join((item.get("name"), values(item.get("arguments"))))


def todo(item):
    return join([values(item.get("input")), *(operation(op) for op in item.get("tools", []))])


def sections(text, parts):
    start = 0
    for part in parts:
        end = start + part["length"]
        kind = part["kind"]
        hidden_receipt = kind == "evidence" and (not part.get("name") or part.get("archived"))
        if "prefix" in part and not hidden_receipt and kind in ("input", "received", "done", "result", "assignment", "evidence"):
            raw = text[start:end]
            left = part["prefix"]
            right = len(raw) - part.get("suffix", 0)
            if 0 <= left <= right <= len(raw):
                yield part, start + left, raw[left:right]
        start = end


def replayed_input(turn, part):
    if part.get("speaker"):
        return True
    previous = turn.get("previous_in_frame")
    kind = part["kind"]
    if kind in ("input", "received"):
        return bool(previous) or turn.get("input_kind") in ("resume", "retry")
    if previous and part.get("number") and part["number"] < previous:
        return True
    if kind not in ("result", "evidence") or part.get("ok") is False:
        return False
    if part["name"] in ("memory", "session_recall", "archive"):
        return True
    return part["name"] == "context" and (
        part.get("operation") in ("context.match", "context.read")
        or part.get("arguments", {}).get("action") in ("match", "read"))


def assignment_text(part, raw):
    if part.get("authored"):
        return join(raw[s["start"]:s["start"]+s["length"]] for s in part["authored"])
    if part["kind"] == "assignment" or (part["kind"] == "input" and part.get("number")):
        return ""
    return raw


def tool_input(text, parts, calls, *, resolve=None):
    """Read only assignments, authored replies and submitted calls. Never parse a receipt body."""
    chunks = []
    offset = 0
    for part in parts:
        start, offset = offset, offset + part["length"]
        kind = part["kind"]
        if kind == "result":
            chunks.append(operation(calls[part["slot"]]))
        elif kind == "evidence" and part.get("name"):
            item = part
            if part.get("argument_ref") and resolve:
                item = dict(part, arguments=contract.codec().loads(resolve(part["argument_ref"])))
            chunks.append(operation(item))
        elif kind in ("input", "assignment", "done", "received"):
            left = start + part.get("prefix", 0)
            end = offset - part.get("suffix", 0)
            if kind in ("done", "received") and part.get("authored_chars") is not None:
                end = min(end, left + part["authored_chars"])
            chunks.append(assignment_text(part, text[left:end]))
    return join(chunks)


def compact(value):
    """Collapse whitespace so one record stays readable on a single quoted line."""
    return " ".join(str(value).split())


def clip(text, limit):
    if len(text) <= limit:
        return text
    return text[:max(0, limit - 1)].rstrip() + "…"


def call_text(item):
    """A submitted call as name(key=value, ...) without protocol envelopes."""
    if not isinstance(item, dict):
        return ""
    function = item.get("function") if isinstance(item.get("function"), dict) else item
    name = function.get("name") or ""
    arguments = function.get("arguments")
    if isinstance(arguments, str):
        try:
            arguments = contract.codec().loads(arguments)
        except (ValueError, RecursionError):
            pass
    if isinstance(arguments, dict):
        text = ", ".join(f"{key}={compact(values(value))}" for key, value in arguments.items())
    elif arguments is None:
        text = ""
    else:
        text = compact(values(arguments))
    return f"{name}({text})" if text else f"{name}()"


def digest_source(part):
    kind = part.get("kind")
    if kind == "input":
        return dict(origin="user_input" if part.get("number") is None else "todo_assignment")
    if kind == "assignment":
        return dict(origin="todo_assignment")
    if kind in ("received", "done") and part.get("number"):
        return dict(origin="sibling_reply" if kind == "received" else "child_reply",
                    source_practice=part["number"])
    return dict(origin=kind or "input")


def submitted_decisions(turn):
    """Read accepted decisions without interpreting a native reply as a protocol object."""
    structured = turn.get("decision_mode") == "json_schema"
    if structured and turn.get("tool_calls"):
        yield "", turn["tool_calls"]
        return
    for message in turn.get("messages") or ():
        if message.get("role") != "assistant":
            continue
        text = message.get("content")
        if structured and isinstance(text, str) and text.lstrip().startswith("{"):
            try:
                envelope = contract.codec().loads(text)
            except (ValueError, RecursionError):
                continue
            fields = {"note_responses", "reply"} if turn.get("note_responses") else {"reply"}
            if not isinstance(envelope, dict) or set(envelope) != fields:
                continue
            text = envelope["reply"]
        yield text, message.get("tool_calls") or ()


def receipt_state(key, receipt):
    name = receipt.get("operation") or receipt.get("name") or contract.text("memory_labels", "unnamed_tool")
    ok = contract.outcome(receipt)
    state = "success" if ok is True else "failure" if ok is False else "unknown"
    return contract.text("memory_labels", "receipt", name=name, invocation=receipt.get("invocation") or key,
                         status=contract.text("memory_labels", state))


def receipt_states(turn):
    observations = turn.get("observations") or {}
    if not isinstance(observations, dict):
        return
    for key, receipt in observations.items():
        if isinstance(receipt, dict):
            yield receipt_state(key, receipt)


def own_receipts(turn):
    """Keep originating observations separate from incoming evidence and historical reads."""
    for key, receipt in (turn.get("observations") or {}).items():
        if not isinstance(receipt, dict) or receipt.get("number", turn.get("practice_id")) != turn.get("practice_id"):
            continue
        name = receipt.get("name") or receipt.get("operation")
        if name and not replayed_input(turn, dict(receipt, kind="result", name=name)):
            yield key, receipt


def tool_record(turn):
    """Project only the originating turn. Never derive a receipt from a submitted call."""
    if not any(key in turn for key in ("observations", "tool_calls", "messages")):
        return contract.text("recall", "memory_unavailable")
    calls = turn.get("tool_calls") or [item for _, items in submitted_decisions(turn) for item in items]
    names = []
    for call in calls:
        if isinstance(call, dict):
            function = call.get("function") or call
            if isinstance(function, dict) and function.get("name"):
                names.append(str(function["name"]))
    empty = contract.text("recall", "memory_none")
    return contract.text("recall", "memory_tools", submitted=", ".join(names) or empty,
                         receipts=", ".join(receipt_states(turn)) or empty)


def mapped_inputs(turn, parts):
    mapping = turn.get("input_map") or {}
    mapped = mapping.get("message_parts") or {}
    first = "messages.2.user" if mapping.get("system_split") else "messages.1.user"
    for key, text in (parts.get("input") or {}).items():
        if not isinstance(key, str) or not isinstance(text, str):
            continue
        spans = mapping.get("parts") if key == first else mapped.get(key)
        if spans and sum(p["length"] for p in spans) == len(text):
            yield key, text, spans


def authored_inputs(turn, parts):
    for key, text, spans in mapped_inputs(turn, parts):
        if not key.endswith(".user"):
            continue
        for part, start, raw in sections(text, spans):
            if part["kind"] not in ("input", "assignment", "done", "received") or replayed_input(turn, part):
                continue
            if part["kind"] in ("done", "received") and part.get("authored_chars") is not None:
                raw = raw[:part["authored_chars"]]
            value = assignment_text(part, raw)
            if value.strip():
                yield part, value


def digests(turn, parts, limit):
    """One compressed record per practice: authored input, model decision and receipt status."""
    result = dict(input="", output="", decision="", source={}, calls_only=False, summarized=False)
    chunks, source = [], {}
    for part, value in authored_inputs(turn, parts):
        chunks.append(compact(value))
        source = source or digest_source(part)
    if chunks:
        result["input"] = clip(contract.text("memory_labels", "input") + " / ".join(chunks), limit)
        result["source"] = source
    if turn.get("status") in ("done", "waiting"):
        pieces, helped = [], False
        for text, calls in submitted_decisions(turn):
            if isinstance(text, str) and text.strip():
                pieces.append(compact(text))
                helped = True
            pieces.extend(compact(call_text(item)) for item in calls)
        pieces = [piece for piece in pieces if piece]
        result["calls_only"] = bool(pieces) and not helped
        receipts = list(receipt_states(turn))
        ledger = clip(contract.text("memory_labels", "receipts") + ", ".join(receipts), limit) if receipts else ""
        room = limit - len(ledger) - 1 if ledger else limit
        if pieces and room > 0:
            result["decision"] = clip(contract.text("memory_labels", "decision") + " / ".join(pieces), room)
        result["output"] = join((result["decision"], ledger))
    return result


def _unfooter(text, prefix):
    return text[len(prefix):] if text.startswith(prefix) else text


def material(turn, parts, records, limit, receipt_chars, effects=()):
    """The current assignment may repeat in a continuation without becoming a new input record."""
    request = _unfooter(records["input"], contract.text("memory_labels", "input"))
    action = records["output"]
    results = []
    for _, text, spans in mapped_inputs(turn, parts):
        for part, _, raw in sections(text, spans):
            if part.get("kind") in ("input", "assignment") and not request:
                request = clip(compact(assignment_text(part, raw)), policy.recall.digest_chars)
            if part.get("kind") not in ("result", "evidence") or not part.get("name"):
                continue
            if replayed_input(turn, part):
                continue
            value = compact(raw)
            if not value:
                continue
            results.append(contract.text("summary", "result", name=part["name"],
                                         invocation=part.get("invocation", ""), value=clip(value, receipt_chars)))
    lines = []
    if request:
        lines.extend([contract.text("summary", "request"), request])
    if action:
        lines.extend([contract.text("summary", "decision"), action])
    for index, observation in enumerate(effects):
        if index == 0:
            lines.append(contract.text("summary", "effects"))
        lines.extend([observation["receipt"], clip(compact(observation["text"]), receipt_chars)])
        if sum(map(len, lines)) >= limit:
            break
    if results:
        lines.extend([contract.text("summary", "results"), *results])
    return clip("\n".join(lines), limit)
