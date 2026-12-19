"""Structured Todo wire format. Only the caller supplies operation values and destinations."""
from copy import deepcopy
import json
import re

import fastjsonschema

from . import _graph as graph


ARCHIVE_REFERENCE_ERROR = ('Archive requires a known positive practice number. No lookup ran. A Todo position or Checklist '
                           'ID is not a practice number. If you need to find the record, put '
                           '{"name":"memory","arguments":{"query":"<distinctive details>"}} in tools with your own query. '
                           'Let the recipient use the observed number in a new Todo.')

TODO = ("Organize your own thinking and action. Each Todo gives a focused part to another AI with no prior "
        "conversation. It can think, act and issue further Todos just as you can.")
PLANNING = ("What would advance this input? When several parts can be assigned now, give each a Todo in one batch. "
            "You can investigate separate questions or sources this way and combine the replies yourself. "
            "A single Todo can resolve one uncertainty. Nothing in this batch has run yet.")
INPUT = ("Speak directly to the receiving AI. Give the goal, its particular part, exact names and paths, relevant evidence, failures "
         "and unknowns. Explain how to use the material it will receive and exactly what to send back so you "
         "can continue. Could it start from that message alone? Fill in missing context without inventing results.")
RECEIVE = ("Siblings have separate contexts. To pass a reply, set the receive field on the recipient. "
           "Mentioning the source in input does not pass its text. Use earlier positions starting at 1. "
           "Omit receive for independent work.")
CALLABLE = ("Call a suitable listed tool directly. Copy supplied values exactly, including spaces. "
            "Use {} for no arguments. Repeating a tool with identical arguments rejects the entire batch. "
            "Use means to find a missing tool. ")
TOOLS = CALLABLE + ("All arguments are fixed when you submit. Hive runs these operations in order before the receiving AI starts. "
         "No result fills a later argument. If you need a value from a lookup, schedule the lookup alone and tell "
         "the recipient to use the observed value in a new Todo. Preserve supplied paths and identifiers. "
         "Use [] for thought or work with supplied material.")
HANDOFF = ("The recipient sees its assignment, selected replies, then tool results. A failed result does not cancel "
           "later tools. Hive finishes each Todo and its descendants before the next. After the batch you receive "
           "all assignments paired with their replies in order. Combine the findings yourself.")
DONE_INPUT = ("Write the reply itself, with the requested results and any limits that matter. "
              "Base claims about actions and observations on what actually happened.")

STRUCTURED_PLAN = ("Delegate one or more parts in a single batch. Use one Todo per assignment. "
                "You collect and combine their replies yourself.")
STRUCTURED_RECEIVE = ("Put independent assignments in todos. Append dependent assignments in following. Each AI starts without your conversation. "
                      "Only a following Todo can request earlier replies. For example [1] on Todo 2 receives "
                      "the first reply. Omit receive for independent work.")
STRUCTURED_INPUT = ('Write directly to an AI with no parent history. Include the goal, its part, relevant '
                 'observations, exact names and paths, failures and unknowns, how to use the material and what to send back.')
STRUCTURED_TOOLS = CALLABLE + ('Only this list runs operations. [] means no operations. Arguments are fixed now. If a value is '
                 'unknown, schedule the lookup and let the recipient use its result in a new Todo.')
STRUCTURED_HANDOFF = ('Hive runs each Todo and its descendants before the next. Each AI receives your message, selected '
                   'sibling replies, then results of its ordered tools. You resume with each assignment and its '
                   'reply.')


def batch_text(plan, message, receive, tools, handoff):
    return "\n".join((plan, "input - " + message, "receive - " + receive, "tools - " + tools, handoff))


BATCH = batch_text(PLANNING, INPUT, RECEIVE, TOOLS, HANDOFF)
STRUCTURED_BATCH = batch_text(STRUCTURED_PLAN, STRUCTURED_INPUT, STRUCTURED_RECEIVE, STRUCTURED_TOOLS, STRUCTURED_HANDOFF)

RESULT_GUIDE = ("You have working tools. Never simulate them. "
                "For a request that needs live data or a change, make the real call in todos[].tools. "
                "If the supplied evidence already satisfies the request, reply directly without repeating work.")

FOLLOWUP_GUIDE = ("A tool match is a possibility. If it fits, call it directly in tools using the supplied values. "
                  "When you have enough to reply, use Done in the requested form.")
