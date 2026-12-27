"""Step a private copy of the stack at a recorded pre-inference revision."""

from hive_policy import policy, project_record_path
import asyncio
from collections import Counter
from copy import deepcopy
from threading import Lock, Timer

from . import _compare, _completion, _context, _contract, _execute, _frames, _journal
from . import _graph, _inputs, _label_tree, _recall, _replay, _schema


def earlier_ticket(ctx, ticket, prior):
    """Recover the creation record and only the proven prefix of an older ticket."""
    history = ticket.get("history")
    if not isinstance(history, list) or not history or not isinstance(history[0], dict):
        return None
    created = history[0]
    if (created.get("event") != "created" or created.get("to") != ticket["id"]
            or not created.get("text") or not created.get("at")):
        return None
    count = 1
    # Only a matching receipt can extend the prefix past creation.
    for turn in prior:
        for receipt in turn.get("observations", {}).values():
            if receipt["name"] != "ticket_note" or _contract.outcome(receipt) is not True:
                continue
            result = ctx.codec.loads(_context.resolve(ctx, receipt["ref"]))
            index = result["history_count"]
            if (result["ticket"] != ticket["id"] or result["project"] != ticket["project"] or type(index) is not int
                    or not 0 < index <= len(history) or not isinstance(history[index-1], dict)
                    or history[index-1].get("event") != "note" or history[index-1].get("text") != result["note"]):
                return None
            count = max(count, index)
    return dict(id=ticket["id"], project=ticket["project"], pm=ticket["pm"], status="running",
                title=created["text"], created=created["at"],
                updated=history[count-1]["at"], history=history[:count])


def checkpoint_ticket(ctx, log, ticket, prior):
    saved = log.read("ticket")
    try:
        if saved:
            state = saved["state"]
            if type(state["count"]) is not int or state["count"] < 0:
                return None
            row = dict(state["record"], history=[saved[str(i)] for i in range(state["count"])])
        else:
            row = earlier_ticket(ctx, ticket, prior)
        if (not row or row.get("frozen") or row.get("status") == "closed"
                or any(row[k] != ticket[k] for k in ("id", "project", "pm"))):
            return None
        ctx.api.structures.validate("Ticket", row, "checkpoint.ticket")
    except (KeyError, TypeError, ValueError, OverflowError, OSError, ctx.ApiError):
        return None
    return row


def legacy_input(ticket, log, rec, recorded):
    """Use only the old revision's ticket options, assigned goals and committed deliveries."""
    options = (ticket or {}).get("meta") or {}
    roots = [t for t in (*rec["practices"], recorded) if t.get("input_kind") == "user"]
    if not roots or type(options.get("note_responses")) is not bool or any(
            not isinstance(t.get("todo", {}).get("goal"), str) for t in roots):
        raise ValueError("The checkpoint lacks the original request or its recorded options.")
    meta = dict(request=roots[0]["todo"]["goal"], request_number=roots[-1]["practice_id"],
                practice_seq=recorded["practice_id"], search_seq=last_search(rec),
                llm_profile=recorded["model_profile"], todo_owner=True, note_responses=options["note_responses"],
                before_done=options.get("before_done", []), tool_access=options.get("tool_access"))
    messages = [dict(kind="human", content=t["todo"]["goal"], root_round=t["practice_id"]) for t in roots[1:]]
    messages.extend(log.read("delivery").values())
    messages.sort(key=lambda m: m.get("root_round") or m["practice"])
    rec.update(meta=meta, messages=messages)
    return _replay.legacy_preparation(recorded)


