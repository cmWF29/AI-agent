"""Compile the same operation forms for model transport, validation and human-readable usage."""
from copy import deepcopy

from hive_policy import module_text

from . import _contract as contract, _journal


def field(param):
    kind = param.get("type", "string")
    prop = {"type": "array" if kind == "list" else kind}
    for key in ("enum", "minLength", "minimum", "minItems", "items", "pattern"):
        if key in param:
            prop[key] = deepcopy(param[key])
    if "variants" in param:
        prop.setdefault("enum", list(param["variants"]))
    if kind == "object" and "properties" in param:
        prop.update(properties=deepcopy(param["properties"]), required=list(param["fields"]),
                    additionalProperties=param["additionalProperties"])
    if prop["type"] == "array":
        prop.setdefault("items", {})
    if param.get("desc"):
        prop["description"] = param["desc"]
    return prop


def ordered(offered, direct, previous):
    variable = contract.input_policy()["variable_schemas"]
    stable = [name for name, op in offered.items() if "activity" not in op and name not in variable]
    retained = [name for name in previous if name in offered]
    order = dict.fromkeys([*direct, *retained, *sorted(stable), *sorted(offered)])
    return [offered[name] for name in order if name in offered]


def actions(spec):
    return next((p["variants"] for p in spec.get("params", ())
                 if p["name"] == "action" and "variants" in p), {})


def operation_available(name, action, catalog):
    required = contract.completion_policy()["dependencies"].get(f"{name}.{action}", ())
    return all(tool in catalog for tool in required)


def operation_choices(name, spec, catalog=None):
    """Resolve a qualified operation from the same declared parameter at admission and dispatch."""
    key = contract.completion_policy()["qualifiers"].get(name)
    if key:
        choices = next((p["enum"] for p in spec.get("params", ()) if p["name"] == key), ())
        if catalog is not None:
            choices = [choice for choice in choices if operation_available(name, choice, catalog)]
        return key, choices
    return "action", actions(spec)


def disclose(spec, requested=()):
    name = spec["name"]
    entry = contract.input_policy().get("entry_actions", {}).get(name)
    variants = actions(spec)
    if not entry or not variants or "binding" in spec:
        return spec
    if set(entry) - variants.keys():
        raise ValueError(contract.text("schema_errors", "action", name=name))
    visible = {k: v for k, v in variants.items() if k in entry or k in requested}
    hidden = [k for k in variants if k not in visible]
    if not hidden:
        return spec
    keys = {k for form in visible.values() for kind in ("required", "optional") for k in form.get(kind, ())}
    params = []
    for p in spec["params"]:
        if p["name"] == "action":
            selector = dict(p, variants=visible)
            selector.pop("desc", None)
            selector.pop("enum", None)
            params.append(selector)
        elif p.get("required") or p["name"] in keys:
            params.append(p)
    desc = spec["desc"] if visible.keys() - set(entry) else contract.section("disclosure")["entry"][name]
    directory = contract.text("disclosure", "directory", name=name,
                              actions=", ".join(f"{name}.{action}" for action in hidden), example=hidden[0])
    return dict(spec, params=params, desc=desc + " " + directory)


def checklist_choices(spec, bindings):
    if not bindings or not {"open", "run"}.intersection(actions(spec)):
        return spec
    dynamic = deepcopy(spec)
    params = dynamic["params"]
    selector = next(p for p in params if p["name"] == "action")
    variants = selector.pop("variants")
    selector["enum"] = list(variants)
    position = next(i for i, p in enumerate(params) if p["name"] == "checklist_id")
    params.insert(position, dict(name="index", type="integer", enum=[b["index"] for b in bindings],
                                 desc=contract.text("recall", "index_description")))
    forms = []
    for action, fields in variants.items():
        if action in ("open", "run"):
            required = ["index" if k == "checklist_id" else k for k in fields.get("required", [])]
            forms.append(dict(required=required or ["index"], enum={"action": [action]}))
        forms.append(dict(fields, enum={"action": [action]}))
    dynamic["forms"] = forms
    return dynamic


