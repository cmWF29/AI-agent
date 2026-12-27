"""Project frame events and check the request at the model boundary."""

from collections import deque

from . import _contract as contract
from . import _dialogue
from . import _schema


def projection(frame, fresh):
    policy = contract.input_policy()
    event = frame.get("prepared_by")
    if not event:
        event = frame["events"][-1]["event"] if frame["events"] else "reject" if frame.get("diagnostic") else "assembled"
    if frame["state"] != "preparing" or event not in policy["preparing"]:
        raise ValueError(contract.text("input_errors", "unmapped", state=frame['state'], event=event))
    scope = ("step" if frame.get("step_method") else "child" if frame.get("caller") else
             "reflection" if frame.get("reflection") else frame.get("entry", "initial"))
    origin = policy["scopes"][scope]
    return dict(event=event, phase=policy["preparing"][event], scope=scope, origin=origin,
                caller=frame.get("caller"), previous=frame.get("previous"),
                received=[r["number"] for r in frame.get("received", [])],
                returned=[r["number"] for r in frame["history"][-1]["returns"]]
                if frame["history"] and frame["history"][-1]["owner"] == frame.get("previous") else [],
                receipts=[dict(id=r["invocation"], **contract.status_fields(r)) for r in fresh])


def system(focus, prefix, notes, hint):
    state = focus.get("state", "")
    guidance = hint + focus.get("decision", "")
    if "prefix_ends" not in focus:
        return prefix + ("\n" + notes if notes else "") + state + guidance
    base, rules = focus["prefix_ends"]
    fragments = dict(base=prefix[:base], rules=prefix[base:rules], tools=prefix[rules:],
                     notes="\n" + notes if notes else "", state=state, guidance=guidance)
    order = contract.input_policy()["system"]
    if set(order) != fragments.keys() or len(order) != len(fragments):
        raise ValueError(contract.text("input_errors", "order"))
    ends, body = [], ""
    for key in order:
        body += fragments[key]
        ends.append(len(body))
    focus["system_map"] = dict(system_order=order, system_ends=ends)
    return body


def split_system(messages, focus, profile):
    mapping = focus.get("system_map")
    section = contract.input_policy()["split_system_after"].get(profile)
    if not section or not mapping:
        return
    offset = mapping["system_ends"][mapping["system_order"].index(section)]
    text = messages[0]["content"]
    if not 0 < offset < len(text):
        return
    messages[:1] = [dict(role="system", content=text[:offset]), dict(role="system", content=text[offset:])]
    mapping["system_split"] = section
    parts = focus.get("message_map", {}).get("message_parts", {})
    if parts:
        shifted = {}
        for key, spans in parts.items():
            _, pos, role = key.split(".")
            shifted[f"messages.{int(pos)+1}.{role}"] = spans
        focus["message_map"]["message_parts"] = shifted


def check(messages, mapping, channel):
    """Only check representation. A failed operation is still a complete receipt."""
    policy = contract.input_policy()
    split = mapping.get("system_split")
    user = 2 if split else 1
    if channel not in policy["channels"] or [m["role"] for m in messages[:user+1]] != ["system"] * user + ["user"]:
        raise ValueError(contract.text("input_errors", "envelope", channel=channel))
    ends = mapping["system_ends"]
    if (mapping["system_order"] != policy["system"] or len(ends) != len(policy["system"])
            or ends != sorted(ends) or ends[0] <= 0 or ends[-1] != sum(len(m["content"]) for m in messages[:user])):
        raise ValueError(contract.text("input_errors", "bounds"))
    if split and ends[mapping["system_order"].index(split)] != len(messages[0]["content"]):
        raise ValueError(contract.text("input_errors", "bounds"))
    pending, seen = deque(), set()
    for index, message in enumerate(messages[user:], user):
        role = message["role"]
        key = f"messages.{index}.{role}"
        if role not in policy["messages"]:
            raise ValueError(contract.text("input_errors", "role", channel=channel, field_name=key))
        if pending and role != "tool":
            raise ValueError(contract.text("input_errors", "missing_receipt", field_name=key))
        if role == "assistant":
            calls = message.get("tool_calls")
            if not calls or "submission" not in policy["messages"][role]:
                raise ValueError(contract.text("input_errors", "missing_submission", field_name=key))
            for call in calls:
                token = call["id"]
                if not token or token in seen:
                    raise ValueError(contract.text("input_errors", "duplicate_call", field_name=key))
                seen.add(token)
                pending.append((token, call["function"]["name"]))
            continue
        if role == "tool":
            pair = (message.get("tool_call_id"), message.get("tool_name"))
            if not pending or pending.popleft() != pair:
                raise ValueError(contract.text("input_errors", "unexpected_receipt", field_name=key, pair=pair))
        parts = mapping["parts"] if index == user else mapping.get("message_parts", {}).get(key, [])
        if not parts or any(p["kind"] not in policy["messages"][role] or p["length"] < 0 for p in parts):
            raise ValueError(contract.text("input_errors", "unknown_source", field_name=key))
        if sum(p["length"] for p in parts) != len(message["content"]):
            raise ValueError(contract.text("input_errors", "spans", field_name=key))
        for part in parts:
            limit = part["length"] - part.get("prefix", 0) - part.get("suffix", 0)
            offset = 0
            for span in part.get("authored", ()):
                if span["start"] < offset or span["length"] < 0 or span["start"] + span["length"] > limit:
                    raise ValueError(contract.text("input_errors", "range", field_name=key, field=span['field']))
                offset = span["start"] + span["length"]
    if pending:
        raise ValueError(contract.text("input_errors", "pending", pending=pending))