def restore(ctx, payload):
    bound = _replay.bound_session(ctx, payload)
    ticket, head = bound["ticket"], bound["value"]
    number = payload["number"]
    ref = head.get("journal")
    if not ref:
        raise ValueError("No versioned checkpoint for this ticket.")
    current = ctx.storage.journal("agent/logs", ref)
    responded = current.first_revision("practice", number)
    if not responded or responded <= 1:
        raise ValueError("Select a recorded decision with a committed input.")

    def at(revision):
        return ctx.storage.journal("agent/logs", dict(id=ref["id"], revision=revision))

    # Only the first answer supplies a wire path. Later tool receipts, memory
    # summaries and child returns must never enter this decision.
    recorded = at(responded).read("practice", number)[str(number)]
    revision = responded - 1
    log = at(revision)
    state = _journal.prepared(log, recorded)
    rec = {k: head[k] for k in ("id", "project", "ticket", "kind")}
    rec.update(sources=log.read("source"), practices=list(_journal.Practices(log, {})), todos=[])
    prior = rec["practices"]
    if [p["practice_id"] for p in prior] != list(range(1, number)):
        raise ValueError("The checkpoint has no continuous practice prefix.")
    record = checkpoint_ticket(ctx, log, ticket, prior)
    rows = log.read("frame")
    if state:
        checkpoint = state["journal"]
        depth = checkpoint["depth"]
        if (checkpoint["revision"] != revision or depth < 1
                or checkpoint.get("last") != (number - 1 or None)):
            raise ValueError("The prepared decision belongs to a different checkpoint.")
        inbox = log.read("inbox")
        cursor = inbox.pop("cursor")
        meta = dict(state["meta"], request=inbox.pop("request"))
        deliveries = log.read("delivery")
        if inbox.keys() & deliveries.keys() or len(inbox) + len(deliveries) != cursor["count"]:
            raise ValueError("The checkpoint conversation is incomplete.")
        messages = {**inbox, **deliveries}
        rec.update(meta=meta, messages=[messages[str(index)] for index in range(cursor["count"])])
        turn = state["turn"]
    else:
        turn = legacy_input(record, log, rec, recorded)
        active = [int(i) for i, f in rows.items() if _frames.pending_request(f, number)]
        if len(active) != 1:
            raise ValueError("No unique waiting frame for the recorded decision.")
        depth = active[0] + 1
    rec["stack"] = [rows[str(i)] for i in range(depth)]
    if (not _frames.pending_request(rec["stack"][-1], number)
            or not turn.get("input_ref") or not turn.get("input_map", {}).get("state")
            or f"input/{number}" not in rec["sources"]):
        raise ValueError("The saved stack does not match this decision. Cannot use the latest stack.")
    _execute.restore_progress(rec)
    pending = [] if turn.get("caller") else _execute.remaining(rec)
    if not payload.get("rebuild") and pending != turn["input_map"]["state"].get("pending_operations", []):
        raise ValueError("The recorded completion requirements disagree with their receipts. Rebuild this decision.")
    wires = _replay.wires(ctx, recorded, head["id"], [])
    archived = ctx.codec.loads(_context.resolve(ctx, turn["input_ref"]))
    if not isinstance(archived, dict) or not archived.get("messages"):
        raise ValueError("The selected decision has no readable archived input.")
    request = _compare._request(ctx, dict(wire=wires, exchange=payload["exchange"], edits=[], recorded=archived))
    return dict(revision=revision, rec=rec, first=turn, request=request, recorded=archived,
                ticket_path=bound["ticket_path"], ticket=record,
                preparation=state["preparation"] if state else None)


def last_search(rec):
    return max((int(key[7:]) for key in rec["sources"]
                if key.startswith("search/") and key[7:].isdigit()), default=0)


def reset_preparation(rec, turn, saved=None):
    """Rebuild the same practice without carrying its automatic search or grants."""
    _journal.restore_preparation(rec, rec["stack"][-1], turn, saved=saved)
    search = turn.get("retrieval", {}).get("search")
    if search is not None:
        rec["sources"].pop(f"search/{search}", None)
    rec["meta"]["search_seq"] = last_search(rec)


def amend(request, turn, prompt, note):
    if prompt or note:
        mapping = turn["input_map"]
        split = mapping.get("system_split")
        systems = request["messages"][:2 if split else 1]
        ends = dict(zip(mapping["system_order"], mapping["system_ends"]))
        body = "".join(m["content"] for m in systems)
        if any(m["role"] != "system" for m in systems) or not 0 <= ends["rules"] <= ends["notes"] <= len(body) == ends["guidance"]:
            raise ValueError("This recording has no reliable prompt boundaries.")
        for key, kind, extra in (("notes", "note", note), ("rules", "prompt", prompt)):
            if extra:
                offset = ends[key]
                addition = "\n" + _contract.text("recall", kind + "_variant", text=extra)
                body = body[:offset] + addition + body[offset:]
                for index in range(mapping["system_order"].index(key), len(mapping["system_ends"])):
                    mapping["system_ends"][index] += len(addition)
                if "state" in mapping:
                    mapping["state"][kind + "_override"] = True
        if split:
            boundary = mapping["system_ends"][mapping["system_order"].index(split)]
            systems[0]["content"], systems[1]["content"] = body[:boundary], body[boundary:]
        else:
            systems[0]["content"] = body


