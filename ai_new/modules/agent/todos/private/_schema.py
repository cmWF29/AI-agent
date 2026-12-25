"""Compile the same operation forms for model transport, validation and human-readable usage."""
from copy import deepcopy

from . import _contract as contract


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


def disclose(spec, requested=()):
    name = spec["name"]
    entry = contract.input_policy().get("entry_actions", {}).get(name)
    variants = actions(spec)
    if not entry or not variants or "binding" in spec:
        return spec
    if set(entry) - variants.keys():
        raise ValueError(f"{name}: unknown entry action")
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
    directory = contract.text("disclosure", "directory", name=name, actions=", ".join(hidden), example=hidden[0])
    return dict(spec, params=params, desc=desc + " " + directory)


def checklist_choices(spec, bindings):
    if not bindings:
        return spec
    dynamic = deepcopy(spec)
    params = dynamic["params"]
    selector = next(p for p in params if p["name"] == "action")
    variants = selector.pop("variants")
    selector["enum"] = list(variants)
    params.append(dict(name="index", type="integer", enum=[b["index"] for b in bindings],
                       desc=contract.text("recall", "index_description")))
    forms = [dict(fields, enum={"action": [action]}) for action, fields in variants.items()]
    for action in ("open", "run"):
        if action not in variants:
            continue
        fields = ["index" if k == "checklist_id" else k
                  for k in variants[action].get("required", [])] or ["index"]
        forms.append(dict(required=fields, enum={"action": [action]}))
    dynamic["forms"] = forms
    return dynamic


def arguments(spec):
    params = spec.get("params", [])
    props = {p["name"]: field(p) for p in params}
    fixed = [p["name"] for p in params if p.get("required")]
    alone = [p["name"] for p in params if p.get("alone")]
    selectors = [p for p in params if "variants" in p]
    name = spec["name"]
    if len(props) != len(params) or sum(map(bool, (alone, selectors, "forms" in spec))) > 1:
        raise ValueError(f"{name}: duplicate parameters or conflicting forms")
    if len(selectors) > 1:
        raise ValueError(f"{name}: multiple variant selectors")
    if selectors:
        selector = selectors[0]
        key = selector["name"]
        forms = [dict(fields, enum={key: [action]}) for action, fields in selector["variants"].items()]
        if key not in fixed:
            raise ValueError(f"{name}: {key} selector must be required")
    elif alone:
        if fixed:
            raise ValueError(f"{name}: standalone parameters conflict with required fields")
        forms = [dict(required=[k]) for k in alone] + [dict(optional=[k for k in props if k not in alone])]
    elif "forms" in spec:
        forms = spec["forms"]
    else:
        return dict(type="object", properties=props, required=fixed, additionalProperties=False)
    choices = []
    used = set()
    for form in forms:
        required = fixed + form.get("required", [])
        keys = required + form.get("optional", [])
        if len(set(keys)) != len(keys) or set(keys) - props.keys() or form.keys() - {"required", "optional", "enum"}:
            raise ValueError(f"{name}: invalid fields in {form}")
        fields = {k: props[k] for k in keys}
        for k, values in form.get("enum", {}).items():
            if k not in fields or not values or not set(values) <= set(fields[k].get("enum", values)):
                raise ValueError(f"{name}: invalid choices for {k}")
            fields[k] = dict(fields[k], enum=values)
        used.update(keys)
        choices.append(dict(type="object", properties=fields, required=required, additionalProperties=False))
    if not choices or props.keys() - used:
        raise ValueError(f"{name}: no form for {sorted(props.keys() - used)}")
    return dict(anyOf=choices)


def usage(form):
    required = form["required"]
    fields = []
    for key, prop in form["properties"].items():
        choices = prop.get("enum", [])
        text = key
        if choices:
            text += "=" + "|".join(repr(v) for v in choices)
        fields.append(text if key in required else f"[{text}]")
    return ", ".join(fields)


def synopsis(spec, action=None):
    args = arguments(spec)
    forms = args.get("anyOf", [args])
    if action is not None:
        matching = [f for f in forms if action in f["properties"].get("action", {}).get("enum", [])]
        forms = matching or forms
    return [spec["name"] + "(" + usage(form) + ")" for form in forms]


