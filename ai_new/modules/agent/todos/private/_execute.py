"""One persisted sequence of practices per ticket."""

from hive_policy import policy
import asyncio
from copy import deepcopy
import logging
import re

from . import _schema
from . import _completion
from ._completion import restore as restore_progress
from . import _journal as journal
from . import _contract as contract
from . import _inputs
from . import _dialogue as dialogue
from . import _graph as graph
from . import _frames as frames
from . import _format as formatting
from . import _practice as practice
from . import _context as window
from ._context import call, encode
from . import _recall as recall
from . import _tool_labels as labels


def read(ctx, module, path):
    return call(ctx, "store.read", module=module, path=path).get("value") or {}


def ticket(ctx, rec, paths, *, snapshot=False):
    path = paths["ticket_path"]
    row = read(ctx, "agent/tickets", path)
    if not journal.bound(row, rec):
        raise graph.Gap(contract.text("journal_errors", "owner_session", ticket=rec["ticket"]))
    if row.get("frozen") or row.get("status") == "closed":
        raise graph.Gap(contract.text("journal_errors", "frozen"))
    if snapshot:
        rec.stage_ticket(row)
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


def initialize(ctx, rec):
    meta = rec["meta"]
    if meta.get("serial"):
        return
    rec["next_input"] = dict(kind="user", text=meta["request"])
    rec.setdefault("todos", [])
    rec.setdefault("practices", [])
    rec.setdefault("sources", {})
    meta["serial"] = True
    meta["practice_seq"] = 0


def checkpoint(ctx, path, before, rec):
    while True:
        journal.require_owner()
        rec["updated"] = call(ctx, "clock.now")["ts"]
        result, head = rec.save(ctx, path, before)
        if result.get("ok"):
            return head
        current = result.get("current")
        if not result.get("conflict") or not isinstance(current, dict):
            raise graph.Gap(str(result.get("error") or contract.text("journal_errors", "save")))
        old = before["messages"]
        new = current["messages"]
        extra = new[len(old):]
        expected = dict(before, messages=new, updated=current["updated"])
        if any(m.get("interrupt") for m in extra):
            expected["meta"] = dict(before["meta"], interrupting=True)
        if (not extra or new[:len(old)] != old or
                any(m.get("kind") != "human" for m in extra) or
                expected != current):
            raise graph.Gap(contract.text("journal_errors", "reconcile"))
        rec["messages"].extend(deepcopy(extra))
        if any(m.get("interrupt") for m in extra):
            rec["meta"]["interrupting"] = True
        before = current


def requirement_catalog(items, access, policy):
    catalog = practice.eligible(items, access, policy)
    controls = controls_for(catalog)
    return {**catalog, **controls}, controls


def prerequisites(ctx, payload):
    meta = payload["meta"]
    policy = payload["execution"]
    with contract.bind(payload["prompts"], ctx.demand_engine, policy, ctx.codec, ctx.clock):
        try:
            catalog, _ = requirement_catalog(payload.get("items") or (), meta.get("tool_access"), policy)
            return dict(required=frames.requirements(meta, catalog))
        except ValueError as exc:
            return dict(unavailable=str(exc))


def controls_for(catalog):
    """publish writes text of its own; it does not depend on exec or any workspace tool."""
    controls = {t["name"]: t for t in recall.controls(catalog)}
    if "publish" not in catalog:
        controls["publish"] = contract.section("publication")
    return controls


async def environment(ctx, rec, policy, number):
    session = {k: rec[k] for k in ("id", "ticket", "project", "kind") if k in rec}
    catalog = await practice.available(rec, policy, demand, ctx)
    controls = controls_for(catalog)
    for name in controls:
        catalog.pop(name, None)
    session["llm_profile"] = (rec.get("meta") or {}).get("llm_profile", "default")
    session.update(practice_id=number, last_usage=(rec["practices"] or [{}])[-1].get("usage"),
                   attempt=str(number), inline_request=f"practice/{number}", tool_owner=rec["id"],
                   meta=dict(todo_owner=True), sources=rec["sources"], todos=rec["todos"],
                   tool_bindings=dict(ticket_note=dict(id=rec["ticket"]), ticket_close=dict(session=rec["id"], id=rec["ticket"])),
                   serial_executor=True, controls=controls, catalog=catalog)
    return session


def practice_by_id(rec, number):
    if isinstance(rec["practices"], journal.Practices):
        return rec["practices"].edit(number)
    return next(p for p in reversed(rec["practices"]) if p["practice_id"] == number)


async def initial_notes(ctx, rec, turn, frame, catalog, query, failed_tools, repeated_tools, returned_tools):
    kind = turn["input_kind"]
    source = "todo" if kind == "child" else kind
    rejection_event = None
    if kind == "retry":
        diagnostic = frame["diagnostic"]
        prior = recall.decision_record(rec, diagnostic["number"])
        calls, _ = formatting.rejected_submission(prior)
        known = {*prior.get("offered", ()), *prior.get("deferred_tools", ())}
        names = [fn["name"] for fn in calls if isinstance(fn.get("name"), str) and fn["name"] in known]
        rejection_event = recall.rejection_event(diagnostic, names)
    matches = await recall.label_note(ctx, catalog, frame, turn, source=source, query=query,
                                      prior=bool(rec.get("practices")), rejection=rejection_event,
                                      failed_tools=failed_tools, repeated_tools=repeated_tools, returned_tools=returned_tools)
    if kind == "child":
        slot = len(rec["stack"][-2]["returns"]) + 1
        return [dict(match, slot=slot) for match in matches or ()]
    if kind == "retry" and matches:
        window.number_notes(matches, **correction_slots(rec, frame["diagnostic"]["number"]))
    return matches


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


def with_index(controls):
    spec = deepcopy(controls["session_recall"])
    spec["params"].append(contract.section("indexed"))
    controls["session_recall"] = spec


def tool_source(sources, name, kind, receipt=None, **fields):
    """Record evidence without changing the offer or exposing it in the model request."""
    if receipt is not None:
        fields.update(number=receipt["number"], operation=receipt.get("operation") or receipt["name"])
        for key in ("invocation", "search"):
            if key in receipt:
                fields[key] = receipt[key]
    reason = dict(kind=kind, **{k: v for k, v in fields.items() if v is not None})
    reasons = sources.setdefault(name, [])
    if reason not in reasons:
        reasons.append(reason)


def tool_origins(ctx, offered, sources):
    """Project diagnostics onto the fitted request. A bad reason cannot revoke an offer."""
    structures = getattr(ctx.api, "structures", None)
    result = {}
    for tool in offered:
        name = tool["name"]
        result[name] = []
        for reason in sources.get(name, ()):
            if structures is not None:
                try:
                    structures.validate("ToolSource", reason, f"tool_sources[{name}]")
                except ctx.ApiError as exc:
                    logging.warning("Invalid tool disclosure source for %s: %s", name, exc)
                    continue
            result[name].append(reason)
    return result


def bind_readers(frame, receipts, catalog, *, detached=False):
    """A receipt keeps its reader across returns, retries and restored frames."""
    sources = {}

    def grant(name, kind, receipt):
        if name in catalog:
            frame["available"].setdefault(name, receipt["number"])
            tool_source(sources, name, kind, receipt)

    paired = {r["invocation"] for r in frame.get("results", []) if frames.paired(r, detached)}
    for receipt in receipts:
        if receipt.get("search"):
            grant("context", "search_reader", receipt)
        if receipt.get("argument_source") and receipt.get("invocation") not in paired:
            grant("context", "argument_reader", receipt)
        if receipt.get("search"):
            grant("tool_labels", "search_inspection", receipt)
        if receipt["name"] == "project_tool":
            grant("tool_labels", "command_labels", receipt)
        tool = catalog.get(receipt["name"], {})
        grant(tool.get("managed_by"), "manager", receipt)
        if contract.publish_path(receipt):
            grant("ticket_read_doc", "published_file", receipt)
        else:
            grant(tool.get("result_reader"), "result_reader", receipt)
    return sources


def note_tools(matches, catalog, controls):
    links = {}
    for match in matches:
        missing = []
        for name in match.get("tools", []):
            if name not in catalog and name not in controls:
                missing.append(name)
                continue
            links.setdefault(name, []).append(match["id"])
        if missing:
            match["unavailable_tools"] = missing
    return links


