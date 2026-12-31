"""Text sources are immutable. The ticket resolves sources by name."""

from hive_policy import policy

from . import _schema, _messages, _inputs, _workspace
from . import _dialogue
from . import _content as content
from . import _graph as graph
from . import _contract as contract
from . import _journal as journal
from . import _checklists as checklists


def search_guidance(collection, ranking_kind):
    if ranking_kind not in ("vector", "exact", "listing"):
        return contract.text("search_guidance", "fallback")
    if ranking_kind == "listing":
        return contract.text("search_guidance", "listing")
    purpose = {
        "practices": contract.text("search_guidance", "practices"),
        "tools": contract.text("search_guidance", "tools"),
        "checklists": contract.text("search_guidance", "checklists"),
    }
    guide = contract.text("search_guidance", "scores" if ranking_kind == "vector" else ranking_kind)
    return guide + " " + purpose.get(collection, contract.text("search_guidance", "fallback"))


def _payload(ctx, sid, turn):
    path = turn.get("wire_path")
    if path:
        if path != f"wire/{sid}/practice-{turn['practice_id']}.jsonl":
            raise graph.Gap(contract.text("context_messages", "wire_mismatch"))
        record = call(ctx, "store.read_text", module="agent/logs", path=path)
        if record.get("exists"):
            wire = contract.codec().loads(record["value"].split("\n", 1)[0])["wire"]
            if wire.get("request"):
                request = wire["request"]
                data = contract.codec().loads(request) if isinstance(request, str) else request
                if "system" in data and turn.get("input_map") and turn.get("input_ref"):
                    data = contract.codec().loads(resolve(ctx, turn["input_ref"]))
                return data, wire
    return contract.codec().loads(resolve(ctx, turn["input_ref"])), {}


def _partial_response(wire):
    pieces = []
    for raw in (wire.get("response") or "").splitlines():
        if not raw.startswith("{"):
            continue
        try:
            message = contract.codec().loads(raw).get("message", {})
        except ValueError:
            continue
        if message.get("role") == "assistant" and isinstance(message.get("content"), str):
            pieces.append(message["content"])
    return "".join(pieces)


def _text(value):
    return value if isinstance(value, str) else contract.codec().dumps(value, ensure_ascii=False, separators=(",", ":"))


def experience(ctx, sid, turn):
    """Only the submitted model-facing parts and emitted assistant parts, before any repairs."""
    request, wire = _payload(ctx, sid, turn)
    inputs, outputs = {}, {}
    for index, msg in enumerate(turn.get("messages", [])):
        if msg.get("role") != "assistant":
            continue
        if msg.get("content"):
            outputs[f"assistant.{index}"] = _text(msg["content"])
        for slot, call_item in enumerate(msg.get("tool_calls") or []):
            fn = call_item.get("function", call_item) if isinstance(call_item, dict) else None
            if not isinstance(fn, dict) or not isinstance(fn.get("name", ""), str):
                continue
            name = fn.get("name", "")
            key = f"assistant.{index}.call.{slot}"
            if name:
                outputs[key + ".name"] = name
            if "arguments" in fn:
                outputs[key + ".arguments." + name] = _text(fn["arguments"])
    if not outputs and turn.get("status") == "failed":
        partial = _partial_response(wire)
        if partial:
            outputs["assistant.partial"] = partial
    if request.get("system"):
        inputs["system"] = _text(request["system"])
    for index, msg in enumerate(request.get("messages", [])):
        key = f"messages.{index}.{msg['role']}"
        if msg.get("content"):
            inputs[key] = _text(msg["content"])
        if msg.get("tool_calls"):
            inputs[key + ".calls"] = _text(msg["tool_calls"])
    if request.get("tools"):
        inputs["tools"] = _text(request["tools"])
    return {"input": inputs, "output": outputs}


def observation_time(turn, view):
    return turn.get("started_at" if view == "input" else "responded_at")


MEMORY_SOURCE = ("origin", "source_practice", "operation", "invocation", "excerpt", "caption")


def passage_source(turn, row):
    source = {k: row[k] for k in MEMORY_SOURCE if k in row}
    source.setdefault("origin", "model_output" if row["view"] == "output" else "input")
    stamp = observation_time(turn, row["view"])
    if stamp is not None:
        source["observed_at"] = contract.iso(stamp)
    return source


def recalled_passage(ctx, trace, row, record=None):
    """Resolve the same source and range for persistent ranks and private snapshots."""
    source = {k: row[k] for k in (*MEMORY_SOURCE, "observed_at") if k in row}
    if "text" in row:
        return dict(text=row["text"], **(source if "origin" in source else passage_source({}, row)))
    number = str(row["number"])
    if record is None:
        record = {}
    if record.get("number") != number:
        log = ctx.storage.journal("agent/logs", trace["journal"])
        turn = log.read("practice", number)[number]
        record.clear()
        record.update(number=number, turn=turn, log=log, bodies={})
    turn = record["turn"]
    key = row["view"], row["part"]
    if key not in record["bodies"]:
        record["bodies"].update({(item["view"], item["part"]): item["body"]
                                 for item in memory_sources(ctx, trace["session"], turn, row["view"], log=record["log"])})
    body = record["bodies"].get(key)
    if not body or len(body) != row["chars"]:
        raise graph.Gap(contract.text("context_messages", "source_missing"))
    start = row["offset"]
    return dict(text=body[start:start + row["limit"]], **passage_source(turn, row))


def candidate(ctx, row, trace, *, record=None):
    if trace["collection"] != "practices":
        return row
    fields = ("rank", "cosine", "exact", "number", "view", "part", "offset", "limit", "chars", "status")
    hit = {key: row[key] for key in fields if key in row}
    if "part" not in row:
        raise graph.Gap(contract.text("context_messages", "source_missing"))
    hit.update(recalled_passage(ctx, trace, row, record))
    hit.setdefault("observed_at", None)
    return hit


def call(ctx, route, **payload):
    result = ctx.api.call(route, payload, caller=None)
    if isinstance(result, dict) and result.get("ok") is False:
        raise graph.Gap(str(result.get("error") or result.get("code") or route))
    return result


def describe(text):
    return dict(chars=len(text), lines=text.count("\n") + int(bool(text) and not text.endswith("\n")),
                bytes=len(text.encode("utf8")))


def _write_source(ctx, path, text):
    encoded = encode(ctx, dict(text=text))
    call(ctx, "store.write_text", module="agent/logs", path=path, text=encoded)


def archive(ctx, text):
    digest = call(ctx, "codec.digest", text=text, algorithm="sha256")["hex"]
    entry = dict(digest=digest, archive_id=journal.archive_id(), **describe(text))
    journal.archive(_write_source, ctx, source_path(entry, getattr(ctx, "codec", None)), text)
    return entry


def source_path(entry, codec=None):
    if not entry.get("archive_id"):
        raise graph.Gap(contract.text("journal_errors", "archive_owner"))
    owner = (codec or contract.codec()).uuid_text(entry["archive_id"])
    digest = entry["digest"]
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise graph.Gap(contract.text("context_messages", "digest"))
    return "context/" + owner + "/" + digest + ".json"


