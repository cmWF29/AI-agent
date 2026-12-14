"""Exercise ASR recognition in chunks and structured errors for missing models or engines, invalid settings and damaged audio."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))



from ai_new.modules.agent.asr.private import _engine  # noqa: E402
from ai_new.modules.agent.asr import _route_transcribe  # noqa: E402
class _Own:
    def __init__(self, directory=True, entries=None):
        self.directory = directory
        self.entries = entries or []
        self.root = Path("/tmp/asr-model")

    def is_dir(self, _rel):
        return self.directory

    def list_dir(self, _rel):
        return self.entries


class _Storage:
    def __init__(self, own):
        self._own = own

    def own(self, _file):
        return self._own


class _Ctx:
    """Minimal ctx with model directory from storage and fixed api.call results per route."""

    def __init__(self, own=None, routes=None):
        self.storage = _Storage(own or _Own())
        self.routes = routes or {}

    @property
    def api(self):
        return self

    def call(self, name, payload=None, caller=None):
        value = self.routes.get(name)
        if callable(value):
            return value(payload or {})
        return value if value is not None else {"ok": True}


class AsrEngineTest(unittest.TestCase):
    def setUp(self):
        _engine._MODEL_CACHE.clear()

    def tearDown(self):
        _engine._MODEL_CACHE.clear()

    def test_route_transcribe_invalid_then_present(self):
        """Return validation errors directly for bad audio. Recognize valid audio and pass the text to present."""
        ctx = _Ctx(routes={
            "asr.validate": lambda p: ({"ok": False, "code": "bad_audio", "status": 400}
                                       if not p.get("audio") else {"ok": True}),
            "store.read": {"value": {}},
            "asr.present": lambda p: {"ok": True, "text": (p.get("text") or "").strip()},
        })
        self.assertEqual(_route_transcribe(ctx, {"audio": b""})["code"], "bad_audio")
        with patch.object(_engine, "transcribe", return_value={"ok": True, "text": " 你好 "}):
            out = _route_transcribe(ctx, {"audio": b"wav"})
        self.assertEqual(out["text"], "你好")

    def test_route_transcribe_engine_failure_returns_structured_error(self):
        """Propagate recognition errors unchanged and skip present on failure."""
        def present(payload):
            raise AssertionError("识别失败后不应调用 asr.present")

        ctx = _Ctx(routes={
            "asr.validate": lambda p: {"ok": True},
            "store.read": {"value": {}},
            "asr.present": present,
        })
        with patch.object(_engine, "transcribe",
                          return_value={"ok": False, "code": "asr_engine_failed",
                                        "error": "model unavailable"}):
            out = _route_transcribe(ctx, {"audio": b"wav"})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "asr_engine_failed")
        self.assertEqual(out["error"], "model unavailable")


if __name__ == "__main__":
    unittest.main()
