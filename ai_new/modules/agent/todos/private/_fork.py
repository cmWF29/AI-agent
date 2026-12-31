"""Step a private copy of the stack at a recorded pre-inference revision."""

from hive_policy import knowledge_path, policy, project_record_path
import asyncio
from collections import Counter
from copy import deepcopy
from threading import Lock, Timer

from . import _compare, _completion, _context, _contract, _execute, _frames, _journal
from . import _checkpoint, _graph, _inputs, _checklists, _messages, _recall, _replay, _rerank, _runner


CRITERIA = {"note_criterion": "notes", "tool_criterion": "tools"}


def restore(ctx, payload):
    bound = _replay.bound_session(ctx, payload)
    rec, recorded = _checkpoint.open_session(ctx, bound["value"], payload["number"])
    turn = rec["in_flight"]
    pending = [] if turn.get("caller") else _execute.remaining(rec)
    if not payload.get("rebuild") and pending != turn["input_map"]["state"].get("pending_operations", []):
        raise ValueError("The recorded completion requirements disagree with their receipts. Rebuild this decision.")
    wires = _replay.wires(ctx, recorded, rec["id"], [])
    archived = ctx.codec.loads(_context.resolve(ctx, turn["input_ref"]))
    if not isinstance(archived, dict) or not archived.get("messages"):
        raise ValueError("The selected decision has no readable archived input.")
    request = _compare._request(ctx, dict(wire=wires, exchange=payload["exchange"], edits=[], recorded=archived,
                                         target_profile=payload.get("target_profile"),
                                         operation_names=turn.get("operation_names")),
                                rebuild=bool(payload.get("rebuild")))
    return dict(revision=rec.log.revision, rec=rec, first=turn, request=request, recorded=archived,
                ticket_path=bound["ticket_path"], ticket=rec.ticket)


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
            if "native_prefix_chars" in request:
                request["native_prefix_chars"] = _inputs.native_prefix(mapping)
                if "replay_request" in request:
                    request["replay_request"]["native_prefix_chars"] = request["native_prefix_chars"]


