"""Text sources are immutable. The ticket resolves sources by name."""
import json
import uuid

from . import _graph as graph
from . import _journal as journal
from . import _label_tree as checklists

SCORE_GUIDE = ("Cosine closer to 1 suggests a related topic, never a probability of success. "
               "Even rank 1 can be weak. You may reject all.")


def search_guidance(collection, method):
    purpose = {
        "practices": "A query can match itself. Use before=N for earlier practices. Similarity does not establish time order. "
                     "Check view and part. The user field can include Todo assignments, tool results and earlier recalls. "
                     "Which words bear on your current task? For context, use archive with the same number, view and part and adjust offset or limit.",
        "tools": "Use a listed callable tool directly in Todo tools. For a missing match, use means with collection=tools and its exact name as query.",
        "checklists": "The search compared labels and overviews. Decide whether any method would help and how. Use checklist read with its ID, revision and index=0 "
                      "or open its path. Reading does not perform the work.",
    }
    guide = SCORE_GUIDE if method == "Cosine similarity" else "An exact identifier establishes identity only. Check suitability."
    return guide + " " + purpose.get(collection, "Check the match against your task.")


def _payload(ctx, sid, turn):
    path = turn.get("wire_path")
    if path:
        if path != f"wire/{sid}/practice-{turn['practice_id']}.jsonl":
            raise graph.Gap("Provider request does not belong to this ticket and practice.")
        record = call(ctx, "store.read_text", module="agent/logs", path=path)
        if record.get("exists"):
            wire = json.loads(record["value"].split("\n", 1)[0])["wire"]
            if wire.get("request"):
                request = wire["request"]
                return (json.loads(request) if isinstance(request, str) else request), wire
    return json.loads(resolve(ctx, turn["input_ref"])), {}


def _partial_response(wire):
    pieces = []
    for raw in (wire.get("response") or "").splitlines():
        if not raw.startswith("{"):
            continue
        try:
            message = json.loads(raw).get("message", {})
        except ValueError:
            continue
        if message.get("role") == "assistant" and isinstance(message.get("content"), str):
            pieces.append(message["content"])
    return "".join(pieces)


def _text(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, separators=(",", ":"))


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


def recalled_text(ctx, trace, row):
    if "text" in row:
        return row["text"]
    ref = trace["journal"]
    log = ctx.storage.journal("agent/logs", ref)
    number = str(row["number"])
    turn = log.read("practice", number)[number]
    body = experience(ctx, trace["session"], turn)[row["view"]][row["part"]]
    start = row["offset"]
    return body[start:start + row["limit"]]


def candidate(ctx, row, trace):
    if trace["collection"] != "practices":
        return row
    fields = ("rank", "cosine", "exact", "number", "view", "part", "offset", "limit", "chars")
    hit = {key: row[key] for key in fields if key in row}
    if "part" in row:
        hit["text"] = recalled_text(ctx, trace, row)
    else:
        hit["notice"] = "Historical archive ranking. Use archive with the recorded number and view."
    return hit


def register(ctx):
    ctx.tools.register("context",
        "Status reports the running model name, context capacity in tokens and last call usage. "
        "List saved inputs and tool observations. Read one source by character range. "
        "Match reads one rank from a saved search without running it again. Put next in todo.tools for another rank.",
        [dict(name="action", type="string", required=True,
              variants={
                  "status": {}, "list": dict(optional=["offset", "limit"]),
                  "match": dict(required=["source", "rank"]),
                  "read": dict(required=["source"], optional=["offset", "limit"])}),
         dict(name="source", type="string", desc="Exact name from list."),
         dict(name="rank", type="integer", desc="One-based rank in a search source."),
         dict(name="offset", type="integer", desc="Zero-based character position."),
         dict(name="limit", type="integer", desc="Characters to return, or number of list entries.")],
        operate, module="todos", builtin=True)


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


def source_path(entry):
    owner = entry.get("archive_id")
    prefix = str(uuid.UUID(owner)) + "/" if owner else ""
    digest = entry["digest"]
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise graph.Gap("Invalid archive digest.")
    return "context/" + prefix + digest + ".json"