def _alternatives(name, forms):
    for form in forms:
        if "together" not in form:
            yield form
            continue
        group = form["together"]
        optional = form.get("optional", [])
        if not group or len(set(group)) != len(group) or not set(group) <= set(optional):
            raise ValueError(contract.text("schema_errors", "fields", name=name, form=form))
        base = dict(form, optional=[key for key in optional if key not in group])
        del base["together"]
        yield base
        yield dict(base, required=base.get("required", []) + group)


def arguments(spec):
    if spec.get("module") == "mcp":
        schema = deepcopy(spec["input_schema"])
        schema.setdefault("required", [])
        schema.setdefault("properties", {})
        return schema
    params = spec.get("params", [])
    props = {p["name"]: field(p) for p in params}
    fixed = [p["name"] for p in params if p.get("required")]
    alone = [p["name"] for p in params if p.get("alone")]
    selectors = [p for p in params if "variants" in p]
    name = spec["name"]
    if len(props) != len(params) or sum(map(bool, (alone, selectors, "forms" in spec))) > 1:
        raise ValueError(contract.text("schema_errors", "parameters", name=name))
    if len(selectors) > 1:
        raise ValueError(contract.text("schema_errors", "variants", name=name))
    if selectors:
        selector = selectors[0]
        key = selector["name"]
        forms = [dict(fields, enum={key: [action]}) for action, fields in selector["variants"].items()]
        if key not in fixed:
            raise ValueError(contract.text("schema_errors", "selector", name=name, field_name=key))
    elif alone:
        if fixed:
            raise ValueError(contract.text("schema_errors", "standalone", name=name))
        forms = [dict(required=[k]) for k in alone] + [dict(optional=[k for k in props if k not in alone])]
    elif "forms" in spec:
        forms = spec["forms"]
    else:
        return dict(type="object", properties=props, required=fixed, additionalProperties=False)
    choices = []
    used = set()
    for form in _alternatives(name, forms):
        required = fixed + form.get("required", [])
        keys = required + form.get("optional", [])
        if len(set(keys)) != len(keys) or set(keys) - props.keys() or form.keys() - {"required", "optional", "enum"}:
            raise ValueError(contract.text("schema_errors", "fields", name=name, form=form))
        fields = {k: props[k] for k in keys}
        for k, values in form.get("enum", {}).items():
            if k not in fields or not values or not set(values) <= set(fields[k].get("enum", values)):
                raise ValueError(contract.text("schema_errors", "choices", name=name, k=k))
            fields[k] = dict(fields[k], enum=values)
        used.update(keys)
        choices.append(dict(type="object", properties=fields, required=required, additionalProperties=False))
    if not choices or props.keys() - used:
        raise ValueError(contract.text("schema_errors", "missing_form", name=name, fields=sorted(props.keys() - used)))
    return dict(anyOf=choices)


def keywords(schema):
    """Read annotations and type hints without changing boolean schemas used for validation."""
    return schema if isinstance(schema, dict) else {}


def usage(form):
    required = form["required"]
    fields = []
    for key, prop in form["properties"].items():
        choices = keywords(prop).get("enum", [])
        text = key
        if choices:
            text += "=" + "|".join(repr(v) for v in choices)
        fields.append(text if key in required else f"[{text}]")
    return ", ".join(fields)


def _forms(spec, action=None, *, exact=False):
    args = arguments(spec)
    forms = args.get("anyOf", [args])
    if action is not None:
        key, _ = operation_choices(spec["name"], spec)
        matching = [f for f in forms if action in keywords(f["properties"].get(key)).get("enum", [])]
        if exact:
            for form in matching:
                form["properties"][key]["enum"] = [action]
        forms = matching if exact else matching or forms
    return forms


def synopsis(spec, action=None, *, exact=False):
    return [spec["name"] + "(" + usage(form) + ")" for form in _forms(spec, action, exact=exact)]


def _present(name, forms):
    """Separate known IDs from indexed calls without restricting explicit lookup."""
    primary, direct = [], []
    indexed = [f["properties"]["action"]["enum"] for f in forms
               if name == "checklist" and "index" in f["required"]]
    for form in forms:
        fields = form["properties"]
        alternate = indexed and "checklist_id" in fields and fields["action"]["enum"] in indexed
        (direct if alternate else primary).append(name + "(" + usage(form) + ")")
    other = contract.text("requirements", "by_id", forms=" | ".join(direct)) if direct else ""
    return " | ".join(primary), other


