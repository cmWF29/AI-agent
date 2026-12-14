"""Offline regression cases. No CLI invocation or subscription usage."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import semantic_dispatch as sd


class DispatchTest(unittest.TestCase):
    def setUp(self):
        self.data = {"demand": "demo", "question": {"id": "Q.a", "ask": "What counts?"},
                     "lines": {"13": "only a receipt"}, "file": "demo.yaml"}
        self.reply = dict.fromkeys(sd.FIELDS, "draft")
        self.reply.update(demand="demo", question="Q.a", quote="only a receipt",
                          positive="sent", negative="rejected")

    def test_match(self):
        self.assertEqual(sd.validate(self.reply, self.data), 13)

    def test_local_failure_never_calls_cloud(self):
        with tempfile.TemporaryDirectory() as td, patch.object(
            sd, "packet", return_value=self.data
        ), patch.object(sd, "worker") as cloud, patch.object(
            sd.http.client, "HTTPConnection", side_effect=ConnectionRefusedError
        ) as conn:
            with self.assertRaises(ConnectionRefusedError):
                sd.run("demo", "Q.a", None, Path(td), local_port=11439)
            conn.assert_called_once_with("127.0.0.1", 11439, timeout=240)
            cloud.assert_not_called()

    def test_local_truncation_rejected(self):
        with tempfile.TemporaryDirectory() as td, patch.object(sd.http.client, "HTTPConnection") as conn:
            response = conn.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = sd.encode(dict(
                done=True, model=sd.QWEN, done_reason="length",
                message={"content": sd.encode(self.reply)})).encode()
            with self.assertRaises(ValueError):
                sd.local_worker("test", Path(td), 11439, self.data)

    def test_transport_fallback_is_not_a_tool(self):
        with tempfile.TemporaryDirectory() as td:
            trace = Path(td) / "events"
            events = [
                {"type": "item.completed", "item": {"type": "error",
                 "message": "Falling back from WebSockets to HTTPS transport. request timed out"}},
                {"type": "item.completed", "item": {"type": "agent_message",
                 "text": json.dumps(self.reply), "phase": "final_answer"}},
                {"type": "turn.completed", "usage": {}},
            ]
            trace.write_text("\n".join(map(json.dumps, events)), encoding="utf8")
            self.assertEqual(sd.parse_trace(trace)[0], self.reply)
            events[0]["item"]["type"] = "command_execution"
            trace.write_text("\n".join(map(json.dumps, events)), encoding="utf8")
            with self.assertRaises(ValueError):
                sd.parse_trace(trace)

    def test_call_cap(self):
        with tempfile.TemporaryDirectory() as td:
            plan = Path(td) / "jobs.txt"
            plan.write_text("demo Q.a\ndemo Q.b\n", encoding="utf8")
            args = sd.argparse.Namespace(batch=plan, demand=None, question=None, max_calls=1)
            with self.assertRaises(ValueError):
                sd.jobs(args)
            args.max_calls = 2
            self.assertEqual(sd.jobs(args), [("demo", "Q.a"), ("demo", "Q.b")])

    def test_qa_red_is_not_a_pass(self):
        with tempfile.TemporaryDirectory() as td, patch.object(
            sd, "packet", return_value=self.data
        ), patch.object(sd, "worker", return_value=(self.reply, {})), patch.object(
            sd.subprocess, "run"
        ) as gate:
            gate.return_value = sd.subprocess.CompletedProcess([], 1, b"demands=1 need=2\nGATE FAIL", b"")
            sd.run("demo", "Q.a", None, Path(td))
            status = json.loads((Path(td) / "status.json").read_text(encoding="utf8"))
            self.assertEqual((status["state"], status["gate_exit"]), ("awaiting_review", 1))

    def test_refusal(self):
        for change in ({"question": "Q.b"}, {"demand": "other"}, {"quote": "other"},
                       {"positive": "rejected"}, {"role": "verify"}, {"quote": ""}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                sd.validate({**self.reply, **change}, self.data)

    def test_stale_cannot_execute(self):
        with tempfile.TemporaryDirectory() as td, patch.object(
            sd, "packet", side_effect=[self.data, {}]
        ), patch.object(sd, "worker", return_value=(self.reply, {})), patch.object(
            sd.subprocess, "run"
        ) as gate:
            with self.assertRaises(ValueError):
                sd.run("demo", "Q.a", None, Path(td))
            gate.assert_not_called()
            status = json.loads((Path(td) / "status.json").read_text(encoding="utf8"))
            self.assertEqual(status["state"], "invalid")

    def test_api_key_login_refused(self):
        with tempfile.TemporaryDirectory() as td, patch.object(
            sd.shutil, "which", return_value="codex"
        ), patch.object(sd.subprocess, "run") as call:
            call.return_value = sd.subprocess.CompletedProcess([], 0, b"", b"Logged in using API key")
            with self.assertRaises(ValueError):
                sd.worker("x", Path(td), None)
            self.assertEqual(call.call_count, 1)


if __name__ == "__main__":
    unittest.main()
