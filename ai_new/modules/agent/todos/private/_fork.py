"""Step a private copy of the stack at a recorded pre-inference revision."""

from hive_policy import policy, project_record_path
import asyncio
from collections import Counter
from copy import deepcopy
from threading import Lock, Timer

from . import _compare, _completion, _context, _contract, _execute, _frames, _journal
from . import _checkpoint, _graph, _inputs, _label_tree, _recall, _replay, _runner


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
    request = _compare._request(ctx, dict(wire=wires, exchange=payload["exchange"], edits=[], recorded=archived))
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


class Branch:
    def __init__(self, ctx, payload):
        checkpoint = restore(ctx, payload)
        self.revision = checkpoint["revision"]
        self.rec, self.first = checkpoint["rec"], checkpoint["first"]
        self.request, self.recorded = checkpoint["request"], checkpoint["recorded"]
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
        if self.note_responses is not None:
            self.rec["meta"]["note_responses"] = self.note_responses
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

    async def edit(self, ctx, turn, request, frame):
        self.reason = await receipt_layout(ctx, request, turn, frame, self.layout) if self.layout else None
        self.applied = bool(self.layout) and not self.reason
        if self.applied or (self.step == 0 and not self.rebuild):
            _inputs.check_request(turn, request, recorded=self.recorded if not self.rebuild else None)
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
        if self.note_responses and "note_responses" in turn:
            row["note_responses"] = deepcopy(turn["note_responses"])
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

    def expire(self, key):
        with self.lock:
            pending = self.waiting.pop(key, None)
        if pending:
            pending[2].cancel()
            pending[1].space.close()

    async def run(self, ctx, payload):
        branch = None
        try:
            with _contract.bind(payload["prompts"], ctx.demand_engine, payload["execution"], ctx.codec, ctx.clock):
                with self.lock:
                    cursor = payload.get("cursor")
                    edits = ("prompt", "note", "layout", "learn", "note_responses")
                    if payload.get("selector_think") is not None and (
                            payload.get("rebuild") is not True or payload.get("discard")
                            or any(payload.get(k) is not None for k in edits)):
                        raise ValueError("Selector thinking requires an unedited checkpoint rebuild.")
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
                            library = _label_tree.read(ctx, _label_tree.STORE)
                        branch = Branch(ctx, dict(payload, rebuild=True, target_profile=previous.profile,
                                                  prompts=previous.prompts, execution=previous.policy,
                                                  note_responses=previous.note_responses))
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
