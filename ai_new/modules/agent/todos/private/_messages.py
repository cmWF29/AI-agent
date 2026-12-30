"""Build one frame's model input and its source map together."""

from . import _contract as contract


def bind(focus):
    """Bind each action to its recorded position before any window reductions."""
    positions = {}
    for part in focus["parts"]:
        if part["kind"] not in ("result", "assignment") or not part.get("invocation"):
            continue
        owner = part["number"]
        position = positions.get(owner, 0)
        positions[owner] = position + 1
        submission = focus.get("submissions", {}).get(owner, {})
        ids = submission.get("ids", [])
        if part["kind"] == "assignment":
            assignments = submission.get("assignments", [])
            if part["slot"] >= len(assignments):
                continue
            function = dict(name="todo", arguments=assignments[part["slot"]])
        else:
            if part["slot"] >= len(focus.get("calls", [])):
                continue
            item = focus["calls"][part["slot"]]
            args = item["arguments"]
            if "memory_reference" in item:
                # Keep the bound practice and default view out of the model's original call.
                args = {k: v for k, v in args.items() if k not in ("number", "view", "part")} | item["memory_reference"]
            if retry := submission.get("retry_fields", {}).get(str(position)):
                args = args | retry
            function = (dict(name="next_page", arguments={}) if item.get("continued_from")
                        else dict(name=item["name"], arguments=args))
        action = dict(function=function, id=ids[position] if position < len(ids) else "",
                      text=submission.get("content", "") if not position else "")
        focus.setdefault("actions", {})[part["invocation"]] = action


def rejected_actions(diagnostic, prior):
    """Only a complete native proposal can be paired with its batch rejection."""
    if (not diagnostic.get("submitted") or diagnostic.get("submitted_text")
            or diagnostic.get("truncated") or diagnostic.get("format_error")
            or prior.get("status") != "rejected"):
        return []
    actions = []
    for call in prior.get("tool_calls", ()):
        fn = call.get("function") if isinstance(call, dict) else None
        if not isinstance(fn, dict) or not fn.get("name"):
            return []
        args = fn.get("arguments")
        if isinstance(args, str):
            try:
                args = contract.codec().loads(args)
            except (ValueError, TypeError, RecursionError):
                return []
        if not isinstance(args, dict):
            return []
        actions.append(dict(id=call.get("id") or "", function=dict(name=fn["name"], arguments=args), text=""))
    return actions


def action_for(focus, part):
    if "rejection_index" in part:
        return focus["rejected_actions"][part["rejection_index"]]
    if part["kind"] in ("result", "assignment"):
        return focus.get("actions", {}).get(part.get("invocation"))


def fragments(focus):
    cursor = 0
    for part in focus["parts"]:
        end = cursor + part["length"]
        yield part, focus["text"][cursor:end]
        cursor = end
    if cursor != len(focus["text"]):
        raise ValueError(contract.text("input_errors", "frame"))


def visible_fragments(focus):
    rows = list(fragments(focus))
    # Correction has just the assignment, reason and submitted batch. If either
    # diagnostic was paged, retain its Archive reference rather than re-expanding it.
    if actions := focus.get("rejected_actions"):
        reason, text = rows[-2]
        submitted = rows[-1][0]
        if reason["kind"] == submitted["kind"] == "diagnostic" and submitted.get("submitted"):
            # Only structural evidence can locate a failed call. Otherwise the
            # last reply carries the batch diagnostic without blaming any call.
            target = reason.get("rejected_at")
            skipped = (contract.text("user", "not_executed", position=target+1) if target is not None
                       else contract.text("user", "batch_not_executed"))
            carrier = target if target is not None else len(actions)-1
            rows[-2:] = [(dict(reason, rejection_index=i), text if i == carrier else skipped)
                         for i in range(len(actions))]
            return rows
    latest = {}
    for index in range(len(rows)-1, -1, -1):
        part, value = rows[index]
        if part["kind"] != "result" or not part.get("invocation") or not part.get("prefix"):
            continue
        body = value[part["prefix"]:]
        key = (part["name"], part["ok"], body)
        if key not in latest:
            latest[key] = part["invocation"]
            continue
        ref = contract.text("receipt", "same_body", id=latest[key])
        if len(ref) < len(body):
            output = value[:part["prefix"]] + ref
            rows[index] = dict(part, prefix=len(output), length=len(output)), output
    return rows


