"""One frame per executing Todo. Siblings share a caller, never a conversation."""
import json

from . import _context as window
from . import _graph as graph


TRANSITIONS = {
    "slots": {**dict.fromkeys(("memory", "archive", "means", "shell", "checklist", "tool"), "waiting_tool"),
              "assembled": "preparing", "block": "blocked"},
    "waiting_tool": {"result": "slots", "error": "slots", "closed": "closed", "block": "blocked"},
    "preparing": {"request": "waiting_model", "block": "blocked"},
    "waiting_model": {"resume_request": "preparing", "accept": "children", "done": "returning", "reject": "preparing", "block": "blocked"},
    "children": {"dispatch": "waiting_child", "collected": "preparing", "block": "blocked"},
    "waiting_child": {"child_result": "children", "block": "blocked"},
    "returning": {"return": "returned", "block": "blocked"},
    "blocked": {"retry_length": "preparing", "retry_request": "preparing"},
}


def transition(frame, event, **details):
    state = frame["state"]
    target = TRANSITIONS.get(state, {}).get(event)
    if not target:
        raise graph.Gap(f"Unexpected {event} in {state} at {frame['path'] or 'root'}. Check the recorded call before resuming.")
    frame["events"].append(dict(state=state, event=event, target=target, **details))
    frame["state"] = target
    return target


def block(rec):
    if rec.get("stack"):
        frame = rec["stack"][-1]
        if "block" in TRANSITIONS.get(frame.get("state"), {}):
            transition(frame, "block", invocation=frame.get("waiting"))


def operation(item):
    name, args = item["name"], item["arguments"]
    if name == "memory":
        return "memory.query"
    if name == "means":
        return "means." + str(args.get("collection", ""))
    if name in ("checklist", "context"):
        return name + "." + str(args.get("action", ""))
    return name


def dispatch(frame):
    index = len(frame["results"])
    if frame["state"] != "slots" or index >= len(frame["tools"]):
        raise graph.Gap("Cannot dispatch a slot while waiting for a return or after the last result.")
    item = frame["tools"][index]
    name = item["name"]
    path = frame["path"] + "/" + str(index)
    invocation = str(frame["caller"]) + path
    event = name if name in ("memory", "archive", "means", "shell", "checklist") else "tool"
    transition(frame, event, invocation=invocation, operation=operation(item))
    frame["waiting"] = invocation
    return item, path, invocation


def requirements(bindings, catalog=None):
    names = bindings.get("before_done", [])
    if not isinstance(names, list) or any(not isinstance(n, str) or not n.strip() for n in names):
        raise ValueError("before_done expects a list of operation names.")
    required = list(dict.fromkeys(n.strip() for n in names))
    if catalog is not None:
        available = set(catalog).difference({"continue", "tools", "memory", "practice"})
        available.update(("memory.query", "archive", "todo", "todo.delegate", "means"))
        unknown = [n for n in required if n not in available]
        if unknown:
            raise ValueError("Unavailable before_done operations: " + ", ".join(unknown))
    return required


REPEAT_NOTE = ("[Note] Only the duplicate was flagged. Nothing in this batch ran. "
               "You can submit the original call once with the same arguments. "
               "If several Todos need its result, share the first reply with receive. "
               "For batch work, write a script and run it with shell when available.")


def duplicate_call(seen, item, location):
    key = (item["name"], json.dumps(item["arguments"], sort_keys=True, separators=(",", ":")))
    earlier = seen.setdefault(key, location)
    if earlier != location:
        return (f"{location} repeats {earlier} ({item['name']} with identical arguments). "
                "The whole batch was rejected.\n" + REPEAT_NOTE)


class BatchStream:
    """Watch completed operation objects in the local structured response, across token boundaries."""

    def __init__(self):
        self.seen = {}
        self.stack = []
        self.quoted = self.escaped = False
        self.item = []
        self.position = 0

    def __call__(self, piece):
        for ch in piece:
            if self.item:
                self.item.append(ch)
            if self.quoted:
                if self.escaped:
                    self.escaped = False
                elif ch == "\\":
                    self.escaped = True
                elif ch == '"':
                    self.quoted = False
            elif ch == '"':
                self.quoted = True
            elif ch in "{[":
                # Only tools can contain objects at this depth in either work array.
                if ch == "{" and self.stack == ["{", "[", "{", "["]:
                    self.item = [ch]
                self.stack.append(ch)
            elif ch in "}]" and self.stack:
                self.stack.pop()
                if self.item and len(self.stack) == 4:
                    raw, self.item = "".join(self.item), []
                    try:
                        item = json.loads(raw)
                    except (ValueError, RecursionError):
                        continue
                    if (isinstance(item, dict) and set(item) == {"name", "arguments"}
                            and isinstance(item["name"], str) and isinstance(item["arguments"], dict)):
                        self.position += 1
                        reason = duplicate_call(self.seen, item, f"Operation {self.position}")
                        if reason:
                            return reason


