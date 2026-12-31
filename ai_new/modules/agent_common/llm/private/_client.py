"""Convert standard LLM inputs to payloads and response objects to conversation results.

The net, codec and config modules handle networking, serialization and configuration respectively.
"""
from __future__ import annotations

from hive_policy import DEEPSEEK_MESSAGES as DEEPSEEK, module_text


def is_thinking(block):
    return (isinstance(block, dict) and block.get("type") == "thinking"
            and isinstance(block.get("thinking"), str) and (block.get("signature") is None
                                                          or isinstance(block["signature"], str))
            and not set(block) - {"type", "thinking", "signature"})


def qwen_thought(history):
    if len(history) != 1 or not is_thinking(history[0]) or "signature" in history[0]:
        raise ValueError(module_text("agent_common/llm", "invalid_thinking"))
    return history[0]["thinking"]


def retain_reasoning(data, messages):
    """Opt in only on a supporting transport, after sanitizing the public fields."""
    if not data.get("tools"):
        return
    for item, source in zip(data["messages"], messages, strict=True):
        history = source.get("reasoning_blocks")
        if item["role"] == "assistant" and item.get("tool_calls") and history:
            if "think" in data:
                qwen_thought(history)
            item["reasoning_blocks"] = history


def _assistant_blocks(item, calls, thinking):
    """Keep provider arguments with signed thinking, independent of the execution copy."""
    text = item.get("content") or ""
    history = item.get("reasoning_blocks") if thinking != "disabled" else None
    if not history or all(is_thinking(block) for block in history):
        visible = [dict(type="text", text=text)] if text else []
        return [*(history or ()), *visible, *calls]
    blocks = []
    pos = used = 0
    for block in history:
        if is_thinking(block):
            blocks.append(block)
        elif (isinstance(block, dict) and block.get("type") == "tool_use"
              and set(block) == {"type", "id", "name", "input"} and isinstance(block["input"], dict)
              and isinstance(block["name"], str) and used < len(calls) and block["id"] == calls[used]["id"]):
            blocks.append(block)
            used += 1
        elif (isinstance(block, dict) and block.get("type") == "text" and set(block) == {"type", "length"}
              and type(block["length"]) is int and block["length"] >= 0):
            end = pos + block["length"]
            blocks.append(dict(type="text", text=text[pos:end]))
            pos = end
        else:
            raise ValueError(module_text("agent_common/llm", "invalid_thinking"))
    if pos != len(text) or used != len(calls):
        raise ValueError(module_text("agent_common/llm", "invalid_thinking"))
    return blocks


def messages_payload(payload, decode, thinking=None):
    messages = []
    system = []
    previous_role = None
    for item in payload["messages"]:
        role = item["role"]
        if role == "system":
            system.append(item["content"])
            continue
        if role == "tool":
            result = dict(type="tool_result", tool_use_id=item["tool_call_id"], content=item["content"])
            if previous_role == "tool":
                messages[-1]["content"].append(result)
            else:
                messages.append(dict(role="user", content=[result]))
        elif item.get("tool_calls"):
            calls = []
            for call in item["tool_calls"]:
                fn = call["function"]
                args = fn.get("arguments", {})
                if isinstance(args, str):
                    args = decode(args)
                if not isinstance(args, dict):
                    raise ValueError(module_text("agent_common/llm", "recorded_arguments"))
                calls.append(dict(type="tool_use", id=call["id"], name=fn["name"], input=args))
            messages.append(dict(role=role, content=_assistant_blocks(item, calls, thinking)))
        else:
            messages.append(item)
        previous_role = role
    data = dict(model=payload["model"], messages=messages, stream=payload["stream"])
    if thinking:
        data["thinking"] = dict(type=thinking)
    if system:
        data["system"] = system[0] if len(system) == 1 else "\n\n".join(system)
    if payload.get("tools"):
        data["tools"] = [dict(name=fn["name"], description=fn.get("description", ""),
                              input_schema=fn.get("parameters") or {"type": "object"})
                         for fn in (t["function"] for t in payload["tools"])]
    choice = payload.get("tool_choice")
    if choice:
        if isinstance(choice, dict):
            data["tool_choice"] = dict(type="tool", name=choice["function"]["name"])
        else:
            data["tool_choice"] = dict(type="any" if choice == "required" else choice)
    if "temperature" in payload:
        data["temperature"] = payload["temperature"]
    return data


