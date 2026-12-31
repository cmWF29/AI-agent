"""One persisted sequence of practices per ticket."""

from hive_policy import check_human_prefix, native_batch, periodic_suffix, policy
import asyncio
from copy import deepcopy
from contextvars import copy_context
import logging
import re

from . import _flat, _knowledge, _messages, _schema
from . import _completion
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
from . import _tool_search


def read(ctx, module, path):
    return call(ctx, "store.read", module=module, path=path).get("value") or {}


def ticket(ctx, rec, paths, *, snapshot=False):
    path = paths["ticket_path"]
    row = read(ctx, "agent/tickets", path)
    if not journal.bound(row, rec):
        raise graph.Gap(contract.text("journal_errors", "owner_session", ticket=rec["ticket"]))
    ctx.api.structures.validate("Ticket", row, "ticket-run.ticket")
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
        check_human_prefix(extra, 0, before.get("journal", {}).get("revision", 0))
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


async def environment(ctx, rec, policy, number, frame):
    session = {k: rec[k] for k in ("id", "ticket", "project", "kind") if k in rec}
    catalog = await practice.available(rec, policy, demand, ctx)
    bindings = dict(ticket_note=dict(id=rec["ticket"]))
    final = native_batch().final
    if _inputs.is_root(frame):
        bindings[final] = dict(session=rec["id"], id=rec["ticket"])
    else:
        catalog.pop(final, None)
    controls = controls_for(catalog)
    for name in controls:
        catalog.pop(name, None)
    session["llm_profile"] = (rec.get("meta") or {}).get("llm_profile", "default")
    session.update(practice_id=number, last_usage=(rec["practices"] or [{}])[-1].get("usage"),
                   attempt=str(number), inline_request=f"practice/{number}", tool_owner=rec["id"],
                   meta=dict(todo_owner=True), sources=rec["sources"], todos=rec["todos"],
                   tool_bindings=bindings,
                   serial_executor=True, controls=controls, catalog=catalog)
    return session


def practice_by_id(rec, number):
    if isinstance(rec["practices"], journal.Practices):
        return rec["practices"].edit(number)
    return next(p for p in reversed(rec["practices"]) if p["practice_id"] == number)


def opened_notes(rec, frame):
    """Bind only indexed reads that returned successfully to this Todo in this batch."""
    indices = {call["arguments"]["index"] for call, receipt in zip(frame["tools"], frame["results"], strict=True)
               if call["name"] == "checklist" and call["arguments"].get("action") == "open"
               and "index" in call["arguments"] and receipt.get("operation") == "checklist.open"
               and contract.outcome(receipt) is True}
    if not indices:
        return []
    prior = recall.decision_record(rec, frame["previous"])
    choices = prior.get("input_map", {}).get("state", {}).get("checklist_choices", ())
    return [row for row in choices if row["index"] in indices]


def returned_notes(ctx, rec, turn, frame, catalog, prior, entry):
    """Keep the entry's visible positions only while their exact methods remain accessible."""
    bindings = {row["index"]: row for row in window.visible_notes(entry)}
    opened = []
    if "diagnostic" in frame:
        indices = set(formatting.rejected_note_indices(prior))
        bindings.update((row["index"], row) for row in window.visible_notes(prior) if str(row["index"]) in indices)
    else:
        opened = opened_notes(rec, frame)
        bindings.update((row["index"], dict(row, source="opened", method="opened")) for row in opened)
    matches = recall.bound_notes(ctx, catalog, turn, bindings.values())
    if opened and (shown := [row for row in matches if row.get("source") == "opened"]):
        turn["note_lookup"] = dict(state="opened", opened=shown)
    return matches


async def initial_notes(ctx, rec, turn, frame, catalog, query):
    kind = turn["input_kind"]
    source = "todo" if kind in ("child", "handoff") else kind
    matches = await recall.recall_notes(ctx, catalog, frame, turn, source=source, query=query,
                                        prior=bool(rec.get("practices")))
    if kind == "child":
        slot = len(rec["stack"][-2]["returns"]) + 1
        return [dict(match, slot=slot) for match in matches or ()]
    return matches


def search_number(rec, number):
    candidate = max(number, rec["meta"].get("search_seq", 0) + 1)
    while contract.search_key(candidate) in rec["sources"]:
        candidate += 1
    return candidate


def entry_signature(spec):
    """Bind a reference to the tool revision and purpose, independently of directory layout."""
    return contract.fingerprint([_tool_search.signature_data(spec), spec.get("input_schema"),
                                 contract.tool_purpose(spec["name"])])


def save_suggestions(ctx, rec, session, turn, trace):
    """Persist the selection and its actual disclosure only after final fitting."""
    number = turn["practice_id"]
    search = turn["tool_lookup"]["search"]
    trace["offered"] = []
    trace["referenced"] = [name for name in trace["selected"]
                           if any(r["kind"] == "selected" for r in turn["tool_references"].get(name, ()))]
    _tool_search.record_search(ctx, session, trace, search, f"input/{number}")
    rec["meta"]["search_seq"] = search
    eligible = _tool_search.eligible(session)
    contracts = {name: entry_signature(eligible[name]) for name in trace["referenced"]}
    turn["retrieval"] = dict(search=search, collection="tools", automatic=True, contracts=contracts,
                             selected=trace["selected"], offered=trace["offered"], referenced=trace["referenced"])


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


def lookup_entries(ctx, call, receipt, eligible):
    """Validate entry forms against the same local search on receipt and correction."""
    if call["name"] != "means" or not receipt["ok"]:
        return []
    collection = call["arguments"].get("collection")
    contracts = receipt.get("lookup_contracts")
    if contracts is None:
        # A bare list of names proves no ranking grant. Only the explicit request
        # can identify an entry. Qualified actions have their own narrow binding.
        target = call["arguments"].get("query", "").strip()
        exact = "checklist" if collection == "checklists" else target if collection == "tools" else None
        return [exact] if exact in eligible and exact in receipt["offered"] else []
    if (collection != "tools" or receipt.get("operation") != "means.tools"
            or receipt.get("call_fingerprint") != frames.fingerprint(call)
            or set(receipt["offered"]) != contracts.keys()):
        return []
    return [name for name in receipt["offered"] if name in eligible
            and contracts[name] == _tool_search.signature(ctx, eligible[name])]


def expired_lookups(ctx, frame, eligible):
    """Recheck pending grants without replaying the previous batch in a correction."""
    pending = frame["available"]
    if "diagnostic" not in frame or not pending:
        return set()
    first = min(pending.values())
    searched, current = set(), set()
    for call, receipt in zip(reversed(frame["tools"]), reversed(frame["results"]), strict=True):
        if receipt["number"] < first:
            break
        if receipt["name"] != "means" or not receipt.get("offered"):
            continue
        bound = {name for name in receipt["offered"] if pending.get(name) == receipt["number"]}
        if bound:
            searched.update(bound)
            current.update(bound.intersection(lookup_entries(ctx, call, receipt, eligible)))
    return searched - current


def binding_results(ctx, frame, evidence, eligible):
    """Only this Todo's own returning calls can renew an operation or a lookup."""
    # Earlier checkpoints copied ranked names and child offers into the caller.
    # Discard just those grants before rebuilding from the original local calls.
    for receipt in evidence:
        if receipt["name"] == "means":
            for name in receipt.get("offered", ()):
                if frame["available"].get(name) == receipt["number"]:
                    frame["available"].pop(name)
    for call, receipt in zip(frame["tools"], frame["results"], strict=True):
        if receipt["name"] == "means" and receipt.get("offered"):
            args = call["arguments"]
            collection = args.get("collection")
            target = args.get("query", "").strip()
            candidates = receipt["offered"]
            actions = [c for c in receipt.get("disclosed_actions", ())
                       if c["name"] in candidates and (
                           target == c["name"] + "." + c["action"] or
                           (collection == "manual" and target.split() == [c["name"], c["action"]]))]
            names = lookup_entries(ctx, call, receipt, eligible) or [c["name"] for c in actions]
            discovered = [name for name in candidates if name not in names]
            receipt = dict(receipt, offered=names, disclosed_actions=actions, discovered=discovered)
        yield receipt


