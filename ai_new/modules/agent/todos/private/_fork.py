"""Step a private copy of the stack at a recorded pre-inference revision."""

from hive_policy import policy
import asyncio
from collections import Counter
from copy import deepcopy
from threading import Lock, Timer

from . import _compare, _context, _contract, _execute, _frames, _journal
from . import _graph, _inputs, _label_tree, _recall, _replay, _schema


def restore(ctx, payload):
    _, head = _replay.bound_session(ctx, payload)
    number = payload["number"]
    ref = head.get("journal")
    if not ref:
        raise ValueError("No versioned checkpoint for this ticket.")
    current = ctx.storage.journal("agent/logs", ref)
    # The worker commits waiting_model immediately before inference. An earlier
    # preparation may have archived the same input number and then blocked.
    responded = current.first_revision("practice", number)
    recorded = current.read("practice", number).get(str(number))
    if not responded or responded <= 1 or not recorded:
        raise ValueError("Select a recorded decision with a committed input.")
    revision = responded - 1
    log = ctx.storage.journal("agent/logs", dict(id=ref["id"], revision=revision))
    sources = log.read("source")
    if f"input/{number}" not in sources:
        raise ValueError("Select a recorded decision with a committed input.")
    rows = log.read("frame")
    active = [int(i) for i, f in rows.items() if f["state"] == "waiting_model"
              and f.get("events") and f["events"][-1].get("event") == "request"
              and f["events"][-1].get("practice") == number]
    if len(active) != 1:
        raise ValueError("The saved stack does not match this decision. Cannot use the latest stack.")
    stack = [rows[str(i)] for i in range(active[0]+1)]
    prior = sorted(log.read("practice").values(), key=lambda row: row["practice_id"])
    if any(p["practice_id"] >= number for p in prior):
        raise ValueError("The checkpoint contains a later decision.")
    root = max([1] + [p["practice_id"] for p in prior + [recorded] if p.get("input_kind") == "user"])
    meta = {k: deepcopy(head["meta"][k]) for k in ("request", "tool_access", "before_done", "note_responses") if k in head["meta"]}
    meta.update(practice_seq=number, request_number=root, successful=[], llm_profile="pc", todo_owner=True)
    rec = {k: head[k] for k in ("id", "project", "ticket", "kind") if k in head}
    rec.update(stack=stack, sources=sources, practices=prior, messages=[], meta=meta, todos=[])
    meta["search_seq"] = last_search(rec)
    for entry in head.get("messages", []):
        if entry.get("kind") in ("human", "assignment") and 0 < entry.get("root_round", 0) <= root:
            rec["messages"].append(entry)
        elif entry.get("kind") == "delivery" and 0 < entry.get("practice", 0) < number:
            rec["messages"].extend(log.expand([entry], "delivery", "delivery_ref"))
    for turn in prior:
        if turn["practice_id"] >= root:
            if turn.get("dispatch"):
                _execute.succeeded(rec, "todo")
            if turn.get("return_to"):
                _execute.succeeded(rec, "todo.delegate")
            for r in turn.get("observations", {}).values():
                _execute.credit_receipt(rec, r)
    keys = ("id", "file_error", "file_count", "file_listing", "page_from", "result_sources", "practice_id", "attempt", "caller", "previous_in_frame", "input_kind", "destination",
            "conversation_index", "retrieval", "decision_mode", "input_map", "model_profile", "tool_sources",
            "note_response_indices", "note_questions",
            "window", "offered", "note_matches", "window_note", "inserted_note", "dependencies", "command_revisions", "operation_names",
            "memory_lookup", "command_bindings", "started_at", "deferred_tools", "deferred_actions")
    turn = {k: recorded[k] for k in keys if k in recorded}
    turn.update(status="doing", messages=[], tool_calls=[], timings_ms=dict(tools=0))
    wires = _replay.wires(ctx, recorded, head["id"], [])
    archived = None
    if recorded.get("input_ref"):
        try:
            archived = ctx.codec.loads(_context.resolve(ctx, recorded["input_ref"]))
        except (KeyError, ValueError, TypeError):
            archived = None
    request = _compare._request(ctx, dict(wire=wires, exchange=payload["exchange"], edits=[], recorded=archived))
    return revision, rec, turn, request


