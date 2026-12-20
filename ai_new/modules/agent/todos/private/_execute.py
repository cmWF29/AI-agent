"""One persisted sequence of practices per ticket."""
import asyncio
from time import perf_counter
from copy import deepcopy

from . import _journal as journal
from . import _dialogue as dialogue
from . import _graph as graph
from . import _frames as frames
from . import _format as formatting
from . import _practice as practice
from . import _context as window
from . import _recall as recall
from . import _tool_labels as labels


def call(ctx, name, **args):
    result = ctx.api.call(name, args, caller=None)
    if isinstance(result, dict) and result.get("ok") is False:
        raise graph.Gap(str(result.get("error") or result.get("code") or name))
    return result


def read(ctx, module, path):
    return call(ctx, "store.read", module=module, path=path).get("value") or {}


def encode(ctx, value):
    return call(ctx, "codec.json_encode", value=value)["text"]


def parse_calls(ctx, response):
    batch = []
    for index, item in enumerate(response.get("tool_calls") or [], 1):
        fn = item.get("function") if isinstance(item, dict) else None
        if not isinstance(fn, dict) or fn.get("name") != "todo":
            name = fn.get("name") if isinstance(fn, dict) else None
            if name == "done":
                raise graph.Gap(f"Call {index} called done directly. Call todo with done alone in tools. "
                                "Put the return text in done.arguments.input and omit outer input.")
            raise graph.Gap(f"Call {index} must use todo. Place the operation name {name!r} and its arguments "
                            "inside todo.tools. Supply todo.input with the goal and what to return from the result.")
        args = fn.get("arguments")
        if isinstance(args, str):
            try:
                args = formatting.load_arguments(args)
            except (ValueError, TypeError) as exc:
                raise graph.Gap(f"Todo {index} needs a JSON argument object. {exc}") from exc
        batch.append(args)
    return batch


def ticket(ctx, rec, paths):
    path = paths["ticket_path"]
    row = read(ctx, "agent/tickets", path)
    if row.get("pm") != rec["id"] or row.get("id") != rec["ticket"]:
        raise graph.Gap("Verify the session owner binding for " + rec["ticket"])
    if row.get("frozen") or row.get("status") == "closed":
        raise graph.Gap("Ticket frozen or closed")
    return path, row


async def demand(ctx, name, data):
    response = await ctx.runtime.apply_demand(dict(kind="demand", id=name, input=data))
    if not response.get("ok"):
        fail = response.get("failed") or response.get("result") or response
        raise graph.Gap(name + ": " + str(fail.get("error") or fail.get("code") or fail.get("call")))
    return response["result"]


def archive_turn(ctx, path, wire):
    text = encode(ctx, dict(wire=wire)) + "\n"
    call(ctx, "store.write_text", module="agent/logs", path=path, text=text)


def inbound(rec):
    return [m for m in rec["messages"] if m.get("kind") in ("human", "assignment") and m.get("content")]


def initialize(ctx, rec):
    meta = rec["meta"]
    if meta.get("serial"):
        return
    rec["next_input"] = dict(kind="user", text=meta["request"])
    rec.setdefault("todos", [])
    rec.setdefault("practices", [])
    rec.setdefault("sources", {})
    for key in ("todo_tree", "self_inquiry", "stage", "active", "stages", "flow", "machine"):
        meta.pop(key, None)
    meta["serial"] = True
    meta["practice_seq"] = max([meta.get("practice_seq", 0)] + [p["practice_id"] for p in rec["practices"]])


def checkpoint(ctx, path, before, rec):
    while True:
        rec["updated"] = call(ctx, "clock.now")["ts"]
        result, head = rec.save(ctx, path, before)
        if result.get("ok"):
            return head
        current = result.get("current")
        if not result.get("conflict") or not isinstance(current, dict):
            raise graph.Gap(str(result.get("error") or "Could not save the ticket."))
        old = before["messages"]
        new = current["messages"]
        extra = new[len(old):]
        if (not extra or new[:len(old)] != old or
                any(m.get("kind") not in ("human", "assignment") for m in extra) or
                dict(before, messages=new, updated=current["updated"]) != current):
            raise graph.Gap("Ticket changed during execution. Reconcile the saved practice before resuming.")
        rec["messages"].extend(deepcopy(extra))
        before = current


async def environment(ctx, rec, policy, number):
    session = {k: rec[k] for k in ("id", "ticket", "project", "kind", "role") if k in rec}
    controls = {t["name"]: t for t in recall.controls()}
    catalog = await practice.available(rec, policy, demand, ctx)
    for name in (*controls, "practice"):
        catalog.pop(name, None)
    if {"shell", "artifact_write"} <= catalog.keys() and "publish" not in catalog:
        controls["publish"] = dict(name="publish", desc="Copy a finished outbox file, including binary, to this ticket's Files.",
                                   params=[dict(name="path", type="string", required=True,
                                                desc="Path relative to the outbox. Existing ticket files at this path are replaced.")])
    session["llm_profile"] = (rec.get("meta") or {}).get("llm_profile", "default")
    session.update(practice_id=number, last_usage=(rec["practices"] or [{}])[-1].get("usage"),
                   attempt=str(number), inline_request=f"practice/{number}", tool_owner=rec["id"],
                   meta=dict(todo_owner=True), sources=rec["sources"], todos=rec["todos"],
                   tool_bindings=dict(ticket_close=dict(session=rec["id"], id=rec["ticket"])),
                   serial_executor=True, controls=controls, catalog=catalog)
    return session


