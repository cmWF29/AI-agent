"""Build one frame's model input and its source map together."""

from . import _contract as contract


def bind(focus):
    """Bind each action to its recorded position before any window reductions."""
    positions = {}
    incomplete = set()
    for mapped in focus["parts"]:
        part = mapped.get("original", mapped)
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
                incomplete.add(owner)
                continue
            function = dict(name="todo", arguments=assignments[part["slot"]])
        else:
            if part["slot"] >= len(focus.get("calls", [])):
                incomplete.add(owner)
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
    if focus.get("require_reasoning"):
        if focus.get("rejected_actions"):
            positions[focus["previous"]] = len(focus["rejected_actions"])
        # A signed call cannot be renamed. Keep the latest complete owner of each ID.
        used = set()
        for owner in sorted(positions, reverse=True):
            blocks = focus.get("reasoning", {}).get(owner)
            ids = {block["id"] for block in blocks or () if block["type"] == "tool_use"}
            if (owner in incomplete or not blocks or positions[owner] != focus["reasoning_counts"][owner]
                    or used.intersection(ids)):
                detach(focus, owner)
            else:
                used.update(ids)


def detach(focus, owner):
    """Keep incompatible batches as mapped evidence, with no fabricated assistant turn."""
    focus.setdefault("detached_owners", set()).add(owner)
    focus.get("reasoning", {}).pop(owner, None)
    if owner == focus.get("previous"):
        focus.pop("rejected_actions", None)
    for mapped in focus["parts"]:
        part = mapped.get("original", mapped)
        if part.get("number") == owner and part["kind"] in ("result", "assignment"):
            focus.get("actions", {}).pop(part.get("invocation"), None)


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
    if actions and prior.get("messages"):
        actions[0]["text"] = prior["messages"][-1].get("content") or ""
    return actions


def action_for(focus, part):
    if "rejection_index" in part:
        return focus["rejected_actions"][part["rejection_index"]]
    part = part.get("original", part)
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
    if detached := focus.get("detached_owners"):
        for i, (part, text) in enumerate(rows):
            if part["kind"] == "result" and part["number"] in detached:
                receipt = focus["receipts"][part["slot"]]
                if receipt.get("header"):
                    prefix = "\n\n" + receipt["header"] + "\n"
                    text = prefix + text[part["prefix"]:]
                    rows[i] = dict(part, prefix=len(prefix), length=len(text)), text
    # A correction follows completed batches. If either diagnostic was paged,
    # retain its Archive reference rather than re-expanding it.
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
    latest = {}
    for index in range(len(rows)-1, -1, -1):
        part, value = rows[index]
        if part["kind"] != "result" or not part.get("invocation") or not part.get("prefix"):
            continue
        body = value[part["prefix"]:]
        # A later submission must never rewrite an earlier batch's receipts.
        key = (part["number"], part["name"], part["ok"], body)
        if key not in latest:
            latest[key] = part["invocation"]
            continue
        ref = contract.text("receipt", "same_body", id=latest[key])
        if len(ref) < len(body):
            output = value[:part["prefix"]] + ref
            rows[index] = dict(part, prefix=len(output), length=len(output)), output
    return rows


def append_notes(messages, sections, suffix):
    """Keep Notes with the task, before any continuation messages."""
    index = next(i for i, message in enumerate(messages) if message["role"] == "user")
    messages[index]["content"] += suffix
    sections[f"messages.{index}.user"].append(dict(kind="checklist_notes", length=len(suffix)))


