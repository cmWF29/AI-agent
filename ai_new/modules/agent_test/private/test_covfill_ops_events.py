"""Test default codec injection and explicit parser pass-through on the public ops.events route.

Exercise branch 10->13 in agent_common/ops/__init__.py when the payload already supplies parse_json.
Assert the external event contract only through the registered ops.events handler and ctx.api.call.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _covfill_harness import boot  # noqa: E402


class OpsEventsRouteTest(unittest.TestCase):
    def setUp(self):
        self.module, self.ctx = boot("ai_new.modules.agent_common.ops")
        # With no parse_json the route uses codec.json_decode. Supply real JSON decoding in the stub.
        self.ctx.api.stubs["codec.json_decode"] = lambda ctx, p: {
            "ok": True, "value": json.loads(p["text"])}

    def test_injected_codec_parses_jsonl_and_keeps_bad_raw(self):
        # Without parse_json the route injects the codec (10->11) and preserves malformed lines in raw.
        out = self.ctx.api.call("ops.events", {"rows": [
            '{"ts":"2026-12-12T10:00:00+08:00","level":"INFO","event":"start"}',
            "not-json-line",
        ]})
        self.assertEqual(out["lines"], 2)
        self.assertEqual(out["events"][0]["event"], "start")
        self.assertEqual(out["events"][1], {"raw": "not-json-line"})

    def test_explicit_parse_json_passthrough_skips_injection(self):
        # With parse_json present the route must pass the caller's parser through unchanged (10->13).
        sentinel = object()
        out = self.ctx.api.call("ops.events", {
            "rows": ['{"event":"a"}', '{"event":"b"}'],
            "parse_json": json.loads,
            "_sentinel": sentinel,
        })
        self.assertEqual([e["event"] for e in out["events"]], ["a", "b"])
        # Use a stub that records calls to show the route keeps the supplied parser.
        calls = []

        def recording_parse(text):
            calls.append(text)
            return json.loads(text)

        out2 = self.ctx.api.call("ops.events", {
            "rows": ['{"event":"c"}'], "parse_json": recording_parse})
        self.assertEqual(out2["events"][0]["event"], "c")
        self.assertEqual(len(calls), 1)

    def test_blank_lines_skipped_and_dict_row_unchanged(self):
        out = self.ctx.api.call("ops.events", {
            "rows": '{"event":"a"}\n\n{"event":"b"}\n',
            "parse_json": json.loads})
        self.assertEqual([e["event"] for e in out["events"]], ["a", "b"])
        plain = {"text": "plain", "level": "INFO"}
        out2 = self.ctx.api.call("ops.events", {"rows": [plain], "parse_json": json.loads})
        self.assertIs(out2["events"][0], plain)


if __name__ == "__main__":
    unittest.main()