def signatures(ctx, specs):
    names = {s["name"] for s in specs}
    return [s for s in call(ctx, "react.schemas", tools=specs) if s["function"]["name"] in names]


def todo_spec(ctx, todo, operations):
    spec = deepcopy(todo)
    tools = next(param for param in spec["params"] if param["name"] == "tools")
    entries = [item["function"] for item in signatures(ctx, operations)]
    item = tools["items"]
    item["properties"]["name"]["enum"] = [entry["name"] for entry in entries]
    item["oneOf"] = [
        dict(description=entry.get("description", ""),
             properties=dict(name=dict(type="string", enum=[entry["name"]]), arguments=entry["parameters"]))
        for entry in entries
    ]
    return spec


def practice_by_id(rec, number):
    if isinstance(rec["practices"], journal.Practices):
        return rec["practices"].edit(number)
    return next(p for p in reversed(rec["practices"]) if p["practice_id"] == number)


async def initial_notes(ctx, rec, turn, frame, catalog):
    if turn["input_kind"] == "user":
        return await recall.label_note(ctx, catalog, dict(input=frame["input"], tools=[]), turn, source="user")
    if turn["input_kind"] == "child":
        parent = rec["stack"][-2]
        index = len(parent["returns"])
        matches = await recall.label_note(ctx, catalog, parent["batch"][index], turn)
        return [dict(match, slot=index + 1) for match in matches or ()]
    return []


def search_number(rec, number):
    candidate = max(number, rec["meta"].get("search_seq", 0) + 1)
    while f"search/{candidate}" in rec["sources"]:
        candidate += 1
    return candidate


def save_suggestions(ctx, rec, session, turn, trace, names):
    number = turn["practice_id"]
    search = search_number(rec, number)
    trace["offered"] = names
    labels.record_search(ctx, session, trace, search, f"input/{number}")
    rec["meta"]["search_seq"] = search
    turn["tool_lookup"]["search"] = search
    turn["retrieval"] = dict(search=search, collection="tools", automatic=True,
                             selected=trace["selected"], offered=names)


