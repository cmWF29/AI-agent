"""Structured Todo wire format. Only the caller supplies operation values and destinations."""
from copy import deepcopy
import re

import fastjsonschema

from . import _schema
from . import _graph as graph
from . import _contract as contract


def manual(target, *, strict=False, native=False):
    facts = dict(strict=strict, json=not strict and not native, structured=not native, native=native)
    rules = contract.assemble(facts, dict(number=1, names=""))["rules"]
    return contract.section("descriptions")[target] + "\n" + rules


def structured(ctx, cfg=None):
    base = (cfg or ctx.cfg.get("llm") or {}).get("base_url") or ""
    return base.rstrip("/") in ("http://127.0.0.1:11434/v1", "http://localhost:11434/v1",
                                "https://api.deepseek.com/anthropic")


def _object(**fields):
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def response_format(entries):
    operations = []
    for entry in entries:
        args = entry["parameters"]
        if entry["name"] == "done":
            result = args
            if entry.get("description"):
                result["description"] = entry["description"]
        else:
            operation = _object(name=dict(type="string", enum=[entry["name"]]), arguments=args)
            if entry.get("description"):
                operation["description"] = entry["description"]
            operations.append(operation)
    todo = next(t for t in contract.section("controls") if t["name"] == "todo")
    fields = _schema.arguments(todo)["properties"]
    fields["tools"]["items"] = dict(anyOf=operations)
    receive = fields.pop("receive")
    tools = fields.pop("tools")
    work = _object(tools=tools, **fields)
    plan = _object(todos=dict(type="array", items=deepcopy(work), minItems=1))
    work["properties"]["receive"] = dict(receive, description=contract.section("descriptions")["structured_receive"])
    plan["properties"]["following"] = dict(type="array", items=work,
                                          description=contract.section("descriptions")["structured_receive"])
    here = dict(type="array", minItems=1, items=tools["items"], description=contract.section("descriptions")["here"])
    schema = dict(anyOf=[plan, _object(done=result), _object(here=here)])
    return dict(type="json_schema", json_schema=dict(name="todo", strict=True, schema=schema))


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(contract.text("unique", "duplicate", item_key=f'{key!r}'))
        result[key] = value
    return result


def _invalid(token):
    raise ValueError(contract.text("invalid", "token", token=token))


def load_arguments(text):
    return contract.codec().loads(text, object_pairs_hook=_unique, parse_constant=_invalid)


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
        if not option["required"]:
            if keys.keys() <= properties.keys():
                matched.append((option, keys))
            continue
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
            changes.append(contract.text("normalize", "object", path=path))
        selected = _matching_forms(value, choices)
        if len(selected) != 1:
            return value
        spec = selected[0]
    kind = spec.get("type")
    if isinstance(value, str) and kind in ("array", "object") and value.lstrip().startswith(("[", "{")):
        value = load_arguments(value)
        changes.append(contract.text("normalize", "decoded", path=path, kind=kind))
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
            raise ValueError(contract.text("normalize", "conflict", path=path, dest=dest))
        seen.add(dest)
        if (child is None and dest != "receive" and dest in props and dest not in spec.get("required", [])
                and props[dest].get("type") in ("string", "integer", "number", "boolean", "array", "object")):
            changes.append(contract.text("normalize", "omitted", path=path, dest=dest))
            continue
        if key != dest:
            changes.append(contract.text("normalize", "renamed", path=path, item_key=key, dest=dest))
        result[dest] = _normalize(child, props.get(dest, {}), f"{path}.{dest}", changes)
    return result


def _validate_slot(slot, spec, path):
    args = spec["properties"]["arguments"]
    supplied = slot.get("arguments")
    field = f"{path}.{slot['name']}.arguments"
    if slot["name"] == "archive" and isinstance(supplied, dict):
        number = supplied.get("number")
        if type(number) is not int or number < 1:
            raise ValueError(f"{field}: {contract.text('diagnostics', 'archive_reference')}")
    variants = args.get("anyOf", [])
    if isinstance(supplied, dict) and variants:
        selected = _matching_forms(supplied, variants)
        if len(selected) != 1:
            forms = [_schema.usage(option) for option in variants]
            raise ValueError(contract.text("validate_slot", "choice", field=field, value=' or '.join(forms)))
        args = selected[0]
    try:
        fastjsonschema.compile(args, use_default=False)(supplied)
    except fastjsonschema.JsonSchemaValueException as exc:
        form = _schema.usage(args) or "empty object"
        raise ValueError(contract.text("validate_slot", "form", field=field, message=exc.message, form=form)) from exc


