"""Check ISO times in sessions.view, present and screen lists (_timed true branch 694->695).

Use registered routes and ctx.api.call to check the +08:00 ISO format of created, updated
and each message's at in agent/sessions/__init__.py. Avoid direct private wrapper calls.

During setup, _as_handler once wrapped sessions.wire_at (_timed_at, 676-680)
twice. _as_handler.handler called fn(payload) but _timed_at.handler required
(ctx, payload), raising TypeError on every public call. Registering it
directly like view, present and screen fixed that. Verify that the public
route returns the wire payload and a top-level +08:00 ISO timestamp in at.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _covfill_harness import boot  # noqa: E402
from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402


class SessionsTimeRouteTest(unittest.TestCase):
    def setUp(self):
        self.module, self.ctx = boot("ai_new.modules.agent.sessions", stubs={
            "store.read": lambda ctx, p: {"value": {}},
            "config.get": lambda ctx, p: {"value": {}}})

    def test_view_shapes_session_and_message_times(self):
        out = self.ctx.api.call("sessions.view", {
            "rec": {"id": "s1", "created": 1700000000, "updated": 1700000100,
                    "messages": [{"at": 1700000050, "role": "user", "text": "hi"}]}})
        self.assertEqual(out["created"], _clock.iso_value(1700000000))
        self.assertEqual(out["updated"], _clock.iso_value(1700000100))
        self.assertEqual(out["messages"][0]["at"], _clock.iso_value(1700000050))

    def test_present_missing_record_returns_not_found_dict(self):
        # For missing records present uses the missing dictionary and the true _timed branch still returns normally.
        out = self.ctx.api.call("sessions.present", {"id": "gone"})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "not_found")

    def test_screen_shapes_list_rows(self):
        out = self.ctx.api.call("sessions.screen", {
            "rows": [{"id": "s1", "created": 1700000000, "updated": 1700000100}]})
        self.assertEqual(len(out["items"]), 1)
        self.assertEqual(out["items"][0]["created"], _clock.iso_value(1700000000))

    def test_wire_at_public_route_returns_iso_at(self):
        # Read the original first wire message via the public route. Require +08:00 ISO at the top level.
        out = self.ctx.api.call("sessions.wire_at", {
            "rec": {"id": "s1", "messages": [
                {"role": "user", "at": 1700000000,
                 "wire": {"url": "http://x/r1.jsonl", "ref": "r1"}}]},
            "seq": 0})
        self.assertTrue(out.get("ok"))
        self.assertEqual(out.get("seq"), 0)
        self.assertEqual(out.get("wire", {}).get("ref"), "r1")
        self.assertEqual(out.get("at"), _clock.iso_value(1700000000))

    def test_wire_at_public_route_404_paths(self):
        # Both out-of-range and missing-wire 404 responses use injected templates and are publicly reachable.
        rec = {"id": "s1", "messages": [{"role": "user", "at": 1700000000}]}
        out = self.ctx.api.call("sessions.wire_at", {"rec": rec, "seq": 5})
        self.assertEqual(out.get("code"), "not_found")
        self.assertEqual(out.get("status"), 404)
        out = self.ctx.api.call("sessions.wire_at", {"rec": rec, "seq": 0})
        self.assertEqual(out.get("code"), "no_wire")


if __name__ == "__main__":
    unittest.main()