def required_forms(pending, offered):
    """Use the fitted call variants, including only indices visible in this decision."""
    guides = contract.section("requirements")["guides"]
    policy = contract.completion_policy()
    aliases = (*policy["receipt_names"].values(), *policy["returned_roles"].values())
    lines = []
    for operation in pending:
        name, _, action = operation.partition(".")
        spec = offered.get(name)
        forms = _forms(spec, action or None, exact=operation not in aliases) if spec else []
        if not forms:
            lines.append(contract.text("requirements", "missing", operation=operation))
            continue
        primary, direct = _present(name, forms)
        lines.append(contract.text("requirements", "binding", operation=operation, forms=primary))
        if direct:
            lines.append(direct)
        if operation in guides:
            lines.append(guides[operation])
        if operation == policy["collection"] and (browse := synopsis(spec, "list", exact=True)):
            lines.append(contract.text("requirements", "discovery", forms=" | ".join(browse)))
    return "\n".join(lines)


def _shape(prop):
    if isinstance(prop, bool):
        return (module_text("agent_common/tools", "mcp_any") if prop
                else module_text("agent_common/tools", "mcp_forbidden"))
    kind = prop.get("type", "value")
    if kind == "array":
        return _shape(prop.get("items", {})) + "[]"
    if kind == "object" and prop.get("properties"):
        fields = []
        for name, field in prop["properties"].items():
            text = name if keywords(field).get("type") == "string" else name + ":" + _shape(field)
            fields.append(text if name in prop.get("required", ()) else "[" + text + "]")
        return "{" + ",".join(fields) + "}"
    return "|".join(kind) if isinstance(kind, list) else kind


def decision_forms(schema, help_fields):
    """Both providers read the same projected definitions regardless of grammar support."""
    lines = []
    for tool in schema["x-hive-tools"]:
        fn = tool["function"]
        params = fn["parameters"]
        forms = params.get("anyOf", [params])
        signatures, direct = _present(fn["name"], forms)
        typed = [key + ":" + _shape(prop) for key, prop in params["properties"].items()
                 if keywords(prop).get("type") != "string" and not keywords(prop).get("enum")]
        lines.append(" ".join(part for part in (signatures, ", ".join(typed), fn.get("description")) if part))
        if direct:
            lines.append(direct)
        for path in help_fields.get(fn["name"], ()):
            field = params
            for key in path.split("."):
                field = keywords(field.get("properties", {}).get(key))
            if field.get("description"):
                lines.append(f"  {path}: {field['description']}")
    return "\n".join(lines)


def description(spec):
    desc = spec.get("desc", "")
    if spec.get("module") == "project_command" and "activity" in spec:
        stats = spec["activity"]
        key = "observed" if stats["calls"] else "unobserved"
        guide = contract.text("project_command", "callable", signature=" | ".join(synopsis(spec)))
        scope = contract.text("decision_text", "shared") if spec.get("binding", {}).get("project") == "*" else contract.text("decision_text", "project")
        return guide + " " + contract.text("project_command", key, scope=scope, purpose=contract.codec().dumps(desc, ensure_ascii=False), **stats)
    if spec.get("workspace"):
        cwd = "." if _journal.is_private() else spec["workspace"]
        desc += " " + contract.text("descriptions", "workspace", cwd=cwd)
    return f"[{spec['host']}] {desc}" if spec.get("host") else desc


def _record(**fields):
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def _call_form(fn):
    parameters = deepcopy(fn.get("parameters", {}))
    if "anyOf" in parameters:
        parameters = dict(type="object", anyOf=parameters["anyOf"])
    return _record(name=dict(type="string", enum=[fn["name"]]),
                   arguments=parameters)


