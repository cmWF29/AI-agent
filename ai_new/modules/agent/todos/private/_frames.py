"""One frame per executing Todo. Siblings share a caller, never a conversation."""

from hive_policy import policy

from . import _context as window
from . import _contract as contract, _schema
from . import _graph as graph
from . import _format as formatting
from ._summary import fingerprint
from . import _tool_labels as tool_labels


def transition(frame, event, **details):
    state = frame["state"]
    target = contract.transitions().get(state, {}).get(event)
    if not target:
        label = frame["path"] or contract.text("transition", "root")
        raise graph.Gap(contract.text("transition", "invalid", event=event, state=state, value=label))
    frame["events"].append(dict(state=state, event=event, target=target, **details))
    if target == "preparing":
        frame["prepared_by"] = event
    frame["state"] = target
    return target


def take_events(frame, turn):
    turn["transitions"], frame["events"] = frame["events"], []


def recorded(event, source, name, target, **details):
    """Use the declared edge for a persisted wait as well as for the live transition."""
    return (isinstance(event, dict) and event.get("state") == source and event.get("event") == name
            and event.get("target") == target == contract.transitions().get(source, {}).get(name)
            and all(event.get(key) == value for key, value in details.items()))


def pending_request(frame, number):
    events = frame.get("events")
    return bool(frame.get("state") == "waiting_model" and events and not frame.get("waiting")
                and recorded(events[-1], "preparing", "request", frame["state"], practice=number))


def rewind_request(frame, number):
    """Undo only the owned, unconsumed request before rebuilding that decision."""
    if not pending_request(frame, number):
        raise graph.Gap(contract.text("interpret", "mismatch"))
    frame["state"] = frame["events"].pop()["state"]


def block(rec):
    if rec.get("stack"):
        frame = rec["stack"][-1]
        if "block" in contract.transitions().get(frame.get("state"), {}):
            transition(frame, "block", invocation=frame.get("waiting"))


def operation(item, spec):
    name, args = item["name"], item["arguments"]
    aliases = contract.completion_policy()["receipt_names"]
    if name in aliases:
        return aliases[name]
    key, choices = _schema.operation_choices(name, spec)
    action = args.get(key)
    if isinstance(action, str) and action in choices:
        return name + "." + action
    return name


def tool_owner(frame):
    return frame["local_owner"] if "local_owner" in frame else frame["caller"]


def slot_identity(frame, index):
    path = frame["path"] + "/" + str(index)
    return path, str(tool_owner(frame)) + ("/tool" if "local_groups" in frame else "") + path


def _tool_event(name):
    return name if contract.transitions()["slots"].get(name) == "waiting_tool" else "tool"


def _slot_binding(name, invocation, operation, call_fingerprint):
    return fingerprint([name, invocation, operation, call_fingerprint])


def tool_dispatch(event, name, invocation, operation, call_fingerprint):
    return (recorded(event, "slots", _tool_event(name), "waiting_tool", invocation=invocation, operation=operation)
            and bool(call_fingerprint)
            and event.get("binding") == _slot_binding(name, invocation, operation, call_fingerprint))


def dispatch(frame, catalog=None):
    index = len(frame["results"])
    if frame["state"] != "slots" or frame.get("waiting") or index >= len(frame["tools"]):
        raise graph.Gap(contract.text("dispatch", "occupied"))
    item = frame["tools"][index]
    name = item["name"]
    path, invocation = slot_identity(frame, index)
    identity = operation(item, (catalog or {}).get(name) or {})
    transition(frame, _tool_event(name), invocation=invocation, operation=identity,
               binding=_slot_binding(name, invocation, identity, fingerprint(item)))
    frame["waiting"] = invocation
    return item, path, invocation


def qualified_actions(spec, catalog=None):
    name = spec["name"]
    _, actions = _schema.operation_choices(name, spec, catalog)
    return [name + "." + action for action in actions]


