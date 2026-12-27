"""Text sources are immutable. The ticket resolves sources by name."""

from hive_policy import policy

from . import _schema, _messages, _inputs
from . import _dialogue
from . import _content as content
from . import _graph as graph
from . import _contract as contract
from . import _journal as journal
from . import _label_tree as checklists
from . import _summary

def search_guidance(collection, method):
    purpose = {
        "practices": contract.text("search_guidance", "practices"),
        "tools": contract.text("search_guidance", "tools"),
        "checklists": contract.text("search_guidance", "checklists"),
    }
    guide = contract.section("system")["rules"]["scores"] if method == contract.text("ranking_labels", "vector") else contract.text("search_guidance", "exact")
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
            fn = call_item.get("function", call_item)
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
        elif not turn.get("usage"):
            return {"input": {}, "output": {}}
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


MEMORY_SOURCE = ("origin", "source_practice", "source_origin", "summary_profile", "summarized_at")


def passage_source(turn, row):
    source = {k: row[k] for k in MEMORY_SOURCE if k in row}
    source.setdefault("origin", "model_output" if row["view"] == "output" else "input")
    stamp = observation_time(turn, row["view"])
    if stamp is not None:
        source["observed_at"] = contract.iso(stamp)
    return source


def digests(ctx, sid, turn, uid=None, *, summaries=None):
    """Compressed practice records. Raw inputs and receipts stay in Archive."""
    return digests_from(ctx, uid, turn, experience(ctx, sid, turn), summaries=summaries)


def digests_from(ctx, uid, turn, parts, *, summaries=None):
    """Author and model occupy distinct sides. A summary can never rewrite a user lead."""
    effects = list(receipt_facts(ctx, turn))
    records = content.digests(turn, parts, policy.recall.digest_chars, effects=effects)
    records["effects"] = effects
    if not records["output"] or not uid or turn.get("status") != "done" or not _summary.profile(ctx):
        return records
    if summaries is None:
        summaries = _summary.read_rows(ctx, uid)
    item = summaries.get(str(turn["practice_id"]))
    if (not isinstance(item, dict) or item.get("error") or not item.get("generated_at")
            or item.get("profile") != _summary.profile(ctx)):
        return records
    projected = _summary.projection(ctx, turn, parts, records)
    if item.get("hash") != projected["hash"]:
        return records
    values = _summary.fields(item)
    excerpts = _summary.read_excerpts(item, projected["sources"])
    if not values or excerpts is None:
        return records
    task, outcome = values
    tools = turn.get("observations") or turn.get("tool_calls") or any(
        calls for _, calls in content.submitted_decisions(turn))
    retrieval = content.join(row["text"] for row in excerpts) if tools else content.join(values)
    return dict(records, summary=_summary.describe(task, outcome), summarized=True,
                summary_outcome="" if tools else outcome, summary_excerpts=excerpts, summary_retrieval=retrieval,
                summary_profile=item["profile"], summarized_at=item["generated_at"])


