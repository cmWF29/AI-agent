"""Separate authored meanings from archived provider and Todo protocol bytes."""

from hive_policy import policy

from . import _contract as contract


def memory_identity():
    """Version the projection independently from the embedding model and journal."""
    return contract.fingerprint(dict(
        format="timestamped-ranges-with-full-public-fields-and-nul-safe-postings", width=policy.recall.digest_chars,
        readbacks=contract.input_policy()["memory_readbacks"],
        boundaries=contract.input_policy()["memory_passage_boundaries"],
        preview=contract.input_policy()["receipt_preview"], flags=contract.input_policy()["receipt_flags"],
        receipt=policy.recall.receipt_preview_chars, batch=policy.recall.batch_preview_chars,
        source=policy.recall.receipt_source_chars, labels=contract.section("memory_labels"),
        result=contract.section("recall")["memory_result"], knowledge=contract.section("knowledge")["source"]))


def join(values):
    return "\n".join(x for x in values if x and x.strip())


def _method_fields(name):
    return contract.input_policy()["receipt_preview"]["methods"].get((name or "").partition(".")[0])


def _recall_arguments(name, arguments):
    if method := _method_fields(name):
        if not isinstance(arguments, dict):
            return {}
        return {key: value for key, value in arguments.items() if key not in method["body_arguments"]}
    return arguments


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


def previous_practice(turn):
    """A transport retry can preserve the frame before its first answered decision."""
    return turn.get("previous_in_frame") or next(
        (link["source"] for link in turn.get("dependencies", ()) if link["kind"] == "retry"), None)


def replayed_input(turn, part):
    if part.get("speaker"):
        return True
    previous = previous_practice(turn)
    kind = part["kind"]
    if kind in ("input", "received"):
        return bool(previous) or turn.get("input_kind") in ("resume", "retry")
    if previous and part.get("number") and part["number"] < previous:
        return True
    if kind not in ("result", "evidence") or part.get("ok") is False:
        return False
    if part.get("process") or part.get("command_ref"):
        return False
    readbacks = contract.input_policy()["memory_readbacks"]
    operation = part.get("operation") or part.get("name") or ""
    reader = (part.get("name") or operation).partition(".")[0]
    action = (part.get("arguments") or {}).get("action")
    return (reader in readbacks["readers"] or operation in readbacks["operations"]
            or (action is not None and f"{reader}.{action}" in readbacks["operations"]))


def assignment_text(part, raw):
    if part.get("authored"):
        return "\n".join(raw[s["start"]:s["start"]+s["length"]] for s in part["authored"])
    if part["kind"] == "assignment" or (part["kind"] == "input" and part.get("number")):
        return ""
    return raw


def entry_trigger(text, part, *, step=False, reflection=False):
    """Use only the field that opens this frame, in original character coordinates."""
    scope = "reflection" if reflection else "step" if step else "child" if part.get("number") else "root"
    field = contract.input_policy()["recall_assignment_fields"][scope]
    if scope == "root" and not part.get("authored"):
        return text[:part["length"]]
    return "\n".join(text[s["start"]:s["start"] + s["length"]]
                     for s in part.get("authored") or () if s["field"] == field)


def current_assignment(frame, text, part):
    """Use the goal supplied to this run and its current question, in original coordinates."""
    step = frame.get("step_method")
    work = entry_trigger(text, part, step=step, reflection=frame.get("reflection"))
    if step:
        goal = contract.input_policy()["recall_assignment_fields"]["child"]
        span = next((s for s in part.get("authored", ()) if s["field"] == goal), None)
        if span:
            yield text[span["start"]:span["start"] + span["length"]]
    yield work


