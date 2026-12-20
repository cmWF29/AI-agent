def schema(p):
    props, required = {}, []
    for item in p.get("tool") or []:
        raw = item.get("type") or "string"
        t = "array" if raw == "list" else raw
        prop = {"type": t}
        if item.get("enum"):
            prop["enum"] = list(item["enum"])
        if item.get("desc"):
            prop["description"] = item["desc"]
        if item.get("variants"):
            variants = item["variants"]
            prop["enum"] = list(variants)
            signatures = []
            for action, fields in variants.items():
                names = [arg["name"] for arg in p["tool"] if arg.get("required") and arg["name"] != item["name"]]
                names.extend(fields.get("required", []))
                names.extend(key + "?" for key in fields.get("optional", []))
                signatures.append(action + "(" + ", ".join(names) + ")")
            forms = f"Fields by {item['name']} (? optional). " + " ".join(signatures)
            prop["description"] = " ".join(filter(None, (item.get("desc"), forms)))
        if t == "array":
            # Legacy extensions may leave the item schema unconstrained.
            items = item.get("items")
            prop["items"] = dict(items) if isinstance(items, dict) else {}
        props[item["name"]] = prop
        if item.get("required"):
            required.append(item["name"])
    fn = {"name": p.get("name"), "parameters": {"type": "object", "properties": props,
                                                 "required": required}}
    if p.get("name") in {"memory", "todo", "means", "shell", "done"}:
        fn["parameters"]["additionalProperties"] = False
    if p.get("name") == "memory" and {"number", "query"} <= props.keys():
        fn["parameters"]["oneOf"] = [{"required": ["number"]}, {"required": ["query"]}]
    for key in ("argv", "tasks"):
        if p.get("name") in ("shell", "todo") and key in props:
            props[key]["minItems"] = 1
    if p.get("desc"):
        fn["description"] = p["desc"]
    return {"type": "function", "function": fn}


def signatures(tools):
    return [schema(dict(name=t["name"], desc=t.get("desc"), tool=t.get("params"))) for t in tools]
