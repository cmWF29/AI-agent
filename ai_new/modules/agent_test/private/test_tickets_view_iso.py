"""Expose ISO dates at the ticket boundary without rewriting stored epochs. Check oversized notes."""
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
        self.assertEqual(out["created"], "2023-11-15T06:13:20+08:00")
        self.assertEqual(out["updated"], _clock.iso_value(1700000100))
        self.assertEqual(out["closed"], _clock.iso_value(1700000200))
        self.assertEqual(out["history"][0]["at"], _clock.iso_value(1700000300))
        self.assertNotIn("at", out["history"][1])
        # 不回写源记录（出参副本，落盘 epoch 不动）
        self.assertEqual(rec["history"][0]["at"], 1700000300)
        self.assertEqual(rec["updated"], 1700000100)

        out = _pure.view({"rec": {}, "iso": _clock.iso_value})
        self.assertIsNone(out["created"])
        self.assertIsNone(out["updated"])
        self.assertIsNone(out["closed"])
        out2 = _pure.view({"rec": {"closed": False}, "iso": _clock.iso_value})
        self.assertIs(out2["closed"], False)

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


class NoteLongTextTest(unittest.TestCase):
    def test_non_string_still_bad_input(self):
        out = _pure.validate_text({"text": 123, "tpl": {"bad_text_type": "Type mismatch"}})
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "Type mismatch")
        self.assertEqual(out["code"], "bad_input")
        self.assertEqual(out["status"], 400)

    def test_note_limit_is_not_a_message_limit(self):
        from ai_new.modules.agent_test.private._prompt_fixture import DEMANDS, MODULES, load, registered_tools
        limit = load(DEMANDS / "platform-contract.yaml")["settings"]["tickets"]["history_note_chars"]
        spec = load(MODULES / "agent/tickets/data/builtins.yaml")["ticket_note"]
        template = next(p["desc"] for p in spec["params"] if p["name"] == "text")
        self.assertEqual(template.count("{tickets.history_note_chars}"), 1)
        note = next(t for t in registered_tools("agent/tickets", {}) if t["name"] == "ticket_note")
        self.assertEqual(next(p["desc"] for p in note["params"] if p["name"] == "text"),
                         template.replace("{tickets.history_note_chars}", str(limit)))
        text = "a" * (limit + 1)
        tpl = load(MODULES / "agent/tickets/data/messages.yaml")
        out = _pure.validate_text(dict(text=text, limit=limit, tpl=tpl))
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "bad_text_long")
        self.assertEqual(out["status"], 400)
        self.assertEqual(out["error"], tpl["bad_text_long"].format(limit=limit))
        self.assertEqual(_pure.validate_text(dict(text=text))["text"], text)
        self.assertEqual(_pure.validate_text(dict(text=text[:limit], limit=limit))["text"], text[:limit])


if __name__ == "__main__":
    unittest.main()