def _sanitize(messages, local=False):
    out = []
    if not isinstance(messages, (list, tuple)):
        return None
    for m in messages:
        if not isinstance(m, dict):
            return None
        item = {"role": m.get("role") or "user"}
        if item["role"] == "assistant":
            item["content"] = m.get("content")
            if m.get("tool_calls"):
                item["tool_calls"] = m["tool_calls"]
        elif item["role"] == "tool":
            item["content"] = m.get("content") or ""
            item["tool_call_id"] = m.get("tool_call_id") or ""
            if local and m.get("tool_name"):
                item["tool_name"] = m["tool_name"]
        else:
            item["content"] = m.get("content") or ""
        out.append(item)
    return out


def is_ollama(base_url, ports):
    return (base_url or "").rstrip("/") in {
        f"http://{host}:{port}/v1" for port in ports for host in ("127.0.0.1", "localhost")}


def encode(base_url=None, api_key=None, model=None, messages=None,
           tools=None, tool_choice=None, stream=False, temperature=None, ollama_reasoning_effort=None,
           ollama_ports=()):
    """标准输入 → {url, headers, payload}。payload 是对象，序列化交给 codec。"""
    base = (base_url or "").rstrip("/")
    if not base:
        return {"ok": False, "error": module_text("agent_common/llm", "missing_url"), "code": "llm_not_configured"}
    clean = _sanitize(messages or [], is_ollama(base, ollama_ports))
    if clean is None:
        return {"ok": False, "error": module_text("agent_common/llm", "invalid_messages"),
                "code": "bad_messages"}
    payload = {"model": model or "", "messages": clean,
               "stream": bool(stream)}
    if is_ollama(base, ollama_ports):
        if stream:
            payload["stream_options"] = {"include_usage": True}
        if ollama_reasoning_effort is not None:
            payload["reasoning_effort"] = ollama_reasoning_effort
    if tools:
        if not isinstance(tools, (list, tuple)):
            return {"ok": False, "error": module_text("agent_common/llm", "invalid_tools"), "code": "bad_tools"}
        payload["tools"] = list(tools)
        if tool_choice:
            payload["tool_choice"] = tool_choice
    if temperature is not None:
        try:
            temp = float(temperature)
        except (TypeError, ValueError):
            return {"ok": False, "error": module_text("agent_common/llm", "invalid_temperature"),
                    "code": "bad_temperature"}
        if temp != temp or temp in (float("inf"), float("-inf")):
            return {"ok": False, "error": module_text("agent_common/llm", "nonfinite_temperature"),
                    "code": "bad_temperature"}
        payload["temperature"] = temp
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = " ".join(("Bearer", str(api_key)))
    return {"ok": True, "url": base + "/chat/completions",
            "headers": headers, "payload": payload}


def _choice(payload):
    choices = payload.get("choices") if isinstance(payload, dict) else None
    if not isinstance(choices, (list, tuple)) or len(choices) != 1:
        return None
    head = choices[0]
    if not isinstance(head, dict):
        return None
    index = head.get("index", 0)
    return head if type(index) is int and index == 0 else None


def _counter(value):
    return value if type(value) is int and value >= 0 else None


def _cache_split(total, hits, misses):
    """Keep an unmeasured cache distinct from a measured cold prompt."""
    if type(total) is not int or total < 0 or (hits is None and misses is None):
        return None, None
    if any(type(n) is not int or not 0 <= n <= total for n in (hits, misses) if n is not None):
        return None, None
    if hits is None:
        hits = total - misses
    if misses is not None and hits + misses != total:
        return None, None
    return hits, total - hits


def usage_norm(raw):
    """Normalize provider counters without estimating unreported cache activity."""
    if not isinstance(raw, dict):
        return None
    total = _counter(raw.get("total_tokens"))
    if "input_tokens" in raw or "output_tokens" in raw:
        counts = [_counter(raw.get("input_tokens")), _counter(raw.get("cache_read_input_tokens", 0)),
                  _counter(raw.get("cache_creation_input_tokens", 0))]
        raw = dict(prompt_tokens=sum(counts) if None not in counts else None,
                   prompt_cache_hit_tokens=raw.get("cache_read_input_tokens"), completion_tokens=raw.get("output_tokens"))
    details = raw.get("prompt_tokens_details")
    details = details if isinstance(details, dict) else {}
    hit = raw.get("prompt_cache_hit_tokens")
    if hit is None:
        hit = details.get("cached_tokens")
    prompt = _counter(raw.get("prompt_tokens"))
    hit_n, miss_n = _cache_split(prompt, hit, raw.get("prompt_cache_miss_tokens"))
    completion = _counter(raw.get("completion_tokens"))
    if total is None and prompt is not None and completion is not None:
        total = prompt + completion
    return {"prompt_tokens": prompt, "completion_tokens": completion,
            "total_tokens": total, "cache_hit_tokens": hit_n,
            "cache_miss_tokens": miss_n}


