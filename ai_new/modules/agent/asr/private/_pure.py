"""Validate ASR inputs and format results without disk access, clock reads or model loading."""
from __future__ import annotations


def validate(p):
    """Require nonempty audio bytes. The engine handles decoding and recognition.

    HTTP and YAML input can contain strings, arrays and objects. Reject those types here
    to avoid turning a TypeError in bytes(raw) into a 500 response.
    """
    audio = p.get("audio")
    if not isinstance(audio, (bytes, bytearray)) or not audio:
        tpl = p.get("tpl") or {}
        return {"ok": False, "code": "empty_audio", "status": 400,
                "error": tpl.get("empty_audio") or ""}
    return {"ok": True}


def present(p):
    """Report unclear speech on empty recognition results. Otherwise return the text and character count."""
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