async def prepare(ctx, rec, turn, frame, session, *, prompt="", extra_note="", recorded_inventory=None,
                  replay_time=None, note_responses=False):
    journal.stage_preparation(rec, frame)
    number = turn["practice_id"]
    turn["started_at"] = contract.timestamp() if replay_time is None else replay_time
    if turn["input_kind"] == "user":
        meta = rec["meta"]
        meta["before_done"] = frames.requirements(meta, labels.eligible(session))
    turn["model_profile"] = session.get("llm_profile", "default")
    turn["destination"] = frame["destination"]
    current = frames.current_input(frame)
    model_cfg = window.model_config(ctx, session)
    endpoint = (model_cfg.get("base_url") or "").rstrip("/")
    detached = endpoint in contract.input_policy()["detached_receipt_endpoints"]
    text, parts = frames.assemble(ctx, current, detached=detached)
    with_results = bool(current.get("received") or current["results"] or current["history"])
    turn["with_results"] = with_results
    if frame.get("step_method"):
        turn["active_checklist"] = frame["step_method"]
        frame["available"].setdefault("checklist", number)
    if frame.get("reflection"):
        turn["active_checklist"] = contract.text("recall", "reflection_method")
        frame["available"].setdefault("checklist", number)
    turn.pop("result_sources", None)
    turn.pop("page_from", None)
    controls, catalog = dict(session["controls"]), session["catalog"]
    receipts = frames.evidence(current)
    sources = bind_readers(current, receipts, catalog, detached=detached)
    if frame.get("step_method"):
        tool_source(sources, "checklist", "active_checklist")
    if frame.get("reflection"):
        tool_source(sources, "checklist", "reflection")
    if "diagnostic" not in frame:
        previous_lookups = frame.pop("lookup_actions", ())
        batch = current["results"]
        if batch and not current["history"] and all(r.get("disclosed_actions") and r["name"] == "means" for r in batch):
            selected = {(c["name"], c["action"]) for r in batch for c in r["disclosed_actions"]}
            names = {name for name, _ in selected}
            for choice in previous_lookups:
                name, action = choice["name"], choice["action"]
                if name in names and (name, action) not in selected:
                    selected.add((name, action))
                    if action in _schema.actions(catalog.get(name, {})):
                        tool_source(sources, name, "previous_lookup", number=turn.get("previous_in_frame"), action=action)
            frame["lookup_actions"] = [dict(name=name, action=action) for name, action in sorted(selected)
                                       if action in _schema.actions(catalog.get(name, {}))]
            for choice in frame["lookup_actions"]:
                request_action(frame, **choice)
    for receipt in receipts:
        name = receipt["name"]
        for offered in receipt.get("offered", ()):
            if offered in frame["available"]:
                tool_source(sources, offered, "lookup", receipt)
        if receipt.get("cursor") and name in frame["available"]:
            tool_source(sources, name, "cursor", receipt)
        if not receipt["ok"] and (spec := controls.get(name) or catalog.get(name)):
            frame["available"].setdefault(name, receipt["number"])
            tool_source(sources, name, "unconfirmed_call" if receipt.get("outcome_unknown") else "failed_call", receipt)
            operation = receipt.get("operation")
            if operation in frames.qualified_actions(spec):
                request_action(frame, name, operation[len(name) + 1:])
        if receipt.get("disclosed_action"):
            choice = receipt["disclosed_action"]
            request_action(frame, **choice)
            tool_source(sources, choice["name"], "receipt_action", receipt, action=choice["action"])
        for choice in receipt.get("disclosed_actions", ()):
            request_action(frame, **choice)
            tool_source(sources, choice["name"], "lookup_action", receipt, action=choice["action"])
    if "publish" in controls:
        for receipt in receipts:
            if receipt.get("workspace_files") and receipt.get("ok"):
                frame["available"].setdefault("publish", receipt["number"])
                tool_source(sources, "publish", "workspace_file", receipt)
    if turn["input_kind"] == "user" and "ticket_read_doc" in catalog:
        if recorded_inventory is not None:
            turn.update(recorded_inventory)
        else:
            try:
                inventory = await demand(ctx, "ticket-files", dict(id=rec["ticket"]))
            except graph.Gap as exc:
                turn["file_error"] = str(exc)
            else:
                turn["file_count"] = inventory["total"]
                if len(inventory["items"]) == inventory["total"]:
                    turn["file_listing"] = inventory["items"]
        if turn.get("file_error") or turn.get("file_count"):
            frame["available"].setdefault("ticket_read_doc", number)
            tool_source(sources, "ticket_read_doc", "inventory_error" if turn.get("file_error") else "ticket_files")
    focus = dict(first=number, input_kind=turn["input_kind"], text=text, parts=parts, calls=current["tools"], receipts=current["results"],
                 submissions={s["number"]: s for s in current.get("submissions", [])},
                 detached_receipts=detached)
    if current["results"]:
        turn["result_sources"] = ["result/" + row["invocation"] for row in current["results"]]
    if turn["input_kind"] == "resume" and current["history"]:
        latest = current["history"][-1]["owner"]
        focus["resume"] = contract.text("recall", "resumed", batch=latest)
    note = None
    session["capacity_tokens"] = (await window.status(ctx, session))["capacity_tokens"]
    assignment = frame["input"]
    focus["assignment_number"] = recall.assignment_number(rec, turn)
    intent_parts = parts
    focus["assignment_fits"] = await window.block_fits(ctx, session, assignment)
    if not focus["assignment_fits"]:
        focus["assignment_excerpt"] = window.assignment_excerpt(assignment, parts[0])
        _, spans = focus["assignment_excerpt"]
        ranges = [dict(span, start=span["source_start"]) for span in spans]
        intent_parts = [dict(parts[0], authored=ranges), *parts[1:]]
    query = recall.content.tool_input(text, intent_parts, current["tools"], resolve=lambda ref: window.resolve(ctx, ref))
    state = _inputs.projection(current, receipts)
    failed = [r for r in receipts if contract.outcome(r) is False]
    repeated_tools = list(dict.fromkeys(r["name"] for r in receipts if r.get("repeat_of")))
    failed_tools = list(dict.fromkeys(r["name"] for r in failed))
    begin = contract.now()
    task = recall.content.tool_input(text, intent_parts[:1], ())
    returned = dict.fromkeys(item["name"] for item in receipts)
    if "resume" in focus:
        returned["todo"] = None
    eligible = labels.eligible(session)
    direct = contract.direct_tools(eligible)
    prior_turns = {}
    if state["origin"] == "root" and "session_recall" in controls and rec["meta"].get("request_number", 1) > 1:
        prior_turns = {row["practice"]: row["turn"] for row in dialogue.turns(rec)[:-1]}
    previous = frame.get("schema_order", ())
    restored = previous if turn["input_kind"] == "retry" else ()
    if not restored and turn["input_kind"] == "retry" and turn.get("previous_in_frame"):
        restored = recall.decision_record(rec, turn["previous_in_frame"]).get("offered", ())
    registrations = {grant["name"]: grant for grant in frame.get("registrations", [])}
    for receipt in receipts:
        reference = receipt.get("command_ref")
        if reference:
            registrations[reference["name"]] = dict(reference, invocation=receipt["invocation"], number=receipt["number"])
    if registrations:
        frame["registrations"] = list(registrations.values())
    registered = {name: grant["invocation"] for name, grant in registrations.items()
                  if catalog.get(name, {}).get("binding", {}).get("revision") == grant["revision"]}
    continuations = contract.input_policy().get("receipt_actions", {})
    for receipt in receipts:
        if receipt.get("ok"):
            for target in continuations.get(receipt.get("operation"), ()):
                name, _, action = target.partition(".")
                if name in eligible and action in _schema.actions(eligible[name]):
                    request_action(frame, name, action)
                    tool_source(sources, name, "receipt_action", receipt, action=action)
    requested = frame.get("diagnostic", {}).get("requested_tools", ())
    selections = {}
    for choice in frame.get("action_requests", ()):
        selections.setdefault(choice["name"], []).append(choice["action"])
    caller = frame["caller"]
    required = [] if caller else remaining(rec)
    for operation in required:
        name, _, action = operation.partition(".")
        if name in eligible:
            selections.setdefault(name, []).append(action)
            tool_source(sources, name, "required", action=action)
    excluded_terminals = contract.completion_policy()["terminal"] if required else ()
    menu_catalog = eligible
    if required:
        state["pending_operations"] = list(required)
        menu_catalog = {k: v for k, v in eligible.items() if k not in excluded_terminals}
    names = dict.fromkeys([*direct, *frame["available"], *restored, *requested, *selections,
                          *registered])
    if prior_turns:
        names["session_recall"] = None
        tool_source(sources, "session_recall", "conversation")
    if "diagnostic" in frame:
        names["archive"] = None
        tool_source(sources, "archive", "rejection", number=frame["diagnostic"].get("number"))
    for receipt in receipts:
        if receipt["name"] == "memory":
            names["archive"] = None
            tool_source(sources, "archive", "memory_search", receipt)
    excluded = recall.automatic_exclusions(turn, bool(rec.get("practices")), "tools")
    deferred = {name: spec for name, spec in menu_catalog.items() if name not in names and name not in excluded}
    evidence = recall.selector_evidence(current, receipts, text, parts)
    excerpt = None if focus["assignment_fits"] else dict(chars=len(assignment), archive="archive" in eligible)
    with recall.query_batch(query, task, evidence=evidence, excerpt=excerpt):
        matches, (suggestions, trace), memories = await asyncio.gather(
            initial_notes(ctx, rec, turn, current, catalog, query, failed_tools, repeated_tools, tuple(returned)),
            recall.suggest_tools(ctx, deferred, query, turn),
            recall.active_memory(ctx, rec, turn, query, parts=parts))
    if prior_turns:
        for hit in memories:
            if hit["view"] == "input" and hit["origin"] == "user_input" and hit["number"] in prior_turns:
                hit["user_turn"] = prior_turns[hit["number"]]
    focus["memories"] = list(memories)
    turn.setdefault("timings_ms", {})["recall"] = round(1000 * (contract.now() - begin))
    turn["retrieval_ms"] = {
        name: {k: row[k] for k in recall.QUERY_TIMINGS if k in row}
        for name, row in (("tools", trace), ("memory", turn.get("memory_lookup")), ("checklists", turn.get("note_lookup")),
                          ("failed_calls", turn.get("note_lookup", {}).get("failure")),
                          ("rejected_submission", turn.get("note_lookup", {}).get("rejection")),
                          ("repeated_calls", turn.get("note_lookup", {}).get("repeat"))) if row}
    for name, part in (("tools_selector", (turn.get("tool_lookup") or {}).get("rerank")),
                       ("notes_selector", (turn.get("note_lookup") or {}).get("rerank")),
                       ("memory_selector", (turn.get("memory_lookup") or {}).get("rerank")),
                       ("summaries", (turn.get("memory_lookup") or {}).get("summaries"))):
        if part and "elapsed_ms" in part:
            turn["retrieval_ms"][name] = dict(elapsed_ms=part["elapsed_ms"])
    if matches:
        turn["note_matches"] = matches
    suggested = [tool["name"] for tool in suggestions]
    if trace is not None:
        save_suggestions(ctx, rec, session, turn, trace, suggested)
    if receipts:
        controls["done"] = deepcopy(controls["done"])
        controls["done"]["params"].append(dict(name="append_full_output", type="string",
            enum=[r["invocation"] for r in receipts],
            desc=contract.section("descriptions")["append_full_output"]))
    eligible.update(controls)
    names.update(dict.fromkeys(suggested))
    links = note_tools(matches or (), catalog, controls)
    linked = {}
    top = [eligible[name] for name in names if name in eligible]
    page = frames.page_offer(ctx, frame, top, turn, catalog)
    if page:
        _, receipt = frames._last_reader(frame)
        for name in (receipt["name"], "next_page"):
            tool_source(sources, name, "cursor", receipt)
        controls["next_page"] = page
        top.append(page)
    if matches:
        note = window.compact_notes(matches, note_responses=note_responses)
    focus["receipt_notice"] = frames.receipt_notice(current, turn)
    original = {spec["name"]: spec for spec in top}
    facts, values = {}, {}
    if prior_turns:
        facts["prior_history"] = True
        values["prior_turns"] = len(prior_turns)
    if receipts:
        uncertain = [r["invocation"] for r in receipts if r.get("outcome_unknown")]
        fresh = [r["invocation"] for r in failed]
        publish_count = sum(bool(contract.publish_path(r)) for r in receipts)
        facts.update(publication=bool(publish_count), failure=bool(fresh), unconfirmed=bool(uncertain))
        values.update(receipt_count=len(receipts), failed_count=len(failed), unconfirmed_ids=", ".join(uncertain),
                      publish_count=publish_count, failed_ids=", ".join(fresh))
    facts.update(ticket_files=bool(turn.get("file_count")), file_error=bool(turn.get("file_error")),
                 empty_files=turn.get("file_count") == 0 and not turn.get("file_error"))
    values.update(file_count=turn.get("file_count", 0))
    retry = bool(frame.get("diagnostic", {}).get("schema_retry")) and bool(model_cfg.get("schema_retry"))
    schema_first = bool(model_cfg.get("schema_first", True))
    facts.update(
        scores=False, offline_commands=contract.offline_commands(),
        notes=bool(turn.get("note_matches")), note_error=bool(turn.get("note_error")),
        child=state["scope"] == "child", root=state["origin"] == "root",
        followup=state["scope"] == "followup", interrupt=state["scope"] == "interrupt",
        no_history=turn.get("memory_lookup", {}).get("state") == "no_history",
        step=state["scope"] == "step", restored=state["phase"] in ("resume", "retry"),
        reflection=state["scope"] == "reflection", required=bool(required),
        receipts=bool(receipts), no_calls=with_results and not receipts,
        lookup_only=bool(receipts) and all(r["name"] == "means" for r in receipts),
        rejected="diagnostic" in frame,
        native=not schema_first and not retry,
        schema_decision=schema_first and not retry)
    values.update(number=number, started_at=contract.iso(turn["started_at"]),
                  caller=caller, received=len(current.get("received", [])),
                  method=frame.get("step_method"),
                  position=int(frame["path"].rsplit("/", 1)[1]) + 1 if caller else 0)
    if not caller and rec["meta"].get("before_done"):
        prerequisites = rec["meta"]["before_done"]
        decisions = _completion.batch_decisions(prerequisites, current, number, rec.get("practices", ()))
        results = _completion.results(prerequisites, receipts, decisions, rec["meta"].get("request_number"))
        if results:
            facts["requirement_results"] = True
            values["requirement_results"] = results

    clipped = False

    def render(visible, overflow):
        nonlocal linked, clipped
        clipped = overflow
        offered = original.copy()
        visible_ids = {match["id"] for match in visible}
        linked = {}
        for name, methods in links.items():
            if method_ids := [key for key in methods if key in visible_ids]:
                linked[name] = method_ids
                offered.setdefault(name, eligible[name])
        if overflow and "archive" in eligible:
            offered.setdefault("archive", eligible["archive"])
        if focus.get("memories"):
            if dialogue.indexed(focus["memories"]):
                with_index(offered)
            reader = offered.get("archive") or eligible["archive"]
            indices = list(range(1, len(focus["memories"]) + 1))
            form = dict(contract.section("recall")["memory_index_form"], enum=dict(index=indices))
            offered["archive"] = dict(reader, forms=[*reader["forms"], form])
        bindings = window.note_bindings(visible)
        if bindings:
            offered.setdefault("checklist", catalog["checklist"])
        for terminal in excluded_terminals:
            offered.pop(terminal, None)
        deferred = {}
        for name, spec in offered.items():
            projected = _schema.disclose(spec, selections.get(name, ()))
            if projected is not spec:
                deferred[name] = [k for k in _schema.actions(spec) if k not in _schema.actions(projected)]
                offered[name] = projected
        turn["deferred_actions"] = deferred
        state["checklist_choices"] = bindings
        facts["notes"] = bool(bindings)
        if bindings or "checklist" in offered:
            spec = _schema.checklist_choices(offered["checklist"], bindings)
            scope = "private_library" if journal.is_private() else "shared_library"
            offered["checklist"] = dict(spec, desc=spec.get("desc", "") + " " + contract.text("recall", scope))
        top[:] = _schema.ordered(offered, direct, previous)
        flags, menu = recall.tool_facts(turn, top, suggested, trace, menu_catalog)
        note_indices = [choice["index"] for choice in bindings] if note_responses else []
        if note_responses:
            turn["note_response_indices"] = note_indices
            turn["note_questions"] = window.note_questions(visible)
        if retry or schema_first or note_indices:
            signatures = _schema.signatures(top)
            focus["response_format"] = _schema.correction(
                signatures, note_indices, note_questions=turn.get("note_questions"), allow_reply=not required)
            turn["decision_mode"] = "json_schema"
            if not retry:
                focus["schema_replay"] = True
            if note_indices:
                flags.update(note_responses=True, native=False, schema_decision=False, schema_retry=False)
                menu["note_response_keys"] = ", ".join(f'"{i}"' for i in note_indices)
                menu["note_choices"] = contract.note_choices()
            else:
                flags["schema_retry" if retry else "schema_decision"] = True
            flags["schema_signatures"] = True
            menu["forms"] = _schema.decision_forms(focus["response_format"]["json_schema"]["schema"],
                                                    contract.input_policy()["signature_help"])
        elif note_responses:
            focus.pop("response_format", None)
            focus.pop("schema_replay", None)
            turn.pop("decision_mode", None)
        if required:
            menu["required_forms"] = _schema.required_forms(required, offered)
            structured = bool(focus.get("response_format"))
            flags.update(native=False, schema_decision=False, schema_retry=False, note_responses=False,
                         pending_native=not structured, pending_calls=structured, pending_notes=bool(note_indices))
        disclosed = [name for name in requested if name in offered and name not in restored]
        facts["disclosed"] = bool(disclosed)
        values["disclosed"] = ", ".join(disclosed)
        sections = contract.assemble({**facts, **flags}, {**values, **menu})
        base = sections["base"]
        rules = base + "\n" + sections["rules"]
        state["fragments"] = sections["fragments"]
        if prompt:
            rules += "\n" + contract.text("recall", "prompt_variant", text=prompt)
        focus["state"] = "\n" + sections["state"]
        focus["decision"] = "\n" + sections["guidance"] if sections["guidance"] else ""
        focus["prefix_ends"] = [len(base), len(rules)]
        return rules + "\n" + sections["tools"]

    if extra_note:
        note = "\n".join(part for part in (note, contract.text("recall", "note_variant", text=extra_note)) if part)
    focus["origin"] = contract.text("user", state["origin"])
    if "diagnostic" in frame:
        diagnostic = frame["diagnostic"]
        if diagnostic.get("repeated_suffix"):
            turn["retry_after_repetition"] = diagnostic["repeated_suffix"]
        elif diagnostic.get("truncated") or contract.text("diagnostics", "length") in diagnostic.get("text", ""):
            focus["retry_output"] = diagnostic.get("output_tokens", 0)
    await window.fit(ctx, session, focus, turn, "", top, note, render=render,
                     note_responses=note_responses)
    # The last render alone determines which Note and Memory bindings survived fitting.
    for name in direct:
        tool_source(sources, name, "direct")
    for name, invocation in registered.items():
        tool_source(sources, name, "registered", invocation=invocation, number=registrations[name].get("number"))
    previous_round = frame.get("diagnostic", {}).get("number") or turn.get("previous_in_frame")
    for name in restored:
        tool_source(sources, name, "correction", number=previous_round)
    for name in requested:
        tool_source(sources, name, "requested", number=previous_round)
    for choice in frame.get("action_requests", ()):
        name, action = choice["name"], choice["action"]
        recorded = sources.get(name, ())
        if not any(row.get("action") == action or row.get("operation") == name + "." + action for row in recorded):
            tool_source(sources, name, "requested_action", number=previous_round, action=action)
    for name, at in frame["available"].items():
        if name not in sources:
            tool_source(sources, name, "frame", number=at)
    lookup = turn.get("tool_lookup", {})
    positions = {name: i for i, name in enumerate(lookup.get("shortlist", ()), 1)}
    for name in suggested:
        tool_source(sources, name, "selected", search=lookup.get("search"), candidate=positions.get(name))
    for binding in state["checklist_choices"]:
        tool_source(sources, "checklist", "checklist_index", index=binding["index"])
        for name, methods in linked.items():
            if binding["id"] in methods:
                tool_source(sources, name, "note", index=binding["index"])
    if clipped:
        tool_source(sources, "archive", "window")
    if focus.get("memories"):
        tool_source(sources, "archive", "memory_index")
        if dialogue.indexed(focus["memories"]):
            tool_source(sources, "session_recall", "conversation_index")
    origin = tool_origins(ctx, top, sources)
    turn.update(request=number, offered=list(origin), tool_sources=origin, operation_names=list(origin),
                deferred_tools=[name for name in eligible if name not in origin])
    turn["command_revisions"] = {op["name"]: op["binding"]["revision"] for op in top
                                 if op.get("module") == "project_command"}
    turn["mcp_revisions"] = {op["name"]: op["mcp"]["revision"] for op in top if op.get("mcp")}
    request = dict(focus["request"])
    if turn["window"].get("output_tokens"):
        request["output_tokens"] = turn["window"]["output_tokens"]
    state.update(channel="json_schema" if "response_format" in request else "native",
                 prompt_override=bool(prompt), note_override=bool(extra_note and extra_note in turn.get("inserted_note", "")))
    turn["input_map"] = dict(first=number, parts=focus["mapped_parts"], short_input=bool(focus.get("short_input")),
                             **focus.get("message_map", {}), **focus["system_map"], state=state)
    _inputs.check_request(turn, request)
    frame["schema_order"] = list(origin)
    recall.record(ctx, turn, request)
    rec["sources"][f"input/{number}"] = window.archive(ctx, text)
    frames.transition(frame, "request", practice=number)
    return request


