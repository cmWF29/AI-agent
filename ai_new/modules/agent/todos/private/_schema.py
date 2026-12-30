"""Compile the same operation forms for model transport, validation and human-readable usage."""
from copy import deepcopy

from hive_policy import native_batch

from . import _contract as contract, _flat, _journal


_CONSTRAINTS = frozenset((
    "enum", "const", "minLength", "maxLength", "pattern", "minimum", "maximum",
    "exclusiveMinimum", "exclusiveMaximum", "multipleOf", "minItems", "maxItems", "uniqueItems", "items",
))
_DECLARATION = frozenset(("name", "desc", "type", "required", "from_control", "alone", "variants"))


def field(param):
    """Keep the declaration's constraints on both the sampler and validation paths."""
    unknown = param.keys() - _CONSTRAINTS - _DECLARATION
    if unknown:
        raise ValueError(contract.text("schema_errors", "keywords", field=param["name"],
                                       keys=", ".join(sorted(unknown))))
    kind = param.get("type", "string")
    prop = {"type": "array" if kind == "list" else kind}
    for key, value in param.items():
        if key in _CONSTRAINTS:
            prop[key] = deepcopy(value)
    if "variants" in param:
        prop.setdefault("enum", list(param["variants"]))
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
    if "forms" in spec:
        return {action: form for form in spec["forms"] for action in form.get("enum", {}).get("action", ())}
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


def form_fields(form):
    fields = {*form.get("required", ()), *form.get("optional", ())}
    for alternative in form.get("alternatives", ()):
        fields.update(alternative)
    return fields


def _form_params(params, forms):
    fields = set().union(*(form_fields(form) for form in forms))
    return [p for p in params if p.get("required") or p["name"] in fields]


def variant_actions(spec):
    """Bound and indexed forms already have their own parameter projection."""
    return {} if "binding" in spec or "forms" in spec else actions(spec)


def entry_actions(spec, *, automatic=False):
    """Return the ordinary entry actions, excluding already bound forms."""
    name = spec["name"]
    variants = variant_actions(spec)
    if not variants:
        return ()
    policy = contract.input_policy()
    entry = policy["entry_actions"].get(name, variants)
    if automatic:
        entry = policy["automatic_entry_actions"].get(name, entry)
    if set(entry) - variants.keys():
        raise ValueError(contract.text("schema_errors", "action", name=name))
    return tuple(entry)


def issued_entries(spec, direct):
    return [action for action in entry_actions(spec, automatic=True) if action in direct]


def deferred_operations(spec):
    """Only name the variants that can extend an ordinary automatic offer."""
    variants = variant_actions(spec)
    if not variants:
        return {}
    entry = entry_actions(spec, automatic=True)
    name = spec["name"]
    hints = contract.section("disclosure")["operations"].get(name, {})
    return {f"{name}.{action}": hints.get(action, "") for action in variants if action not in entry}


def disclose(spec, requested=(), *, bindings=(), hits=(), explicit=False, lookup=False, automatic=False, issued=None,
             discover=False, deferred=None):
    """A name requests entry forms, an action requests its own form and a Note binds only its index."""
    name = spec["name"]
    variants = variant_actions(spec)
    if not variants:
        return spec
    entry = entry_actions(spec, automatic=automatic)
    indexed = name == "checklist" and bindings
    addresses = checklist_addresses(hits) if name == "checklist" else {}
    direct = variants.keys() & requested
    if explicit or (not indexed and not direct):
        direct.update(entry)
    waiting = name == "checklist" and not (indexed or addresses)
    if waiting and "run" in direct:
        direct.remove("run")
        direct.add("list")
    if issued is not None and (base := issued_entries(spec, direct)):
        issued[name] = base
    visible = {k: v for k, v in variants.items() if k in direct or (indexed and k in ("open", "run"))}
    hidden = [k for k in variants if k not in visible and not (waiting and k == "run")]
    if hidden and deferred is not None:
        deferred[name] = hidden
    if not hidden and name != "checklist":
        return spec
    params = _form_params(spec["params"], visible.values())
    if name == "checklist" and not lookup and visible.keys() <= set(contract.input_policy()["step_actions"]):
        help_fields = contract.section("disclosure")["method_reader"]
        params = [dict(p, desc=help_fields[p["name"]]) if p["name"] in help_fields else p for p in params]
    selector = next(p for p in params if p["name"] == "action")
    params[params.index(selector)] = {**{k: v for k, v in selector.items() if k not in ("desc", "enum")},
                                      "variants": visible}
    hints = contract.section("disclosure")["operations"].get(name, {})
    desc = " ".join(hints[k] for k in visible) if visible.keys() <= hints.keys() else spec["desc"]
    if hidden and discover:
        desc += " " + contract.text("disclosure", "directory",
                                    actions=", ".join(f"{name}.{action}" for action in hidden))
    projected = dict(spec, params=params, desc=desc)
    if name == "checklist":
        return checklist_choices(projected, bindings, direct=direct, addresses=addresses)
    return projected


def memory_reader(spec, memories, indexed):
    """Only current visible quotes and their originating user turns provide short addresses."""
    indices = list(range(1, len(memories) + 1))
    quote = contract.section("recall")["memory_index_form"]
    forms = [*spec["forms"], dict(quote, enum=dict(quote["enum"], index=indices))]
    params = list(spec["params"])
    if indexed:
        params.append(contract.section("indexed"))
        forms.append(contract.section("recall")["indexed_turn_form"])
    return dict(spec, forms=forms, params=params)


