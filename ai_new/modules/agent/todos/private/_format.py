"""Validate native calls against the exact operations offered in this turn."""

import ast
import re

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


def require_utf8(value, path):
    if isinstance(value, str):
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise graph.Gap(contract.text("repair", "unicode", path=path)) from exc
    elif isinstance(value, dict):
        for key, item in value.items():
            require_utf8(key, path)
            require_utf8(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value, 1):
            require_utf8(item, f"{path}[{index}]")


def load_arguments(text, path, kind):
    try:
        value = contract.codec().loads(text, object_pairs_hook=_unique, parse_constant=_invalid)
    except ValueError as exc:
        raise ValueError(contract.text("normalize", "malformed", path=path, kind=kind, reason=str(exc))) from exc
    require_utf8(value, path)
    return value


def _quoted_json(text):
    """Change quote delimiters only. The JSON decoder still checks the entire document."""
    out = []
    quote = None
    chars = iter(text)
    for ch in chars:
        if quote is None:
            if ch in ("'", '"'):
                quote = ch
                ch = '"'
        elif ch == quote:
            quote = None
            ch = '"'
        elif ch == "\\":
            escaped = next(chars, "")
            ch = "'" if quote == "'" and escaped == "'" else "\\" + escaped
        elif ch == '"':
            ch = '\\"'
        out.append(ch)
    return "".join(out)


def _container(text, path, kind, changes):
    try:
        value = load_arguments(text, path, kind)
        repair = "decoded"
    except ValueError as original:
        if "'" not in text:
            raise
        try:
            value = load_arguments(_quoted_json(text), path, kind)
        except ValueError:
            raise original from None
        repair = "quoted"
    changes.append(contract.text("normalize", repair, path=path, kind=kind))
    return value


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
        enum = _schema.keywords(properties.get(first)).get("enum")
        if first in keys and (not enum or keys[first] in enum):
            matched.append((option, keys))
    if len(matched) <= 1:
        return [opt for opt, _ in matched]
    return [opt for opt, keys in matched if set(opt["required"]) <= keys.keys() <= opt["properties"].keys()]


def _normalize(value, spec, path, changes, *, single_labels=()):
    spec = _schema.keywords(spec)
    if (path.endswith(".arguments") and "anyOf" in spec
            and all(_schema.keywords(s).get("type") == "object" for s in spec["anyOf"])):
        choices = spec["anyOf"]
        if isinstance(value, str) and value.lstrip().startswith("{"):
            value = _container(value, path, "object", changes)
        selected = _matching_forms(value, choices)
        if len(selected) != 1:
            return value
        spec = selected[0]
    kind = spec.get("type")
    if isinstance(value, str) and kind in ("array", "object") and value.lstrip().startswith(("[", "{")):
        value = _container(value, path, kind, changes)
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
        prop = _schema.keywords(props.get(dest))
        if (child is None and dest != "receive" and dest not in spec.get("required", [])
                and prop.get("type") in ("string", "integer", "number", "boolean", "array", "object")):
            changes.append(contract.text("normalize", "omitted", path=path, dest=dest))
            continue
        if key != dest:
            changes.append(contract.text("normalize", "renamed", path=path, item_key=key, dest=dest))
        if (dest in single_labels and prop.get("type") == "array" and _schema.keywords(prop.get("items")).get("type") == "string"
                and isinstance(child, str) and child.strip() and not child.lstrip().startswith(("[", "{"))):
            changes.append(contract.text("normalize", "single_label", path=f"{path}.{dest}"))
            child = [child]
        result[dest] = _normalize(child, prop, f"{path}.{dest}", changes)
    return result


def _field_feedback(reason, tool, field, locations, spec):
    help_by_path = contract.section("argument_help")
    notes = []
    for location in locations:
        suffix = location.removeprefix(field)
        prop = spec
        for key in suffix.lstrip(".").split("."):
            prop = _schema.keywords(prop.get("properties", {}).get(key))
        notes.append(help_by_path.get(tool + suffix) or prop.get("description"))
    return " ".join([reason, *dict.fromkeys(note for note in notes if note)])


