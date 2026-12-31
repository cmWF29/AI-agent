"""Project frame events and check the request at the model boundary."""

from collections import deque

from . import _contract as contract
from . import _dialogue, _schema


def scope_of(frame):
    return ("step" if frame.get("step_method") else "child" if frame.get("caller") else
            "reflection" if frame.get("reflection") else frame.get("entry", "initial"))


def is_root(frame):
    return contract.input_policy()["scopes"][scope_of(frame)] == "root"


def preparation_event(frame):
    """Read the same opening transition for input projection and automatic recall."""
    if event := frame.get("prepared_by"):
        return event
    if frame.get("events"):
        return frame["events"][-1]["event"]
    return "reject" if "diagnostic" in frame else "assembled"


def projection(frame, fresh):
    policy = contract.input_policy()
    event = preparation_event(frame)
    if frame["state"] != "preparing" or event not in policy["preparing"]:
        raise ValueError(contract.text("input_errors", "unmapped", state=frame['state'], event=event))
    scope = scope_of(frame)
    origin = policy["scopes"][scope]
    return dict(event=event, phase=policy["preparing"][event], scope=scope, origin=origin,
                **({"handoff_from": frame["handoff_from"]} if frame.get("handoff_from") else {}),
                caller=frame.get("caller"), previous=frame.get("previous"),
                received=[r["number"] for r in frame.get("received", [])],
                returned=[r["number"] for r in frame["history"][-1]["returns"]]
                if frame["history"] and frame["history"][-1]["owner"] == frame.get("previous") else [],
                receipts=[dict(id=r["invocation"], **contract.status_fields(r)) for r in fresh])


def project_updates(focus, sections, directory):
    """Use the composer's exact boundaries, including multiline substitutions."""
    offsets = dict(state=0, guidance=0)
    stable = dict(state=[], guidance=[])
    updates = dict(directory=directory.strip(), inventory="")
    notices = []
    for row in sections["fragments"]:
        section, key = row["section"], row["key"]
        if section not in offsets:
            continue
        start = offsets[section]
        end = start + row["length"]
        text = sections[section][start:end]
        offsets[section] = end + 1
        if key in ("ticket_files", "empty_files", "file_error"):
            updates["inventory"] = text
        elif key == "requirement_results" or section == "guidance" and key not in ("prior_history", "note_error"):
            notices.append(text)
        else:
            stable[section].append(text)
    focus["state"] = "".join("\n" + line for line in stable["state"])
    focus["decision"] = "".join("\n" + line for line in stable["guidance"])
    focus["updates"] = updates
    focus["notices"] = notices


def system(focus, prefix, notes, guide=""):
    state = focus.get("state", "")
    guidance = focus.get("decision", "") + guide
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


def native_prefix(mapping):
    """Locate the leading rules from their spans, before conditional guidance."""
    if mapping and not mapping.get("system_split"):
        stable = contract.input_policy()["native_prefix"]
        if stable and mapping["system_order"][:len(stable)] == stable:
            return mapping["system_ends"][len(stable) - 1]


def native_tail_tools(names, sources):
    """Identify grants from explicit search for follow-up disclosure and legacy layout."""
    tail = []
    for name in names:
        kinds = {reason["kind"] for reason in sources.get(name, ())}
        if "direct" not in kinds and kinds.intersection(("lookup", "lookup_action", "previous_lookup")):
            tail.append(name)
    return tail


def resident_tail_tools(names, sources):
    """Only directly granted tools form a stable menu. Layout grants no operations."""
    return [name for name in names if not any(item["kind"] == "direct" for item in sources.get(name, ()))]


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


def check(messages, mapping, channel, *, recorded=None):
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
    expected_notes = bool(mapping.get("state", {}).get("checklist_choices"))
    exact_replay = recorded is not None and messages == recorded["messages"]
    for index, message, parts, _ in paired_messages(messages, mapping, channel):
        key = f"messages.{index}.{message['role']}"
        for part in parts:
            if part["kind"] == "checklist_notes":
                # Current requests keep Notes beside the assignment. A historical
                # replay may have sent them as a final user message instead.
                trailing = parts[parts.index(part)+1:]
                if (not expected_notes or not part["length"]
                        or any(item["kind"] not in ("return_guide", "ticket_paths") for item in trailing)
                        or index != user and not (exact_replay and index == len(messages)-1)):
                    raise ValueError(contract.text("input_errors", "checklist"))
                expected_notes = False
            limit = part["length"] - part.get("prefix", 0) - part.get("suffix", 0)
            offset = 0
            for span in part.get("authored", ()):
                if span["start"] < offset or span["length"] < 0 or span["start"] + span["length"] > limit:
                    raise ValueError(contract.text("input_errors", "range", field_name=key, field=span['field']))
                offset = span["start"] + span["length"]
    if expected_notes:
        raise ValueError(contract.text("input_errors", "checklist"))


