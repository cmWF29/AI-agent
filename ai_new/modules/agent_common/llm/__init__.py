"""Translate conversations into wire payloads and responses into conversation results.

encode maps messages, tools and connection parameters to
{url, headers, payload}. decode maps a parsed response object
to {content, tool_calls, finish, usage} and optional, private reasoning_blocks. decode_sse produces
the same structure from a list of parsed SSE events.

The net module sends requests, codec parses JSON and config reads configuration.
"""
from __future__ import annotations

from hive_policy import (DEEPSEEK_ENDPOINTS, listener_slot, model_window, module_text, native_model, native_port, periodic_suffix, policy, provider_tools,
                         resident_options, resident_sampling)

from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from functools import lru_cache
from itertools import groupby

from .private import _client, _strict, _tool_grammar


_counts = ContextVar("resident_counts", default=None)


@contextmanager
def _resident_counts():
    """Keep verified counts private to preparation and submission of one decision."""
    token = _counts.set({})
    try:
        yield
    finally:
        _counts.reset(token)


def thinking_markers():
    return (module_text("agent_common/llm", "qwen_think_start"),
            module_text("agent_common/llm", "qwen_think_end"))


def _native_prefix(request):
    boundary = request.get("native_prefix_chars")
    if request.get("native_tail_state") and boundary is None:
        raise ValueError(module_text("agent_common/llm", "native_prefix"))
    if boundary is not None:
        messages = request.get("messages")
        if (type(boundary) is not int or not request.get("tools") or not messages
                or messages[0]["role"] != "system" or not 0 < boundary < len(messages[0]["content"])):
            raise ValueError(module_text("agent_common/llm", "native_prefix"))
    return boundary


def _native_tail(request):
    """Layout only. Never add, remove, reorder or replace a fitted definition."""
    tail = request.get("native_tail_tools")
    if tail is None:
        return []
    if isinstance(tail, list) and tail and all(isinstance(name, str) and name for name in tail):
        names = [tool["function"]["name"] for tool in request.get("tools") or ()]
        wanted = set(tail)
        if len(wanted) == len(tail) and [name for name in names if name in wanted] == tail:
            return tail
    raise ValueError(module_text("agent_common/llm", "native_tail"))


def native_prompt(request, markers, codec):
    """Render the same Qwen3 ChatML for budgeting and for the resident sampler."""
    def serialize(value):
        return codec.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))

    def wrap(body):
        return module_text("agent_common/llm", "qwen_call", start=markers["start"], end=markers["end"], body=body)

    def turn(role, body):
        return module_text("agent_common/llm", "qwen_message", role=role, body=body)

    messages = list(request["messages"])
    boundary = _native_prefix(request)
    late = set(_native_tail(request))
    initial_tools, loaded_tools = [], []
    for tool in request.get("tools") or ():
        (loaded_tools if tool["function"]["name"] in late else initial_tools).append(tool)
    header = []
    appendix = []
    if boundary:
        header.append(messages[0]["content"][:boundary])
    if initial_tools:
        header.append(module_text("agent_common/llm", "qwen_tools",
                                  definitions=_tool_grammar.menu(initial_tools, serialize),
                                  example=wrap(module_text("agent_common/llm", "qwen_example"))))
    if messages and messages[0]["role"] == "system":
        system = messages.pop(0)["content"]
        if request.get("native_tail_state"):
            appendix.append(system[boundary:])
        elif boundary:
            header[-1] += system[boundary:]
        else:
            header.append(system)
    parts = []
    if header:
        parts.append(turn(module_text("agent_common/llm", "qwen_system"), "\n\n".join(header)))
    for role, group in groupby(messages, key=lambda message: message["role"]):
        if role == "tool":
            receipts = [module_text("agent_common/llm", "qwen_receipt", body=item.get("content") or "")
                        for item in group]
            parts.append(turn(module_text("agent_common/llm", "qwen_receipt_role"), "\n".join(receipts)))
            continue
        for item in group:
            body = item.get("content") or ""
            if role == "assistant" and item.get("tool_calls"):
                lines = [body] if body else []
                for call in item["tool_calls"]:
                    fn = call["function"]
                    args = fn.get("arguments", {})
                    if isinstance(args, str):
                        args = codec.loads(args)
                    lines.append(wrap(serialize(dict(name=fn["name"], arguments=args))))
                body = "\n".join(lines)
                if request.get("think") and request.get("tools") and (history := item.get("reasoning_blocks")):
                    opening, closing = thinking_markers()
                    body = module_text("agent_common/llm", "qwen_thinking_history",
                                       opening=opening, closing=closing,
                                       thought=_client.qwen_thought(history).strip("\n"), body=body.lstrip("\n"))
            parts.append(turn(role, body))
    if loaded_tools:
        definitions = _tool_grammar.menu(loaded_tools, serialize)
        if initial_tools and request.get("native_tail_state"):
            loaded = module_text("agent_common/llm", "qwen_dynamic_tools", definitions=definitions)
        elif initial_tools:
            loaded = module_text("agent_common/llm", "qwen_tail_tools", definitions=definitions)
        else:
            loaded = module_text("agent_common/llm", "qwen_tools", definitions=definitions,
                                 example=wrap(module_text("agent_common/llm", "qwen_example")))
        appendix.insert(0, loaded)
    if appendix:
        parts.append(turn(module_text("agent_common/llm", "qwen_system"), "\n".join(appendix)))
    parts.append(module_text("agent_common/llm", "qwen_generate"))
    if request.get("think") is False:
        opening, closing = thinking_markers()
        parts.append(module_text("agent_common/llm", "qwen_thinking_off", opening=opening, closing=closing))
    return "".join(parts)


