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
    if part["name"] in ("memory", "memory.query", "session_recall", "archive"):
        return True
    return part["name"] == "context" and (
        part.get("operation") in ("context.match", "context.read")
        or part.get("arguments", {}).get("action") in ("match", "read"))


def assignment_text(part, raw):
    if part.get("authored"):
        return "\n".join(raw[s["start"]:s["start"]+s["length"]] for s in part["authored"])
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
    return "\n".join(filter(None, chunks))


def compact(value):
    """Collapse whitespace so one record stays readable on a single quoted line."""
    return " ".join(str(value).split())


def clip(text, limit):
    if len(text) <= limit:
        return text
    return text[:max(0, limit - 1)].rstrip() + "…"


def process_result(code):
    """Translate only the runner's explicit launch and exit codes."""
    if type(code) is int:
        return contract.text("memory_labels", "process_exit", code=code)
    if not isinstance(code, str) or not code:
        return ""
    if code in ("command_not_found", "spawn_failed", "cwd_unavailable", "cwd_outside", "workspace_unavailable",
                "no_argv", "sandbox_unavailable", "cancelled"):
        return contract.text("memory_labels", "process_unstarted", code=code)
    return contract.text("memory_labels", "code", code=code)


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


def receipt_fact(key, receipt, raw=None):
    """Status comes from the receipt. Public fields may explain it, never override it."""
    name = receipt.get("operation") or receipt.get("name") or contract.text("memory_labels", "unnamed_tool")
    ok = contract.outcome(receipt)
    state = "success" if ok is True else "failure" if ok is False else "unknown"
    status = contract.text("memory_labels", state)
    invocation = receipt.get("invocation") or key
    label = contract.text("memory_labels", "receipt", name=name, invocation=invocation, status=status)
    data = {}
    if raw:
        try:
            value = contract.codec().loads(raw)
        except (ValueError, RecursionError):
            value = None
        if isinstance(value, dict):
            data = value
    details = []
    code = receipt.get("process_code", data.get("code"))
    process = receipt.get("process") or name == "exec"
    if process:
        if reason := process_result(code):
            details.append(reason)
    elif type(code) in (str, int):
        details.append(contract.text("memory_labels", "code", code=code))
    if type(data.get("errno")) is int:
        details.append(contract.text("memory_labels", "errno", value=data["errno"]))
    if published := contract.publication(receipt, data):
        details.append(contract.text("memory_labels", "file",
                                     value=contract.codec().dumps(published["file"], ensure_ascii=False)))
        for field in ("location", "source"):
            if field in published:
                details.append(contract.text("memory_labels", field, value=published[field]))
        if "workspace_written" in published:
            key_name = "workspace_written" if published["workspace_written"] else "workspace_unchanged"
            details.append(contract.text("memory_labels", key_name))
    for field, value in contract.result_attributes(receipt, data).items():
        details.append(contract.text("memory_labels", field,
                                     value=contract.codec().dumps(value) if type(value) is bool else value))
    public = data.get("out") if process and data else raw
    fact = dict(invocation=invocation, receipt=" · ".join([label, *details]), ok=ok,
                retrieval=" ".join([name, status, *details]), text=public if ok is True and isinstance(public, str) else "")
    if published and data:
        # Only omit exact copies of facts already printed in this invocation's label.
        remaining = data.copy()
        for field, expected in dict(published, ok=ok).items():
            if type(remaining.get(field)) is type(expected) and remaining[field] == expected:
                del remaining[field]
        fact["summary_body"] = contract.codec().dumps(remaining, ensure_ascii=False) if remaining else ""
    return fact


def _summary_excerpt(fact, limit):
    return clip(fact.get("summary_body", fact["text"]), limit)


def recorded_receipts(turn):
    """The issuing practice owns each invocation once, including historical reads."""
    seen = set()
    observations = turn.get("observations") or {}
    if not isinstance(observations, dict):
        return
    for key, receipt in observations.items():
        if isinstance(receipt, dict) and receipt.get("number", turn.get("practice_id")) == turn.get("practice_id"):
            identity = receipt.get("invocation") or key
            if identity not in seen:
                seen.add(identity)
                yield identity, receipt


def receipt_rows(turn, effects=()):
    facts = {row["invocation"]: row for row in effects}
    for identity, receipt in recorded_receipts(turn):
        yield facts.get(identity) or receipt_fact(identity, receipt)


def receipt_states(turn, effects=()):
    for row in receipt_rows(turn, effects):
        yield row["receipt"]


def own_receipts(turn):
    """Keep originating observations separate from incoming evidence and historical reads."""
    for key, receipt in recorded_receipts(turn):
        name = receipt.get("name") or receipt.get("operation")
        if name and (contract.outcome(receipt) is not True or
                     not replayed_input(turn, dict(receipt, kind="result", name=name))):
            yield key, receipt