def description(spec):
    desc = spec.get("desc", "")
    if spec.get("module") == "project_command" and "activity" in spec:
        stats = spec["activity"]
        key = "observed" if stats["calls"] else "unobserved"
        guide = contract.text("project_command", "callable", signature=" | ".join(synopsis(spec)))
        scope = "Shared" if spec.get("binding", {}).get("project") == "*" else "Project"
        return guide + " " + contract.text("project_command", key, scope=scope, purpose=contract.codec().dumps(desc, ensure_ascii=False), **stats)
    if spec.get("workspace"):
        desc += " " + contract.text("descriptions", "workspace", cwd=spec["workspace"])
    return f"[{spec['host']}] {desc}" if spec.get("host") else desc


def _record(**fields):
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def _merge_property(left, right):
    if not left or not right:
        return {}
    if left == right:
        return deepcopy(left)
    kind = left.get("type")
    if kind is None or kind != right.get("type"):
        return {}
    merged = {k: deepcopy(v) for k, v in left.items() if k not in ("description", "enum", "required")}
    if "enum" in left or "enum" in right:
        if "enum" in left and "enum" in right:
            merged["enum"] = list(dict.fromkeys([*left["enum"], *right["enum"]]))
        else:
            merged.pop("enum", None)
    for key in ("minLength", "minimum", "minItems"):
        if key in left and key in right:
            merged[key] = min(left[key], right[key])
        else:
            merged.pop(key, None)
    if left.get("pattern") != right.get("pattern"):
        merged.pop("pattern", None)
    if kind == "array":
        merged["items"] = _merge_property(left.get("items", {}), right.get("items", {}))
    elif kind == "object":
        left_props, right_props = left.get("properties"), right.get("properties")
        if isinstance(left_props, dict) and isinstance(right_props, dict):
            merged["properties"] = {
                key: _merge_property(left_props.get(key, {}), right_props.get(key, {}))
                for key in dict.fromkeys([*left_props, *right_props])
            }
        else:
            merged = {"type": "object"}
        shared_required = [key for key in left.get("required", []) if key in right.get("required", [])]
        if shared_required:
            merged["required"] = shared_required
        else:
            merged.pop("required", None)
    if left.get("additionalProperties") is False and right.get("additionalProperties") is False:
        merged["additionalProperties"] = False
    else:
        merged.pop("additionalProperties", None)
    return merged


def _flat_properties(tools):
    merged = {}
    for tool in tools:
        params = tool["function"].get("parameters", {})
        for key, prop in params.get("properties", {}).items():
            clean = {k: deepcopy(v) for k, v in prop.items() if k != "description"}
            merged[key] = _merge_property(merged[key], clean) if key in merged else clean
    return merged


def correction(tools):
    canonical = []
    for tool in tools:
        fn = deepcopy(tool["function"])
        fn["parameters"] = expand(deepcopy(fn.get("parameters", {})))
        canonical.append(dict(type="function", function=fn))
    names = [tool["function"]["name"] for tool in canonical]
    call = _record(name=dict(type="string", enum=names),
                   arguments=dict(type="object", properties=_flat_properties(canonical),
                                   additionalProperties=False))
    calls = dict(type="array", minItems=1, items=call)
    schema = dict(type="object",
                  properties=dict(calls=calls, reply=dict(type="string", minLength=1)),
                  minProperties=1, maxProperties=1, additionalProperties=False)
    schema["x-hive-tools"] = canonical
    return dict(type="json_schema", json_schema=dict(name="decision", strict=True, schema=schema))


def correction_tools(schema):
    stored = schema.get("x-hive-tools")
    if isinstance(stored, list):
        return deepcopy(stored)
    choices = schema["anyOf"][0]["properties"]["calls"]["items"]["anyOf"]
    return [dict(function=dict(name=c["properties"]["name"]["enum"][0],
                               parameters=c["properties"]["arguments"])) for c in choices]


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
