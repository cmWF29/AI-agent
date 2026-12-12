"""view-tickets / view-ticket-thread 对外时间 ISO 塑形 + ticket-note 超长错误码。

落盘记录仍可存 epoch（review_mark/touch 写盘不改），只在 tickets.view / threadp
出参层统一转 +08:00 ISO；毫秒时长等非时间字段不受影响。
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402
from ai_new.modules.agent.tickets.private import _pure  # noqa: E402


class ViewIsoTest(unittest.TestCase):
    def test_view_shapes_scalar_and_history_at(self):
        rec = {
            "id": "T1", "status": "open", "created": 1700000000,
            "updated": 1700000100, "closed": 1700000200,
            "history": [{"at": 1700000300, "event": "x"}, {"event": "no-at"}],
            "children": [], "roles": [],
        }
        out = _pure.view({"rec": rec, "iso": _clock.iso_value})
        self.assertEqual(out["created"], _clock.iso_value(1700000000))
        self.assertEqual(out["updated"], _clock.iso_value(1700000100))
        self.assertEqual(out["closed"], _clock.iso_value(1700000200))
        self.assertEqual(out["history"][0]["at"], _clock.iso_value(1700000300))
        self.assertNotIn("at", out["history"][1])
        # 不回写源记录（出参副本，落盘 epoch 不动）
        self.assertEqual(rec["history"][0]["at"], 1700000300)
        self.assertEqual(rec["updated"], 1700000100)

    def test_view_empty_and_bool_closed_safe(self):
        out = _pure.view({"rec": {}, "iso": _clock.iso_value})
        self.assertIsNone(out["created"])
        self.assertIsNone(out["updated"])
        self.assertIsNone(out["closed"])
        out2 = _pure.view({"rec": {"closed": False}, "iso": _clock.iso_value})
        self.assertFalse(out2["closed"])

    def test_screen_shapes_each_row_and_skips_orphan(self):
        rows = [
            {"id": "T1", "updated": 1700000100},
            {"id": "T2", "updated": "2026-12-12T10:00:00+08:00"},
            {"updated": 1700000999},  # 无 id 残档跳过
        ]
        out = _pure.screen({"rows": rows, "iso": _clock.iso_value})
        self.assertEqual([it["id"] for it in out["items"]], ["T1", "T2"])
        self.assertEqual(out["items"][0]["updated"], _clock.iso_value(1700000100))
        self.assertEqual(out["items"][1]["updated"], "2026-12-12T10:00:00+08:00")

    def test_threadp_shapes_thread_updated_and_message_at(self):
        ticket = {"id": "T1", "status": "open", "created": 1700000000,
                  "updated": 1700000100, "closed": None, "goal": "g",
                  "pm": "S1", "roles": [], "transcript": {}}
        thread = {"id": "S1", "status": "running", "created": 1700000000,
                  "updated": 1700000200, "meta": {},
                  "messages": [
                      {"role": "assistant", "at": 1700000050, "content": "hi"},
                      {"role": "user", "at": "2026-12-12T10:00:00+08:00", "content": "yo"},
                  ]}
        out = _pure.threadp({"ticket": ticket, "thread": thread, "iso": _clock.iso_value})
        self.assertEqual(out["thread"]["updated"], _clock.iso_value(1700000200))
        self.assertEqual(out["ticket"]["updated"], _clock.iso_value(1700000100))
        self.assertEqual(out["thread"]["messages"][0]["at"], _clock.iso_value(1700000050))
        self.assertEqual(out["thread"]["messages"][1]["at"],
                         "2026-12-12T10:00:00+08:00")

    def test_threadp_missing_ticket_404(self):
        out = _pure.thread({"ticket": None, "id": "T9", "tpl": "缺单 {id}"})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "not_found")
        self.assertEqual(out["status"], 404)


class NoteLongTextTest(unittest.TestCase):
    def test_non_string_still_bad_input(self):
        out = _pure.validate_text({"text": 123, "tpl": {"bad_text_type": "类型错"}})
        self.assertEqual(out["code"], "bad_input")
        self.assertEqual(out["status"], 400)

    def test_over_limit_uses_bad_text_long_400(self):
        out = _pure.validate_text(
            {"text": "字" * 20001, "tpl": {"bad_text_long": "文本太长"}})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "bad_text_long")
        self.assertEqual(out["status"], 400)
        self.assertEqual(out["error"], "文本太长")

    def test_exact_limit_accepted(self):
        out = _pure.validate_text({"text": "字" * 20000})
        self.assertTrue(out["ok"])
        self.assertEqual(len(out["text"]), 20000)


if __name__ == "__main__":
    unittest.main()