DECISION_GUIDE = ("What does this input require, and what has actually happened? A match only describes an available tool. "
                  "For work still needed, put the operation in todos[].tools and tell the receiving AI what to return. "
                  "For work that needs no tool, use []. Use Done for your actual reply. Never invent a result.")


DECISION = ('To use a tool, output {"todos":[{"input":"message to the receiving AI","tools":[{"name":"operation","arguments":{}}]}]}. '
            'Use real arguments. '
            'For dependent work: {"todos":[{"input":"Find and return the evidence.","tools":[]}],"following":['
            '{"input":"Evaluate the evidence you receive.","tools":[],"receive":[1]}]}. '
            'For a reply use {"done":{"input":"your answer"}}. Choose one.')
WORK = DECISION + " Replace placeholders with your own values."
RETURN = """Return: {"done":{"input":"<complete output>"}}. Done returns the supplied text immediately. A child may add "deliver":true to the done object to also send its output to the user."""
RULES = "\n".join((TODO, STRUCTURED_BATCH, WORK, RETURN))


def manual(target):
    if target == "done":
        return RETURN + " " + DONE_INPUT
    return RULES


def structured(ctx, cfg=None):
    base = (cfg or ctx.cfg.get("llm") or {}).get("base_url") or ""
    return base.rstrip("/") in ("http://127.0.0.1:11434/v1", "http://localhost:11434/v1",
                                "https://api.deepseek.com/anthropic")


def _object(**fields):
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def _subset(args, required, optional):
    names = list(dict.fromkeys(required + optional))
    return dict(type="object", required=list(dict.fromkeys(required)), additionalProperties=False,
                properties={name: deepcopy(args["properties"][name]) for name in names})


def _arguments(entry, spec):
    args = deepcopy(entry["parameters"])
    args["additionalProperties"] = False
    bounds = {"memory": {"before": 1}, "archive": {"number": 1, "result": 1, "offset": 0, "limit": 1},
              "context": {"offset": 0, "rank": 1, "limit": 1}}
    strings = {"memory": ("query", "tool"), "archive": ("part", "keyword"), "means": ("query",)}
    for key, minimum in bounds.get(entry["name"], {}).items():
        if key in args["properties"]:
            args["properties"][key]["minimum"] = minimum
    for key in strings.get(entry["name"], ()):
        if key in args["properties"]:
            args["properties"][key]["minLength"] = 1
    if entry["name"] == "archive":
        reading = ["keyword", "offset", "limit"]
        source = _subset(args, ["number", "view", "part"], reading)
        source["properties"]["view"]["enum"] = ["input", "output"]
        receipt = _subset(args, ["number", "result"], ["view", *reading])
        receipt["properties"]["view"]["enum"] = ["input"]
        return {"anyOf": [_subset(args, ["number"], ["view", *reading]), receipt, source]}
    for selector in spec.get("params", []):
        variants = selector.get("variants")
        if not variants:
            continue
        choices = []
        for action, fields in variants.items():
            required = [selector["name"], *args.get("required", []), *fields.get("required", [])]
            choice = _subset(args, required, fields.get("optional", []))
            choice["properties"][selector["name"]] = dict(type="string", enum=[action])
            choices.append(choice)
        return {"anyOf": choices}
    return args


def response_format(entries, specs=()):
    index = {s["name"]: s for s in specs}
    operations = []
    for entry in entries:
        args = _arguments(entry, index.get(entry["name"], {}))
        if entry["name"] == "done":
            result = args
            result["properties"]["input"]["minLength"] = 1
        else:
            operation = _object(name=dict(type="string", enum=[entry["name"]]), arguments=args)
            if entry.get("description"):
                operation["description"] = entry["description"]
            operations.append(operation)
    work = _object(input=dict(type="string", minLength=1, description=STRUCTURED_INPUT),
                   tools=dict(type="array", items=dict(anyOf=operations),
                              description=STRUCTURED_TOOLS))
    plan = _object(todos=dict(type="array", items=deepcopy(work), minItems=1))
    work["properties"]["receive"] = dict(type="array", items=dict(type="integer", minimum=1),
                                        description=STRUCTURED_RECEIVE)
    plan["properties"]["following"] = dict(type="array", items=work,
                                          description=STRUCTURED_PLAN)
    schema = dict(anyOf=[plan, _object(done=result)])
    return dict(type="json_schema", json_schema=dict(name="todo", strict=True, schema=schema))