def input_origin(focus):
    """The frame can continue without receipts or start with sibling outputs."""
    origin = focus.get("origin")
    if origin and focus.get("input_kind") in ("resume", "retry"):
        return contract.text("user", "standing", origin=origin)
    return origin


def append_notes(messages, sections, suffix):
    """Keep optional guidance outside native receipts, including on layout changes."""
    if messages[-1]["role"] != "user":
        messages.append(dict(role="user", content=""))
        sections[f"messages.{len(messages)-1}.user"] = []
    messages[-1]["content"] += suffix
    sections[f"messages.{len(messages)-1}.user"].append(dict(kind="checklist_notes", length=len(suffix)))


def compose(focus, system):
    messages = [dict(role="system", content=system)]
    sections, origins, used = {}, [], set()
    batch = None
    assistant = None
    pending = None

    def add(role, text, part, *, owner=None, **fields):
        if role == "user" and messages[-1]["role"] == "user":
            messages[-1]["content"] += text
        else:
            messages.append(dict(role=role, content=text, **fields))
            if len(messages) > 2:
                origins.append(dict(number=owner or focus["first"], count=1))
        key = f"messages.{len(messages)-1}.{role}"
        sections.setdefault(key, []).append(dict(part, length=len(text)))

    for index, (part, value) in enumerate(visible_fragments(focus)):
        if index == 0:
            if origin := input_origin(focus):
                value, prefix, suffix = contract.input_block(origin, value)
                part = dict(part, prefix=prefix, suffix=suffix)
            add("user", value, part)
            continue
        action = action_for(focus, part)
        checklist_call = part.get("original", part).get("checklist_call")
        if checklist_call and messages[-1]["role"] == "tool":
            items = sections[f"messages.{len(messages)-1}.tool"]
            if items[0].get("invocation") == checklist_call:
                messages[-1]["content"] += value
                items.append(part)
                continue
        if action:
            owner = part["number"]
            if owner != batch:
                batch = owner
                assistant = dict(role="assistant", content=action["text"], tool_calls=[])
                messages.append(assistant)
                origins.append(dict(number=owner, count=1))
            key = action["id"]
            if not key or key in used:
                identity = (f"rejected_{owner}_{part['rejection_index']}" if "rejection_index" in part
                            else part["invocation"].replace("/", "_"))
                key = "call_" + identity
                while key in used:
                    key += "_"
            used.add(key)
            assistant["tool_calls"].append(dict(id=key, type="function", function=action["function"]))
            if part["kind"] == "assignment":
                pending = (key, owner)
            else:
                add("tool", value, part, owner=owner, tool_call_id=key, tool_name=action["function"]["name"])
        elif pending:
            key, owner = pending
            if messages[-1].get("tool_call_id") != key:
                add("tool", value, part, owner=owner, tool_call_id=key, tool_name="todo")
            else:
                messages[-1]["content"] += value
                sections[f"messages.{len(messages)-1}.tool"].append(part)
            if part.get("original", part)["kind"] == "done":
                pending = None
        else:
            batch = None
            add("user", value, part, owner=part.get("number"))
    if focus.get("receipt_notice"):
        message = messages[-1]
        extra = "\n\n" + focus["receipt_notice"]
        message["content"] += extra
        sections[f"messages.{len(messages)-1}.{message['role']}"].append(
            dict(kind="return_guide", length=len(extra)))
    focus["message_map"] = dict(history=origins, message_parts=sections)
    return messages, sections["messages.1.user"]