def paired_messages(messages, mapping, channel):
    """Bind each receipt to the exact submitted function in native call order."""
    policy = contract.input_policy()
    user = 2 if mapping.get("system_split") else 1
    pending, functions = deque(), {}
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
                if not token or token in functions:
                    raise ValueError(contract.text("input_errors", "duplicate_call", field_name=key))
                functions[token] = call["function"]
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
        yield index, message, parts, functions[message["tool_call_id"]] if role == "tool" else None
    if pending:
        raise ValueError(contract.text("input_errors", "pending", pending=pending))


def has_ledger(hit):
    return hit.get("origin") == "tool_receipt"


def memory_origin(hit):
    origin = hit["origin"]
    if origin == "tool_receipt":
        source = contract.text("recall", "memory_receipt")
    elif origin == "model_output":
        kind = hit.get("part", "").partition(".")[0]
        source = contract.text("recall", {"submitted": "memory_submission", "commentary": "memory_commentary",
                                          "rejected": "memory_rejected"}.get(kind, "memory_decision"))
    elif origin == "user_input" and hit.get("user_turn"):
        source = contract.text("recall", "memory_user", turn=hit["user_turn"])
    else:
        labels = contract.section("recall")["memory_origins"]
        source = labels.get(origin, labels["input"])
    return source


def memory_header(index, hit):
    """Show the source and its address. Clocks stay in the audit."""
    source = memory_origin(hit)
    scope = hit.get("scope")
    qualifier = (contract.text("recall", "memory_scope", scope=scope)
                 if scope and not hit.get("root_scope") else "")
    header = contract.text("recall", "memory_row", index=index, number=hit["number"],
                           scope=qualifier, origin=source)
    if has_ledger(hit):
        record = hit.get("tool_record") or contract.text("recall", "memory_unavailable")
        header += "\n" + "\n".join(contract.text("recall", "memory_line", line=line) for line in record.split("\n"))
    if hit.get("excerpt"):
        label = "user_excerpt" if hit.get("part") == "user_input" else "memory_range"
        header += "\n" + contract.text("recall", label, offset=hit["offset"], chars=hit["chars"])
    return header


def insert_reference(messages, mapped, kind, body):
    """Keep the task first and separate quoted material from any returning evidence."""
    boundary = mapped[0]["length"] if mapped else len(messages[1]["content"])
    text = messages[1]["content"]
    fragment = "\n\n" + body
    messages[1]["content"] = text[:boundary] + fragment + text[boundary:]
    mapped.insert(1, dict(kind=kind, length=len(fragment)))


def check_memory_records(shown, messages, mapping, *, recorded=None):
    if not shown:
        return
    parts = mapping["parts"]
    positions = [i for i, part in enumerate(parts) if part["kind"] == "memory_quote"]
    if len(positions) != 1 or (recorded is None and positions != [1]):
        raise ValueError(contract.text("input_errors", "memory_section"))
    index = positions[0]
    start = sum(part["length"] for part in parts[:index])
    size = parts[index]["length"]
    user = next(message["content"] for message in messages if message["role"] == "user")
    quote = user[start:start+size]
    if recorded is not None:
        # The verified archive predates the current templates. Check the original
        # span byte-for-byte, including labels, bodies, order and recorded receipts.
        original = next((m["content"] for m in recorded["messages"] if m["role"] == "user"), "")
        if (size <= 0 or len(quote) != size or quote != original[start:start+size]
                or any(has_ledger(hit) and not hit.get("tool_record") for hit in shown)):
            raise ValueError(contract.text("input_errors", "memory_snapshot"))
        return
    offset = 0
    for hit in shown:
        header = "\n" + memory_header(hit["index"], hit) + "\n"
        start = quote.find(header, offset)
        if start < 0 or (has_ledger(hit) and not hit.get("tool_record")):
            raise ValueError(contract.text("input_errors", "memory_record"))
        offset = start + len(header)


def _same_memory_range(candidate, shown):
    """Fitting may shorten a passage, never change its source, start or recorded length."""
    fields = ("number", "view", "rank", "part", "offset", "chars", "invocation")
    if any(shown.get(key) != candidate[key] for key in fields if key in candidate):
        return False
    if "part" in candidate and candidate.get("origin") != shown.get("origin"):
        return False
    if "invocation" in candidate and shown.get("observations") != [candidate["invocation"]]:
        return False
    if "limit" not in candidate:
        return True
    length = shown.get("limit")
    return (type(length) is int and 0 < length <= candidate["limit"]
            and (length == candidate["limit"] or shown.get("excerpt") is True))


def memory_bindings(turn):
    """The current native menu binds the quotes actually shown on this decision."""
    return turn.get("memory_lookup") or turn.get("input_map", {}).get("state", {}).get("retained_memory", {})