def _check_note_contract(turn, messages, correction, indices):
    variants = (correction or {}).get("json_schema", {}).get("schema", {}).get("anyOf", [])
    questions = turn.get("note_questions", {})
    expected = _schema.note_response_schema(indices, questions) if indices else None
    shapes = {("note_responses", "calls")}
    if not turn["input_map"].get("state", {}).get("pending_operations"):
        shapes.add(("note_responses", "reply"))
    if (turn["note_response_indices"] != indices
            or (indices and {tuple(form["properties"]) for form in variants} != shapes)
            or (not indices and questions)
            or any(form["properties"].get("note_responses") != expected
                   or ("note_responses" in form["required"]) != bool(indices) for form in variants)):
        raise ValueError(contract.text("input_errors", "note_choice"))
    if not indices:
        return
    mapping = turn["input_map"]
    slot = mapping["system_order"].index("notes")
    bounds = [0, *mapping["system_ends"]]
    system = "".join(message["content"] for message in messages if message["role"] == "system")
    notes = "\n" + system[bounds[slot]:bounds[slot + 1]] + "\n"
    offset = 0
    for index in indices:
        question = questions[str(index)]
        start = notes.find("\n" + question + "\n", offset)
        if start < 0:
            raise ValueError(contract.text("input_errors", "note_question"))
        offset = start + len(question) + 1


def has_ledger(hit):
    return hit.get("origin") == "model_summary" or "matched_origin" in hit


def memory_header(index, hit):
    source = hit["origin"]
    status = ""
    summary = source == "model_summary"
    unknown = contract.text("memory_labels", "unknown")
    if summary:
        source = contract.text("recall", "memory_summary", profile=hit.get("summary_profile") or unknown,
                               source=hit.get("source_origin") or unknown)
    elif source == "tool_receipt":
        source = contract.text("recall", "memory_receipt")
    elif has_ledger(hit):
        source = contract.text("recall", "memory_decision")
    else:
        if source == "user_input" and hit.get("user_turn"):
            source = contract.text("recall", "memory_user", turn=hit["user_turn"])
        status = contract.text("recall", "memory_turn", status=hit.get("status") or unknown)
    time = hit.get("observed_at") or contract.text("recall", "memory_time_unknown")
    if hit.get("observed_at") and "elapsed_seconds" in hit:
        time = contract.text("recall", "memory_elapsed", at=time, seconds=hit["elapsed_seconds"])
    header = contract.text("recall", "memory_row", index=index, number=hit["number"], time=time,
                           scope=hit.get("scope", contract.text("recall", "memory_unknown")),
                           origin=source, status=status)
    if has_ledger(hit):
        record = hit.get("tool_record") or contract.text("recall", "memory_unavailable")
        if hit["origin"] == "tool_receipt":
            record = "\n".join(contract.text("recall", "memory_line", line=line) for line in record.splitlines())
            for item in hit.get("summary_excerpts", ()):
                excerpt = contract.text("recall", "memory_result_excerpt", invocation=item["invocation"],
                                        profile=hit["summary_profile"],
                                        text=contract.codec().dumps(item["text"], ensure_ascii=False))
                record += "\n" + contract.text("recall", "memory_line", line=excerpt)
        header += "\n" + record
    if hit.get("excerpt"):
        header += "\n" + contract.text("recall", "memory_excerpt", index=index, view=hit["view"])
    return header


