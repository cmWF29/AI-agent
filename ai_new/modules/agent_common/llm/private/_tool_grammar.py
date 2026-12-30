"""Compile the fitted native Qwen tool menu to a lazy llama.cpp grammar.

Only the native call delimiter activates this grammar. Canonical JSON key order
avoids permutations without restricting which optional fields can be supplied.
The interpreter validates the resulting values independently before dispatch.
"""
import math
import re

import fastjsonschema

from hive_policy import module_text, native_batch


def _invalid(field):
    return ValueError(module_text("agent_common/llm", "qwen_grammar_invalid", field=field))


def _quote(text):
    """Escape one literal for GBNF, also used for the inner JSON string quotes."""
    return '"' + re.sub(r'["\\\x00-\x1f]', lambda m: (
        "\\" + m[0] if m[0] in '"\\' else f"\\u{ord(m[0]):04x}"), text) + '"'


def _constant(value):
    if isinstance(value, str):
        return _quote(_quote(value))
    if value is None:
        return '"null"'
    if type(value) in (bool, int) or type(value) is float and math.isfinite(value):
        return _quote(str(value).lower())
    raise _invalid("enum")


def _keys(obj, allowed):
    extra = obj.keys() - allowed
    if extra:
        raise _invalid(", ".join(sorted(extra)))


def _repeat(unit, least, most):
    if type(least) is not int or least < 0 or most is not None and (type(most) is not int or most < least):
        raise _invalid("bounds")
    if most is None:
        if least == 0:
            return unit + "*"
        if least == 1:
            return unit + "+"
        return f"{unit}{{{least},}}"
    return f"{unit}{{{least},{most}}}" if most else ""


def _pattern(pattern):
    """Translate anchored sequences and grouped alternatives without guessing regex semantics."""
    if pattern == r"\S":
        return "nonblank"
    if pattern == r"^[^\r\n]+$":
        return "line"
    if pattern == r"^[^\r\n]*$":
        return module_text("agent_common/llm", "qwen_grammar_optional_line")
    if not (pattern.startswith("^") and pattern.endswith("$")):
        raise _invalid("pattern")
    atom = re.compile(module_text("agent_common/llm", "qwen_grammar_pattern_atom"))
    parts, body, depth = [], pattern[1:-1], 0
    while body:
        if body.startswith("(?:"):
            depth += 1
            parts.append("(")
            body = body[3:]
            continue
        if body[0] == "|":
            if not depth or parts[-1] in ("(", "|"):
                raise _invalid("pattern")
            parts.append("|")
            body = body[1:]
            continue
        match = atom.match(body)
        if not match:
            raise _invalid("pattern")
        unit, suffix = match.groups("")
        if unit == ")":
            if not depth or parts[-1] in ("(", "|"):
                raise _invalid("pattern")
            depth -= 1
        elif unit.startswith("[^"):
            # A negative class must still consume a single valid JSON character.
            options = [r'[^"\\\x00-\x1f' + unit[2:]]
            options.extend(_quote("\\" + c) for c in '"\\/' if re.fullmatch(unit, c))
            unit = "(" + " | ".join(options) + ")"
        elif unit.startswith("["):
            if any(re.fullmatch(unit, c) for c in '"\\\n\r\t'):
                raise _invalid("pattern")
        else:
            unit = _quote(unit)
        parts.append(unit + suffix)
        body = body[match.end():]
    if depth:
        raise _invalid("pattern")
    return " ".join(parts)


def _scalar(prop):
    kind = prop["type"]
    if kind == "string":
        _keys(prop, {"type", "minLength", "maxLength", "pattern"})
        least = prop.get("minLength", 0)
        if "pattern" in prop:
            try:
                pattern = re.compile(prop["pattern"])
                body = _pattern(prop["pattern"])
            except (re.error, OverflowError) as exc:
                raise _invalid("pattern") from exc
            if least > 1 or "maxLength" in prop or least and pattern.search(""):
                raise _invalid("pattern/length")
        else:
            body = _repeat("char", least, prop.get("maxLength"))
        return r'"\"" ' + body + r' "\""'
    if kind == "integer":
        _keys(prop, {"type", "minimum"})
        if "minimum" not in prop:
            return "integer"
        if prop["minimum"] in (0, 1):
            return "positive" if prop["minimum"] else "natural"
        raise _invalid("minimum")
    if kind == "number":
        _keys(prop, {"type", "minimum"})
        if "minimum" not in prop:
            return "number"
        if prop["minimum"] == 0:
            return "nonnegative"
        raise _invalid("minimum")
    _keys(prop, {"type"})
    if kind == "boolean":
        return "boolean"
    if kind == "null":
        return '"null"'
    raise _invalid("type")