def checklist_addresses(hits):
    """Only complete current receipts can name a method. Conflicting snapshots need a fresh lookup."""
    revisions = {}
    for hit in hits:
        revisions.setdefault(hit["id"], set()).add(hit["revision"])
    return {key: next(iter(values)) for key, values in revisions.items() if len(values) == 1}


def checklist_choices(spec, bindings, *, direct=None, addresses=None):
    if not {"open", "run"}.intersection(actions(spec)):
        return spec
    dynamic = deepcopy(spec)
    params = dynamic["params"]
    selector = next(p for p in params if p["name"] == "action")
    variants = selector.pop("variants")
    if bindings:
        position = next(i for i, p in enumerate(params) if p["name"] == "checklist_id")
        params.insert(position, dict(name="index", type="integer", enum=[b["index"] for b in bindings],
                                     desc=contract.text("recall", "index_description")))
    forms = []
    for action, fields in variants.items():
        if action not in ("open", "run"):
            forms.append(dict(fields, enum={"action": [action]}))
            continue
        task = [k for k in fields.get("required", ()) if k != "checklist_id"]
        if bindings:
            forms.append(dict(required=["index", *task], enum={"action": [action]}))
        if direct is not None and action not in direct:
            continue
        if addresses:
            forms.append(dict(required=["checklist_id", *task],
                              enum={"action": [action], "checklist_id": list(addresses)}))
        if action == "open":
            forms.append(dict(optional=["path"], enum={"action": [action]}))
    selector["enum"] = list(dict.fromkeys(form["enum"]["action"][0] for form in forms))
    if addresses and all("checklist_id" not in form_fields(form) or "checklist_id" in form["enum"]
                         for form in forms):
        next(p for p in params if p["name"] == "checklist_id")["enum"] = list(addresses)
    dynamic["forms"] = forms
    dynamic["params"] = _form_params(params, forms)
    return dynamic


def _alternatives(name, forms):
    for form in forms:
        if "alternatives" in form:
            base = dict(form)
            groups = base.pop("alternatives")
            if not groups or not all(groups):
                raise ValueError(contract.text("schema_errors", "fields", name=name, form=form))
            for group in groups:
                yield dict(base, required=[*base.get("required", ()), *group])
        else:
            yield form


def arguments(spec):
    if spec.get("module") == "mcp":
        return _flat.parameters(spec["input_schema"])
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
            if operation == policy["collection"] and spec and (browse := synopsis(spec, "list", exact=True)):
                lines.append(contract.text("requirements", "discover_run", forms=" | ".join(browse)))
            else:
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


def description(spec, *, manual=False):
    desc = spec.get("desc", "")
    if spec.get("module") == "project_command" and "activity" in spec:
        scope = contract.text("decision_text", "shared") if spec.get("binding", {}).get("project") == "*" else contract.text("decision_text", "project")
        guide = contract.text("project_command", "callable", scope=scope, purpose=contract.codec().dumps(desc, ensure_ascii=False))
        if manual:
            stats = spec["activity"]
            guide += " " + contract.text("project_command", "observed" if stats["calls"] else "unobserved", **stats)
        return guide
    if spec.get("workspace"):
        cwd = "." if _journal.is_private() else spec["workspace"]
        desc += " " + contract.text("descriptions", "workspace", cwd=cwd)
    return f"[{spec['host']}] {desc}" if spec.get("host") else desc


def expand(params):
    if "anyOf" not in params or "properties" not in params:
        return params
    common = {k: {a: v for a, v in prop.items() if a != "description"}
              for k, prop in params["properties"].items()}
    return dict(params, anyOf=[
        dict(form, properties={k: {**common[k], **prop} for k, prop in form["properties"].items()})
        for form in params["anyOf"]])


def check_parameters(tools):
    """Reject retired definitions before submitting a live or recorded request."""
    for tool in tools:
        fn = tool["function"]
        params = fn["parameters"]
        for form in (params, *params.get("anyOf", ())):
            if (form.get("type") != "object" or form.get("additionalProperties") is not False
                    or not isinstance(form.get("properties"), dict)
                    or set(form.get("required", ())) - form["properties"].keys()
                    or form["properties"].keys() - params["properties"].keys()):
                raise ValueError(contract.text("schema_errors", "open_object", name=fn["name"]))
        for form in (params, *expand(params).get("anyOf", ())):
            for key, prop in form.get("properties", {}).items():
                if key == "reassign" and fn["name"] == native_batch().delegate:
                    raise ValueError(contract.text("schema_errors", "retired_handoff"))
                if key == "assignment" and fn["name"] == "checklist":
                    raise ValueError(contract.text("schema_errors", "retired_assignment"))
                if not _flat.leaf(prop):
                    raise ValueError(contract.text("schema_errors", "nested", name=fn["name"], field=key))


def native_signatures(tools):
    result = signatures(tools)
    for row in result:
        fn = row["function"]
        params = fn["parameters"]
        forms = params.get("anyOf", [])
        if len(forms) == 1:
            form = forms[0]
            fields = {key: {**params["properties"][key], **field} for key, field in form["properties"].items()}
            params.update(dict(form, properties=fields))
            del params["anyOf"]
        elif forms:
            # Adapters choose how to present alternatives. Keep one machine contract.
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
        if spec.get("confirm_retry"):
            key = spec["confirm_retry"]
            params["properties"][key] = field(contract.section("retry_confirmation"))
            for form in params.get("anyOf", ()):
                form["properties"][key] = {"type": "boolean"}
        fn = dict(name=spec["name"], parameters=params)
        if spec.get("desc"):
            fn["description"] = description(spec)
        result.append(dict(type="function", function=fn))
    check_parameters(result)
    return result