def native_sampling(tools, markers, think, decoder, temperature):
    """One fitted schema contract for the sender and the resident sampler."""
    preserved = []
    if think:
        preserved.extend(thinking_markers())
    sampling = {}
    if tools:
        start, end = markers["start"], markers["end"]
        preserved.extend([start, end])
        sampling.update(grammar=_tool_grammar.compile_grammar(tools, start, end),
                        grammar_lazy=True, grammar_triggers=[dict(
                            type=decoder.grammar_trigger_type, value=start)])
    return dict(sampling, preserved_tokens=preserved, **resident_sampling(decoder, tools, think, temperature))


def verified_native(requested, observed, token=None):
    """A JSON-shaped reply alone cannot demonstrate constrained decoding."""
    if "grammar" not in requested:
        return True
    if not isinstance(observed, dict) or not isinstance(observed.get("grammar_triggers"), list):
        return False
    triggers = observed["grammar_triggers"]
    if len(triggers) != 1 or not isinstance(triggers[0], dict):
        return False
    trigger = triggers[0]
    preserved = observed.get("preserved_tokens")
    expected = requested["grammar_triggers"][0]
    # llama.cpp resolves a word trigger to a token trigger before sampling.
    return (requested.get("grammar_lazy") is True and observed.get("grammar_lazy") is True
            and observed.get("grammar") == requested["grammar"]
            and expected["type"] == policy.pc.decoder.grammar_trigger_type
            and type(trigger.get("type")) is int and trigger["type"] == policy.pc.decoder.resolved_trigger_type
            and trigger.get("value") == expected["value"] and type(trigger.get("token")) is int
            and isinstance(preserved, list) and all(type(t) is int and t >= 0 for t in preserved)
            and len(set(preserved)) == len(set(requested["preserved_tokens"]))
            and trigger["token"] in preserved and (token is None or type(token) is int and trigger["token"] == token))


def _profile(ctx, payload):
    cfg = (getattr(ctx, "cfg", None) or {}).get("llm") or {}
    name = payload.get("llm_profile", "default")
    if name == "default":
        return cfg
    if isinstance(name, str):
        return cfg.get("profiles", {}).get(name)
    return None


def _local_error(ctx, payload, cfg):
    """Check the independent selection boundary before lookup, sizing or dispatch."""
    model = cfg.get("model")
    if (payload.get("llm_profile") != "pc" or ctx.cfg.get("pc_route") not in ("local", "relay")
            or not _client.is_ollama(cfg.get("base_url"), ctx.cfg["llm"].get("ollama_ports", ()))
            or not isinstance(model, str) or not model.strip() or model.lower().endswith((":cloud", "-cloud"))
            or cfg.get("api_key") or type(cfg.get("context_length")) is not int or cfg["context_length"] <= 0):
        return dict(ok=False, code="llm_bad_profile",
                    error=module_text("agent_common/llm", "local_profile"))
    messages = payload.get("messages")
    if (not isinstance(messages, list)
            or any(not isinstance(m, dict) or set(m) != {"role", "content"}
                   or not isinstance(m["content"], str) for m in messages)
            or [m["role"] for m in messages] not in (["user"], ["system", "user"])
            or any(payload.get(k) is not None for k in ("base_url", "api_key", "model", "tools", "tool_choice"))):
        return dict(ok=False, code="llm_bad_payload",
                    error=module_text("agent_common/llm", "local_messages"))
    return None


def setup(ctx):
    ctx.resident_counts = _resident_counts
    ctx.api.register("llm.input_size", _input_size, "Measure a prompt including tool schemas without generation.", module="llm", internal=True)
    ctx.api.register("llm.chat", _route_chat, "对话闭环：HTTP 直连 → SSE 解码", module="llm")
    return True


