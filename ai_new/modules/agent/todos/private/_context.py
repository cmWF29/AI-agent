"""Text sources are immutable. The ticket resolves sources by name."""

from . import _schema
from . import _dialogue
from . import _graph as graph
from . import _contract as contract
from . import _journal as journal
from . import _label_tree as checklists

def search_guidance(collection, method):
    purpose = {
        "practices": contract.text("search_guidance", "practices"),
        "tools": contract.text("search_guidance", "tools"),
        "checklists": contract.text("search_guidance", "checklists"),
    }
    guide = contract.section("system")["rules"]["scores"] if method == "Cosine similarity" else contract.text("search_guidance", "exact")
    return guide + " " + purpose.get(collection, contract.text("search_guidance", "fallback"))


def _payload(ctx, sid, turn):
    path = turn.get("wire_path")
    if path:
        if path != f"wire/{sid}/practice-{turn['practice_id']}.jsonl":
            raise graph.Gap("Provider request does not belong to this ticket and practice.")
        record = call(ctx, "store.read_text", module="agent/logs", path=path)
        if record.get("exists"):
            wire = contract.codec().loads(record["value"].split("\n", 1)[0])["wire"]
            if wire.get("request"):
                request = wire["request"]
                return (contract.codec().loads(request) if isinstance(request, str) else request), wire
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


def passage_source(turn, row):
    if row["view"] == "output":
        return dict(origin="model_output")
    if row["part"].endswith(".tool"):
        return dict(origin="tool_result")
    end = 0
    for section in turn.get("input_map", {}).get("parts", []):
        end += section["length"]
        if row["offset"] >= end:
            continue
        kind = section["kind"]
        if section.get("speaker"):
            source = {k: section[k] for k in ("source_turn", "source_practice") if k in section}
            return dict(source, origin="transcript_" + section["speaker"])
        if kind == "input" and "number" in section:
            return dict(origin="user_input" if section["number"] is None else "todo_assignment")
        origin = {"assignment": "todo_assignment", "received": "sibling_reply",
                  "done": "child_reply", "result": "tool_result", "evidence": "tool_result"}.get(kind, kind)
        source = dict(origin=origin)
        if origin == "tool_result" and section.get("invocation"):
            source["receipt"] = section["invocation"]
        if origin in ("child_reply", "sibling_reply") and section.get("number"):
            source["source_practice"] = section["number"]
        return source
    return dict(origin="input")


def recalled_passage(ctx, trace, row):
    if "text" in row:
        source = {k: row[k] for k in ("origin", "source_turn", "source_practice", "receipt") if k in row}
        return dict(text=row["text"], **(source if "origin" in source else passage_source({}, row)))
    ref = trace["journal"]
    log = ctx.storage.journal("agent/logs", ref)
    number = str(row["number"])
    turn = log.read("practice", number)[number]
    body = experience(ctx, trace["session"], turn)[row["view"]][row["part"]]
    start = row["offset"]
    return dict(text=body[start:start + row["limit"]], **passage_source(turn, row))


def candidate(ctx, row, trace):
    if trace["collection"] != "practices":
        return row
    fields = ("rank", "cosine", "exact", "number", "view", "part", "offset", "limit", "chars")
    hit = {key: row[key] for key in fields if key in row}
    if "part" in row:
        hit.update(recalled_passage(ctx, trace, row))
    else:
        hit["notice"] = "Historical archive ranking. Use archive with the recorded number and view."
    return hit


def call(ctx, route, **payload):
    result = ctx.api.call(route, payload, caller=None)
    if result.get("ok") is False:
        raise graph.Gap(str(result.get("error") or route))
    return result


def describe(text):
    return dict(chars=len(text), lines=text.count("\n") + int(bool(text) and not text.endswith("\n")),
                bytes=len(text.encode("utf8")))


def _write_source(ctx, path, text):
    encoded = call(ctx, "codec.json_encode", value=dict(text=text))["text"]
    call(ctx, "store.write_text", module="agent/logs", path=path, text=encoded)