def _same(left, right):
    """JSON booleans are distinct from the numbers 0 and 1, even in mixed scalar unions."""
    return isinstance(left, bool) == isinstance(right, bool) and left == right


def _choices(prop, validators):
    """Compile the shared type/bounds once per menu, independent of changing slot IDs."""
    constraints = {k: v for k, v in prop.items() if k not in ("enum", "const", "description", "title", "default")}
    key = tuple((k, tuple(v) if isinstance(v, list) else v) for k, v in sorted(constraints.items()))
    if key not in validators:
        try:
            validators[key] = fastjsonschema.compile(constraints, use_default=False)
        except (re.error, OverflowError) as exc:
            raise _invalid("pattern") from exc
        except fastjsonschema.JsonSchemaException as exc:
            raise _invalid("enum") from exc
    validate = validators[key]
    for value in prop["enum"] if "enum" in prop else [prop["const"]]:
        if "const" in prop and not _same(value, prop["const"]):
            continue
        try:
            validate(value)
        except fastjsonschema.JsonSchemaValueException:
            continue
        yield value


def _value(field, validators, *, member=False):
    prop = {k: v for k, v in field.items() if k not in ("description", "title", "default")}
    kind = prop.get("type")
    kinds = kind if isinstance(kind, list) else [kind]
    if not kinds or any(t not in ("array", "integer", "number", "string", "boolean", "null") for t in kinds):
        raise _invalid("type")
    if kind == "array":
        _keys(prop, {"type", "items", "minItems", "maxItems"})
        if member or not isinstance(prop.get("items"), dict):
            raise _invalid("items")
        item = _value(prop["items"], validators, member=True)
        least, most = prop.get("minItems", 0), prop.get("maxItems")
        if type(least) is not int or least < 0 or most is not None and (type(most) is not int or most < least):
            raise _invalid("bounds")
        if most == 0 and least == 0:
            return '"[]"'
        more = _repeat(module_text("agent_common/llm", "qwen_grammar_item", item=item),
                       max(0, least - 1), None if most is None else most - 1)
        body = f"{item} {more}" if least else f"({item} {more})?"
        return '"[" ' + body + ' "]"'
    if "enum" in prop or "const" in prop:
        # Enumerations are finite, so intersect all their constraints up front,
        # including a dynamic slot list or a narrower selector from a form.
        _keys(prop, {"type", "enum", "const", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum",
                     "multipleOf", "minLength", "maxLength", "pattern"})
        values = [_constant(value) for value in _choices(prop, validators)]
        if not values:
            raise _invalid("enum")
        return "(" + " | ".join(values) + ")"
    return "(" + " | ".join(_scalar(dict(prop, type=t)) for t in kinds) + ")"


def _fields(schema, form):
    """Resolve each variant once in the key order accepted by the sampler."""
    _keys(form, {"type", "properties", "required", "additionalProperties", "anyOf", "description"})
    if form.get("type", "object") != "object" or form.get("additionalProperties", False) is not False:
        raise _invalid("object")
    props = form.get("properties", {})
    common = schema.get("properties", {})
    required = set(schema.get("required", ())) | set(form.get("required", ()))
    if required - props.keys() or schema.get("additionalProperties") is False and props.keys() - common.keys():
        raise _invalid("required")
    for key in sorted(props, key=lambda name: name not in required):
        detail = props[key]
        shared = common.get(key, {})
        if any(shared[k] != detail[k] for k in shared.keys() & detail.keys() - {"description", "enum"}):
            raise _invalid("anyOf")
        field = {**shared, **detail}
        if "enum" in shared and "enum" in detail:
            field["enum"] = [v for v in detail["enum"] if any(_same(v, item) for item in shared["enum"])]
        yield key, field, key in required


