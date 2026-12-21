"""One frame per executing Todo. Siblings share a caller, never a conversation."""

from . import _context as window
from . import _contract as contract
from . import _graph as graph


def transition(frame, event, **details):
    state = frame["state"]
    target = contract.transitions().get(state, {}).get(event)
    if not target:
        raise graph.Gap(contract.text("transition", "invalid", event=event, state=state, value=frame['path'] or 'root'))
    frame["events"].append(dict(state=state, event=event, target=target, **details))
    frame["state"] = target
    return target


def block(rec):
    if rec.get("stack"):
        frame = rec["stack"][-1]
        if "block" in contract.transitions().get(frame.get("state"), {}):
            transition(frame, "block", invocation=frame.get("waiting"))


def operation(item):
    name, args = item["name"], item["arguments"]
    if name == "memory":
        return "memory.query"
    if name == "means":
        return "means." + str(args.get("collection", ""))
    if name in ("checklist", "context", "ticket_read_doc"):
        return name + "." + str(args.get("action", ""))
    return name


def tool_owner(frame):
    return frame["local_owner"] if "local_owner" in frame else frame["caller"]


def dispatch(frame):
    index = len(frame["results"])
    if frame["state"] != "slots" or index >= len(frame["tools"]):
        raise graph.Gap(contract.text("dispatch", "occupied"))
    item = frame["tools"][index]
    name = item["name"]
    path = frame["path"] + "/" + str(index)
    invocation = str(tool_owner(frame)) + path
    event = name if name in ("memory", "archive", "means", "shell", "checklist") else "tool"
    transition(frame, event, invocation=invocation, operation=operation(item))
    frame["waiting"] = invocation
    return item, path, invocation


def requirements(bindings, catalog=None):
    names = bindings.get("before_done", [])
    if not isinstance(names, list) or any(not isinstance(n, str) or not n.strip() for n in names):
        raise ValueError(contract.text("requirements", "list"))
    required = list(dict.fromkeys(n.strip() for n in names))
    if catalog is not None:
        available = set(catalog).difference({"continue", "tools", "memory", "practice", "ticket_close", "done"})
        available.update(("memory.query", "archive", "todo", "todo.delegate", "means"))
        unknown = [n for n in required if n not in available]
        if unknown:
            raise ValueError(contract.text("requirements", "unavailable") + ", ".join(unknown))
    return required


def duplicate_call(seen, item, location, note=None, codec=None, template=None):
    key = (item["name"], (codec or contract.codec()).dumps(item["arguments"], sort_keys=True, separators=(",", ":")))
    if key not in seen:
        seen.clear()
    earlier = seen.setdefault(key, location)
    if earlier != location:
        message = (template or contract.template("diagnostics", "duplicate")).substitute(
            location=location, earlier=earlier, operation=item["name"])
        return message + "\n" + (note or contract.text("diagnostics", "repeat"))


class BatchStream:
    """Watch completed operation objects in the local structured response, across token boundaries."""

    def __init__(self):
        self.seen = {}
        self.codec = contract.codec()
        self.duplicate = contract.template("diagnostics", "duplicate")
        self.note = contract.text("diagnostics", "repeat")
        self.stack = []
        self.quoted = self.escaped = False
        self.item = []
        self.key = ""
        self.local_calls = False
        self.position = 0

    def __call__(self, piece):
        for ch in piece:
            if self.item:
                self.item.append(ch)
            if self.quoted:
                if len(self.stack) == 1 and ch != '"':
                    self.key += ch
                if self.escaped:
                    self.escaped = False
                elif ch == "\\":
                    self.escaped = True
                elif ch == '"':
                    self.quoted = False
            elif ch == '"':
                self.quoted = True
                if len(self.stack) == 1:
                    self.key = ""
            elif ch in "{[":
                if ch == "[" and len(self.stack) == 1:
                    self.local_calls = self.key == "here"
                if ch == "{" and not self.item and len(self.stack) == (2 if self.local_calls else 4):
                    self.item = [ch]
                self.stack.append(ch)
            elif ch in "}]" and self.stack:
                self.stack.pop()
                if self.item and len(self.stack) == (2 if self.local_calls else 4):
                    raw, self.item = "".join(self.item), []
                    try:
                        item = self.codec.loads(raw)
                    except (ValueError, RecursionError):
                        continue
                    if (isinstance(item, dict) and set(item) == {"name", "arguments"}
                            and isinstance(item["name"], str) and isinstance(item["arguments"], dict)):
                        self.position += 1
                        reason = duplicate_call(self.seen, item, f"Operation {self.position}", self.note, self.codec, self.duplicate)
                        if reason:
                            return reason


