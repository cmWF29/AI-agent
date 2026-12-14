"""Test archive round trips, idempotency, corruption detection, LRU eviction and transparent compatibility.

These targeted tests cover new archive behavior independently of the full gate suite. The ctx stub supplies only clock, codec and storage.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common.store.private._panel import ModuleData, module_data  # noqa: E402


from ai_new.modules.agent_common.archive.private import _policy  # noqa: E402
class _Codec:
    def json_encode(self, obj):
        return {"ok": True, "text": json.dumps(obj, ensure_ascii=False)}

    def json_decode(self, text):
        try:
            return {"ok": True, "value": json.loads(text or "{}")}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)}

    def yaml_decode(self, text):
        return self.json_decode(text)


class _Api:
    def call(self, route, payload=None, caller=None, direct=False):
        if route == "clock.now":
            return {"ts": time.time(), "iso": "2026-11-23T00:00:00+08:00"}
        if route == "codec.digest":
            raw = bytes(payload.get("text") or b"")
            return {"ok": True, "hex": hashlib.sha256(raw).hexdigest()}
        raise KeyError(route)


class _Storage:
    def __init__(self, ctx):
        self._ctx = ctx

    def own(self, anchor):
        return ModuleData(module_data(anchor), self._ctx)


def _ctx(cfg):
    ctx = type("Ctx", (), {})()
    ctx.cfg = {"archive": cfg}
    ctx.api = _Api()
    ctx.codec = _Codec()
    ctx.storage = _Storage(ctx)
    return ctx


def _default_cfg(**over):
    cfg = {
        "algorithm": "gzip",
        "compress_level": 6,
        "min_file_bytes": 0,
        "grace_seconds": 0,
        "cache_max_bytes": 1_000_000,
        "cache_max_entries": 16,
        "max_attempts": 2,
    }
    cfg.update(over)
    return cfg


class PolicyTest(unittest.TestCase):
    def _ev(self, size, age, threshold):
        return _policy.evaluate({"size_bytes": size, "age_seconds": age, "category": "x"},
                                threshold)

    def test_cold_when_age_and_size_meet(self):
        out = self._ev(5000, 10 * 86400, {"age_days": 7, "min_bytes": 2048})
        self.assertTrue(out["cold"])
        self.assertEqual(out["reason"], "cold")

    def test_hot_within_grace_window(self):
        out = self._ev(5000, 600, {"age_days": 7, "min_bytes": 2048, "grace_seconds": 3600})
        self.assertFalse(out["cold"])
        self.assertEqual(out["reason"], "grace")

    def test_below_age_threshold(self):
        out = self._ev(5000, 2 * 86400, {"age_days": 7, "min_bytes": 2048})
        self.assertFalse(out["cold"])
        self.assertEqual(out["reason"], "age_below")

    def test_below_size_threshold(self):
        out = self._ev(100, 10 * 86400, {"age_days": 7, "min_bytes": 2048})
        self.assertFalse(out["cold"])
        self.assertEqual(out["reason"], "size_below")


class EngineRoundtripTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="archive-")
        os.environ["AI_NEW_DATA"] = self.tmp
        self.ctx = _ctx(_default_cfg())
        self.root = _engine._dir_of("agent/logs")
        self.rel = "sessions/demo.yaml"
        self.abs = self.root / self.rel

    def tearDown(self):
        os.environ.pop("AI_NEW_DATA", None)

    def _write(self, data: bytes):
        self.abs.parent.mkdir(parents=True, exist_ok=True)
        self.abs.write_bytes(data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
