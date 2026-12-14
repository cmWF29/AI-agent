"""Cover missing P3 health envelope handling, ops.tail text and lists, todos.context and sandbox verification flags."""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class P3HealthMissingPublicApiTest(PublicApiCase):
    def test_normal_unwraps_route_envelope(self):
        out = self.call("health.assemble", {
            "tickets": {"ok": True, "result": {"items": [
                {"status": "done"}, {"status": "done"}, {"status": "running"}]}}})
        self.assertTrue(out.get("ok"), out)
        self.assertEqual(out["tickets"]["total"], 3)
        self.assertEqual(out["tickets"]["by_status"], {"done": 2, "running": 1})

    def test_exception_malformed_tickets_does_not_raise(self):
        out = self.call("health.assemble", {"tickets": "not-a-dict"})
        self.assertTrue(out.get("ok"), out)
        self.assertEqual(out["tickets"], {"total": 0, "by_status": {}})

    def test_concurrent_assemble_reads(self):
        self.assertConcurrentRead("health.assemble", {
            "tickets": {"items": [{"status": "done"}, {"status": "open"}]}},
            workers=6, rounds=6)

    def test_restart_rebuilds_stateless_health_view(self):
        restarted = self.restart_ctx()
        try:
            out = restarted.api.call("health.assemble", {
                "tickets": {"items": [{"status": "done"}]}}, caller=None)
            self.assertEqual(out["tickets"]["total"], 1)
        finally:
            self.stop_ctx(restarted)


class P3OpsLogsMissingPublicApiTest(PublicApiCase):
    def test_normal_text_and_dict_rows_tail(self):
        text = self.call("ops.tail", {"rows": "a\nb\nc\n", "lines": 2})
        self.assertEqual(text["rows"], ["b", "c"])
        rows = self.call("ops.tail", {
            "rows": [{"line": "a"}, {"line": "b"}, {"line": "c"}], "lines": 2})
        self.assertEqual(rows["rows"], [{"line": "b"}, {"line": "c"}])

    def test_exception_invalid_lines_and_empty_text(self):
        invalid = self.call("ops.tail", {"rows": "a\nb", "lines": "bad"})
        self.assertEqual(invalid["rows"], ["a", "b"])
        empty = self.call("ops.tail", {"rows": "", "lines": 3})
        self.assertEqual(empty["rows"], [])
        mixed = self.call("ops.tail", {"rows": ["x", {"line": "y"}], "lines": 2})
        self.assertEqual(mixed["rows"], [{"text": "x"}, {"line": "y"}])
        strings = self.call("ops.tail", {"rows": ["x", "y"], "lines": 1})
        self.assertEqual(strings["rows"], [{"text": "y"}])

    def test_concurrent_tail_reads(self):
        self.assertConcurrentRead("ops.tail", {
            "rows": [{"line": str(i)} for i in range(20)], "lines": 5},
            workers=6, rounds=6)

    def test_restart_rebuilds_stateless_ops_view(self):
        restarted = self.restart_ctx()
        try:
            out = restarted.api.call("ops.tail", {"rows": "restart\nok", "lines": 1},
                                     caller=None)
            self.assertEqual(out["rows"], ["ok"])
        finally:
            self.stop_ctx(restarted)


class P3TodoContextMissingPublicApiTest(PublicApiCase):
    def test_normal_returns_text_open_done_counts(self):
        out = self.call("todos.context", {"todos": [
            {"id": "t1", "text": "写用例", "status": "pending"},
            {"id": "t2", "text": "跑门禁", "status": "doing"},
            {"id": "t3", "text": "提交", "status": "done"},
        ]})
        self.assertIsNotNone(out.get("message"))
        self.assertIn("写用例", out["text"])
        self.assertEqual(out["open"], 2)
        self.assertEqual(out["done"], 1)
        self.assertEqual(out["counts"]["pending"], 1)
        self.assertEqual(out["counts"]["doing"], 1)
        self.assertEqual(out["counts"]["done"], 1)

    def test_exception_empty_and_malformed_todos(self):
        empty = self.call("todos.context", {"todos": []})
        self.assertIsNone(empty["message"])
        self.assertEqual(empty["text"], "")
        self.assertEqual(empty["open"], 0)
        self.assertEqual(empty["done"], 0)
        malformed = self.call("todos.context", {"todos": "bad"})
        self.assertIsNone(malformed["message"])
        self.assertEqual(malformed["open"], 0)

    def test_concurrent_context_reads(self):
        self.assertConcurrentRead("todos.context", {"todos": [
            {"id": "t1", "text": "并发", "status": "pending"}]}, workers=6, rounds=6)

    def test_restart_rebuilds_todo_context(self):
        restarted = self.restart_ctx()
        try:
            out = restarted.api.call("todos.context", {"todos": [
                {"id": "t1", "text": "恢复", "status": "done"}]}, caller=None)
            self.assertEqual(out["done"], 1)
        finally:
            self.stop_ctx(restarted)


class P3SandboxCapabilityMissingPublicApiTest(PublicApiCase):
    def test_normal_reports_verified_flags(self):
        out = self.call("sandbox.capability", {})
        self.assertTrue(out.get("ok"), out)
        self.assertIn("weak", out["tiers"])
        self.assertIn("strong", out["tiers"])
        self.assertIsInstance(out["tiers"]["weak"]["verified"], bool)
        self.assertIsInstance(out["tiers"]["strong"]["verified"], bool)
        self.assertIn("unshare", out["binaries"])
        self.assertIn("cross_process", out["lock"])

    def test_exception_malformed_payload_still_returns_capability(self):
        out = self.call("sandbox.capability", {"project": None, "bad": object()})
        self.assertTrue(out.get("ok"), out)
        self.assertIn("verified", out["tiers"]["weak"])

    def test_concurrent_capability_reads(self):
        self.assertConcurrentRead("sandbox.capability", {}, workers=6, rounds=4)

    def test_restart_rebuilds_capability_probe(self):
        restarted = self.restart_ctx()
        try:
            out = restarted.api.call("sandbox.capability", {}, caller=None)
            self.assertTrue(out.get("ok"), out)
            self.assertIsInstance(out["tiers"]["strong"]["verified"], bool)
        finally:
            self.stop_ctx(restarted)


if __name__ == "__main__":
    unittest.main()
