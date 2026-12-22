"""Validate native calls against the exact operations offered in this turn."""

import fastjsonschema

from . import _schema
from . import _graph as graph
from . import _contract as contract


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(contract.text("unique", "duplicate", item_key=f'{key!r}'))
        result[key] = value
    return result


def _invalid(token):
    raise ValueError(contract.text("invalid", "token", token=token))


def load_arguments(text, path, kind):
    try:
        return contract.codec().loads(text, object_pairs_hook=_unique, parse_constant=_invalid)
    except ValueError as exc:
        raise ValueError(contract.text("normalize", "malformed", path=path, kind=kind, reason=str(exc))) from exc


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
            value = load_arguments(value, path, "object")
            changes.append(contract.text("normalize", "object", path=path))
        selected = _matching_forms(value, choices)
        if len(selected) != 1:
            return value
        spec = selected[0]
    kind = spec.get("type")
    if isinstance(value, str) and kind in ("array", "object") and value.lstrip().startswith(("[", "{")):
        value = load_arguments(value, path, kind)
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
    args = spec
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
        location = field + exc.name.removeprefix("data")
        if exc.rule == "required":
            missing = [location + "." + key for key in exc.definition["required"] if key not in exc.value]
            raise ValueError(contract.text("validate_slot", "missing", fields=", ".join(missing))) from exc
        if exc.rule == "pattern" and exc.definition["pattern"] == r"\S":
            raise ValueError(contract.text("validate_slot", "nonblank", field=location)) from exc
        form = _schema.usage(args) or "empty object"
        message = exc.message.removeprefix(exc.name).lstrip()
        raise ValueError(contract.text("validate_slot", "form", field=location, message=message, form=form)) from exc


def handoffs(batch):
    todo = next(t for t in contract.section("controls") if t["name"] == "todo")
    schema = _schema.arguments(todo)["properties"]["input"]
    validate = fastjsonschema.compile(schema, use_default=False)
    for index, item in enumerate(batch, 1):
        value = item["input"]
        try:
            validate(value)
            for key in schema["required"]:
                if not value[key].strip():
                    raise ValueError(f"{key} is blank.")
        except (ValueError, fastjsonschema.JsonSchemaException) as exc:
            raise graph.Gap(contract.text("validate", "handoff", index=index, reason=str(exc))) from exc
        item["input"] = "\n".join(f"[{key}]\n{value[key]}" for key in schema["required"])
    return batch


def envelope_error(text, tools):
    """Detect a whole operation envelope. Never convert assistant prose into a call."""
    if not text.lstrip().startswith(("{", "[")):
        return None
    try:
        value = contract.codec().loads(text, parse_constant=_invalid)
    except (ValueError, RecursionError):
        return None
    offered = {t["function"]["name"] for t in tools}
    for row in value if isinstance(value, list) else [value]:
        if not isinstance(row, dict):
            continue
        if "todo" in row and "input" in row:
            return contract.text("repair", "conflict")
        if ({"name", "arguments"} <= row.keys()
                or isinstance(row.get("function"), dict) and "name" in row["function"]
                or any(isinstance(row.get(k), list) for k in ("tool_calls", "calls", "todos", "here"))
                or any(_name(k, offered) in offered and isinstance(v, dict) for k, v in row.items())):
            return contract.text("repair", "bare")
    return None


def correction(text, tools, turn):
    try:
        decision = load_arguments(text, "decision", "object")
        schema = _schema.correction(tools)["json_schema"]["schema"]
        fastjsonschema.compile(schema, use_default=False)(decision)
        if "reply" in decision:
            if not decision["reply"].strip():
                raise graph.Gap(contract.text("validate", "empty"))
            return [], decision["reply"]
        turn["format_repairs"] = [contract.text("repair", "corrected")]
        return [dict(function=op) for op in decision["calls"]], None
    except (TypeError, ValueError, RecursionError, fastjsonschema.JsonSchemaException) as exc:
        raise graph.Gap(contract.text("repair", "invalid")) from exc


def parse_native(calls, tools, turn):
    offered = {t["function"]["name"]: t["function"]["parameters"] for t in tools}
    changes = []
    operations = []
    try:
        for i, call in enumerate(calls, 1):
            fn = call.get("function") if isinstance(call, dict) else None
            if not isinstance(fn, dict) or not isinstance(fn.get("name"), str):
                raise ValueError(contract.text("decode", "native_invalid", index=i))
            name = _name(fn["name"], offered)
            path = f"call[{i}]"
            if name not in offered:
                raise ValueError(contract.text("repair", "unknown", path=path, supplied=repr(fn["name"]),
                                               value=", ".join(offered)))
            if name != fn["name"]:
                changes.append(contract.text("normalize", "renamed", path=path, item_key=fn["name"], dest=name))
            field = f"{path}.{name}.arguments"
            args = fn.get("arguments")
            if isinstance(args, str):
                args = load_arguments(args, field, "object")
            spec = offered[name]
            if not isinstance(args, dict):
                raise ValueError(contract.text("decode", "native_invalid", index=i))
            if (set(args) == {"name", "arguments"} and args["name"] == name
                    and not {"name", "arguments"} <= spec["properties"].keys()):
                args = args["arguments"]
                changes.append(contract.text("decode", "native_wrapper", index=i))
            if name == "todo" and isinstance(args, dict) and args.get("receive", []) is None:
                args = {k: v for k, v in args.items() if k != "receive"}
                changes.append(contract.text("decode", "receive"))
            if name == "todo" and isinstance(args, dict):
                fields = set(spec["properties"]["input"]["required"])
                if set(args) - {"receive"} == fields:
                    args = dict(input={k: v for k, v in args.items() if k in fields},
                                **({"receive": args["receive"]} if "receive" in args else {}))
                    changes.append(contract.text("repair", "handoff", path=field))
            args = _normalize(args, spec, field, changes)
            item = dict(name=name, arguments=args)
            _validate_slot(item, spec, path)
            operations.append(item)
    except (ValueError, TypeError, OverflowError, RecursionError) as exc:
        raise graph.Gap(str(exc)) from exc
    finally:
        if changes:
            turn.setdefault("format_repairs", []).extend(changes)
    return operations