def last_search(rec):
    return max((int(key[7:]) for key in rec["sources"]
                if key.startswith("search/") and key[7:].isdigit()), default=0)


def prior_native_contracts(rec, turn, contracts):
    """Legacy frames also cached Note signatures before the decision was submitted."""
    pending = set(contracts)
    keep = {}
    prior = {row["practice_id"]: row for row in rec["practices"]}
    while pending:
        previous = turn.get("previous_in_frame")
        if previous not in prior or previous >= turn["practice_id"]:
            break
        turn = prior[previous]
        if turn.get("decision_mode") == "json_schema":
            continue
        for name in pending.intersection(turn.get("offered", ())):
            if name not in turn.get("deferred_actions", {}):
                keep[name] = contracts[name]
                pending.remove(name)
    return keep


def reset_preparation(rec, turn):
    """The saved waiting_model frame already contains this decision's automatic grants."""
    frame = rec["stack"][-1]
    number = turn["practice_id"]
    frame["available"] = {k: v for k, v in frame.get("available", {}).items() if v != number}
    if frame.get("disclosed_contracts"):
        frame["disclosed_contracts"] = prior_native_contracts(rec, turn, frame["disclosed_contracts"])
    previous = turn.get("previous_in_frame")
    if previous:
        frame["schema_order"] = _recall.decision_record(rec, previous).get("offered", [])
    else:
        frame.pop("schema_order", None)
    if frame.get("reflection_practice") == number:
        frame.pop("reflection_practice")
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