def recent_tools(ctx, frame, receipts, eligible, direct):
    """Track stable references in this frame only. Recheck every signature against the current catalog."""
    recent = {item["name"]: item for item in frame.get("recent_tools", ())}
    variable = contract.input_policy()["variable_schemas"]
    for receipt in receipts:
        for choice in receipt.get("disclosed_actions", ()):
            # A qualified lookup narrows the tool to the requested operations.
            recent.pop(choice["name"], None)
        loaded = receipt.get("lookup_contracts", {})
        name = receipt["name"]
        if loaded:
            grants = [(key, loaded[key]) for key in reversed(receipt["offered"])]
        elif name in recent:
            grants = [(name, recent[name]["signature"])]
        elif receipt["ok"] and name in frame.get("disclosed_contracts", {}):
            grants = [(name, frame["disclosed_contracts"][name])]
        else:
            continue
        for name, signature in grants:
            if name in direct or name in variable:
                continue
            recent.pop(name, None)
            recent[name] = dict(name=name, signature=signature,
                                number=receipt["number"], invocation=receipt["invocation"])
    live = [item for name, item in recent.items() if name in eligible
            and item["signature"] == _tool_search.signature(ctx, eligible[name])]
    frame["recent_tools"] = live[-policy.recall.tools:]
    return frame["recent_tools"]


def bind_readers(frame, receipts, catalog, *, detached=False):
    """Keep a bound reader across retries. Related controls supply names only."""
    sources = {}
    policy = contract.input_policy()
    references = policy["receipt_references"]

    def grant(name, kind, receipt):
        if name in catalog:
            if kind not in references:
                frame["available"].setdefault(name, receipt["number"])
            tool_source(sources, name, kind, receipt)

    paired = {r["invocation"] for r in frame.get("results", []) if frames.paired(r, detached)}
    for receipt in receipts:
        if receipt.get("search"):
            grant("context", "search_reader", receipt)
        if receipt.get("argument_source") and receipt.get("invocation") not in paired:
            grant("context", "argument_reader", receipt)
        tool = catalog.get(receipt["name"], {})
        grant(tool.get("managed_by"), "manager", receipt)
        if contract.publish_path(receipt):
            grant("ticket_read_doc", "published_file", receipt)
        elif (receipt.get("ok", True) and not receipt.get("outcome_unknown")
              and receipt.get("operation") not in policy["receipt_actions"]
              and receipt.get("operation") != policy["step_reader"]):
            reader = tool.get("result_reader")
            target = policy["result_reader_actions"].get(receipt.get("operation"))
            if target:
                name, _, action = target.partition(".")
                if name == reader and name in catalog and action in _schema.actions(catalog[name]):
                    tool_source(sources, name, "result_reader", receipt, action=action)
            else:
                grant(reader, "result_reader", receipt)
    return sources


def tool_directory(catalog, offered, sources, parts, selected):
    """Project the remaining references once, accounting for fitted search receipts."""
    references = {}
    in_results = {part.get("invocation") for part in parts if part["kind"] in ("result", "evidence")}
    for name in dict.fromkeys([*selected, *sources]):
        if name in catalog and name not in offered:
            references[name] = list(sources[name])
    for name in contract.section("deferred_tools"):
        if name in catalog and name not in offered and name not in references:
            tool_source(references, name, "directory")
    lines = {}
    for name, reasons in references.items():
        if any(r["kind"] == "lookup_reference" and r["invocation"] in in_results for r in reasons):
            continue
        lines[name] = contract.tool_reference(catalog[name])
    joined = contract.section("directory")["separator"].join(lines.values())
    return references, list(lines), contract.text("directory", "list", tools=joined) if joined else ""


def correction_tools(previous, granted, calls):
    """The previous menu orders surviving grants. Only a submitted call can retain another offer."""
    keep = set(granted)
    for call in calls:
        name = call.get("name")
        if isinstance(name, str):
            keep.add(formatting._name(name, previous))
    return [name for name in previous if name in keep]


def handoff_notice(positions):
    labels = [contract.text("decision_text", "todo", position=pos) for pos in positions]
    return ", ".join(labels) + "\n" + contract.text("validate", "unchanged_handoff")