def archive(ctx, text):
    digest = call(ctx, "codec.digest", text=text, algorithm="sha256")["hex"]
    entry = dict(digest=digest, **describe(text))
    if owner := journal.archive_id():
        entry["archive_id"] = owner
    journal.archive(_write_source, ctx, source_path(entry), text)
    return entry


def source_path(entry, codec=None):
    owner = entry.get("archive_id")
    prefix = (codec or contract.codec()).uuid_text(owner) + "/" if owner else ""
    digest = entry["digest"]
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise graph.Gap("Invalid archive digest.")
    return "context/" + prefix + digest + ".json"


def resolve(ctx, entry):
    path = source_path(entry, ctx.codec if entry.get("archive_id") and hasattr(ctx, "codec") else None)
    text = journal.pending_text(path)
    if text is None:
        raw = call(ctx, "store.read_text", module="agent/logs", path=path)
        if not raw.get("exists"):
            raise graph.Gap("The saved source is missing. Check the ticket archive.")
        body = call(ctx, "codec.json_decode", text=raw["value"]).get("value")
        if not isinstance(body, dict) or not isinstance(body.get("text"), str):
            raise graph.Gap("Invalid saved source. Check the ticket archive.")
        text = body["text"]
    if call(ctx, "codec.digest", text=text, algorithm="sha256")["hex"] != entry["digest"]:
        raise graph.Gap("The saved text does not match its source digest.")
    return text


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
    if isinstance(key, str) and key in index:
        return resolve(ctx, index[key])
    raise ValueError(contract.text("source_text", "unknown"))


def model_config(ctx, session):
    cfg = ctx.cfg.get("llm") or {}
    name = session.get("llm_profile", "default")
    if name != "default":
        cfg = cfg.get("profiles", {}).get(name)
        if not cfg:
            raise graph.Gap(f"Unknown ticket model profile {name!r}. Check llm.profiles.")
    return cfg


