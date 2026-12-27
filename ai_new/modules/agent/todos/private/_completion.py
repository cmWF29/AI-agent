"""Project owner-selected operations from accepted batches, returns and tool evidence."""

from . import _contract as contract
from . import _frames as frames


def reset(meta):
    meta["successful"] = []


def receipt_operations(receipt):
    """A qualified operation is the one pinned at dispatch, never a new catalog lookup."""
    policy = contract.completion_policy()
    if contract.outcome(receipt) is not True:
        return ()
    name, operation = receipt.get("name"), receipt.get("operation")
    invocation = receipt.get("invocation")
    if (not isinstance(name, str) or not isinstance(invocation, str)
            or type(receipt.get("number")) is not int or receipt.get("lookup_errors") != []
            or not invocation.startswith(str(receipt.get("number")) + "/")
            or not frames.tool_dispatch(receipt.get("dispatch"), name, invocation, operation,
                                        receipt.get("call_fingerprint"))):
        return ()
    base = policy["receipt_names"].get(name, name)
    if not isinstance(operation, str) or (operation != base and not operation.startswith(name + ".")):
        return ()
    if operation == policy["collection"]:
        steps = [step.get("invocation") for step in receipt.get("step_returns", ())]
        if not steps or not all(steps) or len(set(steps)) != len(steps) or steps != receipt.get("step_invocations"):
            return ()
    return (base,) if operation == base else (base, operation)


def _accepted_slots(turn):
    events = turn.get("transitions")
    dispatch = turn.get("dispatch")
    count = dispatch.get("slots") if isinstance(dispatch, dict) else None
    if (events and turn.get("status") in ("waiting", "done") and type(count) is int and count > 0
            and frames.recorded(events[-1], "waiting_model", "accept", "children",
                                practice=turn["practice_id"], count=count)):
        return count
    return 0


def _owned_return(turn, root, read_turn):
    target, number = turn.get("return_to"), turn["practice_id"]
    if not isinstance(target, dict) or not turn.get("transitions") or turn.get("status") != "done":
        return False
    caller, slot, path = target.get("caller"), target.get("slot"), target.get("path")
    if (type(caller) is not int or not root or not root <= caller < number or caller != turn.get("caller")
            or type(slot) is not int or not isinstance(path, str)):
        return False
    parent = read_turn(caller)
    if not parent or parent.get("practice_id") != caller or not 0 <= slot < _accepted_slots(parent):
        return False
    child_path, invocation = frames.child_identity(caller, path, slot)
    todo = turn["todo"]
    if (target.get("invocation") != invocation or turn.get("destination") != invocation
            or todo.get("index") != slot + 1 or not todo.get("parent")
            or todo["parent"] != parent.get("todo", {}).get("id")
            or bool(path) != bool(parent.get("caller"))
            or parent.get("destination") != (f"{parent['caller']}{path}" if path else None)
            or not frames.recorded(turn["transitions"][-1], "returning", "return", "returned",
                                   practice=number, invocation=frames.return_invocation(number, child_path))):
        return False
    # A live parent records its collection only after all siblings have returned.
    dispatch = parent["dispatch"]
    if parent["status"] == "waiting" and "returns" not in dispatch:
        return True
    rows = dispatch.get("returns")
    return (isinstance(rows, list) and len(rows) == dispatch["slots"] and isinstance(rows[slot], dict)
            and rows[slot].get("invocation") == invocation and rows[slot].get("number") == number)


def decision_operations(turn, root, read_turn):
    """Require the same accepted batch and caller slot at collection, replay and display."""
    policy = contract.completion_policy()
    if _accepted_slots(turn):
        return (policy["accepted_batch"],)
    operation = policy["returned_roles"].get(turn.get("todo", {}).get("role"))
    if operation and _owned_return(turn, root, read_turn):
        return (operation,)
    return ()


def _project(turns, root):
    parents = {}
    for turn in turns:
        if not root or turn["practice_id"] < root:
            continue
        if turn.get("dispatch"):
            parents[turn["practice_id"]] = turn
        yield turn, decision_operations(turn, root, parents.get)


def apply(meta, operations):
    if operations and frames.requirements(meta):
        # Collection order can differ from issue order after a nested return.
        meta["successful"] = sorted(set(meta.get("successful", ())).union(operations))


def record_receipt(meta, receipt, body):
    receipt["lookup_errors"] = [key for key in contract.completion_policy()["lookup_errors"]
                                if isinstance(body, dict) and body.get(key)]
    operations = receipt_operations(receipt)
    receipt["counts_for_completion"] = bool(operations)
    apply(meta, operations)


_DECISION_FIELDS = ("practice_id", "status", "transitions", "dispatch", "return_to", "destination", "caller", "todo")


def _turns(practices, first, last=None, fields=_DECISION_FIELDS):
    if hasattr(practices, "numbered"):
        end = practices.last if last is None else last
        if end is not None and first <= end:
            yield from practices.numbered(first, end, fields)
    else:
        batch = []
        for turn in reversed(practices):
            if turn["practice_id"] < first:
                break
            if last is None or turn["practice_id"] <= last:
                batch.append(turn)
        yield from reversed(batch)


def restore(rec):
    """Rebuild this root's cache only when opening a recorded checkpoint."""
    meta = rec["meta"]
    reset(meta)
    root = meta.get("request_number")
    if not root or not frames.requirements(meta):
        return
    turns = _turns(rec["practices"], root, fields=_DECISION_FIELDS + ("observations",))
    for turn, operations in _project(turns, root):
        if turn.get("status") == "rejected":
            continue
        number = turn["practice_id"]
        apply(meta, operations)
        for invocation, receipt in turn.get("observations", {}).items():
            if receipt.get("number") == number and receipt.get("invocation") == invocation:
                apply(meta, receipt_operations(receipt))


def batch_decisions(required, current, number, practices):
    """A fresh batch can include explicit delegations inside a Checklist step."""
    policy = contract.completion_policy()
    previous = current.get("previous")
    if previous and "diagnostic" not in current and set(required).intersection(
            (policy["accepted_batch"], *policy["returned_roles"].values())):
        yield from _turns(practices, previous, number - 1)


def results(required, receipts, decisions, root):
    """Describe only events in the batch returning to the root, using the same reducers."""
    names = {op.partition(".")[0] for op in required}
    lines = []
    for receipt in receipts:
        if receipt["name"] not in names:
            continue
        satisfied = [op for op in receipt_operations(receipt) if op in required]
        fields = dict(id=receipt["invocation"], operation=receipt.get("operation") or receipt["name"],
                      status=contract.receipt_status(receipt))
        if satisfied:
            lines.append(contract.text("requirements", "credited", satisfied=", ".join(satisfied), **fields))
        else:
            lines.append(contract.text("requirements", "uncredited", **fields))
    for turn, operations in _project(decisions, root):
        for operation in operations:
            if operation in required:
                if turn.get("return_to"):
                    lines.append(contract.text("requirements", "delegated", id=turn["return_to"]["invocation"],
                                               number=turn["practice_id"], satisfied=operation))
                else:
                    lines.append(contract.text("requirements", "accepted", number=turn["practice_id"],
                                               satisfied=operation))
    return "\n".join(lines)