def call_names(items):
    for item in items:
        if isinstance(item, dict):
            function = item.get("function") or item
            if isinstance(function, dict) and function.get("name"):
                yield str(function["name"])


def tool_record(turn, effects=()):
    """Project only the originating turn. Never derive a receipt from a submitted call."""
    if not any(key in turn for key in ("observations", "tool_calls", "messages")):
        return contract.text("recall", "memory_unavailable")
    calls = turn.get("tool_calls") or [item for _, items in submitted_decisions(turn) for item in items]
    empty = contract.text("recall", "memory_none")
    return contract.text("recall", "memory_tools", submitted=", ".join(call_names(calls)) or empty,
                         receipts=", ".join(receipt_states(turn, effects)) or empty)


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


def digests(turn, parts, limit, *, effects=()):
    """One compressed record per practice: authored input, model decision and receipt status."""
    result = dict(input="", output="", decision="", source={}, calls_only=False, summarized=False, retrieval={})
    chunks, source = [], {}
    for part, value in authored_inputs(turn, parts):
        chunks.append(compact(value))
        source = source or digest_source(part)
    if chunks:
        result["input"] = clip(contract.text("memory_labels", "input") + " / ".join(chunks), limit)
        result["retrieval"]["input"] = clip(join(chunks), limit)
        result["source"] = source
    if turn.get("status") in ("done", "waiting"):
        pieces, replies = [], []
        for text, calls in submitted_decisions(turn):
            if isinstance(text, str) and text.strip():
                pieces.append(compact(text))
                replies.append(pieces[-1])
            pieces.extend(call_names(calls))
        result["calls_only"] = bool(pieces) and not replies
        receipts = list(receipt_states(turn, effects))
        ledger = clip(contract.text("memory_labels", "receipts") + ", ".join(receipts), limit) if receipts else ""
        room = limit - len(ledger) - 1 if ledger else limit
        if pieces and room > 0:
            result["decision"] = clip(contract.text("memory_labels", "decision") + " / ".join(pieces), room)
        result["output"] = join((result["decision"], ledger))
        words = [row["retrieval"] for row in effects] or pieces
        result["retrieval"]["output"] = clip(join(words), limit)
    return result


def _unfooter(text, prefix):
    return text[len(prefix):] if text.startswith(prefix) else text


def material(turn, parts, records, limit, receipt_chars, effects=(), *, sources=None):
    """The current assignment may repeat in a continuation without becoming a new input record."""
    request = _unfooter(records["input"], contract.text("memory_labels", "input"))
    action = records["decision"]
    observations = list(receipt_rows(turn, effects))
    seen = {row["invocation"] for row in observations}
    results = []
    for _, text, spans in mapped_inputs(turn, parts):
        for part, _, raw in sections(text, spans):
            if part.get("kind") in ("input", "assignment") and not request:
                request = clip(compact(assignment_text(part, raw)), policy.recall.digest_chars)
            if part.get("kind") not in ("result", "evidence") or not part.get("name"):
                continue
            if replayed_input(turn, part):
                continue
            # A same-body pointer consumes the visible span, not the invocation.
            if not raw and not part.get("invocation"):
                continue
            if part.get("invocation"):
                if part["invocation"] in seen:
                    continue
                seen.add(part["invocation"])
            fact = receipt_fact("", part, raw if len(raw) <= limit else None)
            results.append(join((fact["receipt"], _summary_excerpt(fact, receipt_chars))))
    lines = []
    if request:
        lines.extend([contract.text("summary", "request"), request])
    if action:
        lines.extend([contract.text("summary", "decision"), action])
    # Only originating, available public results can supply verbatim excerpts.
    # Record the actual spans here. Never rediscover them by parsing the prompt.
    spans = []
    for index, observation in enumerate(observations):
        if index == 0:
            lines.append(contract.text("summary", "effects"))
        lines.append(observation["receipt"])
        if excerpt := _summary_excerpt(observation, receipt_chars):
            start = sum(map(len, lines)) + len(lines)
            body = observation.get("summary_body", observation["text"])
            end = start + len(excerpt) - int(len(body) > receipt_chars)
            spans.append((observation, start, end))
            lines.append(excerpt)
        if sum(map(len, lines)) >= limit:
            break
    if results:
        lines.extend([contract.text("summary", "results"), *results])
    full = "\n".join(lines)
    text = clip(full, limit)
    if sources is not None:
        # Exclude both truncation markers, even when the full budget ends inside a result.
        boundary = len(text) - int(len(full) > limit)
        for row, start, end in spans:
            visible = text[start:min(end, boundary)]
            if row.get("archived") and row["ok"] is True and visible.strip():
                sources[row["invocation"]] = dict(visible=visible, public=row["text"])
    return text
