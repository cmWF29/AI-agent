"""Verify view-secretary uses ISO times in read-only views and action receipts and epoch values in storage."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent import secretary as sm  # noqa: E402
from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402
from test_secretary_routes import make_ctx  # noqa: E402


class SecretaryViewTimeTest(unittest.TestCase):
    def test_push_response_is_iso_but_state_keeps_epoch(self):
        state = {"project": "P", "messages": [], "batches": []}
        ctx = make_ctx(state=state)
        out = sm._route_push(ctx, {"project": "P", "text": "队列消息"})
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["entry"]["at"], _clock.iso_value(100.0))
        self.assertEqual(state["messages"][0]["at"], 100.0)

    def test_list_read_boundary_shapes_queue_times(self):
        state = {
            "project": "P",
            "messages": [{"msg_id": "m", "text": "x", "status": "merged",
                          "at": 1, "merged_at": 2, "batch_id": "B"}],
            "batches": [{"batch_id": "B", "claimed_at": 3, "msg_ids": ["m"]}],
        }
        ctx = make_ctx(state=state)
        out = sm._route_list(ctx, {"project": "P"})
        self.assertEqual(out["rows"][0]["at"], _clock.iso_value(1))
        self.assertEqual(out["rows"][0]["merged_at"], _clock.iso_value(2))
        self.assertEqual(out["batches"][0]["claimed_at"], _clock.iso_value(3))
        self.assertIn(_clock.iso_value(3), [m.get("at") for m in out["messages"]])


if __name__ == "__main__":
    unittest.main()