async def status(ctx, session):
    cfg = model_config(ctx, session)
    model = cfg.get("model")
    window = cfg.get("context_length")
    usage = session.get("last_usage") or {}
    used = usage.get("total_tokens")
    return dict(ok=True, model=model, practice_id=session.get("practice_id"), capacity_tokens=window, last_call=usage or None,
                remaining_at_last_completion=window-used if isinstance(window, int) and used else None)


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
        return dict(ok=False, error="Open a ticket session to access its named sources.")
    action = args.get("action")
    try:
        if action == "status":
            return await status(ctx, session)
        if action == "match":
            return await match(ctx, session, args)
        offset = number(args, "offset", 0, 0)
        limit = number(args, "limit", 20 if action == "list" else 1000, 1)
        if action == "list":
            rows = [ref(k, v) for k, v in session["sources"].items()]
            end = offset + limit
            return dict(ok=True, total=len(rows), items=rows[offset:end], offset=offset,
                        next_offset=end if end < len(rows) else None)
        if action != "read":
            raise ValueError("Choose status, list, match or read.")
        key = args.get("source")
        text = await source_text(ctx, session, key)
        out = dict(ok=True, source=key, **describe(text))
        page = slice_text(text, dict(offset=offset, limit=limit))
        threshold = call(ctx, "config.get", key="sessions.context.tool_output_chars")["value"]
        while True:
            end = offset + len(page)
            out.update(offset=offset, text=page, next_offset=end if end < len(text) else None)
            size = len(call(ctx, "codec.json_encode", value=out)["text"])
            if not threshold or size <= threshold:
                return out
            if len(page) <= 1:
                raise ValueError("Increase sessions.context.tool_output_chars to fit one source character.")
            page = page[:max(1, len(page) * threshold // size)]
    except (KeyError, TypeError, ValueError) as exc:
        return dict(ok=False, error=str(exc), code="context")


def _json(ctx, value):
    return call(ctx, "codec.json_encode", value=value)["text"]


def estimate(text):
    ascii_chars = len(text.encode("ascii", errors="ignore"))
    return (ascii_chars + 2) // 3 + len(text) - ascii_chars


def _archive_note(ctx, focus, turn):
    guidance = contract.text("recall", "overflow")
    turn["window_note"] = dict(trigger="context_overflow", path=["practice", "window"])
    audit = turn["window_note"]
    if not focus.get("checklist_available"):
        audit["state"] = "unavailable"
        return guidance
    try:
        _, rows = checklists.snapshot(ctx)
        for key, row in rows.items():
            if row["path"] != audit["path"]:
                continue
            version = checklists.revision(ctx, row)
            note = contract.text("recall", "methods", overview=_json(ctx, row["overview"]))
            if focus.get("checklist_open"):
                note += " " + contract.text("recall", "open", call=_json(ctx, checklists.read_call(key, version, 0)))
            else:
                note += " " + contract.text("recall", "find", key=_json(ctx, key))
            audit.update(state="selected", id=key, revision=version)
            return guidance + "\n" + note
        audit["state"] = "no_match"
    except Exception as exc:
        audit.update(state="failed", error=str(exc))
    return guidance


def _notice(focus, part):
    args = dict(number=focus["first"], view="input")
    if part["kind"] == "result":
        slot = part["slot"]
        args["result"] = slot + 1
        receipt = focus["receipts"][slot]
        if part["name"] == "archive" and part["ok"] and slot < len(focus.get("calls", [])):
            source = dict(focus["calls"][slot]["arguments"])
            source.pop("limit", None)
            call = contract.codec().dumps(dict(name="archive", arguments=source), separators=(",", ":"))
            return "\n\n" + contract.text("recall", "archive_page", call=call, value=slot+1)
        label = receipt.get("header")
        if not label:
            status = "returned" if part["ok"] else "failed"
            label = contract.text("notice", "result", value=slot + 1, item_name=part["name"], status=status)
            if slot < len(focus.get("calls", [])):
                raw = contract.codec().dumps(focus["calls"][slot]["arguments"], ensure_ascii=False)
                if len(raw) <= contract.section("receipt")["inline_value_chars"]:
                    label += " " + raw
        label += contract.text("notice", "saved", chars=receipt['ref']['chars'])
        dropped = receipt.get("dropped_chars")
        if dropped and any(dropped.values()):
            label += contract.text("notice", "dropped", value=dropped.get('out', 0), value1=dropped.get('err', 0))
    else:
        args["offset"] = part["start"]
        origin = part["kind"].capitalize()
        if part.get("submitted"):
            origin = contract.text("notice", "submitted", number=part["number"])
        if part["kind"] == "evidence" and part.get("invocation"):
            origin = contract.text("notice", "receipt", invocation=part["invocation"], item_name=part["name"],
                                   status="returned" if part["ok"] else "failed")
        if part["kind"] in ("received", "done"):
            origin += contract.text("notice", "received", value=part['slot'] + 1, number=part['number'])
        elif part["kind"] == "assignment":
            origin = contract.text("notice", "assignment", number=part['number'], value=part['slot'] + 1)
        elif part["kind"] == "outputs":
            origin = contract.text("notice", "outputs", count=part['count'], source=part['source'])
            if part.get("assignments"):
                origin += contract.text("notice", "includes")
        label = contract.text("notice", "reference", origin=origin, start=part['start'], length=part['length'])
    call = contract.codec().dumps(dict(name="archive", arguments=args), separators=(",", ":"))
    return "\n\n" + contract.text("recall", "pointer", label=label, call=call)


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


def _replace(focus, first, end, source):
    text, parts = focus["text"], focus["parts"]
    size = sum(p["length"] for p in parts[first:end])
    notice = _notice(focus, source)
    if len(notice) >= size:
        return False
    offset = sum(p["length"] for p in parts[:first])
    focus["text"] = text[:offset] + notice + text[offset+size:]
    parts[first:end] = [dict(kind="pointer", number=focus["first"], length=len(notice),
                             start=source["start"], original=source)]
    return True


def _reduce(focus, *, only=None, history_only=False):
    parts = focus["parts"]
    if "original_size" not in focus:
        focus["original_size"] = len(focus["text"])
        start = 0
        for part in parts:
            part["start"] = start
            start += part["length"]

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
    if retry or (latest > 0 and original(latest)["kind"] == "result"):
        if any(shorten(i) for i in range(1, latest)):
            return True
        if latest > 2:
            start = parts[1]["start"]
            history = dict(kind="history", start=start, length=parts[latest]["start"] - start)
            if _replace(focus, 1, latest, history):
                return True
        order = [0, *range(max(1, latest), len(parts))]
        order.sort(key=lambda i: parts[i]["length"], reverse=True)
    else:
        order = range(len(parts))
    if history_only:
        return False
    if any(shorten(i) for i in order):
        return True
    if _group_outputs(focus):
        return True
    notice = _notice(focus, dict(kind="input", start=0, length=focus["original_size"]))
    if len(notice) >= len(focus["text"]):
        return False
    focus.update(short_input=True, text=notice, parts=[dict(kind="pointer", number=focus["first"], length=len(notice))])
    return True


def note_origin(match):
    if match.get("source") == "resume":
        return contract.text("recall", "return_origin")
    return "Request match" if match.get("source") == "user" else f"Todo {match['slot']}"


def note_heading(match):
    if match.get("method") == "pinned":
        return contract.text("recall", "note_fixed")
    basis = "" if "cosine" in match else f" · {match['method']}"
    return f"[{note_origin(match)} · rank {match['rank']}{basis}]"


def recall_scores(focus, matches):
    groups = {}
    for match in matches:
        if "cosine" in match:
            groups.setdefault(note_origin(match), []).append(f"{match['rank']}={match['cosine']}")
    lines = [focus["tool_scores"]] if focus.get("tool_scores") else []
    lines.extend(f"{key} Notes: {' '.join(scores)}" for key, scores in groups.items())
    return "\n" + contract.text("recall", "scores") + "\n" + "\n".join(lines) if lines else ""


def compact_notes(ctx, matches, *, paths=True):
    methods = {}
    for match in matches:
        key = match["id"], match["revision"]
        methods.setdefault(key, []).append(match)
    lines = [contract.text("recall", "notes")] if methods else []
    for (key, version), group in methods.items():
        headings = " ".join(note_heading(m) for m in group)
        location = f" · path {_json(ctx, group[0]['path'])}" if paths else ""
        lines.append(contract.text("recall", "note", headings=headings, id=key, revision=version,
                                  path=location, overview=group[0]["overview"]))
    return "\n".join(lines)


def has_returns(focus):
    return bool(focus.get("resume")) and any(part["kind"] == "done" for part in focus["parts"])


def input_text(focus):
    origin = focus.get("origin")
    if not origin:
        return focus["text"], focus["parts"]
    parts = [dict(part) for part in focus["parts"]]
    boundary = parts[0]["length"]
    prefix = contract.text("user", "input", origin=origin, text="")
    text, parts = _dialogue.present(focus["text"], parts)
    if focus.get("with_results") and len(parts) > 1 and not focus.get("fresh_assignment"):
        original = parts.pop(0)
        heading = "\n\n" + prefix
        parts.append(dict(kind="return_guide", number=focus["first"], length=len(heading)))
        parts.append(original)
        return text[boundary:] + heading + text[:boundary], parts
    suffix = "\n" + contract.text("user", "end", origin=origin) if len(parts) > 1 else ""
    parts[0]["length"] += len(prefix) + len(suffix)
    parts[0].update(prefix=len(prefix), suffix=len(suffix))
    return prefix + text[:boundary] + suffix + text[boundary:], parts


async def block_fits(ctx, session, text, *, budget=None):
    capacity = session.get("capacity_tokens")
    if not capacity:
        return True
    if budget is None:
        budget = capacity - min(2048, capacity // 4)
    if len(text.encode("utf-8")) + 144 <= budget:
        return True
    size = await ctx.api.acall("llm.input_size", dict(
        llm_profile=session.get("llm_profile", "default"),
        messages=[dict(role="user", content=text)]), caller=None)
    if not size.get("ok"):
        raise graph.Gap(size.get("error") or contract.text("fit", "measure"))
    return size.get("input_tokens", estimate(text)) <= budget


async def fit(ctx, session, focus, turn, system, tools, note=None):
    schemas = _schema.signatures(tools)
    capacity = session.get("capacity_tokens")
    tool_cost = estimate(_json(ctx, schemas))
    archive_note = ""
    deferred = ""
    retry_output = focus.get("retry_output", 0)
    offset = 0
    for index, part in enumerate(focus["parts"]):
        length = part["length"]
        fits = focus.get("assignment_fits") if index == 0 and part["kind"] == "input" else None
        if fits is None and part["kind"] != "pointer":
            fits = await block_fits(ctx, session, focus["text"][offset:offset+length])
        if fits is False and _reduce(focus, only=index) and not archive_note:
            archive_note = _archive_note(ctx, focus, turn)
        offset += focus["parts"][index]["length"]
    outside = contract.text("recall", "outside")
    pinned = [m for m in turn.get("note_matches", []) if m.get("method") == "pinned"]
    if pinned:
        outside = compact_notes(ctx, pinned, paths=False) + "\n" + outside
    while True:
        hint = "\n" + focus["resume"] if has_returns(focus) else ""
        combined = "\n".join(n for n in (note, archive_note) if n)
        scores = recall_scores(focus, turn.get("note_matches", []) if note and not deferred else [])
        content, mapped = input_text(focus)
        messages = [dict(role="system", content=system + ("\n" + combined if combined else "")
                         + scores + focus.get("state", "") + hint + focus.get("decision", "")),
                    dict(role="user", content=content)]
        measure = dict(messages=messages, tools=schemas)
        if "llm_profile" in session:
            measure["llm_profile"] = session["llm_profile"]
        size = await ctx.api.acall("llm.input_size", measure, caller=None)
        if not size.get("ok"):
            raise graph.Gap(size.get("error") or contract.text("fit", "measure"))
        if "input_tokens" in size:
            used, capacity = size["input_tokens"], size["capacity"]
        else:
            used = tool_cost + estimate(_json(ctx, messages))
        reserve = min(2048, capacity // 4) if capacity else 0
        target = max(reserve, retry_output + min(max(256, retry_output // 2), max(1, (capacity-retry_output)//2)) if retry_output else 0)
        if not capacity or (used < capacity and capacity - used >= target):
            if deferred:
                turn["notes_outside_window"] = True
                turn["note_omitted"] = contract.text("fit", "note_full")
            break
        if note and "note_omitted" not in turn:
            compact = compact_notes(ctx, turn["note_matches"], paths=False)
            if len(compact) < len(note):
                note = compact
                turn["note_omitted"] = contract.text("fit", "note_paths")
                continue
        if deferred:
            note, deferred = deferred, ""
        elif note and len(note) > len(outside):
            deferred, note = note, outside
            continue
        if hint:
            focus.pop("resume", None)
            turn["guidance_omitted"] = contract.text("fit", "optional")
            continue
        # Extra retry headroom is a preference. Keep the task, latest result
        # and rejection once there is more room than the truncated generation.
        fits_retry = capacity - used >= reserve and capacity - used > retry_output
        if not _reduce(focus, history_only=fits_retry):
            if fits_retry:
                break
            if "\n" in archive_note:
                archive_note = archive_note.split("\n")[0]
                turn["window_note"]["omitted"] = contract.text("fit", "checklist")
                continue
            if archive_note and not turn["window_note"].get("compact"):
                archive_note = contract.text("recall", "overflow_short")
                turn["window_note"]["compact"] = True
                continue
            raise graph.Gap(contract.text("fit", "capacity", used=used, capacity=capacity, value=max(reserve, retry_output + 1)))
        if not archive_note:
            archive_note = _archive_note(ctx, focus, turn)
    focus["mapped_parts"] = mapped
    focus["score_length"] = len(scores)
    session["capacity_tokens"] = capacity
    turn.pop("capacity_tokens", None)
    turn["window"] = dict(capacity=capacity, input_tokens=used, exact=size.get("exact", False),
                          removed=sum(p["kind"] == "pointer" for p in focus["parts"]), first=focus["first"])
    if size.get("method"):
        turn["window"]["method"] = size["method"]
    if capacity:
        turn["window"].update(output_tokens=capacity-used, reserved=reserve, truncated_at=retry_output)
    if combined:
        turn["inserted_note"] = combined
    return messages