def _route_encode(ctx, payload):
    try:
        config = (getattr(ctx, "cfg", None) or {}).get("llm") or {}
        efforts = config.get("ollama_reasoning_effort") or {}
        encoded = _client.encode(
            base_url=payload.get("base_url"),
            api_key=payload.get("api_key"),
            model=payload.get("model"),
            messages=payload.get("messages") or [],
            tools=payload.get("tools"),
            tool_choice=payload.get("tool_choice"),
            stream=bool(payload.get("stream")),
            temperature=payload.get("temperature"),
            ollama_reasoning_effort=efforts.get(payload.get("model")),
            ollama_ports=config.get("ollama_ports", ()),
        )
        if encoded.get("ok") and encoded["url"] == _client.DEEPSEEK + "/chat/completions":
            def decode(value):
                return ctx.api.call("codec.json_decode", {"text": value}, caller=None).get("value")

            encoded["url"] = _client.DEEPSEEK + "/v1/messages"
            encoded["headers"]["anthropic-version"] = "2023-06-01"
            if config.get("deepseek_thinking") != "disabled":
                _client.retain_reasoning(encoded["payload"], payload["messages"])
            encoded["payload"] = _client.messages_payload(
                encoded["payload"], decode, config.get("deepseek_thinking"))
        elif encoded.get("ok") and not _client.is_ollama(payload["base_url"], config.get("ollama_ports", ())):
            for message in encoded["payload"]["messages"]:
                if not message.get("tool_calls"):
                    continue
                calls = []
                for call in message["tool_calls"]:
                    fn = call["function"]
                    args = fn.get("arguments", {})
                    if isinstance(args, dict):
                        args = ctx.codec.dumps(args, ensure_ascii=False, separators=(",", ":"))
                    calls.append(dict(call, function=dict(fn, arguments=args)))
                message["tool_calls"] = calls
            if encoded["url"] == _strict.URL:
                encoded["omissions"] = _strict.prepare(
                    encoded["payload"], payload["messages"], config.get("deepseek_thinking"), ctx.codec)
        return encoded
    except (KeyError, TypeError, ValueError) as exc:
        return {"ok": False, "error": str(exc), "code": "llm_bad_payload"}
    except ctx.ApiError as exc:
        return {"ok": False, "error": exc.message, "code": exc.code}


def _route_decode_sse(ctx, payload):
    decode = ctx.codec.loads if payload.get("retain_messages") else None
    return _client.decode_sse(payload.get("items") or [], decode_history=decode)


def _limit(ctx, payload):
    """单次模型调用读超时：调用方显式给的优先，否则读配置 llm.timeout。

    没有这一层，net 会退到 60s 默认值，配置里的 llm.timeout 就是个死参数；
    上游只接不回时，会话会一直挂在 running 上。
    """
    given = payload.get("timeout")
    if given not in (None, ""):
        return given
    return (_profile(ctx, payload) or {}).get("timeout")


def _contract_error(payload):
    if (payload.get("local_think") is not None
            and (not payload.get("local_only") or type(payload["local_think"]) is not bool)):
        return dict(ok=False, code="llm_bad_payload", error=module_text("agent_common/llm", "local_think"))
    if payload.get("tools") and payload.get("response_format") is not None:
        return dict(ok=False, code="llm_bad_payload",
                    error=module_text("agent_common/llm", "multiple_formats"))


def _managed_decoder(ctx, cfg):
    return (cfg.get("model") and cfg["model"] == native_model(ctx.cfg)
            and _client.is_ollama(cfg.get("base_url"), ctx.cfg["llm"].get("ollama_ports", ())))


def _encode_call(ctx, payload, stream):
    # 配置是缺省值，调用方显式给的优先；明文只在能力内部流转，不经 config.get 的脱敏面
    cfg = _profile(ctx, payload)
    if cfg is None:
        return dict(ok=False, code="llm_bad_profile", error=module_text("agent_common/llm", "unknown_profile"))
    if error := _contract_error(payload):
        return error
    if payload.get("local_only"):
        if error := _local_error(ctx, payload, cfg):
            return error
        if payload.get("replay_request") is not None:
            return dict(ok=False, code="llm_bad_payload", error=module_text("agent_common/llm", "local_replay"))
        response = payload.get("response_format") or {}
        grammar = response.get("json_schema")
        if (response.get("type") != "json_schema" or not isinstance(grammar, dict)
                or not isinstance(grammar.get("schema"), dict) or not grammar["schema"]):
            return dict(ok=False, code="llm_bad_payload", error=module_text("agent_common/llm", "local_grammar"))
    return _encode_request(ctx, payload, stream, cfg, local_think=payload.get("local_think"))