def instructions(entries):
    names = ", ".join(e["name"] for e in entries if e["name"] != "done")
    return f"Callable here in Todo tools: {names}. Only this list is available for this decision."


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key {key!r}.")
        result[key] = value
    return result


def _invalid(token):
    raise ValueError(f"{token} is not a JSON value.")


def load_arguments(text):
    return json.loads(text, object_pairs_hook=_unique, parse_constant=_invalid)


def _name(key, choices):
    if not isinstance(key, str) or key in choices:
        return key

    def compact(text):
        return text.replace("_", "").replace("-", "").casefold()

    matches = [name for name in choices if compact(name) == compact(key)]
    return matches[0] if len(matches) == 1 else key


def _matching_forms(value, choices):
    if not isinstance(value, dict):
        return []
    matched = []
    for option in choices:
        properties = option["properties"]
        keys = {_name(key, properties): val for key, val in value.items()}
        first = option["required"][0]
        enum = properties[first].get("enum")
        if first in keys and (not enum or keys[first] in enum):
            matched.append((option, keys))
    if len(matched) <= 1:
        return [opt for opt, _ in matched]
    return [opt for opt, keys in matched if set(opt["required"]) <= keys.keys() <= opt["properties"].keys()]


def _normalize(value, spec, path, changes):
    if path.endswith(".arguments") and "anyOf" in spec and all(s.get("type") == "object" for s in spec["anyOf"]):
        choices = spec["anyOf"]
        if isinstance(value, str) and value.lstrip().startswith("{"):
            value = load_arguments(value)
            changes.append(f"{path}: decoded JSON object")
        selected = _matching_forms(value, choices)
        if len(selected) != 1:
            return value
        spec = selected[0]
    kind = spec.get("type")
    if isinstance(value, str) and kind in ("array", "object") and value.lstrip().startswith(("[", "{")):
        value = load_arguments(value)
        changes.append(f"{path}: decoded JSON {kind}")
    if kind == "array" and isinstance(value, list):
        return [_normalize(x, spec.get("items", {}), f"{path}[{i}]", changes) for i, x in enumerate(value)]
    if kind != "object" or not isinstance(value, dict):
        return value
    props = spec.get("properties", {})
    result = {}
    seen = set()
    for key, child in value.items():
        dest = _name(key, props)
        if dest in seen:
            raise ValueError(f"{path}: conflicting values for {dest}.")
        seen.add(dest)
        if (child is None and dest != "receive" and dest in props and dest not in spec.get("required", [])
                and props[dest].get("type") in ("string", "integer", "number", "boolean", "array", "object")):
            changes.append(f"{path}: omitted optional null {dest}")
            continue
        if key != dest:
            changes.append(f"{path}: {key} -> {dest}")
        result[dest] = _normalize(child, props.get(dest, {}), f"{path}.{dest}", changes)
    return result


def _validate_slot(slot, spec, path):
    args = spec["properties"]["arguments"]
    supplied = slot.get("arguments")
    field = f"{path}.{slot['name']}.arguments"
    if slot["name"] == "archive" and isinstance(supplied, dict):
        number = supplied.get("number")
        if type(number) is not int or number < 1:
            raise ValueError(f"{field}: {ARCHIVE_REFERENCE_ERROR}")
    variants = args.get("anyOf", [])
    if isinstance(supplied, dict) and variants:
        selected = _matching_forms(supplied, variants)
        if len(selected) != 1:
            forms = []
            for option in variants:
                form = []
                for key in option["required"]:
                    names = option["properties"][key].get("enum")
                    form.append(key + ("=" + "|".join(names) if names else ""))
                forms.append(", ".join(form))
            raise ValueError(f"{field}: choose one of {' or '.join(forms)}.")
        args = selected[0]
    try:
        fastjsonschema.compile(args, use_default=False)(supplied)
    except fastjsonschema.JsonSchemaValueException as exc:
        required = set(args.get("required", []))
        fields = [name if name in required else f"[{name}]" for name in args.get("properties", {})]
        form = ", ".join(fields) or "empty object"
        raise ValueError(f"{field}: {exc.message}. Fields for this form (brackets optional): {form}.") from exc