def available_requirements(catalog):
    policy = contract.completion_policy()
    available = set()
    for name, spec in catalog.items():
        if name not in policy["terminal"]:
            available.add(policy["receipt_names"].get(name, name))
            if spec:
                available.update(qualified_actions(spec, catalog))
    if policy["accepted_batch"] in available:
        available.update(policy["returned_roles"].values())
    return sorted(available)


def requirements(bindings, catalog=None):
    names = bindings.get("before_done", [])
    if not isinstance(names, list) or any(not isinstance(n, str) or not n.strip() for n in names):
        raise ValueError(contract.text("requirements", "list"))
    required = list(dict.fromkeys(n.strip() for n in names))
    if catalog is not None:
        available = available_requirements(catalog)
        unknown = [n for n in required if n not in available]
        if unknown:
            raise ValueError(contract.text("requirements", "unavailable", names=", ".join(unknown)))
    return required


def check_completion(pending):
    if pending:
        raise graph.Gap(contract.text("interpret", "required") + ", ".join(pending))


def duplicate_call(seen, item, location, note=None, codec=None, template=None):
    key = (item["name"], (codec or contract.codec()).dumps(item["arguments"], sort_keys=True, separators=(",", ":")))
    if key not in seen:
        seen.clear()
    earlier = seen.setdefault(key, location)
    if earlier != location:
        message = (template or contract.template("diagnostics", "duplicate")).substitute(
            location=location, earlier=earlier, operation=item["name"])
        return message + "\n" + (note or contract.text("diagnostics", "repeat"))


def validate(children):
    for i, args in enumerate(children, 1):
        label = contract.text("decision_text", "todo", position=i)
        refs = args.get("receive", [])
        if not isinstance(refs, list):
            raise graph.Gap(contract.text("validate", "receive", label=label))
        for k in refs:
            if type(k) is int and 1 <= k < i:
                continue
            reason = (contract.text("validate", "self_reference") if k == i and type(k) is int else
                      contract.text("validate", "later") if type(k) is int and k > i else
                      contract.text("validate", "position"))
            allowed = contract.text("validate", "earlier", value=i - 1) if i > 1 else contract.text("validate", "first")
            raise graph.Gap(contract.text("validate", "invalid_reference", label=label, k=f'{k!r}', reason=reason, allowed=allowed))


def schedule(items):
    """Group consecutive calls by the number of preceding delegates."""
    children = []
    groups = [[]]
    seen = {}
    for i, item in enumerate(items, 1):
        args = item["arguments"]
        if item["name"] == "ticket_close" and i != len(items):
            raise graph.Gap(contract.text("validate", "close_last"))
        if item["name"] == "done":
            if len(items) != 1:
                raise graph.Gap(contract.text("validate", "exclusive"))
            if not args["input"].strip():
                raise graph.Gap(contract.text("validate", "invalid_done"))
            return args, [], []
        if item["name"] == "todo":
            children.append(dict(args))
            groups.append([])
            seen.clear()
        else:
            reason = duplicate_call(seen, item, f"call[{i}]")
            if reason:
                raise graph.Gap(reason)
            groups[-1].append(item)
    if children:
        validate(formatting.handoffs(children))
    return None, children, groups


def create(args, caller=None, path="", previous=None):
    calls = args.get("tools", [])
    issued = (previous or {}).get("available", {})
    selected = {call["name"] for call in calls}
    return dict(input=args["input"], authored=args.get("authored"), tools=calls, results=[], caller=caller, path=path,
                available={k: v for k, v in issued.items() if k in selected}, state="slots", events=[], history=[],
                destination=(previous or {}).get("waiting"))