def decode(payload):
    """响应对象 → {content, tool_calls, finish, usage}；形状不对返回 ok=False。"""
    if not isinstance(payload, dict):
        return {"ok": False, "error": module_text("agent_common/llm", "invalid_response"), "code": "llm_bad_payload"}
    if payload.get("error"):
        return {"ok": False, "error": str(payload.get("error")), "code": "llm_error"}
    choice = _choice(payload)
    if choice is None:
        return {"ok": False, "error": module_text("agent_common/llm", "no_choices"), "code": "llm_bad_payload"}
    msg = choice.get("message")
    if msg is None:
        msg = {}
    if not isinstance(msg, dict):
        return {"ok": False, "error": module_text("agent_common/llm", "invalid_message"), "code": "llm_bad_payload"}
    content = msg.get("content")
    if content is not None and not isinstance(content, str):
        return {"ok": False, "error": module_text("agent_common/llm", "invalid_content"), "code": "llm_bad_payload"}
    tool_calls = msg.get("tool_calls")
    if tool_calls is not None and not isinstance(tool_calls, (list, tuple)):
        return {"ok": False, "error": module_text("agent_common/llm", "invalid_calls"), "code": "llm_bad_payload"}
    return {"ok": True, "content": content or "",
            "tool_calls": list(tool_calls) if tool_calls else None,
            "finish": choice.get("finish_reason"),
            "usage": usage_norm(payload.get("usage"))}


def messages_events(items, history):
    usage, active, seen = {}, {}, set()
    finish = None
    stopped = False
    for obj in items:
        kind = obj.get("type")
        if kind == "error" or obj.get("error"):
            raise ValueError(str(obj.get("error") or module_text("agent_common/llm", "deepseek_error")))
        if stopped:
            raise ValueError(module_text("agent_common/llm", "past_stop"))
        if kind == "message_start":
            usage.update(obj["message"].get("usage") or {})
        elif kind == "content_block_start":
            index, block = obj["index"], obj["content_block"]
            if type(index) is not int or index < 0:
                raise ValueError(module_text("agent_common/llm", "malformed_event"))
            if index in seen:
                raise ValueError(module_text("agent_common/llm", "duplicate_block"))
            seen.add(index)
            active[index] = block["type"]
            if block["type"] == "thinking":
                history[index] = {}
                for key in ("thinking", "signature"):
                    if key not in block:
                        continue
                    if key == "signature" and block[key] is None:
                        history[index][key] = []
                    elif isinstance(block[key], str):
                        history[index][key] = [block[key]]
                    else:
                        raise ValueError(module_text("agent_common/llm", "invalid_thinking"))
            if block["type"] == "text":
                history[index] = dict(type="text", length=len(block.get("text") or ""))
            if block["type"] == "text" and block.get("text"):
                yield dict(choices=[dict(delta=dict(content=block["text"]))])
            if block["type"] == "tool_use":
                if not block.get("id") or not block.get("name"):
                    raise ValueError(module_text("agent_common/llm", "tool_block"))
                history[index] = dict(type="tool_use", id=block["id"], name=block["name"])
                if block.get("input"):
                    raise ValueError(module_text("agent_common/llm", "initial_input"))
                call = dict(index=index, id=block["id"], function=dict(name=block["name"]))
                yield dict(choices=[dict(delta=dict(tool_calls=[call]))])
        elif kind == "content_block_delta":
            index, delta = obj["index"], obj["delta"]
            if index not in active:
                raise ValueError(module_text("agent_common/llm", "outside_block"))
            if delta["type"] == "text_delta":
                if active[index] != "text":
                    raise ValueError(module_text("agent_common/llm", "text_block"))
                history[index]["length"] += len(delta["text"])
                yield dict(choices=[dict(delta=dict(content=delta["text"]))])
            elif delta["type"] in ("thinking_delta", "signature_delta"):
                key = delta["type"].removesuffix("_delta")
                if active[index] != "thinking" or not isinstance(delta.get(key), str):
                    raise ValueError(module_text("agent_common/llm", "invalid_thinking"))
                history[index].setdefault(key, []).append(delta[key])
            elif delta["type"] == "input_json_delta":
                if active[index] != "tool_use":
                    raise ValueError(module_text("agent_common/llm", "argument_block"))
                call = dict(index=index, function=dict(arguments=delta["partial_json"]))
                yield dict(choices=[dict(delta=dict(tool_calls=[call]))])
            elif active[index] in ("text", "tool_use", "thinking"):
                raise ValueError(module_text("agent_common/llm", "unexpected_delta"))
        elif kind == "content_block_stop":
            index = obj["index"]
            if active.pop(index) == "thinking":
                if "thinking" not in history[index]:
                    raise ValueError(module_text("agent_common/llm", "invalid_thinking"))
                history[index] = dict(type="thinking", **{
                    k: "".join(parts) if parts else None for k, parts in history[index].items()})
        elif kind == "message_delta":
            usage.update(obj.get("usage") or {})
            stop = obj["delta"].get("stop_reason")
            if stop and finish and finish != stop:
                raise ValueError(module_text("agent_common/llm", "stop_conflict"))
            finish = stop or finish
        elif kind == "message_stop":
            stopped = True
        elif kind != "ping":
            raise ValueError(module_text("agent_common/llm", "malformed_event"))
    if active or not finish or not stopped:
        raise ValueError(module_text("agent_common/llm", "incomplete"))
    for key in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens"):
        if key in usage and (type(usage[key]) is not int or usage[key] < 0):
            raise ValueError(module_text("agent_common/llm", "invalid_tokens"))
    mapped = {"end_turn": "stop", "tool_use": "tool_calls", "max_tokens": "length"}
    yield dict(choices=[dict(delta={}, finish_reason=mapped.get(finish, finish))], usage=usage)