async def prepare(ctx, rec, turn, frame, session, *, prompt="", extra_note="", recorded_inventory=None):
    number = turn["practice_id"]
    turn["started_at"] = contract.timestamp()
    if turn["input_kind"] == "user":
        meta = rec["meta"]
        meta["before_done"] = frames.requirements(meta, _tool_search.eligible(session))
    turn["model_profile"] = session.get("llm_profile", "default")
    turn["destination"] = frame["destination"]
    current = frames.current_input(frame)
    prior = {}
    if "diagnostic" in current:
        rejected = current["diagnostic"]["number"]
        positions = current["diagnostic"].get("unchanged_handoffs")
        if positions or current["diagnostic"].get("confirm_handoff"):
            # Retired confirmations could only concern a single Todo. Keep the recording intact.
            current["diagnostic"] = dict(current["diagnostic"], text=handoff_notice(positions or [1]))
        if current["diagnostic"].get("confirm_retry"):
            retry = frames.retry_offer(frame, session)
            reason = (contract.text("validate", "confirm_retry", **retry) if retry
                      else contract.text("validate", "retry_changed"))
            current["diagnostic"] = dict(current["diagnostic"], text=reason, confirm_retry=retry)
        prior = recall.decision_record(rec, rejected)
        if recall.content.retired_controls(prior) or prior.get("decision_mode") == "json_schema":
            # Project the original rejection without reissuing obsolete instructions.
            current["diagnostic"] = dict(number=rejected, format_error=True,
                                         text=contract.text("rejection", "retired"))
    caller = frame["caller"]
    required = [] if caller else remaining(rec)
    model_cfg = window.model_config(ctx, session)
    endpoint = (model_cfg.get("base_url") or "").rstrip("/")
    detached = endpoint in contract.input_policy()["detached_receipt_endpoints"]
    previous_turn = (prior or recall.decision_record(rec, frame["previous"])) if frame.get("previous") else {}
    guides = []
    text, parts = frames.continued_input(ctx, frame, current, previous_turn, detached=detached, guides=guides)
    with_results = bool(current.get("received") or current["results"] or current["history"])
    turn["with_results"] = with_results
    if frame.get("step_method"):
        turn["active_checklist"] = frame["step_method"]
    if frame.get("reflection"):
        turn["active_checklist"] = contract.text("recall", "reflection_method")
        frame["available"].setdefault("checklist", number)
    turn.pop("result_sources", None)
    turn.pop("page_from", None)
    controls, catalog = dict(session["controls"]), session["catalog"]
    receipts = frames.evidence(current)
    local_results = list(binding_results(ctx, current, receipts, _tool_search.eligible(session)))
    sources = bind_readers(current, receipts, catalog, detached=detached)
    for name, reasons in sources.items():
        for reason in reasons:
            if reason.get("action"):
                request_action(frame, name, reason["action"])
    if frame.get("step_method"):
        tool_source(sources, "checklist", "active_checklist")
    if frame.get("reflection"):
        tool_source(sources, "checklist", "reflection")
    if "diagnostic" not in frame:
        previous_lookups = frame.pop("lookup_actions", ())
        if local_results and not current["history"] and all(
                r.get("disclosed_actions") and r["name"] == "means" for r in local_results):
            selected = {(c["name"], c["action"]) for r in local_results for c in r["disclosed_actions"]}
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
    issued = {s["number"]: s["entry_actions"] for s in current.get("submissions", ()) if "entry_actions" in s}
    for receipt in local_results:
        name = receipt["name"]
        for discovered in receipt.get("discovered", ()):
            tool_source(sources, discovered, "lookup_reference", receipt)
        for offered in receipt.get("offered", ()):
            if not receipt.get("disclosed_actions"):
                frame["available"].setdefault(offered, receipt["number"])
                tool_source(sources, offered, "lookup", receipt)
        if receipt.get("cursor") and name in frame["available"]:
            tool_source(sources, name, "cursor", receipt)
        if not receipt["ok"] and (spec := controls.get(name) or catalog.get(name)):
            tool_source(sources, name, "unconfirmed_call" if receipt.get("outcome_unknown") else "failed_call", receipt)
            operation = receipt.get("operation")
            if operation in frames.qualified_actions(spec):
                action = operation[len(name) + 1:]
                request_action(frame, name, action)
                if not receipt.get("outcome_unknown"):
                    for entry in _schema.issued_entries(spec, issued.get(receipt["number"], {}).get(name, ())):
                        if entry != action:
                            request_action(frame, name, entry)
                            tool_source(sources, name, "failed_call", receipt, action=entry)
            else:
                frame["available"].setdefault(name, receipt["number"])
        for choice in receipt.get("disclosed_actions", ()):
            request_action(frame, **choice)
            tool_source(sources, choice["name"], "lookup_action", receipt, action=choice["action"])
    if "publish" in controls:
        for receipt in receipts:
            if receipt.get("workspace_files") and receipt.get("ok"):
                frame["available"].setdefault("publish", receipt["number"])
                tool_source(sources, "publish", "workspace_file", receipt)
    # The inventory belongs to the request, independently of which call or
    # child returned. Rebuilding a recorded request never consults live files.
    if "ticket_read_doc" in catalog:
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
            frame["available"]["ticket_read_doc"] = number
            tool_source(sources, "ticket_read_doc", "inventory_error" if turn.get("file_error") else "ticket_files")
    focus = dict(first=number, input_kind=turn["input_kind"], text=text, parts=parts,
                 guides=guides, calls=frame["tools"], receipts=frame["results"], previous=frame.get("previous"),
                 evicted_batches=dict(previous_turn.get("window", {}).get("evicted_batches", {})),
                 submissions={s["number"]: s for s in frame.get("submissions", [])},
                 require_reasoning=frames.requires_reasoning(ctx, model_cfg),
                 detached_receipts=detached)
    if not detached and "diagnostic" in current:
        focus["rejected_actions"] = _messages.rejected_actions(current["diagnostic"], prior)
    if not detached:
        frames.load_reasoning(ctx, frame, focus, previous_turn, session)
    # Preserve lookup by receiving decision for historical Archive requests.
    returned = frame if previous_turn and "history_ref" not in previous_turn else current
    if returned["results"]:
        turn["result_sources"] = ["result/" + row["invocation"] for row in returned["results"]]
    note = None
    session["capacity_tokens"] = (await window.status(ctx, session))["capacity_tokens"]
    assignment = frame["input"]
    focus["assignment_number"] = recall.assignment_number(rec, turn)
    focus["assignment_fits"] = await window.block_fits(ctx, session, assignment)
    if not focus["assignment_fits"]:
        focus["assignment_excerpt"] = window.assignment_excerpt(assignment, parts[0])
    state = _inputs.projection(current, receipts)
    state["assignment_number"] = focus["assignment_number"]
    focus["failed_ids"] = [r["invocation"] for r in receipts if contract.outcome(r) is False]
    begin = contract.now()
    eligible = _tool_search.eligible(session)
    direct = contract.direct_tools(eligible)
    prior_turns = {}
    if state["origin"] == "root" and "memory" in controls and rec["meta"].get("request_number", 1) > 1:
        prior_turns = {row["practice"]: row["turn"] for row in dialogue.turns(rec)[:-1]}
    previous = frame.get("schema_order", ())
    registrations = {grant["name"]: grant for grant in frame.get("registrations", [])}
    for receipt in local_results:
        reference = receipt.get("command_ref")
        if reference:
            registrations[reference["name"]] = dict(reference, invocation=receipt["invocation"], number=receipt["number"])
    if registrations:
        frame["registrations"] = list(registrations.values())
    registered = {name: grant["invocation"] for name, grant in registrations.items()
                  if catalog.get(name, {}).get("binding", {}).get("revision") == grant["revision"]}
    continuations = contract.input_policy()["receipt_actions"]
    step_reader = contract.input_policy()["step_reader"]
    for receipt in local_results:
        if contract.outcome(receipt) is not True:
            continue
        operation = receipt.get("operation")
        targets = continuations.get(operation, ())
        if operation == step_reader:
            name, _, action = step_reader.partition(".")
            if receipt["name"] == name and receipt.get("disclosed_action") == dict(name=name, action=action):
                targets = (step_reader,)
        for target in targets:
            name, _, action = target.partition(".")
            if name in eligible and action in _schema.actions(eligible[name]):
                request_action(frame, name, action)
                tool_source(sources, name, "receipt_action", receipt, action=action)
    requested = frame.get("diagnostic", {}).get("requested_tools", ())
    action_requests = list(frame.get("action_requests", ()))
    for choice in frame.get("diagnostic", {}).get("action_requests", ()):
        if (choice not in action_requests
                and choice["action"] in _schema.actions(catalog.get(choice["name"], {}))):
            action_requests.append(choice)
    selections = {}
    for choice in action_requests:
        selections.setdefault(choice["name"], []).append(choice["action"])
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
    recent = recent_tools(ctx, frame, local_results, menu_catalog, direct)
    expired = expired_lookups(ctx, frame, menu_catalog)
    for name in expired:
        frame["available"].pop(name)
    names = dict.fromkeys([*direct, *frame["available"], *requested, *selections, *registered])
    entries = {*direct, *frame["available"], *registered}
    if frame.get("step_method"):
        names.setdefault("checklist", None)
    if contract.completion_policy()["collection"] in required:
        entries.add("checklist")
    restored = ()
    if turn["input_kind"] == "retry":
        calls = formatting.rejected_submission(prior)
        # A transport retry may have rewound schema_order to an older decision.
        # The diagnostic's own menu supplies order, never a fresh selection.
        previous = prior.get("offered", previous)
        restored = correction_tools(previous, names, calls)
        names.update(dict.fromkeys(restored))
    if "diagnostic" in frame:
        tool_source(sources, "memory", "rejection", number=frame["diagnostic"].get("number"))
    for receipt in receipts:
        if receipt.get("operation") == "memory.search":
            tool_source(sources, "memory", "memory_search", receipt)
    retained = {item["name"]: item for item in recent if item["name"] not in names}
    # A current local use can renew the entry once.
    renewed = {}
    for receipt in local_results:
        name = receipt["name"]
        if (name in retained and retained[name]["invocation"] == receipt["invocation"]
                and contract.outcome(receipt) is True):
            renewed[name] = receipt
            del retained[name]
    focus["recent_tools"] = list(retained)
    excluded = recall.automatic_exclusions(turn, bool(rec.get("practices")), "tools")
    # Directory entries describe whole tools. A tool already callable on its own
    # authority cannot gain more actions through a matching directory reference.
    deferred = {name: spec for name, spec in menu_catalog.items()
                if name not in excluded and name not in names and name not in renewed}
    fragments = recall.triggers(current, text, parts)
    for fragment in fragments:
        if focus["assignment_fits"]:
            break
        trigger = fragment["query"]
        if not await window.block_fits(ctx, session, trigger):
            _, spans = window.assignment_excerpt(trigger, {})
            fragment["excerpted"] = True
            fragment["query"] = "\n".join(trigger[s["source_start"]:s["source_start"] + s["length"]]
                                          for s in spans)
    fragments = recall.content.bounded_fragments(fragments)

    async def select_memory():
        hits = await recall.active_memory(ctx, rec, turn, query, parts=focus["parts"], current_text=focus["text"])
        if prior_turns:
            for hit in hits:
                if hit["view"] == "input" and hit["origin"] == "user_input" and hit["number"] in prior_turns:
                    hit["user_turn"] = prior_turns[hit["number"]]
        return list(hits)

    deferred_memory = trace = None
    if fragments:
        with recall.query_batch(fragments) as query:
            lookups = [initial_notes(ctx, rec, turn, current, eligible, query),
                       recall.suggest_tools(ctx, deferred, query, turn),
                       _knowledge.automatic(ctx, rec.get("project"), query, turn)]
            if any(part.get("assignment_source") or part.get("step_practices") for part in parts):
                # Fit dependency evidence before excluding its visible sources from Memory.
                batch = copy_context()

                async def deferred_memory():
                    started = contract.now()
                    hits = await asyncio.create_task(select_memory(), context=batch)
                    turn["timings_ms"]["recall"] += round(1000 * (contract.now() - started))
                    return hits
            else:
                lookups.append(select_memory())
            matches, (suggestions, trace), focus["knowledge"], *selected = await asyncio.gather(*lookups)
        focus["memories"] = selected[0] if selected else []
        turn.setdefault("timings_ms", {})["recall"] = round(1000 * (contract.now() - begin))
        suggested = [tool["name"] for tool in suggestions]
        if trace is not None:
            turn["tool_lookup"]["search"] = search_number(rec, number)
        selection = turn
    else:
        first = focus["assignment_number"]
        selection = recall.decision_record(rec, first) if first < number else {}
        if selection.get("todo") != turn.get("todo"):
            selection = {}
        matches = returned_notes(ctx, rec, turn, current, eligible, prior, selection)
        recall.retain_entry_quotes(ctx, focus, state, selection)
        entry_state = selection.get("input_map", {}).get("state", {})
        if "entry_notice" in entry_state:
            focus["entry_notice"] = entry_state["entry_notice"]
        retrieval = selection.get("retrieval", {})
        # Reuse only references that survived fitting when this Todo opened. Recheck
        # the live catalog, access and signature before each new projection.
        suggested = [name for name in retrieval.get("referenced", ()) if name in deferred
                     and retrieval.get("contracts", {}).get(name) == entry_signature(deferred[name])]
    if matches:
        turn["note_matches"] = matches
    focus["selected_tools"] = suggested.copy()
    if receipts:
        controls["done"] = deepcopy(controls["done"])
        controls["done"]["params"].append(dict(name="append_full_output", type="string",
            enum=[r["invocation"] for r in receipts],
            desc=contract.section("descriptions")["append_full_output"]))
    eligible.update(controls)
    top = [eligible[name] for name in names if name in menu_catalog]
    page = frames.page_offer(ctx, frame, top, turn, menu_catalog)
    page_actions = {}
    if page:
        _, receipt = frames._last_reader(frame)
        focus["page_notice"] = contract.text("receipt", "page_status", id=receipt["invocation"],
                                             reader=receipt["name"], **receipt["cursor"])
        if action := receipt.get("operation", "").partition(".")[2]:
            page_actions[receipt["name"]] = action
        for name in (receipt["name"], "next_page"):
            tool_source(sources, name, "cursor", receipt)
        controls["next_page"] = page
        top.append(page)
    if matches:
        note = window.compact_notes(matches)
    focus["receipt_notice"] = frames.receipt_notice(current)
    original = {spec["name"]: spec for spec in top}
    facts, values = {}, {}
    capacity = session["capacity_tokens"]
    if type(capacity) is int and capacity > 0:
        values["capacity"] = capacity
        facts["window_note"] = True
    if prior_turns:
        facts["prior_history"] = True
        values["prior_turns"] = len(prior_turns)
    if receipts:
        uncertain = [r["invocation"] for r in receipts if r.get("outcome_unknown")]
        publish_count = sum(bool(contract.publish_path(r)) for r in receipts)
        facts.update(publication=bool(publish_count), unconfirmed=bool(uncertain))
        values.update(unconfirmed_ids=", ".join(uncertain), publish_count=publish_count)
    facts.update(ticket_files=bool(turn.get("file_count")), file_error=bool(turn.get("file_error")),
                 empty_files=turn.get("file_count") == 0 and not turn.get("file_error"))
    values.update(file_count=turn.get("file_count", 0))
    facts.update(
        offline_commands=contract.offline_commands(),
        note_error=bool(selection.get("note_error")),
        child=state["scope"] == "child", root=state["origin"] == "root",
        interrupt=state["scope"] == "interrupt",
        no_history=selection.get("memory_lookup", {}).get("state") == "no_history",
        step=state["scope"] == "step",
        reflection=state["scope"] == "reflection", required=bool(required),
        no_calls=with_results and not receipts,
        rejected="diagnostic" in frame)
    values.update(caller=caller, received=len(frame.get("received", [])),
                  position=int(frame["path"].rsplit("/", 1)[1]) + 1 if caller else 0)
    if frame.get("waiting_callers"):
        facts["step_brief" if facts["step"] else "same_brief"] = True
        values["waiting_callers"] = frame["waiting_callers"]
    if facts["child"]:
        parent = next((f for f in reversed(journal.active_frames(rec.get("stack", ()))) if "checklist_run" in f), None)
        if parent:
            method = parent["checklist_run"]
            facts["parent_step"] = True
            values.update(method=frames.checklist_title(method), step_position=len(parent["returns"]) + 1,
                          step_count=len(method["step_ids"]))
    if not caller and rec["meta"].get("before_done"):
        prerequisites = rec["meta"]["before_done"]
        decisions = _completion.batch_decisions(prerequisites, current, number, rec.get("practices", ()))
        results = _completion.results(prerequisites, receipts, decisions, rec["meta"].get("request_number"))
        if results:
            facts["requirement_results"] = True
            values["requirement_results"] = results

    for name in direct:
        tool_source(sources, name, "direct")
    for name, invocation in registered.items():
        tool_source(sources, name, "registered", invocation=invocation, number=registrations[name].get("number"))
    previous_round = frame.get("diagnostic", {}).get("number") or turn.get("previous_in_frame")
    for name in restored:
        tool_source(sources, name, "correction", number=previous_round)
    for name in requested:
        tool_source(sources, name, "requested", number=previous_round)
    for choice in action_requests:
        name, action = choice["name"], choice["action"]
        recorded = sources.get(name, ())
        if not any(row.get("action") == action or row.get("operation") == name + "." + action for row in recorded):
            tool_source(sources, name, "requested_action", number=previous_round, action=action)
    for name, at in frame["available"].items():
        if name not in sources:
            tool_source(sources, name, "frame", number=at)
    # A lookup's placement can follow the same local correction or tool return.
    # Never carry a grant forward just because it was present in the last menu.
    previous_input = prior or previous_turn
    previous_tail = _inputs.native_tail_tools(previous_input.get("offered", ()),
                                              previous_input.get("tool_sources", {}))
    returning = {r["name"] for r in local_results}
    lookup = selection.get("tool_lookup", {})
    selection_kind = "selected" if selection is turn else "entry_selection"
    selection_number = None if selection is turn else selection.get("practice_id")
    positions = {name: i for i, name in enumerate(lookup.get("shortlist", ()), 1)}
    fitted, references, entry_actions = {}, {}, {}
    # A correction can retain a complete lookup without treating it as a fresh result.
    method_sources = recall.input_receipts(current, receipts)
    previous_hits = prior.get("input_map", {}).get("state", {}).get("checklist_search_hits", ())
    if previous_hits and "checklist" in eligible:
        allowed = {hit["invocation"] for hit in previous_hits}
        method_sources = {key: row for key, row in recall.input_receipts(frame, frames.evidence(frame)).items()
                          if key in allowed}
    has_methods = any(row.get("checklist_hits") for row in method_sources.values())

    def method_hits(mapping):
        visible = recall.visible_checklist_hits({}, method_sources.values(), mapping)
        return [hit for hit in visible if not prior or hit in previous_hits]

    def render(visible, overflow):
        nonlocal fitted, references, entry_actions
        fitted = {name: list(reasons) for name, reasons in sources.items()}
        offered = original.copy()
        if (detached or focus.get("detached_owners")) and "context" in eligible:
            # A correction has no fresh results, but a retained detached header
            # still identifies the exact argument source until its batch leaves.
            for mapped in focus["parts"]:
                part = mapped.get("original", mapped)
                part = part.get("single_receipt", part)
                if part["kind"] != "result" or not (detached or part["number"] in focus["detached_owners"]):
                    continue
                receipt = frame["results"][part["slot"]]
                if receipt.get("argument_source") and receipt["invocation"] == part.get("invocation"):
                    offered.setdefault("context", eligible["context"])
                    tool_source(fitted, "context", "argument_reader", receipt)
        for name, receipt in renewed.items():
            offered.setdefault(name, eligible[name])
            tool_source(fitted, name, "receipt_action", receipt)
        for name in focus["recent_tools"]:
            grant = retained[name]
            tool_source(fitted, name, "recent_tool", number=grant["number"], invocation=grant["invocation"])
        for name in previous_tail:
            if name in offered and name not in expired and (name in restored or name in returning):
                tool_source(fitted, name, "previous_lookup", number=previous_input["practice_id"])
        if overflow and "exec" in offered:
            tool_source(fitted, "exec", "window")
        if focus.get("memories") and "memory" in offered:
            indexed = dialogue.indexed(focus["memories"])
            offered["memory"] = _schema.memory_reader(offered["memory"], focus["memories"], indexed)
            tool_source(fitted, "memory", "memory_index")
            if indexed:
                tool_source(fitted, "memory", "conversation_index")
        bindings = window.note_bindings(visible)
        # Project the very same complete fragments that will be rendered. A pointer or a
        # duplicate-body reference cannot confer access to a method hidden during fitting.
        if has_methods:
            parts = ([part for part, _ in _messages.visible_fragments(focus)] if focus.get("actions")
                     else focus["parts"])
            hits = method_hits(dict(parts=parts))
        else:
            hits = []
        if hits:
            state["checklist_search_hits"] = hits
        else:
            state.pop("checklist_search_hits", None)
        if bindings:
            offered.setdefault("checklist", catalog["checklist"])
            for binding in bindings:
                tool_source(fitted, "checklist", "checklist_index", index=binding["index"])
        for name in focus["selected_tools"]:
            if name not in offered:
                tool_source(fitted, name, selection_kind, search=lookup.get("search"),
                            number=selection_number, candidate=positions.get(name))
        deferred, entry_actions = {}, {}
        flags, menu = recall.tool_facts(selection, offered.values())
        late = set(_inputs.native_tail_tools(offered, fitted))
        for name, spec in offered.items():
            indexed_retry = name == "checklist" and bindings and name in restored
            step_only = (name == "checklist" and frame.get("step_method")
                         and name not in entries and name not in selections and name not in requested)
            explicit = (name in entries
                        or (name in original and name not in selections and not indexed_retry and not step_only))
            actions = (contract.input_policy()["step_actions"] if step_only and not bindings
                       else selections.get(name, ()))
            if name == "context" and any(r["kind"] == "argument_reader" for r in fitted.get(name, ())):
                actions = [*actions, "read"]
            if name in page_actions:
                actions = [*actions, page_actions[name]]
            projected = _schema.disclose(spec, actions, explicit=explicit, lookup=name in late,
                                         discover=flags["tool_search"],
                                         issued=entry_actions, deferred=deferred,
                                         bindings=bindings if name == "checklist" else (), hits=hits)
            if projected is not spec:
                offered[name] = projected
        turn["deferred_actions"] = deferred
        recall.inspection_menu(rec, turn, offered)
        state["checklist_choices"] = bindings
        todo_available = "todo" in offered
        facts["organize"] = todo_available and not facts["reflection"]
        if "checklist" in offered and {"save", "move", "remove"}.intersection(_schema.actions(offered["checklist"])):
            spec = offered["checklist"]
            scope = "private_library" if journal.is_private() else "shared_library"
            offered["checklist"] = dict(spec, desc=spec.get("desc", "") + " " + contract.text("recall", scope))
        retry = current.get("diagnostic", {}).get("confirm_retry")
        if retry and retry["tool"] in offered:
            name = retry["tool"]
            offered[name] = dict(offered[name], confirm_retry=retry["field"])
        top[:] = _schema.ordered(offered, direct, previous)
        if late:
            top.sort(key=lambda spec: spec["name"] in late)
        focus["native_tail_tools"] = _inputs.resident_tail_tools((spec["name"] for spec in top), fitted)
        references, state["tool_directory"] = {}, []
        if flags["tool_search"]:
            references, state["tool_directory"], menu["names"] = tool_directory(
                menu_catalog, offered, fitted, focus["parts"], focus["selected_tools"])
        flags["pending_native" if required else "native"] = True
        if required:
            menu["required_forms"] = _schema.required_forms(required, offered)
        disclosed = [name for name in requested if name in offered and name not in restored]
        facts["disclosed"] = bool(disclosed)
        values["disclosed"] = ", ".join(disclosed)
        sections = contract.assemble({**facts, **flags}, {**values, **menu})
        base = sections["base"]
        rules = base + "\n" + sections["rules"]
        state["fragments"] = sections["fragments"]
        if prompt:
            rules += "\n" + contract.text("recall", "prompt_variant", text=prompt)
        _inputs.project_updates(focus, sections, menu["names"])
        focus["prefix_ends"] = [len(base), len(rules)]
        return rules + "\n" + sections["tools"]

    if extra_note:
        focus["note_variant"] = contract.text("recall", "note_variant", text=extra_note)
    focus["origin"] = (contract.text("user", "handoff", number=state["handoff_from"])
                       if state.get("handoff_from") else contract.text("user", state["origin"]))
    if "diagnostic" in frame:
        diagnostic = current["diagnostic"]
        if diagnostic.get("repeated_suffix"):
            turn["retry_after_repetition"] = diagnostic["repeated_suffix"]
        elif diagnostic.get("truncated"):
            focus["retry_output"] = diagnostic.get("output_tokens", 0)
    await window.fit(ctx, session, focus, turn, "", top, note, render=render, select_memory=deferred_memory)
    if fragments:
        state["entry_notice"] = "" if focus.get("omit_memory_notice") else window._memory_notice(focus, turn)
    if "retained_knowledge" in state:
        state["retained_knowledge"]["shown"] = [row["ref"] for row in focus["knowledge"]]
    turn["retrieval_ms"] = {
        name: {k: row[k] for k in recall.QUERY_TIMINGS if k in row}
        for name, row in (("tools", trace), ("memory", turn.get("memory_lookup")), ("checklists", turn.get("note_lookup")),
                          ("knowledge", turn.get("knowledge_lookup"))) if row}
    for name, part in (("tools_selector", (turn.get("tool_lookup") or {}).get("rerank")),
                       ("notes_selector", (turn.get("note_lookup") or {}).get("rerank")),
                       ("memory_selector", (turn.get("memory_lookup") or {}).get("rerank")),
                       ("knowledge_selector", (turn.get("knowledge_lookup") or {}).get("rerank"))):
        if part and "elapsed_ms" in part:
            turn["retrieval_ms"][name] = dict(elapsed_ms=part["elapsed_ms"])
    # Commit exactly the last fitted projection. References never enter validation.
    origin = tool_origins(ctx, top, fitted)
    actions = [op["name"] for op in top]
    turn.update(request=number, offered=list(origin), tool_sources=origin, operation_names=actions,
                issued_entries=entry_actions,
                tool_references=tool_origins(ctx, [menu_catalog[name] for name in references], references),
                deferred_tools=[name for name in menu_catalog if name not in origin])
    if trace is not None:
        save_suggestions(ctx, rec, session, turn, trace)
    turn["command_revisions"] = {op["name"]: op["binding"]["revision"] for op in top
                                 if op.get("module") == "project_command"}
    turn["mcp_revisions"] = {op["name"]: op["mcp"]["revision"] for op in top if op.get("mcp")}
    request = dict(focus["request"])
    if turn["window"].get("output_tokens"):
        request["output_tokens"] = turn["window"]["output_tokens"]
    state.update(channel="native",
                 prompt_override=bool(prompt), note_override=bool(extra_note and extra_note in turn.get("inserted_note", "")))
    turn["input_map"] = dict(first=number, parts=focus["mapped_parts"], short_input=bool(focus.get("short_input")),
                             **focus.get("message_map", {}), **focus["system_map"], state=state)
    if has_methods and method_hits(turn["input_map"]) != state.get("checklist_search_hits", []):
        raise graph.Gap(contract.text("input_errors", "checklist"))
    _inputs.check_request(turn, request)
    frame["schema_order"] = actions
    frames.save_history(ctx, turn, focus)
    if fragments:
        recall.save_entry_quotes(ctx, focus, turn)
    recall.record(ctx, turn, request)
    rec["sources"][f"input/{number}"] = window.archive(ctx, text)
    frames.transition(frame, "request", practice=number)
    return request