def checklist_batch(parent, item, snapshot, session, started):
    method = snapshot["checklist_id"]
    version = snapshot["revision"]
    steps = snapshot["steps"]
    positions = {step["id"]: i for i, step in enumerate(steps, 1)}
    batch = formatting.handoffs([dict(input=item["arguments"]["input"],
                                      receive=[positions[key] for key in step.get("receive", [])])
                                 for step in steps], shared=True)
    validate(batch)
    labels = []
    for i, (args, step) in enumerate(zip(batch, steps), 1):
        label = step["id"] or contract.text("checklist_run", "root")
        labels.append(label)
        header = contract.text("checklist_run", "scope", caller=tool_owner(parent)) + "\n"
        shared = header + args["input"] + "\n\n"
        instruction, spans = contract.annotated(
            "checklist_run", "assignment", {"step"}, method=method, revision=version, position=i,
            count=len(batch), label=label, step=step["step"])
        args["input"] = shared + instruction
        args["authored"] = [dict(p, start=p["start"] + len(header)) for p in args["authored"]]
        args["authored"].extend(dict(p, start=p["start"] + len(shared)) for p in spans)
    owner = tool_owner(parent)
    path = parent["path"] + "/run/" + str(len(parent["results"]))
    frame = create(dict(input=""), owner, path, parent)
    frame.update(owner=owner, batch=batch, returns=[], checklist_run=dict(
        checklist_id=method, revision=version, step_ids=labels, started=started,
        context_reader="context" in session["catalog"],
        guidance=session["catalog"]["checklist"]["returns"]["run"]),
        todo_id=parent.get("todo_id", f"todo-{owner}") + f"/run-{owner}-{len(parent['results'])}",
        todo_parent=parent.get("todo_id", f"todo-{owner}"), todo_role="run", todo_goal=method)
    transition(frame, "continue_batch", practice=owner, count=len(batch))
    return frame


def checklist_output(ctx, frame):
    run = frame["checklist_run"]
    if len(frame["returns"]) != len(frame["batch"]):
        raise graph.Gap(contract.text("complete", "incomplete"))
    parts = [contract.text("checklist_run", "result", method=run["checklist_id"],
                           revision=run["revision"], count=len(frame["returns"]))]
    for i, (label, reply) in enumerate(zip(run["step_ids"], frame["returns"], strict=True), 1):
        parts.append(contract.text("checklist_run", "reply", position=i, label=label, number=reply["number"]))
        parts.append(window.resolve(ctx, reply["ref"]))
    return "\n".join(parts)


def dispatched_operation(frame, invocation, *, allow_blocked=False):
    events = frame.get("events")
    waiting = frame.get("state") == "waiting_tool"
    if allow_blocked and frame.get("state") == "blocked" and events:
        waiting = recorded(events[-1], "waiting_tool", "block", "blocked", invocation=invocation)
        events = events[:-1]
    issued = events[-1] if events else None
    if not isinstance(issued, dict):
        issued = {}
    index = len(frame["results"])
    _, expected = slot_identity(frame, index)
    operation = issued.get("operation")
    if not isinstance(operation, str) or not operation.strip():
        raise graph.Gap(contract.text("receive", "unbound", invocation=invocation))
    if (expected != invocation or frame.get("waiting") != invocation or not waiting
            or index >= len(frame["tools"])):
        raise graph.Gap(contract.text("receive", "unexpected", invocation=invocation, expected=expected))
    item = frame["tools"][index]
    if not tool_dispatch(issued, item["name"], invocation, operation, fingerprint(item)):
        raise graph.Gap(contract.text("receive", "unexpected", invocation=invocation, expected=expected))
    return operation


def receive(ctx, frame, invocation, name, value, number, ok=True, *, closed=False, sources=None, outcome_unknown=False):
    index = len(frame["results"])
    operation = dispatched_operation(frame, invocation)
    if number != tool_owner(frame) or frame["tools"][index]["name"] != name:
        raise graph.Gap(contract.text("receive", "unexpected", invocation=invocation, expected=frame["waiting"]))
    ref = window.archive(ctx, value)
    dispatch_event = frame["events"][-1]
    transition(frame, "closed" if closed else "result" if ok else "error", invocation=invocation, practice=number)
    frame.pop("waiting")
    item = frame["tools"][index]
    receipt = dict(name=name, operation=operation, number=number, ok=ok, ref=ref, dispatch=dispatch_event,
                   call_fingerprint=fingerprint(item),
                   invocation=invocation, result=index+1)
    if outcome_unknown:
        receipt["outcome_unknown"] = True
    if "local_groups" in frame:
        receipt["after_children"] = len(frame["returns"])
    receipt["header"] = result_header(index, item, receipt, ctx=ctx, sources=sources)
    if item.get("continued_from"):
        receipt["continued_from"] = item["continued_from"]
    frame["results"].append(receipt)