def compose(focus, system):
    messages = [dict(role="system", content=system)]
    sections, origins, used = {}, [], set()
    batch = None
    assistant = None
    submissions = {}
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
            if origin := focus.get("origin"):
                value, prefix, suffix = contract.input_block(origin, value)
                part = dict(part, prefix=prefix, suffix=suffix)
            add("user", value, part)
            continue
        action = action_for(focus, part)
        source = part.get("original", part)
        checklist_call = source.get("checklist_call")
        if checklist_call and messages[-1]["role"] == "tool":
            items = sections[f"messages.{len(messages)-1}.tool"]
            if items[0].get("original", items[0]).get("invocation") == checklist_call:
                messages[-1]["content"] += value
                items.append(part)
                continue
        if action:
            owner = source["number"]
            if owner != batch:
                batch = owner
                assistant = dict(role="assistant", content=action["text"], tool_calls=[])
                messages.append(assistant)
                submissions[owner] = assistant
                origins.append(dict(number=owner, count=1))
            key = action["id"]
            if not key or key in used:
                identity = (f"rejected_{owner}_{part['rejection_index']}" if "rejection_index" in part
                            else source["invocation"].replace("/", "_"))
                key = "call_" + identity
                while key in used:
                    key += "_"
            used.add(key)
            assistant["tool_calls"].append(dict(id=key, type="function", function=action["function"]))
            if source["kind"] == "assignment":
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
            if source["kind"] == "done":
                pending = None
        else:
            batch = None
            add("user", value, part, owner=part.get("number"))
    for owner, message in submissions.items():
        blocks = focus.get("reasoning", {}).get(owner)
        if blocks and len(message["tool_calls"]) == focus["reasoning_counts"][owner]:
            message["reasoning_blocks"] = blocks
    focus["message_map"] = dict(history=origins, message_parts=sections)
    return messages, sections["messages.1.user"]


def append_guides(focus, messages, sections, batches, ticket_paths, archive, failures):
    """Replay already sent notices at their original boundaries. Only changes go at the tail."""
    positions = [(index, i, part) for index, message in enumerate(messages)
                 for i, part in enumerate(sections.get(f"messages.{index}.{message['role']}", ()))]
    spans = [part for _, _, part in positions]
    # A paired delegation has no assignment span in the request. Its result
    # and all nested evidence still belong to the issuing assistant batch.
    origins = focus.get("message_map", {}).get("history", ())
    bound = [dict(kind="result", number=origins[index-2]["number"])
             if messages[index]["role"] == "tool" and "rejection_index" not in part else part
             for index, _, part in positions]
    groups = list(batches(bound))
    anchors = {owner: end-1 for owner, _, end in groups}
    first = groups[0][1] if groups else next((i for i, part in enumerate(spans)
                                             if part.get("original", part)["kind"] == "diagnostic"), len(spans))
    anchors[None] = first-1
    updates = {}
    fitted = focus["fitted_guides"] = []
    for guide in focus.get("guides", ()):
        if guide["owner"] in anchors:
            fitted.append(guide)
            updates.update(guide["changes"])

    # Work backwards so an insertion into detached user history cannot shift a later anchor.
    for guide in reversed(fitted):
        index, i, _ = positions[anchors[guide["owner"]]]
        message = messages[index]
        parts = sections[f"messages.{index}.{message['role']}"]
        offset = sum(part["length"] for part in parts[:i+1])
        text = guide["text"]
        message["content"] = message["content"][:offset] + text + message["content"][offset:]
        parts.insert(i+1, dict(kind="return_guide", number=guide["number"], length=len(text)))

    current = dict(focus.get("updates", {}), archive=archive, page=focus.get("page_notice", ""))
    changes = {key: value for key, value in current.items() if value != updates.get(key, "")}
    lines = [value or contract.text("receipt", "directory_empty") for key, value in changes.items()
             if value or key == "directory"]
    lines.extend(focus.get("notices", ()))
    lines.extend(value for value in (focus.get("receipt_notice"), failures.strip()) if value)
    message = messages[-1]
    parts = sections[f"messages.{len(messages)-1}.{message['role']}"]
    if lines:
        number = focus["first"]
        text = "\n\n" + "\n".join([contract.text("receipt", "snapshot", number=number), *lines])
        message["content"] += text
        parts.append(dict(kind="return_guide", number=number, length=len(text)))
        if not any(part.get("original", part)["kind"] == "diagnostic" for part in spans):
            fitted.append(dict(number=number, owner=groups[-1][0] if groups else None, changes=changes, text=text))
    if ticket_paths:
        message["content"] += ticket_paths
        parts.append(dict(kind="ticket_paths", length=len(ticket_paths)))