async def receipt_layout(ctx, request, turn, frame, layout):
    """Reorder only local receipts whose boundaries and submitted arguments are known."""
    if layout not in ("task_first", "native"):
        raise ValueError("Unknown receipt layout.")
    mapping = turn.get("input_map") or {}
    parts = mapping.get("parts") or []
    messages = request["messages"]
    user = 2 if mapping.get("system_split") else 1
    if mapping.get("message_parts") and any(m["role"] == "tool" for m in messages):
        if layout == "native":
            return None
        if request.get("response_format"):
            return "This input corrects an earlier submission."
        merged, sections = [], []
        for index, message in enumerate(messages[user:], user):
            role = message["role"]
            if role == "assistant":
                if message.get("content"):
                    return "The assistant also sent text."
                continue
            records = mapping["message_parts"].get(f"messages.{index}.{role}") or []
            if not records or any(p["kind"] not in ("input", "result", "return_guide", "memory_quote") for p in records):
                return "The recorded history includes a delegation or a paged result."
            merged.append(message["content"])
            sections.extend(records)
        messages[user:] = [dict(role="user", content="".join(merged))]
        mapping.pop("message_parts")
        mapping.update(parts=sections, history=[])
        return None
    if (len(messages) != user + 1 or messages[user]["role"] != "user" or len(parts) < 3
            or [p["kind"] for p in parts[-2:]] != ["return_guide", "input"]
            or request.get("response_format")):
        return "No separate local results to move."
    text = messages[user]["content"]
    pages, start = [], 0
    for section in parts[:-2]:
        part = section.get("original", section)
        if part["kind"] != "result" or (section["kind"] == "pointer" and not part.get("same_content")):
            return "This input includes a non-local or paged result."
        index = next((i for i, row in enumerate(frame["results"])
                      if row["invocation"] == part.get("invocation")), None)
        if index is None:
            return "The recorded result has no matching invocation."
        item = frame["tools"][index]
        receipt = frame["results"][index]
        if receipt["invocation"] != part["invocation"] or item["name"] != part["name"]:
            raise ValueError("Recorded tool and receipt differ.")
        if layout == "native":
            if receipt.get("argument_ref"):
                archived = _context.resolve(ctx, receipt["argument_ref"])
                recorded = ctx.codec.loads(archived)
                if ctx.codec.dumps(recorded, sort_keys=True) != ctx.codec.dumps(item["arguments"], sort_keys=True):
                    raise ValueError("Stored call arguments differ from the checkpoint.")
            elif receipt.get("argument_source") or receipt.get("visible_args", {}) != item["arguments"]:
                return "Full call arguments could not be verified."
        end = start + section["length"]
        pages.append((section, part, item, text[start:end]))
        start = end
    task = text[start:]
    if not task.startswith("\n\n") or not task.endswith(frame["input"]) or sum(p["length"] for p in parts) != len(text):
        return "The recorded input has different section boundaries."
    task_map = [dict(parts[-2], length=parts[-2]["length"]-2), parts[-1]]
    if layout == "task_first":
        messages[user]["content"] = task[2:] + text[:start]
        mapping["parts"] = task_map + parts[:-2]
        return None
    additions, sources = [], {}
    for section, part, item, page in pages:
        function = (dict(name="next_page", arguments={}) if item.get("continued_from")
                    else dict(name=item["name"], arguments=item["arguments"]))
        call = dict(id=part["invocation"], type="function", function=function)
        if section.get("submitted_chars"):
            end = section["prefix"]
            size = section["submitted_chars"]
            page = page[:end-size] + page[end:]
            section = dict(section, prefix=end-size, length=len(page))
            del section["submitted_chars"]
        additions.append(dict(role="assistant", content="", tool_calls=[call]))
        sources[f"messages.{len(messages)+len(additions)}.tool"] = section
        additions.append(dict(role="tool", tool_call_id=part["invocation"], tool_name=item["name"], content=page))
    candidate = [*messages[:user], dict(messages[user], content=task[2:]), *additions]
    measure = dict(messages=candidate, tools=request["tools"], llm_profile=request.get("llm_profile", "pc"))
    size = await ctx.api.acall("llm.input_size", measure, caller=None)
    window = turn.get("window") or {}
    capacity = size.get("capacity") or window.get("capacity") or request.get("replay_request", {}).get("options", {}).get("num_ctx")
    if not size.get("ok") or not capacity:
        return "The local context budget is unavailable."
    used = size.get("input_tokens")
    if used is None:
        used = _context.estimate(ctx.codec.dumps(measure, ensure_ascii=False))
    reserve = window.get("reserved") or _contract.output_reserve(capacity)
    if capacity - used < max(1, reserve):
        return "The native call would use the reply reserve."
    turn["window"] = dict(window, capacity=capacity, input_tokens=used, exact=False)
    if "output_tokens" in request:
        request["output_tokens"] = min(request["output_tokens"], capacity-used)
        turn["window"]["output_tokens"] = request["output_tokens"]
        if "replay_request" in request:
            request["replay_request"]["options"]["num_predict"] = request["output_tokens"]
    messages[:] = candidate
    mapping.update(parts=task_map, tool_parts=sources, message_parts={k: [p] for k, p in sources.items()})
    return None