def receipt_state(ctx, frame, spec, value):
    receipt = frame["results"][-1]
    if attributes := contract.result_attributes(receipt, value):
        receipt["attributes"] = attributes
    if receipt["ok"] and (spec or {}).get("binding", {}).get("workspace_files"):
        receipt["workspace_files"] = True
    for prior in reversed(frame["results"][:-1]):
        if (prior["name"] == receipt["name"] and prior["ok"] == receipt["ok"]
                and prior["ref"].get("digest") and prior["ref"]["digest"] == receipt["ref"].get("digest")):
            receipt["repeat_of"] = prior["invocation"]
            break
    key = ((spec or {}).get("returns") or {}).get("cursor")
    receipt["page_reader"] = key in ("offset", "start")
    if not receipt["page_reader"] or not receipt["ok"] or not isinstance(value, dict):
        return
    if not any(p["name"] == key and p["type"] == "integer" for p in spec["params"]):
        return
    args = frame["tools"][len(frame["results"])-1]["arguments"]
    body = value["result"] if isinstance(value.get("result"), dict) else value
    pos = args.get(key, 1 if key == "start" else 0)
    cursor = body.get("next_" + key)
    line_page = receipt["name"] == "archive" and body.get("matched") is True
    if (("keyword" in args and not line_page) or "indexed" in args or body.get("has_more") is False
            or type(pos) is not int or type(cursor) is not int or cursor <= pos):
        return
    receipt["cursor"] = dict(field=key, value=cursor, signature=tool_labels.signature(ctx, spec))


def _last_reader(frame):
    for i in range(len(frame["results"]) - 1, -1, -1):
        row = frame["results"][i]
        if row.get("page_reader", True):
            return i, row
    return None, {}


def page_offer(ctx, frame, operations, turn, catalog):
    _, receipt = _last_reader(frame)
    page = receipt.get("cursor")
    if not page or "next_page" in catalog:
        return None
    reader = next((s for s in operations if s["name"] == receipt["name"]), None)
    retained = reader is None
    if retained:
        reader = catalog.get(receipt["name"])
    if (not reader or (reader.get("returns") or {}).get("cursor") != page["field"]
            or page.get("signature") != tool_labels.signature(ctx, reader)):
        return None
    if retained:
        operations.append(reader)
    fields = dict(reader=receipt["name"], id=receipt["invocation"], **page)
    guidance = contract.text("receipt", "position", **fields)
    params = [dict(p, desc=" ".join(filter(None, [p.get("desc"), guidance])))
              if p["name"] == page["field"] else p for p in reader["params"]]
    operations[operations.index(reader)] = dict(reader, params=params)
    turn["page_from"] = receipt["invocation"]
    return dict(name="next_page", params=[], desc=contract.text("receipt", "next_page", **fields))


def bind_page(items, turn, frame, tools):
    if not turn.get("page_from") or not any(i["name"] == "next_page" for i in items):
        return items
    if not frame["results"] or len(frame["results"]) != len(frame["tools"]):
        raise graph.Gap(contract.text("receipt", "stale_page"))
    index, receipt = _last_reader(frame)
    page = receipt.get("cursor")
    if not page or receipt["invocation"] != turn["page_from"]:
        raise graph.Gap(contract.text("receipt", "stale_page"))
    source = frame["tools"][index]
    if receipt["name"] != source["name"]:
        raise graph.Gap(contract.text("receipt", "stale_page"))
    args = dict(source["arguments"], **{page["field"]: page["value"]})
    call = dict(function=dict(name=source["name"], arguments=args))
    resolved = formatting.parse_native([call], tools, {})[0]
    resolved["continued_from"] = receipt["invocation"]
    return [resolved if item["name"] == "next_page" else item for item in items]


