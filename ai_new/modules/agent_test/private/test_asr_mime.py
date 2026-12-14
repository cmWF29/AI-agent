"""Check ASR MIME propagation, rejection of non-WAV types and consistency with WAV headers."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent.asr import _route_transcribe  # noqa: E402
from ai_new.modules.agent.asr.private import _engine  # noqa: E402

MESSAGES = {
    "unsupported_mime": "仅支持 audio/wav 格式的未压缩 PCM 音频",
    "mime_audio_mismatch": "声明的音频 MIME 与 WAV 文件头不一致",
}

WAV_HEADER = b"RIFF\x24\x00\x00\x00WAVEfmt "


class Ctx:
    def __init__(self, routes=None):
        self.routes = routes or {}
        self.calls = []

    @property
    def api(self):
        return self

    def call(self, name, payload=None, caller=None):
        payload = payload or {}
        self.calls.append((name, payload))
        fn = self.routes.get(name)
        if callable(fn):
            return fn(payload)
        return fn if fn is not None else {"ok": True}


class AsrMimeTest(unittest.TestCase):
    def test_route_passes_mime_to_engine(self):
        ctx = Ctx(routes={
            "store.read": {"value": MESSAGES},
            "asr.validate": lambda p: {"ok": True},
            "asr.present": lambda p: {"ok": True, "text": p.get("text")},
        })
        audio = WAV_HEADER + b"\x00" * 16
        with mock.patch.object(_engine, "transcribe",
                               return_value={"ok": True, "text": "你好"}) as transcribe:
            out = _route_transcribe(ctx, {"audio": audio, "mime": "audio/wav"})
        self.assertTrue(out["ok"])
        transcribe.assert_called_once_with(ctx, audio, "audio/wav")

    def test_route_unsupported_mime_returns_message_without_engine_dispatch(self):
        ctx = Ctx(routes={
            "store.read": {"value": MESSAGES},
            "asr.validate": lambda p: {"ok": True},
        })
        out = _route_transcribe(ctx, {"audio": b"mp3-bytes", "mime": "audio/mpeg"})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "unsupported_mime")
        self.assertEqual(out["status"], 415)
        self.assertEqual(out["error"], MESSAGES["unsupported_mime"])
        self.assertFalse(any(name == "codec.wave_decode" for name, _ in ctx.calls))

    def test_route_wav_mime_with_bad_header_rejected(self):
        ctx = Ctx(routes={
            "store.read": {"value": MESSAGES},
            "asr.validate": lambda p: {"ok": True},
        })
        out = _route_transcribe(ctx, {"audio": b"not-a-wav", "mime": "audio/wav"})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "mime_audio_mismatch")
        self.assertEqual(out["status"], 400)
        self.assertEqual(out["error"], MESSAGES["mime_audio_mismatch"])

    def test_engine_rejects_unsupported_mime_before_model_load(self):
        ctx = Ctx(routes={"store.read": {"value": MESSAGES}})
        with mock.patch.object(_engine, "_load_model") as load_model:
            out = _engine.transcribe(ctx, b"x", "audio/mp3")
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "unsupported_mime")
        load_model.assert_not_called()

    def test_engine_rejects_mime_header_mismatch_before_codec(self):
        ctx = Ctx(routes={"store.read": {"value": MESSAGES}})
        out = _engine._decode_audio(ctx, b"not-wav", "audio/wave")
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "mime_audio_mismatch")
        self.assertFalse(any(name == "codec.wave_decode" for name, _ in ctx.calls))

    def test_engine_selects_wav_decoder_for_supported_mime(self):
        for mime in ("audio/wav", "audio/wave", "audio/x-wav", "audio/x-pn-wav"):
            ctx = Ctx(routes={
                "codec.wave_decode": lambda p: {
                    "ok": True, "pcm": b"", "rate": 16000, "channels": 1, "duration": 0},
            })
            out = _engine._decode_audio(ctx, WAV_HEADER, mime)
            self.assertTrue(out["ok"], mime)
            self.assertEqual(ctx.calls[0][0], "codec.wave_decode")
            self.assertEqual(ctx.calls[0][1]["mime"], mime)

    def test_transcribe_decodes_before_loading_model(self):
        ctx = Ctx(routes={
            "codec.wave_decode": lambda p: {
                "ok": True, "pcm": b"", "rate": 16000, "channels": 1, "duration": 0},
        })
        with mock.patch.object(_engine, "_load_model",
                               return_value=(None, {"ok": False, "code": "model_missing"})):
            out = _engine.transcribe(ctx, WAV_HEADER, "audio/wav")
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "model_missing")

    def test_codec_failure_is_propagated_as_audio_error(self):
        ctx = Ctx(routes={
            "codec.wave_decode": {"ok": False, "code": "bad_wav", "error": "bad wav"},
        })
        out = _engine._decode_audio(ctx, WAV_HEADER, "audio/wav")
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "bad_wav")
        self.assertEqual(out["status"], 400)


if __name__ == "__main__":
    unittest.main()
