"""Translate conversations into wire payloads and responses into conversation results.

encode maps messages, tools and connection parameters to
{url, headers, payload}. decode maps a parsed response object
to {content, tool_calls, finish, usage}. decode_sse produces
the same structure from a list of parsed SSE events.

The net module sends requests, codec parses JSON and config reads configuration.
"""
from __future__ import annotations

from hive_policy import module_text, policy

from functools import lru_cache

from .private import _client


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


def _ollama_grammar(ctx, payload):
    return dict(format=_client.ollama_grammar(payload["schema"]))


def setup(ctx):
    ctx.api.register("llm.ollama_grammar", _ollama_grammar, "Project a recorded PC grammar without generation.",
                     module="llm", internal=True)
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
        return encoded
    except (KeyError, TypeError, ValueError) as exc:
        return {"ok": False, "error": str(exc), "code": "llm_bad_payload"}
    except ctx.ApiError as exc:
        return {"ok": False, "error": exc.message, "code": exc.code}


def _route_decode_sse(ctx, payload):
    return _client.decode_sse(payload.get("items") or [])


def _limit(ctx, payload):
    """单次模型调用读超时：调用方显式给的优先，否则读配置 llm.timeout。

    没有这一层，net 会退到 60s 默认值，配置里的 llm.timeout 就是个死参数；
    上游只接不回时，会话会一直挂在 running 上。
    """
    given = payload.get("timeout")
    if given not in (None, ""):
        return given
    return (_profile(ctx, payload) or {}).get("timeout")


def _encode_call(ctx, payload, stream):
    # 配置是缺省值，调用方显式给的优先；明文只在能力内部流转，不经 config.get 的脱敏面
    cfg = _profile(ctx, payload)
    if cfg is None:
        return dict(ok=False, code="llm_bad_profile", error=module_text("agent_common/llm", "unknown_profile"))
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
    elif payload.get("local_think") is not None:
        return dict(ok=False, code="llm_bad_payload", error=module_text("agent_common/llm", "local_think"))
    return _encode_request(ctx, payload, stream, cfg, local_think=payload.get("local_think"))


def _encode_request(ctx, payload, stream, cfg, *, local_think=None):
    """Read only fields common to the two typed request contracts."""
    cfgv = dict(cfg)
    if "llm_profile" not in payload:
        for key in ("base_url", "api_key", "model"):
            if payload.get(key):
                cfgv[key] = payload[key]
    if (cfgv.get("base_url") or "").rstrip("/") == _client.DEEPSEEK and not cfgv.get("api_key"):
        cfgv["api_key"] = ctx.api.call("config.get", {"key": "llm.deepseek_api_key", "profile": payload.get("llm_profile", "default")}, caller=None).get("value")
        if not cfgv["api_key"]:
            return dict(ok=False, code="llm_not_configured", error=module_text("agent_common/llm", "missing_credential"))
    structured = payload.get("response_format")
    enc = _route_encode(ctx, {
        "base_url": cfgv.get("base_url"),
        "api_key": cfgv.get("api_key"),
        "model": cfgv.get("model"),
        "messages": payload.get("messages") or [],
        "tools": payload.get("tools"),
        "tool_choice": payload.get("tool_choice"),
        "temperature": payload.get("temperature"),
        "stream": stream,
    })
    if not enc.get("ok"):
        return enc
    local = _client.is_ollama(cfgv.get("base_url"), ctx.cfg["llm"].get("ollama_ports", ()))
    if structured and payload.get("tools"):
        return dict(ok=False, code="llm_bad_payload",
                    error=module_text("agent_common/llm", "multiple_formats"))
    if structured and cfg.get("wire_schema") is True and not local and enc["url"].endswith("/chat/completions"):
        grammar = structured["json_schema"]
        enc["payload"]["response_format"] = dict(structured, json_schema=dict(
            grammar, schema=_client.ollama_grammar(grammar["schema"])))
    if local and (structured or payload.get("tools")):
        data = enc["payload"]
        capacity = cfgv.get("context_length", ctx.cfg["llm"].get("context_length"))
        enc["url"] = enc["url"].split("/v1/")[0] + "/api/chat"
        options = dict(num_ctx=capacity)
        batch = cfgv.get("num_batch")
        if batch is not None:
            if type(batch) is not int or batch <= 0:
                return dict(ok=False, code="llm_bad_profile", error=module_text("agent_common/llm", "invalid_batch"))
            options["num_batch"] = batch
        if payload.get("output_tokens") is not None:
            options["num_predict"] = payload["output_tokens"]
        if "temperature" in data:
            options["temperature"] = data["temperature"]
        enc["payload"] = dict(model=data["model"], messages=data["messages"],
                              stream=stream, options=options)
        if payload.get("tools"):
            enc["payload"]["tools"] = data["tools"]
        else:
            enc["payload"]["format"] = _client.ollama_grammar(structured["json_schema"]["schema"])
        if cfgv.get("keep_alive") is not None:
            enc["payload"]["keep_alive"] = cfgv["keep_alive"]
        effort = data.get("reasoning_effort")
        if local_think is not None:
            effort = local_think
        if effort is not None:
            enc["payload"]["think"] = False if effort == "none" else effort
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