def _repair(data, schema, changes):
    work, answer = schema["anyOf"]
    if not isinstance(data, dict):
        return data
    if len(data) == 1 and _name(next(iter(data)), ("todos", "following", "done")) == "done":
        return _normalize(data, answer, "$", changes)
    data = _normalize(data, work, "$", changes)
    variants = work["properties"]["todos"]["items"]["properties"]["tools"]["items"]["anyOf"]
    by_name = {v["properties"]["name"]["enum"][0]: v for v in variants}
    if not isinstance(data.get("todos"), list) or not isinstance(data.get("following", []), list):
        return data
    count = len(data["todos"])
    for i, todo in enumerate([*data["todos"], *data.get("following", [])]):
        if not isinstance(todo, dict) or not isinstance(todo.get("tools"), list):
            continue
        for j, item in enumerate(todo["tools"]):
            if not isinstance(item, dict):
                continue
            path = (f"todos[{i}]" if i < count else f"following[{i-count}]") + f".tools[{j}]"
            slot = _normalize(item, _object(name={}, arguments={}), path, changes)
            supplied = slot.get("name")
            name = _name(supplied, by_name)
            if name == "todo":
                raise ValueError(f"{path}: put siblings in following. Use receive for earlier outputs. Each Todo can issue its own Todos.")
            if name == "done":
                raise ValueError(f"{path}: use done alone at the top level. {RETURN}")
            if not isinstance(name, str) or name not in by_name:
                raise ValueError(f"{path}: {supplied!r} is unavailable in tools. Choose from {', '.join(by_name)}. "
                                 "Use a listed operation directly. For a missing one, use means with collection=tools and its name or capability.")
            if name != supplied:
                changes.append(f"{path}: {supplied} -> {name}")
            slot["name"] = name
            slot = _normalize(slot, by_name[name], path, changes)
            _validate_slot(slot, by_name[name], path)
            todo["tools"][j] = slot
    return data


def _load_decision(raw, changes):
    try:
        return load_arguments(raw)
    except json.JSONDecodeError as error:
        if error.pos >= len(raw) or raw[error.pos] not in "]}":
            raise
        expected = []
        quoted = escaped = False
        for ch in raw[:error.pos]:
            if escaped:
                escaped = False
            elif quoted and ch == "\\":
                escaped = True
            elif ch == '"':
                quoted = not quoted
            elif not quoted and ch in "[{":
                expected.append("]" if ch == "[" else "}")
            elif not quoted and ch in "]}":
                if not expected or ch != expected.pop():
                    raise
        if quoted or len(expected) < 2 or expected[-2] != raw[error.pos] or expected[-1] == raw[error.pos]:
            raise
        fixed = raw[:error.pos] + expected[-1] + raw[error.pos:]
        data = load_arguments(fixed)
        changes.append(f"Inserted {expected[-1]} at character {error.pos}")
        return data


def decode(text, response, turn, wrapped=False):
    schema = response["json_schema"]["schema"]
    changes = []
    try:
        raw = (text or "").strip()
        block = re.fullmatch(r"[^{}\[\]]*?```(?:json)?\s*(.*?)\s*```", raw, flags=re.S | re.I)
        if block and raw.count("```") == 2:
            raw = block.group(1)
            changes.append("Extracted sole fenced JSON object")
        data = _load_decision(raw, changes)
        if wrapped:
            if wrapped == "done":
                data = dict(done=data)
                changes.append("Wrapped native done as todo.decision.done")
            elif isinstance(data, dict) and set(data) == {"decision"}:
                data = data["decision"]
            elif isinstance(data, dict) and set(data) in ({"todos"}, {"todos", "following"}, {"done"}):
                changes.append("Restored todo.decision envelope")
            else:
                raise ValueError("Expected the todo function's decision argument.")
            if isinstance(data, dict) and isinstance(data.get("following"), list):
                for item in data["following"]:
                    if isinstance(item, dict) and "receive" in item and item["receive"] is None:
                        del item["receive"]
                        changes.append("Omitted optional null receive")
        data = _repair(data, schema, changes)
        if not isinstance(data, dict) or set(data) not in ({"todos"}, {"todos", "following"}, {"done"}):
            raise ValueError("Return todos with optional following, or done alone.")
        branch = schema["anyOf"][int("done" in data)]
        fastjsonschema.compile(branch, use_default=False)(data)
    except (ValueError, TypeError, fastjsonschema.JsonSchemaException) as exc:
        raise graph.Gap(f"Invalid Todo JSON. {exc}") from exc
    if "done" in data:
        batch = [dict(tools=[dict(name="done", arguments=data["done"])])]
    else:
        batch = [*data["todos"], *data.get("following", [])]
    turn["format_changes"] = changes
    return batch