def validate(batch):
    if not batch:
        raise graph.Gap("Call todo to assign work or return with done. Plain text has no delivery effect.")
    seen = {}
    for i, args in enumerate(batch, 1):
        label = f"Todo {i}"
        if isinstance(args, dict) and "tools" not in args:
            raise graph.Gap(f"{label}.tools is missing. For work, supply input and tools (an empty list for thought alone). "
                            "To return, put done alone in tools with your text in done.arguments.input and omit outer input.")
        if not isinstance(args, dict) or set(args) - {"input", "tools", "receive"} or not isinstance(args.get("tools"), list):
            raise graph.Gap(f"{label} needs input and tools for work. Only receive is optional. Use Done alone to return.")
        refs = args.get("receive", [])
        if not isinstance(refs, list):
            raise graph.Gap(f"{label}.receive must be an array of earlier Todo positions. Use [] for none.")
        for k in refs:
            if type(k) is int and 1 <= k < i:
                continue
            reason = ("references itself" if k == i and type(k) is int else
                      "references a later Todo" if type(k) is int and k > i else
                      "is not a positive integer position")
            allowed = f"Only positions 1 through {i-1} are earlier in this batch." if i > 1 else "This batch starts here. Use [] or omit receive."
            raise graph.Gap(f"{label}.receive entry {k!r} {reason}. {allowed} Renumber references after edits.")
        for j, item in enumerate(args["tools"]):
            at = f"{label}.tools[{j}]"
            if (not isinstance(item, dict) or set(item) != {"name", "arguments"}
                    or not isinstance(item["name"], str) or not item["name"].strip()
                    or not isinstance(item["arguments"], dict)):
                raise graph.Gap(f"{at} needs exactly name (text) and arguments (object).")
            if item["name"] == "todo":
                raise graph.Gap(f"{at} cannot contain todo. Emit separate todo calls. Each recipient can plan its own work.")
            if item["name"] == "done":
                if len(batch) != 1 or len(args["tools"]) != 1 or set(args) != {"tools"}:
                    raise graph.Gap("Use Done alone to return. Omit outer input, receive and other operations.")
                result = item["arguments"]
                if (set(result) - {"input", "deliver", "source"} or type(result.get("deliver", False)) is not bool
                        or not isinstance(result.get("input"), str) or not result["input"].strip()):
                    raise graph.Gap("done.arguments.input must be a nonblank string. Serialize structured results as text, preserving their values. Optional fields are deliver (boolean) and source (receipt ID).")
                return result
            reason = duplicate_call(seen, item, at)
            if reason:
                raise graph.Gap(reason)
        if not isinstance(args.get("input"), str) or not args["input"].strip():
            raise graph.Gap(f"{label} needs nonblank input alongside tools. Tell the recipient what to do with the results and what to return.")


def create(args, caller=None, path="", previous=None):
    parent = previous or {}
    return dict(input=args["input"], tools=args["tools"], results=[], caller=caller, path=path,
                available=dict(parent.get("available", {})), state="slots", events=[], history=[],
                destination=parent.get("waiting"))


def receive(ctx, frame, invocation, name, value, number, ok=True, *, closed=False):
    index = len(frame["results"])
    expected = f"{frame['caller']}{frame['path']}/{index}"
    if (invocation != expected or frame.get("waiting") != expected or number != frame["caller"]
            or index >= len(frame["tools"]) or frame["tools"][index]["name"] != name):
        raise graph.Gap(f"Unexpected result {invocation} for {expected}. No result was appended.")
    ref = window.archive(ctx, value)
    transition(frame, "closed" if closed else "result" if ok else "error", invocation=invocation, practice=number)
    frame.pop("waiting")
    receipt = dict(name=name, number=number, ok=ok, ref=ref, invocation=invocation, result=index+1)
    receipt["header"] = result_header(index, frame["tools"][index], receipt, value).strip()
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
    return receipts


def copy_receipt(ctx, frame, source):
    for item in evidence(frame):
        if item["invocation"] == source:
            raw = window.resolve(ctx, item["ref"])
            if item["ok"] and item["name"] in ("shell", "repo_read"):
                try:
                    result = json.loads(raw)
                except ValueError:
                    return raw
                if isinstance(result, dict) and isinstance(result.get("out"), str):
                    return result["out"]
            return raw
    raise graph.Gap("No such receipt in this Todo. Use an observed receipt ID or omit source.")


def collect(ctx, parent, destination, number, ref, child_frame=None):
    index = len(parent["returns"])
    expected = f"{parent['owner']}{parent['path']}/{index}"
    if index >= len(parent["batch"]) or destination != expected or parent.get("waiting") != expected:
        raise graph.Gap(f"Unexpected Done for {destination}. Expected {expected}. No result was appended.")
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
        raise graph.Gap("Wait for each sibling to return before resuming the caller.")
    transition(frame, "collected", practice=frame["owner"])
    frame["history"].append(dict(owner=frame.pop("owner"), returns=frame.pop("returns")))
    frame.pop("batch")


