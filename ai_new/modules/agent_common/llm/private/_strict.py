"""DeepSeek beta Chat Completions. Keep the execution schema independent."""
from hive_policy import DEEPSEEK_BETA, module_text

from . import _client


URL = DEEPSEEK_BETA + "/chat/completions"


def _scalar(source, codec):
    value = dict(source)
    kind = value.pop("type")
    kinds = kind if isinstance(kind, list) else [kind]
    if "const" in value:
        value["enum"] = [value.pop("const")]
    description = value.pop("description", "")
    limits = {key: value.pop(key) for key in ("minLength", "maxLength") if key in value}
    if limits:
        description = module_text("agent_common/llm", "strict_bounds", description=description, limits=codec.dumps(limits))
    rules = {"string": {"pattern"}, "boolean": set(), "integer": {"minimum", "maximum", "exclusiveMinimum",
                                                                 "exclusiveMaximum", "multipleOf"}}
    rules["number"] = rules["integer"]
    allowed, branches = {"enum"}, []
    for name in kinds:
        if name == "null":
            continue
        if name not in rules:
            raise ValueError(module_text("agent_common/llm", "strict_unsupported", field=name))
        allowed.update(rules[name])
        branch = {k: v for k, v in value.items() if k in rules[name]}
        if "enum" in value:
            types = {"string": (str,), "boolean": (bool,), "integer": (int,), "number": (int, float)}
            branch["enum"] = [v for v in value["enum"] if type(v) in types[name]]
            if not branch["enum"]:
                continue
        branches.append(dict(branch, type=name))
    if extra := value.keys() - allowed:
        raise ValueError(module_text("agent_common/llm", "strict_unsupported", field=sorted(extra)))
    if not branches:
        if "null" not in kinds:
            raise ValueError(module_text("agent_common/llm", "strict_unsupported", field=kind))
        branches.append(dict(type="string"))
    field = branches[0] if len(branches) == 1 else dict(anyOf=branches)
    if description:
        field["description"] = description
    return field, "null" in kinds


def _parameters(params, codec):
    fields, conversions = {}, {}
    reserved = set(params["properties"])

    def companion(key, suffix):
        name = key + suffix
        while name in reserved:
            name += "_"
        reserved.add(name)
        return name

    for key, source in params["properties"].items():
        optional = key not in params.get("required", ())
        vector = source.get("type") == "array"
        item, nullable = _scalar(source["items"] if vector else source, codec)
        if not vector and not nullable and not optional:
            fields[key] = item
            continue
        if optional or nullable:
            conversions[key] = dict(optional=optional, vector=vector)
        field = fields[key] = dict(type="array", items=item)
        if vector:
            description = source.get("description", "")
            limits = {k: v for k, v in source.items() if k not in ("type", "items", "description")}
            if limits:
                description = module_text("agent_common/llm", "strict_bounds", description=description,
                                          limits=codec.dumps(limits))
            if optional and not source.get("minItems"):
                present = conversions[key]["present"] = companion(key, "_present")
                fields[present] = dict(type="boolean", description=module_text(
                    "agent_common/llm", "strict_present", field=key))
            elif optional:
                description = module_text("agent_common/llm", "strict_vector", description=description)
        else:
            description = item.pop("description", "")
            if optional:
                description = module_text("agent_common/llm", "strict_optional", description=description)
        if nullable:
            if vector:
                positions = conversions[key]["nulls"] = companion(key, "_null_positions")
                fields[positions] = dict(type="array", items=dict(type="integer", minimum=1),
                                         description=module_text("agent_common/llm", "strict_nulls", field=key))
            else:
                flag = conversions[key]["null"] = companion(key, "_is_null")
                fields[flag] = dict(type="boolean", description=module_text(
                    "agent_common/llm", "strict_null", field=key))
        if description:
            field["description"] = description
    return fields, conversions