def recalled_passage(ctx, trace, row, record=None):
    if "text" in row:
        fields = (*MEMORY_SOURCE, "observed_at")
        source = {k: row[k] for k in fields if k in row}
        if source.get("origin") == "model_summary":
            if not row.get("tool_record"):
                raise graph.Gap(contract.text("recall", "memory_unavailable"))
            source["tool_record"] = row["tool_record"]
            if trace.get("automatic"):
                source["summary_outcome"] = row.get("summary_outcome", "")
                source["summary_excerpts"] = row.get("summary_excerpts", [])
            if not trace.get("automatic") and row.get("recorded_decision"):
                source["recorded_decision"] = row["recorded_decision"]
        return dict(text=row["text"], **(source if "origin" in source else passage_source({}, row)))
    number = str(row["number"])
    if record is None:
        record = {}
    if record.get("number") != number:
        log = ctx.storage.journal("agent/logs", trace["journal"])
        turn = log.read("practice", number)[number]
        record.update(number=number, turn=turn, parts=experience(ctx, trace["session"], turn))
    turn = record["turn"]
    source = passage_source(turn, row)
    if row.get("part") == "digest":
        uid = trace["journal"]["id"] if row.get("origin") == "model_summary" else None
        records = digests_from(ctx, uid, turn, record["parts"])
        record["effects"] = records["effects"]
        if uid:
            if (not records["summarized"] or row.get("summarized_at") != records["summarized_at"]
                    or row.get("summary_profile") != records["summary_profile"]):
                if (trace.get("automatic") and row["view"] == "output" and turn.get("status") == "done"
                        and turn.get("practice_id") == row["number"] and turn.get("input_ref") and records["output"]):
                    # The index offsets and provenance belong to the expired summary.
                    body = records["output"]
                    return dict(text=body, offset=0, limit=len(body), chars=len(body),
                                calls_only=records["calls_only"], **passage_source(turn, {"view": "output"}))
                raise graph.Gap(contract.text("recall", "stale_summary", number=number))
            body = records["summary"]
            source["tool_record"] = content.tool_record(turn, records["effects"])
            if trace.get("automatic"):
                source["summary_outcome"] = records["summary_outcome"]
                source["summary_excerpts"] = records["summary_excerpts"]
            if not trace.get("automatic") and records["decision"]:
                source["recorded_decision"] = records["decision"]
        else:
            body = records[row["view"]]
    else:
        body = record["parts"][row["view"]][row["part"]]
    start = row.get("offset", 0)
    return dict(text=body[start:start + row["limit"]], **source)


def candidate(ctx, row, trace, *, record=None):
    if trace["collection"] != "practices":
        return row
    fields = ("rank", "cosine", "exact", "number", "view", "part", "offset", "limit", "chars", "status")
    hit = {key: row[key] for key in fields if key in row}
    if "part" not in row:
        raise graph.Gap(contract.text("context_messages", "source_missing"))
    hit.update(recalled_passage(ctx, trace, row, record))
    hit.setdefault("observed_at", None)
    if hit["origin"] == "model_summary":
        hit.pop("status", None)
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