def remaining(rec):
    completed = rec["meta"].get("successful", [])
    return [op for op in frames.requirements(rec["meta"]) if op not in completed]


def request_action(scope, name, action):
    choices = scope.setdefault("action_requests", [])
    key = dict(name=name, action=action)
    if key not in choices:
        choices.append(key)


async def search(ctx, frame, session, args, invocation, *, shown=()):
    if set(args) != {"query", "collection"} or not isinstance(args.get("query"), str):
        raise graph.Gap(contract.text("search", "request"))
    target = args["query"].strip()
    collection = args["collection"]
    _, choices = _schema.operation_choices("means", session["controls"]["means"])
    if not target or collection not in choices:
        raise graph.Gap(contract.text("search", "query"))
    if collection == "knowledge":
        evidence = {}
        returned = await _knowledge.lookup(ctx, _knowledge.read(ctx, session["project"]), target, evidence=evidence)
        session["knowledge_result"] = evidence
        return returned
    catalog = session["catalog"]
    lookup = _tool_search.eligible(session) if collection != "checklists" else catalog

    def display(spec):
        # Only the issuing decision's guide can describe its temporary Memory reader.
        # Direct lookup, edits and paging use the registered definition.
        if spec["name"] == "memory" and shown:
            return _schema.memory_reader(spec, shown, dialogue.indexed(shown))
        return spec

    def selected(name, action):
        session["disclosed_actions"] = [dict(name=name, action=action)]
        session["offered_by_lookup"] = [name]
        if f"{name}.{action}" == contract.completion_policy()["collection"]:
            return contract.text("disclosure", "method_required")
        return contract.text("disclosure", "selected", name=name, action=action)

    if collection == "tools" and target not in lookup:
        # Only a complete qualified name can select a specific operation.
        name, dot, action = target.rpartition(".")
        if dot and (variants := _schema.actions(lookup.get(name, {}))) and (
                action in variants or re.fullmatch(r"[\w-]+", action)):
            if action not in variants:
                raise graph.Gap(contract.text("disclosure", "missing", name=name, action=action, actions=", ".join(variants)))
            return selected(name, action)
    if collection == "manual":
        parts = target.split(maxsplit=1)
        if len(parts) == 1 and target not in lookup:
            name, dot, action = target.rpartition(".")
            if dot and name in lookup and _schema.actions(lookup[name]):
                parts = [name, action]
        spec = lookup.get(parts[0])
        if not spec:
            raise graph.Gap(contract.text("search", "unknown", target=target))
        action = parts[1] if len(parts) == 2 else None
        text = recall.manual(display(spec), action)
        if action in _schema.actions(spec):
            text += "\n" + selected(parts[0], action)
        return text
    if collection == "tools" and target == "*":
        return recall.catalog_summary(ctx, session)
    trace = {}
    matches = await recall.candidates(ctx, list(lookup.values()), target, trace, collection)
    names = [t["name"] for t in matches]
    trace["retrieval"]["offered"] = names
    info = _tool_search.record_search(ctx, session, trace["retrieval"], session["search_id"], invocation)
    if names:
        session["offered_by_lookup"] = names
    if collection == "tools" and matches:
        return recall.tool_matches(ctx, target, matches, info)
    return dict(query=target, executed=False, available=names, **info)