def validate(batch):
    if not batch:
        raise graph.Gap(contract.text("validate", "empty"))
    here = len(batch) == 1 and isinstance(batch[0], dict) and set(batch[0]) == {"here"}
    if here:
        if not isinstance(batch[0]["here"], list) or not batch[0]["here"]:
            raise graph.Gap(contract.text("validate", "here"))
        batch = [dict(tools=batch[0]["here"])]
    seen = {}
    for i, args in enumerate(batch, 1):
        label = f"Todo {i}"
        if isinstance(args, dict) and "tools" not in args:
            raise graph.Gap(contract.text("validate", "missing_tools", label=label))
        if not isinstance(args, dict) or set(args) - {"input", "tools", "receive"} or not isinstance(args.get("tools"), list):
            raise graph.Gap(contract.text("validate", "shape", label=label))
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
        for j, item in enumerate(args["tools"]):
            at = f"{label}.tools[{j}]"
            if (not isinstance(item, dict) or set(item) != {"name", "arguments"}
                    or not isinstance(item["name"], str) or not item["name"].strip()
                    or not isinstance(item["arguments"], dict)):
                raise graph.Gap(contract.text("validate", "operation", at=at))
            if item["name"] == "todo":
                raise graph.Gap(contract.text("validate", "nested", at=at))
            if item["name"] == "done":
                if here or len(batch) != 1 or len(args["tools"]) != 1 or set(args) != {"tools"}:
                    raise graph.Gap(contract.text("validate", "exclusive"))
                result = item["arguments"]
                if (set(result) - {"input", "deliver", "append_full_output"} or type(result.get("deliver", False)) is not bool
                        or not isinstance(result.get("input"), str) or not result["input"].strip()):
                    raise graph.Gap(contract.text("validate", "invalid_done"))
                return result
            reason = duplicate_call(seen, item, at)
            if reason:
                raise graph.Gap(reason)
        if here:
            return None
        if not isinstance(args.get("input"), str) or not args["input"].strip():
            raise graph.Gap(contract.text("validate", "missing_input", label=label))


def create(args, caller=None, path="", previous=None):
    parent = previous or {}
    return dict(input=args["input"], tools=args["tools"], results=[], caller=caller, path=path,
                available=dict(parent.get("available", {})), state="slots", events=[], history=[],
                destination=parent.get("waiting"))


def receive(ctx, frame, invocation, name, value, number, ok=True, *, closed=False, sources=None):
    index = len(frame["results"])
    expected = f"{tool_owner(frame)}{frame['path']}/{index}"
    if (invocation != expected or frame.get("waiting") != expected or number != tool_owner(frame)
            or index >= len(frame["tools"]) or frame["tools"][index]["name"] != name):
        raise graph.Gap(contract.text("receive", "unexpected", invocation=invocation, expected=expected))
    ref = window.archive(ctx, value)
    transition(frame, "closed" if closed else "result" if ok else "error", invocation=invocation, practice=number)
    frame.pop("waiting")
    receipt = dict(name=name, number=number, ok=ok, ref=ref, invocation=invocation, result=index+1)
    item = frame["tools"][index]
    receipt["header"] = result_header(index, item, receipt, ctx=ctx, sources=sources)
    frame["results"].append(receipt)


def child(frame):
    index = len(frame["returns"])
    path = frame["path"] + "/" + str(index)
    invocation = str(frame["owner"]) + path
    transition(frame, "dispatch", invocation=invocation, slot=index)
    frame["waiting"] = invocation
    args = frame["batch"][index]
    recipient = create(args, frame["owner"], path, frame)
    recipient["received"] = [dict(frame["returns"][k-1], slot=k-1) for k in args.get("receive", [])]
    return recipient


def evidence(frame):
    receipts = list(frame["results"])
    for group in frame["history"]:
        for reply in group["returns"]:
            receipts.extend(reply.get("evidence", []))
    return sorted(receipts, key=lambda r: r["number"])


def copy_receipt(ctx, frame, source):
    for item in evidence(frame):
        if item["invocation"] == source:
            raw = window.resolve(ctx, item["ref"])
            if item["ok"] and item["name"] == "shell":
                try:
                    result = contract.codec().loads(raw)
                except ValueError:
                    return raw
                if isinstance(result, dict) and isinstance(result.get("out"), str):
                    return result["out"]
            return raw
    raise graph.Gap(contract.text("copy_receipt", "missing"))


