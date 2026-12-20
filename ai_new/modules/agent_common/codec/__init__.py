"""Parse JSON and SSE frames without network or file access.

Codec centralizes serialization across conversation and storage modules. Components needing JSON
call codec so each module can avoid importing json and maintaining its own format knowledge.
"""
from __future__ import annotations

from .private import _codec


def setup(ctx):
    ctx.codec = _codec
    ctx.api.register("codec.json_encode", lambda c, p: _codec.json_encode(p.get("value")),
                     "对象 → JSON 文本", module="codec")
    ctx.api.register("codec.json_decode", lambda c, p: _codec.json_decode(p.get("text")),
                     "JSON 文本 → 对象", module="codec")
    ctx.api.register("codec.digest", lambda c, p: _codec.digest(p.get("text"), p.get("algorithm") or "sha256"),
                     "内容摘要", module="codec")
    ctx.api.register("codec.nonce", lambda c, p: _codec.nonce(p.get("length")),
                     "安全随机令牌", module="codec")
    ctx.api.register("codec.hex_from_base64", lambda c, p: _codec.hex_from_base64(p.get("text")),
                     "base64 → hex", module="codec")
    ctx.api.register("codec.decode_hex", lambda c, p: _codec.decode_hex(
        p.get("hex"), p.get("max_bytes"), p.get("size")),
        "hex → utf8 文本，非 utf8 退 base64", module="codec")
    return True


def json_encode(ctx, value):
    return _codec.json_encode(value)


def json_decode(ctx, text):
    return _codec.json_decode(text)


def sse_decode(ctx, text):
    return _codec.sse_decode(text)