def resolve(ctx, entry):
    path = source_path(entry, getattr(ctx, "codec", None))
    text = journal.pending_text(path)
    if text is None:
        raw = call(ctx, "store.read_text", module="agent/logs", path=path)
        if not raw.get("exists"):
            raise graph.Gap(contract.text("context_messages", "source_missing"))
        body = call(ctx, "codec.json_decode", text=raw["value"]).get("value")
        if not isinstance(body, dict) or not isinstance(body.get("text"), str):
            raise graph.Gap(contract.text("context_messages", "invalid_source"))
        text = body["text"]
    if call(ctx, "codec.digest", text=text, algorithm="sha256")["hex"] != entry["digest"]:
        raise graph.Gap(contract.text("context_messages", "digest_mismatch"))
    return text


def receipt_arguments(ctx, receipt, *, authored=False):
    ref = receipt.get("argument_ref")
    if (ctx is not None and isinstance(ref, dict) and ref.get("digest") and type(ref.get("chars")) is int
            and 0 < ref["chars"] and (authored or ref["chars"] <= policy.recall.receipt_source_chars)):
        try:
            raw = resolve(ctx, ref)
            value = contract.codec().loads(raw)
            if len(raw) == ref["chars"] and isinstance(value, dict):
                return value
        except (graph.Gap, ValueError, RecursionError):
            pass
    return receipt.get("visible_args", {})


def receipt_facts(ctx, source):
    """Read an oversized receipt only after the whole result reached an answered request."""
    rows, requests = [], {}
    for key, receipt in content.own_receipts(source):
        ref = receipt.get("ref")
        archived = bool(isinstance(ref, dict) and ref.get("digest") and type(ref.get("chars")) is int)
        raw = None
        visible = (receipt.get("recall_preview") or {}).get("visible")
        if archived and ref["chars"] > 0:
            try:
                if visible:
                    # One fitted request may carry several bodies. Never fetch an oversized result source.
                    saved = visible["request"]
                    if saved["digest"] not in requests:
                        requests[saved["digest"]] = contract.codec().loads(resolve(ctx, saved))["messages"]
                    message = requests[saved["digest"]][visible["message"]]["content"]
                    offset = visible["offset"]
                    value = message[offset:offset + ref["chars"]]
                    if contract.codec().digest(value)["hex"] == ref["digest"]:
                        raw = value
                elif ref["chars"] <= policy.recall.receipt_source_chars:
                    raw = resolve(ctx, ref)
                if raw is not None and len(raw) != ref["chars"]:
                    raw, archived = None, False
            except graph.Gap:
                archived = False
        arguments = receipt_arguments(ctx, receipt, authored=True)
        fact = content.receipt_fact(key, receipt, raw, arguments=arguments)
        knowledge = (receipt.get("recall_preview") or {}).get("knowledge")
        if (raw and visible and knowledge and receipt.get("operation") == "means.knowledge"
                and contract.outcome(receipt) is True and knowledge["digest"] == ref["digest"]):
            fact["knowledge"] = [(item, raw[item["start"]:item["start"] + item["length"]])
                                 for item in knowledge["sources"]]
        rows.append(dict(fact, archived=archived))
    yield from content.project_receipts(rows)


def memory_sources(ctx, sid, turn, view, *, sources=None, log=None, origin_filter=None):
    """Only originating authored material, plus each invocation's own public evidence."""
    if (view != "output" and origin_filter not in ("model_output", "tool_receipt")
            and not content.previous_practice(turn)
            and turn.get("input_kind") not in ("resume", "retry", "reflection")):
        parts = {}
        if not content.user_message(turn):
            parts = experience(ctx, sid, turn)
            # Recover full authored fields when the provider saw only assignment edges.
            for part in turn.get("input_map", {}).get("parts", ()):
                if part["kind"] != "input" or not part.get("excerpt") or not part.get("original"):
                    continue
                name = f"input/{turn['practice_id']}"
                ref = (sources or {}).get(name) if log is None else log.read("source", name).get(name)
                if ref:
                    original = part["original"]
                    raw = resolve(ctx, ref)[:original["length"]]
                    key = "messages.2.user" if turn["input_map"].get("system_split") else "messages.1.user"
                    parts = dict(input={key: raw})
                    turn = dict(turn, input_map=dict(turn["input_map"], parts=[original]))
                break
        if entry := content.memory_input(turn, parts):
            origin, text = entry
            yield dict(view="input", origin=origin, part=origin, body=text)
    if view == "input" or origin_filter in ("user_input", "todo_assignment"):
        return
    model = {}
    if origin_filter != "tool_receipt":
        for row in content.model_fields(turn):
            model[row["part"]] = row["body"]
            yield row
    if turn.get("status") != "done" or origin_filter == "model_output":
        return
    recorded = dict(content.recorded_receipts(turn))
    positions = {key: i for i, key in enumerate(recorded, 1)}
    for row in receipt_facts(ctx, turn):
        key = row["invocation"]
        label = content.memory_receipt(row, positions[key])
        source = dict(view="output", origin="tool_receipt", operation=row["operation"], invocation=key)
        entry = dict(source, part=key, body=label, retrieval=row["indexed"])
        receipt = recorded[key]
        index = receipt.get("submission_index")
        if type(index) is int and not any(k.startswith("arguments.") for k in row["passages"]):
            part = f"submitted.{index + 1}"
            inline = dict(name=receipt.get("name"), arguments=row["fields"].get("arguments", {}))
            if model.get(part) == content.field_text(inline):
                entry["covers_submission"] = part
        yield entry
        for item, body in row.get("knowledge", ()):
            if contract.public_recall_text(body):
                heading = contract.text("knowledge", "source", ref=item["ref"], name=item["name"])
                yield dict(source, part=key + "/" + item["ref"], body=body, caption=label + " · " + heading)
        for field, body in row["passages"].items():
            if not body.strip():
                continue
            kind, _, name = field.partition(".")
            heading = contract.text("memory_labels", kind, value=name).rstrip()
            yield dict(source, part=key + "/" + field, body=body, caption=label + " · " + heading)


def ref(key, entry):
    return dict(source=key, **{k: entry[k] for k in ("chars", "lines", "bytes")})


def number(args, key, default, minimum):
    n = args.get(key, default)
    if type(n) is not int or n < minimum:
        raise ValueError(contract.text("number", "integer", item_key=key, minimum=minimum))
    return n


def slice_text(text, args):
    start = number(args, "offset", 0, 0)
    if start > len(text):
        raise ValueError(contract.text("slice_text", "offset"))
    return text[start:start + number(args, "limit", max(1, len(text)), 1)]


async def source_text(ctx, session, key):
    index = session["sources"]
    if isinstance(key, str) and key.strip() and key in index:
        return resolve(ctx, index[key])
    raise ValueError(contract.text("source_text", "unknown", prefix=contract.search_key()))


def profile_config(ctx, name):
    cfg = ctx.cfg.get("llm") or {}
    return cfg if name == "default" else (cfg.get("profiles") or {}).get(name)