GRAMMAR_KEYS = {
    "type", "properties", "required", "items", "additionalProperties", "anyOf", "oneOf",
    "allOf", "enum", "const", "minProperties", "maxProperties", "minItems", "maxItems", "uniqueItems",
    "minLength", "maxLength", "pattern", "minimum", "maximum", "exclusiveMinimum",
    "exclusiveMaximum", "format",
}


def ollama_grammar(schema):
    """Project the output constraints for independent requests without private annotations."""
    if not isinstance(schema, dict):
        return schema
    result = {}
    for key, value in schema.items():
        if key not in GRAMMAR_KEYS:
            continue
        if key == "properties":
            value = {name: ollama_grammar(field) for name, field in value.items()}
        elif key == "items":
            value = ollama_grammar(value)
        else:
            for branch_key in ("anyOf", "oneOf", "allOf"):
                if key == branch_key:
                    value = [ollama_grammar(branch) for branch in value]
        result[key] = value
    return result


def _unpaired_tool_delimiter(parts, delimiters):
    """Match reserved content fragments in order, leaving inline quotations intact."""
    pending = 0
    for index, part in enumerate(parts):
        if part == delimiters["start"]:
            pending += 1
        elif part == delimiters["end"]:
            if pending:
                pending -= 1
            elif index == len(parts) - 1:
                return True
    return pending != 0


def _ollama(items, delimiters=None):
    calls = []
    for i, obj in enumerate(items):
        if isinstance(obj, dict) and obj.get("error"):
            error = obj["error"]
            malformed = isinstance(error, str) and error.startswith("error parsing tool call:")
            return dict(ok=False, code="ollama_tool_parse" if malformed else "ollama_stream_error",
                        error=module_text("agent_common/llm", "ollama_stopped", error=error))
        if not isinstance(obj, dict) or obj.get("done") is not (i == len(items)-1):
            return dict(ok=False, code="incomplete_reply", error=module_text("agent_common/llm", "ollama_incomplete"))
        message = obj.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            return dict(ok=False, code="llm_bad_payload", error=module_text("agent_common/llm", "ollama_missing_content"))
        native = message.get("tool_calls", [])
        if native is not None:
            if not isinstance(native, list) or not all(isinstance(call, dict) for call in native):
                return dict(ok=False, code="llm_bad_payload", error=module_text("agent_common/llm", "ollama_invalid_calls"))
            calls.extend(native)
    last = items[-1]
    usage = dict(prompt_tokens=last.get("prompt_eval_count"), completion_tokens=last.get("eval_count"),
                 prompt_cache_hit_tokens=last.get("prompt_eval_cached_count"))
    parts = [obj["message"]["content"] for obj in items if obj["message"]["content"]]
    content = "".join(parts)
    finish = last.get("done_reason")
    if delimiters and finish == "stop" and _unpaired_tool_delimiter(parts, delimiters):
        return dict(ok=False, code="ollama_tool_parse", error=delimiters["error"],
                    content=content, finish=finish, usage=usage_norm(usage))
    return dict(ok=True, content=content, tool_calls=calls or None, finish=finish, usage=usage_norm(usage))