def recorded_files(turns):
    for turn in reversed(turns):
        if any(r["ok"] and r["name"] == "publish" for r in turn.get("observations", {}).values()):
            return None
        if turn.get("input_kind") == "user":
            if turn.get("file_error"):
                return None
            items = turn.get("file_listing", [])
            return items if turn.get("file_count") == len(items) else None
    return None


_GRAMMAR_KEYS = frozenset((
    "type", "properties", "required", "items", "additionalProperties", "anyOf", "oneOf",
    "allOf", "enum", "const", "minProperties", "maxProperties", "minItems", "maxItems",
    "minLength", "maxLength", "pattern", "minimum", "maximum", "exclusiveMinimum",
    "exclusiveMaximum", "format",
))


def _grammar(schema):
    if not isinstance(schema, dict):
        return schema
    result = {}
    for key, value in schema.items():
        if key not in _GRAMMAR_KEYS:
            continue
        if key == "properties":
            value = {name: _grammar(field) for name, field in value.items()}
        elif key == "items":
            value = _grammar(value)
        elif key in ("anyOf", "oneOf", "allOf"):
            value = [_grammar(branch) for branch in value]
        result[key] = value
    return result


def restored_read(ctx, saved, request, model):
    calls = saved["calls"]
    if (saved["state"] != "ready" or not saved.get("rebuilt") or saved.get("text")
            or saved["finish"] != "tool_calls" or len(calls) != 1 or saved.get("phase")
            or saved.get("layout") or saved.get("diagnostic")):
        raise ValueError("Select a pending, unedited Checklist open from a rebuilt checkpoint.")
    call = calls[0]
    fn = call["function"]
    args = fn["arguments"]
    if isinstance(args, str):
        args = ctx.codec.loads(args)
    if (call.get("type") != "function" or fn["name"] != "checklist" or not isinstance(args, dict)
            or args.get("action") != "open" or not isinstance(call.get("id"), str)):
        raise ValueError("Only a read-only Checklist open can be restored.")
    original = saved["request"]
    if original.get("model", model) != model:
        raise ValueError("The saved model differs from the selected model.")
    messages = request["messages"]
    recorded = original["messages"]
    if "system" in original:
        recorded = [dict(role="system", content=original["system"]), *recorded]
    if recorded != messages:
        position = next((i for i, pair in enumerate(zip(recorded, messages), 1) if pair[0] != pair[1]), None)
        raise ValueError(f"The checkpoint input changed at message {position or 'count'}. No operation ran.")

    def definition(tool):
        fn = tool if "input_schema" in tool else tool["function"]
        schema = fn["input_schema"] if "input_schema" in fn else fn.get("parameters") or {"type": "object"}
        # Other descriptions can name the previous private workspace.
        return fn["name"], schema, fn.get("description") if fn["name"] == "checklist" else None

    def offered_tools(payload):
        if payload.get("tools"):
            return payload["tools"]
        fmt = payload.get("response_format")
        schema = fmt["json_schema"]["schema"] if fmt else payload.get("format")
        if not schema:
            return None
        try:
            return _schema.correction_tools(schema)
        except (KeyError, TypeError, ValueError):
            return None

    original_tools, current_tools = offered_tools(original), offered_tools(request)
    if original_tools is not None and current_tools is not None:
        if list(map(definition, original_tools)) != list(map(definition, current_tools)):
            raise ValueError("The offered tools or their schemas have changed.")
    elif original.get("format") and request.get("response_format"):
        grammar = _grammar(request["response_format"]["json_schema"]["schema"])
        if original["format"] != grammar:
            raise ValueError("The offered tools or their schemas have changed.")
    else:
        raise ValueError("This recording has no comparable decision contract.")
    read = dict(type="function", id=call["id"], function=dict(name="checklist", arguments=fn["arguments"]))
    return dict(content="", tool_calls=[read], finish="tool_calls", usage=saved.get("usage"))