def receipt_notice(frame, turn):
    if not frame["results"]:
        return ""
    receipt = frame["results"][-1]
    key = receipt["invocation"]
    lines = []
    if receipt.get("repeat_of"):
        lines.append(contract.text("receipt", "repeat_status", id=key, name=receipt["name"],
                                   previous=receipt["repeat_of"]))
    if turn.get("page_from"):
        _, reader = _last_reader(frame)
        if reader.get("invocation") == turn["page_from"]:
            lines.append(contract.text("receipt", "page_status", id=reader["invocation"],
                                       reader=reader["name"], **reader["cursor"]))
    return "\n".join(lines)


def child_identity(caller, parent_path, slot):
    path = f"{parent_path}/{slot}"
    return path, f"{caller}{path}"


def return_invocation(number, path):
    return f"{number}{path}/done"


def child(frame):
    index = len(frame["returns"])
    if frame.get("waiting") or index >= len(frame["batch"]):
        raise graph.Gap(contract.text("dispatch", "occupied"))
    path, invocation = child_identity(frame["owner"], frame["path"], index)
    transition(frame, "dispatch", invocation=invocation, slot=index)
    frame["waiting"] = invocation
    args = frame["batch"][index]
    recipient = create(args, frame["owner"], path, frame)
    if "checklist_run" in frame:
        recipient["step_method"] = frame["checklist_run"]["checklist_id"]
        recipient.update(todo_id=frame.get("todo_id", f"todo-{frame['owner']}") + "/step-" + str(index + 1),
                         todo_parent=frame.get("todo_parent"), todo_role="step",
                         todo_goal=frame["checklist_run"]["step_ids"][index], todo_index=index + 1)
    else:
        parent_id = frame.get("todo_id", f"todo-{frame['owner']}")
        goal = args["input"].get("goal") if isinstance(args.get("input"), dict) else None
        for span in args.get("authored") or ():
            if span["field"] == "goal":
                start = span["start"]
                goal = args["input"][start:start + span["length"]]
                break
        recipient.update(todo_id=parent_id + f"/{frame['owner']}-{index + 1}", todo_parent=parent_id,
                         todo_role="child", todo_goal=goal, todo_index=index + 1)
    recipient["received"] = [dict(frame["returns"][k-1], slot=k-1) for k in args.get("receive", [])]
    return recipient


def dependencies(frame):
    events = frame.get("events")
    if events and events[-1]["event"] in ("resume_request", "retry_request"):
        return [dict(source=events[-1]["practice"], kind="retry")]
    previous = frame.get("previous")
    if previous:
        links = [dict(source=previous, kind="retry" if "diagnostic" in frame else "continue")]
        history = frame["history"]
        if history and history[-1]["owner"] == previous:
            links.extend(dict(source=r["number"], kind="return") for r in history[-1]["returns"])
        for receipt in frame["results"]:
            if receipt["number"] == previous:
                links.extend(dict(source=r["number"], kind="return") for r in receipt.get("step_returns", []))
        return links
    if not frame.get("caller"):
        return []
    return [dict(source=frame["caller"], kind="delegate"),
            *(dict(source=r["number"], kind="receive") for r in frame.get("received", []))]


def current_input(frame):
    """Select the batch returning to this Todo before resolving any archived bodies."""
    owner = frame.get("previous")
    if not owner and "diagnostic" not in frame:
        return frame
    if len(frame["tools"]) != len(frame["results"]):
        raise graph.Gap(contract.text("assemble", "unresolved"))
    if "diagnostic" in frame:
        return dict(frame, tools=[], results=[], history=[], submissions=[], received=[])
    batch = [(call, receipt) for call, receipt in zip(frame["tools"], frame["results"])
             if receipt["number"] == owner]
    return dict(frame, tools=[call for call, _ in batch], results=[receipt for _, receipt in batch],
                history=[entry for entry in frame["history"] if entry["owner"] == owner],
                submissions=[entry for entry in frame.get("submissions", []) if entry["number"] == owner],
                received=[])


