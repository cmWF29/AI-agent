"""position-get 模板覆盖与 view-skills 时间分层边界。

- position-get：显式字符串 tpl 必须进入缺失文案分支，不能被 messages.yaml dict 覆盖。
- view-skills：只读 skills_list 出参 created/updated 转 ISO；skill_status 写路径落盘保持 epoch。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402
from ai_new.modules.agent.library import setup as library_setup  # noqa: E402


class FakeApi:
    def __init__(self):
        self.registered = {}

    def register(self, name, fn, desc=None, module=None, internal=False):
        self.registered[name] = fn

    def call(self, name, payload=None, caller=None):
        if name == "store.read":
            return {"value": {"position_missing": "字典模板 {id}"}}
        if name == "config.get":
            return {"value": {}}
        return {}


class FakeCtx:
    def __init__(self):
        self.api = FakeApi()
        self.clock = _clock
        self.tools = None


class LibraryFinalBatchTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeCtx()
        library_setup(self.ctx)

    def test_position_missing_uses_explicit_string_tpl(self):
        handler = self.ctx.api.registered["library.position"]
        out = handler(self.ctx, {
            "id": "pm",
            "paths": {},
            "tpl": "显式缺失模板 {id}",
        })
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "not_found")
        self.assertEqual(out["status"], 404)
        self.assertEqual(out["error"], "显式缺失模板 pm")

    def test_position_missing_uses_dict_tpl_when_no_explicit_string(self):
        handler = self.ctx.api.registered["library.position"]
        out = handler(self.ctx, {"id": "pm", "paths": {}, "tpl": {"position_missing": "字典 {id}"}})
        self.assertEqual(out["error"], "字典 pm")

    def test_skills_list_read_boundary_shapes_iso(self):
        handler = self.ctx.api.registered["library.skills_list"]
        out = handler(self.ctx, {"skills": {"s1": {
            "id": "s1", "created": 1700000000, "updated": 1700000100,
        }}})
        row = out["items"][0]
        self.assertEqual(row["created"], _clock.iso_value(1700000000))
        self.assertEqual(row["updated"], _clock.iso_value(1700000100))

    def test_skill_status_write_path_keeps_epoch(self):
        handler = self.ctx.api.registered["library.skill_status"]
        out = handler(self.ctx, {
            "id": "s1",
            "status": "disabled",
            "now": 1700000000,
            "record": {"id": "s1", "status": "enabled"},
            "paths": {},
        })
        self.assertEqual(out["status"], "disabled")
        self.assertEqual(out["updated"], 1700000000)


if __name__ == "__main__":
    unittest.main()
