"""Project frame events and check the request at the model boundary."""

from collections import deque

from . import _contract as contract
from . import _schema


def projection(frame, fresh):
    policy = contract.input_policy()
    event = frame.get("prepared_by")
    if not event:
        event = frame["events"][-1]["event"] if frame["events"] else "reject" if frame.get("diagnostic") else "assembled"
    if frame["state"] != "preparing" or event not in policy["preparing"]:
        raise ValueError(f"Unmapped model input transition: {frame['state']}/{event}")
    scope = ("step" if frame.get("step_method") else "child" if frame.get("caller") else
             "reflection" if frame.get("reflection") else frame.get("entry", "initial"))
    origin = policy["scopes"][scope]
    return dict(event=event, phase=policy["preparing"][event], scope=scope, origin=origin,
                caller=frame.get("caller"), previous=frame.get("previous"),
                received=[r["number"] for r in frame.get("received", [])],
                returned=[r["number"] for r in frame["history"][-1]["returns"]]
                if frame["history"] and frame["history"][-1]["owner"] == frame.get("previous") else [],
                receipts=[dict(id=r["invocation"], ok=r["ok"]) for r in fresh])


def system(focus, prefix, notes, scores, hint):
    state = focus.get("state", "")
    guidance = hint + focus.get("decision", "")
    if "prefix_ends" not in focus:
        return prefix + ("\n" + notes if notes else "") + scores + state + guidance
    base, rules = focus["prefix_ends"]
    fragments = dict(base=prefix[:base], rules=prefix[base:rules], tools=prefix[rules:],
                     notes="\n" + notes if notes else "", scores=scores, state=state, guidance=guidance)
    order = contract.input_policy()["system"]
    if set(order) != fragments.keys() or len(order) != len(fragments):
        raise ValueError("Each system section must appear exactly once in execution.yaml.")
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
        raise ValueError(f"Invalid request envelope for {channel}.")
    ends = mapping["system_ends"]
    if (mapping["system_order"] != policy["system"] or len(ends) != len(policy["system"])
            or ends != sorted(ends) or ends[0] <= 0 or ends[-1] != sum(len(m["content"]) for m in messages[:user])):
        raise ValueError("System section boundaries do not cover the current request.")
    if split and ends[mapping["system_order"].index(split)] != len(messages[0]["content"]):
        raise ValueError("System section boundaries do not cover the current request.")
    pending, seen = deque(), set()
    for index, message in enumerate(messages[user:], user):
        role = message["role"]
        key = f"messages.{index}.{role}"
        if role not in policy["messages"]:
            raise ValueError(f"Undeclared role for {channel} at {key}.")
        if pending and role != "tool":
            raise ValueError(f"Missing tool receipt before {key}.")
        if role == "assistant":
            calls = message.get("tool_calls")
            if not calls or "submission" not in policy["messages"][role]:
                raise ValueError(f"Missing recorded submission at {key}.")
            for call in calls:
                token = call["id"]
                if not token or token in seen:
                    raise ValueError(f"Invalid or repeated call ID at {key}.")
                seen.add(token)
                pending.append((token, call["function"]["name"]))
            continue
        if role == "tool":
            pair = (message.get("tool_call_id"), message.get("tool_name"))
            if not pending or pending.popleft() != pair:
                raise ValueError(f"Unexpected tool receipt at {key}: {pair}")
        parts = mapping["parts"] if index == user else mapping.get("message_parts", {}).get(key, [])
        if not parts or any(p["kind"] not in policy["messages"][role] or p["length"] < 0 for p in parts):
            raise ValueError(f"Unknown or missing source at {key}.")
        if sum(p["length"] for p in parts) != len(message["content"]):
            raise ValueError(f"Source spans do not cover {key}.")
        for part in parts:
            limit = part["length"] - part.get("prefix", 0) - part.get("suffix", 0)
            offset = 0
            for span in part.get("authored", ()):
                if span["start"] < offset or span["length"] < 0 or span["start"] + span["length"] > limit:
                    raise ValueError(f"Invalid assignment field range at {key}: {span['field']}")
                offset = span["start"] + span["length"]
    if pending:
        raise ValueError(f"Missing receipts for {pending}.")