def _split_notes(records, content):
    """Separate the recorded Note span without moving adjacent return guidance."""
    for index, part in enumerate(records):
        if part["kind"] == "checklist_notes":
            start = sum(row["length"] for row in records[:index])
            end = start + part["length"]
            return records[:index] + records[index+1:], content[:start] + content[end:], [part], content[start:end]
    return records, content, [], ""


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
        if any(m["role"] == "assistant" and (m.get("content") or "").strip() for m in messages):
            return "The assistant also sent text."
        merged, sections = [], []
        suffix, notes = "", []
        for index, message, records, function in _inputs.paired_messages(messages, mapping, "native"):
            role = message["role"]
            if any(p["kind"] not in ("input", "result", "return_guide", "memory_quote", "knowledge_quote", "checklist_notes")
                   for p in records):
                return "The recorded history includes a delegation or a paged result."
            content = message["content"]
            if function is not None:
                part = records[0]
                if part["kind"] != "result" or not part.get("invocation") or "arguments" not in function:
                    return "The recorded result has no matching submission."
                call = ctx.codec.dumps(function, ensure_ascii=False, separators=(",", ":"))
                line = "\n" + _contract.text("receipt", "submitted", id=part["invocation"], call=call) + "\n"
                end = part["prefix"]
                content = content[:end] + line + content[end:]
                records = [dict(part, prefix=end+len(line), length=part["length"]+len(line),
                                submitted_chars=len(line)), *records[1:]]
            records, content, found, value = _split_notes(records, content)
            if found:
                if role != "user" or notes or index not in (user, len(messages)-1):
                    return "The recorded Note has no matching task."
                notes, suffix = found, value
            merged.append(content)
            sections.extend(records)
        candidate = [*messages[:user], dict(role="user", content="".join(merged) + suffix)]
        if reason := await _compare.layout_budget(ctx, request, turn, candidate):
            return reason
        messages[:] = candidate
        mapping.pop("message_parts")
        mapping.update(parts=sections + notes, history=[])
        return None
    if (len(messages) != user + 1 or messages[user]["role"] != "user" or not parts
            or parts[0]["kind"] != "input" or not any(p["kind"] == "result" for p in parts)):
        return "No separate local results to move."
    parts, text, notes, suffix = _split_notes(parts, messages[user]["content"])
    if sum(p["length"] for p in parts) != len(text):
        return "The recorded input has different section boundaries."
    entry = parts[0]
    if text[entry["prefix"]:entry["length"] - entry.get("suffix", 0)] != frame["input"]:
        return "The recorded assignment differs from the checkpoint."
    if layout == "task_first":
        return None
    if _frames.requires_reasoning(ctx, _context.model_config(ctx, request)):
        return "The target requires original reasoning with its own tool calls."
    first = next(i for i, p in enumerate(parts)
                 if p["kind"] not in ("input", "memory_quote", "knowledge_quote", "return_guide"))
    task_map = parts[:first]
    start = sum(p["length"] for p in task_map)
    task = text[:start]
    pages = []
    for section in parts[first:]:
        if section["kind"] == "return_guide" and pages:
            end = start + section["length"]
            pages[-1][-1].append((section, text[start:end]))
            start = end
            continue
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
        if receipt.get("argument_ref"):
            archived = _context.resolve(ctx, receipt["argument_ref"])
            recorded = ctx.codec.loads(archived)
            if ctx.codec.dumps(recorded, sort_keys=True) != ctx.codec.dumps(item["arguments"], sort_keys=True):
                raise ValueError("Stored call arguments differ from the checkpoint.")
        elif receipt.get("argument_source") or receipt.get("visible_args", {}) != item["arguments"]:
            return "Full call arguments could not be verified."
        end = start + section["length"]
        pages.append((section, part, item, text[start:end], []))
        start = end
    additions, sources = [], {}
    sections = {f"messages.{user}.user": task_map}
    for section, part, item, page, guides in pages:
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
        key = f"messages.{len(messages)+len(additions)}.tool"
        sources[key] = section
        sections[key] = [section, *(span for span, _ in guides)]
        page += "".join(value for _, value in guides)
        additions.append(dict(role="tool", tool_call_id=part["invocation"], tool_name=function["name"], content=page))
    candidate = [*messages[:user], dict(messages[user], content=task), *additions]
    if notes:
        _messages.append_notes(candidate, sections, suffix)
    if reason := await _compare.layout_budget(ctx, request, turn, candidate):
        return reason
    messages[:] = candidate
    mapping.update(parts=task_map, tool_parts=sources, message_parts=sections)
    return None


def recorded_files(turns):
    snapshot = next((t for t in reversed(turns)
                     if t.get("input_kind") == "user" or "file_count" in t or "file_error" in t), None)
    if snapshot is None or (items := _context.recorded_file_listing(snapshot)) is None:
        return None
    # A parent's receipt stays on the issuing turn even if a child took a newer snapshot.
    start = snapshot.get("practice_id")
    for turn in turns:
        for receipt in turn.get("observations", {}).values():
            if receipt["name"] != "publish" or _contract.outcome(receipt) is False:
                continue
            collected = _replay.collection_round(receipt, turn.get("practice_id"), turns[-1].get("practice_id"))
            if collected is None or type(start) is not int or collected >= start:
                return None
    return items