def note_response_schema(indices, note_questions=None):
    shape = contract.input_policy()["note_response_fields"]
    choices = shape["applies_to_current_practice"]["enum"]
    if (not choices or not all(isinstance(item, str) and item.strip() for item in choices)
            or choices != shape["use_checklist"]["enum"]):
        raise ValueError(contract.text("schema_errors", "note_choices"))
    fields = {str(index): _record(**deepcopy(shape)) for index in indices}
    result = _record(**fields)
    if note_questions is not None:
        if not isinstance(note_questions, dict) or note_questions.keys() != fields.keys():
            raise ValueError(contract.text("schema_errors", "note_keys"))
        for key, field in fields.items():
            question = note_questions[key]
            if not isinstance(question, str) or not question.strip():
                raise ValueError(contract.text("schema_errors", "note_question"))
            field["description"] = question
        result["x-hive-public-descriptions"] = True
    return result


def correction(tools, note_indices=(), *, note_questions=None, allow_reply=True):
    canonical = []
    for tool in tools:
        fn = deepcopy(tool["function"])
        fn["parameters"] = expand(deepcopy(fn.get("parameters", {})))
        canonical.append(dict(type="function", function=fn))
    schema = decision_grammar(canonical, note_indices, note_questions, allow_reply)
    schema["x-hive-tools"] = canonical
    return dict(type="json_schema", json_schema=dict(name="decision", strict=True, schema=schema))


def decision_grammar(canonical, note_indices, note_questions, allow_reply):
    choices = [_call_form(tool["function"]) for tool in canonical]
    calls = dict(type="array", minItems=1,
                 items=dict(anyOf=choices) if len(choices) > 1 else choices[0])
    prefix = dict(note_responses=note_response_schema(note_indices, note_questions)) if note_indices else {}
    schema = dict(anyOf=[_record(**prefix, calls=calls)])
    if allow_reply:
        schema["anyOf"].append(_record(**prefix, reply=dict(type="string", minLength=1)))
    return schema


def correction_tools(schema):
    if not isinstance(schema.get("anyOf"), list):
        raise ValueError(contract.text("schema_errors", "recorded_call"))
    stored = schema.get("x-hive-tools")
    if isinstance(stored, list):
        return deepcopy(stored)
    forms = schema["anyOf"]
    calls = [form["properties"]["calls"] for form in forms if "calls" in form.get("properties", {})]
    if len(calls) != 1:
        raise ValueError(contract.text("schema_errors", "recorded_call"))
    items = calls[0]["items"]
    choices = items.get("anyOf") or [items]
    return [dict(function=dict(name=c["properties"]["name"]["enum"][0],
                               parameters=c["properties"]["arguments"])) for c in choices]


def request_tools(request):
    if "response_format" in request:
        return correction_tools(request["response_format"]["json_schema"]["schema"])
    return request["tools"]


def expand(params):
    if "anyOf" not in params or "properties" not in params:
        return params
    common = {k: {a: v for a, v in prop.items() if a != "description"}
              for k, prop in params["properties"].items()}
    return dict(params, anyOf=[
        dict(form, properties={k: {**common[k], **prop} for k, prop in form["properties"].items()})
        for form in params["anyOf"]])


def native_signatures(tools):
    result = signatures(tools)
    for row in result:
        params = row["function"]["parameters"]
        forms = params.get("anyOf", [])
        if len(forms) == 1:
            params.update(expand(params)["anyOf"][0])
            del params["anyOf"]
        else:
            for form in forms:
                for k, prop in form["properties"].items():
                    shared = params["properties"][k]
                    form["properties"][k] = {a: v for a, v in prop.items() if shared.get(a) != v}
    return result


def signatures(tools):
    result = []
    for spec in tools:
        params = arguments(spec)
        if "anyOf" in params:
            fields = {p["name"]: field(p) for p in spec["params"]}
            common = [k for k in fields if all(k in f["required"] for f in params["anyOf"])]
            for form in params["anyOf"]:
                for prop in form["properties"].values():
                    prop.pop("description", None)
            params.update(type="object", properties=fields, required=common, additionalProperties=False)
        fn = dict(name=spec["name"], parameters=params)
        if spec.get("desc"):
            fn["description"] = description(spec)
        result.append(dict(type="function", function=fn))
    return result