def _other_forms(supplied, spec, name, variants):
    if not variants or not isinstance(supplied, dict):
        return ""
    unknown = supplied.keys() - spec["properties"].keys()
    if not unknown:
        return ""
    owners = []
    for form in variants:
        if unknown <= form["properties"].keys():
            owners.append(name + "(" + _schema.usage(form) + ")")
    if not owners:
        return ""
    return contract.text("validate_slot", "other_forms", name=name, fields=", ".join(sorted(unknown)), forms=" | ".join(owners))


def _validate_slot(slot, spec, path):
    args = spec
    supplied = slot.get("arguments")
    field = f"{path}.{slot['name']}.arguments"
    if slot["name"] == "archive" and isinstance(supplied, dict) and "number" in supplied:
        number = supplied.get("number")
        if type(number) is not int or number < 1:
            raise ValueError(f"{field}: {contract.text('diagnostics', 'archive_reference')}")
    variants = args.get("anyOf", [])
    if isinstance(supplied, dict) and variants:
        selected = _matching_forms(supplied, variants)
        if len(selected) != 1:
            forms = [_schema.usage(option) for option in variants]
            raise ValueError(contract.text("validate_slot", "choice", field=field, fields=", ".join(supplied),
                                           value=contract.text("decision_text", "choice").join(forms)))
        args = selected[0]
    try:
        fastjsonschema.compile(args, use_default=False)(supplied)
    except fastjsonschema.JsonSchemaValueException as exc:
        location = field + exc.name.removeprefix("data")
        if exc.rule == "type" and exc.definition.get("type") == "array":
            elements = exc.definition.get("items", {})
            items = (elements.get("type") if isinstance(elements, dict) else None) or contract.text("validate_slot", "item_type")
            reason = contract.text("validate_slot", "array", field=location, items=items)
            raise ValueError(_field_feedback(reason, slot["name"], field, [location], spec)) from exc
        if exc.rule == "required":
            missing = [location + "." + key for key in exc.definition["required"] if key not in exc.value]
            reason = contract.text("validate_slot", "missing", fields=", ".join(missing))
            raise ValueError(_field_feedback(reason, slot["name"], field, missing, spec)) from exc
        if ((exc.rule == "pattern" and exc.definition["pattern"] == r"\S")
                or (exc.rule == "minLength" and exc.definition["minLength"] == 1)):
            reason = contract.text("validate_slot", "nonblank", field=location)
            raise ValueError(_field_feedback(reason, slot["name"], field, [location], spec)) from exc
        if exc.rule == "pattern" and exc.definition.get("description"):
            reason = contract.text("validate_slot", "pattern", field=location)
            raise ValueError(_field_feedback(reason, slot["name"], field, [location], spec)) from exc
        form = _schema.usage(args) or contract.text("decision_text", "empty")
        message = exc.message.removeprefix(exc.name).lstrip()
        reason = contract.text("validate_slot", "form", field=location, message=message, form=form)
        if exc.rule == "additionalProperties":
            reason += _other_forms(supplied, args, slot["name"], variants)
        raise ValueError(_field_feedback(reason, slot["name"], field, [location], spec)) from exc


def handoffs(batch, *, shared=False):
    todo = next(t for t in contract.section("controls") if t["name"] == "todo")
    schema = _schema.arguments(todo)["properties"]["input"]
    validate = fastjsonschema.compile(schema, use_default=False)
    for index, item in enumerate(batch, 1):
        value = item["input"]
        try:
            validate(value)
            for key in schema["required"]:
                if not value[key].strip():
                    raise ValueError(contract.text("decision_text", "blank", name=key))
        except (ValueError, fastjsonschema.JsonSchemaException) as exc:
            raise graph.Gap(contract.text("validate", "handoff", index=index, reason=str(exc))) from exc
        lines, spans, offset = [], [], 0
        for key in schema["required"]:
            line, positions = contract.annotated("user", "shared_field" if shared else "field",
                                                 {"value"}, key=key, value=value[key])
            spans.extend(dict(p, field=key, start=offset+p["start"]) for p in positions)
            lines.append(line)
            offset += len(line) + 1
        item.update(input="\n".join(lines), authored=spans)
    return batch