async def _input_size(ctx, payload):
    cfg = _profile(ctx, payload)
    if cfg is None:
        return dict(ok=False, code="llm_bad_profile", error=module_text("agent_common/llm", "unknown_profile"))
    if payload.get("local_only"):
        if error := _local_error(ctx, payload, cfg):
            return error
        vocabulary = ctx.oss_encoding() if hasattr(ctx, "oss_encoding") else None
        return _oss_size(cfg, payload, vocabulary, None, ctx.codec)
    if cfg.get("input_estimator") == "o200k_base":
        vocabulary = ctx.oss_encoding() if hasattr(ctx, "oss_encoding") else None
        if vocabulary is not None:
            definitions = ctx.codec.dumps(payload.get("tools") or [], ensure_ascii=False, separators=(",", ":"))
            estimate = _oss_size(cfg, payload, vocabulary, definitions, ctx.codec)
            estimate["method"] = module_text("agent_common/llm", "proxy_estimate")
            return estimate
        return dict(ok=True, exact=False, method=module_text("agent_common/llm", "character_estimate"))
    if cfg.get("input_tokenizer") == "o200k_base":
        definitions = ctx.api.call("codec.json_encode", {"value": payload["tools"]}, caller=None)["text"] if payload.get("tools") else ""
        vocab = ctx.oss_encoding() if hasattr(ctx, "oss_encoding") else None
        return _oss_size(cfg, payload, vocab, definitions, ctx.codec)
    if str(cfg.get("base_url") or "").rstrip("/") != _client.DEEPSEEK:
        return dict(ok=True, exact=False)
    enc = _encode_request(ctx, payload, True, cfg)
    if not enc.get("ok"):
        return enc
    return _measure(ctx, enc, payload)


async def _prepare_call(ctx, payload):
    enc = _encode_call(ctx, payload, True)
    if not enc.get("ok") or enc["url"] != _client.DEEPSEEK + "/v1/messages":
        return enc
    measured = _measure(ctx, enc, payload)
    if not measured.get("ok"):
        return measured
    limit, used = measured["capacity"], measured["input_tokens"]
    if used >= limit:
        return dict(ok=False, code="context_length_exceeded",
                    error=module_text("agent_common/llm", "context_exceeded", used=used, limit=limit))
    enc["payload"]["max_tokens"] = min(limit - used, payload.get("output_tokens") or limit - used)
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
    start = ctx.clock.monotonic()["ts"]
    tokenizer = _offline_tokenizer(cfg.get("tokenizer_path"))
    used = _estimate_input(enc["payload"], tokenizer, ctx.codec)
    return dict(ok=True, exact=False, capacity=limit, input_tokens=used,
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
    track = getattr(getattr(ctx, "runtime", None), "model_call", None)
    if track:
        track(call_id, 1)
    try:
        resp = await ctx.api.acall("net.request_stream", request, caller=None)
    finally:
        if track:
            track(call_id, -1)
    wire = _wire(ctx, enc, resp, body, True)
    if not resp.get("ok"):
        out = _fail(ctx, resp)
        if resp.get("code") == "stream_error":
            out["error"] = module_text("agent_common/llm", "stream_error", detail=out.get("error") or out["code"])
        elif payload.get("llm_profile") == "pc":
            out["error"] = (module_text("agent_common/llm", "pc_unavailable", detail=out.get("error") or out["code"]))
        out["wire"] = wire
        return out
    if resp.get("interruption"):
        content = "".join((item.get("message") or {}).get("content") or "" for item in resp["items"])
        return dict(ok=True, finish="intercepted", interruption=resp["interruption"], content=content, wire=wire)
    items = resp.get("items") or []
    if enc["url"].endswith("/api/chat") and items:
        profile = _profile(ctx, payload)
        delimiters = None
        if enc["payload"].get("tools") and profile.get("model") == enc["payload"]["model"]:
            delimiters = profile.get("tool_delimiters")
        out = _client._ollama(items, delimiters)
    else:
        out = _route_decode_sse(ctx, {"items": items})
    return _result(ctx, out, wire)


# ---- 纯函数面（给不需要路由的内部调用，仍然不含任何 I/O） ----
def encode(ctx, **kwargs):
    return _client.encode(**kwargs)


def decode(ctx, payload):
    return _client.decode(payload)


def decode_sse(ctx, items):
    return _client.decode_sse(items)
