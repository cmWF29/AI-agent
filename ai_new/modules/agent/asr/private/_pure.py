"""ASR 纯函数：入参校验与结果成形。不碰盘、不取时钟、不加载模型。"""
from __future__ import annotations


def validate(p):
    """校验音频字节非空。音频解码与识别在引擎层，这里只守住类型与空输入。

    入参可能来自 HTTP/YAML，字符串、数组、对象都不是音频；不能让它们落到
    ``bytes(raw)`` 才抛 TypeError，否则坏输入会变成 500。
    """
    audio = p.get("audio")
    if not isinstance(audio, (bytes, bytearray)) or not audio:
        tpl = p.get("tpl") or {}
        return {"ok": False, "code": "empty_audio", "status": 400,
                "error": tpl.get("empty_audio") or ""}
    return {"ok": True}


def present(p):
    """识别文本成形：空文本报未听清，否则返正文与字数。分支在模块内部。"""
    text = str(p.get("text") or "").strip()
    if not text:
        tpl = p.get("tpl") or {}
        return {"ok": False, "code": "empty_transcript", "status": 422,
                "error": tpl.get("empty_transcript") or ""}
    out = {"ok": True, "text": text, "chars": len(text)}
    duration = p.get("duration")
    if duration is not None:
        try:
            out["duration"] = round(float(duration), 3)
        except (TypeError, ValueError):
            pass
    return out
