"""Exercise model-written practice summaries, their cache and deterministic fallback."""
import copy
import hashlib
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from ai_new.modules.agent_test.private._prompt_fixture import bind_case
from ai_new.modules.agent.todos.private import _context, _recall, _summary


class Rec(dict):
    pass


class Log:
    def __init__(self, turns):
        self.uid = "ticket-1"
        self.revision = 1
        self.turns = turns

    def changes(self, bucket, after):
        assert bucket == "practice"
        return {number: turn for number, turn in self.turns.items() if turn["_rev"] > after}


class Api:
    def __init__(self):
        self.rows = {}
        self.requests = []
        self.reply = '{"durable": true, "task": "Write marker K-1 into marker.txt", "outcome": "marker.txt created containing K-1."}'

    def call(self, name, payload, caller=None):
        if name == "store.read":
            return {"ok": True, "value": copy.deepcopy(self.rows.get((payload["module"], payload["path"])))}
        if name == "store.cas":
            key = (payload["module"], payload["path"])
            current = self.rows.get(key)
            if payload.get("expected") != current:
                return {"ok": False, "conflict": True, "current": copy.deepcopy(current)}
            self.rows[key] = copy.deepcopy(payload["value"])
            return {"ok": True}
        if name == "codec.json_decode":
            return {"ok": True, "value": json.loads(payload["text"])}
        if name == "codec.digest":
            return {"ok": True, "hex": hashlib.sha256(payload["text"].encode("utf-8")).hexdigest()}
        raise AssertionError(name)

    async def acall(self, name, payload, caller=None):
        assert name == "llm.chat"
        self.requests.append(payload)
        if callable(self.reply):
            return self.reply(payload)
        return {"ok": True, "content": self.reply}


def turn(number, text="Write marker K-1 into marker.txt", rev=1):
    return dict(practice_id=number, status="done", input_ref=f"source/{number}", input_map={}, _rev=rev,
                messages=[dict(role="user", content=text),
                          dict(role="assistant", content="", tool_calls=[dict(
                              function=dict(name="exec", arguments='{"command": "ls"}'))])],
                observations={"1": dict(operation="exec", invocation="1/0", ok=True)})


def plain_turn(number, reply="K-1", rev=1):
    return dict(practice_id=number, status="done", input_ref=f"source/{number}", input_map={}, _rev=rev,
                messages=[dict(role="user", content="Return the marker."),
                          dict(role="assistant", content=reply)])


def parts(item):
    return {"input": {f"messages.0.user": f"[User input]\n{item['messages'][0]['content']}\n[End of User input]"},
            "output": {}}


class MemorySummaryTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        self.api = Api()
        self.ctx = SimpleNamespace(cfg=dict(todos=dict(summary_profile="pc")), api=self.api)
        self.turn = turn(1)
        self.log = Log({"1": self.turn})
        self.rec = Rec(id="sess", practices=SimpleNamespace(log=self.log))
        self.enterContext(patch.object(
            _context, "experience",
            lambda ctx, sid, item: {"input": {}, "output": {}} if item.get("_empty") else parts(item)))

    def saved(self):
        return self.api.rows[("agent/logs", "summaries/ticket-1.yaml")]

    async def test_model_summary_replaces_digest_and_is_cached(self):
        raw = _context.digests_from(self.ctx, None, self.turn, parts(self.turn))
        self.assertEqual(raw["input"], "Input: Write marker K-1 into marker.txt")
        self.assertTrue(raw["calls_only"])
        self.assertFalse(raw["summarized"])
        trace = {}
        await _summary.ensure(self.ctx, self.rec, trace)
        self.assertEqual(trace["summaries"], dict(generated=1, cached=0, failed=0))
        self.assertEqual(len(self.api.requests), 1)
        payload = self.api.requests[0]
        self.assertEqual(payload["llm_profile"], "pc")
        schema = payload["response_format"]["json_schema"]["schema"]
        self.assertEqual(payload["response_format"]["type"], "json_schema")
        self.assertEqual(set(schema["required"]), {"durable", "task", "outcome"})
        system, user = [message["content"] for message in payload["messages"]]
        self.assertIn("durable memory note about ONE completed step", system)
        self.assertNotIn("$chars", system)
        self.assertIn("Practice 1 (done):", user)
        self.assertIn("[Request — context only]", user)
        self.assertIn("[Actions, receipts and results — the only evidence of outcome]", user)
        self.assertIn("exec(command=ls)", user)
        self.assertIn("Receipts: exec 1/0 ok", user)
        self.assertEqual(self.saved()["revision"], 1)
        row = self.saved()["rows"]["1"]
        self.assertTrue(row["durable"])
        self.assertEqual(row["task"], "Write marker K-1 into marker.txt")
        self.assertEqual(row["outcome"], "marker.txt created containing K-1.")
        summary = _context.digests_from(self.ctx, "ticket-1", self.turn, parts(self.turn))
        self.assertEqual(summary["input"], "Input: Write marker K-1 into marker.txt")
        self.assertEqual(summary["output"], "Outcome: marker.txt created containing K-1.")
        self.assertFalse(summary["calls_only"])
        self.assertTrue(summary["summarized"])
        docs = _recall.memory_documents(self.ctx, self.rec, [self.turn], "exchange", {})
        self.assertEqual(docs["practice/1/output/digest/0"]["text"],
                         "Outcome: marker.txt created containing K-1.")
        await _summary.ensure(self.ctx, self.rec, {})
        self.assertEqual(len(self.api.requests), 1)

    async def test_durable_false_ignores_model_text_and_drops_output(self):
        self.api.reply = '{"durable": false, "task": "exec ls", "outcome": "created marker.txt"}'
        trace = {}
        await _summary.ensure(self.ctx, self.rec, trace)
        self.assertEqual(trace["summaries"], dict(generated=1, cached=0, failed=0))
        row = self.saved()["rows"]["1"]
        self.assertFalse(row["durable"])
        result = _context.digests_from(self.ctx, "ticket-1", self.turn, parts(self.turn))
        self.assertEqual(result["input"], "Input: Write marker K-1 into marker.txt")
        self.assertEqual(result["output"], "")
        self.assertFalse(result["calls_only"])
        self.assertTrue(result["summarized"])
        docs = _recall.memory_documents(self.ctx, self.rec, [self.turn], "exchange", {})
        self.assertEqual(set(docs), {"practice/1/input/digest/0"})

    async def test_routine_followup_leaves_no_record(self):
        follow = turn(2)
        follow["_empty"] = True
        self.log.turns = {"2": follow}
        self.log.revision = 1
        self.api.reply = '{"durable": false, "task": "", "outcome": ""}'
        await _summary.ensure(self.ctx, self.rec, {})
        result = _context.digests_from(self.ctx, "ticket-1", follow, {"input": {}, "output": {}})
        self.assertEqual((result["input"], result["output"]), ("", ""))
        self.assertTrue(result["summarized"])
        docs = _recall.memory_documents(self.ctx, self.rec, [follow], "exchange", {})
        self.assertEqual(docs, {})

    async def test_plain_reply_survives_negative_or_empty_summary(self):
        follow = plain_turn(2)
        self.log.turns = {"2": follow}
        self.log.revision = 1
        self.api.reply = lambda payload: {"ok": True, "content": '{"durable": false, "task": "", "outcome": ""}'}
        await _summary.ensure(self.ctx, self.rec, {})
        result = _context.digests_from(self.ctx, "ticket-1", follow, parts(follow))
        self.assertEqual(result["output"], "Decision: K-1")
        self.assertFalse(result["calls_only"])
        self.assertTrue(result["summarized"])
        self.api.reply = '{"durable": true, "task": "Return the marker", "outcome": "Answered K-1."}'
        self.log.turns = {"3": plain_turn(3, rev=2)}
        self.log.revision = 2
        await _summary.ensure(self.ctx, self.rec, {})
        third = self.log.turns["3"]
        summarized = _context.digests_from(self.ctx, "ticket-1", third, parts(third))
        self.assertEqual(summarized["output"], "Outcome: Answered K-1.")
        self.assertEqual(summarized["input"], "Input: Return the marker")

    async def test_only_changed_material_is_resummarized(self):
        await _summary.ensure(self.ctx, self.rec, {})
        second = turn(2, "Write marker K-2 into marker.txt", rev=2)
        self.log.turns["2"] = second
        self.log.revision = 2
        trace = {}
        await _summary.ensure(self.ctx, self.rec, trace)
        self.assertEqual(trace["summaries"], dict(generated=1, cached=0, failed=0))
        self.assertEqual(len(self.api.requests), 2)
        third = turn(2, "Write marker K-9 instead", rev=3)
        self.log.turns["2"] = third
        self.log.revision = 3
        await _summary.ensure(self.ctx, self.rec, {})
        self.assertEqual(len(self.api.requests), 3)
        self.assertEqual(set(self.saved()["rows"]), {"1", "2"})
        self.assertEqual(self.saved()["revision"], 3)

    async def test_missing_summary_profile_keeps_digest(self):
        self.ctx.cfg = dict(todos={})
        await _summary.ensure(self.ctx, self.rec, {})
        self.assertEqual(self.api.requests, [])
        result = _context.digests_from(self.ctx, "ticket-1", self.turn, parts(self.turn))
        self.assertFalse(result["summarized"])
        self.assertEqual(result["input"], "Input: Write marker K-1 into marker.txt")

    async def test_failed_model_falls_back_to_deterministic_digest(self):
        self.api.reply = lambda payload: {"ok": False, "error": "offline"}
        trace = {}
        await _summary.ensure(self.ctx, self.rec, trace)
        self.assertEqual(trace["summaries"], dict(generated=0, cached=0, failed=1))
        row = self.saved()["rows"]["1"]
        self.assertEqual(row["error"], "unavailable")
        result = _context.digests_from(self.ctx, "ticket-1", self.turn, parts(self.turn))
        self.assertFalse(result["summarized"])
        self.assertEqual(result["input"], "Input: Write marker K-1 into marker.txt")
        self.assertTrue(result["calls_only"])

    async def test_stale_hash_is_not_trusted(self):
        await _summary.ensure(self.ctx, self.rec, {})
        changed = turn(1, "Different request entirely")
        result = _context.digests_from(self.ctx, "ticket-1", changed, parts(changed))
        self.assertFalse(result["summarized"])
        self.assertIn("Different request entirely", result["input"])

    async def test_parse_structured_durable_and_labels(self):
        self.assertEqual(_summary.parse(self.ctx, '{"durable": true, "task": "a", "outcome": "b"}', 260),
                         (True, "a", "b"))
        self.assertEqual(_summary.parse(self.ctx, '{"durable": false, "task": "x", "outcome": "y"}', 260),
                         (False, "", ""))
        self.assertEqual(_summary.parse(self.ctx, '{"durable": true, "task": "(none)", "outcome": "done"}', 260),
                         (True, "", "done"))
        self.assertEqual(_summary.parse(self.ctx, '```json\n{"task": "x", "outcome": "y"}\n```', 260),
                         (True, "x", "y"))
        self.assertEqual(_summary.parse(self.ctx, "TASK: (none)\nOUTCOME: ls listed files only", 260),
                         (True, "", "ls listed files only"))
        self.assertEqual(_summary.parse(self.ctx, "OUTCOME: done.", 260), (True, None, "done."))
        self.assertEqual(_summary.parse(self.ctx, "Wrote marker.txt for the user.", 260),
                         (True, None, "Wrote marker.txt for the user."))
        durable, task, outcome = _summary.parse(self.ctx, "TASK: write a long file\nOUTCOME: line one\nline two", 260)
        self.assertTrue(durable)
        self.assertEqual(task, "write a long file")
        self.assertEqual(outcome, "line one line two")
        self.assertEqual(_summary.parse(self.ctx, "TASK: keep it short", 8)[1], "keep it…")

    async def test_empty_task_drops_input_document(self):
        self.api.reply = '{"durable": true, "task": "", "outcome": "listed files only."}'
        await _summary.ensure(self.ctx, self.rec, {})
        result = _context.digests_from(self.ctx, "ticket-1", self.turn, parts(self.turn))
        self.assertEqual(result["input"], "")
        self.assertEqual(result["output"], "Outcome: listed files only.")
        self.assertTrue(result["summarized"])
        self.assertFalse(result["calls_only"])
        self.assertTrue(self.api.requests[0]["messages"][1]["content"].startswith("Practice 1 (done):"))


if __name__ == "__main__":
    unittest.main()