def model_config(ctx, session):
    name = session.get("llm_profile", "default")
    cfg = profile_config(ctx, name)
    if name != "default" and not cfg:
        raise graph.Gap(contract.text("context_messages", "profile", name=repr(name)))
    return cfg


async def status(ctx, session):
    cfg = model_config(ctx, session)
    model = cfg.get("model")
    window = cfg.get("context_length")
    usage = session.get("last_usage") or {}
    used = usage.get("total_tokens")
    return dict(ok=True, model=model, practice_id=session.get("practice_id"), capacity_tokens=window, last_call=usage or None,
                remaining_at_last_completion=window-used if isinstance(window, int) and used is not None else None)


def match_call(source, rank):
    return dict(name="context", arguments=dict(action="match", source=source, rank=rank))


async def match(ctx, session, args):
    key = args.get("source")
    rank = number(args, "rank", 0, 1)
    if not isinstance(key, str) or not key.startswith(contract.search_key()):
        raise ValueError(contract.text("match", "source", prefix=contract.search_key()))
    raw = await source_text(ctx, session, key)
    trace = call(ctx, "codec.json_decode", text=raw)["value"]
    if (trace.get("ticket") != session["ticket"] or trace.get("session") != session["id"]
            or trace.get("project") != session["project"] or key != contract.search_key(trace.get('search'))):
        raise ValueError(contract.text("match", "ownership"))
    rows = trace["ranking"]
    if not rows:
        raise ValueError(contract.text("match", "empty"))
    if rank > len(rows):
        raise ValueError(contract.text("match", "rank", value=len(rows)))
    return dict(ok=True, source=key, collection=trace["collection"], ranked=len(rows),
                match=candidate(ctx, rows[rank - 1], trace),
                guidance=search_guidance(trace["collection"], trace.get("ranking_kind")),
                next=match_call(key, rank + 1) if rank < len(rows) else None)


async def operate(ctx, args, session=None):
    if not session or "sources" not in session:
        return dict(ok=False, error=contract.text("context_messages", "session"))
    action = args.get("action")
    try:
        if action == "status":
            return await status(ctx, session)
        if action == "match":
            return await match(ctx, session, args)
        offset = number(args, "offset", 0, 0)
        limit = number(args, "limit", policy.recall.source_list if action == "list" else policy.recall.page_chars, 1)
        if action == "list":
            rows = [ref(k, v) for k, v in session["sources"].items()]
            end = offset + limit
            return dict(ok=True, total=len(rows), items=rows[offset:end], offset=offset,
                        next_offset=end if end < len(rows) else None)
        if action != "read":
            raise ValueError(contract.text("context_messages", "action"))
        key = args.get("source")
        text = await source_text(ctx, session, key)
        out = dict(ok=True, source=key, **describe(text))
        page = slice_text(text, dict(offset=offset, limit=limit))
        end = offset + len(page)
        out.update(offset=offset, text=page, next_offset=end if end < len(text) else None)
        return out
    except (KeyError, TypeError, ValueError) as exc:
        return dict(ok=False, error=str(exc), code="context")


def encode(ctx, value):
    return call(ctx, "codec.json_encode", value=value)["text"]


def estimate(text):
    ascii_chars = len(text.encode("ascii", errors="ignore"))
    width = policy.context.ascii_per_token
    return (ascii_chars + width - 1) // width + len(text) - ascii_chars


def _file_text(ctx, session, file):
    source = file["source"]
    entry = session.get("sources", {}).get(source)
    if not entry:
        raise graph.Gap(contract.text("context_messages", "source_missing"))
    original = resolve(ctx, entry)
    start = file.get("offset", 0)
    body = original[start:start + file["chars"]]
    if len(body) != file["chars"]:
        raise graph.Gap(contract.text("context_messages", "source_missing"))
    return body


def restore_files(ctx, session, turn, written):
    """Recreate a recorded request's file bindings in the active private workspace."""
    mapping = turn.get("input_map", {})
    for parts in (mapping.get("parts", ()), *mapping.get("message_parts", {}).values()):
        for part in parts:
            if not (file := part.get("workspace_file")) or file["digest"] in written:
                continue
            digest = file["digest"]
            if "exec" not in session["catalog"] or file["path"] != _workspace.excerpt_path(digest):
                raise graph.Gap(contract.text("context_messages", "source_missing"))
            _workspace.write_excerpt(ctx, session, digest, lambda: _file_text(ctx, session, file))
            written.add(digest)


def _file_binding(focus, part, number):
    """Describe the original characters, never the fitted notice or a replayed query."""
    if part["kind"] in ("result", "evidence") and part.get("invocation"):
        file = dict(source="result/" + part["invocation"], chars=part["length"] - part.get("prefix", 0))
        start = part["start"] + part.get("prefix", 0)
    else:
        file = dict(source=f"input/{number}", offset=part["start"], chars=part["length"])
        start = part["start"]
    if not focus.get("workspace"):
        return file
    if number == focus["first"] or part["kind"] == "input":
        text = focus["original_text"][start:start + file["chars"]]
    else:
        # Older checkpoints saved pointer coordinates before files were available.
        try:
            text = focus["file_text"](file)
        except graph.Gap:
            return file
    digest = contract.codec().digest(text)["hex"]
    if digest not in focus["unavailable"]:
        file.update(digest=digest, path=_workspace.excerpt_path(digest), **describe(text))
    return file


def _notice(focus, part, file=None, *, paired=False):
    if file is None:
        file = _file_binding(focus, part, focus["first"])
    fields = dict(chars=file["chars"])
    if file.get("path"):
        fields.update(path=file["path"], lines=file["lines"], bytes=file["bytes"])
    if part["kind"] == "input":
        key = "assignment_source" if "path" in fields else "assignment_unavailable"
        return "\n\n" + contract.text("recall", key, **fields)
    if part["kind"] == "result" and part.get("invocation"):
        slot = part["slot"]
        receipt = focus["receipts"][slot]
        target = receipt.get("visible_args") if not paired else None
        encode = contract.codec().dumps
        inline = " " + encode(target, ensure_ascii=False, separators=(",", ":")) if target else ""
        label = contract.text("notice", "result", value=slot+1, item_name=part["name"], id=part["invocation"],
                              status=contract.receipt_status(part), target=inline)
        if not paired and receipt.get("argument_source") and slot < len(focus.get("calls", ())):
            omitted = [key for key in focus["calls"][slot]["arguments"] if key not in (target or {})]
            label += "\n" + contract.text("notice", "arguments", fields=encode(omitted, ensure_ascii=False),
                                          source=receipt["argument_source"])
        dropped = receipt.get("dropped_chars")
        if dropped and any(dropped.values()):
            label += contract.text("notice", "dropped", value=dropped.get('out', 0), value1=dropped.get('err', 0))
    elif part["kind"] == "evidence" and part.get("invocation"):
        label = contract.text("notice", "receipt", invocation=part["invocation"], item_name=part["name"],
                              status=contract.receipt_status(part))
    else:
        origin = part["kind"]
        if origin == "result":
            origin = contract.text("notice", "history")
        elif origin in ("evidence", "done", "history", "diagnostic"):
            origin = contract.text("notice", origin)
            if part.get("evidence_count"):
                origin = contract.text("notice", "evidence_group", count=part["evidence_count"])
        elif origin == "received":
            origin = contract.text("notice", "received_label")
        if part.get("submitted"):
            origin = contract.text("notice", "submitted", number=part["number"])
        if part["kind"] in ("received", "done"):
            origin += contract.text("notice", "received", value=part['slot'] + 1, number=part['number'])
        elif part["kind"] == "assignment":
            origin = contract.text("notice", "assignment", number=part['number'], value=part['slot'] + 1)
        elif part["kind"] == "outputs":
            source = contract.text("notice", "sibling" if part["source"] == "sibling" else "child")
            origin = contract.text("notice", "outputs", count=part["count"], source=source)
            if part.get("assignments"):
                origin += contract.text("notice", "includes")
        label = contract.text("notice", "reference", origin=origin, start=part['start'])
    key = "pointer" if "path" in fields else "pointer_unavailable"
    return "\n\n" + contract.text("recall", key, label=label, **fields)


