"""Transcribe session input locally with a small offline speech model.

Pure functions validate and format data. The engine loads the model and recognizes speech. The demand decodes audio, invokes recognition and returns text.
"""
from __future__ import annotations

from .private import _pure, _engine


def setup(ctx):
    pairs = [
        ("asr.validate", _pure.validate),
        ("asr.present", _pure.present),
    ]
    for name, fn in pairs:
        ctx.api.register(name, lambda payload, fn=fn: fn(payload), module="asr")
    ctx.api.register("asr.transcribe", _route_transcribe,
                     "语音转写：校验音频 → 离线模型识别 → 文本成形", module="asr")
    return True


def _msg_tpl(ctx):
    """Load ASR message templates from module data, falling back to an empty mapping."""
    row = ctx.api.call("store.read", {
        "module": "agent/asr", "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def _route_transcribe(ctx, payload):
    tpl = _msg_tpl(ctx)
    audio = payload.get("audio")
    mime = payload.get("mime")
    check = ctx.api.call("asr.validate", {"audio": audio, "tpl": tpl}, caller=None)
    if not check.get("ok"):
        return check
    heard = _engine.transcribe(ctx, audio, mime)
    if not heard.get("ok"):
        return heard
    return ctx.api.call("asr.present", {
        "text": heard.get("text"), "duration": heard.get("duration"), "tpl": tpl},
        caller=None)