def _encode_request(ctx, payload, stream, cfg, *, local_think=None):
    """Read only fields common to the two typed request contracts."""
    cfgv = dict(cfg)
    if "llm_profile" not in payload:
        for key in ("base_url", "api_key", "model"):
            if payload.get(key):
                cfgv[key] = payload[key]
    if (cfgv.get("base_url") or "").rstrip("/") in DEEPSEEK_ENDPOINTS and not cfgv.get("api_key"):
        cfgv["api_key"] = ctx.api.call("config.get", {"key": "llm.deepseek_api_key", "profile": payload.get("llm_profile", "default")}, caller=None).get("value")
        if not cfgv["api_key"]:
            return dict(ok=False, code="llm_not_configured", error=module_text("agent_common/llm", "missing_credential"))
    structured = payload.get("response_format")
    managed = _managed_decoder(ctx, cfgv)
    tools = payload.get("tools")
    enc = _route_encode(ctx, {
        "base_url": cfgv.get("base_url"),
        "api_key": cfgv.get("api_key"),
        "model": cfgv.get("model"),
        "messages": payload.get("messages") or [],
        "tools": tools if managed else provider_tools(tools, ctx.codec),
        "tool_choice": payload.get("tool_choice"),
        "temperature": payload.get("temperature"),
        "stream": stream,
    })
    if not enc.get("ok"):
        return enc
    local = _client.is_ollama(cfgv.get("base_url"), ctx.cfg["llm"].get("ollama_ports", ()))
    if structured and cfg.get("wire_schema") is True and not local and enc["url"].endswith("/chat/completions"):
        grammar = structured["json_schema"]
        enc["payload"]["response_format"] = dict(structured, json_schema=dict(
            grammar, schema=_client.ollama_grammar(grammar["schema"])))
    if local and (structured or payload.get("tools") or managed):
        data = enc["payload"]
        capacity = cfgv.get("context_length", ctx.cfg["llm"].get("context_length"))
        enc["url"] = enc["url"].split("/v1/")[0] + "/api/chat"
        if managed and (port := native_port(ctx.cfg, cfgv["model"])) is not None:
            host, _, _ = enc["url"].rpartition(":")
            enc["url"] = f"{host}:{port}/api/chat"
        options = dict(num_ctx=capacity)
        batch = cfgv.get("num_batch")
        if batch is not None:
            if type(batch) is not int or batch <= 0:
                return dict(ok=False, code="llm_bad_profile", error=module_text("agent_common/llm", "invalid_batch"))
            options["num_batch"] = batch
        if managed:
            physical = resident_options(ctx.cfg["llm"]["profiles"]["pc"])
            if (type(capacity) is not int or not 0 < capacity <= physical["num_ctx"]
                    or batch != physical["num_batch"]):
                return dict(ok=False, code="llm_bad_profile", error=module_text("agent_common/llm", "native_mismatch"))
            options = physical
        if payload.get("output_tokens") is not None:
            options["num_predict"] = payload["output_tokens"]
        if "temperature" in data:
            options["temperature"] = data["temperature"]
        enc["payload"] = dict(model=data["model"], messages=data["messages"],
                              stream=stream, options=options)
        if payload.get("tools"):
            enc["payload"]["tools"] = data["tools"]
        elif structured:
            enc["payload"]["format"] = _client.ollama_grammar(structured["json_schema"]["schema"])
        if not managed and cfgv.get("keep_alive") is not None:
            enc["payload"]["keep_alive"] = cfgv["keep_alive"]
        effort = data.get("reasoning_effort")
        if local_think is not None:
            effort = local_think
        if effort is not None:
            enc["payload"]["think"] = False if effort == "none" else effort
        if managed:
            try:
                if enc["payload"].get("think"):
                    _client.retain_reasoning(enc["payload"], payload["messages"])
                if boundary := _native_prefix(payload):
                    enc["payload"]["native_prefix_chars"] = boundary
                    if payload.get("native_tail_state"):
                        enc["payload"]["native_tail_state"] = True
                if tail := _native_tail(payload):
                    enc["payload"]["native_tail_tools"] = tail
                enc["payload"]["native"] = native_sampling(
                    data.get("tools"), cfgv.get("tool_delimiters") or {}, enc["payload"].get("think"),
                    policy.pc.decoder, options.get("temperature"))
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                return dict(ok=False, code="llm_bad_payload",
                            error=module_text("agent_common/llm", "native_schema", detail=str(exc)))
    if enc.get("ok") and payload.get("output_tokens") is not None and not enc["url"].endswith("/api/chat"):
        enc["payload"]["max_tokens"] = payload["output_tokens"]
    return enc


def _oss_size(cfg, payload, vocabulary, definitions, codec):
    def count(text):
        if vocabulary is None:
            return len(text.encode("utf-8"))
        return len(vocabulary.encode_ordinary(text))

    messages = payload.get("messages") or []
    # Reserve framing for roles and channels. Grammar belongs to the sampler.
    used = policy.context.oss_frame + sum(policy.context.oss_message + count(m.get("content") or "") for m in messages)
    for message in messages:
        fields = {k: message[k] for k in ("tool_calls", "tool_call_id", "tool_name") if k in message}
        if fields:
            used += count(codec.dumps(fields, ensure_ascii=False, separators=(",", ":")))
    if definitions:
        used += count(definitions)
    return dict(ok=True, exact=False, capacity=cfg["context_length"], input_tokens=used,
                method="o200k_base+framing" if vocabulary is not None else "utf8-bound+framing")


async def _local_count(ctx, port, prompt):
    """Use the resident vocabulary without opening an inference stream."""
    request = dict(url=f"http://127.0.0.1:{port}/tokenize", method="POST",
                   headers={"Content-Type": "application/json"}, timeout=policy.pc.resident.probe_timeout,
                   body=ctx.codec.dumps(dict(content=prompt, add_special=True, parse_special=True), ensure_ascii=False))
    reply = await ctx.api.acall("net.request", request, caller=None)
    if not reply.get("ok") or reply.get("status") != 200:
        return None
    try:
        body = ctx.codec.loads(reply.get("text"))
    except (TypeError, ValueError):
        return None
    tokens = body.get("tokens") if isinstance(body, dict) else None
    if isinstance(tokens, list) and tokens and all(type(t) is int and t >= 0 for t in tokens):
        return len(tokens)


async def _input_size(ctx, payload):
    return await _measure_input(ctx, payload, verify_local_count=payload.get("verify_local_count"))