def envelope_error(text, tools, turn=None):
    """Detect a whole operation envelope. Never convert assistant prose into a call."""
    text = text.strip()
    offered = {"done", *(t["function"]["name"] for t in tools), *(turn or {}).get("deferred_tools", ())}
    if (re.match(r"<(?:\|\||\uff5c\uff5c)DSML(?:\|\||\uff5c\uff5c)\s*(?:function_calls|calls|invoke)\b", text)
            or (text.startswith("<tool_call>") and text.endswith("</tool_call>"))
            or (text.startswith("[tool_call]") and text.endswith("[/tool_call]"))):
        return contract.text("repair", "bare")
    if text.endswith(")") and text.partition("(")[0].strip() in offered:
        try:
            expr = ast.parse(text, mode="eval").body
        except (SyntaxError, ValueError, RecursionError):
            return None
        if (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name)
                and expr.func.id in offered):
            if turn is not None:
                turn["requested_tools"] = [expr.func.id]
            return contract.text("repair", "bare")
    if not text.startswith(("{", "[")):
        return None
    try:
        value = contract.codec().loads(text, parse_constant=_invalid)
    except (ValueError, RecursionError):
        return None
    for row in value if isinstance(value, list) else [value]:
        if not isinstance(row, dict):
            continue
        if "todo" in row and "input" in row:
            return contract.text("repair", "conflict")
        named = [k for k, v in row.items() if isinstance(v, dict) and _name(k, offered) in offered]
        fn = row.get("function")
        if ({"name", "arguments"} <= row.keys()
                or isinstance(fn, dict) and "name" in fn
                or any(isinstance(row.get(k), list) for k in ("tool_calls", "calls", "todos", "here"))
                or named):
            if turn is not None:
                name = fn.get("name") if isinstance(fn, dict) else row.get("name")
                require_utf8(name, "name")
                turn["requested_tools"] = [name] if isinstance(name, str) else named
            return contract.text("repair", "bare")
    return None


def _invalid_decision(indices):
    if indices:
        return contract.text("repair", "note_responses", keys=", ".join(f'"{i}"' for i in indices),
                             note_choices=contract.note_choices())
    return contract.text("repair", "invalid")


def _check_correction(value, schema, indices):
    try:
        fastjsonschema.compile(schema, use_default=False)(value)
    except (TypeError, ValueError, RecursionError, fastjsonschema.JsonSchemaException) as exc:
        raise graph.Gap(_invalid_decision(indices)) from exc


def correction(text, request, turn):
    schema = request["response_format"]["json_schema"]["schema"]
    tools = _schema.request_tools(request)
    indices = turn.get("note_response_indices", ())
    try:
        value = load_arguments(text, "decision", "object")
    except graph.Gap:
        raise
    except (TypeError, ValueError, RecursionError) as exc:
        if indices:
            raise graph.Gap(_invalid_decision(indices)) from exc
        raise graph.Gap(envelope_error(text, tools, turn) or contract.text("repair", "invalid")) from exc
    if indices:
        responses = value.get("note_responses") if isinstance(value, dict) else None
        if not isinstance(responses, dict) or set(responses) != {str(i) for i in indices}:
            raise graph.Gap(_invalid_decision(indices))
        for item in responses.values():
            if not isinstance(item, dict) or (isinstance(item.get("how"), str) and not item["how"].strip()):
                raise graph.Gap(_invalid_decision(indices))
    call_keys = {"note_responses", "calls"} if indices else {"calls"}
    if isinstance(value, dict) and set(value) == call_keys and isinstance(value["calls"], list):
        rows = value["calls"]
        if all(isinstance(row, dict) and set(row) == {"name", "arguments"} for row in rows):
            value["calls"] = parse_native([dict(function=row) for row in rows], tools, turn)
    _check_correction(value, schema, indices)
    if "reply" in value and not value["reply"].strip():
        raise graph.Gap(contract.text("validate", "empty"))
    if indices:
        turn["note_responses"] = value["note_responses"]
    if "reply" in value:
        return [], value["reply"]
    return [dict(function=op) for op in value["calls"]], None