async def prepare(ctx, rec, turn, frame, session):
    number = turn["practice_id"]
    cfg = window.model_config(ctx, session)
    structured = formatting.structured(ctx, cfg)
    turn["model_profile"] = session.get("llm_profile", "default")
    if (cfg.get("base_url") or "").rstrip("/") == "https://api.deepseek.com/anthropic":
        turn["strict_tool"] = True
    turn["destination"] = frame["destination"]
    text, parts = frames.assemble(ctx, frame, receipt_budget=cfg.get("context_length") or 8192)
    with_results = structured and bool(frame.get("received") or frame["results"] or frame["history"])
    turn["with_results"] = with_results
    rec["sources"][f"input/{number}"] = window.archive(ctx, text)
    controls, catalog = session["controls"], session["catalog"]
    focus = dict(first=number, with_results=with_results, text=text, parts=parts, calls=frame["tools"], receipts=frame["results"],
                 checklist_available="checklist" in catalog, checklist_open="checklist" in frame["available"])
    if frame["results"]:
        for item in frame["results"]:
            item.setdefault("received_at", number)
        turn["result_sources"] = ["result/" + row["invocation"] for row in frame["results"]]
    if turn["input_kind"] == "child":
        focus["guidance"] = frame.pop("guidance", [])
    elif turn["input_kind"] == "resume" and frame["history"]:
        latest = frame["history"][-1]["owner"]
        focus["resume"] = (f"Batch {latest} finished. Match each reply to what you asked that Todo to do. "
                           "You can still act on your task.")
    note = None
    query = recall.content.tool_input(text, parts, frame["tools"])
    begin = perf_counter()
    with recall.query_batch():
        matches, (suggestions, trace) = await asyncio.gather(
            initial_notes(ctx, rec, turn, frame, catalog),
            recall.suggest_tools(ctx, catalog, query, turn, assignment=frame["input"]))
    turn["timings_ms"]["recall"] = round(1000 * (perf_counter() - begin))
    turn["retrieval_ms"] = {
        name: {k: row[k] for k in ("query_ms", "index_ms") if k in row}
        for name, row in (("tools", trace), ("checklists", turn.get("note_lookup"))) if row}
    if matches:
        turn["note_matches"] = matches
        frame["available"].setdefault("checklist", number)
        focus["checklist_open"] = True
        note = window.compact_notes(ctx, turn["note_matches"])
    suggested = [tool["name"] for tool in suggestions]
    if "checklist" in suggested:
        focus["checklist_open"] = True
    if trace is not None:
        save_suggestions(ctx, rec, session, turn, trace, suggested)
    receipts = frames.evidence(frame)
    if receipts:
        controls["done"]["params"].append(dict(name="source", type="string",
            enum=[r["invocation"] for r in receipts],
            desc="Append an exact receipt to your reply. For commands this copies recorded stdout."))
    operations = [controls[key] for key in ("done", "session_recall", "memory", "archive", "means")]
    if "publish" in controls:
        operations.append(controls["publish"])
    for name in dict.fromkeys(["shell", *frame["available"], *suggested]):
        if name in catalog:
            spec = catalog[name]
            if name == "artifact_write":
                spec = deepcopy(spec)
                for param in spec["params"]:
                    if param["name"] == "content":
                        param["desc"] = "UTF-8 replacement text only. No rendering, packaging or binary encoding."
            if name == "shell" and "publish" in controls:
                spec = deepcopy(spec)
                for param in spec["params"]:
                    if param["name"] == "cwd":
                        param["desc"] = 'Omit for project work. Use "@outbox" to create ticket files before publish.'
            operations.append(spec)
    top = [] if structured else [todo_spec(ctx, controls["todo"], operations)]
    turn.update(request=number, offered=["todo"], tool_sources=dict(todo="System"))
    base = recall.praxis_prompt("shell" in catalog, structured=structured)
    if "publish" in controls:
        base += ('\n【Files】For a downloadable file, generate the required format with a program or script via '
                 'shell(argv, cwd="@outbox"). Verify the file there, then publish(path) using its relative filename. '
                 'Publishing copies existing bytes. It cannot create or convert a missing file.')
    if "artifact_write" in catalog:
        base += (" For plain text only, " + ("use" if "artifact_write" in suggested or "artifact_write" in frame["available"]
                 else "find via means") + " artifact_write(path, content). Reusing a path replaces its text.")
    batch = formatting.STRUCTURED_BATCH if structured else formatting.BATCH
    rules = base + "\n\n[How Hive runs Todos]\n" + batch
    if structured:
        if turn.get("strict_tool"):
            rules += "\nCall todo once. Put todos with optional following, or done, inside decision. Use null for omitted fields."
        else:
            rules += "\n" + formatting.DECISION
        entries = [item["function"] for item in signatures(ctx, operations)]
        response = formatting.response_format(entries, operations)
        focus["response_format"] = response
    else:
        rules += ("\nThe only callable function is todo. Put each operation's name and arguments inside its tools list. "
                  "Use one call per sibling with input for work. To return, put done alone in tools and omit outer input.")
        focus["tool_choice"] = dict(type="function", function=dict(name="todo"))
    if suggestions or any("cosine" in m for m in turn.get("note_matches", [])):
        rules += "\n" + recall.SCORE_GUIDE
    if turn.get("note_matches"):
        rules += "\n" + recall.USER_GUIDE
    state = f"\n[Current practice {number}] "
    if frame["caller"]:
        sibling = int(frame["path"].rsplit("/", 1)[1]) + 1
        focus["origin"] = "Parent assignment"
        if with_results:
            state += (f"Assignment {sibling} from practice {frame['caller']}. You have only the supplied context. "
                      "Return to your parent. Set deliver=true to share the reply with the user too.")
        else:
            state += (f"Todo {sibling} assigned in practice {frame['caller']}. You have the assignment, not the parent conversation. "
                      f"Sibling outputs received: {len(frame.get('received', []))}. "
                      "Done returns to the parent. Set deliver=true to also send it to the user.")
    else:
        focus["origin"] = "Current user input"
        state += "Root. You are Hive. The user is the person addressing you. Done replies to them."
        count = len(dialogue.turns(rec))
        state += f" User turn {count}. Earlier conversation is not attached. Practice numbers count model calls."
        if count > 1:
            state += (f" To recover the preceding exchange, session_recall(start={count-1}, limit=1) without query. "
                      "For all exchanges, start at 1 and continue with next_start.")
        missing = remaining(rec)
        if missing:
            state += "\nRequired successful operations before return: " + ", ".join(missing)
    children = sum(len(group["returns"]) for group in frame["history"])
    if with_results:
        decision = "\n[Your turn] " + formatting.RESULT_GUIDE
    else:
        decision = f"\n[Your turn] Tool results: {len(frame['results'])}. Child outputs: {children}."
        if turn["input_kind"] == "user":
            guide = formatting.DECISION_GUIDE if structured else formatting.DECISION_GUIDE.replace("todos[].tools", "todo.tools")
            decision += " No operations have run for this request yet.\n" + guide
        else:
            if frame["results"]:
                decision += " Check what each result actually establishes. Other work may still be pending."
            decision += " " + formatting.FOLLOWUP_GUIDE
    if turn.get("note_error"):
        decision += "\nChecklist lookup failed: " + turn["note_error"] + " This does not establish absence."
    if "diagnostic" in frame:
        decision += "\n" + recall.RETRY
        diagnostic = frame["diagnostic"]
        if diagnostic.get("repeated_suffix"):
            turn["retry_after_repetition"] = diagnostic["repeated_suffix"]
        elif diagnostic.get("truncated") or LENGTH_FEEDBACK in diagnostic.get("text", ""):
            focus["retry_output"] = diagnostic.get("output_tokens", 0)
    if not frame["caller"]:
        decision += "\nAnswer the current request as Hive. Ground claims about past words or actions in their records."
    if turn["input_kind"] == "child" and not frame["tools"]:
        decision += "\nYour assignment included no tool calls. You can run operations in a new Todo before returning."
    if frame.get("history") or frame["results"]:
        actual = receipts
        if actual:
            decision += "\nTo deliver exact output without retyping it, set done.source to the receipt ID and give an introduction in done.input."
        if not actual:
            decision += "\nNo tools ran in this branch. Child replies are model text."
        elif all(r["name"] == "means" for r in actual):
            decision += "\nOnly lookup calls were attempted. A match runs nothing. If asked to act, use a Todo with an executable call or explain the observed blocker."
        else:
            decision += "\nCheck tool receipts against the requested outcome. A child reply alone does not prove execution."
    focus["state"] = state
    focus["decision"] = decision
    turn["operation_names"] = [item["name"] for item in operations]
    system = rules + "\n" + formatting.instructions(operations)
    if structured:
        direct = [sig for spec in operations if spec["name"] not in suggested and spec["name"] != "done"
                  for sig in recall.synopsis(spec)]
        system += "\nSignatures ([] marks optional fields). Use names and arguments inside tools.\n" + "\n".join(direct)
    system += recall.automatic_guide(turn, suggestions, trace)
    if "knowledge_write" in suggested or "knowledge_write" in frame["available"]:
        system += "\nknowledge_write saves knowledge. It creates no downloadable ticket file."
    if "knowledge_search" in suggested or "knowledge_search" in frame["available"]:
        system += "\nknowledge_search searches documents, never ticket conversations."
    if suggestions:
        scores = recall.tool_scores(row for row in trace["ranking"][:3] if row["candidate"] in suggested)
        if scores:
            basis = ("Best match to the full input or the assignment alone." if trace.get("query_method")
                     else "Matched against the full input.")
            focus["tool_scores"] = scores + " " + basis
    session["capacity_tokens"] = (await window.status(ctx, session))["capacity_tokens"]
    messages = await window.fit(ctx, session, focus, turn, system, top, note)
    end = len(system) + (1 + len(turn["inserted_note"]) if turn.get("inserted_note") else 0)
    scored = end + focus["score_length"]
    turn["input_map"] = dict(first=number, parts=focus["mapped_parts"], short_input=bool(focus.get("short_input")),
                             system_order=["base", "rules", "tools", "notes", "scores", "state", "guidance"],
                             system_ends=[len(base), len(rules), len(system), end, scored,
                                          scored + len(state), len(messages[0]["content"])])
    recall.record(ctx, turn, messages, top, focus.get("response_format"))
    frames.transition(frame, "request", practice=number)
    if structured:
        return dict(messages=messages, response_format=response)
    return dict(messages=messages, tools=signatures(ctx, top), tool_choice=focus["tool_choice"])


