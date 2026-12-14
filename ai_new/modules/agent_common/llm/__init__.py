"""Translate conversations into wire payloads and responses into conversation results.

encode maps messages, tools and connection parameters to
{url, headers, payload}. decode maps a parsed response object
to {content, tool_calls, finish, usage}. decode_sse produces
the same structure from a list of parsed SSE events.

The net module sends requests, codec parses JSON and config reads configuration.
"""
from __future__ import annotations

from .private import _client


def setup(ctx):
    ctx.api.register("llm.encode", _route_encode, "对话 → 线上载荷", module="llm")
    ctx.api.register("llm.decode_sse", _route_decode_sse, "SSE 事件列表 → 对话结果", module="llm")
    ctx.api.register("llm.chat", _route_chat, "对话闭环：HTTP 直连 → SSE 解码", module="llm")
    ctx.api.register("llm.chat_stream", _route_chat_stream, "流式对话闭环：配置→载荷→传输→SSE 解码", module="llm")
    return True


def _route_encode(ctx, payload):
    try:
        return _client.encode(
            base_url=payload.get("base_url"),
            api_key=payload.get("api_key"),
            model=payload.get("model"),
            messages=payload.get("messages") or [],
            tools=payload.get("tools"),
            tool_choice=payload.get("tool_choice"),
            stream=bool(payload.get("stream")),
            temperature=payload.get("temperature"),
        )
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
    return (getattr(ctx, "cfg", None) or {}).get("llm", {}).get("timeout")


def _encode_call(ctx, payload, stream):
    # 配置是缺省值，调用方显式给的优先；明文只在能力内部流转，不经 config.get 的脱敏面
    cfgv = dict((getattr(ctx, "cfg", None) or {}).get("llm") or {})
    for key in ("base_url", "api_key", "model"):
        if payload.get(key):
            cfgv[key] = payload.get(key)
    return ctx.api.call("llm.encode", {
        "base_url": cfgv.get("base_url"),
        "api_key": cfgv.get("api_key"),
        "model": cfgv.get("model"),
        "messages": payload.get("messages") or [],
        "tools": payload.get("tools"),
        "tool_choice": payload.get("tool_choice"),
        "temperature": payload.get("temperature"),
        "stream": stream,
    }, caller=None)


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
    return _client.wire({
        "url": enc.get("url"), "headers": enc.get("headers"),
        "request": (body or {}).get("text") or "",
        "model": (enc.get("payload") or {}).get("model"),
        "status": resp.get("status"),
        "response": resp.get("raw") or resp.get("text") or resp.get("error") or "",
        "stream": stream})


async def _route_chat(ctx, payload):
    enc = _encode_call(ctx, payload, True)
    if not enc.get("ok"):
        return enc
    body = ctx.api.call("codec.json_encode", {"value": enc.get("payload")}, caller=None)
    stream_key = (payload.get("cancel") or {}).get("id") or ""
    resp = await ctx.api.acall("net.request_stream", {
        "url": enc.get("url"), "method": "POST",
        "headers": enc.get("headers"), "body": body.get("text"),
        "timeout": _limit(ctx, payload), "stream_key": stream_key}, caller=None)
    wire = _wire(ctx, enc, resp, body, True)
    if not resp.get("ok"):
        out = _fail(ctx, resp)
        out["wire"] = wire
        return out
    out = ctx.api.call("llm.decode_sse", {"items": resp.get("items") or []}, caller=None)
    if isinstance(out, dict):
        out["wire"] = wire
    return out


async def _route_chat_stream(ctx, payload):
    enc = _encode_call(ctx, payload, True)
    if not enc.get("ok"):
        return enc
    body = ctx.api.call("codec.json_encode", {"value": enc.get("payload")}, caller=None)
    resp = await ctx.api.acall("net.request", {
        "url": enc.get("url"), "method": "POST",
        "headers": enc.get("headers"), "body": body.get("text"),
        "timeout": _limit(ctx, payload)}, caller=None)
    wire = _wire(ctx, enc, resp, body, True)
    if not resp.get("ok"):
        out = _fail(ctx, resp)
        out["wire"] = wire
        return out
    ev = ctx.api.call("codec.sse_decode", {"text": resp.get("text")}, caller=None)
    if not ev.get("ok"):
        return ev
    out = ctx.api.call("llm.decode_sse", {"items": ev.get("items")}, caller=None)
    if isinstance(out, dict):
        out["wire"] = wire
    return out


# ---- 纯函数面（给不需要路由的内部调用，仍然不含任何 I/O） ----
def encode(ctx, **kwargs):
    return _client.encode(**kwargs)


def decode(ctx, payload):
    return _client.decode(payload)


def decode_sse(ctx, items):
    return _client.decode_sse(items)