def decision(result, request, turn):
    """Decode a completed decision the same way for live execution and replay."""
    if result.get("ok") is False:
        raise graph.Gap(result.get("error") or contract.text("interpret", "incomplete"))
    calls = result.get("tool_calls") or []
    text = result.get("content")
    structured = "response_format" in request
    if structured:
        schema = request["response_format"]["json_schema"]["schema"]
        notes = next((v["properties"]["note_responses"] for v in schema.get("anyOf", ())
                      if "note_responses" in v.get("properties", {})), None)
        if notes:
            turn["note_response_indices"] = [int(key) for key in notes["required"]]
    indices = turn.get("note_response_indices", ())
    if indices and calls:
        turn["format_error"] = True
        raise graph.Gap(_invalid_decision(indices))
    if structured and calls and (text or "").strip():
        turn["format_error"] = True
        raise graph.Gap(contract.text("interpret", "shape"))
    if not calls:
        if result["finish"] != "stop" or not isinstance(text, str) or not text.strip():
            turn["format_error"] = True
            raise graph.Gap(contract.text("validate", "empty"))
        if structured:
            try:
                calls, text = correction(text, request, turn)
            except graph.Gap:
                turn["format_error"] = True
                raise
            if calls:
                turn["tool_calls"] = calls
            return [call["function"] for call in calls], text
        else:
            reason = envelope_error(text, _schema.request_tools(request), turn)
            if reason:
                turn["format_error"] = True
                raise graph.Gap(reason)
    if calls:
        try:
            items = parse_native(calls, _schema.request_tools(request), turn)
            if structured:
                _check_correction(dict(calls=items), schema, indices)
                turn.setdefault("format_repairs", []).append(contract.text("repair", "native"))
        except graph.Gap:
            turn["format_error"] = True
            raise
        return items, None
    return [], text


def _assignment(args, spec, field, changes):
    fields = spec["properties"]["input"]["required"]
    if isinstance(args.get("input"), dict):
        repeated = sorted(set(fields).intersection(args, args["input"]))
        conflicts = [k for k in repeated if args[k] != args["input"][k]]
        if conflicts:
            raise ValueError(contract.text("repair", "handoff_conflict", path=field, fields=", ".join(conflicts)))
        if repeated:
            args = {k: v for k, v in args.items() if k not in repeated}
            changes.append(contract.text("repair", "handoff_duplicates", path=field, fields=", ".join(repeated)))
    if "input" not in args and fields and set(fields) <= args.keys():
        args = dict({k: v for k, v in args.items() if k not in fields}, input={k: args[k] for k in fields})
        changes.append(contract.text("repair", "handoff", path=field))
    return args


def canonical_fields(name, args, spec, field, changes):
    aliases = contract.section("argument_aliases").get(name, {})
    fields = spec["properties"]
    if not aliases or not isinstance(args, dict):
        return args
    renamed = dict(args)
    for alias, dest in aliases.items():
        if alias not in args or alias in fields or dest not in fields:
            continue
        if any(_name(key, fields) == dest for key in renamed):
            raise ValueError(contract.text("normalize", "alias_conflict", path=field, alias=alias, dest=dest))
        renamed[dest] = renamed.pop(alias)
        changes.append(contract.text("normalize", "renamed", path=field, item_key=alias, dest=dest))
    return renamed


def rejected_submission(turn):
    """Read the submitted fields without attempting any repair or dispatch."""
    calls = turn.get("tool_calls") or []
    responses = {}
    if not calls and turn.get("decision_mode") == "json_schema":
        text = (turn.get("messages") or [{}])[-1].get("content")
        try:
            body = load_arguments(text, "decision", "object")
        except (ValueError, TypeError, graph.Gap, RecursionError):
            return [], {}
        if not isinstance(body, dict):
            return [], {}
        responses = body.get("note_responses")
        calls = body.get("calls")
    functions = [item.get("function", item) for item in calls if isinstance(item, dict)] if isinstance(calls, list) else []
    return [fn for fn in functions if isinstance(fn, dict)], responses if isinstance(responses, dict) else {}