def _archive_span(focus, first, end, *, batch=None, **fields):
    """Always address the original input, even when regrouping shorter notices."""
    if end <= first + 1 and batch is None:
        return False
    group = focus["parts"][first:end]
    if any(p["kind"] == "pointer" and p["number"] != focus["first"] for p in group):
        return False
    # Preserve native actions and the final boundary of every child return.
    # Only a complete batch can be replaced when its arguments alone cannot fit.
    originals = [part.get("original", part) for part in group]
    if len(originals) == 1 and originals[0]["kind"] == "history":
        return False
    if batch is None and focus.get("actions") and any(
            p["kind"] == "done" or _messages.action_for(focus, p) for p in originals):
        return False
    start, last = originals[0]["start"], originals[-1]
    if all((p["kind"] == "evidence" and p.get("invocation")) or p.get("evidence_count") for p in originals):
        fields["evidence_count"] = sum(p.get("evidence_count", 1) for p in originals)
    source = dict(kind="history", start=start, length=last["start"] + last["length"] - start)
    if batch is not None:
        source["batch"] = batch
        if len(originals) == 1 and originals[0]["kind"] == "result":
            # The result's own Archive notice also identifies its saved arguments.
            source["single_receipt"] = originals[0]
    return _replace(focus, first, end, {**source, **fields})


def _group_outputs(focus):
    parts = focus["parts"]
    start = 0
    while start < len(parts):
        first = parts[start].get("original", parts[start])
        if first["kind"] not in ("received", "assignment", "done"):
            start += 1
            continue
        sibling = first["kind"] == "received"
        kinds = ("received",) if sibling else ("assignment", "done")
        end = start
        count = 0
        while end < len(parts):
            kind = parts[end].get("original", parts[end])["kind"]
            if kind not in kinds:
                break
            count += kind != "assignment"
            end += 1
        source = "sibling" if sibling else "child"
        if _archive_span(focus, start, end, kind="outputs", source=source, count=count, assignments=end-start > count):
            return True
        start = end
    return False


def assignment_excerpt(text, part):
    """Project the same literal ranges into the prompt and retrieval without parsing goals."""
    edge = policy.context.assignment_edge_chars
    fields = part.get("authored") or [dict(field="input", start=0, length=len(text))]
    chunks, spans = [], []
    cursor = position = 0

    def append(value):
        nonlocal position
        chunks.append(value)
        position += len(value)

    for field in fields:
        start = field["start"]
        end = start + field["length"]
        append(text[cursor:start])
        head, tail = start + edge, end - edge
        ranges = [(start, end)] if head >= tail else [(start, head), (tail, end)]
        cursor = start
        for a, b in ranges:
            if a > cursor:
                append("\n" + contract.text("recall", "assignment_gap", start=cursor, length=a-cursor) + "\n")
            spans.append(dict(field=field["field"], start=position, length=b-a, source_start=a))
            append(text[a:b])
            cursor = b
    append(text[cursor:])
    return "".join(chunks), spans


def _replace(focus, first, end, source, *, force=False):
    text, parts = focus["text"], focus["parts"]
    size = sum(p["length"] for p in parts[first:end])
    item = source.get("single_receipt", source)
    number = focus.get("assignment_number", focus["first"]) if source["kind"] == "input" else focus["first"]
    file = _file_binding(focus, item, number)
    notice = _notice(focus, item, file, paired=_messages.action_for(focus, source))
    binding = dict(workspace_file=file) if file.get("path") else {}
    if source["kind"] == "input":
        if source.get("excerpt"):
            return False
        excerpt, spans = focus.get("assignment_excerpt") or assignment_excerpt(focus["text"][:size], source)
        if not spans or len(excerpt) + len(notice) >= size:
            return False
        focus["text"] = excerpt + notice + focus["text"][size:]
        parts[first:end] = [dict(source, length=len(excerpt)+len(notice), authored=spans,
                                 excerpt=True, original=source,
                                 source_number=number, **binding)]
        return True
    if source["kind"] == "assignment" and _messages.action_for(focus, source):
        # Native calls already carry the assignment. A pointer saves no space.
        return False
    overhead = 0
    if "batch" in source:
        for part in parts[first:end]:
            if action := _messages.action_for(focus, part):
                overhead += len(contract.codec().dumps(action, ensure_ascii=False)) + policy.context.action_overhead
    if not force and len(notice) >= size + overhead:
        return False
    offset = sum(p["length"] for p in parts[:first])
    focus["text"] = text[:offset] + notice + text[offset+size:]
    parts[first:end] = [dict(kind="pointer", number=focus["first"], length=len(notice),
                             start=source["start"], original=source, **binding)]
    return True


def _refresh_files(focus):
    """Bind retained pointers from their recorded ranges, including pre-file checkpoints."""
    _ranges(focus)
    chunks = []
    for part, text in _messages.fragments(focus):
        if part["kind"] == "pointer" and not part.get("shared_failure") or part.get("excerpt"):
            original = part["original"]
            item = original.get("single_receipt", original)
            file = part.pop("workspace_file", None)
            if file and (not focus["workspace"] or file["digest"] in focus["unavailable"]):
                file = dict(chars=file["chars"])
            if not file or file.get("path") and "lines" not in file:
                number = part.get("source_number", part.get("number"))
                file = _file_binding(focus, item, number)
            if file.get("path"):
                part["workspace_file"] = file
            notice = _notice(focus, item, file, paired=_messages.action_for(focus, original))
            if part.get("excerpt"):
                prefix = focus["original_text"][:item["length"]]
                excerpt, spans = focus.get("assignment_excerpt") or assignment_excerpt(prefix, item)
                part["authored"] = spans
                text = excerpt + notice
            else:
                text = notice
            part["length"] = len(text)
        chunks.append(text)
    focus["text"] = "".join(chunks)