def receipt_facts(ctx, source):
    """Only the owning decision's public receipts. Leave large bodies in Archive."""
    for key, receipt in content.own_receipts(source):
        ref = receipt.get("ref")
        archived = bool(isinstance(ref, dict) and ref.get("digest") and type(ref.get("chars")) is int)
        raw = None
        if archived and 0 < ref["chars"] <= policy.recall.summary_material:
            try:
                body = resolve(ctx, ref)
                if len(body) == ref["chars"]:
                    raw = body
                else:
                    archived = False
            except graph.Gap:
                archived = False
        yield dict(content.receipt_fact(key, receipt, raw), archived=archived)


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
    raise ValueError(contract.text("source_text", "unknown"))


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
    if not isinstance(key, str) or not key.startswith("search/"):
        raise ValueError(contract.text("match", "source"))
    raw = await source_text(ctx, session, key)
    trace = call(ctx, "codec.json_decode", text=raw)["value"]
    if (trace.get("ticket") != session["ticket"] or trace.get("session") != session["id"]
            or trace.get("project") != session["project"] or key != f"search/{trace.get('search')}"):
        raise ValueError(contract.text("match", "ownership"))
    rows = trace["ranking"]
    if not rows:
        raise ValueError(contract.text("match", "empty"))
    if rank > len(rows):
        raise ValueError(contract.text("match", "rank", value=len(rows)))
    return dict(ok=True, source=key, collection=trace["collection"], ranked=len(rows),
                match=candidate(ctx, rows[rank - 1], trace),
                guidance=search_guidance(trace["collection"], trace.get("method")),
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
        threshold = call(ctx, "config.get", key="sessions.context.tool_output_chars")["value"]
        while True:
            end = offset + len(page)
            out.update(offset=offset, text=page, next_offset=end if end < len(text) else None)
            size = len(encode(ctx, out))
            if not threshold or size <= threshold:
                return out
            if len(page) <= 1:
                raise ValueError(contract.text("context_messages", "threshold"))
            page = page[:max(1, len(page) * threshold // size)]
    except (KeyError, TypeError, ValueError) as exc:
        return dict(ok=False, error=str(exc), code="context")


def encode(ctx, value):
    return call(ctx, "codec.json_encode", value=value)["text"]


def estimate(text):
    ascii_chars = len(text.encode("ascii", errors="ignore"))
    width = policy.context.ascii_per_token
    return (ascii_chars + width - 1) // width + len(text) - ascii_chars


def _notice(focus, part):
    args = dict(number=focus["first"], view="input")
    if part["kind"] == "input":
        args["number"] = focus.get("assignment_number", focus["first"])
        values = contract.codec().dumps(args, separators=(",", ":"))
        return "\n\n" + contract.text("recall", "assignment_source", args=values)
    if part["kind"] == "result":
        slot = part["slot"]
        args["result"] = slot + 1
        receipt = focus["receipts"][slot]
        if part["name"] == "archive" and part["ok"] and slot < len(focus.get("calls", [])):
            source = dict(focus["calls"][slot]["arguments"])
            source.pop("limit", None)
            args = contract.codec().dumps(source, separators=(",", ":"))
            return "\n\n" + contract.text("recall", "archive_page", args=args, value=slot+1)
        label = receipt.get("header")
        if not label:
            status = contract.receipt_status(part)
            label = contract.text("notice", "result", value=slot + 1, item_name=part["name"], status=status)
            if slot < len(focus.get("calls", [])):
                raw = contract.codec().dumps(focus["calls"][slot]["arguments"], ensure_ascii=False)
                if len(raw) <= policy.recall.inline_chars:
                    label += " " + raw
        label += contract.text("notice", "saved", chars=receipt['ref']['chars'])
        dropped = receipt.get("dropped_chars")
        if dropped and any(dropped.values()):
            label += contract.text("notice", "dropped", value=dropped.get('out', 0), value1=dropped.get('err', 0))
    else:
        args["offset"] = part["start"]
        origin = part["kind"]
        if origin in ("evidence", "done", "history", "diagnostic"):
            origin = contract.text("notice", origin)
        elif origin == "received":
            origin = contract.text("notice", "received_label")
        if part.get("submitted"):
            origin = contract.text("notice", "submitted", number=part["number"])
        if part["kind"] == "evidence" and part.get("invocation"):
            origin = contract.text("notice", "receipt", invocation=part["invocation"], item_name=part["name"],
                                   status=contract.receipt_status(part))
        if part["kind"] in ("received", "done"):
            origin += contract.text("notice", "received", value=part['slot'] + 1, number=part['number'])
        elif part["kind"] == "assignment":
            origin = contract.text("notice", "assignment", number=part['number'], value=part['slot'] + 1)
        elif part["kind"] == "outputs":
            source = contract.text("notice", "sibling" if part["source"] == "sibling" else "child")
            origin = contract.text("notice", "outputs", count=part["count"], source=source)
            if part.get("assignments"):
                origin += contract.text("notice", "includes")
        label = contract.text("notice", "reference", origin=origin, start=part['start'], length=part['length'])
    values = contract.codec().dumps(args, separators=(",", ":"))
    return "\n\n" + contract.text("recall", "pointer", label=label, args=values)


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
        last = parts[end-1].get("original", parts[end-1])
        source = "sibling" if sibling else "child"
        group = dict(kind="outputs", source=source, count=count, assignments=end-start > count, start=first["start"],
                     length=last["start"] + last["length"] - first["start"])
        if end-start > 1 and _replace(focus, start, end, group):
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
        left, right = start, end
        if not part.get("authored"):
            left = len(text) - len(text.lstrip())
            right = len(text.rstrip())
            if left >= right:
                return "", []
        head, tail = min(left + edge, right), max(left, right - edge)
        if not part.get("authored"):
            head = left + len(text[left:head].split("\n", 1)[0])
            tail = right - len(text[tail:right].rsplit("\n", 1)[-1])
        ranges = [(left, right)] if head >= tail else [(left, head), (tail, right)]
        cursor = start
        for a, b in ranges:
            if a > cursor:
                append("\n" + contract.text("recall", "assignment_gap", start=cursor, length=a-cursor) + "\n")
            spans.append(dict(field=field["field"], start=position, length=b-a, source_start=a))
            append(text[a:b])
            cursor = b
        if cursor < end:
            append("\n" + contract.text("recall", "assignment_gap", start=cursor, length=end-cursor))
        cursor = end
    append(text[cursor:])
    return "".join(chunks), spans


def _replace(focus, first, end, source):
    text, parts = focus["text"], focus["parts"]
    size = sum(p["length"] for p in parts[first:end])
    notice = _notice(focus, source)
    if source["kind"] == "input":
        if source.get("excerpt"):
            return False
        excerpt, spans = focus.get("assignment_excerpt") or assignment_excerpt(focus["text"][:size], source)
        if not spans or len(excerpt) + len(notice) >= size:
            return False
        focus["text"] = excerpt + notice + focus["text"][size:]
        parts[first:end] = [dict(source, length=len(excerpt)+len(notice), authored=spans,
                                 excerpt=True, original=source,
                                 source_number=focus.get("assignment_number", focus["first"]))]
        return True
    action = _messages.action_for(focus, source)
    overhead = len(contract.codec().dumps(action, ensure_ascii=False)) + policy.context.action_overhead if action else 0
    if len(notice) >= size + overhead:
        return False
    offset = sum(p["length"] for p in parts[:first])
    focus["text"] = text[:offset] + notice + text[offset+size:]
    parts[first:end] = [dict(kind="pointer", number=focus["first"], length=len(notice),
                             start=source["start"], original=source)]
    return True


def _ranges(focus):
    parts = focus["parts"]
    if "original_size" not in focus:
        focus["original_size"] = len(focus["text"])
        start = 0
        for part in parts:
            part["start"] = start
            start += part["length"]


def _reduce(focus, *, only=None):
    parts = focus["parts"]
    _ranges(focus)

    def shorten(i):
        return parts[i]["kind"] != "pointer" and _replace(focus, i, i+1, parts[i])

    if only is not None:
        return shorten(only)

    def original(i):
        return parts[i].get("original", parts[i])

    # A rejection adds diagnostic blocks after the actual results. They do not
    # change which operation was the latest one, even after a block is paged.
    latest = len(parts)-1
    while latest > 0 and original(latest)["kind"] == "diagnostic":
        latest -= 1
    retry = latest < len(parts)-1
    if (latest > 1 and original(latest)["kind"] == "done"
            and original(latest-1)["kind"] in ("assignment", "evidence")):
        # A child returns one reply. Its nested receipts are history, not the caller's assignment.
        start = latest
        while start > 1 and original(start-1)["kind"] == "evidence":
            start -= 1
        if start > 1 and original(start-1)["kind"] == "assignment":
            start -= 1
        if any(shorten(i) for i in range(1, start)):
            return True
        if start > 2 and _replace(focus, 1, start, dict(
                kind="history", start=parts[1]["start"], length=parts[start]["start"]-parts[1]["start"])):
            return True
        first = start + int(original(start)["kind"] == "assignment")
        if any(shorten(i) for i in range(first, latest)):
            return True
        if latest-first > 1 and _replace(focus, first, latest, dict(
                kind="history", start=parts[first]["start"], length=parts[latest]["start"]-parts[first]["start"])):
            return True
        order = range(start, len(parts))
    elif original(latest).get("checklist_call"):
        owner = original(latest)["checklist_call"]
        start = latest
        while start > 1 and original(start).get("checklist_call") == owner:
            start -= 1
        if any(shorten(i) for i in range(1, start)):
            return True
        if start > 2 and _replace(focus, 1, start, dict(
                kind="history", start=parts[1]["start"], length=parts[start]["start"]-parts[1]["start"])):
            return True
        if any(shorten(i) for i in range(start+1, latest+1)):
            return True
        order = range(start, len(parts))
    elif retry or (latest > 0 and original(latest)["kind"] == "result"):
        if any(shorten(i) for i in range(1, latest)):
            return True
        if latest > 2:
            start = parts[1]["start"]
            history = dict(kind="history", start=start, length=parts[latest]["start"] - start)
            if _replace(focus, 1, latest, history):
                return True
        order = list(range(max(1, latest), len(parts)))
        order.sort(key=lambda i: parts[i]["length"], reverse=True)
    else:
        order = range(1, len(parts))
    if any(shorten(i) for i in order):
        return True
    if _group_outputs(focus):
        return True
    return shorten(0)


def note_origin(match):
    if match.get("source") in ("failure", "repeat", "rejection"):
        return contract.text("recall", match["source"] + "_origin")
    if match.get("source") == "reflection":
        return contract.text("recall", "reflection_origin")
    if match.get("source") == "resume":
        return contract.text("recall", "return_origin")
    if match.get("source") == "retry":
        return contract.text("recall", "retry_origin")
    if match.get("source") == "user":
        return contract.text("recall", "user_origin")
    return contract.text("recall", "todo_origin", slot=match["slot"])


def note_heading(match):
    via = match.get("via_tools", ())
    label = contract.text("recall", "linked_heading", tools=", ".join(via)) if via else ""
    if match.get("method") == "linked":
        return label
    return (label + " " if label else "") + ranked_heading(match)


def ranked_heading(match):
    basis = "" if "cosine" in match else f" · {match['method']}"
    return contract.text("recall", "ranked", origin=note_origin(match), basis=basis)


def linked_text(match):
    missing = match.get("unavailable_tools", [])
    available = [name for name in match.get("tools", []) if name not in missing]
    return "".join("\n" + contract.text("recall", key, names=", ".join(names))
                   for key, names in (("linked", available), ("unavailable", missing)) if names)


def number_notes(matches, *, bindings=(), reserved=()):
    slots = {(m["id"], m["revision"]): m["index"] for m in matches if "index" in m}
    slots.update(((b["id"], b["revision"]), b["index"]) for b in bindings)
    next_slot = max(slots.values(), default=0) + 1
    for m in matches:
        key = m["id"], m["revision"]
        if key not in slots:
            while str(next_slot) in reserved:
                next_slot += 1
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


def _note_blocks(matches, note_responses):
    number_notes(matches)
    methods = {}
    for match in matches:
        key = match["id"], match["revision"]
        methods.setdefault(key, []).append(match)
    for group in methods.values():
        first = group[0]
        headings = " ".join(note_heading(m) for m in group)
        if first.get("path"):
            title = contract.codec().dumps(first["path"][-1], ensure_ascii=False)
            link = contract.text("recall", "method_link", title=title, index=first["index"])
            headings = link + " " + headings
        note = contract.text("recall", "note", headings=headings, index=first["index"],
                             overview=checklists.situation(first["overview"]))
        yield first, contract.text("recall", "note_question", note=note) if note_responses else note


def note_questions(matches):
    return {str(match["index"]): text for match, text in _note_blocks(matches, True)}


def compact_notes(matches, *, note_responses=False):
    blocks = [text + linked_text(match) for match, text in _note_blocks(matches, note_responses)]
    return "\n".join([contract.text("recall", "notes"), *blocks]) if blocks else ""


def has_returns(focus):
    return bool(focus.get("resume")) and any(part["kind"] == "done" for part in focus["parts"])


def input_text(focus):
    origin = _messages.input_origin(focus)
    if not origin:
        return focus["text"], list(focus["parts"])
    parts = [dict(part) for part in focus["parts"]]
    boundary = parts[0]["length"]
    text, parts = _dialogue.present(focus["text"], parts)
    rendered, prefix, suffix = contract.input_block(origin, text[:boundary])
    if focus.get("input_kind") == "resume" and len(parts) > 1:
        original = parts.pop(0)
        notice = focus.get("receipt_notice")
        heading = ("\n\n" + notice if notice else "") + "\n\n"
        parts.append(dict(kind="return_guide", number=focus["first"], length=len(heading) + prefix))
        parts.append(original)
        if suffix:
            parts.append(dict(kind="return_guide", number=focus["first"], length=suffix))
        return text[boundary:] + heading + rendered, parts
    end = "\n" + contract.text("user", "end", origin=origin) if len(parts) > 1 else ""
    parts[0].update(length=len(rendered) + len(end), prefix=prefix, suffix=suffix + len(end))
    return rendered + end + text[boundary:], parts


async def block_fits(ctx, session, text, *, budget=None):
    capacity = session.get("capacity_tokens")
    if not capacity:
        return True
    if budget is None:
        budget = capacity - contract.output_reserve(capacity)
    if len(text.encode("utf-8")) + policy.context.inline_margin <= budget:
        return True
    return await _block_size(ctx, session, text) <= budget


async def _block_size(ctx, session, text):
    size = await ctx.api.acall("llm.input_size", dict(
        llm_profile=session.get("llm_profile", "default"),
        messages=[dict(role="user", content=text)]), caller=None)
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
        lines.extend(quote.substitute(line=line) for line in hit["text"].splitlines() or [""])
    return "\n".join(lines)


def _memory_notice(turn):
    state = turn.get("memory_lookup", {}).get("state")
    if state == "unavailable":
        return contract.text("recall", "memory_error")
    if state == "selection_unavailable":
        return contract.text("recall", "memory_selection_error")
    if state == "none_selected":
        return contract.text("recall", "memory_selection_empty")


def memory_quotes(focus, turn, messages, mapped):
    matches = focus.get("memories", [])
    if matches:
        lines = [contract.text("recall", "memory_title")]
        for index, hit in enumerate(ordered_quotes(matches), 1):
            lines.append(_quoted_body(index, hit))
        lines.append(contract.text("recall", "memory_end"))
    elif not focus.get("omit_memory_notice") and (notice := _memory_notice(turn)):
        lines = [notice]
    else:
        return
    prefix = "\n".join(lines) + "\n\n"
    messages[1]["content"] = prefix + messages[1]["content"]
    mapped.insert(0, dict(kind="memory_quote", length=len(prefix)))


async def _memory_levels(ctx, session, matches):
    """Keep recorded outcomes intact when dropping optional receipt excerpts."""
    compact, upgrades = [], []
    indices = {id(hit): index for index, hit in enumerate(ordered_quotes(matches), 1)}
    for i, hit in enumerate(matches):
        item = hit
        if hit.get("summary_excerpts"):
            item = {k: v for k, v in hit.items() if k not in ("summary_excerpts", "summary_profile",
                                                               "summarized_at", "source_origin")}
            upgrades.append((i, hit))
        elif hit["origin"] != "tool_receipt" and hit.get("view") and len(hit["text"]) > policy.recall.digest_chars:
            excerpt = dict(item, text=content.clip(hit["text"], policy.recall.digest_chars),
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


async def fit(ctx, session, focus, turn, system, tools, note=None, *, render=None, note_responses=False):
    capacity = session.get("capacity_tokens")
    previous = None
    archive_note = ""
    deferred = ""
    held = level = None
    original_count = len(focus.get("memories", ()))
    if not focus.get("detached_receipts"):
        _messages.bind(focus)
    offset = 0
    for index, part in enumerate(focus["parts"]):
        length = part["length"]
        fits = focus.get("assignment_fits") if index == 0 and part["kind"] == "input" else None
        if fits is None and part["kind"] != "pointer":
            fits = await block_fits(ctx, session, focus["text"][offset:offset+length])
        if fits is False and _reduce(focus, only=index) and not archive_note:
            archive_note = contract.text("recall", "overflow")
        offset += focus["parts"][index]["length"]
    outside = contract.text("recall", "outside")
    compact_archive = False
    while True:
        visible = [] if deferred else list(turn.get("note_matches", ()))
        configuration = (bool(deferred), bool(archive_note), len(focus.get("memories", ())))
        if configuration != previous:
            previous = configuration
            if render:
                system = render(visible, bool(archive_note))
            correction = focus.get("response_format")
            schemas = [] if correction else _schema.native_signatures(tools)
            tool_cost = estimate(encode(ctx, schemas))
        hint = "\n" + focus["resume"] if has_returns(focus) else ""
        combined = "\n".join(n for n in (note, archive_note) if n)
        background = _inputs.system(focus, system, combined, hint)
        if focus.get("actions"):
            messages, mapped = _messages.compose(focus, background)
        else:
            body, mapped = input_text(focus)
            messages = [dict(role="system", content=background), dict(role="user", content=body)]
        memory_quotes(focus, turn, messages, mapped)
        if schemas:
            _inputs.split_system(messages, focus, session.get("llm_profile"))
        measure = dict(messages=messages, response_format=correction) if correction else dict(messages=messages, tools=schemas)
        if "llm_profile" in session:
            measure["llm_profile"] = session["llm_profile"]
        size = await ctx.api.acall("llm.input_size", measure, caller=None)
        if not size.get("ok"):
            raise graph.Gap(size.get("error") or contract.text("fit", "measure"))
        if "input_tokens" in size:
            used, capacity = size["input_tokens"], size["capacity"]
        else:
            used = tool_cost + estimate(encode(ctx, messages))
        if capacity:
            reserve = contract.output_reserve(capacity)
            fits = used < capacity and capacity - used >= reserve
        else:
            fits = True
        if not fits and level is None and focus.get("memories"):
            # Establish the fitting task, returning batch and Notes before spending space on quotations.
            held, focus["memories"] = focus["memories"], []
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
                # Restore full quotes and summaries even if a lower-ranked record did not fit.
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
            if deferred:
                turn["notes_outside_window"] = True
                turn["note_omitted"] = contract.text("fit", "note_full")
            break
        if not focus.get("omit_memory_notice") and _memory_notice(turn):
            focus["omit_memory_notice"] = True
            continue
        if not deferred and note and len(note) > len(outside):
            deferred, note = note, outside
            continue
        if hint:
            focus.pop("resume", None)
            turn["guidance_omitted"] = contract.text("fit", "optional")
            continue
        if not _reduce(focus):
            if archive_note and not compact_archive:
                archive_note = contract.text("recall", "overflow_short")
                compact_archive = True
                continue
            raise graph.Gap(contract.text("fit", "capacity", used=used, capacity=capacity, value=max(reserve, 1)))
        if deferred:
            note, deferred = deferred, ""
        if not archive_note:
            archive_note = contract.text("recall", "overflow")
    focus["request"] = measure
    focus["mapped_parts"] = mapped
    if "memory_lookup" in turn:
        audit = turn["memory_lookup"]
        audit["shown"] = [dict({k: v for k, v in hit.items() if k not in ("text", "summary_outcome")}, index=i,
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
    if size.get("method"):
        turn["window"]["method"] = size["method"]
    if capacity:
        turn["window"].update(output_tokens=capacity-used, reserved=reserve, truncated_at=focus.get("retry_output", 0))
    if combined:
        turn["inserted_note"] = combined
    return messages