def collect(ctx, parent, destination, number, ref, child_frame=None):
    index = len(parent["returns"])
    expected = f"{parent['owner']}{parent['path']}/{index}"
    if index >= len(parent["batch"]) or destination != expected or parent.get("waiting") != expected:
        raise graph.Gap(contract.text("collect", "unexpected", destination=destination, expected=expected))
    assignment = window.archive(ctx, parent["batch"][index]["input"])
    transition(parent, "child_result", invocation=destination, practice=number)
    parent.pop("waiting")
    row = dict(number=number, ref=ref, invocation=destination, assignment=assignment)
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
    status = "returned" if receipt["ok"] else "failed"
    args = item["arguments"]
    encode = contract.codec().dumps
    target = {}
    omitted = []
    for key, value in args.items():
        raw = encode(value, ensure_ascii=False, separators=(",", ":"))
        if len(raw) > contract.section("receipt")["inline_value_chars"]:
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


def assemble(ctx, frame):
    if len(frame["tools"]) != len(frame["results"]):
        raise graph.Gap(contract.text("assemble", "unresolved"))
    def heading_for(key, **values):
        return "\n\n" + contract.text("user", key, **values) + "\n"

    text = [frame["input"]]
    parts = [dict(kind="input", number=frame["caller"], length=len(text[0]), prefix=0)]

    def append(kind, value, **origin):
        text.append(value)
        parts.append(dict(kind=kind, length=len(value), **origin))

    for receipt in frame.get("received", []):
        slot = receipt["slot"]
        heading = heading_for("received", position=slot+1, number=receipt["number"])
        append("received", heading + window.resolve(ctx, receipt["ref"]), prefix=len(heading),
               name="done", number=receipt["number"], slot=slot, invocation=receipt["invocation"])
    def append_result(index, receipt):
        name = receipt["name"]
        body = window.resolve(ctx, receipt["ref"])
        header = receipt.get("header") or result_header(index, frame["tools"][index], receipt)
        heading = "\n\n" + header + "\n"
        append("result", heading + body, prefix=len(heading),
               name=name, number=receipt["number"], slot=index, invocation=receipt["invocation"], ok=receipt["ok"],
               arguments=receipt.get("visible_args", {}), offered=receipt.get("offered", []))
    def append_group(group):
        for index, receipt in enumerate(group["returns"]):
            if "assignment" in receipt:
                heading = heading_for("assignment", batch=group["owner"], position=index+1)
                append("assignment", heading + window.resolve(ctx, receipt["assignment"]), prefix=len(heading),
                       number=group["owner"], slot=index, invocation=receipt["invocation"])
            if "evidence" in receipt and not receipt["evidence"]:
                append("evidence", "\n" + contract.text("user", "no_operation"),
                       number=group["owner"], slot=index)
            for item in receipt.get("evidence", []):
                state = "returned" if item["ok"] else "failed"
                label = item.get("operation", item["name"])
                heading = heading_for("receipt", id=item["invocation"], name=label, status=state)
                if item.get("header"):
                    heading = "\n\n" + item["header"] + "\n"
                if item.get("offered"):
                    heading += contract.text("user", "discovered", names=", ".join(item["offered"])) + "\n"
                body = window.resolve(ctx, item["ref"])
                append("evidence", heading + body, number=item["number"], prefix=len(heading),
                       name=item["name"], invocation=item["invocation"], slot=index, ok=item["ok"],
                       arguments=item.get("visible_args", {}), argument_ref=item.get("argument_ref"),
                       offered=item.get("offered", []))
            heading = heading_for("reply", batch=group["owner"], position=index+1, number=receipt["number"])
            if receipt.get("delivered"):
                heading += contract.text("user", "delivered") + "\n"
            append("done", heading + window.resolve(ctx, receipt["ref"]), prefix=len(heading),
                   name="done", number=receipt["number"], slot=index, invocation=receipt["invocation"])
    # A local result may precede or follow a completed child batch.
    index = 0
    results = frame["results"]
    for group in frame["history"]:
        while index < len(results) and results[index]["number"] < group["owner"]:
            append_result(index, results[index])
            index += 1
        append_group(group)
    for slot in range(index, len(results)):
        append_result(slot, results[slot])
    if "diagnostic" in frame:
        diagnostic = frame["diagnostic"]
        append("diagnostic", "\n\n" + contract.text("user", "rejection", reason=diagnostic["text"],
                                                     number=diagnostic["number"]),
               number=diagnostic["number"])
    return "".join(text), parts