def _write_files(ctx, session, focus):
    """Only the final fitted ranges become workspace files. A failed write removes its claim."""
    failed = False
    for part in focus["parts"]:
        if not (file := part.get("workspace_file")) or file["digest"] in focus["written"]:
            continue
        digest = file["digest"]
        item = part["original"].get("single_receipt", part["original"])
        def body():
            if part.get("number") == focus["first"] or part.get("excerpt"):
                start = item["start"] + (item.get("prefix", 0) if "offset" not in file else 0)
                return focus["original_text"][start:start + file["chars"]]
            return focus["file_text"](file)
        try:
            path = _workspace.write_excerpt(ctx, session, digest, body)
        except graph.Gap:
            path = None
        if path != file["path"]:
            failed = True
            focus["unavailable"].add(digest)
        else:
            focus["written"].add(digest)
    return not failed


def _ranges(focus):
    parts = focus["parts"]
    if "original_size" not in focus:
        focus["original_size"] = len(focus["text"])
        start = 0
        for part in parts:
            part["start"] = start
            start += part["length"]


def _batches(parts):
    """Yield complete issuing practices, including all of their child and step evidence."""
    owner = None
    for index, part in enumerate(parts):
        source = part.get("original", part)
        if source["kind"] == "diagnostic":
            break
        if source["kind"] in ("result", "assignment"):
            number = source.get("number")
        else:
            number = source.get("batch")
        if number is not None and number != owner:
            if owner is not None:
                yield owner, first, index
            owner, first = number, index
    else:
        index = len(parts)
    if owner is not None:
        yield owner, first, index


def _evict_oldest(focus):
    """Keep the opening input and latest return intact. The Archive keeps the originals."""
    parts = focus["parts"]
    batch = next(_batches(parts), None)
    if not batch or not focus.get("previous") or batch[0] >= focus["previous"]:
        return False
    owner, first, end = batch
    # Later paging still addresses this round's complete pre-fit input.
    _ranges(focus)
    start = sum(p["length"] for p in parts[:first])
    stop = start + sum(p["length"] for p in parts[first:end])
    focus["text"] = focus["text"][:start] + focus["text"][stop:]
    del parts[first:end]
    focus.get("reasoning", {}).pop(owner, None)
    evicted = focus.setdefault("evicted_batches", {})
    evicted.setdefault("first", owner)
    evicted.update(last=owner, count=evicted.get("count", 0) + 1)
    return True


def _reduce(focus, *, only=None, keep_batch=False):
    parts = focus["parts"]
    _ranges(focus)

    def shorten(i):
        return parts[i]["kind"] != "pointer" and _replace(focus, i, i+1, parts[i])

    if only is not None:
        return shorten(only)

    def original(i):
        return parts[i].get("original", parts[i])

    def archive_older(first, end, **fields):
        for i in range(first, end):
            if shorten(i):
                # Coalesce prior references while the newer receipts are still visible.
                if all(p["kind"] == "pointer" for p in parts[first:i]):
                    _archive_span(focus, first, i+1, **fields)
                return True
        return _archive_span(focus, first, end, **fields)

    # A rejection adds diagnostic blocks after the actual results. They do not
    # change which operation was the latest one, even after a block is paged.
    latest = len(parts)-1
    while latest > 0 and original(latest)["kind"] == "diagnostic":
        latest -= 1
    retry = latest < len(parts)-1
    if (latest > 1 and original(latest)["kind"] in ("done", "received")
            and (original(latest-1)["kind"] in ("assignment", "evidence")
                 or original(latest-1).get("evidence_count"))):
        # A child returns one reply. Its nested receipts are history, not the caller's assignment.
        start = latest
        while start > 1 and (original(start-1)["kind"] == "evidence" or original(start-1).get("evidence_count")):
            start -= 1
        if start > 1 and original(start-1)["kind"] == "assignment":
            start -= 1
        first = start + int(original(start)["kind"] == "assignment")
        if archive_older(1, start) or archive_older(first, latest):
            return True
        order = range(start, len(parts))
    elif original(latest).get("checklist_call"):
        owner = original(latest)["checklist_call"]
        start = latest
        while start > 1 and original(start).get("checklist_call") == owner:
            start -= 1
        if archive_older(1, start) or archive_older(start+1, latest+1, checklist_call=owner):
            return True
        order = range(start, len(parts))
    elif retry or (latest > 0 and original(latest)["kind"] == "result"):
        if archive_older(1, latest):
            return True
        order = list(range(max(1, latest), len(parts)))
        order.sort(key=lambda i: parts[i]["length"], reverse=True)
    else:
        order = range(1, len(parts))
    if any(shorten(i) for i in order):
        return True
    if _group_outputs(focus) or _archive_span(focus, 1, latest+1):
        return True
    if keep_batch:
        return False
    if focus.get("actions"):
        for owner, first, end in _batches(parts):
            if _archive_span(focus, first, end, batch=owner):
                return True
    return shorten(0)


def number_notes(matches):
    slots = {(m["id"], m["revision"]): m["index"] for m in matches if "index" in m}
    next_slot = max(slots.values(), default=0) + 1
    for m in matches:
        key = m["id"], m["revision"]
        if key not in slots:
            slots[key] = next_slot
            next_slot += 1
        m["index"] = slots[key]


def note_bindings(matches):
    return list({m["index"]: dict(index=m["index"], id=m["id"], revision=m["revision"])
                 for m in matches}.values())


def visible_notes(turn):
    matches = list(turn.get("note_matches", ()))
    choices = turn.get("input_map", {}).get("state", {}).get("checklist_choices", ())
    visible = {(b["index"], b["id"], b["revision"]) for b in choices}
    return [m for m in matches if (m.get("index"), m["id"], m["revision"]) in visible]


def _note_blocks(matches):
    number_notes(matches)
    methods = {}
    for match in matches:
        key = match["id"], match["revision"]
        methods.setdefault(key, []).append(match)
    for group in methods.values():
        first = group[0]
        opened = any(match.get("source") == "opened" for match in group)
        headings = contract.text("recall", "opened") if opened else contract.text("recall", "ranked")
        link = contract.text("recall", "method_link", index=first["index"])
        title = " / ".join(" ".join(label.split()) for label in first.get("path", ()))
        note = contract.text("recall", "note", headings=headings, link=link, title=title,
                             overview=checklists.situation(first["overview"]))
        points = [contract.text("recall", "focus", items=point) for point in first.get("focus", ()) if point]
        yield first, "\n".join([note, *points])


def compact_notes(matches):
    blocks = [text for _, text in _note_blocks(matches)]
    return "\n".join([contract.text("recall", "notes"), *blocks]) if blocks else ""


def input_text(focus):
    origin = focus.get("origin")
    if not origin:
        return focus["text"], list(focus["parts"])
    parts = [dict(part) for part in focus["parts"]]
    boundary = parts[0]["length"]
    text, parts = _dialogue.present(focus["text"], parts)
    rendered, prefix, suffix = contract.input_block(origin, text[:boundary])
    parts[0].update(length=len(rendered), prefix=prefix, suffix=suffix)
    return rendered + text[boundary:], parts


async def block_fits(ctx, session, text, *, budget=None, counts=None):
    capacity = session.get("capacity_tokens")
    if not capacity:
        return True
    if budget is None:
        budget = capacity - contract.output_reserve(capacity)
    if len(text.encode("utf-8")) + policy.context.inline_margin <= budget:
        return True
    return await _block_size(ctx, session, text, budget=budget, counts=counts) <= budget


