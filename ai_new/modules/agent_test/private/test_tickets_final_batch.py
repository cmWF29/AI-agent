"""tickets 族需求侧债务锁定：共享 record_path 歧义分支与备注长度阈值。

这些行为已被 tickets 公共契约和既有回归测试锁定；需求正文未声明时不改动实现，
只在 verify.json 的 requirement_debt 中记录需求侧补写义务。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent import tickets  # noqa: E402
from ai_new.modules.agent.tickets.private import _pure  # noqa: E402
from test_tickets_routes import Ctx  # noqa: E402


class TicketsRequirementDebtLockTest(unittest.TestCase):
    def setUp(self):
        tickets._TICKET_PROJECT.clear()
        self.ctx = Ctx()

    def test_record_path_ambiguous_409_is_locked_for_ticket_family(self):
        self.ctx.records[("agent/tickets", "projects/A/tickets/T-1/ticket.yaml")] = {}
        self.ctx.records[("agent/tickets", "projects/B/tickets/T-1/ticket.yaml")] = {}
        with self.assertRaises(Ctx.ApiError) as err:
            tickets._route_record_path(self.ctx, {"id": "T-1"})
        self.assertEqual(err.exception.code, "ticket_ambiguous")
        self.assertEqual(err.exception.status, 409)

    def test_note_long_text_threshold_is_locked(self):
        over = _pure.validate_text({"text": "字" * 20001,
                                    "tpl": {"bad_text_long": "文本太长"}})
        self.assertEqual(over["code"], "bad_text_long")
        self.assertEqual(over["status"], 400)
        exact = _pure.validate_text({"text": "字" * 20000})
        self.assertTrue(exact["ok"])
        self.assertEqual(len(exact["text"]), 20000)


if __name__ == "__main__":
    unittest.main()