def succeeded(rec, operation):
    completed = rec["meta"]["successful"]
    if operation not in completed:
        completed.append(operation)


def remaining(rec):
    completed = rec["meta"].get("successful", [])
    return [op for op in rec["meta"].get("before_done", []) if op not in completed]


async def search(ctx, frame, session, args, invocation):
    if set(args) != {"query", "collection"} or not isinstance(args.get("query"), str):
        raise graph.Gap("Supply query as text and collection as tools, manual or checklists. No search ran.")
    target = args["query"].strip()
    collection = args["collection"]
    if not target or collection not in ("tools", "manual", "checklists"):
        raise graph.Gap("Provide a nonblank query and collection tools, manual or checklists.")
    catalog = session["catalog"]
    if collection == "manual":
        spec = session["controls"].get(target) or catalog.get(target)
        if not spec:
            raise graph.Gap("No manual for " + target + ". List names with means(collection='tools', query='*').")
        if formatting.structured(ctx, window.model_config(ctx, session)) and target in ("done", "todo"):
            return formatting.manual(target)
        return recall.manual(spec)
    if collection == "tools" and target == "*":
        return recall.catalog_summary(ctx, session)
    trace = {}
    matches = await recall.candidates(ctx, list(catalog.values()), target, trace, collection)
    number = session["practice_id"]
    names = [t["name"] for t in matches]
    trace["retrieval"]["offered"] = list(names)
    info = labels.record_search(ctx, session, trace["retrieval"], session["search_id"], invocation)
    if "context" in catalog and "context" not in names:
        names.append("context")
    frame["available"].update(dict.fromkeys(names, number))
    session["offered_by_lookup"] = names
    if collection == "tools" and matches:
        return recall.tool_matches(ctx, target, matches, info)
    return dict(query=target, executed=False, available=names, **info)


async def invoke(ctx, rec, frame, session, item, invocation):
    name, args = item["name"], deepcopy(item["arguments"])
    if name == "means":
        return await search(ctx, frame, session, args, invocation)
    if name == "shell" and args.get("cwd") == "@outbox" and "publish" in session["controls"]:
        args["cwd"] = call(ctx, "store.ticket_output", project=rec["project"], ticket=rec["ticket"])["directory"]
    if name == "publish" and name in session["controls"]:
        if set(args) != {"path"}:
            raise graph.Gap("Provide only path relative to the outbox.")
        file = await asyncio.to_thread(call, ctx, "store.ticket_output", project=rec["project"],
                                       ticket=rec["ticket"], path=args["path"])
        saved = await demand(ctx, "artifacts-write", dict(layer="ticket", project=rec["project"],
                             ticket=rec["ticket"], path=args["path"], encoding="base64", content=file["content"]))
        if not saved.get("path") or saved.get("ok") is False:
            raise graph.Gap(saved.get("error") or "No ticket file was confirmed. Check the output path.")
        return dict(ok=True, file=args["path"], size=saved["size"], location="Ticket Files")
    if name == "session_recall":
        return dialogue.recall(rec, args)
    if name == "archive":
        return recall.read_archive(ctx, rec, args)
    if name == "memory":
        return await recall.lookup(ctx, rec, args, session, invocation)
    if name not in session["catalog"]:
        raise graph.Gap(f"{name} is unavailable here. Check the listed operations or use means to find an alternative.")
    if name != "shell" and name not in frame["available"] and name not in session.get("suggested", ()):
        raise graph.Gap(f"{name} is outside this Todo's tool list. Assign the work and use {name} as the query.\n"
                        + recall.MEANS_EXAMPLE)
    out = await ctx.api.acall("tools.execute", dict(name=name, args=args, defer=True, session=session), caller=None)
    if isinstance(out, dict) and out.get("deferred"):
        result = await ctx.api.acall("demand_engine.run", dict(id=out["demand"], input=out.get("input") or {}), caller=None)
        out = result.get("result", result)
        if isinstance(out, dict) and result.get("ok") is False:
            out = dict(out, ok=False)
    return out