_DECISION_FIELDS = frozenset(("choices", "delta", "message", "content", "tool_calls", "function_call", "function", "arguments"))
_STREAM_FIELDS = _DECISION_FIELDS - {"choices"}
_CHOICE_FIELDS = _DECISION_FIELDS - {"delta"}
_DELTA_FIELDS = _DECISION_FIELDS - {"content", "tool_calls"}
_CALL_FIELDS = _DECISION_FIELDS - {"function"}


def decode_sse(items, *, decode_history=None):
    """SSE 事件列表（已由 codec 解析）→ 同样的对话结果。

    usage 藏在流尾事件里（如 DeepSeek 末块）：流式也不能把账丢了，逐事件拾取。
    """
    if not isinstance(items, (list, tuple)):
        return {"ok": False, "error": module_text("agent_common/llm", "invalid_stream"), "code": "llm_bad_payload"}
    if items and isinstance(items[0], dict) and "done" in items[0]:
        return _ollama(items)
    history = {}
    if any(isinstance(e, dict) and e.get("type") == "message_start" for e in items):
        try:
            items = list(messages_events(items, history))
        except (ValueError, KeyError, AttributeError, TypeError) as exc:
            return {"ok": False, "error": str(exc), "code": "llm_bad_payload"}
    content = []
    tool_parts = {}
    implicit_index = False
    finish = None
    usage = None
    for obj in items:
        if not isinstance(obj, dict):
            return {"ok": False, "error": module_text("agent_common/llm", "invalid_event"), "code": "llm_bad_payload"}
        if obj.get("error"):
            return {"ok": False, "error": str(obj["error"]), "code": "llm_error"}
        if isinstance(obj.get("usage"), dict):
            usage = obj["usage"]
        if not _STREAM_FIELDS.isdisjoint(obj):
            return dict(ok=False, error=module_text("agent_common/llm", "decision_fragment"), code="llm_bad_payload")
        if not obj.get("choices") and isinstance(obj.get("usage"), dict) and obj.get("choices", []) == []:
            continue
        choice = _choice(obj)
        if choice is None or not _CHOICE_FIELDS.isdisjoint(choice):
            return dict(ok=False, error=module_text("agent_common/llm", "choice_index"), code="llm_bad_payload")
        delta = choice.get("delta")
        if delta is None and choice.get("finish_reason"):
            delta = {}
        if finish and delta:
            return dict(ok=False, error=module_text("agent_common/llm", "past_choice"), code="llm_bad_payload")
        if not isinstance(delta, dict):
            return {"ok": False, "error": module_text("agent_common/llm", "invalid_delta"), "code": "llm_bad_payload"}
        marker = choice.get("finish_reason")
        if marker and finish and marker != finish:
            return {"ok": False, "error": module_text("agent_common/llm", "finish_conflict"), "code": "llm_bad_payload"}
        finish = finish or marker
        if not _DELTA_FIELDS.isdisjoint(delta):
            return dict(ok=False, error=module_text("agent_common/llm", "call_fragments"), code="llm_bad_payload")
        if delta.get("content") is not None:
            if not isinstance(delta["content"], str):
                return {"ok": False, "error": module_text("agent_common/llm", "invalid_content"), "code": "llm_bad_payload"}
            content.append(delta["content"])
        calls = delta.get("tool_calls")
        if calls is None:
            calls = []
        if not isinstance(calls, (list, tuple)):
            return {"ok": False, "error": module_text("agent_common/llm", "invalid_calls"), "code": "llm_bad_payload"}
        for tc in calls:
            if not isinstance(tc, dict):
                return {"ok": False, "error": module_text("agent_common/llm", "call_object"), "code": "llm_bad_payload"}
            if ("name" in tc or not _CALL_FIELDS.isdisjoint(tc) or tc.get("type") not in (None, "function")
                    or "function" not in tc and not tc.get("id")):
                return dict(ok=False, error=module_text("agent_common/llm", "function_fragment"), code="llm_bad_payload")
            idx = tc.get("index", 0)
            implicit_index |= "index" not in tc
            if (type(idx) is not int or idx < 0 or
                    (implicit_index and (len(calls) > 1 or idx != 0 or set(tool_parts) - {0}))):
                return {"ok": False, "error": module_text("agent_common/llm", "tool_index"), "code": "llm_bad_payload"}
            if tc.get("id") is not None and not isinstance(tc["id"], str):
                return {"ok": False, "error": module_text("agent_common/llm", "call_id_type"), "code": "llm_bad_payload"}
            if tc.get("id") is not None and (not tc["id"] or not tc["id"].isprintable()
                                             or any(c.isspace() for c in tc["id"])):
                return {"ok": False, "error": module_text("agent_common/llm", "invalid_call_id"), "code": "llm_bad_payload"}
            part = tool_parts.setdefault(idx, {"id": tc.get("id") or "", "name": "", "args": ""})
            fn = tc.get("function")
            if "function" not in tc:
                fn = {}
            if not isinstance(fn, dict):
                return {"ok": False, "error": module_text("agent_common/llm", "invalid_function"), "code": "llm_bad_payload"}
            if set(fn) - {"name", "arguments"} or ("function" in tc and not fn and not tc.get("id")):
                return dict(ok=False, error=module_text("agent_common/llm", "function_fields"), code="llm_bad_payload")
            if tc.get("id"):
                if part["id"] and tc["id"] != part["id"]:
                    return {"ok": False, "error": module_text("agent_common/llm", "id_conflict"), "code": "llm_bad_payload"}
                part["id"] = tc["id"]
            if fn.get("name"):
                if part["name"] and part["name"] != fn["name"]:
                    return {"ok": False, "error": module_text("agent_common/llm", "name_conflict"), "code": "llm_bad_payload"}
                part["name"] = fn["name"]
            args = fn.get("arguments")
            if "arguments" in fn:
                if not isinstance(args, str):
                    return {"ok": False, "error": module_text("agent_common/llm", "argument_type"),
                            "code": "llm_bad_payload"}
                part["args"] += args
    tool_calls = []
    local_ids = []
    provider_ids = [part["id"] for part in tool_parts.values() if part["id"]]
    if len(provider_ids) != len(set(provider_ids)):
        return {"ok": False, "error": module_text("agent_common/llm", "duplicate_id"), "code": "llm_bad_payload"}
    for index, part in sorted(tool_parts.items()):
        if not isinstance(part["name"], str) or not part["name"].strip():
            return {"ok": False, "error": module_text("agent_common/llm", "incomplete_call"), "code": "llm_bad_payload"}
        call_id = part["id"]
        if not call_id:
            local_ids.append(len(tool_calls))
            call_id = "call_%d" % index
            while call_id in provider_ids:
                call_id = "_" + call_id
        tool_calls.append({"id": call_id,
                           "type": "function",
                           "function": {"name": part["name"],
                                        "arguments": part["args"] or "{}"}})
    result = {"ok": True, "content": "".join(content), "tool_calls": tool_calls or None,
              "finish": finish, "usage": usage_norm(usage)}
    if local_ids:
        result["local_id_indices"] = local_ids
    if (decode_history and tool_calls and finish == "tool_calls"
            and any(is_thinking(block) for block in history.values())):
        for index, part in tool_parts.items():
            try:
                original = decode_history(part["args"] or "{}")
            except (TypeError, ValueError, RecursionError):
                # Keep the submission available for normal validation and correction.
                return result
            if not isinstance(original, dict):
                return result
            history[index]["input"] = original
        result["reasoning_blocks"] = [block for _, block in sorted(history.items())]
    return result

def wire(p):
    """网络报文成形：请求体、响应原文与连接事实，密钥类头一律打码，只留可回查的东西。

    纯数据，不做 I/O；留存由调用方决定（当前随会话消息一并存档，原文可在前端展开）。
    """
    headers = dict(p.get("headers") or {})
    for key in list(headers):
        low = str(key).lower()
        if "key" in low or "auth" in low or "token" in low:
            headers[key] = "***"
    url = (p.get("url") or "").partition("?")[0].partition("#")[0]
    scheme, marker, route = url.partition("://")
    authority, slash, path = route.partition("/")
    redacted = scheme + marker + authority.rsplit("@", 1)[-1] + slash + path if marker else ""
    return {"url": redacted, "method": p.get("method") or "POST",
            "headers": headers, "model": p.get("model") or "",
            "request": p.get("request") or "",
            "status": p.get("status"), "response": p.get("response") or "",
            "stream": bool(p.get("stream"))}
