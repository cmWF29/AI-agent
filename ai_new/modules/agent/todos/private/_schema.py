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
        return guide + " " + contract.text("project_command", key, purpose=contract.codec().dumps(desc, ensure_ascii=False), **stats)
    if spec.get("workspace"):
        desc += " " + contract.text("descriptions", "workspace", cwd=spec["workspace"])
    return f"[{spec['host']}] {desc}" if spec.get("host") else desc


def _record(**fields):
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def correction(tools):
    choices = [_record(name=dict(type="string", enum=[fn["name"]]), arguments=fn["parameters"])
               for fn in (tool["function"] for tool in tools)]
    calls = dict(type="array", minItems=1, items=dict(anyOf=choices))
    schema = dict(anyOf=[_record(calls=calls), _record(reply=dict(type="string", minLength=1))])
    return dict(type="json_schema", json_schema=dict(name="decision", strict=True, schema=schema))


def correction_tools(schema):
    choices = schema["anyOf"][0]["properties"]["calls"]["items"]["anyOf"]
    return [dict(function=dict(name=c["properties"]["name"]["enum"][0],
                               parameters=c["properties"]["arguments"])) for c in choices]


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