def _argument_object(fn, name, field, index, changes, *, unwrap):
    args = fn.get("arguments")
    if isinstance(args, str):
        args = _container(args, field, "object", changes)
    if (unwrap and isinstance(args, dict) and set(args) == {"name", "arguments"} and args["name"] == name):
        args = args["arguments"]
        changes.append(contract.text("decode", "native_wrapper", index=index))
        if isinstance(args, str):
            args = _container(args, field, "object", changes)
    if not isinstance(args, dict):
        raise ValueError(contract.text("decode", "native_invalid", index=index))
    return args


def _submitted_arguments(fn, name):
    """Inspect literal fields without scheduling a call or recording a second repair."""
    try:
        return _argument_object(fn, name, "arguments", 1, [], unwrap=name == "checklist")
    except (ValueError, TypeError, graph.Gap, RecursionError):
        return {}


def rejected_note_indices(turn):
    """Reserve explicit positions in submitted calls. Never infer a reference from prose."""
    calls, responses = rejected_submission(turn)
    yield from (key for key in responses if key.isdecimal())
    for fn in calls:
        if _name(fn.get("name"), ("checklist",)) != "checklist":
            continue
        for key, value in _submitted_arguments(fn, "checklist").items():
            if _name(key, ("index",)) == "index" and type(value) in (str, int) and str(value).isdecimal():
                yield str(value)


def _requested_forms(calls, turn):
    """Keep literal selections from the whole rejected batch, without scheduling it."""
    deferred = set(turn.get("deferred_tools", ()))
    partial = turn.get("deferred_actions", {})
    names, actions = {}, turn.get("requested_actions", [])
    for item in calls:
        fn = item.get("function") if isinstance(item, dict) else None
        name = fn.get("name") if isinstance(fn, dict) else None
        if not isinstance(name, str) or (name not in deferred and name not in partial):
            continue
        if name in deferred:
            names[name] = None
        action = _submitted_arguments(fn, name).get("action")
        if isinstance(action, str) and (name in deferred or action in partial[name]):
            choice = dict(name=name, action=action)
            if choice not in actions:
                actions.append(choice)
    if names:
        turn["requested_tools"] = list(names)
    if actions:
        turn["requested_actions"] = actions


def parse_native(calls, tools, turn):
    offered = {t["function"]["name"]: _schema.expand(t["function"]["parameters"]) for t in tools}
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
                turn["requested_tools"] = [name]
                raise ValueError(contract.text("repair", "unknown", path=path, supplied=repr(fn["name"]),
                                               value=", ".join(offered)))
            if name != fn["name"]:
                changes.append(contract.text("normalize", "renamed", path=path, item_key=fn["name"], dest=name))
            field = f"{path}.{name}.arguments"
            spec = offered[name]
            args = _argument_object(fn, name, field, i, changes,
                                    unwrap=not {"name", "arguments"} <= spec["properties"].keys())
            args = canonical_fields(name, args, spec, field, changes)
            if name == "todo" and isinstance(args, dict) and args.get("receive", []) is None:
                args = {k: v for k, v in args.items() if k != "receive"}
                changes.append(contract.text("decode", "receive"))
            if isinstance(args, dict) and args.get("action") in turn.get("deferred_actions", {}).get(name, ()):
                turn["requested_actions"] = [dict(name=name, action=args["action"])]
                raise ValueError(contract.text("disclosure", "retry", name=name, action=args["action"]))
            run = name == "checklist" and isinstance(args, dict) and args.get("action") == "run"
            if (name == "todo" or run) and isinstance(args, dict):
                args = _assignment(args, spec, field, changes)
            args = _normalize(args, spec, field, changes,
                              single_labels=contract.section("single_label_fields").get(name, ()))
            if run and not {"index", "checklist_id"}.intersection(args):
                indices = spec["properties"].get("index", {}).get("enum", [])
                allowed = contract.method_indices(indices)
                raise ValueError(contract.text("repair", "missing_method", path=field, indices=allowed))
            item = dict(name=name, arguments=args)
            _validate_slot(item, spec, path)
            operations.append(item)
    except (ValueError, TypeError, OverflowError, RecursionError) as exc:
        _requested_forms(calls, turn)
        raise graph.Gap(str(exc)) from exc
    finally:
        if changes:
            turn.setdefault("format_repairs", []).extend(changes)
    return operations
