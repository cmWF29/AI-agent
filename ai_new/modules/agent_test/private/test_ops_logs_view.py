"""Check ops-logs parsing and tail selection for historical log text.

The ops pure functions parse system log text line by line. tail selects the configured number of trailing
lines. events turns JSONL into events and preserves malformed lines in raw to avoid losing records.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.ops.private import _pure  # noqa: E402

# Inject a JSONL parser just as the real route does. Ops has no codec of its own.
PARSE = {"parse_json": json.loads}


class OpsLogsViewTest(unittest.TestCase):
    def test_events_parse_jsonl_string_rows(self):
        out = _pure.events({"rows": [
            '{"ts":"2026-12-12T10:00:00+08:00","level":"INFO","event":"start"}',
            "not-json-line",
        ], **PARSE})
        self.assertEqual(out["lines"], 2)
        self.assertEqual(out["events"][0]["event"], "start")
        self.assertEqual(out["events"][1], {"raw": "not-json-line"})

    def test_events_accept_raw_text_and_skip_blank_lines(self):
        out = _pure.events({"rows": '{"event":"a"}\n\n{"event":"b"}\n', **PARSE})
        self.assertEqual(out["events"], [{"event": "a"}, {"event": "b"}])

    def test_tail_then_events_parse_last_n_lines(self):
        text = '{"event":"old"}\nnot-json\n{"event":"new"}\n'
        tail = _pure.tail({"rows": text, "lines": 2})
        self.assertEqual(tail["rows"], ["not-json", '{"event":"new"}'])
        events = _pure.events({"rows": tail["rows"], **PARSE})
        self.assertEqual(events["events"][0], {"raw": "not-json"})
        self.assertEqual(events["events"][1]["event"], "new")

    def test_dict_row_with_json_text_is_parsed(self):
        out = _pure.events(
            {"rows": [{"text": '{"event":"from-text"}'}], **PARSE})
        self.assertEqual(out["events"], [{"event": "from-text"}])

    def test_plain_dict_row_is_unchanged(self):
        row = {"text": "plain log line", "level": "INFO"}
        out = _pure.events({"rows": [row], **PARSE})
        self.assertIs(out["events"][0], row)

    def test_non_object_json_and_non_string_rows_keep_raw(self):
        out = _pure.events({"rows": ['123', 42, None], **PARSE})
        self.assertEqual(out["events"], [{"raw": "123"}, {"raw": 42}])


if __name__ == "__main__":
    unittest.main()