async def run_operation(operation, session):
    """A raised demand can lose its response after a write. Keep its traceback out of the model input."""
    try:
        result = await operation
    except journal.WriteError:
        raise
    except Exception as exc:
        code = type(exc).__name__
        result = dict(ok=False, outcome_unknown=True, exception_type=code, error=str(exc))
    if isinstance(result, dict) and result.get("outcome_unknown") and result.get("exception_type"):
        session["execution_record"] = result
        return dict(ok=False, outcome_unknown=True, code=result["exception_type"], error=contract.text("invoke", "unconfirmed"))
    return result


async def invoke(ctx, rec, frame, session, item, invocation):
    name, args = item["name"], deepcopy(item["arguments"])
    if name == "means":
        owner = recall.decision_record(rec, session["practice_id"])
        return await search(ctx, frame, session, args, invocation, shown=_inputs.memory_bindings(owner).get("shown", ()))
    if name == "publish" and name in session["controls"]:
        source = contract.text("decision_text", "source_lines" if "lines" in args else
                               "source_text" if "text" in args else "source_workspace")
        if "lines" in args:
            args["text"] = "\n".join(args.pop("lines"))
        request = dict(project=rec["project"], ticket=rec["ticket"], **args)
        saved = await run_operation(contract.run("todo-publish", request), session)
        if "execution_record" in session:
            return saved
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
    if name == "memory":
        action = args.pop("action")
        if action == "conversation":
            if "indexed" in args:
                owner = practice_by_id(rec, session["practice_id"])
                return dialogue.read_index(rec, _inputs.memory_bindings(owner).get("shown", ()), args)
            return await recall.conversation(ctx, rec, args, session=session)
        if action == "read":
            return await recall.archive_page(ctx, rec, args, session, assignment=frame["input"])
        if action == "find":
            return await recall.find_memory(ctx, rec, args, session)
        if action == "search" and not args["query"].strip():
            raise graph.Gap(contract.text("lookup", "query"))
        if action in ("search", "browse"):
            return await recall.lookup(ctx, rec, args, session, invocation)
        raise graph.Gap(contract.text("invoke", "unavailable", item_name=name))
    if name not in session["catalog"]:
        raise graph.Gap(contract.text("invoke", "unavailable", item_name=name))
    if name not in session.get("offered", frame["available"]):
        raise graph.Gap(contract.text("invoke", "outside", item_name=name))
    if name == "ticket_read_doc" and args.get("action") == "read" and "limit" not in args:
        capacity = window.model_config(ctx, session).get("context_length")
        if capacity:
            params = session["catalog"][name]["params"]
            minimum = next(p["minimum"] for p in params if p["name"] == "limit")
            args["limit"] = max(minimum, (capacity - contract.output_reserve(capacity)) // policy.context.reader_divisor)
    spec = session["catalog"][name]
    if spec.get("mcp"):
        args = _flat.remote(spec["input_schema"], args)
    value = await run_operation(contract.run("todo-operation", dict(name=name, args=args, session=session)), session)
    if "execution_record" in session:
        return value
    if name == "ticket_read_doc" and isinstance(value, dict):
        if value.get("ok") is False:
            session["execution_record"] = value
        return recall.public_result(item, value)
    return value


def repeated_tail(text):
    """Find the longest exact periodic suffix of a cut-off generation in linear time."""
    return periodic_suffix(text, policy.context.repetition_count)


def rejection(turn, reason, *, truncated=False):
    number = turn["practice_id"]
    tokens = (turn.get("usage") or {}).get("completion_tokens") or 0
    if "period_tokens" in turn.get("repeated_suffix", {}):
        return dict(number=number, text=reason, output_tokens=tokens, truncated=False,
                    intercepted=True, repeated_suffix=turn["repeated_suffix"])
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
    # A rejected batch grants forms only to its own correction. A later attempt
    # can name the same form even when it was already visible in this request.
    for choice in turn.get("requested_actions", ()):
        request_action(diagnostic, **choice)
    for item in turn.get("tool_calls") or ():
        fn = item.get("function") if isinstance(item, dict) else None
        name = fn.get("name") if isinstance(fn, dict) else None
        if not isinstance(name, str) or not name:
            continue
        if name not in turn.get("offered", ()):
            requested[name] = None
        # Only a rejected visible index can preserve its binding. An unbound
        # operation can request discovery but never manufacture an ID choice.
        args = formatting._submitted_arguments(fn, name)
        action = args.get("action")
        if (name == "checklist" and action in ("open", "run") and "index" in args
                and not args.keys() & {"checklist_id", "revision", "path"}):
            continue
        if isinstance(action, str):
            request_action(diagnostic, name, action)
    if requested:
        diagnostic["requested_tools"] = list(requested)
    if turn.get("format_error"):
        diagnostic["format_error"] = True
    if turn.get("provider_error") == "ollama_tool_parse":
        diagnostic["text"] = contract.text("rejection", "parse_failure")
        diagnostic["provider_input"] = reason
    elif turn.get("tool_calls"):
        submitted = []
        for call_item in turn["tool_calls"]:
            fn = call_item.get("function") if isinstance(call_item, dict) else None
            if not isinstance(fn, dict):
                submitted.append(None)
                continue
            submitted.append({key: fn[key] for key in ("name", "arguments") if key in fn})
        diagnostic["submitted"] = contract.codec().dumps(submitted, ensure_ascii=False, separators=(",", ":"))
    elif turn.get("format_error"):
        diagnostic["submitted"] = turn["messages"][-1].get("content") or ""
        diagnostic["submitted_text"] = True
    if truncated and turn.get("repeated_suffix"):
        diagnostic["repeated_suffix"] = turn["repeated_suffix"]
    return diagnostic


def decision_payload(turn):
    message = turn["messages"][-1]
    functions = [item.get("function", item) if isinstance(item, dict) else item
                 for item in message.get("tool_calls") or []]
    if message.get("finish") in ("intercepted", "length") and not message.get("content") and not functions:
        # No public decision exists. Only observed decoder tokens can identify a repeat.
        if not turn.get("generation_digest"):
            return None
        return message["finish"], turn["generation_digest"]
    return (turn.get("provider_error"), turn.get("parser_digest"), message.get("finish"), message.get("content"),
            contract.codec().dumps(functions, sort_keys=True))


def bind_checklist(item, turn):
    args = item["arguments"]
    if item["name"] != "checklist":
        return item
    state = turn.get("input_map", {}).get("state", {})
    choices = state.get("checklist_choices", [])
    if "index" not in args:
        if args.get("action") not in ("open", "run") or "checklist_id" not in args:
            return item
        addresses = _schema.checklist_addresses(state.get("checklist_search_hits", ()))
        revision = addresses.get(args["checklist_id"])
        if not revision:
            raise graph.Gap(contract.text("recall", "invalid_method"))
        if args.get("revision", revision) != revision or "path" in args:
            raise graph.Gap(contract.text("recall", "conflicting_revision"))
        # Bind only the execution copy. The paired call keeps the submitted arguments.
        return dict(item, arguments=dict(args, revision=revision))
    index = args["index"]
    selected = [b for b in choices if b["index"] == index]
    if (type(index) is not int or len(selected) != 1 or args.get("action") not in ("open", "run")
            or args.keys() & {"checklist_id", "path", "revision"}):
        raise graph.Gap(contract.text("recall", "invalid_index"))
    bound = dict(args, checklist_id=selected[0]["id"], revision=selected[0]["revision"])
    del bound["index"]
    return dict(item, arguments=bound)


def check_scope(frame, name):
    if name == native_batch().final and not _inputs.is_root(frame):
        raise graph.Gap(contract.text("validate", "root_only_close"))


def native_validation(ctx, frame, turn, tools, calls, session):
    if not session:
        return tools
    eligible = _tool_search.eligible(session)
    if turn.get("input_map", {}).get("state", {}).get("pending_operations"):
        for name in contract.completion_policy()["terminal"]:
            eligible.pop(name, None)
    seen = frame.setdefault("disclosed_contracts", {})
    variable = contract.input_policy()["variable_schemas"]
    visible = {row["function"]["name"] for row in tools}
    for name in visible:
        if name in eligible and name not in variable and name not in turn.get("deferred_actions", {}):
            seen[name] = _tool_search.signature(ctx, eligible[name])
    reused = {}
    for call in calls:
        fn = call.get("function") if isinstance(call, dict) else None
        name = fn.get("name") if isinstance(fn, dict) else None
        check_scope(frame, formatting._name(name, visible))
        if not isinstance(name, str) or name in visible or name not in eligible or name not in seen:
            continue
        spec = eligible[name]
        if name in variable or seen[name] != _tool_search.signature(ctx, spec):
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


def _record_visible_receipts(rec, turn, messages):
    """Bind large original results only to an answered request that actually contained them."""
    mapping = turn.get("input_map", {})
    first = 2 if mapping.get("system_split") else 1
    for index, message in enumerate(messages):
        key = f"messages.{index}.{message['role']}"
        parts = mapping.get("parts", ()) if index == first else mapping.get("message_parts", {}).get(key, ())
        start = 0
        for part in parts:
            offset = start + part.get("prefix", 0)
            start += part["length"]
            size = start - part.get("suffix", 0) - offset
            if (part["kind"] not in ("result", "evidence") or part.get("archived") or not part.get("invocation")
                    or not part.get("number") or (size <= policy.recall.receipt_source_chars and part.get("name") != "means")):
                continue
            owner = practice_by_id(rec, part["number"])
            receipt = owner.get("observations", {}).get(part["invocation"])
            if (receipt and receipt["ref"]["chars"] == size
                    and (size > policy.recall.receipt_source_chars or receipt.get("operation") == "means.knowledge")):
                visible = dict(request=turn["input_ref"], message=index, offset=offset)
                receipt.setdefault("recall_preview", {}).setdefault("visible", visible)


def interpret(ctx, rec, turn, result, request, session=None):
    number = turn["practice_id"]
    frame = rec["stack"][-1]
    if rec.get("in_flight", {}).get("practice_id") != number or not frames.pending_request(frame, number):
        raise graph.Gap(contract.text("interpret", "mismatch"))
    if ("input_map" in turn or "handoff_from" in frame or "handoff_from" in turn) and not frames.same_handoff_source(turn, frame):
        raise graph.Gap(contract.text("journal_errors", "handoff", number=number))
    turn["responded_at"] = contract.timestamp()
    if turn.get("main_status") == "answered":
        _record_visible_receipts(rec, turn, request["messages"])
    if result.get("wire"):
        if result["wire"].get("inference"):
            turn["inference"] = result["wire"]["inference"]
        if not journal.is_private():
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
        turn["parser_digest"] = result.get("parser_digest")
    elif result.get("finish") not in ("tool_calls", "stop", "length", "intercepted"):
        raise graph.Gap(contract.text("interpret", "invalid"))
    truncated = False
    repeated_briefs = None
    successor = None
    confirm_retry = None
    rejected_at = None
    try:
        if invalid_text:
            raise graph.Gap(invalid_text)
        if turn.get("provider_error") == "ollama_tool_parse":
            raise graph.Gap(result.get("error") or contract.text("rejection", "parse_failure"))
        if result.get("finish") == "intercepted":
            event = result["interruption"]
            if isinstance(event, str):
                raise graph.Gap(event)
            if not isinstance(event, dict) or event.get("kind") not in ("reasoning_repetition", "tool_repetition"):
                raise graph.Gap(contract.text("interpret", "incomplete"))
            counts = {k: event[k] for k in ("period_tokens", "copies", "generated_tokens")}
            turn["repeated_suffix"] = counts
            if event.get("digest"):
                turn["generation_digest"] = event["digest"]
            raise graph.Gap(contract.text("rejection", event["kind"], **counts))
        if result.get("finish") == "length":
            truncated = True
            if not calls and not result.get("content") and result.get("generation_digest"):
                turn["generation_digest"] = result["generation_digest"]
            raise graph.Gap(contract.text("diagnostics", "length"))
        tools = native_validation(ctx, frame, turn, request["tools"], calls, session)
        items, text = formatting.decision(result, dict(request, tools=tools), turn)
        if items:
            retry = frames.retry_offer(frame, session)
            retry_fields = {}
            confirmed = False
            for index, item in enumerate(items, 1):
                rejected_at = index - 1
                name = item["name"]
                if retry and name == retry["tool"] and retry["field"] in item["arguments"]:
                    item["arguments"] = dict(item["arguments"])
                    value = item["arguments"].pop(retry["field"])
                    retry_fields[str(index - 1)] = {retry["field"]: value}
                    confirmed = value is True
                spec = (session or {}).get("catalog", {}).get(name, {})
                if spec.get("mcp"):
                    try:
                        _flat.remote(spec["input_schema"], item["arguments"])
                    except ValueError as exc:
                        turn["format_error"] = True
                        raise graph.Gap(f"call[{index}].{name}.arguments: {exc}") from exc
                bind_checklist(item, turn)
            for index, item in enumerate(items):
                rejected_at = index
                items[index] = recall.bind_memory(ctx, turn, item, session)
            rejected_at = None
            if turn.get("page_from"):
                items = frames.bind_page(items, turn, frame, request["tools"])
            for index, item in enumerate(items):
                if item["name"] not in ("todo", "done"):
                    item["submission_index"] = index
            done, children, groups = frames.schedule(items)
            if len(items) == 1 and not children and not done and session:
                item = items[0]
                spec = _tool_search.eligible(session).get(item["name"])
                target = frames.repeat_confirmation(frame, item, spec)
                if target:
                    if not confirmed or retry != target:
                        confirm_retry = target
                        raise graph.Gap(contract.text("validate", "confirm_retry", **target))
                    turn["retry_of"] = target["last"]
            if children:
                repeated_briefs = frames.unchanged_handoffs(journal.active_frames(rec["stack"]), children)
                if repeated_briefs:
                    raise graph.Gap(handoff_notice(repeated_briefs))
                if children[0].get(native_batch().handoff):
                    successor = frames.successor(frame, children[0], number)
        else:
            done = dict(input=text)
        if done and "append_full_output" in done:
            exact = frames.copy_receipt(ctx, frame, done["append_full_output"])
            turn["copied_receipt"] = done["append_full_output"]
            done = dict(done, authored_chars=len(done["input"]), input=done["input"] + "\n" + exact)
        if done and len(rec["stack"]) == 1:
            frames.check_completion(remaining(rec))
    except graph.Gap as exc:
        previous = frame.get("diagnostic", {}).get("number")
        if previous and not (repeated_briefs or confirm_retry) and rec.get("practices"):
            prior = practice_by_id(rec, previous)
            if (prior.get("status") == "rejected" and prior.get("messages")
                    and (not turn.get("provider_error") or turn.get("parser_digest"))
                    and (submitted := decision_payload(turn)) is not None and decision_payload(prior) == submitted):
                turn["repeated_rejection"] = previous
                key = "repeated_incomplete" if turn.get("generation_digest") else "repeated_invalid"
                raise graph.Gap(contract.text("invoke", key, reason=str(exc))) from exc
        frames.transition(frame, "reject", practice=number)
        frame["diagnostic"] = rejection(turn, str(exc), truncated=truncated)
        if confirm_retry:
            frame["diagnostic"]["confirm_retry"] = confirm_retry
        if repeated_briefs:
            frame["diagnostic"]["unchanged_handoffs"] = repeated_briefs
            # Todo positions skip tools. The response belongs to a call in the whole batch.
            positions = [i for i, item in enumerate(items) if item["name"] == "todo"]
            rejected_at = positions[repeated_briefs[0]-1]
        if rejected_at is not None:
            frame["diagnostic"]["rejected_at"] = rejected_at
        turn.update(operation="rejected", status="rejected", error=str(exc))
        if result.get("reasoning_blocks") and _messages.rejected_actions(frame["diagnostic"], turn):
            frames.save_reasoning(ctx, frame["diagnostic"], turn, result, session)
    else:
        if done:
            # A journal read can fail. Leave the request retryable until its entire return is available.
            receipts = frames.return_evidence(frame, number, lambda n: recall.decision_record(rec, n))
        frame.pop("diagnostic", None)
        frame.pop("action_requests", None)
        frame.pop("registrations", None)
        frame["available"] = {}
        if items and not done and successor is None:
            frame.setdefault("submissions", []).append(dict(
                number=number, ids=[str(call.get("id") or "") for call in calls],
                content=(result.get("content") or "") if result.get("tool_calls") else "",
                assignments=[op["arguments"] for op in items if op["name"] == "todo"]))
            frames.save_reasoning(ctx, frame["submissions"][-1], turn, result, session)
            if retry_fields:
                frame["submissions"][-1]["retry_fields"] = retry_fields
            issued = turn.get("issued_entries", {})
            submitted = {item["name"]: issued[item["name"]] for item in items if item["name"] in issued}
            if submitted:
                frame["submissions"][-1]["entry_actions"] = submitted
        if done:
            if calls:
                turn["return_text"] = done["input"][:done.get("authored_chars")]
            turn.update(tool="done" if calls else "", operation="done" if calls else "text")
            frames.transition(frame, "done", practice=number)
            finish(ctx, rec, frame, turn, done, receipts=receipts)
        elif successor is not None:
            frames.transition(frame, "handoff", practice=number, successor=successor["todo_id"])
            turn.update(tool="todo", operation="todo.handoff", handoff=successor["todo_id"], status="done",
                        handoff_evidence=frames.evidence(frame))
            rec["stack"].pop()
            rec["stack"].append(successor)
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


def delivery_record(ctx, rec, frame, number, invocation, output, *, evidence=None):
    if evidence is None:
        evidence = frames.return_evidence(frame, number, lambda n: recall.decision_record(rec, n))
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


def finish(ctx, rec, frame, turn, args, *, receipts=None):
    number = turn["practice_id"]
    invocation = frames.return_invocation(number, frame["path"])
    output = args["input"]
    deliver = len(rec["stack"]) == 1 or args.get("deliver", False)
    if receipts is None:
        receipts = frames.return_evidence(frame, number, lambda n: recall.decision_record(rec, n))
    if deliver:
        message = delivery_record(ctx, rec, frame, number, invocation, output, evidence=receipts)
    if len(rec["stack"]) > 1:
        parent = rec["stack"][-2]
        frame["delivered"] = deliver
        turn["return_to"] = frames.collect(ctx, parent, frame["destination"], number, window.archive(ctx, output), frame,
                                           authored_chars=args.get("authored_chars"), receipts=receipts)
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
    invocation = frames.collection_slot(parent, frame)
    if rec.get("pending_tool"):
        raise graph.Gap(contract.text("execute_slot", "mismatch"))
    text = frames.checklist_output(ctx, frame)
    catalog = {"checklist": dict(returns=dict(run=run["guidance"]))}
    if run["context_reader"]:
        catalog["context"] = {}
    receive_slot(ctx, rec, parent, dict(catalog=catalog, controls={}), invocation,
                 dict(ok=True, text=text), run["started"], collection=frame, on_receipt=on_receipt)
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
    elif frame.get("handoff_from"):
        kind = "handoff"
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
                todo=frames.todo_identity(frame))
    if frame["caller"]:
        turn["caller"] = frame["caller"]
    if frame.get("handoff_from"):
        turn["handoff_from"] = frame["handoff_from"]
    turn["dependencies"] = frames.dependencies(frame)
    if frame.get("previous"):
        turn["previous_in_frame"] = frame["previous"]
    return turn