def check_memory_selection(audit, definitions, *, recorded=None):
    """Window fitting can shorten and reorder the selected prefix for display."""
    shown = audit.get("shown", [])
    choices = audit.get("positions", audit.get("rerank", {}).get("selected", []))
    candidates = {r["position"]: r for r in audit.get("candidates", ()) if "position" in r}
    expected = choices[:len(shown)]
    displayed = {r.get("position") for r in shown}
    reader = next((t["function"]["parameters"] for t in definitions
                   if t["function"]["name"] == "memory"), {})
    indexed = "indexed" in reader.get("properties", {})
    # A historical fork can edit text, never the archived native menu. Its
    # original bindings need not use the current tool names or grammar.
    if recorded is not None and definitions != recorded["tools"]:
        raise ValueError(contract.text("input_errors", "memory_snapshot"))
    if (len(displayed) != len(shown) or set(expected) != displayed or not displayed <= candidates.keys()
            or any(not _same_memory_range(candidates[r["position"]], r) for r in shown)
            or (recorded is None and indexed != bool(reader and _dialogue.indexed(shown)))):
        raise ValueError(contract.text("input_errors", "memory_selection"))


def check_method_selectors(schema, indices, hits):
    """Validate every open/run route. A legal index must not hide an unrestricted alternative."""
    if not schema:
        return
    ids = list(_schema.checklist_addresses(hits))
    expanded = _schema.expand(schema)
    for form in expanded.get("anyOf", (expanded,)):
        fields = form["properties"]
        operations = fields.get("action", {}).get("enum", ())
        if (not operations or "action" not in form["required"]
                or form.get("additionalProperties") is not False):
            raise ValueError(contract.text("input_errors", "checklist"))
        if not {"open", "run"}.intersection(operations):
            continue
        selectors = fields.keys() & {"index", "checklist_id"}
        retry = contract.section("retry_confirmation")
        if retry["name"] in fields and fields[retry["name"]].get("type") != retry["type"]:
            raise ValueError(contract.text("input_errors", "checklist"))
        if not selectors and operations == ["open"] and fields.keys() <= {"action", "path", retry["name"]}:
            continue
        if (len(selectors) != 1 or not selectors.issubset(form["required"])
                or {"revision", "path"}.intersection(fields)):
            raise ValueError(contract.text("input_errors", "checklist"))
        key = next(iter(selectors))
        choices = indices if key == "index" else ids
        if not choices or fields[key].get("enum") != choices:
            raise ValueError(contract.text("input_errors", "checklist"))


def check_request(turn, request, *, recorded=None):
    mapping = turn["input_map"]
    messages = request["messages"]
    if "native_prefix_chars" in request and request["native_prefix_chars"] != native_prefix(mapping):
        raise ValueError(contract.text("input_errors", "bounds"))
    if "tools" not in request or "response_format" in request:
        raise ValueError(contract.text("input_errors", "grammar"))
    channel = "native"
    definitions = request["tools"]
    names = [tool["function"]["name"] for tool in definitions]
    if recorded is None:
        expected_tail = resident_tail_tools(names, turn.get("tool_sources", {}))
    else:
        expected_tail = recorded.get("native_tail_tools", [])
    if request.get("native_tail_tools", []) != expected_tail:
        raise ValueError(contract.text("input_errors", "tail"))
    choices = mapping["state"].get("checklist_choices", [])
    indices = [b["index"] for b in choices]
    schema = next((t["function"]["parameters"] for t in definitions if t["function"]["name"] == "checklist"), {})
    enum = schema.get("properties", {}).get("index", {}).get("enum", [])
    if enum != indices or len(indices) != len(set(indices)):
        raise ValueError(contract.text("input_errors", "checklist"))
    if recorded is None:
        check_method_selectors(schema, indices, mapping["state"].get("checklist_search_hits", ()))
    pending = mapping["state"].get("pending_operations")
    references = turn.get("tool_references", {})
    if pending and (set(names) | references.keys()).intersection(contract.completion_policy()["terminal"]):
        raise ValueError(contract.text("input_errors", "grammar"))
    if "tool_directory" in mapping["state"]:
        directory = mapping["state"]["tool_directory"]
        selection_grant = recorded is None and any(
            reason["kind"] in ("selected", "entry_selection")
            for reasons in turn.get("tool_sources", {}).values() for reason in reasons)
        if (selection_grant or references.keys() & set(names) or len(directory) != len(set(directory))
                or set(directory) - references.keys() or set(turn.get("tool_sources", {})) != set(names)
                or any(not any(r["kind"] == "lookup_reference" for r in references[name])
                       for name in references.keys() - set(directory))):
            raise ValueError(contract.text("input_errors", "directory"))
    audit = memory_bindings(turn)
    shown = audit.get("shown", [])
    check_memory_selection(audit, definitions, recorded=recorded)
    check_memory_records(shown, messages, mapping, recorded=recorded)
    if any("index" in hit for hit in shown):
        slots = [hit.get("index") for hit in shown]
        archive = next((t["function"]["parameters"] for t in definitions
                        if t["function"]["name"] == "memory"), {})
        menus = [f["properties"]["index"].get("enum") for f in archive.get("anyOf", [archive])
                 if f.get("required") == ["action", "index"]]
        if slots != list(range(1, len(shown) + 1)) or (recorded is None and menus != [slots]):
            raise ValueError(contract.text("input_errors", "archive"))
    if mapping["state"]["channel"] != channel or names != turn["offered"] or len(names) != len(set(names)):
        raise ValueError(contract.text("input_errors", "definitions", channel=channel))
    check(messages, mapping, channel, recorded=recorded)