class Branch:
    def __init__(self, ctx, payload):
        checkpoint = restore(ctx, payload)
        self.revision = checkpoint["revision"]
        self.rec, self.first = checkpoint["rec"], checkpoint["first"]
        self.request, self.recorded = checkpoint["request"], checkpoint["recorded"]
        self.ticket_path, record = checkpoint["ticket_path"], checkpoint["ticket"]
        self.source = (payload["id"], payload["number"], payload["exchange"])
        self.discard_from = None
        self.discard_after_step = False
        self.policy = payload["execution"]
        self.prompts = payload["prompts"]
        for key, kind in CRITERIA.items():
            if (criterion := payload.get(key)) is None:
                continue
            # The operator supplies literal text, not a template with bindings.
            if _rerank.use_ranker(ctx):
                raise ValueError("Tools and Notes use vector similarity. Editing a selection instruction requires the chat selector.")
            group = "selector_collections"
            self.prompts = {**self.prompts, group: {**self.prompts[group], kind: criterion.replace("$", "$$")}}
        self.prompt = payload.get("prompt") or ""
        self.note = payload.get("note") or ""
        self.texts = {}
        self.archive_id = ctx.storage.journal("agent/logs").uid
        self.vectors = {}
        self.step = 0
        _compare.target(ctx, payload, self.request)
        self.profile = self.request["llm_profile"]
        self.rec["meta"]["llm_profile"] = self.first["model_profile"] = self.profile
        self.model = (self.request.get("model") or self.request.get("replay_request", {}).get("model")
                      or _context.model_config(ctx, self.request).get("model"))
        self.layout = payload.get("layout") or ""
        self.rebuild = bool(payload.get("rebuild"))
        self.selector_think = payload.get("selector_think")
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
        knowledge = dict(module="agent/projects", path=knowledge_path(project))
        document = _execute.call(ctx, "store.read", **knowledge)
        if document.get("bad") or document.get("ok") is False:
            raise ValueError("The checkpoint project's knowledge document is unreadable.")
        self.space = ctx.storage.fork_workspace(ticket, inventory, sources=sources)
        try:
            with self.space.activate():
                _execute.call(ctx, "store.write", module="agent/projects", path=project_path,
                              value=dict(project_row, root="", archived=False))
                if document["exists"]:
                    _execute.call(ctx, "store.write", **knowledge, value=document["value"])
                _execute.call(ctx, "store.write", module="agent/tickets", path=self.ticket_path, value=record)
        except BaseException:
            self.space.close()
            raise

    def reflect(self, ctx):
        key = _contract.text("recall", "reflection_method")
        from . import _skill
        old, rows = _checklists.snapshot(ctx)
        if key not in rows:
            raise ValueError("The reflection Skill is absent from the private library.")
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
                              steps=_skill.content(ctx, old, method))
        self.rec["meta"]["before_done"] = []
        _completion.reset(self.rec["meta"])
        frame = _frames.create(dict(input=text, tools=[], authored=spans))
        frame["reflection"] = True
        self.rec["stack"] = [frame]
        self.phase = "reflection"

    async def decision(self, ctx):
        self.ctx, self.row, self.inventory = ctx, None, None
        state = await _runner.run(ctx, self.rec, self.policy, self.ticket_path, step=self)
        row = self.row
        if state == "blocked":
            return dict(row, state=state, diagnostic=self.rec["meta"]["recovery"])
        if state == "ready":
            return dict(row, state=state, next_path=self.rec["stack"][-1]["path"])
        return dict(row, state=state, output=self.rec.get("summary", ""))

    def options(self, ctx, session):
        if _context.model_config(ctx, session).get("model") != self.model:
            raise ValueError("The selected model changed during this fork.")
        return dict(prompt=self.prompt, extra_note=self.note, recorded_inventory=self.inventory)

    def restore_files(self, ctx, session):
        """An assigned section can refer to a file shown only to its caller."""
        turn, written = self.first, set()
        if not self.rebuild:
            _context.restore_files(ctx, session, turn, written)
        while owner := turn.get("handoff_from") or turn.get("caller"):
            if not 0 < owner < turn["practice_id"]:
                raise _graph.Gap(_contract.text("interpret", "mismatch"))
            turn = self.rec["practices"][owner - 1]
            _context.restore_files(ctx, session, turn, written)

    async def edit(self, ctx, turn, request, frame):
        amended = self.step == 0 and not self.rebuild and (self.prompt or self.note or "replay_request" not in request)
        before = list(request["messages"]) if amended else None
        self.reason = await receipt_layout(ctx, request, turn, frame, self.layout) if self.layout else None
        self.applied = bool(self.layout) and not self.reason
        if self.applied or (self.step == 0 and not self.rebuild):
            _inputs.check_request(turn, request, recorded=self.recorded if not self.rebuild else None)
            # An applied reordering already measured the amended input. A no-op or
            # rejected layout still leaves the prompt or Note edit to be sized.
            if amended and request["messages"] == before:
                await _compare.edit_budget(ctx, request, turn)
            _recall.record(ctx, turn, request)
        self.recorded = self.request = self.first = None

    def trace(self, ctx, turn, request, result, frame):
        rec = self.rec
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
        if self.inventory is not None:
            row["rebuilt"] = True
        for key in ("memory_lookup", "note_lookup", "knowledge_lookup", "tool_lookup", "tool_references",
                    "timings_ms", "retrieval_ms"):
            if key in turn:
                row[key] = turn[key]
        if "memory_lookup" not in turn and turn.get("input_map", {}).get("parts"):
            retained = _inputs.memory_bindings(turn)
            row["retained_memory"] = {k: retained[k] for k in ("source", "shown") if k in retained}
            row["retained_memory"].setdefault("shown", [])
        candidates = list(turn.get("note_matches", []))
        if candidates:
            visible = _context.visible_notes(turn)
            row["notes"] = [dict(id=m["id"], revision=m["revision"], source=m["source"],
                                 **(dict(candidate_number=m["candidate_number"]) if "candidate_number" in m else {}),
                                 **(dict(index=m["index"], overview=m.get("description", m.get("overview", "")),
                                         **(dict(focus=m["focus"]) if m.get("focus") else {}))
                                    if m in visible else {}),
                                 shown=m in visible)
                            for m in candidates]
        if self.layout:
            row["layout"] = self.layout if self.applied else "unchanged"
            if self.reason:
                row["layout_reason"] = self.reason
        if self.note:
            variant = _contract.text("recall", "note_variant", text=self.note)
            systems = [inputs.get("system"), *(m.get("content") for m in inputs["messages"] if m["role"] == "system")]
            if not any(isinstance(text, str) and variant in text for text in systems):
                row["note_omitted"] = True
        self.row = row

    def answered(self, turn):
        rec, row = self.rec, self.row
        for key in ("handoff", "handoff_from"):
            if key in turn:
                row[key] = turn[key]
        if turn.get("reused_contracts"):
            row["reused_contracts"] = turn["reused_contracts"]
        if turn.get("delivery"):
            row["delivery"] = _replay.Deliveries(rec["practices"]).message(rec["messages"][-1], private=True)
        row.update(operation=turn.get("operation"), page_from=turn.get("page_from"), diagnostic=turn.get("error"),
                   repairs=turn.get("format_repairs", []), returned=bool(turn.get("return_to")),
                   delivered=bool(turn.get("delivery")))

    def record_receipt(self, frame, item):
        ctx, row = self.ctx, self.row
        receipt = frame["results"][-1]
        invocation = receipt["invocation"]
        if published := _contract.publish_path(receipt):
            attachment, = self.space.publications
            row.setdefault("files", []).append(dict(attachment, path=published))
        facts = {k: receipt[k] for k in ("continued_from", "repeat_of", "cursor", "submission_index") if k in receipt}
        row["receipts"].append(dict(name=item["name"], invocation=invocation, arguments=item["arguments"],
                                    **_contract.evidence_fields(receipt),
                                    text=_context.resolve(ctx, receipt["ref"]), header=receipt["header"], **facts))