def observation_time(rec, saved):
    if saved.get("prepared_at") is not None:
        return saved["prepared_at"]
    stamps = set()
    for hit in (saved.get("memory_lookup") or {}).get("shown", []):
        if "elapsed_seconds" in hit:
            source = _recall.decision_record(rec, hit["number"])
            seen = _context.observation_time(source, hit["view"])
            if seen is None or _contract.iso(seen) != hit["observed_at"] or type(hit["elapsed_seconds"]) is not int:
                raise ValueError("Invalid Memory observation time.")
            stamps.add(int(seen) + hit["elapsed_seconds"])
    if len(stamps) > 1:
        raise ValueError("Inconsistent Memory times in the saved step.")
    return next(iter(stamps), None)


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
        self.revision, self.rec, self.first, self.request = restore(ctx, payload)
        self.source = (payload["id"], payload["number"], payload["exchange"])
        self.policy = payload["execution"]
        self.prompts = payload["prompts"]
        self.prompt = payload.get("prompt") or ""
        self.note = payload.get("note") or ""
        self.texts = {}
        self.vectors = {}
        self.step = 0
        _compare.target(ctx, payload, self.request)
        self.profile = self.request["llm_profile"]
        self.rec["meta"]["llm_profile"] = self.first["model_profile"] = self.profile
        self.model = self.request.get("replay_request", {}).get("model") or _context.model_config(ctx, self.request).get("model")
        self.layout = payload.get("layout") or ""
        self.rebuild = bool(payload.get("rebuild"))
        self.note_responses = payload.get("note_responses")
        if self.note_responses and not self.rebuild:
            raise ValueError("Note responses require a checkpoint rebuild.")
        if self.rec["meta"].get("note_responses"):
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
        self.ticket_path = _execute.call(ctx, "tickets.record_path", id=ticket, project=project)["path"]
        project_path = _execute.call(ctx, "config.get", key="projects.paths")["value"]["record"].format(id=project)
        project_row = _execute.read(ctx, "agent/projects", project_path)
        if not project_row:
            raise ValueError("The checkpoint project is missing.")
        sources = ((module, path) for module, paths in self.policy["checkpoint_sources"].items() for path in paths)
        self.space = ctx.storage.fork_workspace(ticket, inventory, sources=sources)
        try:
            with self.space.activate():
                _execute.call(ctx, "store.write", module="agent/projects", path=project_path,
                              value=dict(project_row, root=""))
                _execute.call(ctx, "store.write", module="agent/tickets", path=self.ticket_path,
                              value=dict(id=ticket, project=project, pm=self.rec["id"], status="open", history=[]))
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
        receipts = Counter((obs["name"], obs["ok"]) for turn in turns for obs in turn.get("observations", {}).values())
        text, spans = _contract.annotated("recall", "reflection_input", {"overview", "steps"}, method=key,
                              first=self.source[1], last=self.rec["meta"]["practice_seq"],
                              operations=dict(Counter(t.get("operation", "") for t in turns)),
                              accepted={name: n for (name, ok), n in receipts.items() if ok},
                              failed={name: n for (name, ok), n in receipts.items() if not ok},
                              overview=method["overview"],
                              steps="\n".join("  " * depth + item["step"] for item, depth in _label_tree.steps(method)))
        self.rec["meta"].update(before_done=[], successful=[])
        frame = _frames.create(dict(input=text, tools=[], authored=spans))
        frame["reflection"] = True
        self.rec["stack"] = [frame]
        _execute.advance(self.rec, frame, ctx)
        self.phase = "reflection"

    async def decision(self, ctx, saved=None):
        rec = self.rec
        frame = rec["stack"][-1]
        inventory = None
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
            reset_preparation(rec, self.first)
            inventory = {k: self.first[k] for k in ("file_count", "file_error", "file_listing") if k in self.first}
            number = self.first["practice_id"]
            event = frame["events"][-1]
            if (frame["state"] != "waiting_model" or event["event"] != "request"
                    or event["practice"] != number or event["state"] != "preparing"):
                raise ValueError("Checkpoint does not own this pending request.")
            frame["state"] = frame["events"].pop()["state"]
            rec["meta"]["practice_seq"] = number - 1
            self.first = self.request = None
        if self.first:
            turn, request = self.first, self.request
            session = await _execute.environment(ctx, rec, self.policy, turn["practice_id"])
            self.first = self.request = None
            tools = request.get("tools") or _schema.correction_tools(request["response_format"]["json_schema"]["schema"])
        else:
            turn = _execute.new_turn(rec, frame)
            if frame.get("reflection") and not frame.get("previous"):
                turn["input_kind"] = "reflection"
            turn["timings_ms"] = dict(tools=0)
            session = await _execute.environment(ctx, rec, self.policy, turn["practice_id"])
            if _context.model_config(ctx, session).get("model") != self.model:
                raise ValueError("The selected model changed during this fork.")
            request = await _execute.prepare(ctx, rec, turn, frame, session, prompt=self.prompt,
                                             note_responses=bool(self.note_responses),
                                             extra_note=self.note, recorded_inventory=inventory,
                                             replay_time=observation_time(rec, saved) if saved is not None else None)
            tools = request["tools"]
            if "response_format" in request:
                del request["tools"]
            request["llm_profile"] = self.profile
            if turn.get("window", {}).get("output_tokens"):
                request["output_tokens"] = turn["window"]["output_tokens"]
        reason = await receipt_layout(ctx, request, turn, frame, self.layout) if self.layout else None
        applied = bool(self.layout) and not reason
        mapping = turn.get("input_map", {})
        if mapping.get("state") and (applied or (self.step == 0 and not self.rebuild)):
            _inputs.check_request(turn, request["messages"], request.get("tools"), request.get("response_format"))
        if self.step == 0 or applied:
            _recall.record(ctx, turn, request["messages"], request.get("tools"), request.get("response_format"))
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
                   inference=wire.get("inference"))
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
        if "memory_lookup" in turn:
            row["memory_lookup"] = turn["memory_lookup"]
        candidates = list(turn.get("note_matches", []))
        if "index" in turn.get("window_note", {}):
            candidates.append(turn["window_note"])
        if candidates:
            visible = _context.visible_notes(turn)
            row["notes"] = [dict(id=m["id"], revision=m["revision"], source=m["source"],
                                 **{k: m[k] for k in ("tools", "unavailable_tools", "via_tools") if k in m},
                                 **(dict(index=m["index"], overview=_label_tree.situation(m["overview"]))
                                    if self.note_responses is not None and m in visible else {}),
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
            _execute.interpret(ctx, rec, turn, {k: v for k, v in result.items() if k != "wire"}, tools, session)
            if self.note_responses and "note_responses" in turn:
                row["note_responses"] = deepcopy(turn["note_responses"])
            if turn.get("reused_contracts"):
                row["reused_contracts"] = turn["reused_contracts"]
        except _graph.Gap as exc:
            return dict(row, state="blocked", diagnostic=str(exc))
        rec["practices"].append(rec.pop("in_flight"))
        row.update(operation=turn.get("operation"), page_from=turn.get("page_from"), diagnostic=turn.get("error"),
                   repairs=turn.get("format_repairs", []), returned=bool(turn.get("return_to")),
                   delivered=bool(turn.get("delivery")))
        while rec["stack"]:
            frame = rec["stack"][-1]
            if _execute.advance(rec, frame, ctx):
                if "checklist_run" in frame and frame["state"] == "preparing":
                    parent = rec["stack"][-1]
                    self.record_receipt(ctx, parent, parent["tools"][len(parent["results"])-1], row)
                continue
            if frame["state"] == "preparing":
                return dict(row, state="ready", next_path=frame["path"])
            if frame["state"] != "slots":
                raise ValueError("Unexpected fork state " + frame["state"])
            await self.record_slot(ctx, frame, row)
        return dict(row, state="returned", output=rec.get("summary", ""))

    async def record_slot(self, ctx, frame, row):
        rec = self.rec
        item = frame["tools"][len(frame["results"])]
        invocation = _execute.dispatch_slot(rec, frame)
        self.space.publications.clear()
        await _execute.execute_slot(ctx, rec, frame, self.policy, invocation, self.ticket_path)
        if frame["state"] != "waiting_tool":
            self.record_receipt(ctx, frame, item, row)

    def record_receipt(self, ctx, frame, item, row):
        receipt = frame["results"][-1]
        invocation = receipt["invocation"]
        if receipt.get("file"):
            attachment, = self.space.publications
            row.setdefault("files", []).append(dict(attachment, path=receipt["file"]))
        facts = {k: receipt[k] for k in ("continued_from", "repeat_of", "cursor") if k in receipt}
        row["receipts"].append(dict(name=item["name"], invocation=invocation, arguments=item["arguments"],
                                    ok=receipt["ok"],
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
                    if saved is not None and cursor:
                        raise ValueError("A saved step starts a branch. Do not combine it with a cursor.")
                    if cursor:
                        claimed = self.waiting.get(cursor)
                        if (not claimed or claimed[0] <= _contract.now()
                                or claimed[1].source != (payload["id"], payload["number"], payload["exchange"])):
                            raise ValueError("Expired, mismatched or already used fork. Start at the checkpoint again.")
                        if payload.get("target_profile") and claimed[1].profile != payload["target_profile"]:
                            raise ValueError("A continuation must keep the starting model profile.")
                        if payload.get("note_responses") is not None or any(payload.get(k) for k in ("prompt", "note", "layout", "rebuild", "learn")):
                            raise ValueError("Edits belong to the starting checkpoint only.")
                        _, branch, timer = self.waiting.pop(cursor)
                        timer.cancel()
                if payload.get("discard"):
                    return dict(state="discarded")
                if not cursor:
                    branch = await self.new_branch(ctx, payload)
            with _contract.bind(branch.prompts, ctx.demand_engine, branch.policy, ctx.codec, ctx.clock), \
                    _journal.private_archive(branch.texts, vectors=branch.vectors):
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
                row.update(step=branch.step, revision=branch.revision, target_profile=branch.profile)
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
