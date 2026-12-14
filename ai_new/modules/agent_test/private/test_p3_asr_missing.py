"""Cover missing P3 asr-transcribe checks for text, duration and structured empty-audio and engine errors."""
from __future__ import annotations

import io
import threading
import unittest
import wave
from unittest import mock

from _public_contract import PublicApiCase
from ai_new.modules.agent.asr import _engine


def _wav_bytes(seconds=0.2, rate=8000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b"\x00\x00" * int(rate * seconds))
    return buf.getvalue()


class P3AsrTranscribeMissingPublicApiTest(PublicApiCase):
    def test_normal_transcribe_returns_text_and_duration(self):
        with mock.patch.object(_engine, "transcribe",
                               return_value={"ok": True, "text": "你好", "duration": 0.2}):
            out = self.call("asr.transcribe", {"audio": _wav_bytes()})
        self.assertTrue(out.get("ok"), out)
        self.assertEqual(out["text"], "你好")
        self.assertEqual(out["duration"], 0.2)
        self.assertEqual(out["chars"], 2)

        decoded = self.call("codec.wave_decode", {"raw": _wav_bytes()})
        self.assertTrue(decoded.get("ok"), decoded)
        self.assertGreater(decoded["duration"], 0)

    def test_exception_empty_audio_and_engine_failure(self):
        empty = self.call("asr.transcribe", {"audio": b""})
        self.assertFalse(empty.get("ok"))
        self.assertEqual(empty.get("code"), "empty_audio")
        with mock.patch.object(_engine, "transcribe", return_value={
                "ok": False, "code": "asr_engine_failed", "error": "model unavailable"}):
            failed = self.call("asr.transcribe", {"audio": _wav_bytes()})
        self.assertFalse(failed.get("ok"))
        self.assertEqual(failed.get("code"), "asr_engine_failed")

    def test_concurrent_transcribe_reads(self):
        errors = []

        def worker():
            try:
                for _ in range(5):
                    out = self.call("asr.transcribe", {"audio": _wav_bytes(0.1)})
                    self.assertTrue(out.get("ok"), out)
                    self.assertIn("duration", out)
            except Exception as exc:
                errors.append(repr(exc))

        with mock.patch.object(_engine, "transcribe",
                               return_value={"ok": True, "text": "并发", "duration": 0.1}):
            threads = [threading.Thread(target=worker) for _ in range(6)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertEqual(errors, [])

    def test_restart_rebuilds_stateless_transcribe_route(self):
        restarted = self.restart_ctx()
        try:
            with mock.patch.object(_engine, "transcribe",
                                   return_value={"ok": True, "text": "恢复", "duration": 0.1}):
                out = restarted.api.call("asr.transcribe", {"audio": _wav_bytes(0.1)},
                                         caller=None)
            self.assertTrue(out.get("ok"), out)
            self.assertEqual(out["text"], "恢复")
        finally:
            self.stop_ctx(restarted)


if __name__ == "__main__":
    unittest.main()