def remaining(rec):
    completed = rec["meta"].get("successful", [])
    return [op for op in frames.requirements(rec["meta"]) if op not in completed]


def request_action(frame, name, action):
    choices = frame.setdefault("action_requests", [])
    key = dict(name=name, action=action)
    if key not in choices:
        choices.append(key)


async def search(ctx, frame, session, args, invocation):
    if set(args) != {"query", "collection"} or not isinstance(args.get("query"), str):
        raise graph.Gap(contract.text("search", "request"))
    target = args["query"].strip()
    collection = args["collection"]
    _, choices = _schema.operation_choices("means", session["controls"]["means"])
    if not target or collection not in choices:
        raise graph.Gap(contract.text("search", "query"))
    catalog = session["catalog"]
    lookup = labels.eligible(session) if collection != "checklists" else catalog
    if collection == "tools" and target not in lookup:
        identifiers = re.findall(r"(?<![\w.-])([\w-]+)\.([\w-]+)(?![\w-]|\.[\w-])", target)
        selected = []
        for name, action in dict.fromkeys(identifiers):
            if name not in lookup or not (variants := _schema.actions(lookup[name])):
                continue
            if action not in variants:
                raise graph.Gap(contract.text("disclosure", "missing", name=name, action=action, actions=", ".join(variants)))
            selected.append(dict(name=name, action=action))
        if selected:
            session["disclosed_actions"] = selected
            session["offered_by_lookup"] = list(dict.fromkeys(row["name"] for row in selected))
            for name in session["offered_by_lookup"]:
                frame["available"].setdefault(name, session["practice_id"])
            return "\n".join(contract.text("disclosure", "selected", **row) for row in selected)
    if collection == "manual":
        parts = target.split(maxsplit=1)
        if len(parts) == 1 and target not in lookup:
            name, dot, action = target.rpartition(".")
            if dot and name in lookup and _schema.actions(lookup[name]):
                parts = [name, action]
        spec = lookup.get(parts[0])
        if not spec:
            active = labels.active(ctx, lookup.values(), labels.read(ctx))
            hits = labels.ranked(target, active)
            if hits:
                names = ", ".join(hit["id"] for hit in hits)
                raise graph.Gap(contract.text("search", "label", names=names))
            raise graph.Gap(contract.text("search", "unknown", target=target))
        action = parts[1] if len(parts) == 2 else None
        text = recall.manual(spec, action)
        if action in _schema.actions(spec):
            session["disclosed_actions"] = [dict(name=parts[0], action=action)]
            session["offered_by_lookup"] = [parts[0]]
            text += "\n" + contract.text("disclosure", "selected", name=parts[0], action=action)
        return text
    if collection == "tools" and target == "*":
        return recall.catalog_summary(ctx, session)
    trace = {}
    matches = await recall.candidates(ctx, list(lookup.values()), target, trace, collection)
    number = session["practice_id"]
    names = [t["name"] for t in matches]
    trace["retrieval"]["offered"] = list(names)
    info = labels.record_search(ctx, session, trace["retrieval"], session["search_id"], invocation)
    if "context" in catalog and "context" not in names:
        names.append("context")
    frame["available"].update({name: number for name in names if name in lookup})
    session["offered_by_lookup"] = names
    if collection == "tools" and matches:
        return recall.tool_matches(ctx, target, [_schema.disclose(op) for op in matches], info)
    return dict(query=target, executed=False, available=names, **info)