def _scalar_hint(kind):
    if kind == "integer":
        return module_text("agent_common/llm", "qwen_integer")
    if kind == "boolean":
        return module_text("agent_common/llm", "qwen_boolean")
    if kind == "string":
        return module_text("agent_common/llm", "qwen_string")
    return kind


def _type_hint(field, validators, serialize, *, described_pattern=False):
    """Describe effective choices or bounds without copying the validation schema."""
    kind = field["type"]
    if "enum" in field or "const" in field:
        return "|".join(serialize(v) for v in _choices(field, validators))
    if kind == "array":
        item = _type_hint(field["items"], validators, serialize)
        hint = module_text("agent_common/llm", "qwen_array", item=item)
    else:
        hint = "|".join(map(_scalar_hint, kind)) if isinstance(kind, list) else _scalar_hint(kind)
    if field.get("pattern") == r"\S" and field.get("minLength", 0) <= 1:
        return module_text("agent_common/llm", "qwen_nonblank")
    lower, upper = ("minItems", "maxItems") if kind == "array" else ("minLength", "maxLength")
    if field.get(lower) == 1 and upper not in field:
        hint = module_text("agent_common/llm", "qwen_nonempty", kind=hint)
    elif lower in field:
        hint += module_text("agent_common/llm", "qwen_min_length", value=serialize(field[lower]))
    if upper in field:
        hint += module_text("agent_common/llm", "qwen_max_length", value=serialize(field[upper]))
    if "pattern" in field and not (described_pattern and field.get("description")):
        hint += module_text("agent_common/llm", "qwen_pattern", value=serialize(field["pattern"]))
    if "minimum" in field:
        hint += module_text("agent_common/llm", "qwen_minimum", value=serialize(field["minimum"]))
    return hint


def _signatures(name, forms):
    """Show one name, then one ordered argument list per distinct form."""
    if len(forms) == 1:
        fields = [display for display, _ in forms[0]]
        return [name + "(" + ",".join(fields) + ")"]
    groups = []
    shared = set.intersection(*({arg for arg in row if arg[1] is not None} for row in forms))
    adjacent = set.intersection(*(set(zip(row, row[1:])) for row in forms))
    for arg in forms[0]:
        if arg in shared:
            if groups and (groups[-1][-1], arg) in adjacent:
                groups[-1].append(arg)
            else:
                groups.append([arg])
    markers, definitions = {}, []
    for index, group in enumerate(groups, 1):
        mark = module_text("agent_common/llm", "qwen_shared_mark", index=index if len(groups) > 1 else "")
        markers.update(dict.fromkeys(group))
        markers[group[0]] = mark
        definitions.append(module_text("agent_common/llm", "qwen_shared_fields", mark=mark,
                                       fields=",".join(arg[0] for arg in group)))
    calls = []
    for row in forms:
        fields = [markers.get(arg, arg[0]) for arg in row]
        calls.append("(" + ",".join(field for field in fields if field is not None) + ")")
    return [name, *calls, *definitions]


def menu(tools, serialize, *, shown=None):
    """Show only the fitted forms. Share argument notes across alternatives."""
    validators = {}
    lines = []
    signature_only = set(module_text("agent_common/llm", "qwen_signature_only").split())
    described = set(module_text("agent_common/llm", "qwen_described_patterns").split())
    if shown is None:
        shown = set()
    for tool in tools:
        fn = tool["function"]
        params = fn["parameters"]
        forms = params.get("anyOf", [params])
        if len(forms) > 1:
            # JSON preserves property order and distinguishes true from 1.
            forms = list({serialize(form): form for form in forms}.values())
        single = len(forms) == 1
        calls, notes = [], []
        annotated = False
        for form in forms:
            args = []
            for key, field, required in _fields(params, form):
                label = key if key.isidentifier() else serialize(key)
                param = fn["name"] + "." + key
                hint = _type_hint(field, validators, serialize, described_pattern=param in described)
                display = label + (":" if required else "?:") + hint
                detail = field.get("description")
                note = (label, detail)
                if detail and param not in signature_only and note not in shown:
                    shown.add(note)
                    if single:
                        display = module_text("agent_common/llm", "qwen_argument", field=display, detail=detail)
                        annotated = True
                    else:
                        notes.append(note)
                args.append((display, None if single or required else serialize(field)))
            calls.append(args)
        if annotated:
            lines.append(fn["name"] + "(")
            lines.extend(" " + display for display, _ in calls[0])
            lines.append(")")
        else:
            lines.extend(_signatures(fn["name"], calls))
        if fn.get("description"):
            lines.append(fn["description"])
        lines.extend(module_text("agent_common/llm", "qwen_parameter", key=key, detail=detail)
                     for key, detail in notes)
    return "\n".join(lines)