async def _measure_input(ctx, payload, *, verify_local_count=None):
    """Share typed prompt fields while keeping the verification key local to sizing."""
    cfg = _profile(ctx, payload)
    if cfg is None:
        return dict(ok=False, code="llm_bad_profile", error=module_text("agent_common/llm", "unknown_profile"))
    if error := _contract_error(payload):
        return error
    if payload.get("local_only") and (error := _local_error(ctx, payload, cfg)):
        return error
    if _managed_decoder(ctx, cfg):
        think = payload.get("local_think")
        if think is None:
            think = ctx.cfg["llm"].get("ollama_reasoning_effort", {}).get(cfg["model"])
            if think == "none":
                think = False
        try:
            prompt = native_prompt(dict(payload, think=think), cfg["tool_delimiters"], ctx.codec)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            return dict(ok=False, code="llm_bad_payload",
                        error=module_text("agent_common/llm", "native_schema", detail=str(exc)))
        vocabulary = ctx.oss_encoding() if hasattr(ctx, "oss_encoding") else None
        size = dict(ok=True, exact=False, capacity=cfg["context_length"],
                    input_tokens=len(vocabulary.encode_ordinary(prompt)) if vocabulary else len(prompt.encode()),
                    method=module_text("agent_common/llm", "proxy_estimate") if vocabulary else "utf8-bound")
        port = ctx.cfg["llm"].get("decoder_port")
        if (ctx.cfg.get("pc_route") == "local" and type(port) is int and not cfg.get("api_key")
                and cfg["base_url"] == ctx.cfg["llm"]["profiles"]["pc"]["base_url"]
                and not cfg["model"].lower().endswith((":cloud", "-cloud"))
                and not any(payload.get(k) for k in ("base_url", "model", "api_key"))):
            identity = ctx.codec.dumps([port, cfg["model"], cfg["context_length"], prompt], ensure_ascii=False)
            key = size["local_count_key"] = ctx.codec.digest(identity)["hex"]
            if verify_local_count is not None and verify_local_count != key:
                return size
            counts = _counts.get() if payload.get("tools") else None
            count = counts.get(key) if counts is not None else None
            if count is None and verify_local_count == key:
                count = await _local_count(ctx, port, prompt)
                if counts is not None and count:
                    counts[key] = count
            if count:
                size.update(input_tokens=count, exact=True, method="llama.cpp/tokenize")
        return size
    if payload.get("local_only"):
        vocabulary = ctx.oss_encoding() if hasattr(ctx, "oss_encoding") else None
        return _oss_size(cfg, payload, vocabulary, None, ctx.codec)
    if str(cfg.get("base_url") or "").rstrip("/") in DEEPSEEK_ENDPOINTS:
        enc = _encode_request(ctx, payload, True, cfg)
        if not enc.get("ok"):
            return enc
        return _measure(ctx, enc, payload)
    if cfg.get("input_estimator") == "o200k_base":
        vocabulary = ctx.oss_encoding() if hasattr(ctx, "oss_encoding") else None
        if vocabulary is not None:
            tools = provider_tools(payload.get("tools"), ctx.codec)
            definitions = ctx.codec.dumps(tools or [], ensure_ascii=False, separators=(",", ":"))
            estimate = _oss_size(cfg, payload, vocabulary, definitions, ctx.codec)
            estimate["method"] = module_text("agent_common/llm", "proxy_estimate")
            return estimate
        return dict(ok=True, exact=False, method=module_text("agent_common/llm", "character_estimate"))
    if cfg.get("input_tokenizer") == "o200k_base":
        tools = provider_tools(payload.get("tools"), ctx.codec)
        definitions = ctx.api.call("codec.json_encode", {"value": tools}, caller=None)["text"] if tools else ""
        vocab = ctx.oss_encoding() if hasattr(ctx, "oss_encoding") else None
        return _oss_size(cfg, payload, vocab, definitions, ctx.codec)
    return dict(ok=True, exact=False)


async def _prepare_call(ctx, payload):
    enc = _encode_call(ctx, payload, True)
    if not enc.get("ok"):
        return enc
    wire = enc["payload"]
    if "native" in wire and _profile(ctx, payload)["context_length"] < wire["options"]["num_ctx"]:
        # A smaller logical budget shares the resident's physical slot.
        measured = await _measure_input(ctx, payload)
        if (key := measured.get("local_count_key")) and (
                measured["input_tokens"] + (payload.get("output_tokens") or 1) > measured["capacity"]):
            measured = await _measure_input(ctx, payload, verify_local_count=key)
    elif enc["url"] in (_client.DEEPSEEK + "/v1/messages", _strict.URL):
        measured = _measure(ctx, enc, payload)
    else:
        return enc
    if not measured.get("ok"):
        return measured
    limit, used = measured["capacity"], measured["input_tokens"]
    if used >= limit:
        basis = (module_text("agent_common/llm", "context_exact") if measured["exact"]
                 else module_text("agent_common/llm", "context_estimated"))
        return dict(ok=False, code="context_length_exceeded",
                    error=module_text("agent_common/llm", "context_exceeded", basis=basis, used=used, limit=limit))
    available = min(limit - used, payload.get("output_tokens") or limit - used)
    if "max_output_tokens" in measured:
        available = min(available, measured["max_output_tokens"])
    if "native" in wire:
        wire["options"]["num_predict"] = available
        return enc
    wire["max_tokens"] = available
    enc["budget"] = dict(capacity=limit, input_tokens=used, count_ms=measured["count_ms"],
                         method=measured["method"], exact=False)
    return enc