def _timeline(frame):
    """Interleave local receipts with child returns, including calls from the same model response."""
    results = frame["results"]
    cursor = 0
    for group in frame["history"]:
        for slot, reply in enumerate(group["returns"]):
            while cursor < len(results):
                item = results[cursor]
                if item["number"] > group["owner"]:
                    break
                if item["number"] == group["owner"] and item.get("after_children") != slot:
                    break
                yield cursor, item, None
                cursor += 1
            yield slot, reply, group
    for slot in range(cursor, len(results)):
        yield slot, results[slot], None


def evidence(frame):
    receipts = []
    for _, item, group in _timeline(frame):
        if group is None:
            for reply in item.get("step_returns", []):
                receipts.extend(reply.get("evidence", []))
            receipts.append(item)
        else:
            receipts.extend(item.get("evidence", []))
    return receipts


def copy_receipt(ctx, frame, source):
    for item in evidence(frame):
        if item["invocation"] == source:
            raw = window.resolve(ctx, item["ref"])
            if item["ok"] and item.get("process", item["name"] == "exec"):
                try:
                    result = contract.codec().loads(raw)
                except ValueError:
                    return raw
                if isinstance(result, dict) and isinstance(result.get("out"), str):
                    return result["out"]
            return raw
    raise graph.Gap(contract.text("copy_receipt", "missing"))


def child_slot(parent, destination, child_frame):
    """A delegated result and a restored child must address the same outstanding slot."""
    index = len(parent["returns"])
    path, expected = child_identity(parent["owner"], parent["path"], index)
    events = parent.get("events")
    if (index >= len(parent["batch"]) or destination != expected or parent.get("waiting") != expected
            or parent["state"] != "waiting_child" or not events
            or not recorded(events[-1], "children", "dispatch", "waiting_child", invocation=expected, slot=index)
            or (child_frame is not None and (child_frame.get("destination") != destination
                or child_frame.get("caller") != parent["owner"]
                or child_frame.get("path") != path))):
        raise graph.Gap(contract.text("collect", "unexpected", destination=destination, expected=expected))
    return index


def collection_slot(parent, frame):
    owner = tool_owner(parent)
    path = parent["path"] + "/run/" + str(len(parent["results"]))
    invocation = frame["destination"]
    if (frame.get("owner") != owner or frame["caller"] != owner or frame["path"] != path
            or dispatched_operation(parent, invocation) != contract.completion_policy()["collection"]):
        raise graph.Gap(contract.text("execute_slot", "mismatch"))
    return invocation


def todo_identity(frame):
    return dict(id=frame["todo_id"], parent=frame.get("todo_parent"),
                role=frame.get("todo_role", "child" if frame["path"] else "root"),
                goal=frame.get("todo_goal"), index=frame.get("todo_index", 1))


def validate_stack(stack, pending_tool, revision):
    """Check every open edge before admitting the next model request or tool."""
    for i, frame in enumerate(stack):
        try:
            if i == 0:
                if frame["path"] or frame.get("caller") is not None or frame.get("destination") is not None:
                    raise graph.Gap()
            elif "checklist_run" in frame:
                collection_slot(stack[i - 1], frame)
            else:
                child_slot(stack[i - 1], frame["destination"], frame)
            if i == len(stack) - 1:
                if pending_tool:
                    dispatched_operation(frame, pending_tool, allow_blocked=True)
                elif frame.get("waiting") or frame["state"] in ("waiting_child", "waiting_tool"):
                    raise graph.Gap()
        except (graph.Gap, KeyError, TypeError, IndexError) as exc:
            raise graph.Gap(contract.text("journal_errors", "frame", index=i, revision=revision)) from exc
    if not stack and pending_tool:
        raise graph.Gap(contract.text("journal_errors", "frame", index=0, revision=revision))