async def invoke(ctx, rec, frame, session, item, invocation):
    name, args = item["name"], deepcopy(item["arguments"])
    if name == "means":
        return await search(ctx, frame, session, args, invocation)
    if name == "publish" and name in session["controls"]:
        source = "lines" if "lines" in args else "text" if "text" in args else "workspace"
        if "lines" in args:
            args["text"] = "\n".join(args.pop("lines"))
        saved = await contract.run("todo-publish", dict(project=rec["project"], ticket=rec["ticket"], **args))
        write = next((result for effect, result in zip(saved.get("effects", ()), saved.get("applied", ()))
                      if effect.get("kind") == "update" and effect.get("module") == "agent/artifacts"
                      and effect.get("module_path") == saved.get("path") and result.get("ok") is True
                      and result.get("written") is True and not result.get("skipped")), None)
        if not saved.get("path") or saved.get("ok") is not True or not write:
            session["execution_record"] = saved
            failure = recall.public_result(item, saved, publish_failed=True)
            failure["source"] = source
            return failure
        if write.get("revision"):
            session.setdefault("attachments", {})[invocation] = dict(
                path=args["path"], revision=write["revision"], size=saved["size"], source=source)
        result = dict(ok=True, source=source, file=args["path"], size=saved["size"],
                      location=contract.text("decision_text", "location"), workspace_written=False)
        if "text" in args:
            result.update(line_breaks=args["text"].count("\n"), literal_backslash_n=args["text"].count("\\n"))
        return result
    if name == "session_recall":
        if "indexed" in args:
            owner = practice_by_id(rec, session["practice_id"])
            return dialogue.read_index(rec, owner.get("memory_lookup", {}).get("shown", ()), args)
        return await recall.conversation(ctx, rec, args, session=session)
    if name == "archive":
        return await recall.archive_page(ctx, rec, args, session, assignment=frame["input"])
    if name == "memory":
        return await recall.lookup(ctx, rec, args, session, invocation)
    if name not in session["catalog"]:
        raise graph.Gap(contract.text("invoke", "unavailable", item_name=name))
    if name not in session.get("offered", frame["available"]):
        raise graph.Gap(contract.text("invoke", "outside", item_name=name))
    if rec.get("ticket_unavailable") and name in session["tool_bindings"]:
        raise graph.Gap(contract.text("invoke", "missing_ticket", item_name=name))
    if name == "ticket_read_doc" and args.get("action") == "read" and "limit" not in args:
        capacity = window.model_config(ctx, session).get("context_length")
        if capacity:
            params = session["catalog"][name]["params"]
            minimum = next(p["minimum"] for p in params if p["name"] == "limit")
            args["limit"] = max(minimum, (capacity - contract.output_reserve(capacity)) // policy.context.reader_divisor)
    value = await contract.run("todo-operation", dict(name=name, args=args, session=session))
    if name == "ticket_read_doc" and isinstance(value, dict):
        if value.get("ok") is False:
            session["execution_record"] = value
        return recall.public_result(item, value)
    return value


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
        if length >= policy.context.repetition_count * period and length % period == 0:
            found = (period, length // period)
    return found


def correction_slots(rec, number):
    """Only the rejected requests' fitted menus can bind their visible positions."""
    bindings, reserved = [], set()
    while number:
        prior = recall.decision_record(rec, number)
        bindings.extend(prior.get("input_map", {}).get("state", {}).get("checklist_choices", ()))
        reserved.update(formatting.rejected_note_indices(prior))
        previous = prior.get("previous_in_frame")
        if prior.get("input_kind") != "retry" or not previous or previous >= number:
            break
        number = previous
    return dict(bindings=bindings, reserved=reserved)


def rejection(turn, reason):
    number = turn["practice_id"]
    tokens = (turn.get("usage") or {}).get("completion_tokens") or 0
    truncated = reason == contract.text("diagnostics", "length")
    if truncated:
        last = (turn.get("messages") or [{}])[-1]
        repeated = repeated_tail(last.get("content") or "")
        if repeated:
            size, copies = repeated
            turn["repeated_suffix"] = dict(characters=size, copies=copies)
            reason += contract.text("rejection", "truncated", copies=copies, size=size)
    diagnostic = dict(number=number, text=contract.text("decision_text", "practice", number=number, reason=reason), output_tokens=tokens,
                      truncated=truncated)
    requested = dict.fromkeys(turn.get("requested_tools", ()))
    for item in turn.get("tool_calls") or ():
        fn = item.get("function") if isinstance(item, dict) else None
        name = fn.get("name") if isinstance(fn, dict) else None
        if isinstance(name, str) and name and name not in turn.get("offered", ()):
            requested[name] = None
    if requested:
        diagnostic["requested_tools"] = list(requested)
    if turn.get("decision_mode") == "json_schema" or turn.get("format_error"):
        diagnostic["submitted"] = turn["messages"][-1].get("content") or ""
    if turn.get("format_error") or turn.get("provider_error") == "ollama_tool_parse":
        diagnostic["schema_retry"] = True
    if turn.get("provider_error") == "ollama_tool_parse":
        diagnostic["text"] = contract.text("rejection", "parse_failure")
        diagnostic["provider_input"] = reason
    elif turn.get("tool_calls"):
        submitted = []
        for call_item in turn["tool_calls"]:
            fn = call_item.get("function") if isinstance(call_item, dict) else None
            submitted.append({k: fn[k] for k in ("name", "arguments") if k in fn}
                             if isinstance(fn, dict) else None)
        diagnostic["submitted"] = contract.codec().dumps(submitted, ensure_ascii=False, separators=(",", ":"))
    if truncated and turn.get("repeated_suffix"):
        diagnostic["repeated_suffix"] = turn["repeated_suffix"]
    return diagnostic


def decision_payload(turn):
    message = turn["messages"][-1]
    return (message.get("finish"), message.get("content"),
            [item.get("function", item) if isinstance(item, dict) else item
             for item in message.get("tool_calls") or []])


def bind_checklist(item, turn):
    args = item["arguments"]
    if item["name"] != "checklist" or "index" not in args:
        return item
    choices = turn.get("input_map", {}).get("state", {}).get("checklist_choices", [])
    index = args["index"]
    selected = [b for b in choices if b["index"] == index]
    if (type(index) is not int or len(selected) != 1 or args.get("action") not in ("open", "run")
            or args.keys() & {"checklist_id", "path", "revision"}):
        raise graph.Gap(contract.text("recall", "invalid_index"))
    bound = dict(args, checklist_id=selected[0]["id"], revision=selected[0]["revision"])
    del bound["index"]
    return dict(item, arguments=bound)


def native_validation(ctx, frame, turn, tools, calls, session):
    if not session or turn.get("decision_mode") == "json_schema":
        return tools
    eligible = labels.eligible(session)
    seen = frame.setdefault("disclosed_contracts", {})
    variable = contract.input_policy()["variable_schemas"]
    visible = {row["function"]["name"] for row in tools}
    for name in visible:
        if name in eligible and name not in variable and name not in turn.get("deferred_actions", {}):
            seen[name] = labels.signature(ctx, eligible[name])
    reused = {}
    for call in calls:
        fn = call.get("function") if isinstance(call, dict) else None
        name = fn.get("name") if isinstance(fn, dict) else None
        if not isinstance(name, str) or name in visible or name not in eligible or name not in seen:
            continue
        spec = eligible[name]
        if name in variable or seen[name] != labels.signature(ctx, spec):
            continue
        reused[name] = spec
        if spec.get("mcp"):
            turn.setdefault("mcp_revisions", {})[name] = spec["mcp"]["revision"]
        if spec.get("module") == "project_command":
            turn.setdefault("command_revisions", {})[name] = spec["binding"]["revision"]
    if not reused:
        return tools
    turn["reused_contracts"] = list(reused)
    return [*tools, *_schema.native_signatures(reused.values())]


def interpret(ctx, rec, turn, result, request, session=None):
    number = turn["practice_id"]
    frame = rec["stack"][-1]
    if rec.get("in_flight", {}).get("practice_id") != number or not frames.pending_request(frame, number):
        raise graph.Gap(contract.text("interpret", "mismatch"))
    turn["responded_at"] = contract.timestamp()
    if result.get("wire"):
        if result["wire"].get("inference"):
            turn["inference"] = result["wire"]["inference"]
        turn["wire_path"] = f"wire/{rec['id']}/practice-{number}.jsonl"
        journal.archive(archive_turn, ctx, turn["wire_path"], deepcopy(result["wire"]))
    calls = result.get("tool_calls") or []
    turn.update(usage=result.get("usage"), tool_calls=calls,
                messages=[dict(role="assistant", content=result.get("content"), tool_calls=calls,
                               finish=result.get("finish"))])
    invalid_text = None
    try:
        formatting.require_utf8(turn["messages"], "response")
    except graph.Gap as exc:
        invalid_text = str(exc)
        submitted = contract.codec().dumps(turn["messages"], ensure_ascii=True)
        turn.update(format_error=True, tool_calls=[],
                    messages=[dict(role="assistant", content=submitted, tool_calls=[], finish=result.get("finish"))])
    if result.get("ok") is False:
        turn["provider_error"] = result.get("code")
        if turn["provider_error"] != "ollama_tool_parse":
            raise graph.Gap(result.get("error") or contract.text("interpret", "incomplete"))
    elif result.get("finish") not in ("tool_calls", "stop", "length", "intercepted"):
        raise graph.Gap(contract.text("interpret", "invalid"))
    try:
        if invalid_text:
            raise graph.Gap(invalid_text)
        if turn.get("provider_error") == "ollama_tool_parse":
            raise graph.Gap(result.get("error") or contract.text("rejection", "parse_failure"))
        if result.get("finish") == "intercepted":
            raise graph.Gap(result["interruption"])
        if result.get("finish") == "length":
            raise graph.Gap(contract.text("diagnostics", "length"))
        validation = request
        if "tools" in request:
            validation = dict(request, tools=native_validation(ctx, frame, turn, request["tools"], calls, session))
        items, text = formatting.decision(result, validation, turn)
        calls = turn["tool_calls"]
        if items:
            for item in items:
                bind_checklist(item, turn)
            items = [recall.bind_memory(ctx, turn, item, session) for item in items]
            if turn.get("page_from"):
                items = frames.bind_page(items, turn, frame, _schema.request_tools(request))
            if len(calls) == len(items):
                for index, item in enumerate(items):
                    if item["name"] not in ("todo", "done"):
                        item["submission_index"] = index
            done, children, groups = frames.schedule(items)
        else:
            done = dict(input=text)
        if done and "append_full_output" in done:
            exact = frames.copy_receipt(ctx, frame, done["append_full_output"])
            turn["copied_receipt"] = done["append_full_output"]
            done = dict(done, authored_chars=len(done["input"]), input=done["input"] + "\n" + exact)
        if done and len(rec["stack"]) == 1:
            frames.check_completion(remaining(rec))
    except graph.Gap as exc:
        for choice in turn.get("requested_actions", ()):
            if not session or choice["action"] in _schema.actions(session["catalog"].get(choice["name"], {})):
                request_action(frame, **choice)
        previous = frame.get("diagnostic", {}).get("number")
        if previous and rec.get("practices"):
            prior = practice_by_id(rec, previous)
            if prior.get("error") == str(exc) and prior.get("messages") and decision_payload(prior) == decision_payload(turn):
                turn["repeated_rejection"] = previous
                raise graph.Gap(contract.text("invoke", "repeated_invalid", reason=str(exc))) from exc
        frames.transition(frame, "reject", practice=number)
        frame["diagnostic"] = rejection(turn, str(exc))
        turn.update(operation="rejected", status="rejected", error=str(exc))
    else:
        frame.pop("diagnostic", None)
        frame.pop("action_requests", None)
        frame["available"] = {}
        if items and not done:
            frame.setdefault("submissions", []).append(dict(
                number=number, ids=[str(call.get("id") or "") for call in calls],
                content=(result.get("content") or "") if result.get("tool_calls") else "",
                assignments=[op["arguments"] for op in items if op["name"] == "todo"]))
        if done:
            turn.update(tool="done" if calls else "", operation="done" if calls else "text")
            frames.transition(frame, "done", practice=number)
            finish(ctx, rec, frame, turn, done)
        elif children:
            frames.transition(frame, "accept", practice=number, count=len(children))
            frame.update(owner=number, batch=children, returns=[], local_groups=[dict(calls=calls) for calls in groups])
            turn.update(tool="todo", operation="todo", dispatch=dict(slots=len(children)), status="waiting")
        else:
            local = groups[0]
            frames.transition(frame, "here", practice=number, count=len(local))
            frame["local_owner"] = number
            frame["tools"].extend(local)
            action = local[0]["name"] if len(local) == 1 else "batch"
            turn.update(tool=action, operation=action, status="waiting")
    frames.take_events(frame, turn)
    meta = rec.get("meta", {})
    if meta.get("before_done"):
        operations = _completion.decision_operations(turn, meta.get("request_number"),
                                                     lambda owner: recall.decision_record(rec, owner))
        _completion.apply(meta, operations)
    frame["previous"] = number


def delivery_record(ctx, rec, frame, number, invocation, output):
    evidence = frames.evidence(frame)
    published = {path: r.get("attachment") for r in evidence if (path := contract.publish_path(r))}
    attachments = [item for item in published.values() if item]
    message = dict(role="assistant", kind="delivery", at=call(ctx, "clock.now")["ts"],
                   content=output, practice=number, invocation=invocation, files=list(published),
                   operations=[dict(id=r["invocation"], name=r.get("operation", r["name"]),
                                    collected_after=r.get("collected_after"),
                                    **contract.evidence_fields(r)) for r in evidence])
    if attachments:
        message["attachments"] = attachments
    workspace = {}
    try:
        workspace = ctx.api.call("projects.workspace", dict(id=rec["project"], ticket=rec["ticket"],
                                                            snapshot=True), caller=None) or {}
    except (OSError, ctx.ApiError):
        logging.getLogger(__name__).exception("Workspace snapshot unavailable for %s", rec.get("ticket"))
    message["workspace"] = workspace.get("snapshot") or dict(scope="unknown", state="unavailable", files=[])
    return message


def finish(ctx, rec, frame, turn, args):
    number = turn["practice_id"]
    invocation = frames.return_invocation(number, frame["path"])
    output = args["input"]
    deliver = len(rec["stack"]) == 1 or args.get("deliver", False)
    if deliver:
        message = delivery_record(ctx, rec, frame, number, invocation, output)
    if len(rec["stack"]) > 1:
        parent = rec["stack"][-2]
        frame["delivered"] = deliver
        turn["return_to"] = frames.collect(ctx, parent, frame["destination"], number, window.archive(ctx, output), frame,
                                           authored_chars=args.get("authored_chars"))
    if deliver:
        turn["delivery"] = dict(operation="done", via=turn["operation"], invocation=invocation)
        rec["messages"].append(message)
        if len(rec["stack"]) == 1:
            rec["summary"] = output
    frames.transition(frame, "return", practice=number, invocation=invocation, deliver=deliver)
    turn.update(status="done", executed=["done"] if turn.get("tool") == "done" else [])
    rec["stack"].pop()


def close_journal(rec, turn, closed):
    turn["status"] = "done"
    turn["closure"] = dict(ticket=closed["id"], verdict=closed.get("verdict"), at=closed.get("closed"))
    for practice in rec["practices"]:
        if practice.get("status") == "waiting":
            practice_by_id(rec, practice["practice_id"]).update(status="interrupted", error=contract.text("journal_errors", "closed"))
    rec.pop("next_input", None)
    rec.pop("focus", None)
    rec["stack"] = []
    rec["status"] = "idle"
    meta = rec["meta"]
    meta.pop("blocked", None)
    meta.pop("recovery", None)
    meta.update(role_state="completed", ticket_closed=True)


def redirect(rec):
    queue = journal.pending(rec)
    for index, message in enumerate(queue):
        if not journal.interrupt_allowed(rec, message):
            continue
        meta = rec["meta"]
        for frame in rec.get("stack", ()):
            owner = frame.get("local_owner") or frame.get("owner")
            if owner:
                turn = practice_by_id(rec, owner)
                if turn.get("status") == "waiting":
                    turn.update(status="interrupted", error=contract.text("journal_errors", "stop"))
        rec["stack"] = []
        for key in ("pending_tool", "next_input"):
            rec.pop(key, None)
        meta.pop("recovery", None)
        meta.pop("blocked", None)
        for skipped in queue[:index]:
            skipped["superseded"] = True
        if not any(m.get("interrupt") for m in queue[index + 1:]):
            meta.pop("interrupting", None)
        meta["human_count"] = meta.get("human_count", 0) + index
        start(rec)
        return True
    return False


def start(rec):
    meta = rec["meta"]
    entry = "followup" if meta.get("request_number") or meta.get("human_count") else "initial"
    if "next_input" in rec:
        initial = rec["next_input"]
        kind = initial.get("kind") if isinstance(initial, dict) else None
        if kind != "user":
            raise graph.Gap(contract.text("journal_errors", "input_kind", kind=kind))
        if not isinstance(initial.get("text"), str):
            raise graph.Gap(contract.text("journal_errors", "input_text"))
        text = rec.pop("next_input")["text"]
    else:
        message = journal.pending(rec)[0]
        if message.get("interrupt"):
            entry = "interrupt"
        text = message["content"]
        if "llm_profile" in message:
            meta["llm_profile"] = message["llm_profile"]
        message["root_round"] = meta["practice_seq"] + 1
        meta["human_count"] = meta.get("human_count", 0) + 1
    _completion.reset(meta)
    meta["request_number"] = meta["practice_seq"] + 1
    rec["stack"] = [frames.create(dict(input=text, tools=[]))]
    rec["stack"][0]["entry"] = entry


def collect_checklist(ctx, rec, frame, on_receipt):
    parent = rec["stack"][-2]
    run = frame["checklist_run"]
    invocation = frame["destination"]
    if (rec.get("pending_tool") or frames.dispatched_operation(parent, invocation)
            != contract.completion_policy()["collection"]):
        raise graph.Gap(contract.text("execute_slot", "mismatch"))
    text = frames.checklist_output(ctx, frame)
    catalog = {"checklist": dict(returns=dict(run=run["guidance"]))}
    if run["context_reader"]:
        catalog["context"] = {}
    receive_slot(ctx, rec, parent, dict(catalog=catalog, controls={}), invocation,
                 dict(ok=True, text=text), run["started"], collection=frame, on_receipt=on_receipt)
    parent["available"].update(frame["available"])
    frames.complete(frame)
    rec["stack"].pop()


def advance(rec, frame, ctx, *, on_receipt=None):
    """Apply one deterministic stack transition shared by live and forked decisions."""
    meta = rec["meta"]
    state = frame["state"]
    if state == "slots":
        if len(frame["results"]) == len(frame["tools"]):
            local = frame.pop("local_owner", None)
            if local is not None and "local_groups" in frame:
                frames.transition(frame, "continue_batch", practice=local)
            else:
                if local is not None:
                    practice_by_id(rec, local)["status"] = "done"
                frames.transition(frame, "assembled")
        else:
            return False
    elif state == "children":
        position = len(frame["returns"])
        groups = frame.get("local_groups")
        if groups and groups[position]["calls"]:
            calls, groups[position]["calls"] = groups[position]["calls"], []
            frames.transition(frame, "run_local", practice=frame["owner"], count=len(calls))
            frame["local_owner"] = frame["owner"]
            frame["tools"].extend(calls)
        elif position < len(frame["batch"]):
            rec["stack"].append(frames.child(frame))
        elif "checklist_run" in frame:
            collect_checklist(ctx, rec, frame, on_receipt)
        else:
            owner = practice_by_id(rec, frame["owner"])
            owner["dispatch"]["returns"] = frame["returns"]
            frame.pop("local_groups", None)
            frames.complete(frame)
            owner["dispatch"]["returned"] = meta["practice_seq"] + 1
            owner["status"] = "done"
    else:
        return False
    return True


def next_action(ctx, rec, *, on_receipt=None):
    """Run all internal transitions up to the next external effect or root return."""
    while rec.get("stack"):
        frame = rec["stack"][-1]
        if advance(rec, frame, ctx, on_receipt=on_receipt):
            continue
        state = frame["state"]
        if state not in ("slots", "preparing") or rec.get("pending_tool") or rec.get("in_flight"):
            raise graph.Gap(contract.text("drive", "state", state=state))
        return state
    return "returned"


def new_turn(rec, frame):
    meta = rec["meta"]
    number = meta["practice_seq"] + 1
    kind = "child" if frame["path"] else "user"
    if frame.get("previous"):
        kind = "retry" if "diagnostic" in frame else "resume"
    elif frame.get("reflection"):
        kind = "reflection"
    if not frame.get("todo_id"):
        frame["todo_id"] = f"todo-{number}"
        frame["todo_role"] = "root"
        frame["todo_parent"] = None
        frame["todo_index"] = 1
    if frame.get("todo_role") == "root" and not frame.get("todo_goal"):
        # A root Todo is the user message that opened it: message.root_round == number for follow-ups.
        frame["todo_goal"] = frame.get("input") or ""
    turn = dict(id=f"practice/{number}", practice_id=number, status="doing", attempt=number,
                tool="", tool_calls=[], messages=[], usage=None, input_kind=kind,
                todo=dict(id=frame["todo_id"], parent=frame.get("todo_parent"),
                          role=frame.get("todo_role", "child" if frame["path"] else "root"),
                          goal=frame.get("todo_goal"), index=frame.get("todo_index", 1)))
    if frame["caller"]:
        turn["caller"] = frame["caller"]
    turn["dependencies"] = frames.dependencies(frame)
    if frame.get("previous"):
        turn["previous_in_frame"] = frame["previous"]
    return turn


async def dispatch_slot(ctx, rec, frame, policy):
    """Resolve the operation once, including a delayed slot restored after its child."""
    if rec.get("pending_tool"):
        raise graph.Gap(contract.text("dispatch", "occupied"))
    session = await environment(ctx, rec, policy, frames.tool_owner(frame))
    _, _, invocation = frames.dispatch(frame, {**session["catalog"], **session["controls"]})
    rec["pending_tool"] = invocation
    return invocation, session


def slot_owner(rec, frame, invocation):
    owner = practice_by_id(rec, frames.tool_owner(frame))
    if invocation in owner.get("observations", {}):
        raise graph.Gap(contract.text("receive", "duplicate", invocation=invocation))
    return owner


async def execute_slot(ctx, rec, frame, session, invocation, ticket_path, started=None, *, on_receipt=None):
    began = contract.now()
    if rec.get("pending_tool") != invocation:
        raise graph.Gap(contract.text("execute_slot", "mismatch"))
    operation = frames.dispatched_operation(frame, invocation)
    number = frames.tool_owner(frame)
    item = frame["tools"][len(frame["results"])]
    name = item["name"]
    owner = slot_owner(rec, frame, invocation)
    collection = operation == contract.completion_policy()["collection"]
    if dialogue.indexed(owner.get("memory_lookup", {}).get("shown", ())):
        with_index(session["controls"])
    if started is not None:
        session["cancel"] = dict(id=rec["id"], since=started)
    session["invocation_id"] = invocation
    session["search_id"] = search_number(rec, number)
    session["offered"] = [*owner.get("offered", []), *owner.get("reused_contracts", [])]
    if name == "checklist":
        choices = owner.get("input_map", {}).get("state", {}).get("checklist_choices", ())
        session["checklist_indices"] = [choice["index"] for choice in choices]
    current = session["catalog"].get(name) or {}
    journal.require_owner()
    try:
        expected = owner.get("mcp_revisions", {}).get(name)
        if expected or current.get("mcp"):
            if journal.is_private() or not expected or expected != current.get("mcp", {}).get("revision"):
                raise graph.Gap(contract.text("invoke", "stale_mcp", item_name=name))
        revision = owner.get("command_revisions", {}).get(name)
        if revision is not None or current.get("module") == "project_command":
            if not revision or current.get("module") != "project_command" or current["binding"]["revision"] != revision:
                raise graph.Gap(contract.text("invoke", "stale_command", item_name=name))
        if name == "ticket_close":
            frames.check_completion(remaining(rec))
        with journal.record_recall(owner):
            value = await invoke(ctx, rec, frame, session, bind_checklist(item, owner), invocation)
        if collection and value.get("ok"):
            batch = frames.checklist_batch(frame, item, value, session, began)
            rec["stack"].append(batch)
            rec.pop("pending_tool")
            return None
    except Exception as exc:
        error = str(exc) or type(exc).__name__
        if collection:
            error = contract.text("checklist_run", "invalid", reason=error)
        value = dict(ok=False, error=error)
    closed = receive_slot(ctx, rec, frame, session, invocation, value, began, ticket_path, on_receipt=on_receipt)
    if closed:
        owner["closure_transitions"] = frame["events"]
        close_journal(rec, owner, closed)
    return closed


def receive_slot(ctx, rec, frame, session, invocation, value, began, ticket_path=None, *,
                 collection=None, on_receipt=None):
    number = frames.tool_owner(frame)
    owner = slot_owner(rec, frame, invocation)
    item = frame["tools"][len(frame["results"])]
    name = item["name"]
    current = session["catalog"].get(name) or {}
    raw = session.pop("execution_record", None)
    if raw is None and isinstance(value, contract.Applied):
        raw = value
        value = recall.public_result(item, value)
    if raw is not None:
        owner.setdefault("execution_records", {})[invocation] = window.archive(ctx, encode(ctx, raw))
    ok = not isinstance(value, dict) or value.get("ok") is not False
    spec = session["controls"].get(name) or session["catalog"].get(name)
    text = recall.observation(ctx, item, value, ok)
    closed = None
    if name == "ticket_close" and ticket_path is not None:
        row = read(ctx, "agent/tickets", ticket_path)
        if row.get("id") == rec["ticket"] and row.get("status") == "closed":
            closed = row
    frames.receive(ctx, frame, invocation, name, text, number, ok, closed=bool(closed),
                   outcome_unknown=raw is not None and value.get("outcome_unknown") is True,
                   sources=rec["sources"] if "context" in session["catalog"] else None)
    receipt = frame["results"][-1]
    receipt["collected_after"] = rec["meta"]["practice_seq"]
    if collection is not None:
        receipt["step_returns"] = collection["returns"]
        receipt["step_invocations"] = [event["invocation"] for event in collection["events"]
                                       if event["event"] == "dispatch"]
    if "submission_index" in item:
        receipt["submission_index"] = item["submission_index"]
    frames.receipt_state(ctx, frame, spec, value)
    if receipt.get("cursor") and name in session["catalog"]:
        frame["available"].setdefault(name, number)
    if contract.outcome(receipt) is True and name == "publish" and name in session["controls"]:
        receipt.update(contract.publication(dict(receipt, file=value["file"]), value))
        if attachment := session.get("attachments", {}).pop(invocation, None):
            receipt["attachment"] = attachment
    if session.get("offered_by_lookup"):
        receipt["offered"] = session["offered_by_lookup"]
    if ok and session.get("disclosed_actions"):
        receipt["disclosed_actions"] = session.pop("disclosed_actions")
    if ok and name == "project_tool" and isinstance(value, dict) and value.get("definition"):
        definition = value["definition"]
        receipt["command_ref"] = dict(name=definition["name"], revision=definition["revision"])
    elif current.get("module") == "project_command":
        revision = owner.get("command_revisions", {}).get(name)
        if revision and revision == current["binding"]["revision"]:
            receipt["command_ref"] = dict(name=name, revision=revision)
    if current.get("process"):
        receipt["process"] = True
        if isinstance(value, dict) and type(value.get("code")) in (str, int):
            receipt["process_code"] = value["code"]
        if isinstance(value, dict) and value.get("dropped_chars"):
            receipt["dropped_chars"] = value["dropped_chars"]
    detail = (recall.result_guidance(spec, receipt["operation"], value) if ok
              else recall.failure_details(ctx, item, spec, value))
    if receipt.get("workspace_files") and "publish" in session["controls"]:
        detail = contract.text("project_command", "workspace_files")
    receipt["detail"] = detail or ""
    if detail:
        receipt["header"] += "\n" + detail
    if "search_id" in session and f"search/{session['search_id']}" in rec["sources"]:
        receipt["search"] = rec["meta"]["search_seq"] = session["search_id"]
    receipt["elapsed_ms"] = max(0, round(1000 * (contract.now() - began)))
    times = owner.setdefault("timings_ms", {})
    times["tools"] = times.get("tools", 0) + receipt["elapsed_ms"]
    owner.setdefault("executed", []).append(name)
    owner.setdefault("observations", {})[invocation] = receipt
    rec["sources"]["result/" + invocation] = receipt["ref"]
    _completion.record_receipt(rec["meta"], receipt, value)
    rec.pop("pending_tool", None)
    if on_receipt:
        on_receipt(frame, item)
    return closed


def resume_truncated(rec):
    meta = rec["meta"]
    released = journal.resume_requested(rec)
    meta.pop("resume_request", None)
    if not meta.get("recovery") or rec.get("pending_tool") or rec.get("in_flight") or not rec.get("stack"):
        return
    frame = rec["stack"][-1]
    events = frame["events"]
    if (frame["state"] == "blocked" and events
            and frames.recorded(events[-1], "preparing", "block", "blocked", invocation=None)
            and released):
        frames.transition(frame, "retry_prepare")
        meta.pop("recovery")
        return True
    if not rec.get("practices"):
        return
    turn = rec["practices"][-1]
    number = turn["practice_id"]
    if (frame["state"] != "blocked" or len(events) < 2
            or not frames.recorded(events[-1], "waiting_model", "block", "blocked", invocation=None)
            or not frames.recorded(events[-2], "preparing", "request", "waiting_model", practice=number)
            or turn.get("status") != "failed" or turn.get("error") != meta["recovery"]
            or not unanswered(turn)):
        return
    last = (turn.get("messages") or [{}])[-1]
    if last.get("finish") == "length" and not turn.get("repeated_rejection"):
        frames.transition(frame, "retry_length", practice=number)
        frame.update(previous=number, diagnostic=rejection(turn, contract.text("diagnostics", "length")))
    elif released and meta["practice_seq"] == number:
        journal.restore_preparation(rec, frame, turn)
        frames.transition(frame, "retry_request", practice=number)
        if turn.get("provider_error") in ("ollama_stream_error", "ollama_tool_parse"):
            frame.update(previous=number, diagnostic=dict(number=number,
                         text=contract.text("rejection", "provider_interruption"), provider_input=turn["error"]))
    else:
        return
    meta.pop("recovery")
    return True


def unanswered(turn):
    return not any(turn.get(key) for key in ("executed", "delivery", "dispatch", "observations", "return_to"))


async def run_serial(ctx, payload, before, policy):
    started = call(ctx, "clock.now")["ts"]
    with recall.run_queries(lambda: ctx.runtime.cancelled(before["id"], started)):
        async with journal.Writer() as writer:
            return await _drive(ctx, payload, before, policy, writer)


def account(meta, event=None, **usage):
    if meta.get("limits"):
        for bucket in ("consumed", "lifetime"):
            totals = dict(meta.get(bucket) or {})
            if event:
                totals[event] = totals.get(event, 0) + 1
            for key, value in usage.items():
                totals[key] = totals.get(key, 0) + value
            meta[bucket] = totals


def meter_response(ctx, meta, usage):
    limits = meta.get("limits")
    if not limits:
        return
    cfg = window.model_config(ctx, meta)
    model = str(cfg.get("model", "")).lower()
    endpoint = (cfg.get("base_url") or "").rstrip("/")
    local = endpoint in {f"http://{host}:{port}/v1" for host in ("localhost", "127.0.0.1")
                         for port in ctx.cfg["llm"].get("ollama_ports", ())}
    prices = ctx.cfg["llm"].get("pricing") if "deepseek" in model and not local else None
    usage = usage or {}
    inbound, outbound = usage.get("prompt_tokens"), usage.get("completion_tokens")
    tokens = usage.get("total_tokens")
    if tokens is None and inbound is not None and outbound is not None:
        tokens = inbound + outbound
    amount = 0 if local else None
    if prices and inbound is not None and outbound is not None:
        hits = max(0, min(inbound, usage.get("cache_hit_tokens") or 0))
        amount = (hits * prices["input_cache_hit"] + (inbound - hits) * prices["input_cache_miss"]
                  + outbound * prices["output"]) / policy.tickets.pricing_unit_tokens
    elif "cny" in limits and not local:
        meta["exceeded"] = "cost unavailable"
    if tokens is None and "tokens" in limits:
        meta["exceeded"] = "usage unavailable"
    account(meta, "rounds")
    if amount is not None:
        account(meta, cny=amount)
    if tokens is not None:
        account(meta, tokens=tokens)


def limit_reached(meta, state):
    if state not in ("preparing", "slots"):
        return None
    spent = meta.get("consumed") or {}
    return meta.get("exceeded") or next((key for key, cap in (meta.get("limits") or {}).items()
                                         if spent.get(key, 0) >= cap), None)


async def _drive(ctx, payload, before, policy, writer):
    rec = journal.Session(ctx, before)
    writer.archive_id = rec.log.uid
    if not journal.can_wake(rec, retried=resume_truncated(rec)):
        return dict(ok=True, rec=before, skipped="blocked")
    initialize(ctx, rec)
    meta, path = rec["meta"], payload["path"]
    restore_progress(rec)
    measured = contract.now()
    started = call(ctx, "clock.now")["ts"]
    active = rec.pop("in_flight", None)
    if active:
        active.update(status="interrupted", error=contract.text("drive", "interrupted"))
        rec["practices"].append(active)
        if (rec.get("stack") and frames.pending_request(rec["stack"][-1], active["practice_id"])
                and not rec.get("pending_tool") and unanswered(active)):
            journal.restore_preparation(rec, rec["stack"][-1], active)
            frames.transition(rec["stack"][-1], "resume_request", practice=active["practice_id"])
        else:
            meta["recovery"] = active["error"]
    if rec.get("pending_tool"):
        meta["recovery"] = contract.text("decision_text", "unconfirmed") + contract.text("drive", "uncertain", name=rec["pending_tool"])
    if meta.get("recovery"):
        redirect(rec)
    meta.pop("blocked", None)
    while not meta.get("recovery"):
        journal.require_owner()
        if ctx.runtime.cancelled(rec["id"], started):
            if writer.background:
                before = await writer.save(checkpoint, ctx, path, before, rec)
            return dict(ok=True, rec=before)
        if writer.background and journal.pending(rec) and (
                not rec.get("stack") or any(m.get("interrupt") for m in journal.pending(rec))):
            before = await writer.save(checkpoint, ctx, path, before, rec)
        redirect(rec)
        if not (rec.get("stack") or "next_input" in rec or journal.pending(rec)):
            if meta.get("limits"):
                now = contract.now()
                account(meta, seconds=max(0, now - measured))
                measured = now
            meta["role_state"], rec["status"] = "completed", "idle"
            before = await writer.save(checkpoint, ctx, path, before, rec)
            if journal.pending(rec):
                continue
            return dict(ok=True, rec=before)
        state = rec["stack"][-1]["state"] if rec.get("stack") else None
        if state in (None, "preparing", "slots"):
            ticket(ctx, rec, payload, snapshot=state == "preparing")
        meta["role_state"], rec["status"] = "working", "running"
        completed_action = False
        try:
            if not rec.get("stack"):
                start(rec)
            if next_action(ctx, rec) != state:
                # Recheck the live ticket and stage its snapshot at the new external boundary.
                continue
            frame = rec["stack"][-1]
            if meta.get("limits"):
                now = contract.now()
                account(meta, seconds=max(0, now - measured))
                measured = now
                reached = limit_reached(meta, state)
                if reached:
                    meta.update(exceeded=reached)
                    rec["status"] = "idle"
                    stored = await writer.save(checkpoint, ctx, path, before, rec)
                    # origin: this worker pauses itself; freeze must not wait for this running call.
                    await demand(ctx, "ticket-freeze", dict(id=rec["ticket"], origin=rec["id"],
                                                            reason=contract.text("drive", "limit", resource=reached)))
                    return dict(ok=True, rec=stored)
            if state == "slots":
                invocation, session = await dispatch_slot(ctx, rec, frame, policy)
                before = await writer.save(checkpoint, ctx, path, before, rec)
                ticket(ctx, rec, payload)
                if redirect(rec):
                    before = await writer.save(checkpoint, ctx, path, before, rec)
                    continue
                frame = rec["stack"][-1]
                closed = await execute_slot(ctx, rec, frame, session, invocation, payload["ticket_path"], started)
                account(meta, "tools")
                completed_action = True
                if closed:
                    return dict(ok=True, rec=await writer.save(checkpoint, ctx, path, before, rec))
            elif state == "preparing":
                before = await writer.published(before, rec)
                turn = new_turn(rec, frame)
                number = turn["practice_id"]
                begin = contract.now()
                times = turn["timings_ms"] = dict(tools=0)
                session = await environment(ctx, rec, policy, number)
                turn.update(recall_events=[], main_status="pending")
                with journal.record_recall(turn):
                    request = await prepare(ctx, rec, turn, frame, session,
                                            note_responses=meta["note_responses"])
                meta["practice_seq"] = number
                rec["in_flight"] = turn
                before = await writer.save(checkpoint, ctx, path, before, rec)
                ticket(ctx, rec, payload)
                if any(m.get("interrupt") for m in journal.pending(rec)):
                    turn.update(status="interrupted", main_status="skipped", error=contract.text("drive", "replaced"))
                    rec["practices"].append(rec.pop("in_flight"))
                    redirect(rec)
                    before = await writer.save(checkpoint, ctx, path, before, rec)
                    continue
                request["cancel"] = dict(id=rec["id"], since=started)
                submitted = contract.now()
                times["prepare"] = round(1000 * (submitted - begin)) - times["recall"]
                journal.require_owner()
                turn["main_status"] = "failed"
                try:
                    result = await contract.run("todo-infer", request)
                    if result.get("ok") is not False:
                        turn["main_status"] = "answered"
                finally:
                    times["model"] = round(1000 * (contract.now() - submitted))
                meter_response(ctx, meta, result.get("usage"))
                interpret(ctx, rec, turn, result, request, session)
                rec["practices"].append(rec.pop("in_flight"))
                completed_action = True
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
    journal.require_owner()
    await demand(ctx, "ticket-note", dict(id=rec["ticket"], text=meta["recovery"]))
    return dict(ok=True, rec=stored)


async def run_ticket(ctx, payload):
    payload = dict(payload)
    claim = ctx.storage.claim("agent/logs", payload["id"])
    with claim as acquired:
        row = call(ctx, "tickets.journal", id=payload["id"])
        before = row["value"]
        if row["path"] != payload["path"]:
            raise graph.Gap(contract.text("journal_errors", "session"))
        if not acquired:
            return dict(ok=True, rec=before, skipped="session_active")
        ticket(ctx, before, payload)
        if journal.idle(before):
            return dict(ok=True, rec=before, skipped="idle")
        cluster = getattr(ctx, "cluster", None)
        lease = None
        if cluster is not None and hasattr(cluster, "acquire"):
            lease = cluster.acquire(payload["id"], ticket=before.get("ticket"),
                                    project=before.get("project"))
            if not lease.get("ok"):
                return dict(ok=True, rec=before, skipped=lease.get("code") or "lease_denied")
        try:
            with journal.ownership(cluster, payload["id"], lease, claim), \
                    contract.bind(payload.pop("prompts"), ctx.demand_engine, payload["execution"], ctx.codec, ctx.clock):
                return await run_serial(ctx, payload, before, payload.pop("execution"))
        finally:
            if lease is not None and hasattr(cluster, "release"):
                try:
                    cluster.release(payload["id"], lease.get("token"))
                except Exception:  # noqa: BLE001
                    logging.getLogger(__name__).exception("Could not release the execution lease for %s",
                                                          payload["id"])