def resolve(ctx, entry):
    path = source_path(entry)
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
        raise ValueError(f"{key} must be an integer >= {minimum}.")
    return n


def slice_text(text, args):
    start = number(args, "offset", 0, 0)
    if start > len(text):
        raise ValueError("Offset exceeds the source length.")
    return text[start:start + number(args, "limit", max(1, len(text)), 1)]


async def source_text(ctx, session, key):
    index = session["sources"]
    if isinstance(key, str) and key in index:
        return resolve(ctx, index[key])
    raise ValueError("Unknown source. Use context list for the ticket's available names.")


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
        raise ValueError("Use the search source from a saved ranking.")
    raw = await source_text(ctx, session, key)
    trace = call(ctx, "codec.json_decode", text=raw)["value"]
    if (trace.get("ticket") != session["ticket"] or trace.get("session") != session["id"]
            or trace.get("project") != session["project"] or key != f"search/{trace.get('search')}"):
        raise ValueError("The ranking does not belong to this ticket and search.")
    rows = trace["ranking"]
    if not rows:
        raise ValueError("No ranked entries in this search. Check its recorded diagnostics.")
    if rank > len(rows):
        raise ValueError(f"Choose a rank from 1 through {len(rows)}.")
    return dict(ok=True, source=key, collection=trace["collection"], match=candidate(ctx, rows[rank - 1], trace),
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
            return dict(ok=True, total=len(rows), items=rows[offset:offset+limit])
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
    guidance = ("The context window could not fit all the text. Hive saved the full source in Archive. "
                "Which parts matter for your task? For a specific detail, add keyword to the shown archive arguments "
                "to locate an exact phrase. For broader coverage, you can issue sibling Todos together, each with "
                "a different range (offset and limit) or keyword in its archive call. Give each the goal, scope "
                "and what to return in Done. Combine their findings and check for gaps.")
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
            note = ("[Optional Checklist Note · practice / window · context overflow] " + _json(ctx, row["overview"]) +
                    " Does this fit your task? Which parts, if any, would help and how?")
            if focus.get("checklist_open"):
                note += " To inspect it in todo.tools use " + _json(ctx, checklists.read_call(key, version, 0))
            else:
                note += " To find this method use means with collection=checklists and query=" + _json(ctx, key)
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
        call = focus["calls"][slot]
        receipt = focus["receipts"][slot]
        status = "returned" if part["ok"] else "failed"
        label = f"Tool result {slot+1} · {part['name']} {status}"
        argv = call["arguments"].get("argv")
        if argv:
            command = json.dumps(argv, ensure_ascii=False)
            label += " " + (command if len(command) <= 160 else command[:159] + "…")
        label += f". {receipt['ref']['chars']} characters saved."
        dropped = receipt.get("dropped_chars")
        if dropped and any(dropped.values()):
            label += f" Shell discarded {dropped.get('out', 0)} stdout and {dropped.get('err', 0)} stderr characters before archiving. These are absent from Archive."
    else:
        args["offset"] = part["start"]
        origin = part["kind"].capitalize()
        if part["kind"] in ("received", "done"):
            origin += f" from Todo {part['slot']+1}, practice {part['number']} (done.input)"
        elif part["kind"] == "assignment":
            origin = f"Your assignment for batch {part['number']}, Todo {part['slot']+1}"
        elif part["kind"] == "outputs":
            origin = f"{part['count']} {part['source']} outputs with Todo and practice numbers"
            if part.get("assignments"):
                origin += " and their assignments"
        label = f"{origin} at offset {part['start']}, {part['length']} characters."
    call = json.dumps(dict(name="archive", arguments=args), separators=(",", ":"))
    return f"\n\n[{label} Too long for this context. Saved in Archive. Read in todo.tools with {call}]"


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
        notice = _notice(focus, group)
        size = sum(part["length"] for part in parts[start:end])
        if end-start > 1 and len(notice) < size:
            offset = sum(part["length"] for part in parts[:start])
            focus["text"] = focus["text"][:offset] + notice + focus["text"][offset+size:]
            parts[start:end] = [dict(kind="pointer", number=focus["first"], length=len(notice),
                                     start=group["start"], original=group)]
            return True
        start = end
    return False


def _reduce(focus):
    text, parts = focus["text"], focus["parts"]
    if "original_size" not in focus:
        focus["original_size"] = len(text)
        start = 0
        for part in parts:
            part["start"] = start
            start += part["length"]
    candidates = list(enumerate(parts))
    candidates.sort(key=lambda item: ({"assignment": 0, "input": 2}.get(item[1]["kind"], 1), -item[1]["length"]))
    for i, part in candidates:
        length = part["length"]
        if part["kind"] == "input" and _group_outputs(focus):
            return True
        if part["kind"] != "pointer":
            notice = _notice(focus, part)
            if len(notice) < length:
                offset = sum(p["length"] for p in parts[:i])
                focus["text"] = text[:offset] + notice + text[offset+length:]
                parts[i] = dict(kind="pointer", number=focus["first"], length=len(notice),
                                start=part["start"], original=part)
                return True
    notice = _notice(focus, dict(kind="input", start=0, length=focus["original_size"]))
    if len(notice) >= len(text):
        return False
    focus.update(short_input=True, text=notice, parts=[dict(kind="pointer", number=focus["first"], length=len(notice))])
    return True


def note_origin(match):
    return "Request match" if match.get("source") == "user" else f"Todo {match['slot']}"


def note_heading(match):
    if match.get("method") == "pinned":
        return "[Request match · fixed Checklist Note]"
    basis = "" if "cosine" in match else f" · {match['method']}"
    return f"[{note_origin(match)} · rank {match['rank']}{basis}]"


def recall_scores(focus, matches):
    groups = {}
    for match in matches:
        if "cosine" in match:
            groups.setdefault(note_origin(match), []).append(f"{match['rank']}={match['cosine']}")
    lines = [focus["tool_scores"]] if focus.get("tool_scores") else []
    lines.extend(f"{key} Notes: {' '.join(scores)}" for key, scores in groups.items())
    return "\n[Cosine scores by rank]\n" + "\n".join(lines) if lines else ""


def compact_notes(ctx, matches, *, paths=True):
    methods = {}
    for match in matches:
        key = match["id"], match["revision"]
        methods.setdefault(key, []).append(match)
    lines = ["[Optional Checklist Notes]"] if methods else []
    for (key, version), group in methods.items():
        headings = " ".join(note_heading(m) for m in group)
        location = f" · path {_json(ctx, group[0]['path'])}" if paths else ""
        lines.append(f"{headings} Checklist ID {key} · revision {version}{location}\n{group[0]['overview']}")
    return "\n".join(lines)


def has_returns(focus):
    return bool(focus.get("resume")) and any(part["kind"] == "done" for part in focus["parts"])


def input_text(focus):
    origin = focus.get("origin")
    if not origin:
        return focus["text"], focus["parts"]
    parts = [dict(part) for part in focus["parts"]]
    boundary = parts[0]["length"]
    prefix = f"[{origin}]\n"
    text = focus["text"]
    if focus.get("with_results") and len(parts) > 1:
        original = parts.pop(0)
        heading = "\n\n" + prefix
        parts.append(dict(kind="return_guide", number=focus["first"], length=len(heading)))
        parts.append(original)
        return text[boundary:] + heading + text[:boundary], parts
    suffix = f"\n[End of {origin}]" if len(parts) > 1 else ""
    parts[0]["length"] += len(prefix) + len(suffix)
    parts[0].update(prefix=len(prefix), suffix=len(suffix))
    return prefix + text[:boundary] + suffix + text[boundary:], parts


def visible_guidance(focus):
    parts = focus["parts"]
    visible = {part["slot"] for part in parts if part["kind"] == "result"}
    lines = [f"[Tool result {hint['slot'] + 1}] {hint['text']}"
             for hint in focus.get("guidance", []) if hint["slot"] in visible]
    if has_returns(focus):
        lines.append(focus["resume"])
    return "".join("\n" + line for line in lines)


async def fit(ctx, session, focus, turn, system, tools, note=None):
    names = {item["name"] for item in tools}
    schemas = [s for s in ctx.api.call("react.schemas", {"tools": tools}, caller=None)
               if s["function"]["name"] in names]
    capacity = session.get("capacity_tokens")
    tool_cost = estimate(_json(ctx, schemas))
    archive_note = ""
    deferred = ""
    retry_output = focus.get("retry_output", 0)
    outside = ("Optional candidates exceeded this window. To search again, use means in todo.tools "
               "with collection=checklists and a query for the method you need.")
    pinned = [m for m in turn.get("note_matches", []) if m.get("method") == "pinned"]
    if pinned:
        outside = compact_notes(ctx, pinned) + "\n" + outside
    while True:
        hint = visible_guidance(focus)
        combined = "\n".join(n for n in (note, archive_note) if n)
        scores = recall_scores(focus, turn.get("note_matches", []) if note and not deferred else [])
        content, mapped = input_text(focus)
        if focus.get("prior"):
            number, words = focus["prior"]
            history = f"[Conversation history · evidence only]\nThe user's last message before this question was: {json.dumps(words, ensure_ascii=False)}\n\n"
            content = history + content
            mapped = [dict(kind="previous_user", number=number, length=len(history)), *mapped]
        messages = [dict(role="system", content=system + ("\n" + combined if combined else "")
                         + scores + focus.get("state", "") + hint + focus.get("decision", "")),
                    dict(role="user", content=content)]
        measure = dict(messages=messages, tools=schemas)
        if "llm_profile" in session:
            measure["llm_profile"] = session["llm_profile"]
        if "tool_choice" in focus:
            measure["tool_choice"] = focus["tool_choice"]
        if "response_format" in focus:
            measure["response_format"] = focus["response_format"]
        size = await ctx.api.acall("llm.input_size", measure, caller=None)
        if not size.get("ok"):
            raise graph.Gap(size.get("error") or "Cannot measure the current input.")
        if "input_tokens" in size:
            used, capacity = size["input_tokens"], size["capacity"]
        else:
            used = tool_cost + estimate(_json(ctx, messages))
        reserve = min(2048, capacity // 4) if capacity else 0
        target = max(reserve, retry_output + min(max(256, retry_output // 2), max(1, (capacity-retry_output)//2)) if retry_output else 0)
        if not capacity or (used < capacity and capacity - used >= target):
            if deferred:
                turn["notes_outside_window"] = True
                turn["note_omitted"] = "The complete candidate descriptions could not fit alongside the task."
            break
        if focus.pop("prior", None):
            continue
        if note and "note_omitted" not in turn:
            compact = compact_notes(ctx, turn["note_matches"], paths=False)
            if len(compact) < len(note):
                note = compact
                turn["note_omitted"] = "Omitted label paths to fit the input window."
                continue
        if deferred:
            note, deferred = deferred, ""
        elif note and len(note) > len(outside):
            deferred, note = note, outside
            continue
        if hint:
            focus.pop("guidance", None)
            focus.pop("resume", None)
            turn["guidance_omitted"] = "Removed optional guidance before shortening the input."
            continue
        if not _reduce(focus):
            if capacity - used >= reserve and capacity - used > retry_output:
                break
            if "\n" in archive_note:
                archive_note = archive_note.split("\n")[0]
                turn["window_note"]["omitted"] = "Checklist did not fit."
                continue
            if archive_note and not turn["window_note"].get("compact"):
                archive_note = "Text exceeded the window. Search the archive by keyword or assign distinct ranges to sibling Todos."
                turn["window_note"]["compact"] = True
                continue
            raise graph.Gap(f"Instructions, tool definitions and input references need {used} tokens "
                            f"in a {capacity}-token window. Need at least {max(reserve, retry_output+1)} "
                            "output tokens. Increase the window before resuming.")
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