class Branch:
    def __init__(self, ctx, payload):
        checkpoint = restore(ctx, payload)
        self.revision = checkpoint["revision"]
        self.rec, self.first = checkpoint["rec"], checkpoint["first"]
        self.request, self.recorded = checkpoint["request"], checkpoint["recorded"]
        self.preparation = checkpoint["preparation"]
        self.ticket_path, record = checkpoint["ticket_path"], checkpoint["ticket"]
        self.source = (payload["id"], payload["number"], payload["exchange"])
        self.policy = payload["execution"]
        self.prompts = payload["prompts"]
        self.prompt = payload.get("prompt") or ""
        self.note = payload.get("note") or ""
        self.texts = {}
        self.archive_id = ctx.storage.journal("agent/logs").uid
        self.vectors = {}
        self.step = 0
        _compare.target(ctx, payload, self.request)
        self.profile = self.request["llm_profile"]
        self.rec["meta"]["llm_profile"] = self.first["model_profile"] = self.profile
        self.model = self.request.get("replay_request", {}).get("model") or _context.model_config(ctx, self.request).get("model")
        self.layout = payload.get("layout") or ""
        self.rebuild = bool(payload.get("rebuild"))
        self.selector_think = payload.get("selector_think")
        self.note_responses = payload.get("note_responses")
        if self.note_responses and not self.rebuild:
            raise ValueError("Note responses require a checkpoint rebuild.")
        if self.rec["meta"]["note_responses"]:
            if self.note_responses is False and not self.rebuild:
                raise ValueError("Changing the recorded Note response contract requires a rebuild.")
            if self.note_responses is None:
                self.note_responses = True
        self.phase = "practice" if payload.get("learn") else None
        if self.phase and (not self.rebuild or self.layout or self.note or self.prompt):
            raise ValueError("Learning requires an unedited checkpoint rebuild.")
        if not self.rebuild:
            amend(self.request, self.first, self.prompt, self.note)
        elif payload["exchange"] != 0:
            raise ValueError("Rebuild starts at the first model request of this decision.")
        inventory = recorded_files([*self.rec["practices"], self.first])
        project, ticket = self.rec["project"], self.rec["ticket"]
        project_path = project_record_path(ctx.cfg, project)
        project_row = _execute.read(ctx, "agent/projects", project_path)
        if project_row.get("id") != project:
            raise ValueError("The checkpoint project is missing.")
        sources = ((module, path) for module, paths in self.policy["checkpoint_sources"].items() for path in paths)
        self.space = ctx.storage.fork_workspace(ticket, inventory, sources=sources)
        try:
            with self.space.activate():
                _execute.call(ctx, "store.write", module="agent/projects", path=project_path,
                              value=dict(project_row, root="", archived=False))
                if record is None:
                    self.rec["ticket_unavailable"] = True
                else:
                    _execute.call(ctx, "store.write", module="agent/tickets", path=self.ticket_path, value=record)
        except BaseException:
            self.space.close()
            raise

    def reflect(self, ctx):
        key = _contract.text("recall", "reflection_method")
        _, rows = _label_tree.snapshot(ctx)
        if key not in rows:
            raise ValueError("The reflection Checklist is absent from the private library.")
        method = rows[key]
        turns = [t for t in self.rec["practices"] if t["practice_id"] >= self.source[1]]
        receipts = Counter((obs["name"], _contract.outcome(obs)) for turn in turns for obs in turn.get("observations", {}).values())
        text, spans = _contract.annotated("recall", "reflection_input", {"overview", "steps"}, method=key,
                              first=self.source[1], last=self.rec["meta"]["practice_seq"],
                              operations=dict(Counter(t.get("operation", "") for t in turns)),
                              accepted={name: n for (name, ok), n in receipts.items() if ok},
                              failed={name: n for (name, ok), n in receipts.items() if ok is False},
                              unconfirmed={name: n for (name, ok), n in receipts.items() if ok is None},
                              overview=method["overview"],
                              steps="\n".join("  " * depth + item["step"] for item, depth in _label_tree.steps(method)))
        self.rec["meta"]["before_done"] = []
        _completion.reset(self.rec["meta"])
        frame = _frames.create(dict(input=text, tools=[], authored=spans))
        frame["reflection"] = True
        self.rec["stack"] = [frame]
        _execute.next_action(ctx, self.rec)
        self.phase = "reflection"

    async def decision(self, ctx, saved=None):
        rec = self.rec
        frame = rec["stack"][-1]
        inventory = None
        if saved is not None and type(saved.get("prepared_at")) not in (int, float):
            raise ValueError("The saved step needs its recorded preparation time.")
        if saved is not None and (self.note_responses or saved.get("note_responses_enabled")):
            raise ValueError("A saved Checklist read cannot restore a Note response experiment.")
        if saved is not None and saved.get("note_responses_enabled") is False:
            self.note_responses = False
        if saved is not None and (not self.rebuild or self.prompt or self.note or self.layout or self.phase
                or self.step or saved["step"] != 1 or saved["revision"] != self.revision
                or saved["number"] != self.source[1] or saved["target_profile"] != self.profile
                or saved["path"] != frame["path"]):
            raise ValueError("The saved decision does not match this checkpoint and profile.")
        if self.first and self.rebuild:
            reset_preparation(rec, self.first, self.preparation)
            inventory = {k: self.first[k] for k in ("file_count", "file_error", "file_listing") if k in self.first}
            number = self.first["practice_id"]
            _frames.rewind_request(frame, number)
            rec["meta"]["practice_seq"] = number - 1
            self.first = self.request = None
        if self.first:
            turn, request = self.first, self.request
            session = await _execute.environment(ctx, rec, self.policy, turn["practice_id"])
            self.first = self.request = None
        else:
            turn = _execute.new_turn(rec, frame)
            turn["timings_ms"] = dict(tools=0)
            session = await _execute.environment(ctx, rec, self.policy, turn["practice_id"])
            if _context.model_config(ctx, session).get("model") != self.model:
                raise ValueError("The selected model changed during this fork.")
            request = await _execute.prepare(ctx, rec, turn, frame, session, prompt=self.prompt,
                                             note_responses=bool(self.note_responses),
                                             extra_note=self.note, recorded_inventory=inventory,
                                             replay_time=saved["prepared_at"] if saved is not None else None)
        reason = await receipt_layout(ctx, request, turn, frame, self.layout) if self.layout else None
        applied = bool(self.layout) and not reason
        mapping = turn.get("input_map", {})
        if applied or (self.step == 0 and not self.rebuild):
            _inputs.check_request(turn, request, recorded=self.recorded if not self.rebuild else None)
        self.recorded = None
        if self.step == 0 or applied:
            _recall.record(ctx, turn, request)
        rec["meta"]["practice_seq"] = turn["practice_id"]
        rec["in_flight"] = turn
        if saved is not None:
            result = restored_read(ctx, saved, request, self.model)
        elif "replay_request" in request:
            result = await ctx.api.acall("llm.chat", request, caller=None)
        else:
            result = await _contract.run("todo-infer", request)
        wire = result.get("wire") or {}
        inputs = ctx.codec.loads(wire["request"]) if wire.get("request") else {}
        if not inputs.get("messages"):
            inputs = {k: v for k, v in request.items() if k != "replay_request"}
        row = dict(number=turn["practice_id"], depth=len(rec["stack"])-1, path=frame["path"],
                   request=inputs, text=result.get("content") or "", calls=deepcopy(result.get("tool_calls") or []),
                   receipts=[], finish=result.get("finish") or "", usage=result.get("usage"),
                   inference=wire.get("inference"), tool_sources=_replay.tool_sources(turn))
        if self.selector_think is not None:
            row["selector_think"] = self.selector_think
        if turn.get("started_at") is not None:
            row["prepared_at"] = turn["started_at"]
        if saved is not None:
            row.update(request=saved["request"], restored=True)
        if inventory is not None:
            row["rebuilt"] = True
        if self.note_responses is not None:
            row["note_responses_enabled"] = self.note_responses
        if self.note_responses:
            row["note_response_indices"] = list(turn.get("note_response_indices", ()))
            if turn.get("note_questions"):
                row["note_questions"] = dict(turn["note_questions"])
        for key in ("memory_lookup", "note_lookup", "tool_lookup"):
            if key in turn:
                row[key] = turn[key]
        candidates = list(turn.get("note_matches", []))
        if candidates:
            visible = _context.visible_notes(turn)
            row["notes"] = [dict(id=m["id"], revision=m["revision"], source=m["source"],
                                 **{k: m[k] for k in ("tools", "unavailable_tools", "via_tools", "candidate_number") if k in m},
                                 **(dict(index=m["index"], overview=_label_tree.situation(m["overview"]))
                                    if (self.note_responses is not None or self.selector_think is not None) and m in visible else {}),
                                 shown=m in visible)
                            for m in candidates]
        if self.layout:
            row["layout"] = self.layout if applied else "unchanged"
            if reason:
                row["layout_reason"] = reason
        if self.note:
            variant = _contract.text("recall", "note_variant", text=self.note)
            systems = [inputs.get("system"), *(m.get("content") for m in inputs["messages"] if m["role"] == "system")]
            if not any(isinstance(text, str) and variant in text for text in systems):
                row["note_omitted"] = True
        try:
            _execute.interpret(ctx, rec, turn, {k: v for k, v in result.items() if k != "wire"}, request, session)
            if self.note_responses and "note_responses" in turn:
                row["note_responses"] = deepcopy(turn["note_responses"])
            if turn.get("reused_contracts"):
                row["reused_contracts"] = turn["reused_contracts"]
        except _graph.Gap as exc:
            return dict(row, state="blocked", diagnostic=str(exc))
        rec["practices"].append(rec.pop("in_flight"))
        if turn.get("delivery"):
            row["delivery"] = _replay.Deliveries(rec["practices"]).message(rec["messages"][-1], private=True)
        row.update(operation=turn.get("operation"), page_from=turn.get("page_from"), diagnostic=turn.get("error"),
                   repairs=turn.get("format_repairs", []), returned=bool(turn.get("return_to")),
                   delivered=bool(turn.get("delivery")))
        def received(owner, item):
            self.record_receipt(ctx, owner, item, row)

        while (action := _execute.next_action(ctx, rec, on_receipt=received)) != "returned":
            frame = rec["stack"][-1]
            if action == "preparing":
                return dict(row, state="ready", next_path=frame["path"])
            invocation, session = await _execute.dispatch_slot(ctx, rec, frame, self.policy)
            self.space.publications.clear()
            await _execute.execute_slot(ctx, rec, frame, session, invocation, self.ticket_path, on_receipt=received)
        return dict(row, state="returned", output=rec.get("summary", ""))

    def record_receipt(self, ctx, frame, item, row):
        receipt = frame["results"][-1]
        invocation = receipt["invocation"]
        if published := _contract.publish_path(receipt):
            attachment, = self.space.publications
            row.setdefault("files", []).append(dict(attachment, path=published))
        facts = {k: receipt[k] for k in ("continued_from", "repeat_of", "cursor") if k in receipt}
        row["receipts"].append(dict(name=item["name"], invocation=invocation, arguments=item["arguments"],
                                    **_contract.evidence_fields(receipt),
                                    text=_context.resolve(ctx, receipt["ref"]), header=receipt["header"], **facts))