async def dispatch_slot(ctx, rec, frame, policy):
    """Resolve the operation once, including a delayed slot restored after its child."""
    if rec.get("pending_tool"):
        raise graph.Gap(contract.text("dispatch", "occupied"))
    session = await environment(ctx, rec, policy, frames.tool_owner(frame), frame)
    if not frame["caller"] and remaining(rec):
        for terminal in contract.completion_policy()["terminal"]:
            session["catalog"].pop(terminal, None)
            session["controls"].pop(terminal, None)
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
        check_scope(frame, name)
        if name == native_batch().final:
            frames.check_completion(remaining(rec))
        with journal.record_recall(owner):
            value = await invoke(ctx, rec, frame, session, bind_checklist(item, owner), invocation)
        if collection and value.get("ok"):
            batch = frames.checklist_batch(frame, item, value, session, began)
            rec["stack"].append(batch)
            rec.pop("pending_tool")
            return None
    except journal.WriteError:
        raise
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
    if name == native_batch().final and ticket_path is not None and _inputs.is_root(frame):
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
    knowledge = session.pop("knowledge_result", None)
    if ok and receipt["operation"] == "means.knowledge" and knowledge:
        receipt["attributes"] = dict(matched=knowledge["matched"])
    if (ok and name == "memory" and isinstance(value, dict)
            and value.get("matches") == [] and not value.get("vector_error") and not value.get("user_leads")):
        receipt["attributes"] = dict(matched=False)
    if receipt.get("cursor") and name in session["catalog"]:
        frame["available"].setdefault(name, number)
    if contract.outcome(receipt) is True and name == "publish" and name in session["controls"]:
        receipt.update(contract.publication(dict(receipt, file=value["file"]), value))
        if attachment := session.get("attachments", {}).pop(invocation, None):
            receipt["attachment"] = attachment
    if ok and isinstance(value, dict) and name in ("means", "checklist"):
        hits = recall.method_receipt(receipt["operation"], value, contract.input_policy()["receipt_fields"].get(name))
        if hits:
            receipt["checklist_hits"] = hits
    if ok and session.get("offered_by_lookup"):
        receipt["offered"] = session.pop("offered_by_lookup")
        if receipt["operation"] == "means.tools" and not session.get("disclosed_actions"):
            eligible = _tool_search.eligible(session)
            receipt["lookup_contracts"] = {tool: _tool_search.signature(ctx, eligible[tool]) for tool in receipt["offered"]}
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
    frames.failure_run(frame, owner, spec, value)
    if ok and receipt["operation"] == "means.knowledge" and knowledge and knowledge.get("sources"):
        receipt.setdefault("recall_preview", {})["knowledge"] = dict(
            digest=receipt["ref"]["digest"], sources=knowledge["sources"])
    detail = (recall.result_guidance(spec, receipt["operation"], value) if ok
              else recall.failure_details(ctx, item, spec, value))
    if receipt.get("workspace_files") and "publish" in session["controls"]:
        detail = contract.text("project_command", "workspace_files")
    receipt["detail"] = detail or ""
    if detail:
        receipt["header"] += "\n" + detail
    if "search_id" in session and contract.search_key(session['search_id']) in rec["sources"]:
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
    if not meta.get("recovery") or rec.get("pending_tool") or rec.get("in_flight") or not rec.get("stack"):
        return
    frame = rec["stack"][-1]
    events = frame["events"]
    if (frame["state"] == "blocked" and events
            and frames.recorded(events[-1], "preparing", "block", "blocked", invocation=None)
            and released):
        frames.transition(frame, "retry_prepare")
        meta.pop("resume_request", None)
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
        frame.update(previous=number, diagnostic=rejection(turn, contract.text("diagnostics", "length"), truncated=True))
    elif released and meta["practice_seq"] == number:
        journal.restore_grants(frame, journal.prepared(rec.log, turn)["preparation"])
        frames.transition(frame, "retry_request", practice=number)
        if turn.get("provider_error") in ("ollama_stream_error", "ollama_tool_parse"):
            frame.update(previous=number, diagnostic=dict(number=number,
                         text=contract.text("rejection", "provider_interruption"), provider_input=turn["error"]))
    else:
        return
    meta.pop("resume_request", None)
    meta.pop("recovery")
    return True


def unanswered(turn):
    return not any(turn.get(key) for key in ("executed", "delivery", "dispatch", "handoff", "observations", "return_to"))


async def run_serial(ctx, payload, before, policy):
    from . import _checkpoint, _runner

    started = call(ctx, "clock.now")["ts"]
    with recall.run_queries(lambda: ctx.runtime.cancelled(before["id"], started)):
        async with journal.Writer() as writer:
            rec, _ = _checkpoint.open_session(ctx, before)
            writer.archive_id = rec.log.uid
            if not journal.can_wake(rec, retried=resume_truncated(rec)):
                return dict(ok=True, rec=before, skipped="blocked")
            initialize(ctx, rec)
            live = _runner.Live(ctx, payload, before, writer, started)
            await _runner.run(ctx, rec, policy, payload.get("ticket_path"), live=live)
            return dict(ok=True, rec=live.before)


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
        except journal.WriteError:
            ctx.runtime.cancel_index(payload["id"])
            raise
        finally:
            if lease is not None and hasattr(cluster, "release"):
                try:
                    cluster.release(payload["id"], lease.get("token"))
                except Exception:  # noqa: BLE001
                    logging.getLogger(__name__).exception("Could not release the execution lease for %s",
                                                          payload["id"])
