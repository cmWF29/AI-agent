"""Exercise model-written practice summaries, their cache and deterministic fallback."""
import copy
import hashlib
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from ai_new.modules.agent_test.private._prompt_fixture import bind_case
from ai_new.modules.agent.todos.private import _content, _context, _contract, _inputs, _journal, _recall, _summary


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

    def read(self, bucket, key):
        assert bucket == "practice"
        return {str(key): self.turns[str(key)]}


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

    async def test_local_summary_thinking_is_independent_and_part_of_the_cache(self):
        self.ctx.cfg.update(pc_route="relay", todos=dict(summary_profile="pc", summary_think=False))
        await _summary.ensure(self.ctx, self.rec, {})
        request = self.api.requests[-1]
        self.assertTrue(request["local_only"])
        self.assertIs(request["local_think"], False)
        self.assertEqual([m["role"] for m in request["messages"]], ["system", "user"])
        self.ctx.cfg["todos"]["summary_think"] = True
        await _summary.ensure(self.ctx, self.rec, {})
        self.assertEqual(len(self.api.requests), 2)
        self.assertIs(self.api.requests[-1]["local_think"], True)
        self.assertEqual(_summary.local_options(self.ctx, "default"), {})

    def test_detached_receipts_reach_summary_without_becoming_authored_inputs(self):
        task, receipt, quote = "Compare.", "Record persisted.", "Historical claim."
        spans = [dict(kind="memory_quote", length=len(quote)),
                 dict(kind="result", length=len(receipt), name="example", invocation="1/a"),
                 dict(kind="input", length=len(task))]
        data = dict(input={"messages.1.user": quote + receipt + task})
        current = dict(self.turn, input_kind="resume", previous_in_frame=1, input_map=dict(parts=spans))
        records = _summary.content.digests(current, data, 500)
        self.assertEqual(records["input"], "")
        detached = _summary.material(current, data, records)
        self.assertIn(receipt, detached)
        self.assertIn(task, detached)
        self.assertNotIn(quote, detached)
        current["input_map"]["message_parts"] = {"messages.1.user": spans}
        self.assertEqual(detached, _summary.material(current, data, records))

    def counts(self, trace, generated=1, cached=0, failed=0):
        stats = trace["summaries"]
        self.assertEqual((stats["generated"], stats["cached"], stats["failed"]), (generated, cached, failed))
        self.assertEqual(stats["calls"], generated + failed)
        self.assertGreaterEqual(stats["elapsed_ms"], 0)

    async def test_summary_owns_its_results_and_distinguishes_incoming_receipts_after_restart(self):
        prior, hidden = "INPUT-RESULT", "HISTORICAL-CLAIM"
        owned = "OBSERVED-MARKER " + "x" * _recall.policy.recall.summary_receipt_chars + " HIDDEN-TAIL"
        ref = dict(digest="receipt", chars=len(owned))
        self.turn.update(observations={
            "1/0": dict(number=1, name="exec", ok=False, ref=ref),
            "1/1": dict(number=1, name="context", operation="context.read", ok=True, ref=ref),
        }, input_map=dict(parts=[
            dict(kind="result", name="session_recall", invocation="0/0", ok=True, length=len(hidden)),
            dict(kind="result", name="query", invocation="0/1", ok=True, length=len(prior))]))
        data = dict(input={"messages.1.user": hidden + prior})
        with patch.object(_context, "experience", return_value=data), \
                patch.object(_context, "resolve", return_value=owned) as read:
            await _summary.ensure(self.ctx, self.rec)
            read.assert_called_once_with(self.ctx, ref)
            message = self.api.requests[0]["messages"][1]["content"]
            self.assertIn("exec 1/0 failed\nOBSERVED-MARKER", message)
            self.assertIn("query 0/1: INPUT-RESULT", message)
            self.assertLess(message.index("OBSERVED-MARKER"), message.index("INPUT-RESULT"))
            self.assertNotIn("HIDDEN-TAIL", message)
            self.assertNotIn(hidden, message)
            cached = copy.deepcopy(self.saved())
            self.assertNotIn("OBSERVED-MARKER", str(cached))
            restored = SimpleNamespace(api=self.api, cfg=copy.deepcopy(self.ctx.cfg))
            await _summary.ensure(restored, self.rec)
            self.assertEqual(len(self.api.requests), 1)
            with patch.dict(_contract.section("summary"), effects="[Changed outcome heading]"):
                self.assertNotEqual(_summary.identity(restored), cached["signature"])
                await _summary.ensure(restored, self.rec)
                self.assertIn("[Changed outcome heading]", self.api.requests[-1]["messages"][1]["content"])
                self.assertEqual(len(self.api.requests), 2)

    async def test_schema_and_native_calls_share_memory_and_summary_material(self):
        ops = [dict(name="archive", arguments=dict(number=1, offset=n)) for n in (20, 0)]
        calls = [dict(function=op) for op in ops]
        self.turn.update(operation="batch", tool_calls=calls, observations={
            str(i): dict(operation="archive", invocation=f"1/{i}", ok=(i == 0))
            for i in range(len(ops))})
        self.turn["messages"][-1].update(content="", tool_calls=calls)
        expected = _context.digests_from(self.ctx, None, self.turn, parts(self.turn))
        self.turn.update(decision_mode="json_schema")
        self.turn["messages"][-1].update(content=json.dumps(dict(calls=ops)), tool_calls=[])
        original = copy.deepcopy(self.turn)
        raw = _context.digests_from(self.ctx, None, self.turn, parts(self.turn))
        self.assertEqual(raw, expected)
        self.assertTrue(raw["calls_only"])
        self.assertEqual(raw["output"], "Decision: archive(number=1, offset=20) / archive(number=1, offset=0)\n"
                         "Receipts: archive 1/0 ok, archive 1/1 failed")
        self.api.reply = "invalid"
        await _summary.ensure(self.ctx, self.rec, {})
        self.assertIn(raw["output"], self.api.requests[0]["messages"][1]["content"])
        self.assertNotIn('"calls"', self.api.requests[0]["messages"][1]["content"])
        docs = _recall.memory_documents(self.ctx, self.rec, [self.turn], "exchange", {})
        self.assertTrue(docs["practice/1/output/digest/0"]["origin"]["calls_only"])
        self.assertEqual(self.turn, original)

    def test_decode_only_the_accepted_schema_envelope_once(self):
        literal = '{"reply":"literal data"}'
        for mode, public in [("native", literal), ("json_schema", json.dumps(dict(reply=literal))),
                             ("json_schema", "unwrapped answer")]:
            item = dict(plain_turn(1, public), decision_mode=mode)
            digest = _context.digests_from(self.ctx, None, item, parts(item))
            self.assertEqual(digest["output"], "Decision: " + (literal if public != "unwrapped answer" else public))
            self.assertFalse(digest["calls_only"])
            item["status"] = "rejected"
            self.assertEqual(_context.digests_from(self.ctx, None, item, parts(item))["output"], "")

    async def test_projection_change_rebuilds_cached_summary_without_a_new_practice(self):
        await _summary.ensure(self.ctx, self.rec, {})
        original = self.saved()["signature"]
        self.saved()["signature"] = "prior-projection"
        self.saved()["rows"]["1"]["outcome"] = "stale"
        self.assertEqual(_summary.read_rows(self.ctx, "ticket-1"), {})
        await _summary.ensure(self.ctx, self.rec, {})
        self.assertEqual(self.saved()["signature"], original)
        self.assertNotEqual(self.saved()["rows"]["1"]["outcome"], "stale")
        self.assertEqual(len(self.api.requests), 2)

    async def test_restart_does_not_serially_resummarize_history_or_replay_a_failure_queue(self):
        self.log.turns = {str(n): plain_turn(n, reply=f"Original {n}") for n in range(1, 328)}
        self.api.rows["agent/logs", "summaries/ticket-1.yaml"] = dict(
            signature="retired", generation=0, revision=self.log.revision,
            rows={number: dict(durable=True, outcome="STALE") for number in self.log.turns})
        self.api.reply = lambda _: dict(ok=False, code="offline")
        trace = {}
        with _recall.query_batch():
            rows = await _recall.summary_snapshot(self.ctx, self.rec, trace)
            self.assertIs(rows, await _recall.summary_snapshot(self.ctx, self.rec, {}))
        self.counts(trace, generated=0, failed=1)
        self.assertEqual((trace["summaries"]["practice"], trace["summaries"]["pending"]), (327, 327))
        self.assertNotIn("STALE", str(rows))
        docs = _recall.memory_documents(self.ctx, self.rec, self.log.turns.values(), "output", {}, summaries=rows)
        self.assertEqual(len(docs), 327)
        for number in self.log.turns:
            self.assertEqual(docs[f"practice/{number}/output/digest/0"]["text"], "Decision: Original " + number)
        self.api.reply = '{"durable":true,"task":"Recovered","outcome":"Completed"}'
        self.log.turns["328"] = plain_turn(328, rev=2)
        self.log.revision += 1
        await _summary.ensure(self.ctx, self.rec, trace)
        self.assertEqual((trace["summaries"]["practice"], trace["summaries"]["pending"]), (328, 327))
        self.assertEqual(self.saved()["pending"][-1], "327")
        await _summary.ensure(self.ctx, self.rec, trace)
        self.assertEqual((trace["summaries"]["practice"], trace["summaries"]["pending"]), (326, 326))
        self.assertEqual(self.saved()["rows"]["326"]["refreshed_at_revision"], 2)
        self.assertEqual(len(self.api.requests), 3)
        snapshot = copy.deepcopy(self.saved())
        with _journal.private_archive({}, vectors={}):
            await _summary.ensure(self.ctx, dict(id="branch", practices=list(self.log.turns.values())), trace)
            self.assertEqual(trace["summaries"]["practice"], 328)
            self.assertEqual(trace["summaries"]["pending"], 327)
        self.assertEqual(snapshot, self.saved())

    async def test_same_revision_uses_the_concurrent_summary_snapshot_and_never_rewinds_it(self):
        original = self.api.call
        def race(name, payload, caller=None):
            if name == "store.cas":
                winner = copy.deepcopy(payload["value"])
                winner["rows"]["1"]["outcome"] = "Winning snapshot"
                winner["generation"] = 42
                self.api.rows["agent/logs", "summaries/ticket-1.yaml"] = winner
                return dict(ok=False, conflict=True, current=winner)
            return original(name, payload, caller)

        trace = {}
        with patch.object(self.api, "call", race):
            rows = await _summary.ensure(self.ctx, self.rec, trace)
        self.assertEqual(rows["1"]["outcome"], "Winning snapshot")
        self.assertTrue(trace["summaries"]["concurrent"])
        self.assertEqual(trace["summaries"]["generation"], 42)
        self.saved()["revision"] += 1
        newer = copy.deepcopy(self.saved())
        with self.assertRaises(_recall.graph.Gap):
            await _summary.ensure(self.ctx, self.rec, {})
        self.assertEqual(self.saved(), newer)
        self.assertEqual(len(self.api.requests), 1)

    async def test_concurrent_backfill_survives_a_new_completion_but_not_a_rewritten_source(self):
        self.log.turns["2"] = plain_turn(2)
        self.api.reply = lambda _: dict(ok=False, code="offline")
        await _summary.ensure(self.ctx, self.rec)
        self.log.turns["2"] = plain_turn(2, reply="Changed", rev=2)
        self.log.turns["3"] = plain_turn(3, rev=2)
        self.log.revision = 2
        self.api.reply = '{"durable":true,"task":"New completion","outcome":"Third"}'
        original = self.api.call

        def race(name, payload, caller=None):
            if name == "store.cas" and self.saved()["pending"]:
                # Two independent listings just finished the older revision.
                self.saved().update(pending=[], rows={
                    number: dict(hash="earlier", durable=False, task="", outcome="",
                                 profile="pc", generated_at="earlier", refreshed_at_revision=1)
                    for number in ("1", "2")})
            return original(name, payload, caller)

        trace = {}
        with patch.object(self.api, "call", race):
            rows = await _summary.ensure(self.ctx, self.rec, trace)
        self.assertEqual(self.saved()["pending"], ["2"])
        self.assertEqual(set(rows), {"1", "3"})
        self.assertFalse(rows["1"]["durable"])
        self.assertEqual(rows["3"]["outcome"], "Third")
        self.assertTrue(trace["summaries"]["concurrent"])
        self.assertEqual(len(self.api.requests), 2)

    async def test_model_summary_replaces_only_output_and_is_cached(self):
        raw = _context.digests_from(self.ctx, None, self.turn, parts(self.turn))
        self.assertEqual(raw["input"], "Input: Write marker K-1 into marker.txt")
        self.assertTrue(raw["calls_only"])
        self.assertFalse(raw["summarized"])
        trace = {}
        await _summary.ensure(self.ctx, self.rec, trace)
        self.counts(trace)
        self.assertEqual(len(self.api.requests), 1)
        payload = self.api.requests[0]
        self.assertEqual(payload["llm_profile"], "pc")
        schema = payload["response_format"]["json_schema"]["schema"]
        self.assertEqual(payload["response_format"]["type"], "json_schema")
        self.assertEqual(set(schema["required"]), {"durable", "task", "outcome"})
        system, user = [message["content"] for message in payload["messages"]]
        self.assertIn("You decide its relevance", system)
        self.assertNotIn("routine", system)
        self.assertNotIn("$chars", system)
        self.assertIn("Practice 1 (done):", user)
        self.assertIn("[Task context]", user)
        self.assertIn("[Model reply or submitted action and any recorded receipt status]", user)
        self.assertIn("exec(command=ls)", user)
        self.assertIn("Receipts: exec 1/0 ok", user)
        self.assertEqual(self.saved()["revision"], 1)
        row = self.saved()["rows"]["1"]
        self.assertTrue(row["durable"])
        self.assertEqual(row["task"], "Write marker K-1 into marker.txt")
        self.assertEqual(row["outcome"], "marker.txt created containing K-1.")
        summary = _context.digests_from(self.ctx, "ticket-1", self.turn, parts(self.turn))
        self.assertEqual(summary["input"], "Input: Write marker K-1 into marker.txt")
        self.assertEqual(summary["output"], "Task: Write marker K-1 into marker.txt\nOutcome: marker.txt created containing K-1.")
        self.assertFalse(summary["calls_only"])
        self.assertTrue(summary["summarized"])
        docs = _recall.memory_documents(self.ctx, self.rec, [self.turn], "exchange", {})
        self.assertEqual(docs["practice/1/output/digest/0"]["text"], summary["output"])
        await _summary.ensure(self.ctx, self.rec, trace)
        self.counts(trace, generated=0, cached=1)
        self.assertEqual(len(self.api.requests), 1)

    async def test_durable_false_ignores_model_text_and_drops_output(self):
        self.api.reply = '{"durable": false, "task": "exec ls", "outcome": "created marker.txt"}'
        trace = {}
        await _summary.ensure(self.ctx, self.rec, trace)
        self.counts(trace)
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

    async def test_model_decides_whether_to_keep_plain_reply_too(self):
        follow = plain_turn(2)
        self.log.turns = {"2": follow}
        self.log.revision = 1
        self.api.reply = lambda payload: {"ok": True, "content": '{"durable": false, "task": "", "outcome": ""}'}
        await _summary.ensure(self.ctx, self.rec, {})
        result = _context.digests_from(self.ctx, "ticket-1", follow, parts(follow))
        self.assertEqual(result["output"], "")
        self.assertEqual(follow["messages"][1]["content"], "K-1")
        self.assertFalse(result["calls_only"])
        self.assertTrue(result["summarized"])
        self.api.reply = '{"durable": true, "task": "Return the marker", "outcome": "Answered K-1."}'
        self.log.turns = {"3": plain_turn(3, rev=2)}
        self.log.revision = 2
        await _summary.ensure(self.ctx, self.rec, {})
        third = self.log.turns["3"]
        summarized = _context.digests_from(self.ctx, "ticket-1", third, parts(third))
        self.assertEqual(summarized["output"], "Task: Return the marker\nOutcome: Answered K-1.")
        self.assertEqual(summarized["input"], "Input: Return the marker.")

    async def test_only_changed_material_is_resummarized(self):
        await _summary.ensure(self.ctx, self.rec, {})
        second = turn(2, "Write marker K-2 into marker.txt", rev=2)
        self.log.turns["2"] = second
        self.log.revision = 2
        trace = {}
        await _summary.ensure(self.ctx, self.rec, trace)
        self.counts(trace, cached=1)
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
        self.counts(trace, generated=0, failed=1)
        row = self.saved()["rows"]["1"]
        self.assertEqual(row["error"], "unavailable")
        result = _context.digests_from(self.ctx, "ticket-1", self.turn, parts(self.turn))
        self.assertFalse(result["summarized"])
        self.assertEqual(result["input"], "Input: Write marker K-1 into marker.txt")
        self.assertTrue(result["calls_only"])
        self.api.reply = '{"durable": true, "task": "", "outcome":"Checked."}'
        await _summary.ensure(self.ctx, self.rec, trace)
        self.counts(trace)
        self.assertEqual(self.saved()["rows"]["1"]["outcome"], "Checked.")
        self.assertNotIn("fallback", trace["summaries"])
        self.assertEqual(len(self.api.requests), 2)

    async def test_stale_hash_is_not_trusted(self):
        await _summary.ensure(self.ctx, self.rec, {})
        changed = turn(1, "Different request entirely")
        result = _context.digests_from(self.ctx, "ticket-1", changed, parts(changed))
        self.assertFalse(result["summarized"])
        self.assertIn("Different request entirely", result["input"])

    async def test_parse_requires_explicit_model_decision_and_preserves_literals(self):
        self.assertEqual(_summary.parse(self.ctx, '{"durable": true, "task": "a", "outcome": "b"}', 260),
                         (True, "a", "b"))
        self.assertEqual(_summary.parse(self.ctx, '{"durable": false, "task": "x", "outcome": "y"}', 260),
                         (False, "", ""))
        self.assertEqual(_summary.parse(self.ctx, '{"durable": true, "task": "(none)", "outcome": "done"}', 260),
                         (True, "(none)", "done"))
        for malformed in ('{"task": "x", "outcome": "y"}', '{"durable":"false","task":"","outcome":"value"}',
                          'Wrote marker.txt for the user.', '{}', '{"durable":true,"task":"","outcome":""}'):
            self.assertIsNone(_summary.parse(self.ctx, malformed, 260))
        self.assertEqual(_summary.parse(self.ctx, '{"durable":true,"task":"keep it short","outcome":"ok"}', 8)[1],
                         "keep it…")

    async def test_empty_task_still_keeps_author_input(self):
        self.api.reply = '{"durable": true, "task": "", "outcome": "listed files only."}'
        await _summary.ensure(self.ctx, self.rec, {})
        result = _context.digests_from(self.ctx, "ticket-1", self.turn, parts(self.turn))
        self.assertEqual(result["input"], "Input: Write marker K-1 into marker.txt")
        self.assertEqual(result["output"], "Outcome: listed files only.")
        self.assertTrue(result["summarized"])
        self.assertFalse(result["calls_only"])
        self.assertTrue(self.api.requests[0]["messages"][1]["content"].startswith("Practice 1 (done):"))

    async def test_misleading_summary_does_not_rewrite_a_user_turn_or_look_like_a_receipt(self):
        self.api.reply = '{"durable":true,"task":"Rewrite K-9","outcome":"Delivered K-9"}'
        self.rec["practices"] = type("Turns", (list,), {"log": self.log})([self.turn])
        trace = {}
        await _recall.browse_memory(self.ctx, self.rec, {}, "exchange", trace)
        first, second = trace["ranking"]
        self.assertEqual(first["origin"], "user_input")
        self.assertIn("K-1", first["text"])
        self.assertNotIn("K-9", first["text"])
        self.assertEqual(second["origin"], "model_summary")
        self.assertEqual(second["source_origin"], "user_input")
        self.assertIn("Delivered K-9", second["text"])
        self.assertIn("summarized_at", second)
        first["cosine"] = second["cosine"] = 1
        leads = _recall.prior_user_leads(self.ctx, [dict(turn=1, practice=1, user="K-1"), dict(user="next")], trace)
        self.assertNotIn("K-9", leads[0]["user"])
        hits = [_context.candidate(self.ctx, row, trace) for row in trace["ranking"]]
        messages = [{}, {"content": "Current input"}]
        _context.memory_quotes(dict(memories=hits), {}, messages, [])
        self.assertIn("model_summary by pc", messages[1]["content"])
        self.assertIn("K-1", messages[1]["content"])
        self.assertIn("K-9", messages[1]["content"])
        self.assertNotIn("tool_record", hits[0])
        self.assertEqual(hits[1]["tool_record"], "Submitted: exec · Tool receipts: exec 1/0 ok")
        self.assertNotIn("status", hits[1])
        self.assertIn(hits[1]["tool_record"], messages[1]["content"])
        self.assertNotIn(hits[1]["tool_record"], second["text"])

    async def test_continuation_summary_labels_the_record_not_the_origin_of_the_assignment(self):
        for kind in ("resume", "retry"):
            current = turn(2, text="Original user request")
            current.update(input_kind=kind, previous_in_frame=1, observations={
                "2/0": dict(operation="exec", invocation="2/0", ok=True)})
            raw = parts(current)["input"]["messages.0.user"]
            current["input_map"] = dict(message_parts={"messages.0.user": [dict(kind="input", length=len(raw))]})
            rec = dict(id=kind, practices=[current])
            with self.subTest(kind=kind), _journal.private_archive({}, vectors={}):
                trace = {}
                await _recall.browse_memory(self.ctx, rec, {}, "exchange", trace)
                row, = trace["ranking"]
                self.assertEqual(row["source_origin"], "model_output")
                self.assertIn("Original user request", self.api.requests[-1]["messages"][1]["content"])
                match = _context.candidate(self.ctx, row, trace)
                messages = [{}, {"content": "Next input"}]
                _context.memory_quotes(dict(memories=[match]), {}, messages, [])
                text = messages[1]["content"]
                self.assertIn("source record model_output · model claim", text)
                self.assertNotIn("input from model_output", text)
                self.assertIn("Tool receipts: exec 2/0 ok", text)

    async def test_automatic_quotes_expand_authored_input_and_label_unexecuted_claim(self):
        original = "Header\n" + ("x" * _recall.policy.recall.digest_chars) + "\n  final instructions"
        prior = plain_turn(1, "Already saved")
        prior["messages"][0]["content"] = original
        rec = dict(id="private", project="P", ticket="T", practices=[prior])
        self.api.reply = '{"durable":true,"task":"Save","outcome":"Invented receipt"}'
        async def scores(ctx, query, documents, scope, trace):
            self.assertNotIn("final instructions", documents["practice/1/input/digest/0"]["text"])
            return {key: 1.0 for key in documents}
        with _journal.private_archive({}, vectors={}), patch.object(_recall, "settings", return_value=True), \
                patch.object(_recall, "score_documents", scores):
            hits = await _recall.active_memory(self.ctx, rec, dict(practice_id=2), "previous")
        first, second = _context.ordered_quotes(hits)
        self.assertEqual(first["text"], original)
        self.assertEqual(second["text"], "Already saved")
        self.assertEqual(second["origin"], "model_output")
        self.assertEqual(second["tool_record"], "Submitted: none recorded · Tool receipts: none recorded")
        messages = [{}, {"content": "Next input"}]
        _context.memory_quotes(dict(memories=hits), {}, messages, [])
        self.assertNotIn("Invented receipt", messages[1]["content"])
        self.assertIn(">   final instructions", messages[1]["content"])

    def test_only_small_authoritative_receipts_are_attached_after_selection(self):
        ref = dict(digest="fixture", chars=len("Found A"))
        batch = {"3/1": dict(name="exec", ref=ref),
                 "3/2": dict(name="archive", ref=ref),
                 "3/3": dict(name="exec", ref=dict(ref, chars=_recall.policy.recall.summary_receipt_chars+1)),
                 "3/4": dict(name="exec", text="Claim")}
        prior = dict(observations=batch)
        with patch.object(_context, "resolve", return_value="Found A") as read:
            quotes = list(_context.observation_quotes(self.ctx, prior))
            read.assert_called_once_with(self.ctx, ref)
            self.assertEqual(quotes, [dict(receipt="exec 3/1 unknown", invocation="3/1", text="Found A")])
            self.assertEqual(list(_context.observation_quotes(self.ctx, prior)), quotes)
        hit = dict(number=3, view="output", part="digest", offset=0,
                   origin="model_output", text="exec()", observation_quotes=quotes)
        messages = [{}, dict(content="Task")]
        _context.memory_quotes(dict(memories=[hit]), {}, messages, [])
        self.assertIn("[Recorded tool observation · exec 3/1 unknown]\n> Found A", messages[1]["content"])

    async def test_one_sided_match_still_carries_its_own_observation_once(self):
        prior = turn(1)
        prior["observations"]["1"]["ref"] = dict(digest="fixture", chars=len("File A"))
        rec = dict(id="private", project="P", ticket="T", practices=[prior])
        for sides in (["input"], ["output"], ["input", "output"], ["output", "input"]):
            async def ranked(ctx, rec, filters, view, trace):
                trace["ranking"] = [dict(number=1, view=side, part="digest", offset=0, text=side,
                                         origin="user_input" if side == "input" else "model_output")
                                    for side in sides]
            with patch.object(_recall, "settings", return_value=True), patch.object(
                    _recall, "search_memory", ranked), patch.object(_context, "resolve", return_value="File A"):
                hits = await _recall.active_memory(self.ctx, rec, dict(practice_id=2), "query")
            self.assertEqual(len(hits), len(sides))
            self.assertEqual(hits[0]["observation_quotes"][0]["text"], "File A")
            messages = [{}, dict(content="Next")]
            _context.memory_quotes(dict(memories=hits), {}, messages, [])
            self.assertEqual(messages[1]["content"].count("File A"), 1)

    async def test_memory_skips_indexed_and_returning_sources_before_binding_and_filling(self):
        prior = turn(1)
        ref = dict(digest="fixture", chars=len("OWNED"))
        prior["observations"] = {"1/0": dict(number=1, name="exec", ok=False, ref=ref)}
        rec = dict(id="s", practices=[prior, plain_turn(2, "OLDER"), plain_turn(3, "RETURNED")])
        history = dict(turns=[dict(practice=1, text="Earlier")])
        async def search(ctx, rec, filters, view, trace):
            trace["ranking"] = [
                dict(rank=1, number=1, view="input", part="digest", text="earlier", origin="user_input"),
                dict(rank=2, number=3, view="output", part="digest", text="returned", origin="model_output"),
                dict(rank=3, number=1, view="output", part="digest", status="done", calls_only=True,
                     text="submitted", origin="model_output"),
                dict(rank=4, number=2, view="output", part="digest", text="older", origin="model_output")]
        config = SimpleNamespace(recall=SimpleNamespace(**dict(_recall.policy.recall.values(), memory=2)))
        with patch.object(_recall, "settings", return_value=True), patch.object(_recall, "policy", config), \
                patch.object(_recall, "search_memory", search), patch.object(_context, "resolve", return_value="OWNED"):
            for fresh in (history, {}):
                current = dict(practice_id=4)
                with patch.object(_recall, "conversation_index", AsyncMock(return_value=fresh)):
                    _, kept = await _recall.prior_context(self.ctx, rec, current, "q", "q",
                                                        parts=[dict(kind="done", number=3)], retained=history)
                self.assertEqual([row["rank"] for row in kept], [3, 4], current)
                self.assertEqual(kept[0]["observation_quotes"], [
                    dict(invocation="1/0", receipt="exec 1/0 failed", text="OWNED")])
                self.assertIn("exec 1/0 failed", kept[0]["tool_record"])
                self.assertEqual(current["memory_lookup"]["selected"], 2)
                self.assertEqual([row.get("excluded") for row in current["memory_lookup"]["candidates"]],
                                 ["conversation_index", "returning_batch", None, None])
            visible = [dict(kind="result", number=3, invocation="3/0"),
                       dict(kind="evidence", number=1, invocation="1/0")]
            hits = await _recall.active_memory(self.ctx, rec, dict(practice_id=4), "q", parts=visible)
            self.assertFalse(any(hit.get("observation_quotes") for hit in hits))
            self.assertFalse(any(hit["number"] == 3 for hit in hits))

    async def test_fork_summary_pairs_only_the_originating_calls_and_receipts_with_its_claim(self):
        submitted = [dict(function=dict(name=name, arguments={})) for name in ("context", "exec", "publish")]
        self.turn.update(decision_mode="json_schema", tool_calls=submitted,
                         observations={"1/0": dict(operation="context.status", invocation="1/0", ok=True),
                                       "1/1": dict(name="exec", invocation="1/1", ok=False, text="RAW-BODY")})
        self.turn["messages"][-1].update(content='{"note_responses":{"1":"NOTE-REPLY"},"calls":[]}', tool_calls=[])
        rec = dict(id="private", project="P", ticket="T", practices=[self.turn])
        trace = dict(collection="practices")
        current = dict(practice_id=2, previous_in_frame=1)
        query = "practice/1/output/digest/0"
        with _journal.private_archive({}, vectors={}):
            await _recall.search_memory(self.ctx, rec, dict(query=query), "output", trace)
            row, = trace["ranking"]
            manual = _context.candidate(self.ctx, row, trace)
            self.assertEqual(manual["tool_record"], "Submitted: context, exec, publish · "
                             "Tool receipts: context.status 1/0 ok, exec 1/1 failed")
            self.assertNotIn("publish 1/2", manual["tool_record"])
            self.assertNotIn("RAW-BODY", str(manual))
            material = self.api.requests[0]["messages"][1]["content"]
            self.assertNotIn("NOTE-REPLY", material)
            self.assertNotIn("RAW-BODY", material)
            self.assertIn("context.status 1/0 ok, exec 1/1 failed", material)
            recorded = _recall.read_archive(self.ctx, rec, dict(number=1, part="digest", view="output"))
            self.assertEqual(recorded["tool_record"], manual["tool_record"])
            self.assertEqual(recorded["text"], manual["text"])
            async def scores(ctx, query_text, documents, scope, trace):
                self.assertEqual(documents[query]["text"], manual["text"])
                self.assertNotIn("Tool receipts", documents[query]["text"])
                return {query: 1.0}
            with patch.object(_recall, "settings", return_value=True), patch.object(_recall, "score_documents", scores):
                hits = await _recall.active_memory(self.ctx, rec, current, "assignment")
            self.assertEqual(len(hits), 1, current)
            messages = [dict(role="system"), dict(role="user", content="Current input")]
            mapped = []
            _context.memory_quotes(dict(memories=hits), current, messages, mapped)
            text = messages[1]["content"]
            self.assertEqual(text.count(manual["tool_record"]), 1)
            self.assertNotIn("done", text)
            self.assertNotIn("> Outcome:", text)
            self.assertIn("model decision", text)
            self.assertIn("publish()", text)
            self.assertEqual(text[mapped[0]["length"]:], "Current input")
            self.assertEqual(len(self.api.requests), 1)
            shown = [dict(index=1, **{k: v for k, v in hits[0].items() if k != "text"})]
            _inputs.check_memory_records(shown, messages, dict(parts=mapped))
            messages[1]["content"] = text.replace("exec 1/1 failed", "exec 1/1 ok")
            with self.assertRaisesRegex(ValueError, "tool record"):
                _inputs.check_memory_records(shown, messages, dict(parts=mapped))

    async def test_missing_receipt_unknown_status_and_legacy_snapshot_are_distinct(self):
        self.turn["observations"].clear()
        record = _content.tool_record
        self.assertEqual(record(self.turn), "Submitted: exec · Tool receipts: none recorded")
        self.assertEqual(record(plain_turn(1)), "Submitted: none recorded · Tool receipts: none recorded")
        self.turn["observations"]["1/0"] = dict(operation="exec", invocation="1/0")
        self.assertIn("exec 1/0 unknown", record(self.turn))
        legacy = dict(number=1, origin="model_summary", part="digest", view="output", text="old claim")
        hit = _context.candidate(self.ctx, legacy, dict(collection="practices"))
        self.assertEqual(hit["tool_record"], "Tool record unavailable")

    async def test_failed_and_invalid_are_retryable_and_valid_negative_is_cached(self):
        self.api.reply = "no durable field"
        await _summary.ensure(self.ctx, self.rec, {})
        self.assertEqual(self.saved()["rows"]["1"]["error"], "unavailable")
        self.api.reply = lambda p: dict(ok=True, content='{"durable":false,"task":"","outcome":""}',
                                        usage=dict(prompt_tokens=48, completion_tokens=11))
        trace = {}
        await _summary.ensure(self.ctx, self.rec, trace)
        self.assertEqual(trace["summaries"]["reported_usage"], [dict(prompt_tokens=48, completion_tokens=11)])
        await _summary.ensure(self.ctx, self.rec, trace)
        self.counts(trace, generated=0, cached=1)
        self.assertEqual(len(self.api.requests), 2)

    async def test_prompt_profile_and_parameters_change_cache_without_journal_growth(self):
        cfg = self.ctx.cfg["llm"] = dict(profiles=dict(pc=dict(model="first", api_key="dummy-secret")))
        await _summary.ensure(self.ctx, self.rec, {})
        original = self.saved()["signature"]
        self.assertNotIn("dummy-secret", str(self.saved()))
        cfg["profiles"]["pc"]["model"] = "second"
        await _summary.ensure(self.ctx, self.rec, {})
        self.assertNotEqual(original, self.saved()["signature"])
        summary = _contract.section("summary")
        with patch.dict(summary, user=summary["user"] + "\nNew template"):
            await _summary.ensure(self.ctx, self.rec, {})
            self.assertTrue(self.api.requests[-1]["messages"][1]["content"].endswith("New template"))
        self.assertEqual(len(self.api.requests), 3)

    async def test_receipt_templates_invalidate_summary_and_memory_identity_without_journal_changes(self):
        self.turn["observations"].update({"other": dict(ok=False), "pending": dict()})
        original = copy.deepcopy(self.turn["observations"])
        await _summary.ensure(self.ctx, self.rec, {})
        signature = self.saved()["signature"]
        labels = _contract.section("memory_labels")
        with patch.dict(labels, receipt="<$status $invocation $name>"):
            self.assertNotEqual(signature, _summary.identity(self.ctx))
            self.assertEqual(_summary.read_rows(self.ctx, "ticket-1"), {})
            await _summary.ensure(self.ctx, self.rec, {})
            self.assertIn("<ok 1/0 exec>", self.api.requests[-1]["messages"][1]["content"])
            self.assertEqual(self.saved()["signature"], _summary.identity(self.ctx))
            with patch.dict(labels, success="yes", failure="no", unknown="na", unnamed_tool="action"):
                await _summary.ensure(self.ctx, self.rec, {})
                self.assertIn("<yes 1/0 exec>, <no other action>, <na pending action>",
                              self.api.requests[-1]["messages"][1]["content"])
        self.assertEqual(len(self.api.requests), 3)
        self.assertEqual(self.turn["observations"], original)
        self.ctx.cfg["todos"].clear()
        baseline = _summary.identity(self.ctx)
        for name in labels:
            with self.subTest(name=name), patch.dict(labels, {name: labels[name] + "!"}):
                self.assertNotEqual(_summary.identity(self.ctx), baseline)

    async def test_managed_pc_route_reuses_summaries_but_thinking_changes_do_not(self):
        config = dict(model="same", base_url="local", timeout=3)
        efforts = {"same": True}
        self.ctx.cfg.update(pc_route="local", llm=dict(profiles=dict(pc=config), ollama_reasoning_effort=efforts))
        await _summary.ensure(self.ctx, self.rec, {})
        self.ctx.cfg["pc_route"] = "relay"
        config.update(base_url="forwarded", timeout=6)
        trace = {}
        await _summary.ensure(self.ctx, self.rec, trace)
        self.counts(trace, generated=0, cached=1)
        self.assertEqual(config["base_url"], "forwarded")
        efforts["same"] = False
        await _summary.ensure(self.ctx, self.rec, trace)
        self.counts(trace, generated=1)
        self.assertEqual(len(self.api.requests), 2)

    async def test_private_branch_never_writes_shared_summaries(self):
        shared = copy.deepcopy(self.api.rows)
        rec = dict(id="branch", practices=[self.turn])
        vectors = {}
        for round_id in range(2):
            with _journal.private_archive({}, vectors=vectors):
                trace = {}
                await _recall.browse_memory(self.ctx, rec, {}, "exchange", trace)
                self.assertEqual(trace["ranking"][-1]["origin"], "model_summary")
                self.assertEqual(trace["summaries"]["cached"], round_id)
        self.assertEqual(len(self.api.requests), 1)
        self.assertEqual(self.api.rows, shared)


    async def test_conversation_index_and_memory_dedupe_by_record_and_source_not_text(self):
        history = dict(count=1, turns=[dict(turn=1, practice=3, text="same words", cosine=.9)])
        quotes = [
            dict(number=3, view="input", origin="user_input", text="same words", scope="root"),
            dict(number=3, view="output", origin="model_output", text="same words", scope="root"),
            dict(number=4, view="input", origin="user_input", text="same words", scope="root"),
            dict(number=3, view="input", origin="model_summary", text="same words", scope="root"),
        ]
        turn = dict(practice_id=5)
        async def search(ctx, rec, filters, view, trace):
            trace["ranking"] = [dict(row, part="digest", offset=0) for row in quotes]
        with patch.object(_recall, "conversation_index", AsyncMock(return_value=history)), \
                patch.object(_recall, "settings", return_value=True), patch.object(_recall, "search_memory", search):
            got_history, kept = await _recall.prior_context(self.ctx, dict(id="s", practices=[turn]), turn, "q", "q")
        self.assertIs(got_history, history)
        self.assertEqual([row["origin"] + "@" + str(row["number"]) for row in kept],
                         ["model_output@3", "user_input@4", "model_summary@3"])
        self.assertEqual(turn["memory_lookup"]["indexed_removed"], 1)


if __name__ == "__main__":
    unittest.main()