def result_header(index, item, receipt, body):
    status = "returned" if receipt["ok"] else "failed"
    name = item["name"]
    args = item["arguments"]
    shown = {}
    if body.startswith("{"):
        try:
            result = json.loads(body)
            if isinstance(result, dict):
                if isinstance(result.get("filters"), dict):
                    shown.update(result["filters"])
                shown.update(result)
        except (ValueError, RecursionError):
            pass
    fields = ("collection", "query", "before", "tool", "number", "result", "view", "keyword", "offset",
              "limit", "action", "name", "source", "rank", "checklist_id", "index", "argv", "cwd", "path")
    target = {}
    for key in fields:
        if key in args and (key not in shown or args[key] != shown[key]):
            value = args[key]
            target[key] = value if len(json.dumps(value, ensure_ascii=False)) <= 160 else "<long value omitted>"
    label = f"Tool result {index+1} · {name} {status} · receipt {receipt['invocation']}"
    if target:
        label += " " + json.dumps(target, ensure_ascii=False, separators=(",", ":"))
    return f"\n\n[{label}]\n"


def assemble(ctx, frame, *, receipt_budget=None):
    if len(frame["tools"]) != len(frame["results"]):
        raise graph.Gap("Todo still has unresolved tools.")
    text = [frame["input"]]
    parts = [dict(kind="input", number=frame["caller"], length=len(text[0]), prefix=0)]

    def append(kind, value, **origin):
        text.append(value)
        parts.append(dict(kind=kind, length=len(value), **origin))

    for receipt in frame.get("received", []):
        slot = receipt["slot"]
        heading = f"\n\n[Received from Todo {slot+1} · done.input · practice {receipt['number']}]\n"
        append("received", heading + window.resolve(ctx, receipt["ref"]), prefix=len(heading),
               name="done", number=receipt["number"], slot=slot, invocation=receipt["invocation"], ok=True)
    for index, receipt in enumerate(frame["results"]):
        name = receipt["name"]
        body = window.resolve(ctx, receipt["ref"])
        heading = result_header(index, frame["tools"][index], receipt, body)
        append("result", heading + body, prefix=len(heading),
               name=name, number=receipt["number"], slot=index, invocation=receipt["invocation"], ok=receipt["ok"])
    for group in frame["history"]:
        for index, receipt in enumerate(group["returns"]):
            if "assignment" in receipt:
                heading = f"\n\n[Batch {group['owner']} · Todo {index+1} · your assignment]\n"
                append("assignment", heading + window.resolve(ctx, receipt["assignment"]), prefix=len(heading),
                       number=group["owner"], slot=index, invocation=receipt["invocation"])
            if "evidence" in receipt and not receipt["evidence"]:
                append("evidence", "\n[No operation ran in this Todo or its descendants.]",
                       number=group["owner"], slot=index)
            for item in receipt.get("evidence", []):
                state = "returned" if item["ok"] else "failed"
                label = item.get("operation", item["name"])
                heading = f"\n\n[Receipt {item['invocation']} · {label} {state}]\n"
                if item.get("header"):
                    heading = "\n\n" + item["header"] + "\n"
                if item.get("offered"):
                    heading += "Available after this lookup: " + ", ".join(item["offered"]) + "\n"
                size = item["ref"].get("bytes", 0)
                if receipt_budget is not None and size > receipt_budget and item.get("result") and item.get("received_at"):
                    body = (f"Full receipt archived ({size} bytes). Read it with archive(number={item['received_at']}, "
                            f"result={item['result']}, view=input).")
                else:
                    body = window.resolve(ctx, item["ref"])
                    if receipt_budget is not None:
                        receipt_budget -= size
                append("evidence", heading + body, number=item["number"],
                       name=item["name"], invocation=item["invocation"], slot=index, ok=item["ok"])
            heading = f"\n\n[Batch {group['owner']} · Todo {index+1} model reply in practice {receipt['number']}]\n"
            if receipt.get("delivered"):
                heading += "[Already delivered to the user.]\n"
            append("done", heading + window.resolve(ctx, receipt["ref"]), prefix=len(heading),
                   name="done", number=receipt["number"], slot=index, invocation=receipt["invocation"], ok=True)
    if "diagnostic" in frame:
        diagnostic = frame["diagnostic"]
        append("diagnostic", "\n\n[Rejection · no operations in this submission ran]\n" + diagnostic["text"]
               + f" Read the submission with archive, number {diagnostic['number']}, view output.",
               number=diagnostic["number"])
    return "".join(text), parts