async def _block_size(ctx, session, text, *, budget=None, counts=None):
    payload = dict(llm_profile=session.get("llm_profile", "default"), messages=[dict(role="user", content=text)])
    if budget is None:
        size = await ctx.api.acall("llm.input_size", payload, caller=None)
    else:
        size = await contract.measure(ctx, payload, budget=budget, counts=counts)
    if not size.get("ok"):
        raise graph.Gap(size.get("error") or contract.text("fit", "measure"))
    return size.get("input_tokens", estimate(text))


def ordered_quotes(matches):
    return sorted(matches, key=lambda hit: (hit["number"], hit.get("view") == "output" or hit["origin"] == "model_output",
                                            hit["part"], hit["offset"]))


def _quoted_body(index, hit):
    quote = contract.template("recall", "memory_line")
    lines = [_inputs.memory_header(index, hit)]
    if hit["origin"] != "tool_receipt":
        text = hit["text"]
        # The index contains only the authored values joined by a newline.
        # Project labels at display time, including for an excerpt inside one field.
        offset = hit["offset"]
        labels = {max(0, span["start"] - offset): span["field"] for span in hit.get("fields", ())
                  if span["start"] < offset + len(text) and span["start"] + span["length"] > offset}
        cursor = 0
        for line in text.split("\n"):
            if cursor in labels:
                lines.append(contract.text("recall", "memory_field", field=labels[cursor]))
            lines.append(quote.substitute(line=line))
            cursor += len(line) + len("\n")
    lines.append(contract.text("recall", "memory_close"))
    return "\n".join(lines)


def indexing_notice(lookup):
    cache = lookup.get("cache", {})
    for key in ("pending_practices", "pending_ranges"):
        if count := cache.get(key):
            return contract.text("recall", key, count=count)


def _memory_notice(focus, turn):
    if "entry_notice" in focus:
        return focus["entry_notice"]
    lookup = turn.get("memory_lookup") or focus.get("retained_memory") or {}
    state = lookup.get("state")
    if state == "unavailable":
        return contract.text("recall", "memory_error")
    notices = []
    if lookup.get("vector_error"):
        notices.append(contract.text("recall", "memory_vector_error"))
    elif lookup.get("fulltext", {}).get("error"):
        notices.append(contract.text("recall", "memory_fulltext_error"))
    if notice := indexing_notice(lookup):
        notices.append(notice)
    if state == "selection_unavailable":
        notices.append(contract.text("recall", "memory_selection_error"))
    return "\n".join(notices)


def memory_quotes(focus, turn, messages, mapped, tools=()):
    matches = focus.get("memories", [])
    notice = None if focus.get("omit_memory_notice") else _memory_notice(focus, turn)
    if matches:
        lines = [contract.text("recall", "memory_title"),
                 contract.text("recall", "memory_count", count=len(matches), limit=policy.recall.automatic_memory)]
        reader = next((tool for tool in tools if tool["name"] == "memory"), {})
        actions = set(_schema.actions(reader))
        if not any("index" in form.get("enum", {}) for form in reader.get("forms", ())):
            actions.discard("read")
        guidance = [hint for action, hint in contract.section("recall")["memory_guidance"].items() if action in actions]
        if guidance:
            lines.append(contract.text("recall", "memory_actions", actions=", ".join(guidance)))
        if notice:
            lines.append(notice)
        for index, hit in enumerate(ordered_quotes(matches), 1):
            lines.append(_quoted_body(index, hit))
        lines.append(contract.text("recall", "memory_end"))
    elif notice:
        lines = [notice]
    else:
        return
    _inputs.insert_reference(messages, mapped, "memory_quote", "\n".join(lines))


async def _memory_levels(ctx, session, matches):
    """Keep recorded outcomes intact when shortening quotes."""
    compact, upgrades = [], []
    indices = {id(hit): index for index, hit in enumerate(ordered_quotes(matches), 1)}
    for i, hit in enumerate(matches):
        item = hit
        if hit["origin"] != "tool_receipt" and hit.get("view") and len(hit["text"]) > policy.recall.digest_chars:
            excerpt = dict(item, text=hit["text"][:policy.recall.digest_chars],
                           limit=policy.recall.digest_chars, excerpt=True)
            # A notice can cost more than the omitted text. Compare just this row
            # locally before searching the lengths of whole, bound requests.
            index = indices[id(hit)]
            short = await _block_size(ctx, session, _quoted_body(index, excerpt))
            if short < await _block_size(ctx, session, _quoted_body(index, item)):
                upgrades.append((i, item))
                item = excerpt
        compact.append(item)
    return compact, upgrades


def _share_failed_evidence(focus):
    """Keep each delegated invocation addressable and the latest copy of its failure intact."""
    if not any(p.get("failure_origin") and p["kind"] == "evidence" for p in focus["parts"]):
        return
    latest = {}
    rows = list(_messages.fragments(focus))
    boundaries = {first for _, first, _ in _batches(focus["parts"])}
    for index in reversed(range(len(rows))):
        part, value = rows[index]
        if index in boundaries:
            latest.clear()
        if part["kind"] != "evidence" or not (origin := part.get("failure_origin")):
            continue
        if origin not in latest:
            latest[origin] = part["invocation"]
            continue
        ref = "\n\n" + contract.text("receipt", "same_failure", id=part["invocation"],
                                    name=part["name"], latest=latest[origin])
        if len(ref) < len(value):
            _ranges(focus)
            rows[index] = dict(kind="pointer", number=focus["first"], length=len(ref), start=part["start"],
                               original=part, shared_failure=latest[origin]), ref
    focus.update(parts=[p for p, _ in rows], text="".join(text for _, text in rows))


def recorded_file_listing(turn):
    """Only a complete snapshot, including a confirmed empty one, can supply paths."""
    items = turn.get("file_listing", [])
    return items if not turn.get("file_error") and turn.get("file_count") == len(items) else None


def _ticket_paths(turn):
    """Project a complete correction snapshot as quoted data outside the task and retrieval query."""
    items = recorded_file_listing(turn)
    if turn.get("input_kind") != "retry" or not items:
        return ""
    if sum(len(item["path"]) for item in items) > policy.recall.inline_chars:
        return ""
    paths = contract.codec().dumps([item["path"] for item in items], ensure_ascii=False, separators=(",", ":"))
    if len(paths) > policy.recall.inline_chars:
        return ""
    return "\n\n" + contract.text("user", "ticket_paths", paths=paths)


def _archived_failures(focus):
    """A grouped Archive pointer can replace the last visible copy of a failure ID."""
    if not focus.get("failed_ids"):
        return ""
    visible = set()
    for part in focus["parts"]:
        source = part.get("original", part)
        visible.add(source.get("single_receipt", source).get("invocation"))
    missing = [key for key in focus["failed_ids"] if key not in visible]
    return "\n\n" + contract.text("receipt", "archived_failures", failed_ids=", ".join(missing)) if missing else ""