def bounded_fragments(fragments):
    """Share the query budget among returns or between work and its rejection."""
    work = [r for r in fragments if r["origin"] == "assignment"]
    events = fragments[len(work):]
    gap = len("\n\n")
    # Under very small limits keep the first fragments in order.
    groups = (work, events)
    if policy.recall.query_chars < len(fragments) * (gap + 1) - gap:
        keep = (policy.recall.query_chars + gap) // (gap + 1)
        groups = (fragments[:keep],)
    costs = [sum(len(r["query"]) + gap for r in group) for group in groups]
    result = []
    for group, budget in zip(groups, _shares(costs, policy.recall.query_chars + gap)):
        sizes = _shares([len(r["query"]) for r in group], max(0, budget - gap * len(group)))
        for row, size in zip(group, sizes):
            if not size:
                continue
            if size < len(row["query"]):
                text = row["query"]
                value = (text[:size] if size <= len(contract.text("memory_labels", "omitted"))
                         else _excerpt(text, size))
                row = dict(row, query=value, excerpted=True)
            result.append(row)
    return result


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


def retired_controls(turn):
    """Compare only the names recorded together in a single fitted request."""
    operations = turn.get("operation_names")
    return set(turn.get("offered") or ()).difference(operations) if operations is not None else set()


def _action_calls(turn, calls):
    """Keep retired recording-only controls out of operation and Memory projections."""
    retired = retired_controls(turn)
    return [item for item in calls or () if isinstance(item, dict)
            and isinstance(fn := item.get("function", item), dict)
            and (not isinstance(fn.get("name"), str) or fn["name"] not in retired)]


def submitted_decisions(turn):
    """Project accepted replies and submitted operations, preserving historical records."""
    if turn.get("return_text") is not None:
        yield turn["return_text"], ()
        return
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
            if not isinstance(envelope, dict) or "reply" not in envelope:
                continue
            text = envelope["reply"]
        yield text, _action_calls(turn, message.get("tool_calls"))


def _excerpt(value, limit):
    """Keep the start of a call and the end of a diagnostic, marking every gap."""
    if len(value) <= limit:
        return value
    marker = contract.text("memory_labels", "omitted")
    room = max(0, limit - len(marker))
    tail = room // 2
    return value[:room - tail] + marker[:limit] + value[len(value) - tail:]