@lru_cache(maxsize=policy.context.tokenizer_cache)
def _offline_tokenizer(path):
    if not path:
        return None
    try:
        from tokenizers import Tokenizer
        tokenizer = Tokenizer.from_file(path)
        tokenizer.no_truncation()
        tokenizer.no_padding()
        return tokenizer
    except Exception:
        # The native tokenizer also raises plain Exception on an invalid local vocabulary.
        return None


def _estimate_input(data, tokenizer, codec):
    def count(text):
        if tokenizer is not None:
            return len(tokenizer.encode(text, add_special_tokens=False).ids)
        ascii_len = len(text.encode("ascii", errors="ignore"))
        width = policy.context.ascii_per_token
        return (ascii_len + width - 1) // width + len(text) - ascii_len

    def serialized(value):
        return codec.dumps(value, ensure_ascii=False)

    messages = data.get("messages") or []
    used = sum(count(serialized(message)) for message in messages)
    if data.get("system"):
        used += count(serialized(data["system"]))
    definitions = {key: data[key] for key in ("tools", "tool_choice", "response_format") if data.get(key)}
    # The provider serializes tool definitions with its own chat template.
    if definitions:
        size = count(serialized(definitions))
        used += size + (size * policy.context.schema_padding_percent + 99) // 100
    return used + policy.context.remote_frame + policy.context.remote_message * len(messages)


def _measure(ctx, enc, payload):
    cfg = _profile(ctx, payload)
    limit = cfg.get("context_length", policy.defaults.llm.context_length)
    if type(limit) is not int or limit < 1:
        return dict(ok=False, code="bad_context_length", error=module_text("agent_common/llm", "invalid_context"))
    window = model_window(dict(base_url=_client.DEEPSEEK, model=enc["payload"]["model"]), policy)
    output = {}
    if window:
        limit = min(limit, window["context_length"])
        output["max_output_tokens"] = window["max_output_tokens"]
    start = ctx.clock.monotonic()["ts"]
    tokenizer = _offline_tokenizer(cfg.get("tokenizer_path"))
    used = _estimate_input(enc["payload"], tokenizer, ctx.codec)
    return dict(ok=True, exact=False, capacity=limit, input_tokens=used, **output,
                method="local_tokenizer" if tokenizer is not None else "local_estimate",
                count_ms=round(1000 * (ctx.clock.monotonic()["ts"] - start), 2))


def _fail(ctx, resp):
    """传输失败：优先透传上游错误体里的 error.code，否则回落到 net 归类码。"""
    code = resp.get("code") or "net_error"
    detail = resp.get("error")
    if detail:
        dec = ctx.api.call("codec.json_decode", {"text": detail}, caller=None)
        if dec.get("ok"):
            obj = dec.get("value")
            inner = obj.get("error") if isinstance(obj, dict) else None
            if isinstance(inner, dict) and inner.get("code"):
                code = inner["code"]
    return {"ok": False, "error": detail, "code": code}


def _wire(ctx, enc, resp, body, stream):
    """上游网络报文：url/头/请求体/状态/响应原文；模型名从载荷里取，别处不再猜。"""
    wire = _client.wire({
        "url": enc.get("url"), "headers": enc.get("headers"),
        "request": (body or {}).get("text") or "",
        "model": (enc.get("payload") or {}).get("model"),
        "status": resp.get("status"),
        "response": resp.get("raw") or resp.get("text") or resp.get("error") or "",
        "stream": stream})
    if "timing_ms" in resp:
        wire["timing_ms"] = resp["timing_ms"]
    if enc["url"].endswith("/api/chat"):
        inference = {}
        level = enc["payload"].get("think")
        if level is not None:
            inference["think"] = level
        last = (resp.get("items") or [None])[-1]
        if isinstance(last, dict) and last.get("done") is True:
            for field, key in (("load_duration", "load_ms"), ("prompt_eval_duration", "prompt_ms"),
                               ("eval_duration", "generation_ms")):
                ns = last.get(field)
                if type(ns) is int and ns >= 0:
                    inference[key] = round(ns / 1_000_000, 3)
            count = last.get("eval_count")
            if type(count) is int and count >= 0:
                inference["generated_tokens"] = count
                if inference.get("generation_ms"):
                    inference["tokens_per_second"] = round(count * 1000 / inference["generation_ms"], 2)
        if inference:
            wire["inference"] = inference
    if "budget" in enc:
        wire["budget"] = enc["budget"]
    return wire


def _parser_digest(codec, items):
    """Identify the rejected Ollama submission without exposing partial calls to dispatch."""
    content, functions, raw_error = [], [], None
    for event in items:
        if event.get("error"):
            raw_error = event["error"]
            break
        message = event["message"]
        content.append(message["content"])
        functions.extend(call.get("function", call) for call in message.get("tool_calls") or [])
    evidence = ("".join(content), functions, raw_error)
    return codec.digest(codec.dumps(evidence, sort_keys=True))["hex"]