def _arguments(schema, form, validators, *, empty=None):
    fixed, options = [], []
    for key, field, required in _fields(schema, form):
        if key == empty:
            if field.get("type") != "array" or field.get("minItems", 0):
                raise _invalid(key)
            field["maxItems"] = 0
        arg = module_text("agent_common/llm", "qwen_grammar_field",
                          key=_constant(key), value=_value(field, validators))
        (fixed if required else options).append(arg)
    sep = module_text("agent_common/llm", "qwen_grammar_separator")

    def tail(items):
        return "".join(f" ({sep}{arg})?" for arg in items)

    if fixed:
        return sep.join(fixed) + tail(options)
    if not options:
        return ""
    return "(" + " | ".join(arg + tail(options[i + 1:]) for i, arg in enumerate(options)) + ")?"


def _batch(groups):
    """Before the first delegate count only delegates, never ordinary calls."""
    choices = [name for name in ("exclusive", "final") if groups[name]]
    ordinary = groups["ordinary"]
    work = []
    if ordinary:
        work.append(module_text("agent_common/llm", "qwen_grammar_repeat"))
    if groups["first"]:
        if ordinary:
            delegates = module_text("agent_common/llm", "qwen_grammar_prefix",
                                    delegates=module_text("agent_common/llm", "qwen_grammar_mixed"))
        else:
            delegates = module_text("agent_common/llm", "qwen_grammar_delegates")
        work.append(delegates)
    if work:
        flow = " | ".join(work)
        if groups["final"]:
            flow = module_text("agent_common/llm", "qwen_grammar_tail", body=flow)
        choices.append(flow)
    return " | ".join(choices)


def compile_grammar(tools, start, end):
    """Build a lazy native-call grammar. Fail closed on unsupported constraints."""
    rules = {}
    roles = native_batch()
    by_name = {roles.delegate: "delegate", roles.exclusive: "exclusive", roles.final: "final"}
    groups = {name: [] for name in ("delegate", "first", "exclusive", "final", "ordinary")}
    validators = {}
    for tool in tools:
        fn = tool["function"]
        role = by_name.get(fn["name"], "ordinary")
        params = fn["parameters"]
        _keys(params, {"type", "properties", "required", "additionalProperties", "anyOf", "description"})
        if params.get("type", "object") != "object" or params.get("additionalProperties", False) is not False:
            raise _invalid("object")
        forms = params.get("anyOf", [params])
        if not forms:
            raise _invalid("anyOf")
        for form in forms:
            if form is not params and "anyOf" in form:
                raise _invalid("anyOf")
            targets = ("delegate", "first") if role == "delegate" else (role,)
            if role == "delegate" and roles.handoff in form.get("properties", {}):
                fields = {k: (prop, required) for k, prop, required in _fields(params, form)}
                flag, required = fields[roles.handoff]
                values = flag.get("enum", ())
                if (not required or roles.earlier_siblings in fields or flag.get("type") != "boolean"
                        or len(values) != 1 or values[0] is not True):
                    raise _invalid(roles.handoff)
                targets = ("exclusive",)
            for target in targets:
                empty = roles.earlier_siblings if target == "first" else None
                args = _arguments(params, form, validators, empty=empty)
                key = f"call-{len(rules)}"
                rules[key] = module_text("agent_common/llm", "qwen_grammar_call",
                                         name=_constant(fn["name"]), fields=args)
                groups[target].append(key)
    if not rules or not start or not end:
        raise _invalid("tools")
    rules.update({name: " | ".join(ids) for name, ids in groups.items() if ids})
    rules["batch"] = _batch(groups)
    return module_text("agent_common/llm", "qwen_grammar", start=_quote(start), end=_quote(end),
                       rules="\n".join(f"{name} ::= {expr}" for name, expr in rules.items()))