LENGTH_FEEDBACK = ("The output limit cut off this response. Submit a shorter complete call. "
                   "You can refer to evidence by Archive location instead of copying long passages.")


def repeated_tail(text):
    """Find the longest exact periodic suffix of a cut-off generation in linear time."""
    suffix = text[::-1]
    prefix = [0] * len(suffix)
    found = None
    for pos in range(1, len(suffix)):
        n = prefix[pos - 1]
        while n and suffix[n] != suffix[pos]:
            n = prefix[n - 1]
        prefix[pos] = n + int(suffix[n] == suffix[pos])
        length = pos + 1
        period = length - prefix[pos]
        if length >= 3 * period and length % period == 0:
            found = (period, length // period)
    return found


def rejection(turn, reason):
    number = turn["practice_id"]
    tokens = (turn.get("usage") or {}).get("completion_tokens") or 0
    truncated = reason == LENGTH_FEEDBACK
    if truncated:
        last = (turn.get("messages") or [{}])[-1]
        repeated = repeated_tail(last.get("content") or "")
        if repeated:
            size, copies = repeated
            turn["repeated_suffix"] = dict(characters=size, copies=copies)
            reason += (f" Your response ended with {copies} identical {size}-character blocks."
                       " Check whether you intended each copy before submitting again.\n" + frames.REPEAT_NOTE)
    diagnostic = dict(number=number, text=f"Practice {number}. {reason}", output_tokens=tokens,
                      truncated=truncated)
    if truncated and turn.get("repeated_suffix"):
        diagnostic["repeated_suffix"] = turn["repeated_suffix"]
    return diagnostic


def interpret(ctx, rec, turn, result, response_format=None):
    number = turn["practice_id"]
    frame = rec["stack"][-1]
    if (frame.get("state") != "waiting_model" or rec.get("in_flight", {}).get("practice_id") != number
            or frame["events"][-1].get("practice") != number):
        raise graph.Gap("This response does not match the pending model request. Nothing was delivered.")
    if result.get("wire"):
        turn["wire_path"] = f"wire/{rec['id']}/practice-{number}.jsonl"
        journal.archive(archive_turn, ctx, turn["wire_path"], deepcopy(result["wire"]))
    calls = result.get("tool_calls") or []
    turn.update(usage=result.get("usage"), tool_calls=calls,
                messages=[dict(role="assistant", content=result.get("content"), tool_calls=calls,
                               finish=result.get("finish"))])
    if result.get("ok") is False:
        turn["provider_error"] = result.get("code")
        raise graph.Gap(result.get("error") or "Incomplete model response. No call was executed.")
    if result.get("finish") not in ("tool_calls", "stop", "length", "intercepted"):
        raise graph.Gap("Incomplete model response. No call was executed.")
    try:
        if result.get("finish") == "intercepted":
            raise graph.Gap(result["interruption"])
        if result.get("finish") == "length":
            raise graph.Gap(LENGTH_FEEDBACK)
        if response_format:
            raw = result.get("content")
            strict = turn.get("strict_tool", False)
            if strict:
                fn = calls[0].get("function", {}) if len(calls) == 1 else {}
                if fn.get("name") not in ("todo", "done") or (raw or "").strip():
                    raise graph.Gap("Submit exactly one todo function call, with no separate text.")
                raw = fn.get("arguments")
            elif calls:
                raise graph.Gap("Expected one JSON object. Do not mix native calls and JSON.")
            wrapper = fn["name"] if strict else None
            batch = formatting.decode(raw, response_format, turn, wrapped=wrapper)
        else:
            batch = parse_calls(ctx, result)
        done = frames.validate(batch)
        if done and "source" in done:
            exact = frames.copy_receipt(ctx, frame, done["source"])
            turn["copied_receipt"] = done["source"]
            done = dict(done, input=done["input"] + "\n" + exact)
        if done and len(rec["stack"]) == 1 and remaining(rec):
            raise graph.Gap("The ticket still requires successful operations: " + ", ".join(remaining(rec)))
    except graph.Gap as exc:
        frames.transition(frame, "reject", practice=number)
        frame["diagnostic"] = rejection(turn, str(exc))
        turn.update(operation="todo.rejected", status="rejected", error=str(exc))
    else:
        frame.pop("diagnostic", None)
        turn.update(tool="todo", operation="todo")
        if done:
            frames.transition(frame, "done", practice=number)
            finish(ctx, rec, frame, turn, done)
        else:
            frames.transition(frame, "accept", practice=number, count=len(batch))
            frame.update(owner=number, batch=batch, returns=[])
            succeeded(rec, "todo")
            turn.update(dispatch=dict(slots=len(batch)), status="waiting")
    turn["transitions"] = frame["events"]
    frame["events"] = []
    frame["previous"] = number


def finish(ctx, rec, frame, turn, args):
    number = turn["practice_id"]
    invocation = f"{number}{frame['path']}/done"
    output = args["input"]
    deliver = len(rec["stack"]) == 1 or args.get("deliver", False)
    if len(rec["stack"]) > 1:
        parent = rec["stack"][-2]
        frame["delivered"] = deliver
        turn["return_to"] = frames.collect(ctx, parent, frame["destination"], number, window.archive(ctx, output), frame)
        succeeded(rec, "todo.delegate")
    if deliver:
        turn["delivery"] = dict(operation="done", via="todo.tools", invocation=invocation)
        rec["messages"].append(dict(role="assistant", kind="delivery", at=call(ctx, "clock.now")["ts"],
                                    content=output, practice=number, invocation=invocation,
                                    files=list(dict.fromkeys(r["file"] for r in frames.evidence(frame) if r.get("file"))),
                                    operations=[dict(id=r["invocation"], name=r.get("operation", r["name"]), ok=r["ok"])
                                                for r in frames.evidence(frame)]))
        if len(rec["stack"]) == 1:
            rec["summary"] = output
    frames.transition(frame, "return", practice=number, invocation=invocation, deliver=deliver)
    turn.update(status="done", operation="todo.done", executed=["done"])
    rec["stack"].pop()


def close_journal(rec, turn, closed):
    turn["closure"] = dict(ticket=closed["id"], verdict=closed.get("verdict"), at=closed.get("closed"))
    for practice in rec["practices"]:
        if practice.get("status") == "waiting":
            practice_by_id(rec, practice["practice_id"]).update(status="interrupted", error="Ticket closed before the child returned.")
    rec.pop("next_input", None)
    rec.pop("focus", None)
    rec["stack"] = []
    rec["status"] = "idle"
    meta = rec["meta"]
    meta.pop("blocked", None)
    meta.pop("recovery", None)
    meta.update(role_state="completed", ticket_closed=True)


def pending(rec):
    return inbound(rec)[rec["meta"].get("human_count", 0):]


def redirect(rec):
    queue = pending(rec)
    for index, message in enumerate(queue):
        if not message.get("interrupt"):
            continue
        if rec.get("pending_tool") and rec["meta"].get("recovery") and message.get("acknowledge") != rec["pending_tool"]:
            continue
        meta = rec["meta"]
        for frame in rec.get("stack", ()):
            owner = frame.get("owner")
            if owner:
                turn = practice_by_id(rec, owner)
                if turn.get("status") == "waiting":
                    turn.update(status="interrupted", error="Stopped by a new user instruction.")
        rec["stack"] = []
        for key in ("pending_tool", "next_input"):
            rec.pop(key, None)
        meta.pop("recovery", None)
        meta.pop("blocked", None)
        for skipped in queue[:index]:
            skipped["superseded"] = True
        meta["human_count"] = meta.get("human_count", 0) + index
        start(rec)
        return True
    return False


def start(rec):
    meta = rec["meta"]
    if "next_input" in rec:
        initial = rec.pop("next_input")
        if initial.get("kind") != "user":
            raise graph.Gap("Interrupted earlier protocol. Supply a new ticket input.")
        text = initial["text"]
    else:
        message = pending(rec)[0]
        text = message["content"]
        message["root_round"] = meta["practice_seq"] + 1
        meta["human_count"] = meta.get("human_count", 0) + 1
    meta.update(successful=[], request_number=meta["practice_seq"] + 1)
    rec["stack"] = [frames.create(dict(input=text, tools=[]))]


async def execute_slot(ctx, rec, frame, policy, invocation, ticket_path):
    if (frame["state"] != "waiting_tool" or frame.get("waiting") != invocation
            or rec.get("pending_tool") != invocation):
        raise graph.Gap("Tool dispatch does not match the pending slot. Nothing ran.")
    number = frame["caller"]
    item = frame["tools"][len(frame["results"])]
    name = item["name"]
    owner = practice_by_id(rec, number)
    session = await environment(ctx, rec, policy, number)
    session["invocation_id"] = invocation
    session["search_id"] = search_number(rec, number)
    lookup = owner.get("retrieval") or {}
    if lookup.get("automatic"):
        session["suggested"] = lookup["offered"]
    try:
        value = await invoke(ctx, rec, frame, session, item, invocation)
    except Exception as exc:
        value = dict(ok=False, error=str(exc) or type(exc).__name__)
    ok = not isinstance(value, dict) or value.get("ok") is not False
    spec = session["controls"].get(name) or session["catalog"].get(name)
    text = recall.observation(ctx, item, spec, value, ok)
    closed = None
    if name == "ticket_close":
        row = read(ctx, "agent/tickets", ticket_path)
        if row.get("id") == rec["ticket"] and row.get("status") == "closed":
            closed = row
    frames.receive(ctx, frame, invocation, name, text, number, ok, closed=bool(closed))
    receipt = frame["results"][-1]
    receipt["operation"] = frames.operation(item)
    if ok and name == "publish" and name in session["controls"]:
        receipt["file"] = value["file"]
    if (ok and name == "artifact_write" and isinstance(value, dict) and value.get("path")
            and value.get("layer") == "ticket" and (item["arguments"].get("ticket") or rec["ticket"]) == rec["ticket"]):
        receipt["file"] = item["arguments"]["path"]
    if session.get("offered_by_lookup"):
        receipt["offered"] = session["offered_by_lookup"]
    if name == "shell" and isinstance(value, dict) and value.get("dropped_chars"):
        receipt["dropped_chars"] = value["dropped_chars"]
    if ok:
        hint = recall.result_guidance(receipt["operation"], value)
        if hint:
            frame.setdefault("guidance", []).append(dict(slot=len(frame["results"]) - 1, text=hint))
    if f"search/{session['search_id']}" in rec["sources"]:
        receipt["search"] = rec["meta"]["search_seq"] = session["search_id"]
        if "context" in session["catalog"]:
            frame["available"]["context"] = number
    reader = (spec or {}).get("result_reader")
    if reader in session["catalog"]:
        frame["available"][reader] = number
    owner.setdefault("executed", []).append(name)
    owner.setdefault("observations", {})[invocation] = receipt
    rec["sources"]["result/" + invocation] = receipt["ref"]
    if ok and not (isinstance(value, dict) and (value.get("vector_error") or value.get("catalog_error"))):
        op = name
        if name == "memory":
            op += ".query"
        succeeded(rec, op)
    rec.pop("pending_tool")
    return closed


def resume_truncated(rec):
    meta = rec["meta"]
    released = meta.pop("resume_request", None)
    if (not meta.get("recovery") or rec.get("pending_tool") or rec.get("in_flight")
            or not rec.get("stack") or not rec.get("practices")):
        return
    frame, turn = rec["stack"][-1], rec["practices"][-1]
    number = turn["practice_id"]
    events = frame["events"]
    if (frame["state"] != "blocked" or len(events) < 2 or events[-1]["event"] != "block"
            or events[-2]["event"] != "request" or events[-2].get("practice") != number
            or turn.get("status") != "failed" or turn.get("error") != meta["recovery"]
            or events[-1].get("invocation") or turn.get("executed") or turn.get("delivery")
            or turn.get("dispatch") or not turn.get("messages")):
        return
    last = turn["messages"][-1]
    if last.get("finish") == "length":
        frames.transition(frame, "retry_length", practice=number)
        frame.update(previous=number, diagnostic=rejection(turn, LENGTH_FEEDBACK))
    elif released == number and not turn.get("executed") and not turn.get("delivery"):
        frames.transition(frame, "retry_request", practice=number)
    else:
        return
    meta.pop("recovery")


async def run_serial(ctx, payload, before, policy):
    async with journal.Writer() as writer:
        return await _drive(ctx, payload, before, policy, writer)


async def _drive(ctx, payload, before, policy, writer):
    rec = journal.Session(ctx, before)
    writer.archive_id = rec.log.uid
    initialize(ctx, rec)
    meta, path = rec["meta"], payload["path"]
    meta["llm_profile"] = payload.get("llm_profile", meta.get("llm_profile", "default"))
    resume_truncated(rec)
    started = call(ctx, "clock.now")["ts"]
    active = rec.pop("in_flight", None)
    if active:
        active.update(status="interrupted", error="Interrupted request. No result was delivered.")
        rec["practices"].append(active)
        if (rec.get("stack")
                and rec["stack"][-1]["state"] == "waiting_model" and not rec.get("pending_tool")
                and not active.get("executed") and not active.get("delivery") and not active.get("dispatch")):
            frames.transition(rec["stack"][-1], "resume_request", practice=active["practice_id"])
        else:
            meta["recovery"] = active["error"]
    if rec.get("pending_tool"):
        meta["recovery"] = "Unconfirmed execution " + rec["pending_tool"] + ". Inspect effects before reissuing."
    if meta.get("recovery"):
        redirect(rec)
    meta.pop("blocked", None)
    while not meta.get("recovery"):
        if ctx.runtime.cancelled(rec["id"], started):
            if writer.background:
                before = await writer.save(checkpoint, ctx, path, before, rec)
            return dict(ok=True, rec=before)
        if writer.background and pending(rec) and (not rec.get("stack") or any(m.get("interrupt") for m in pending(rec))):
            before = await writer.save(checkpoint, ctx, path, before, rec)
        redirect(rec)
        if not (rec.get("stack") or "next_input" in rec or pending(rec)):
            meta["role_state"], rec["status"] = "completed", "idle"
            before = await writer.save(checkpoint, ctx, path, before, rec)
            if pending(rec):
                continue
            return dict(ok=True, rec=before)
        if not rec.get("stack") or rec["stack"][-1]["state"] in ("preparing", "slots"):
            ticket(ctx, rec, payload)
        meta["role_state"], rec["status"] = "working", "running"
        completed_action = False
        try:
            if not rec.get("stack"):
                start(rec)
            frame = rec["stack"][-1]
            state = frame["state"]
            if state == "slots":
                if len(frame["results"]) == len(frame["tools"]):
                    frames.transition(frame, "assembled")
                else:
                    _, _, invocation = frames.dispatch(frame)
                    rec["pending_tool"] = invocation
                    before = await writer.save(checkpoint, ctx, path, before, rec)
                    ticket(ctx, rec, payload)
                    if redirect(rec):
                        before = await writer.save(checkpoint, ctx, path, before, rec)
                        continue
                    frame = rec["stack"][-1]
                    begin = perf_counter()
                    closed = await execute_slot(ctx, rec, frame, policy, invocation, payload["ticket_path"])
                    frame["tools_ms"] = frame.get("tools_ms", 0) + round(1000 * (perf_counter() - begin))
                    completed_action = True
                    if closed:
                        owner = practice_by_id(rec, frame["caller"])
                        owner["closure_transitions"] = frame["events"]
                        close_journal(rec, owner, closed)
                        return dict(ok=True, rec=await writer.save(checkpoint, ctx, path, before, rec))
            elif state == "children":
                if len(frame["returns"]) < len(frame["batch"]):
                    rec["stack"].append(frames.child(frame))
                else:
                    owner = practice_by_id(rec, frame["owner"])
                    owner["dispatch"]["returns"] = frame["returns"]
                    frames.complete(frame)
                    owner["dispatch"]["returned"] = meta["practice_seq"] + 1
                    owner["status"] = "done"
            elif state == "preparing":
                number = meta["practice_seq"] + 1
                kind = "child" if frame["path"] else "user"
                if frame.get("previous"):
                    kind = "retry" if "diagnostic" in frame else "resume"
                turn = dict(id=f"practice/{number}", practice_id=number, status="doing", attempt=number,
                            tool="", tool_calls=[], messages=[], usage=None, input_kind=kind)
                if frame["caller"]:
                    turn["caller"] = frame["caller"]
                if frame.get("previous"):
                    turn["previous_in_frame"] = frame["previous"]
                begin = perf_counter()
                times = turn["timings_ms"] = dict(tools=frame.pop("tools_ms", 0))
                session = await environment(ctx, rec, policy, number)
                if kind == "user":
                    frames.requirements(meta, session["catalog"])
                request = await prepare(ctx, rec, turn, frame, session)
                meta["practice_seq"] = number
                rec["in_flight"] = turn
                before = await writer.save(checkpoint, ctx, path, before, rec)
                ticket(ctx, rec, payload)
                if any(m.get("interrupt") for m in pending(rec)):
                    turn.update(status="interrupted", error="Replaced before the model request.")
                    rec["practices"].append(rec.pop("in_flight"))
                    redirect(rec)
                    before = await writer.save(checkpoint, ctx, path, before, rec)
                    continue
                request["llm_profile"] = meta["llm_profile"]
                if turn.get("window", {}).get("output_tokens"):
                    request["output_tokens"] = turn["window"]["output_tokens"]
                request["cancel"] = dict(id=rec["id"], since=started)
                transport = getattr(ctx.api, "transport", None)
                if (request.get("response_format") and not turn.get("strict_tool") and transport
                        and all(transport.kind_for(route)[0] == "direct" for route in ("llm.chat", "net.request_stream"))):
                    request["stop_when"] = frames.BatchStream()
                submitted = perf_counter()
                times["prepare"] = round(1000 * (submitted - begin)) - times["recall"]
                try:
                    result = await ctx.api.acall("llm.chat", request, caller=None)
                finally:
                    times["model"] = round(1000 * (perf_counter() - submitted))
                interpret(ctx, rec, turn, result, request.get("response_format"))
                rec["practices"].append(rec.pop("in_flight"))
                completed_action = True
            else:
                raise graph.Gap(f"Cannot resume Todo in state {state}. Inspect its last recorded operation.")
        except journal.WriteError:
            raise
        except Exception as exc:
            meta["recovery"] = str(exc) or type(exc).__name__
            if "in_flight" in rec:
                turn = rec.pop("in_flight")
                turn.update(status="failed", error=meta["recovery"])
                rec["practices"].append(turn)
        if completed_action and not meta.get("recovery"):
            writer.record(checkpoint, ctx, path, before, rec)
    frames.block(rec)
    meta.update(role_state="blocked", blocked=dict(reason="practice_interrupted", missing=[meta["recovery"]]))
    rec["status"] = "idle"
    stored = await writer.save(checkpoint, ctx, path, before, rec)
    await demand(ctx, "ticket-note", dict(id=rec["ticket"], text=meta["recovery"]))
    return dict(ok=True, rec=stored)


async def run_ticket(ctx, payload):
    with ctx.storage.claim("agent/logs", payload["id"]) as acquired:
        before = read(ctx, "agent/logs", payload["path"])
        meta = before.get("meta") or {}
        if not (meta.get("todo_owner") and before.get("kind") == "pm" and before.get("id") == payload["id"]):
            raise graph.Gap("Run the ticket relay from its bound owner session")
        if not acquired:
            return dict(ok=True, rec=before, skipped="session_active")
        _, bound = ticket(ctx, before, payload)
        payload = dict(payload, llm_profile=(bound.get("meta") or {}).get("llm_profile", "default"))
        policy = read(ctx, "agent/todos", "execution.yaml")
        return await run_serial(ctx, payload, before, policy)
