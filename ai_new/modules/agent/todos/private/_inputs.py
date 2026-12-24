"""Project frame events and check the request at the model boundary."""

from collections import deque

from . import _contract as contract
from . import _schema


def projection(frame, fresh):
    policy = contract.input_policy()
    event = frame.get("prepared_by")
    if not event:
        event = frame["events"][-1]["event"] if frame["events"] else "reject" if frame.get("diagnostic") else "assembled"
    if frame["state"] != "preparing" or event not in policy["preparing"]:
        raise ValueError(f"Unmapped model input transition: {frame['state']}/{event}")
    scope = ("step" if frame.get("step_method") else "child" if frame.get("caller") else
             "reflection" if frame.get("reflection") else frame.get("entry", "initial"))
    origin = policy["scopes"][scope]
    return dict(event=event, phase=policy["preparing"][event], scope=scope, origin=origin,
                caller=frame.get("caller"), previous=frame.get("previous"),
                received=[r["number"] for r in frame.get("received", [])],
                returned=[r["number"] for r in frame["history"][-1]["returns"]]
                if frame["history"] and frame["history"][-1]["owner"] == frame.get("previous") else [],
                receipts=[dict(id=r["invocation"], ok=r["ok"]) for r in fresh])


def system(focus, prefix, notes, scores, hint):
    state = focus.get("state", "")
    guidance = hint + focus.get("decision", "")
    if "prefix_ends" not in focus:
        return prefix + ("\n" + notes if notes else "") + scores + state + guidance
    base, rules = focus["prefix_ends"]
    fragments = dict(base=prefix[:base], rules=prefix[base:rules], tools=prefix[rules:],
                     notes="\n" + notes if notes else "", scores=scores, state=state, guidance=guidance)
    order = contract.input_policy()["system"]
    if set(order) != fragments.keys() or len(order) != len(fragments):
        raise ValueError("Each system section must appear exactly once in execution.yaml.")
    ends, body = [], ""
    for key in order:
        body += fragments[key]
        ends.append(len(body))
    focus["system_map"] = dict(system_order=order, system_ends=ends)
    return body


def check(messages, mapping, channel):
    """Only check representation. A failed operation is still a complete receipt."""
    policy = contract.input_policy()
    if channel not in policy["channels"] or [m["role"] for m in messages[:2]] != ["system", "user"]:
        raise ValueError(f"Invalid request envelope for {channel}.")
    ends = mapping["system_ends"]
    if (mapping["system_order"] != policy["system"] or len(ends) != len(policy["system"])
            or ends != sorted(ends) or ends[0] <= 0 or ends[-1] != len(messages[0]["content"])):
        raise ValueError("System section boundaries do not cover the current request.")
    pending, seen = deque(), set()
    for index, message in enumerate(messages[1:], 1):
        role = message["role"]
        key = f"messages.{index}.{role}"
        if role not in policy["messages"] or (channel == "json_schema" and role != "user"):
            raise ValueError(f"Undeclared role for {channel} at {key}.")
        if pending and role != "tool":
            raise ValueError(f"Missing tool receipt before {key}.")
        if role == "assistant":
            calls = message.get("tool_calls")
            if not calls or "submission" not in policy["messages"][role]:
                raise ValueError(f"Missing recorded submission at {key}.")
            for call in calls:
                token = call["id"]
                if not token or token in seen:
                    raise ValueError(f"Invalid or repeated call ID at {key}.")
                seen.add(token)
                pending.append((token, call["function"]["name"]))
            continue
        if role == "tool":
            pair = (message.get("tool_call_id"), message.get("tool_name"))
            if not pending or pending.popleft() != pair:
                raise ValueError(f"Unexpected tool receipt at {key}: {pair}")
        parts = mapping["parts"] if index == 1 else mapping.get("message_parts", {}).get(key, [])
        if not parts or any(p["kind"] not in policy["messages"][role] or p["length"] < 0 for p in parts):
            raise ValueError(f"Unknown or missing source at {key}.")
        if sum(p["length"] for p in parts) != len(message["content"]):
            raise ValueError(f"Source spans do not cover {key}.")
        for part in parts:
            limit = part["length"] - part.get("prefix", 0) - part.get("suffix", 0)
            offset = 0
            for span in part.get("authored", ()):
                if span["start"] < offset or span["length"] < 0 or span["start"] + span["length"] > limit:
                    raise ValueError(f"Invalid assignment field range at {key}: {span['field']}")
                offset = span["start"] + span["length"]
    if pending:
        raise ValueError(f"Missing receipts for {pending}.")


def check_request(turn, messages, signatures, correction):
    mapping = turn["input_map"]
    channel = "json_schema" if correction else "native"
    definitions = _schema.correction_tools(correction["json_schema"]["schema"]) if correction else signatures
    names = [tool["function"]["name"] for tool in definitions]
    if mapping["state"]["channel"] != channel or names != turn["offered"] or len(names) != len(set(names)):
        raise ValueError(f"Offered definitions differ from the recorded {channel} request.")
    check(messages, mapping, channel)