def idle_seconds():
    return policy.fork.idle_minutes * 60


class Forks:
    """A single-use continuation token claims one private stack for exactly one decision."""
    def __init__(self):
        self.waiting = {}
        self.lock = Lock()
        self.fixture = None

    def expire(self, key):
        with self.lock:
            pending = self.waiting.pop(key, None)
        if pending:
            pending[2].cancel()
            pending[1].space.close()

    async def new_branch(self, ctx, payload):
        branch = Branch(ctx, payload)
        try:
            if self.fixture:
                await asyncio.to_thread(
                    self.fixture, branch.rec["project"], branch.revision, branch.space.root)
            return branch
        except BaseException:
            await asyncio.to_thread(branch.space.close)
            raise

    async def run(self, ctx, payload):
        branch = None
        try:
            with _contract.bind(payload["prompts"], ctx.demand_engine, payload["execution"], ctx.codec, ctx.clock):
                with self.lock:
                    cursor = payload.get("cursor")
                    saved = payload.get("restore_open")
                    edits = ("prompt", "note", "layout", "learn", "note_responses", "restore_open")
                    if payload.get("selector_think") is not None and (
                            payload.get("rebuild") is not True or payload.get("discard")
                            or any(payload.get(k) is not None for k in edits)):
                        raise ValueError("Selector thinking requires an unedited checkpoint rebuild.")
                    if saved is not None and saved.get("selector_think") is not None:
                        raise ValueError("A selector experiment cannot supply a saved Checklist read.")
                    if saved is not None and cursor:
                        raise ValueError("A saved step starts a branch. Do not combine it with a cursor.")
                    if cursor:
                        claimed = self.waiting.get(cursor)
                        if (not claimed or claimed[0] <= _contract.now()
                                or claimed[1].source != (payload["id"], payload["number"], payload["exchange"])):
                            raise ValueError("Expired, mismatched or already used fork. Start at the checkpoint again.")
                        if payload.get("target_profile") and claimed[1].profile != payload["target_profile"]:
                            raise ValueError("A continuation must keep the starting model profile.")
                        if any(payload.get(k) is not None for k in (*edits, "rebuild", "selector_think")):
                            raise ValueError("Edits belong to the starting checkpoint only.")
                        _, branch, timer = self.waiting.pop(cursor)
                        timer.cancel()
                if payload.get("discard"):
                    return dict(state="discarded")
                if not cursor:
                    branch = await self.new_branch(ctx, payload)
            events = []
            with _contract.bind(branch.prompts, ctx.demand_engine, branch.policy, ctx.codec, ctx.clock), \
                    _recall.branch_queries(branch.selector_think), \
                    _journal.private_archive(branch.texts, archive_id=branch.archive_id, vectors=branch.vectors,
                                             recall_events=events):
                with branch.space.activate():
                    try:
                        row = await branch.decision(ctx, saved)
                    except (TypeError, AttributeError, OverflowError, OSError) as exc:
                        if saved is None:
                            raise
                        raise ValueError("Invalid saved Checklist step.") from exc
                    if saved is not None and (row["state"] != "ready" or not row["receipts"]
                            or row.get("notes") != saved.get("notes") or row["receipts"] != saved["receipts"]
                            or not all(r["ok"] for r in row["receipts"])):
                        raise ValueError("The actual Checklist read or Note revisions differ from the trace.")
                branch.step += 1
                row.update(step=branch.step, revision=branch.revision, target_profile=branch.profile,
                           recall_events=events)
                if branch.phase:
                    row["phase"] = branch.phase
                if row["state"] == "returned" and branch.phase in ("practice", "reflection"):
                    if branch.phase == "practice":
                        with branch.space.activate():
                            branch.reflect(ctx)
                    else:
                        previous = branch
                        with previous.space.activate():
                            library = _label_tree.read(ctx, _label_tree.STORE)
                        branch = await self.new_branch(ctx, dict(payload, rebuild=True, target_profile=previous.profile, prompts=previous.prompts,
                                                                  execution=previous.policy, note_responses=previous.note_responses))
                        await asyncio.to_thread(previous.space.close)
                        if branch.revision != previous.revision or branch.model != previous.model:
                            raise ValueError("The checkpoint or selected model changed during the experiment.")
                        with branch.space.activate():
                            _execute.call(ctx, "store.write", module=_label_tree.MODULE, path=_label_tree.STORE, value=library)
                        branch.phase, branch.step = "repeat", previous.step
                    row.update(state="ready", next_phase=branch.phase)
                if row["state"] == "ready":
                    key = _execute.call(ctx, "codec.nonce", length=policy.fork.cursor_bytes)["token"]
                    timer = Timer(idle_seconds(), self.expire, args=(key,))
                    timer.daemon = True
                    with self.lock:
                        self.waiting[key] = (_contract.now() + timer.interval, branch, timer)
                        timer.start()
                    row["cursor"] = key
                    branch = None
                return row
        except (ValueError, KeyError, IndexError, TypeError, _graph.Gap) as exc:
            raise ctx.ApiError(f"Cannot step this checkpoint. {exc}", code="invalid_fork", status=409) from exc
        finally:
            if branch is not None:
                await asyncio.to_thread(branch.space.close)
