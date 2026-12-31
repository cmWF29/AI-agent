"""DeepSeek beta Chat Completions. Keep the execution schema independent."""
from hive_policy import DEEPSEEK_BETA, module_text

from . import _client


URL = DEEPSEEK_BETA + "/chat/completions"


def _field(source, optional, codec, *, item=False):
    value = dict(source)
    description = value.pop("description", "")
    kind = value.pop("type")
    kinds = kind if isinstance(kind, list) else [kind]
    if "const" in value:
        value["enum"] = [value.pop("const")]
    lengths = {key: value.pop(key) for key in ("minItems", "maxItems", "minLength", "maxLength", "uniqueItems")
               if key in value}
    if lengths:
        description = module_text("agent_common/llm", "strict_bounds", description=description, limits=codec.dumps(lengths))
    conversion = {}
    escaped = "string" in kinds and ("null" in kinds or optional and "boolean" in kinds)
    if escaped:
        prefix = conversion["prefix"] = module_text("agent_common/llm", "strict_prefix")
        description = module_text("agent_common/llm", "strict_escape", description=description, prefix=prefix)
    branches = []
    for name in kinds:
        if name == "null":
            null = conversion["null"] = module_text("agent_common/llm", "strict_null")
            branches.append(dict(type="string", enum=[null]))
            description = module_text("agent_common/llm", "strict_null_usage", description=description, marker=null)
            continue
        branch = dict(value, type=name)
        allowed = {"enum"}
        if name == "array" and not item:
            branch["items"], conversion["items"] = _field(value["items"], False, codec, item=True)
            allowed.add("items")
        elif name == "string":
            allowed.add("pattern")
            if escaped:
                if "pattern" in branch:
                    description = module_text("agent_common/llm", "strict_bounds", description=description,
                                              limits=codec.dumps(dict(pattern=branch.pop("pattern"))))
                if "enum" in branch:
                    branch["enum"] = [prefix + v if v.startswith(prefix) else v
                                      for v in branch["enum"] if isinstance(v, str)]
        elif name in ("integer", "number"):
            allowed.update(("minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf"))
        elif name != "boolean":
            raise ValueError(module_text("agent_common/llm", "strict_unsupported", field=name))
        if extra := value.keys() - allowed:
            raise ValueError(module_text("agent_common/llm", "strict_unsupported", field=sorted(extra)))
        branches.append(branch)
    if optional:
        # An omission must be outside the parameter's domain, including empty lists,
        # false, zero and every possible user string. Null is not a documented type.
        if escaped or "string" not in kinds:
            marker = (module_text("agent_common/llm", "strict_missing") if escaped
                      else module_text("agent_common/llm", "strict_omit"))
            branches.append(dict(type="string", enum=[marker]))
        else:
            marker = False
            branches.append(dict(type="boolean", enum=[marker]))
        conversion["omit"] = marker
        description = module_text("agent_common/llm", "strict_optional", description=description, marker=codec.dumps(marker))
    field = branches[0] if len(branches) == 1 else dict(anyOf=branches)
    if description:
        field["description"] = description
    return field, conversion


def prepare(data, messages, thinking, codec):
    """Fit the same closed, flat signatures for input measurement and generation."""
    if thinking:
        data["thinking"] = dict(type=thinking)
    if data["stream"]:
        data["stream_options"] = dict(include_usage=True)
    markers = {}
    for index, tool in enumerate(data.get("tools", ())):
        fn = tool["function"]
        params = fn["parameters"]
        if (tool["type"] != "function" or params.get("type") != "object"
                or params.get("additionalProperties") is not False
                or set(params) - {"type", "properties", "required", "additionalProperties", "anyOf", "description"}):
            raise ValueError(module_text("agent_common/llm", "strict_unsupported", field=fn["name"]))
        fields = {}
        conversions = markers[fn["name"]] = {}
        for key, source in params["properties"].items():
            fields[key], conversions[key] = _field(source, key not in params.get("required", ()), codec)
        # provider_tools has already rendered action-specific signatures. Hive
        # validates their cross-field constraints on the decoded execution copy.
        strict = dict(type="object", properties=fields, required=list(fields), additionalProperties=False)
        if "description" in params:
            strict["description"] = params["description"]
        data["tools"][index] = dict(tool, function=dict(fn, strict=True, parameters=strict))
    if thinking != "disabled" and data.get("tools"):
        for item, original in zip(data["messages"], messages, strict=True):
            history = original.get("reasoning_blocks")
            if not history or not item.get("tool_calls"):
                continue
            thought, *calls = history
            if (not _client.is_thinking(thought) or "signature" in thought
                    or len(calls) != len(item["tool_calls"])):
                raise ValueError(module_text("agent_common/llm", "invalid_thinking"))
            item["reasoning_content"] = thought["thinking"]
            for call, block in zip(item["tool_calls"], calls, strict=True):
                if (block.get("type") != "tool_use" or block["id"] != call["id"]
                        or not isinstance(block["input"], dict)):
                    raise ValueError(module_text("agent_common/llm", "invalid_thinking"))
                call["function"] = dict(name=block["name"], arguments=codec.dumps(block["input"], ensure_ascii=False))
    return markers


def _decode(value, conversion):
    if isinstance(value, list) and conversion.get("items"):
        return [_decode(item, conversion["items"]) for item in value]
    if isinstance(value, str):
        if value == conversion.get("null"):
            return None
        if (prefix := conversion.get("prefix")) and value.startswith(prefix + prefix):
            return value[len(prefix):]
    return value


def unpack(out, markers, items, thinking, codec):
    """Decode omission markers once. Leave invalid submissions for normal correction."""
    calls = out.get("tool_calls")
    if not calls or not out.get("ok"):
        return
    originals = []
    for call in calls:
        fn = call["function"]
        try:
            args = codec.loads(fn["arguments"], object_pairs_hook=codec.distinct_fields)
        except (TypeError, ValueError, RecursionError):
            continue
        if not isinstance(args, dict):
            continue
        originals.append(dict(type="tool_use", id=call["id"], name=fn["name"], input=args))
        fields = markers.get(fn["name"], {})
        execution = {}
        for key, value in args.items():
            conversion = fields.get(key, {})
            marker = conversion.get("omit")
            if marker is not None and type(value) is type(marker) and value == marker:
                continue
            execution[key] = _decode(value, conversion)
        if execution != args:
            fn["arguments"] = codec.dumps(execution, ensure_ascii=False)
    if (not thinking or out.get("finish") != "tool_calls" or len(originals) != len(calls)
            or out.get("local_id_indices")):
        return
    parts = [d["reasoning_content"] for event in items for choice in event.get("choices", [])
             if (d := choice.get("delta")) and d.get("reasoning_content") is not None]
    if parts and all(isinstance(part, str) for part in parts):
        out["reasoning_blocks"] = [dict(type="thinking", thinking="".join(parts)), *originals]