def prepare(data, messages, thinking, codec):
    """Fit the same closed, flat signatures for input measurement and generation."""
    if thinking:
        data["thinking"] = dict(type=thinking)
    if data["stream"]:
        data["stream_options"] = dict(include_usage=True)
    layouts = {}
    for index, tool in enumerate(data.get("tools", ())):
        fn = tool["function"]
        params = fn["parameters"]
        if (tool["type"] != "function" or params.get("type") != "object"
                or params.get("additionalProperties") is not False
                or set(params) - {"type", "properties", "required", "additionalProperties", "anyOf", "description"}):
            raise ValueError(module_text("agent_common/llm", "strict_unsupported", field=fn["name"]))
        fields, conversions = _parameters(params, codec)
        layouts[fn["name"]] = (fields.keys(), params["properties"].keys(), conversions)
        # provider_tools has already rendered action-specific signatures. Hive
        # validates their cross-field constraints on the decoded execution copy.
        strict = dict(type="object", properties=fields, required=list(fields), additionalProperties=False)
        if "description" in params:
            strict["description"] = params["description"]
        data["tools"][index] = dict(tool, function=dict(fn, strict=True, parameters=strict))
    if data.get("tools"):
        for item, original in zip(data["messages"], messages, strict=True):
            history = original.get("reasoning_blocks")
            if not history or not item.get("tool_calls"):
                continue
            calls = history
            if _client.is_thinking(history[0]):
                thought, *calls = history
                if "signature" in thought:
                    raise ValueError(module_text("agent_common/llm", "invalid_thinking"))
                if thinking != "disabled":
                    item["reasoning_content"] = thought["thinking"]
            if len(calls) != len(item["tool_calls"]):
                raise ValueError(module_text("agent_common/llm", "invalid_thinking"))
            for call, block in zip(item["tool_calls"], calls, strict=True):
                if (block.get("type") != "tool_use" or block["id"] != call["id"]
                        or not isinstance(block["input"], dict)):
                    raise ValueError(module_text("agent_common/llm", "invalid_thinking"))
                call["function"] = dict(name=block["name"], arguments=codec.dumps(block["input"], ensure_ascii=False))
    return layouts


def _decode(args, layout):
    keys, original, conversions = layout
    if args.keys() != keys:
        raise ValueError(", ".join(sorted(keys ^ args.keys())))
    result = {}
    for key, value in args.items():
        if key not in original:
            continue
        if key not in conversions:
            result[key] = value
            continue
        options = conversions[key]
        if not isinstance(value, list) or any(isinstance(v, (dict, list)) or v is None for v in value):
            raise ValueError(key)
        if flag := options.get("null"):
            if type(args[flag]) is not bool or args[flag] and value:
                raise ValueError(flag)
            if args[flag]:
                result[key] = None
                continue
        if positions := options.get("nulls"):
            indices = args[positions]
            if (not isinstance(indices, list) or any(type(n) is not int for n in indices)
                    or indices != sorted(set(indices))):
                raise ValueError(positions)
            length = len(value) + len(indices)
            if indices and (indices[0] < 1 or indices[-1] > length):
                raise ValueError(positions)
            nulls, supplied = set(indices), iter(value)
            value = [None if n in nulls else next(supplied) for n in range(1, length + 1)]
        if present := options.get("present"):
            if type(args[present]) is not bool or not args[present] and value:
                raise ValueError(present)
            if not args[present]:
                continue
        elif options["optional"] and not value:
            continue
        if not options["vector"]:
            if len(value) != 1:
                raise ValueError(key)
            value = value[0]
        result[key] = value
    return result


def unpack(out, layouts, items, thinking, codec):
    """Decode only complete batches. Keep wire arguments for rejection and continuation."""
    calls = out.get("tool_calls")
    if not calls or not out.get("ok"):
        return
    originals, decoded = [], []
    for index, call in enumerate(calls, 1):
        fn = call["function"]
        try:
            args = codec.loads(fn["arguments"], object_pairs_hook=codec.distinct_fields)
        except (TypeError, ValueError, RecursionError):
            args = None
        if not isinstance(args, dict):
            out.setdefault("argument_error", module_text("agent_common/llm", "strict_object",
                                                         index=index, name=fn["name"]))
            continue
        originals.append(dict(type="tool_use", id=call["id"], name=fn["name"], input=args))
        if fn["name"] not in layouts:
            out.setdefault("argument_error", module_text("agent_common/llm", "strict_name",
                                                         index=index, name=fn["name"]))
            continue
        try:
            execution = _decode(args, layouts[fn["name"]])
        except ValueError as exc:
            out.setdefault("argument_error", module_text("agent_common/llm", "strict_invalid", index=index,
                                                         name=fn["name"], field=str(exc)))
        else:
            decoded.append((fn, execution))
    if "argument_error" not in out:
        for fn, execution in decoded:
            fn["arguments"] = codec.dumps(execution, ensure_ascii=False)
    if (out.get("finish") not in ("tool_calls", "stop") or len(originals) != len(calls)
            or out.get("local_id_indices")):
        return
    # The private, route-bound batch must retain the issuer's wire arguments
    # even when the provider has no thought channel for this turn.
    out["reasoning_blocks"] = originals
    if not thinking:
        return
    parts = [d["reasoning_content"] for event in items for choice in event.get("choices", [])
             if (d := choice.get("delta")) and d.get("reasoning_content") is not None]
    if parts and all(isinstance(part, str) for part in parts) and any(parts):
        out["reasoning_blocks"] = [dict(type="thinking", thinking="".join(parts)), *originals]
