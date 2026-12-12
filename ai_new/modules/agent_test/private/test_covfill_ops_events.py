"""ops.events 公共路由补测：codec 解析器由路由注入（缺省分支）与显式传入（直通分支）。

覆盖 agent_common/ops/__init__.py 分支 10->13（payload 已带 parse_json 时不再注入）。
只经注册后的 ``ops.events`` handler / ctx.api.call 调用，断言对外事件契约。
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
        # 路由在缺省 parse_json 时会回退到平台 codec.json_decode；桩成真实 json 解析。
        self.ctx.api.stubs["codec.json_decode"] = lambda ctx, p: {
            "ok": True, "value": json.loads(p["text"])}

    def test_injected_codec_parses_jsonl_and_keeps_bad_raw(self):
        # 不传 parse_json：路由注入 codec 解析器（10->11），坏行保留 raw 原文。
        out = self.ctx.api.call("ops.events", {"rows": [
            '{"ts":"2026-12-12T10:00:00+08:00","level":"INFO","event":"start"}',
            "not-json-line",
        ]})
        self.assertEqual(out["lines"], 2)
        self.assertEqual(out["events"][0]["event"], "start")
        self.assertEqual(out["events"][1], {"raw": "not-json-line"})

    def test_explicit_parse_json_passthrough_skips_injection(self):
        # 已带 parse_json：走 10->13 直通分支，路由不得覆盖调用方注入的解析器。
        sentinel = object()
        out = self.ctx.api.call("ops.events", {
            "rows": ['{"event":"a"}', '{"event":"b"}'],
            "parse_json": json.loads,
            "_sentinel": sentinel,
        })
        self.assertEqual([e["event"] for e in out["events"]], ["a", "b"])
        # 显式解析器被原样使用：用一个会被调用的桩证明没有被路由替换。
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