def collect(ctx, parent, destination, number, ref, child_frame=None, *, authored_chars=None):
    index = child_slot(parent, destination, child_frame)
    assignment = window.archive(ctx, parent["batch"][index]["input"])
    transition(parent, "child_result", invocation=destination, practice=number)
    parent.pop("waiting")
    row = dict(number=number, ref=ref, invocation=destination, assignment=assignment)
    if parent["batch"][index].get("authored"):
        row["assignment_spans"] = parent["batch"][index]["authored"]
    if authored_chars is not None:
        row["authored_chars"] = authored_chars
    if child_frame:
        row["evidence"] = evidence(child_frame)
        row["delivered"] = bool(child_frame.get("delivered"))
        for receipt in row["evidence"]:
            for name in receipt.get("offered", []):
                parent["available"].setdefault(name, receipt["number"])
    parent["returns"].append(row)
    return dict(caller=parent["owner"], slot=index, path=parent["path"], invocation=destination)


def complete(frame):
    if len(frame["returns"]) != len(frame["batch"]):
        raise graph.Gap(contract.text("complete", "incomplete"))
    transition(frame, "collected", practice=frame["owner"])
    frame["history"].append(dict(owner=frame.pop("owner"), returns=frame.pop("returns")))
    frame.pop("batch")


def result_header(index, item, receipt, *, ctx=None, sources=None):
    status = contract.receipt_status(receipt)
    args = item["arguments"]
    encode = contract.codec().dumps
    target = {}
    omitted = []
    for key, value in args.items():
        raw = encode(value, ensure_ascii=False, separators=(",", ":"))
        if len(raw) > policy.recall.inline_chars:
            omitted.append(key)
        else:
            target[key] = value
    if target:
        receipt["visible_args"] = target
    inline = " " + encode(target, ensure_ascii=False, separators=(",", ":")) if target else ""
    header = contract.text("user", "result", position=index+1, name=item["name"], status=status,
                           id=receipt["invocation"], target=inline)
    if omitted:
        if ctx is not None:
            receipt["argument_ref"] = window.archive(ctx, encode(args, ensure_ascii=False, separators=(",", ":")))
        if sources is not None:
            source = "arguments/" + receipt["invocation"]
            sources[source] = receipt["argument_ref"]
            receipt["argument_source"] = source
            reader = dict(name="context", arguments=dict(action="read", source=source))
        else:
            reader = dict(name="archive", arguments=dict(number=receipt["number"], view="output"))
        header += "\n" + contract.text("receipt", "long", fields=encode(omitted, ensure_ascii=False),
                                       call=encode(reader, separators=(",", ":")))
    return header


def paired(receipt, detached):
    return (not detached and "detail" in receipt and receipt.get("invocation")
            and not receipt.get("continued_from"))


