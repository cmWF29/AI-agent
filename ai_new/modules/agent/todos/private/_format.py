"""Validate native calls against the exact operations offered in this turn."""

import ast
import re

import fastjsonschema

from hive_policy import native_batch

from . import _content, _flat, _schema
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


def _container(text, path, kind, changes, *, outer_arguments=False):
    try:
        value = load_arguments(text, path, kind)
        if outer_arguments:
            return value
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
        if (child is None and dest != native_batch().earlier_siblings and dest not in spec.get("required", [])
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


def _missing_fields(tool, field, spec, location, required, supplied):
    missing = [location + "." + key for key in required if key not in supplied]
    reason = contract.text("validate_slot", "missing", fields=", ".join(missing))
    return ValueError(_field_feedback(reason, tool, field, missing, spec))


def _validate_slot(slot, spec, path):
    args = spec
    supplied = slot.get("arguments")
    field = f"{path}.{slot['name']}.arguments"
    if (slot["name"] == "memory" and isinstance(supplied, dict) and supplied.get("action") == "read"
            and "number" in supplied):
        number = supplied.get("number")
        if type(number) is not int or number < 1:
            raise ValueError(f"{field}: {contract.text('diagnostics', 'archive_reference')}")
    variants = args.get("anyOf", [])
    if isinstance(supplied, dict) and variants:
        if slot["name"] == native_batch().delegate and set(spec["required"]) - supplied.keys():
            # Both forms require the same brief. Identify omissions before reporting form choices.
            raise _missing_fields(slot["name"], field, spec, field, spec["required"], supplied)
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
            raise _missing_fields(slot["name"], field, spec, location, exc.definition["required"], exc.value) from exc
        if ((exc.rule == "pattern" and exc.definition["pattern"] == r"\S")
                or (exc.rule == "minLength" and exc.definition["minLength"] == 1)):
            reason = contract.text("validate_slot", "nonblank", field=location)
            raise ValueError(_field_feedback(reason, slot["name"], field, [location], spec)) from exc
        # Compact variants keep descriptions on their shared field, not the selected branch.
        if exc.rule == "pattern" and (exc.definition.get("description") or
                                      spec["properties"].get(location.removeprefix(field + "."), {}).get("description")):
            reason = contract.text("validate_slot", "pattern", field=location)
            raise ValueError(_field_feedback(reason, slot["name"], field, [location], spec)) from exc
        form = _schema.usage(args) or contract.text("decision_text", "empty")
        message = exc.message.removeprefix(exc.name).lstrip()
        reason = contract.text("validate_slot", "form", field=location, message=message, form=form)
        if exc.rule == "additionalProperties":
            reason += _other_forms(supplied, args, slot["name"], variants)
        raise ValueError(_field_feedback(reason, slot["name"], field, [location], spec)) from exc


def handoffs(batch, *, shared=False):
    """Render accepted fields into the child input, leaving submitted arguments intact."""
    todo = next(t for t in contract.section("controls") if t["name"] == native_batch().delegate)
    schema = _schema.signatures([todo])[0]["function"]["parameters"]
    validate = fastjsonschema.compile(schema, use_default=False)
    children = []
    for index, item in enumerate(batch, 1):
        if shared and item.keys() & {"assignment", "input"}:
            raise graph.Gap(contract.text("repair", "run_assignment"))
        value = {key: item[key] for key in schema["required"] if key in item} if shared else item
        try:
            validate(value)
        except (ValueError, fastjsonschema.JsonSchemaException) as exc:
            raise graph.Gap(contract.text("validate", "handoff", index=index, reason=str(exc))) from exc
        text, spans = contract.annotated("user", "shared_brief" if shared else "brief",
                                         set(schema["required"]), **value)
        child = {key: val for key, val in value.items() if key not in schema["required"]}
        children.append(dict(child, input=text, authored=spans))
    return children


def _argument_list(value, schema):
    """Recognize a list of argument objects by field names, without decoding calls."""
    if not schema or not isinstance(value, list) or not value:
        return False
    forms = schema.get("anyOf", [schema])
    return all(isinstance(item, dict) and any(
        set(form.get("required", ())) <= item.keys() <= form["properties"].keys()
        for form in forms) for item in value)


def envelope_error(text, tools, turn=None):
    """Detect a whole operation envelope. Never convert assistant prose into a call."""
    text = text.strip()
    parameters = {t["function"]["name"]: t["function"].get("parameters") for t in tools}
    offered = {"done", *parameters, *(turn or {}).get("deferred_tools", ())}
    if (re.match(r"<(?:\|\||\uff5c\uff5c)DSML(?:\|\||\uff5c\uff5c)\s*(?:function_calls|calls|invoke)\b", text)
            or any(text.startswith(start) and (end not in text or text.endswith(end))
                   for start, end in (("<tool_call>", "</tool_call>"), ("[tool_call]", "[/tool_call]")))):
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
        named = []
        has_list = False
        for key, args in row.items():
            if isinstance(args, dict) and _name(key, offered) in offered:
                named.append(key)
            elif _argument_list(args, parameters.get(key)):
                named.append(key)
                has_list = True
        fn = row.get("function")
        explicit = {"name", "arguments"} <= row.keys() or isinstance(fn, dict) and "name" in fn
        if explicit or named or any(isinstance(row.get(k), list) for k in ("tool_calls", "calls", "todos", "here")):
            if turn is not None:
                name = fn.get("name") if isinstance(fn, dict) else row.get("name")
                require_utf8(name, "name")
                if isinstance(name, str) and (explicit or not has_list):
                    named = [name, *named] if has_list else [name]
                turn["requested_tools"] = list(dict.fromkeys(named))
            return contract.text("repair", "bare")
    return None


def decision(result, request, turn):
    """Decode a completed native response the same way for execution and replay."""
    if result.get("ok") is False:
        raise graph.Gap(result.get("error") or contract.text("interpret", "incomplete"))
    if result.get("argument_error"):
        raise graph.Gap(result["argument_error"])
    calls = result.get("tool_calls") or []
    text = result.get("content")
    try:
        if "tools" not in request or "response_format" in request:
            raise graph.Gap(contract.text("input_errors", "grammar"))
        tools = request["tools"]
        if result.get("finish") not in ("tool_calls", "stop"):
            raise graph.Gap(contract.text("interpret", "incomplete"))
        if calls:
            return parse_native(calls, tools, turn), None
        if result["finish"] != "stop" or not isinstance(text, str) or not text.strip():
            raise graph.Gap(contract.text("validate", "empty"))
        reason = envelope_error(text, tools, turn)
        if reason:
            raise graph.Gap(reason)
        return [], text
    except graph.Gap:
        turn["format_error"] = True
        raise


def canonical_fields(name, args, spec, field, changes):
    if not isinstance(args, dict):
        return args
    action = args.get("action")
    aliases = contract.section("argument_aliases").get(f"{name}.{action}" if action else name, {})
    fields = spec["properties"]
    if aliases and action and spec.get("anyOf"):
        fields = {key: prop for row in spec["anyOf"]
                  if action in row["properties"].get("action", {}).get("enum", ())
                  for key, prop in row["properties"].items()}
    if not aliases:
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
    return [item.get("function", item) for item in _content.submitted_calls(turn)]


def _argument_object(fn, name, field, index, changes, *, unwrap):
    args = fn.get("arguments")
    if isinstance(args, str):
        args = _container(args, field, "object", changes, outer_arguments=True)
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
    for fn in rejected_submission(turn):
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
    roles = native_batch()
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
            if (name == "checklist" and args.get("action") == "run"
                    and "run" not in spec["properties"]["action"].get("enum", ())):
                raise ValueError(contract.text("recall", "invalid_method"))
            if name == roles.delegate:
                # Validate exclusivity before an empty sibling reference can be repaired away.
                keys = {_name(k, spec["properties"]): v for k, v in args.items()}
                if roles.handoff in keys and (len(calls) != 1 or roles.earlier_siblings in keys
                                               or keys[roles.handoff] is not True):
                    raise ValueError(contract.text("validate", "handoff_exclusive"))
            if name == roles.delegate and args.get(roles.earlier_siblings, []) is None:
                args = {k: v for k, v in args.items() if k != roles.earlier_siblings}
                changes.append(contract.text("decode", "receive"))
            if isinstance(args, dict) and args.get("action") in turn.get("deferred_actions", {}).get(name, ()):
                turn["requested_actions"] = [dict(name=name, action=args["action"])]
                raise ValueError(contract.text("disclosure", "retry", name=name, action=args["action"]))
            run = name == "checklist" and args.get("action") == "run"
            if run and (wrapper := next((k for k in ("assignment", "input") if k in args), None)):
                raise ValueError(contract.text("repair", "nested_run", path=f"{field}.{wrapper}",
                                               choice=contract.text("repair", "run_assignment")))
            if name == roles.delegate and "input" in args:
                raise ValueError(contract.text("repair", "nested_assignment", path=field))
            args = _normalize(args, spec, field, changes,
                              single_labels=contract.section("single_label_fields").get(name, ()))
            if run and not {"index", "checklist_id"}.intersection(args):
                indices = spec["properties"].get("index", {}).get("enum", [])
                allowed = contract.method_indices(indices)
                raise ValueError(contract.text("repair", "missing_method", path=field, indices=allowed))
            item = dict(name=name, arguments=args)
            _validate_slot(item, spec, path)
            _flat.check(name, args, spec, field)
            operations.append(item)
    except (ValueError, TypeError, OverflowError, RecursionError) as exc:
        _requested_forms(calls, turn)
        raise graph.Gap(str(exc)) from exc
    finally:
        if changes:
            turn.setdefault("format_repairs", []).extend(changes)
    return operations