def validate_native(batch, tools):
    fields = tools[0]["function"]["parameters"]["properties"]
    forms = fields["tools"]["items"]["oneOf"]
    by_name = {v["properties"]["name"]["enum"][0]: v for v in forms}
    for i, todo in enumerate(batch):
        for j, slot in enumerate(todo.get("here", todo.get("tools", []))):
            name = slot["name"]
            path = f"here[{j}]" if "here" in todo else f"todo[{i}].tools[{j}]"
            if name not in by_name:
                raise graph.Gap(contract.text("repair", "unknown", path=path, supplied=repr(name),
                                              value=", ".join(by_name)))
            try:
                _validate_slot(slot, by_name[name], path)
            except ValueError as exc:
                raise graph.Gap(str(exc)) from exc


def _repair(data, schema, changes):
    work, answer, local = schema["anyOf"]
    if not isinstance(data, dict):
        return data
    if len(data) == 1 and _name(next(iter(data)), ("todos", "following", "done")) == "done":
        return _normalize(data, answer, "$", changes)
    here = len(data) == 1 and _name(next(iter(data)), ("here",)) == "here"
    data = _normalize(data, local if here else work, "$", changes)
    if here:
        data = {"todos": [{"tools": data["here"]}]}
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
            if here:
                path = f"here[{j}]"
            slot = _normalize(item, _object(name={}, arguments={}), path, changes)
            supplied = slot.get("name")
            name = supplied
            if name == "todo":
                raise ValueError(contract.text("repair", "nested", path=path))
            if name == "done":
                raise ValueError(contract.text("repair", "done", path=path))
            if not isinstance(name, str) or name not in by_name:
                raise ValueError(contract.text("repair", "unknown", path=path, supplied=f'{supplied!r}', value=', '.join(by_name)))
            slot = _normalize(slot, by_name[name], path, changes)
            _validate_slot(slot, by_name[name], path)
            todo["tools"][j] = slot
    return {"here": data["todos"][0]["tools"]} if here else data


def _load_decision(raw, changes):
    try:
        return load_arguments(raw)
    except contract.codec().JSONDecodeError as error:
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
        changes.append(contract.text("load_decision", "closed", value=expected[-1], pos=error.pos))
        return data


def decode(text, response, turn, wrapped=False):
    schema = response["json_schema"]["schema"]
    changes = []
    try:
        raw = (text or "").strip()
        block = re.fullmatch(r"[^{}\[\]]*?```(?:json)?\s*(.*?)\s*```", raw, flags=re.S | re.I)
        if block and raw.count("```") == 2:
            raw = block.group(1)
            changes.append(contract.text("decode", "fenced"))
        data = _load_decision(raw, changes)
        if wrapped:
            if wrapped == "done":
                data = dict(done=data)
                changes.append(contract.text("decode", "native_done"))
            elif isinstance(data, dict) and set(data) == {"decision"}:
                data = data["decision"]
            elif isinstance(data, dict) and set(data) in ({"todos"}, {"todos", "following"}, {"done"}, {"here"}):
                changes.append("Restored todo.decision envelope")
            else:
                raise ValueError(contract.text("decode", "function"))
            if isinstance(data, dict) and isinstance(data.get("following"), list):
                for item in data["following"]:
                    if isinstance(item, dict) and "receive" in item and item["receive"] is None:
                        del item["receive"]
                        changes.append(contract.text("decode", "receive"))
        data = _repair(data, schema, changes)
        if not isinstance(data, dict) or set(data) not in ({"todos"}, {"todos", "following"}, {"done"}, {"here"}):
            raise ValueError(contract.text("decode", "decision"))
        branch = next(b for b in schema["anyOf"] if b["required"][0] in data)
        fastjsonschema.compile(branch, use_default=False)(data)
    except (ValueError, TypeError, fastjsonschema.JsonSchemaException) as exc:
        raise graph.Gap(contract.text("decode", "json", exc=exc)) from exc
    if "here" in data:
        batch = [data]
    elif "done" in data:
        batch = [dict(tools=[dict(name="done", arguments=data["done"])])]
    else:
        batch = [*data["todos"], *data.get("following", [])]
    turn["format_changes"] = changes
    return batch