async def _pressure_notice(ctx, measure, counts, size, remaining, reserve, sections):
    """Measure a transient tail advisory without displacing fitted evidence."""
    if not 0 < remaining - reserve < reserve:
        return None
    output = min(remaining, size.get("max_output_tokens", remaining))
    extra = "\n" + contract.text("recall", "pressure", remaining=output)
    if any(tool["function"]["name"] == "todo" for tool in measure["tools"]):
        extra += " " + contract.text("recall", "pressure_todo")
    messages = measure["messages"]
    last = dict(messages[-1], content=messages[-1]["content"] + extra)
    trial = dict(measure, messages=[*messages[:-1], last])
    size = await contract.measure(ctx, trial, counts=counts)
    if not size.get("ok") or "input_tokens" not in size:
        return None
    size = await contract.verify_count(ctx, trial, size, counts=counts)
    if size["capacity"] - size["input_tokens"] < reserve:
        return None
    messages[-1] = last
    list(sections.values())[-1].append(dict(kind="return_guide", length=len(extra)))
    return size


async def _page_batch(ctx, focus, measure, sections, size, budget, counts):
    """Charge only the visible bodies of the returning batch against free input space."""
    parts = focus["parts"]
    first, end = 0, len(parts)
    if latest := focus.get("previous"):
        batch = next((row for row in _batches(parts) if row[0] == latest), None)
        if not batch:
            return False
        _, first, end = batch
    candidates = {part["invocation"]: index for index, part in enumerate(parts[first:end], first)
                  if part["kind"] in ("result", "evidence") and part.get("invocation")
                  and not part.get("step_practices")}
    if not candidates:
        return False
    messages = list(measure["messages"])
    shift = int(messages[1]["role"] == "system")
    widths = {}
    for key, spans in sections.items():
        index = int(key.split(".")[1]) + shift
        text = messages[index]["content"]
        offset = 0
        pieces = []
        for span in spans:
            end = offset + span["length"]
            invocation = span.get("invocation")
            if invocation in candidates and span["kind"] in ("result", "evidence"):
                start = offset + span.get("prefix", 0)
                stop = end - span.get("suffix", 0)
                widths[candidates[invocation]] = len(text[start:stop].encode("utf-8"))
                pieces.extend((text[offset:start], text[stop:end]))
            else:
                pieces.append(text[offset:end])
            offset = end
        messages[index] = dict(messages[index], content="".join(pieces))
    divisor = policy.context.receipt_divisor
    if not widths or sum(widths.values()) * (divisor - 1) <= budget - size["input_tokens"]:
        return False
    prefix = dict(measure, messages=messages)
    base = await contract.measure(ctx, prefix, counts=counts)
    if not base.get("ok"):
        raise graph.Gap(base.get("error") or contract.text("fit", "measure"))
    size = await contract.verify_count(ctx, measure, size, counts=counts)
    base = await contract.verify_count(ctx, prefix, base, counts=counts)
    free = budget - base["input_tokens"]
    if free < 0 or size["input_tokens"] - base["input_tokens"] <= free // divisor:
        return False
    _ranges(focus)
    return any(_replace(focus, i, i+1, focus["parts"][i])
               for i in sorted(widths, key=widths.get, reverse=True))