def _result(ctx, out, wire):
    if isinstance(out, dict):
        budget = wire.get("budget")
        if budget and out.get("ok"):
            usage = out.get("usage") or {}
            if (not usage.get("prompt_tokens") or usage.get("total_tokens") is None
                    or usage["total_tokens"] > budget["capacity"]):
                return dict(ok=False, code="context_usage_invalid", wire=wire, usage=usage,
                            error=module_text("agent_common/llm", "usage_missing"))
        if out.get("tool_calls") and out.get("finish") not in ("tool_calls", "stop", "length"):
            return dict(ok=False, code="incomplete_reply", wire=wire, usage=out.get("usage"),
                        error=module_text("agent_common/llm", "unfinished_tool"))
        indices = out.pop("local_id_indices", [])
        if indices:
            # Some Chat Completions providers return only stream indices. Scope each
            # generated ID to this response and keep the provider's raw text intact.
            token = ctx.api.call("codec.nonce", {}, caller=None).get("token")
            if not token:
                return dict(ok=False, code="llm_bad_payload", wire=wire,
                            error=module_text("agent_common/llm", "missing_id"))
            ids = {}
            used = {call["id"] for call in out["tool_calls"]}
            for position in indices:
                key = f"local_{token}_{position}"
                if key in used:
                    return dict(ok=False, code="llm_bad_payload", wire=wire,
                                error=module_text("agent_common/llm", "id_collision"))
                out["tool_calls"][position]["id"] = key
                ids[str(position)] = key
            wire["local_tool_call_ids"] = ids
        out["wire"] = wire
    return out