def _shares(lengths, limit):
    """Distribute space equally, returning unused space from short fields."""
    sizes = [0] * len(lengths)
    for i, index in enumerate(sorted(range(len(lengths)), key=lengths.__getitem__)):
        sizes[index] = min(lengths[index], limit // (len(lengths) - i))
        limit -= sizes[index]
    return sizes


def _flat_value(value):
    if isinstance(value, list):
        return all(not isinstance(v, list) and _flat_value(v) for v in value)
    return type(value) in (int, float, bool) or value is None or contract.public_recall_text(value)


def _lookup_fields(receipt, arguments, data):
    """Historic offer lists can include readers and managers outside the returned ranks."""
    target = arguments.get("query", "").strip()
    collection = arguments.get("collection")
    forms = [item["name"] + "." + item["action"] for item in receipt.get("disclosed_actions", ())
             if target == item["name"] + "." + item["action"] or
             (collection == "manual" and target.split() == [item["name"], item["action"]])]
    if forms:
        yield "forms", forms
    elif collection == "tools" and target == "*":
        catalog = [name for key in ("controls", "direct", "discoverable", "actions")
                   for name in data.get(key, ()) if contract.public_recall_text(name)]
        if catalog:
            yield "catalog", catalog
    elif isinstance(data.get("matches"), list):
        matches = [item.get("checklist_id") or item.get("candidate") for item in data["matches"]
                   if isinstance(item, dict)]
        if len(matches) == len(data["matches"]) and all(contract.public_recall_text(v) for v in matches):
            yield "matches", matches
    elif contracts := receipt.get("lookup_contracts"):
        names = receipt.get("offered", ())
        if set(names) == contracts.keys() and all(contract.public_recall_text(v) for v in names):
            yield "matches", names


def _preview_fields(receipt, arguments, data, raw):
    return _project_fields(receipt, arguments, data, raw, compact=True)


def _project_fields(receipt, arguments, data, raw, *, compact):
    """Project structured fields only. A receipt header, model claim or tool guide is never parsed."""
    spec = contract.input_policy()["receipt_preview"]
    name = receipt.get("name") or (receipt.get("operation") or "").partition(".")[0]
    omit = spec["omitted_arguments"].get(name, ()) if compact else ()
    args = {k: v for k, v in _recall_arguments(name, arguments).items() if contract.public_recall_text(k)
            and k.casefold() not in spec["private_arguments"] and k not in omit and _flat_value(v)}
    if compact and args.get("path") and args["path"] == contract.publication(receipt).get("file"):
        del args["path"]
    if args:
        yield "arguments", args
    ok = contract.outcome(receipt)
    if ok is None:
        return
    if ok and replayed_input({}, dict(receipt, kind="result", name=name, arguments=arguments)):
        if (contract.result_attributes(receipt, data).get("matched") is False
                and contract.public_recall_text(data.get("observation"))):
            yield "result", data["observation"]
        return
    if ok and name == "means":
        if (arguments.get("collection") == "knowledge" and contract.public_recall_text(raw)
                and contract.result_attributes(receipt).get("matched") is False):
            yield "result", raw
        else:
            yield from _lookup_fields(receipt, arguments, data)
        return
    if method := _method_fields(name):
        if ok:
            fields = {k: data[k] for k in method["result_fields"] if k in data and _flat_value(data[k])}
            if fields:
                yield "result", fields
        else:
            error = data.get("error") or raw
            if error and contract.public_recall_text(error):
                yield "error", error
        return
    process = receipt.get("process") or name == "exec"
    if process:
        for key, label in (("out", "stdout"), ("err", "stderr")):
            if contract.public_recall_text(data.get(key)) and data[key]:
                yield label, data[key]
    if contract.public_recall_text(data.get("error")) and data["error"]:
        yield "error", data["error"]
    if data and not process:
        fields = {k: data[k] for k in spec["result_fields"] if k in data and _flat_value(data[k])
                  and k not in contract.result_attributes(receipt, data)}
        for k in ("items", "files", "content"):
            if k in spec["result_fields"] and isinstance(data.get(k), list) and k not in fields:
                values = [{key: item[key] for key in spec["list_fields"] if key in item and _flat_value(item[key])}
                          for item in data[k] if isinstance(item, dict)]
                if values and all(values):
                    fields[k] = values
        if fields:
            yield "result", fields
    elif raw and contract.public_recall_text(raw):
        yield "result" if ok else "error", raw


def public_receipt_fields(receipt, arguments, raw):
    """Keep public argument and result addresses independent of vector preview layout."""
    data, literal = _body(raw)
    fields = dict(_project_fields(receipt, arguments, data, literal, compact=False))
    fields["operation"] = receipt.get("operation") or receipt["name"]
    fields["status"] = contract.status_fields(receipt)
    details = {**contract.publication(receipt, data), **contract.result_attributes(receipt, data)}
    code = receipt.get("process_code", data.get("code"))
    if type(code) in (str, int):
        details["code"] = code
    if type(data.get("errno")) is int:
        details["errno"] = data["errno"]
    if receipt.get("process"):
        fields["status"]["process"] = True
    if type(receipt.get("dropped_chars")) is int:
        details["dropped_chars"] = receipt["dropped_chars"]
    if details:
        fields["details"] = {k: v for k, v in details.items() if _flat_value(v)}
    return fields


def _body(raw):
    if raw:
        try:
            value = contract.codec().loads(raw)
        except (ValueError, RecursionError):
            return {}, raw
        if isinstance(value, dict):
            return value, None
        if not _flat_value(value):
            return {}, None
    return {}, raw


def _outcome_details(receipt, data, process):
    details = []
    code = receipt.get("process_code", data.get("code"))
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
    return details


def _return_values(value, fields):
    """Keep only public payload values, ignoring enclosing receipt and paging fields."""
    if isinstance(value, dict):
        for key in fields:
            if key in value:
                yield from _return_values(value[key], fields)
    elif isinstance(value, list):
        for item in value:
            yield from _return_values(item, fields)
    elif contract.public_recall_text(value):
        yield value
    elif type(value) in (int, float, bool):
        yield field_text(value)


def _return_body(receipt, raw):
    """Read bindings from the returned revision, never from the current catalog or displayed headings."""
    if contract.outcome(receipt) is True:
        preview = receipt.get("recall_preview") or {}
        source = preview.get("result") or preview.get("knowledge")
        if source:
            if source["digest"] != receipt["ref"]["digest"]:
                return {}, None
            return {}, join(raw[s["start"]:s["start"] + s["length"]] for s in source["sources"])
        if receipt.get("operation") == "means.tools":
            if actions := receipt.get("disclosed_actions"):
                return {}, join(item["name"] + "." + item["action"] for item in actions)
            if contracts := receipt.get("lookup_contracts"):
                return {}, join(name for name in receipt.get("offered", ()) if name in contracts)
        if receipt.get("operation") in ("checklist.open", contract.completion_policy()["collection"]):
            # Older recordings cannot identify authored ranges in the rendered method or run.
            return {}, None
    return _body(raw)


def return_query(receipt, raw):
    """Use the public result before fitting. Never read a call, header or saved argument preview."""
    data, literal = _return_body(receipt, raw)
    spec = contract.input_policy()["recall_result_fields"]
    values = []
    if contract.public_recall_text(literal):
        values.append(literal)
    for key in spec["by_operation"].get(receipt.get("operation"), spec["body"]):
        if key not in data:
            continue
        value = data[key]
        if key == "checklists" and isinstance(value, dict):
            # The list result uses the method ID as the key of each returned address.
            value = [part for pair in value.items() for part in pair]
        values.append(join(_return_values(value, spec["item"])))
    outcome = contract.outcome(receipt)
    if outcome is False:
        values.append(contract.text("recall", "selector_failure"))
    elif outcome is None:
        values.append(contract.text("recall", "selector_unknown"))
    values.extend(_outcome_details(receipt, data, receipt.get("process") or receipt.get("name") == "exec"))
    values = [v for v in values if contract.public_recall_text(v) and v.strip()]
    space = policy.recall.receipt_preview_chars
    values = values[:(space + 1) // 2]
    sizes = _shares([len(v) for v in values], space - len(values) + 1)
    return join(v[:size] if size <= len(contract.text("memory_labels", "omitted")) else _excerpt(v, size)
                for v, size in zip(values, sizes))


def field_text(value):
    return value if isinstance(value, str) else contract.codec().dumps(value, ensure_ascii=False, separators=(",", ":"))


def project_receipts(rows):
    """Share one preview across retrieval, selector evidence and the selected quote."""
    layouts = []
    costs = []
    separator = " · "
    for row in rows:
        fields = row.get("preview", {})
        overhead = sum(len(separator + contract.text("memory_labels", k, value="")) for k in fields)
        costs.append(min(policy.recall.receipt_preview_chars, overhead + sum(map(len, fields.values()))))
        layouts.append((fields, overhead))
    for row, (fields, overhead), space in zip(rows, layouts, _shares(costs, policy.recall.batch_preview_chars)):
        extra, passages = {}, {}
        limits = _shares([len(v) for v in fields.values()], max(0, space - overhead))
        for (key, text), limit in zip(fields.items(), limits):
            value = row["fields"][key]
            if len(text) <= limit and len(text) <= policy.recall.digest_chars:
                extra[key] = text
            elif isinstance(value, dict):
                for field, item in value.items():
                    passages[key + "." + field] = field_text(item)
            else:
                passages[key] = field_text(value)
        suffix = "".join(separator + contract.text("memory_labels", key, value=value) for key, value in extra.items())
        yield dict(row, suffix=suffix, indexed=row["retrieval"] + suffix, passages=passages)


def memory_receipt(row, position):
    """Only automatic history uses a local position in place of the Archive key."""
    label = contract.text("recall", "memory_result", position=position, name=row["operation"], status=row["status"])
    return " · ".join([label, *row["details"]]) + row["suffix"]


def receipt_fact(key, receipt, raw=None, *, arguments=None):
    """Status comes from the receipt. Public fields may explain it, never override it."""
    name = receipt.get("operation") or receipt.get("name") or contract.text("memory_labels", "unnamed_tool")
    ok = contract.outcome(receipt)
    process = receipt.get("process") or name == "exec"
    state = "success" if ok is True else "failure" if ok is False else "unknown"
    if process and ok is True:
        state = "process_returned"
    status = contract.text("memory_labels", state)
    invocation = receipt.get("invocation") or key
    label = contract.text("memory_labels", "receipt", name=name, invocation=invocation, status=status)
    data, literal = _body(raw)
    details = _outcome_details(receipt, data, process)
    args = arguments if arguments is not None else receipt.get("visible_args", {})
    fields = dict(_preview_fields(receipt, args, data, literal))
    preview = {k: contract.codec().dumps(v, ensure_ascii=False, separators=(",", ":")) for k, v in fields.items()}
    return dict(invocation=invocation, operation=name, status=status, details=details,
                receipt=" · ".join([label, *details]), ok=ok,
                retrieval=" ".join([name, status, *details]), preview=preview, fields=fields)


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
                     contract.result_attributes(receipt).get("matched") is False or
                     not replayed_input(turn, dict(receipt, kind="result", name=name))):
            yield key, receipt


def call_names(items):
    for item in items:
        if isinstance(item, dict):
            function = item.get("function") or item
            if isinstance(function, dict) and function.get("name"):
                yield str(function["name"])


def submitted_calls(turn):
    if turn.get("tool_calls"):
        return _action_calls(turn, turn["tool_calls"])
    return [item for _, items in submitted_decisions(turn) for item in items]


def tool_record(turn, effects=()):
    """Project only the originating turn. Never derive a receipt from a submitted call."""
    if not any(key in turn for key in ("observations", "tool_calls", "messages")):
        return contract.text("recall", "memory_unavailable")
    calls = submitted_calls(turn)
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


def authored_inputs(turn, parts, *, visible_briefs=()):
    for key, text, spans in mapped_inputs(turn, parts):
        if not key.endswith(".user"):
            continue
        for part, start, raw in sections(text, spans):
            if part["kind"] not in ("input", "assignment", "done", "received") or replayed_input(turn, part):
                continue
            if part["kind"] == "input" and (turn.get("destination") in visible_briefs
                                             or part.get("assignment_source") in visible_briefs):
                # A Checklist step contributes its own instruction independently of its shared background.
                steps = [span for span in part.get("authored", ()) if span["field"] == "step"]
                if not steps:
                    continue
                part = dict(part, authored=steps)
            if part["kind"] in ("done", "received") and part.get("authored_chars") is not None:
                raw = raw[:part["authored_chars"]]
            value = assignment_text(part, raw)
            if value.strip():
                yield part, value


def user_message(turn):
    """The opening root owns the full admitted message, including ranges outside the fitted request."""
    todo = turn.get("todo") or {}
    if turn.get("input_kind") == "user" and todo.get("role") == "root" and isinstance(todo.get("goal"), str):
        return todo["goal"]
    return ""


def digests(turn, parts, limit, *, effects=()):
    """One compressed record per practice: authored input, model decision and receipt status."""
    result = dict(input="", output="", decision="", source={}, calls_only=False, retrieval={})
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
        words = [row.get("indexed", row["retrieval"]) for row in effects]
        result["retrieval"]["output"] = join(words) if words else clip(join(pieces), limit)
    return result


def memory_input(turn, parts):
    """Only the opening request owns its authored fields. A repeated brief owns just its new question."""
    if previous_practice(turn) or turn.get("input_kind") in ("resume", "retry", "reflection"):
        return
    if raw := user_message(turn):
        return "user_input", raw
    visible = {p["assignment_source"] for p in turn.get("input_map", {}).get("parts", ())
               if p.get("assignment_source")}
    if turn.get("todo", {}).get("role") == "step" and turn.get("destination"):
        # The issuing checklist.run owns the four shared arguments.
        visible.add(turn["destination"])
    for part, text in authored_inputs(turn, parts, visible_briefs=visible):
        if part["kind"] == "input":
            return digest_source(part)["origin"], text


def public_reply(turn):
    """A native call's commentary, copied receipt and private reasoning are not a reply."""
    if turn.get("status") == "done":
        return join(text for text, calls in submitted_decisions(turn)
                    if not calls and contract.public_recall_text(text))
    return ""