def _check_note_contract(turn, messages, correction, indices):
    variants = (correction or {}).get("json_schema", {}).get("schema", {}).get("anyOf", [])
    questions = turn.get("note_questions", {})
    expected = _schema.note_response_schema(indices, questions) if indices else None
    if (turn["note_response_indices"] != indices
            or (indices and {tuple(form["properties"]) for form in variants}
                != {("note_responses", "calls"), ("note_responses", "reply")})
            or (not indices and questions)
            or any(form["properties"].get("note_responses") != expected
                   or ("note_responses" in form["required"]) != bool(indices) for form in variants)):
        raise ValueError("Note response contract differs from visible Checklist choices.")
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
            raise ValueError("Note response contract differs from the displayed questions.")
        offset = start + len(question) + 1


def memory_header(index, hit):
    source = hit["origin"]
    status = ""
    summary = source == "model_summary"
    if summary:
        source = contract.text("recall", "memory_summary", profile=hit.get("summary_profile", "unknown"),
                               source=hit.get("source_origin", "unknown"))
    else:
        status = contract.text("recall", "memory_turn", status=hit.get("status", "unknown"))
    time = hit.get("observed_at") or contract.text("recall", "memory_time_unknown")
    if hit.get("observed_at") and "elapsed_seconds" in hit:
        time = contract.text("recall", "memory_elapsed", at=time, seconds=hit["elapsed_seconds"])
    header = contract.text("recall", "memory_row", index=index, number=hit["number"], time=time,
                           scope=hit.get("scope", contract.text("recall", "memory_unknown")),
                           origin=source, chars=hit.get("chars", len(hit.get("text", ""))), status=status)
    if summary:
        header += "\n" + (hit.get("tool_record") or contract.text("recall", "memory_unavailable"))
    return header


def check_memory_records(shown, messages, mapping):
    if not any(hit.get("origin") == "model_summary" for hit in shown):
        return
    first = mapping["parts"][0]
    if first["kind"] != "memory_quote":
        raise ValueError("Missing the visible Memory section.")
    user = next(message["content"] for message in messages if message["role"] == "user")
    quote = user[:first["length"]]
    offset = 0
    for hit in shown:
        if hit.get("origin") != "model_summary":
            continue
        header = "\n" + memory_header(hit["index"], hit) + "\n"
        start = quote.find(header, offset)
        if start < 0 or not hit.get("tool_record"):
            raise ValueError("Memory summary differs from the recorded practice or tool record.")
        offset = start + len(header)


def check_request(turn, messages, signatures, correction):
    mapping = turn["input_map"]
    channel = "json_schema" if correction else "native"
    definitions = _schema.correction_tools(correction["json_schema"]["schema"]) if correction else signatures
    names = [tool["function"]["name"] for tool in definitions]
    choices = mapping["state"].get("checklist_choices", [])
    indices = [b["index"] for b in choices]
    schema = next((t["function"]["parameters"] for t in definitions if t["function"]["name"] == "checklist"), {})
    enum = schema.get("properties", {}).get("index", {}).get("enum", [])
    if enum != indices or len(indices) != len(set(indices)):
        raise ValueError("Checklist choices differ from the request snapshot.")
    if "note_response_indices" in turn:
        _check_note_contract(turn, messages, correction, indices)
    shown = turn.get("memory_lookup", {}).get("shown", [])
    check_memory_records(shown, messages, mapping)
    if any("index" in hit for hit in shown):
        slots = [hit.get("index") for hit in shown]
        archive = next((t["function"]["parameters"] for t in definitions
                        if t["function"]["name"] == "archive"), {})
        menus = [f["properties"]["index"].get("enum") for f in archive.get("anyOf", [])
                 if f.get("required") == ["index"]]
        if slots != list(range(1, len(shown) + 1)) or menus != [slots]:
            raise ValueError("Archive choices differ from visible Memory quotes.")
    if mapping["state"]["channel"] != channel or names != turn["offered"] or len(names) != len(set(names)):
        raise ValueError(f"Offered definitions differ from the recorded {channel} request.")
    check(messages, mapping, channel)