class _NativeStream:
    """Observe contiguous token IDs within reasoning or a single native call."""

    def __init__(self, codec, markers):
        self.codec = codec
        self.markers = markers
        self.native_batch = False
        self.in_call = False
        self.tokens = []
        self.generated = 0
        self.start = 0
        self.minimum = policy.context.repeated_generation_tokens
        self.copies = policy.context.repetition_count
        self.next_check = self.minimum
        self.interrupted = False
        self.complete_ids = True

    def digest(self):
        return self.codec.digest(self.codec.dumps(self.tokens, separators=(",", ":")))["hex"]

    def __call__(self, event):
        decoder = event.get("decoder_event")
        tokens = decoder.get("tokens") if isinstance(decoder, dict) else None
        valid = (isinstance(tokens, list) and bool(tokens)
                 and all(type(token) is int and token >= 0 for token in tokens))
        if valid:
            # llama.cpp may combine an incomplete UTF-8 sequence into one
            # packet and report only its last ID. Distinguish both bytes and
            # width in that case: equal trailing IDs alone prove nothing.
            predicted = decoder.get("tokens_predicted")
            emitted = self.generated + len(tokens)
            if type(predicted) is int and predicted > emitted:
                self.tokens.append((tokens, predicted - self.generated, decoder.get("content")))
                self.generated = predicted
            else:
                self.tokens.extend(tokens)
                self.generated = emitted
        elif not (isinstance(decoder, dict) and decoder.get("stop") and not decoder.get("content")):
            self.complete_ids = False
        message = event.get("message")
        # The adapter emits a verified opening token once per batch. It buffers
        # call JSON until stop, so subsequent boundaries are in the decoder stream.
        piece = decoder.get("content") if valid else None
        if valid and tokens == [event.get("tool_start_token")] and piece == self.markers.get("start"):
            self.native_batch = True
        boundary = self.native_batch and piece in (self.markers.get("start"), self.markers.get("end"))
        if boundary:
            self.in_call = piece == self.markers["start"]
        if (not valid or event.get("done") is not False or event.get("error")
                or decoder.get("stop") or decoder.get("error") or "tool_start_token" in event or boundary
                or not isinstance(message, dict) or message.get("content") or message.get("tool_calls")
                or not (self.in_call or isinstance(message.get("thinking"), str))):
            self.start = len(self.tokens)
            self.next_check = self.generated + self.minimum
            return None
        if self.generated < self.next_check:
            return None
        self.next_check = self.generated + max(1, self.minimum // self.copies)
        repeated = periodic_suffix(self.tokens[self.start:], self.copies)
        if repeated:
            period, copies = repeated
            period = sum(t[1] if isinstance(t, tuple) else 1 for t in self.tokens[-period:])
            if period * copies >= self.minimum:
                self.interrupted = True
                kind = "tool_repetition" if self.in_call else "reasoning_repetition"
                event = dict(kind=kind, period_tokens=period, copies=copies,
                             generated_tokens=self.generated)
                if self.complete_ids:
                    event["digest"] = self.digest()
                return event


class _AdmissionCancelled(Exception):
    """The caller withdrew a queued request before transmission."""


async def _route_chat(ctx, payload):
    enc = await _prepare_call(ctx, payload)
    if payload.get("replay_request") is not None and (
            payload.get("llm_profile") != "pc" or not enc.get("url", "").endswith("/api/chat")
            or enc.get("payload") != payload["replay_request"]):
        raise ctx.ApiError(module_text("agent_common/llm", "settings_changed"),
                           code="incompatible_replay", status=409)
    if not enc.get("ok"):
        return enc
    body = ctx.api.call("codec.json_encode", {"value": enc.get("payload")}, caller=None)
    call_id = (payload.get("cancel") or {}).get("id") or ""
    request = {
        "url": enc.get("url"), "method": "POST",
        "headers": enc.get("headers"), "body": body.get("text"),
        "timeout": _limit(ctx, payload)}
    if callable(payload.get("stop_when")) and enc["url"].endswith("/api/chat"):
        request["stop_when"] = payload["stop_when"]
    guard = None
    data = enc["payload"]
    if (data.get("native") and not payload.get("local_only")
            and "format" not in data and enc["url"].endswith("/api/chat")):
        markers = _profile(ctx, payload).get("tool_delimiters") or {}
        request["stop_event"] = guard = _NativeStream(ctx.codec, markers)
    runtime = getattr(ctx, "runtime", None)
    track = getattr(runtime, "model_call", None)

    def check():
        if runtime and runtime.cancelled(call_id, payload["cancel"].get("since")):
            raise _AdmissionCancelled

    queued = None
    admission = nullcontext()
    if data.get("native"):
        queued = ctx.clock.monotonic()["ts"]
        endpoint = request["url"].replace("localhost", "127.0.0.1")
        admission = listener_slot(endpoint, policy.pc.resident.parallel, check=check if call_id else None)
    try:
        async with admission:
            if queued is not None:
                delay = round(1000 * (ctx.clock.monotonic()["ts"] - queued), 3)
            if track:
                track(call_id, 1)
            try:
                resp = await ctx.api.acall("net.request_stream", request, caller=None)
            finally:
                if track:
                    track(call_id, -1)
    except _AdmissionCancelled:
        return dict(ok=False, code="cancelled", error=module_text("agent_common/llm", "queue_cancelled"))
    wire = _wire(ctx, enc, resp, body, True)
    if queued is not None:
        wire["timing_ms"] = dict(wire.get("timing_ms") or {}, queue_ms=delay)
    if not resp.get("ok"):
        out = _fail(ctx, resp)
        if resp.get("code") == "stream_error":
            out["error"] = module_text("agent_common/llm", "stream_error", detail=out.get("error") or out["code"])
        elif payload.get("llm_profile") == "pc":
            out["error"] = (module_text("agent_common/llm", "pc_unavailable", detail=out.get("error") or out["code"]))
        out["wire"] = wire
        return out
    if resp.get("interruption"):
        if guard and guard.interrupted:
            count = guard.generated
            wire.setdefault("inference", {})["generated_tokens"] = count
            return dict(ok=True, finish="intercepted", interruption=resp["interruption"],
                        usage=dict(completion_tokens=count), content="", wire=wire)
        content = "".join((item.get("message") or {}).get("content") or "" for item in resp["items"])
        return dict(ok=True, finish="intercepted", interruption=resp["interruption"], content=content, wire=wire)
    items = resp.get("items") or []
    if enc["url"].endswith("/api/chat") and items:
        profile = _profile(ctx, payload)
        delimiters = None
        if enc["payload"].get("tools") and profile.get("model") == enc["payload"]["model"]:
            delimiters = profile.get("tool_delimiters")
        out = _client._ollama(items, delimiters)
        native = enc["payload"].get("native")
        if out.get("ok") and native and "grammar" in native:
            last = items[-1].get("decoder_event")
            triggers = [item["tool_start_token"] for item in items if "tool_start_token" in item]
            if (not isinstance(last, dict) or last.get("stop") is not True
                    or len(triggers) > 1 or (triggers and type(triggers[0]) is not int)
                    or bool(out.get("tool_calls")) and not triggers
                    or not verified_native(native, last.get("generation_settings"), triggers[0] if triggers else None)):
                return dict(ok=False, wire=wire, code="unverified_sampler", usage=out.get("usage"),
                            error=module_text("agent_common/llm", "native_incomplete"))
            decoder = items[0].get("decoder_request")
            if (not isinstance(decoder, dict)
                    or decoder.get("prompt") != native_prompt(enc["payload"], profile["tool_delimiters"], ctx.codec)):
                return dict(ok=False, wire=wire, code="native_prompt_mismatch", usage=out.get("usage"),
                            error=module_text("agent_common/llm", "native_prompt_mismatch"))
            if data.get("think") and out.get("tool_calls") and out.get("finish") == "stop":
                parts = [item["message"]["thinking"] for item in items if "thinking" in item["message"]]
                if not all(isinstance(piece, str) for piece in parts):
                    return dict(ok=False, wire=wire, code="llm_bad_payload", usage=out.get("usage"),
                                error=module_text("agent_common/llm", "invalid_thinking"))
                if thought := "".join(parts):
                    out["reasoning_blocks"] = [dict(type="thinking", thinking=thought)]
        if out.get("code") == "ollama_tool_parse":
            out["parser_digest"] = _parser_digest(ctx.codec, items)
        if guard and guard.tokens and guard.complete_ids and out.get("finish") == "length" and not out.get("content"):
            out["generation_digest"] = guard.digest()
    else:
        keep = (enc["url"] == _client.DEEPSEEK + "/v1/messages" and bool(data.get("tools"))
                and data.get("thinking", {}).get("type") != "disabled")
        out = _route_decode_sse(ctx, {"items": items, "retain_messages": keep})
        if enc["url"] == _strict.URL and data.get("tools"):
            _strict.unpack(out, enc["omissions"], items, data.get("thinking", {}).get("type") != "disabled", ctx.codec)
    return _result(ctx, out, wire)


# ---- 纯函数面（给不需要路由的内部调用，仍然不含任何 I/O） ----
def encode(ctx, **kwargs):
    return _client.encode(**kwargs)


def decode(ctx, payload):
    return _client.decode(payload)


def decode_sse(ctx, items):
    return _client.decode_sse(items)