def idle_seconds():
    return policy.fork.idle_minutes * 60


class Forks:
    """A single-use continuation token claims one private stack for exactly one decision."""
    def __init__(self):
        self.waiting = {}
        self.running = {}
        self.lock = Lock()

    def expire(self, key):
        with self.lock:
            pending = self.waiting.pop(key, None)
        if pending:
            pending[2].cancel()
            pending[1].space.close()

    async def run(self, ctx, payload):
        branch = None
        active = None
        try:
            with _contract.bind(payload["prompts"], ctx.demand_engine, payload["execution"], ctx.codec, ctx.clock):
                with self.lock:
                    cursor = payload.get("cursor")
                    edits = ("prompt", "note", "layout", "learn")
                    selector = ("selector_think", *CRITERIA)
                    selected = [key for key in selector if payload.get(key) is not None]
                    if selected and (len(selected) != 1 or payload.get("rebuild") is not True
                                     or payload.get("discard") or any(payload.get(k) is not None for k in edits)):
                        raise ValueError("Compare one selector change at a time on a fresh checkpoint rebuild.")
                    if any(not payload[k].strip() for k in selected if k in CRITERIA):
                        raise ValueError("Enter a relevance criterion or omit the field.")
                    if cursor:
                        key = cursor
                        running = None
                        if payload.get("discard") and cursor not in self.waiting:
                            # A lost response may have left only the previous cursor in the browser.
                            running = self.running.get(cursor)
                            if running is None:
                                key = next((k for k, (_, pending, _) in self.waiting.items()
                                            if pending.discard_from == cursor), None)
                        claimed = self.waiting.get(key)
                        owner = running or (claimed[1] if claimed and claimed[0] > _contract.now() else None)
                        if not owner or owner.source != (payload["id"], payload["number"], payload["exchange"]):
                            raise ValueError("Expired, mismatched or already used fork. Start at the checkpoint again.")
                        if payload.get("target_profile") and owner.profile != payload["target_profile"]:
                            raise ValueError("A continuation must keep the starting model profile.")
                        if any(payload.get(k) is not None for k in (*edits, "rebuild", *selector)):
                            raise ValueError("Edits belong to the starting checkpoint only.")
                        if running is not None:
                            running.discard_after_step = True
                            return dict(state="discarded")
                        _, branch, timer = self.waiting.pop(key)
                        timer.cancel()
                        if not payload.get("discard"):
                            active = self.running[cursor] = branch
                if payload.get("discard"):
                    return dict(state="discarded")
                if not cursor:
                    branch = Branch(ctx, payload)
            events = []
            with _contract.bind(branch.prompts, ctx.demand_engine, branch.policy, ctx.codec, ctx.clock), \
                    _recall.branch_queries(branch.selector_think), \
                    _journal.private_archive(branch.texts, archive_id=branch.archive_id, vectors=branch.vectors,
                                             recall_events=events):
                with branch.space.activate():
                    row = await branch.decision(ctx)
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
                            library = _checklists.read(ctx, _checklists.STORE)
                        branch = Branch(ctx, dict(payload, rebuild=True, target_profile=previous.profile,
                                                  prompts=previous.prompts, execution=previous.policy))
                        await asyncio.to_thread(previous.space.close)
                        if branch.revision != previous.revision or branch.model != previous.model:
                            raise ValueError("The checkpoint or selected model changed during the experiment.")
                        with branch.space.activate():
                            _execute.call(ctx, "store.write", module=_checklists.MODULE, path=_checklists.STORE, value=library)
                        branch.phase, branch.step = "repeat", previous.step
                    row.update(state="ready", next_phase=branch.phase)
                if row["state"] == "ready":
                    key = _execute.call(ctx, "codec.nonce", length=policy.fork.cursor_bytes)["token"]
                    timer = Timer(idle_seconds(), self.expire, args=(key,))
                    timer.daemon = True
                    with self.lock:
                        if active is not None:
                            self.running.pop(cursor)
                            if active.discard_after_step:
                                return dict(state="discarded")
                            active = None
                        branch.discard_from = cursor
                        deadline = _contract.now() + timer.interval
                        timer.start()
                        self.waiting[key] = (deadline, branch, timer)
                    row["cursor"] = key
                    branch = None
                return row
        except (ValueError, KeyError, IndexError, TypeError, _graph.Gap) as exc:
            raise ctx.ApiError(f"Cannot step this checkpoint. {exc}", code="invalid_fork", status=409) from exc
        finally:
            if active is not None:
                with self.lock:
                    self.running.pop(cursor, None)
            if branch is not None:
                await asyncio.to_thread(branch.space.close)