def assemble(ctx, frame, *, detached=False):
    if len(frame["tools"]) != len(frame["results"]):
        raise graph.Gap(contract.text("assemble", "unresolved"))
    def heading_for(key, **values):
        return "\n\n" + contract.text("user", key, **values) + "\n"

    text = [frame["input"]]
    parts = [dict(kind="input", number=frame["caller"], length=len(text[0]), prefix=0)]
    if frame.get("authored"):
        parts[0]["authored"] = frame["authored"]

    def append(kind, value, **origin):
        text.append(value)
        parts.append(dict(kind=kind, length=len(value), **origin))

    def append_evidence(index, reply, *, checklist_call=None):
        for item in reply.get("evidence", []):
            state = contract.receipt_status(item)
            label = item.get("operation", item["name"])
            heading = heading_for("receipt", id=item["invocation"], name=label, status=state)
            if item.get("header"):
                heading = "\n\n" + item["header"] + "\n"
            origin = {}
            if checklist_call:
                origin["checklist_call"] = checklist_call
                step = contract.text("checklist_run", "evidence", position=index+1, number=reply["number"])
                heading = "\n\n" + step + heading
            if item.get("offered"):
                heading += contract.text("user", "discovered", names=", ".join(item["offered"])) + "\n"
            body = window.resolve(ctx, item["ref"])
            append("evidence", heading + body, number=item["number"], prefix=len(heading),
                   name=item["name"], invocation=item["invocation"], slot=index, **contract.result_fields(item),
                   continued_from=item.get("continued_from"), arguments=item.get("visible_args", {}), argument_ref=item.get("argument_ref"),
                   offered=item.get("offered", []), **origin)

    for receipt in frame.get("received", []):
        slot = receipt["slot"]
        if frame.get("step_method") and "evidence" in receipt:
            if not receipt["evidence"]:
                append("evidence", heading_for("no_operation"), number=receipt["number"], slot=slot)
            append_evidence(slot, receipt, checklist_call=receipt["invocation"])
        heading = heading_for("received", position=slot+1, number=receipt["number"])
        append("received", heading + window.resolve(ctx, receipt["ref"]), prefix=len(heading),
               name="done", number=receipt["number"], slot=slot, invocation=receipt["invocation"],
               authored_chars=receipt.get("authored_chars"))
    def append_result(index, receipt):
        name = receipt["name"]
        body = window.resolve(ctx, receipt["ref"])
        if paired(receipt, detached):
            header = contract.text("user", "result", position=index+1, name=name, target="",
                                   status=contract.receipt_status(receipt), id=receipt["invocation"])
            if receipt.get("detail"):
                header += "\n" + receipt["detail"]
        else:
            header = receipt.get("header") or result_header(index, frame["tools"][index], receipt)
        heading = "\n\n" + header + "\n"
        append("result", heading + body, prefix=len(heading),
               name=name, number=receipt["number"], slot=index, invocation=receipt["invocation"],
               **contract.result_fields(receipt),
               continued_from=receipt.get("continued_from"), arguments=receipt.get("visible_args", {}), offered=receipt.get("offered", []))

    for index, receipt, group in _timeline(frame):
        if group is None:
            append_result(index, receipt)
            for step, reply in enumerate(receipt.get("step_returns", [])):
                append_evidence(step, reply, checklist_call=receipt["invocation"])
        else:
            if "assignment" in receipt:
                heading = heading_for("assignment", batch=group["owner"], position=index+1)
                append("assignment", heading + window.resolve(ctx, receipt["assignment"]), prefix=len(heading),
                       number=group["owner"], slot=index, invocation=receipt["invocation"])
                if receipt.get("assignment_spans"):
                    parts[-1]["authored"] = receipt["assignment_spans"]
            if "evidence" in receipt and not receipt["evidence"]:
                append("evidence", "\n" + contract.text("user", "no_operation"),
                       number=group["owner"], slot=index)
            append_evidence(index, receipt)
            heading = heading_for("reply", batch=group["owner"], position=index+1, number=receipt["number"])
            if receipt.get("delivered"):
                heading += contract.text("user", "delivered") + "\n"
            append("done", heading + window.resolve(ctx, receipt["ref"]), prefix=len(heading),
                   name="done", number=receipt["number"], slot=index, invocation=receipt["invocation"],
                   authored_chars=receipt.get("authored_chars"))
    if "diagnostic" in frame:
        diagnostic = frame["diagnostic"]
        reason_key = "provider_rejection" if "provider_input" in diagnostic else "rejection"
        append("diagnostic", "\n\n" + contract.text("user", reason_key, reason=diagnostic["text"],
                                                     number=diagnostic["number"]),
               number=diagnostic["number"])
        if diagnostic.get("submitted", "").strip():
            append("diagnostic", "\n" + contract.text("user", "submitted", calls=diagnostic["submitted"]),
                   number=diagnostic["number"], submitted=True)
        elif "provider_input" in diagnostic:
            append("diagnostic", "\n" + contract.text("user", "provider_input", error=diagnostic["provider_input"]),
                   number=diagnostic["number"], submitted=True)
    return "".join(text), parts