def check_memory_records(shown, messages, mapping, *, recorded=None):
    if not shown:
        return
    first = mapping["parts"][0]
    if first["kind"] != "memory_quote" or first["length"] <= 0:
        raise ValueError(contract.text("input_errors", "memory_section"))
    user = next(message["content"] for message in messages if message["role"] == "user")
    quote = user[:first["length"]]
    if recorded is not None:
        # The verified archive predates the current templates. Check the original
        # span byte-for-byte, including labels, bodies, order and recorded receipts.
        original = next((m["content"] for m in recorded["messages"] if m["role"] == "user"), "")
        if (len(quote) != first["length"] or quote != original[:first["length"]]
                or any(has_ledger(hit) and not hit.get("tool_record") for hit in shown)):
            raise ValueError(contract.text("input_errors", "memory_snapshot"))
        return
    offset = 0
    for hit in shown:
        header = "\n" + memory_header(hit["index"], hit) + "\n"
        start = quote.find(header, offset)
        if start < 0 or (has_ledger(hit) and not hit.get("tool_record")):
            raise ValueError(contract.text("input_errors", "memory_summary"))
        # A receipt-only record ends at its header. The next header shares that newline.
        offset = start + len(header) - 1


def check_memory_selection(audit, definitions):
    """Window fitting can shorten and reorder the selected prefix for display."""
    shown = audit.get("shown", [])
    choices = audit.get("rerank", {}).get("selected", [])
    candidates = {r["position"]: r for r in audit.get("candidates", ()) if "position" in r}
    expected = choices[:len(shown)]
    displayed = {r.get("position") for r in shown}
    reader = next((t["function"]["parameters"] for t in definitions
                   if t["function"]["name"] == "session_recall"), {})
    indexed = "indexed" in reader.get("properties", {})
    if (len(displayed) != len(shown) or set(expected) != displayed or not displayed <= candidates.keys()
            or any((r["number"], r["view"]) != (candidates[r["position"]]["number"], candidates[r["position"]]["view"])
                   for r in shown)
            or indexed != bool(_dialogue.indexed(shown))):
        raise ValueError(contract.text("input_errors", "memory_selection"))


def check_request(turn, request, *, recorded=None):
    mapping = turn["input_map"]
    messages = request["messages"]
    correction = request.get("response_format")
    if bool(correction) == ("tools" in request):
        raise ValueError(contract.text("input_errors", "grammar"))
    channel = "json_schema" if correction else "native"
    definitions = _schema.request_tools(request)
    names = [tool["function"]["name"] for tool in definitions]
    choices = mapping["state"].get("checklist_choices", [])
    indices = [b["index"] for b in choices]
    schema = next((t["function"]["parameters"] for t in definitions if t["function"]["name"] == "checklist"), {})
    enum = schema.get("properties", {}).get("index", {}).get("enum", [])
    if enum != indices or len(indices) != len(set(indices)):
        raise ValueError(contract.text("input_errors", "checklist"))
    if "note_response_indices" in turn:
        _check_note_contract(turn, messages, correction, indices)
    if correction:
        grammar = correction["json_schema"]["schema"]
        if "x-hive-tools" in grammar:
            expected = _schema.decision_grammar(definitions, turn.get("note_response_indices", ()),
                                                turn.get("note_questions"), not mapping["state"].get("pending_operations"))
            expected["x-hive-tools"] = definitions
            if grammar != expected:
                raise ValueError(contract.text("input_errors", "grammar"))
    audit = turn.get("memory_lookup", {})
    shown = audit.get("shown", [])
    check_memory_selection(audit, definitions)
    check_memory_records(shown, messages, mapping, recorded=recorded)
    if any("index" in hit for hit in shown):
        slots = [hit.get("index") for hit in shown]
        archive = next((t["function"]["parameters"] for t in definitions
                        if t["function"]["name"] == "archive"), {})
        menus = [f["properties"]["index"].get("enum") for f in archive.get("anyOf", [])
                 if f.get("required") == ["index"]]
        if slots != list(range(1, len(shown) + 1)) or menus != [slots]:
            raise ValueError(contract.text("input_errors", "archive"))
    if mapping["state"]["channel"] != channel or names != turn["offered"] or len(names) != len(set(names)):
        raise ValueError(contract.text("input_errors", "definitions", channel=channel))
    check(messages, mapping, channel)