async def fit(ctx, session, focus, turn, system, tools, note=None, *, render=None, select_memory=None):
    capacity = session.get("capacity_tokens")
    counts = {}
    previous = None
    focus.update(workspace=any(tool["name"] == "exec" for tool in tools),
                 file_text=lambda file: _file_text(ctx, session, file),
                 original_text=focus["text"], written=set(), unavailable=set())

    def archive_guidance(has_workspace_file):
        notes = []
        if has_workspace_file:
            if not any(tool["name"] == "todo" for tool in tools):
                notes.append(contract.text("recall", "overflow_local"))
            else:
                notes.append(contract.text("recall", "overflow_short" if compact_archive else "overflow"))
        omitted = [p["original"].get("single_receipt", p["original"]) for p in focus["parts"]
                   if (p["kind"] == "pointer" or p.get("excerpt"))
                   and not p.get("shared_failure") and not p.get("workspace_file")]
        if omitted and not has_workspace_file:
            notes.append(contract.text("recall", "overflow_unavailable"))
        if any(p["kind"] in ("result", "evidence") and p.get("invocation") for p in omitted):
            for tool in tools:
                if tool["name"] == "memory" and any(
                        "read" in form.get("enum", {}).get("action", ())
                        and "output" in form["enum"].get("view", ())
                        and {"number", "part", "offset", "limit"} <= _schema.form_fields(form)
                        for form in tool.get("forms", ())):
                    notes.append(contract.text("recall", "overflow_memory"))
                    break
                if tool["name"] == "context" and "read" in _schema.actions(tool):
                    notes.append(contract.text("recall", "overflow_context"))
                    break
        return "\n".join(notes)

    deferred = ""
    held = level = None
    ticket_paths = _ticket_paths(turn)
    original_count = len(focus.get("memories", ()))
    _share_failed_evidence(focus)
    if not focus.get("detached_receipts"):
        _messages.bind(focus)
    if any(p["kind"] == "pointer" for p in focus["parts"]):
        _refresh_files(focus)
    offset = 0
    for index, part in enumerate(focus["parts"]):
        length = part["length"]
        fits = focus.get("assignment_fits") if index == 0 and part["kind"] == "input" else None
        if fits is None and part["kind"] != "pointer":
            fits = await block_fits(ctx, session, focus["text"][offset:offset+length], counts=counts)
        if fits is False:
            _reduce(focus, only=index)
        offset += focus["parts"][index]["length"]
    outside = contract.text("recall", "outside")
    compact_archive = False
    while True:
        has_workspace_file = any(part.get("workspace_file") for part in focus["parts"])
        visible = [] if deferred else list(turn.get("note_matches", ()))
        configuration = (bool(deferred), has_workspace_file, focus.get("evicted_batches", {}).get("last"),
                         tuple(sorted(focus.get("detached_owners", ()))),
                         len(focus.get("memories", ())),
                         len(focus.get("recent_tools", ())), len(focus.get("selected_tools", ())),
                         tuple((p.get("invocation"), p["length"], p.get("archived"))
                               for p in focus["parts"] if p["kind"] in ("result", "evidence")))
        if configuration != previous:
            previous = configuration
            if render:
                system = render(visible, has_workspace_file)
            schemas = _schema.native_signatures(tools)
            tool_cost = estimate(encode(ctx, schemas))
        archive_note = archive_guidance(has_workspace_file)
        candidates = note if visible else ""
        variant = focus.get("note_variant")
        notices = "\n".join(n for n in (variant, note if not candidates else "") if n)
        guide = _archived_failures(focus)
        background = _inputs.system(focus, system, notices)
        if focus.get("actions") or focus.get("rejected_actions") or focus.get("detached_owners"):
            messages, mapped = _messages.compose(focus, background)
            sections = focus["message_map"]["message_parts"]
        else:
            body, mapped = input_text(focus)
            messages = [dict(role="system", content=background), dict(role="user", content=body)]
            sections = {"messages.1.user": mapped}
        if focus.get("knowledge"):
            from . import _knowledge
            _knowledge.quotes(focus, messages, mapped)
        memory_quotes(focus, turn, messages, mapped, tools)
        if evicted := focus.get("evicted_batches"):
            omitted = "\n\n" + contract.text("recall", "evicted", **evicted)
            messages[1]["content"] += omitted
            mapped.append(dict(kind="return_guide", length=len(omitted)))
        _messages.append_guides(focus, messages, sections, _batches, ticket_paths, archive_note, guide)
        if candidates:
            _messages.append_notes(messages, sections, "\n\n" + candidates)
        if schemas:
            _inputs.split_system(messages, focus, session.get("llm_profile"))
        measure = dict(messages=messages, tools=schemas)
        if schemas and (boundary := _inputs.native_prefix(focus.get("system_map"))):
            measure["native_prefix_chars"] = boundary
            measure["native_tail_state"] = True
        if schemas and focus.get("native_tail_tools"):
            measure["native_tail_tools"] = focus["native_tail_tools"]
        if "llm_profile" in session:
            measure["llm_profile"] = session["llm_profile"]
        size = await contract.measure(ctx, measure, counts=counts)
        if not size.get("ok"):
            raise graph.Gap(size.get("error") or contract.text("fit", "measure"))
        if "input_tokens" in size:
            used, capacity = size["input_tokens"], size["capacity"]
        else:
            used = tool_cost + estimate(encode(ctx, messages))
        if capacity:
            reserve = contract.output_reserve(capacity)
            fits = used < capacity and capacity - used >= reserve
            if ("input_tokens" in size and level is None
                    and await _page_batch(ctx, focus, measure, sections, size, capacity - reserve, counts)):
                continue
        else:
            fits = True
        if not fits and _evict_oldest(focus):
            continue
        paired_reasoning = focus.get("reasoning") and any(m.get("reasoning_blocks") for m in messages)
        if not fits and paired_reasoning and not focus.get("require_reasoning"):
            owner = min(focus["reasoning"])
            del focus["reasoning"][owner]
            focus["reasoning_omitted_through"] = owner
            continue
        if not fits and ticket_paths:
            ticket_paths = ""
            continue
        if not fits and focus.get("knowledge"):
            focus["knowledge"].pop()
            continue
        if not fits and focus.get("recent_tools"):
            # Drop old references before any forms granted by the current batch.
            focus["recent_tools"].pop(0)
            continue
        if not fits and level is None and focus.get("memories"):
            # Establish the fitting task, returning batch and Notes before spending space on quotations.
            held, focus["memories"] = focus["memories"], []
            continue
        if not fits and level is None and focus.get("selected_tools"):
            # Shed the last optional reference. Independent grants are re-projected.
            focus["selected_tools"].pop()
            continue
        if fits and select_memory is not None:
            # Pointers no longer supply the original assignment or step replies.
            focus["memories"] = await select_memory()
            original_count = len(focus["memories"])
            select_memory = None
            continue
        if fits and held:
            compact, upgrades = await _memory_levels(ctx, session, held)
            finding_prefix = True
            low, high = 0, len(compact)
            level = high
            focus["memories"], held = compact, None
            continue
        if level is not None:
            # The empty projection already fits. Each trial rebinds the actual Archive menu.
            if fits:
                low = level
            else:
                high = level - 1
            if finding_prefix and low == high:
                # Restore full quotes even if a lower-ranked record did not fit.
                finding_prefix = False
                compact = compact[:low]
                upgrades = [(i, hit) for i, hit in upgrades if i < low]
                high += len(upgrades)
            if low < high or level != low:
                level = (low + high + 1) // 2
                selected = compact[:level]
                for i, full in upgrades[:max(0, level - len(compact))]:
                    selected[i] = full
                focus["memories"] = selected
                continue
        if fits:
            # A fitting estimate can still consume most of the reply budget.
            # Count only the chosen projection, after all optional input trials.
            size = await contract.verify_count(ctx, measure, size, counts=counts)
            if size.get("exact"):
                used = size["input_tokens"]
                if capacity - used < reserve:
                    # Re-enter ordinary fitting with the cached count for this layout.
                    level = None
                    continue
            if not _write_files(ctx, session, focus):
                _refresh_files(focus)
                level = None
                continue
            if capacity:
                advised = await _pressure_notice(ctx, measure, counts, size, capacity-used, reserve,
                                                 sections)
                if advised:
                    size, used = advised, advised["input_tokens"]
            if deferred:
                turn["notes_outside_window"] = True
                turn["note_omitted"] = contract.text("fit", "note_full")
            break
        if not focus.get("omit_memory_notice") and _memory_notice(focus, turn):
            focus["omit_memory_notice"] = True
            continue
        # A short Note can introduce a much larger native tool menu. Measure the
        # complete request without those bindings before shortening the assignment.
        if not deferred and note:
            deferred, note = note, outside
            continue
        if deferred and note:
            note = ""
            continue
        if not _reduce(focus, keep_batch=paired_reasoning):
            if paired_reasoning:
                # Some providers reject a replayed native call without its reasoning.
                # Keep the entire return as history when even its compact form is too large.
                owner = min(focus["reasoning"])
                _messages.detach(focus, owner)
                focus["reasoning_omitted_through"] = owner
                if any(p["kind"] == "pointer" for p in focus["parts"]):
                    _refresh_files(focus)
                continue
            if archive_note and not compact_archive:
                compact_archive = True
                continue
            raise graph.Gap(contract.text("fit", "capacity", used=used, capacity=capacity, value=max(reserve, 1)))
        if deferred:
            note, deferred = deferred, ""
    for key in ("original_text", "file_text", "written", "unavailable", "workspace"):
        focus.pop(key)
    focus["request"] = measure
    focus["mapped_parts"] = mapped
    if "knowledge_lookup" in turn:
        turn["knowledge_lookup"]["shown"] = [row["ref"] for row in focus.get("knowledge", ())]
    if (audit := turn.get("memory_lookup") or focus.get("retained_memory")) is not None:
        audit["shown"] = [dict({k: v for k, v in hit.items() if k != "text"}, index=i,
                               observations=hit.get("observations", []))
                          for i, hit in enumerate(ordered_quotes(focus.get("memories", [])), 1)]
        if audit["state"] == "matched":
            audit["state"] = "shown" if audit["shown"] else "outside_window"
            if len(audit["shown"]) < original_count:
                audit["omitted"] = "window"
    session["capacity_tokens"] = capacity
    turn.pop("capacity_tokens", None)
    turn["window"] = dict(capacity=capacity, input_tokens=used, exact=size.get("exact", False),
                          removed=sum(p["kind"] == "pointer" or p.get("excerpt", False) for p in focus["parts"]),
                          first=focus["first"])
    if evicted:
        turn["window"]["evicted_batches"] = dict(evicted)
    if cutoff := focus.get("reasoning_omitted_through"):
        turn["window"]["reasoning_omitted_through"] = cutoff
    if size.get("method"):
        turn["window"]["method"] = size["method"]
    if capacity:
        remaining = capacity - used
        turn["window"].update(output_tokens=min(remaining, size.get("max_output_tokens", remaining)),
                              reserved=reserve, truncated_at=focus.get("retry_output", 0))
    combined = "\n".join(n for n in (notices, candidates) if n)
    if combined:
        turn["inserted_note"] = combined
    return messages
