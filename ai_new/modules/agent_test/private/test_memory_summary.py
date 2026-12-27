"""Exercise model-written practice summaries, their cache and deterministic fallback."""
import asyncio
import copy
import hashlib
import json
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from ai_new.modules.agent_test.private._prompt_fixture import read_archive, bind_case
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
        self.selections = []
        self.choose = lambda numbers: numbers
        self.reply = '{"task": "Write marker K-1 into marker.txt", "outcome": "marker.txt created containing K-1."}'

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
        if name == "codec.json_encode":
            return {"ok": True, "text": json.dumps(payload["value"])}
        if name == "codec.digest":
            return {"ok": True, "hex": hashlib.sha256(payload["text"].encode("utf-8")).hexdigest()}
        raise AssertionError(name)

    async def acall(self, name, payload, caller=None):
        if name == "llm.input_size":
            return dict(ok=True, input_tokens=1000, capacity=16384)
        assert name == "llm.chat"
        spec = payload.get("response_format", {}).get("json_schema", {})
        if spec.get("name") == "memory_selection":
            self.selections.append(payload)
            numbers = spec["schema"]["properties"]["selected"]["items"]["enum"]
            return dict(ok=True, finish="stop", content=json.dumps(
                dict(requested_capability="Fixture assignment", selected=self.choose(numbers))))
        self.requests.append(payload)
        if callable(self.reply):
            return self.reply(payload)
        return {"ok": True, "finish": "stop", "content": self.reply}


def map_turn(item):
    raw = parts(item)["input"]["messages.1.user"]
    item["input_map"] = dict(parts=[dict(kind="input", prefix=len("[User input]\n"),
                                        suffix=len("\n[End of User input]"), length=len(raw))])
    return item


def turn(number, text="Write marker K-1 into marker.txt", rev=1):
    return map_turn(dict(practice_id=number, status="done", input_ref=f"source/{number}", _rev=rev,
                messages=[dict(role="user", content=text),
                          dict(role="assistant", content="", tool_calls=[dict(
                              function=dict(name="exec", arguments='{"command": "ls"}'))])],
                observations={"1": dict(operation="exec", invocation="1/0", ok=True)}))


def plain_turn(number, reply="K-1", rev=1):
    return map_turn(dict(practice_id=number, status="done", input_ref=f"source/{number}", _rev=rev,
                messages=[dict(role="user", content="Return the marker."),
                          dict(role="assistant", content=reply)]))


def parts(item):
    return {"input": {"messages.1.user": f"[User input]\n{item['messages'][0]['content']}\n[End of User input]"},
            "output": {}}


class MemorySummaryTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        self.api = Api()
        selector = dict(enabled=True, profile="pc", think=False)
        self.ctx = SimpleNamespace(cfg=dict(todos=dict(summary_profile="pc", recall_selector=selector)), api=self.api)
        self.turn = turn(1)
        self.log = Log({"1": self.turn})
        self.rec = Rec(id="sess", practices=SimpleNamespace(log=self.log))
        self.enterContext(patch.object(
            _context, "experience",
            lambda ctx, sid, item: {"input": {}, "output": {}} if item.get("_empty") else parts(item)))

    def saved(self):
        return self.api.rows[("agent/logs", "summaries/ticket-1.yaml")]

    def test_private_archive_requires_an_owner_and_isolates_identical_bodies(self):
        with self.assertRaises(_context.graph.Gap):
            _context.archive(self.ctx, "receipt")
        refs = []
        for _ in range(2):
            texts = {}
            owner = str(uuid.uuid4())
            with _journal.private_archive(texts, archive_id=owner):
                ref = _context.archive(self.ctx, "receipt")
                self.assertEqual(ref["archive_id"], owner)
                self.assertEqual(_context.resolve(self.ctx, ref), "receipt")
                self.assertEqual(texts, {f"context/{owner}/{ref['digest']}.json": "receipt"})
                refs.append(ref)
        self.assertEqual(refs[0]["digest"], refs[1]["digest"])
        self.assertNotEqual(*map(_context.source_path, refs))
        with self.assertRaises(_context.graph.Gap):
            _context.resolve(self.ctx, dict(digest=refs[0]["digest"]))
        self.assertFalse(self.api.rows)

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
                 dict(kind="result", length=len(receipt), name="example", invocation="1/a", ok=True, prefix=0),
                 dict(kind="input", length=len(task), prefix=0)]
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
        self.api.reply = '{"task":"Read","outcome":"Observed a marker","excerpts":[]}'
        prior, hidden = "INPUT-RESULT", "HISTORICAL-CLAIM"
        owned = "OBSERVED-MARKER " + "x" * _recall.policy.recall.summary_receipt_chars + " HIDDEN-TAIL"
        ref = dict(digest="receipt", chars=len(owned))
        self.turn.update(observations={
            "1/0": dict(number=1, name="exec", ok=True, ref=ref),
            "1/1": dict(number=1, name="context", operation="context.read", ok=True, ref=ref),
        }, input_map=dict(parts=[
            dict(kind="result", name="session_recall", invocation="0/0", ok=True, length=len(hidden), prefix=0),
            dict(kind="result", name="query", invocation="0/1", ok=True, length=len(prior), prefix=0)]))
        data = dict(input={"messages.1.user": hidden + prior})
        with patch.object(_context, "experience", return_value=data), \
                patch.object(_context, "resolve", return_value=owned) as read:
            await _summary.ensure(self.ctx, self.rec)
            read.assert_called_once_with(self.ctx, ref)
            message = self.api.requests[0]["messages"][1]["content"]
            self.assertIn("exec 1/0 ok\nOBSERVED-MARKER", message)
            self.assertIn("query 0/1 ok\nINPUT-RESULT", message)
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
        self.assertEqual(raw["output"], "Decision: archive / archive\n"
                         "Receipts: archive 1/0 ok, archive 1/1 failed")
        self.api.reply = "invalid"
        await _summary.ensure(self.ctx, self.rec, {})
        text = self.api.requests[0]["messages"][1]["content"]
        self.assertIn(raw["decision"], text)
        self.assertEqual(text.count("archive 1/0 ok"), 1)
        self.assertEqual(text.count("archive 1/1 failed"), 1)
        self.assertNotIn('"calls"', self.api.requests[0]["messages"][1]["content"])
        docs = _recall.memory_documents(self.ctx, self.rec, [self.turn], "exchange", {})
        self.assertTrue(docs["practice/1/output/digest/0"]["origin"]["calls_only"])
        self.assertEqual(self.turn, original)

    async def test_summary_shows_one_status_per_invocation_and_keeps_equal_bodies(self):
        self.api.reply = '{"task":"Read","outcome":"Repeated output","excerpts":[]}'
        raw = json.dumps(dict(code=0, out="Equal body"))
        source = dict(name="exec", ok=True, number=1, ref=dict(digest="receipt", chars=len(raw)))
        self.turn["observations"] = {
            "a": dict(source, invocation="1/0"),
            "alias": dict(source, invocation="1/0"),
            "b": dict(source, invocation="1/1"),
            "c": dict(name="exec", invocation="1/2", ok=False, process_code=12),
        }
        with patch.object(_context, "resolve", return_value=raw):
            await _summary.ensure(self.ctx, self.rec)
        user = self.api.requests[0]["messages"][1]["content"]
        for key in ("1/0", "1/1"):
            status = f"exec {key} ok · exit status 0"
            self.assertEqual(user.count(status), 1)
            self.assertIn(status + "\nEqual body", user)
        self.assertEqual(user.count("Equal body"), 2)
        self.assertEqual(user.count("exec 1/2 failed · exit status 12"), 1)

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

    async def test_restart_does_not_serially_resummarize_history_or_replay_a_failure_queue(self):
        self.log.turns = {str(n): plain_turn(n, reply=f"Original {n}") for n in range(1, 328)}
        self.api.rows["agent/logs", "summaries/ticket-1.yaml"] = dict(
            signature="retired", generation=0, revision=self.log.revision,
            rows={number: dict(task="Prior task", outcome="STALE") for number in self.log.turns})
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
        self.api.reply = '{"task":"Recovered","outcome":"Completed"}'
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

    async def test_summary_backlog_advances_during_continuous_completions_in_journal_and_fork(self):
        async def exercise(rec, label, saved):
            # Each row gives the latest practice, dispatched practice and remaining queue.
            schedule = [
                (1, 1, [1]), (2, 2, [1]), (3, 1, [3, 1]),
                (5, 5, [3, 1, 4]), (6, 3, [1, 4, 6]), (7, 7, [1, 4, 6]),
                (8, 1, [4, 6, 8, 1]), (9, 9, [4, 6, 8, 1]), (10, 4, [6, 8, 1, 10]),
                (10, 6, [8, 1, 10]), (11, 11, [8, 1, 10]), (12, 8, [1, 10, 12]),
                (13, 13, [1, 10, 12]), (14, 1, [10, 12, 14]),
            ]
            practices = []
            for revision, (latest, issued, pending) in enumerate(schedule, 1):
                for n in range(len(practices) + 1, latest + 1):
                    practices.append(plain_turn(n, reply=f"{label}-source-{n}", rev=revision))
                if rec is self.rec:
                    self.log.turns = {str(t["practice_id"]): t for t in practices}
                    self.log.revision = revision
                else:
                    rec["practices"] = practices
                self.api.reply = (lambda _: dict(ok=False)) if issued == 1 and latest < 14 else json.dumps(
                    dict(task=label, outcome=f"{label}-summary-{issued}"))
                trace = {}
                count = len(self.api.requests)
                with _recall.query_batch():
                    rows = await _recall.summary_snapshot(self.ctx, rec, trace)
                    self.assertIs(await _recall.summary_snapshot(self.ctx, rec, {}), rows)
                self.assertEqual(len(self.api.requests), count + 1)
                self.assertEqual(trace["summaries"]["practice"], issued, (label, revision))
                self.assertIn(f"{label}-source-{issued}", self.api.requests[-1]["messages"][1]["content"])
                self.assertEqual(saved()["pending"], list(map(str, pending)), (label, revision))
                self.assertEqual(trace["summaries"]["pending"], len(pending))
                docs = _recall.memory_documents(self.ctx, rec, practices, "output", {}, summaries=rows)
                for n in range(1, latest + 1):
                    doc = docs[f"practice/{n}/output/digest/0"]
                    self.assertIn(f"{label}-source-{n}", doc["retrieval"])
                    self.assertNotIn("Decision:", doc["retrieval"])
                    if n in pending:
                        self.assertEqual(doc["retrieval"], f"{label}-source-{n}")
                    else:
                        self.assertIn(f"{label}-summary-{n}", doc["text"])

        await exercise(self.rec, "live", self.saved)
        original = copy.deepcopy(self.saved())
        private = {}
        with _journal.private_archive({}, vectors=private):
            await exercise(dict(id=self.rec["id"]), "fork", lambda: private["summary", self.rec["id"]])
        self.assertEqual(self.saved(), original)

    async def test_concurrent_summary_snapshots_share_only_with_their_own_journal_or_fork(self):
        labels = ("JOURNAL-A", "JOURNAL-B", "FORK-A", "FORK-B")
        calls, active = [], set()
        overlap = []

        async def compress(name, payload, caller=None):
            self.assertEqual(name, "llm.chat")
            text = payload["messages"][1]["content"]
            label, = [source for source in labels if source in text]
            calls.append(label)
            active.add(label)
            overlap.append(len(active))
            await asyncio.sleep(0)
            active.remove(label)
            return dict(ok=True, finish="stop", content=json.dumps(dict(task="Result", outcome=label)))

        async def lookup(rec, label):
            rows, repeated = await asyncio.gather(*[_recall.summary_snapshot(self.ctx, rec, {}) for _ in range(2)])
            self.assertIs(rows, repeated)
            self.assertEqual(rows["1"]["outcome"], label, "A shared lookup returned another source's summary")
            return rows["1"]["outcome"], _summary.read_rows(self.ctx, _summary.uid_for(rec))["1"]["outcome"]

        async def source(label):
            item = plain_turn(1, label)
            if label.startswith("FORK"):
                vectors = {}
                with _journal.private_archive({}, archive_id=str(uuid.uuid4()), vectors=vectors):
                    pair = await lookup(dict(id="same-session", practices=[item]), label)
                saved = vectors["summary", "same-session"]
            else:
                log = Log({"1": item})
                log.uid = label
                pair = await lookup(dict(id="same-session", practices=SimpleNamespace(log=log)), label)
                saved = self.api.rows["agent/logs", _summary.store_path(label)]
            return (*pair, saved["rows"]["1"]["outcome"])

        with patch.object(self.api, "acall", compress), _recall.query_batch():
            received = await asyncio.gather(*(source(label) for label in labels))
        self.assertEqual(received, [(label, label, label) for label in labels])
        self.assertCountEqual(calls, labels)
        self.assertGreater(max(overlap), 1)

    async def test_concurrent_failure_preserves_the_rotated_queue_on_a_new_revision(self):
        self.log.turns = {str(i): plain_turn(i) for i in (1, 2, 3)}
        self.api.reply = lambda _: dict(ok=False)
        await _summary.ensure(self.ctx, self.rec)
        base = copy.deepcopy(self.saved())
        self.assertEqual(base["pending"], ["2", "1", "3"])
        await _summary.ensure(self.ctx, self.rec)
        competing = copy.deepcopy(self.saved())
        self.assertEqual(competing["pending"], ["1", "3", "2"])
        self.api.rows["agent/logs", "summaries/ticket-1.yaml"] = base
        original = self.api.call

        def race(name, payload, caller=None):
            if name == "store.cas" and self.saved() == base:
                self.api.rows["agent/logs", "summaries/ticket-1.yaml"] = competing
            return original(name, payload, caller)

        self.log.turns["4"] = plain_turn(4, rev=2)
        self.log.revision = 2
        self.api.reply = '{"task":"New","outcome":"Fourth"}'
        trace = {}
        with patch.object(self.api, "call", race):
            await _summary.ensure(self.ctx, self.rec, trace)
        self.assertTrue(trace["summaries"]["concurrent"])
        self.assertEqual(self.saved()["pending"], ["1", "3", "2"])
        self.assertEqual(self.saved()["rows"]["2"], competing["rows"]["2"])
        self.log.turns["5"] = plain_turn(5, rev=3)
        self.log.revision = 3
        self.api.reply = '{"task":"Older","outcome":"First"}'
        await _summary.ensure(self.ctx, self.rec, trace)
        self.assertEqual(trace["summaries"]["practice"], 1)
        self.assertEqual(self.saved()["pending"], ["3", "2", "5"])
        self.assertEqual(len(self.api.requests), 4)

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
        self.api.reply = '{"task":"New completion","outcome":"Third"}'
        original = self.api.call

        def race(name, payload, caller=None):
            if name == "store.cas" and self.saved()["pending"]:
                # Two independent listings just finished the older revision.
                self.saved().update(pending=[], rows={
                    number: dict(hash="earlier", task="Earlier", outcome="Saved",
                                 profile="pc", generated_at="earlier", refreshed_at_revision=1)
                    for number in ("1", "2")})
            return original(name, payload, caller)

        trace = {}
        with patch.object(self.api, "call", race):
            rows = await _summary.ensure(self.ctx, self.rec, trace)
        self.assertEqual(self.saved()["pending"], ["2"])
        self.assertEqual(set(rows), {"1", "3"})
        self.assertEqual(rows["1"]["outcome"], "Saved")
        self.assertEqual(rows["3"]["outcome"], "Third")
        self.assertTrue(trace["summaries"]["concurrent"])
        self.assertEqual(len(self.api.requests), 2)

    async def test_compression_augments_one_output_without_changing_the_decision_or_call_status(self):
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
        self.assertEqual(schema, dict(type="object", properties=dict(task=dict(type="string"),
                                      outcome=dict(type="string")), required=["task", "outcome"],
                                      additionalProperties=False))
        system, user = [message["content"] for message in payload["messages"]]
        self.assertIn("Compress this practice", system)
        self.assertNotIn("relevance", system)
        self.assertNotIn("$chars", system)
        self.assertIn("Practice 1 (done):", user)
        self.assertIn("[Task context]", user)
        self.assertIn("[Model reply or submitted names]", user)
        self.assertIn("Decision: exec", user)
        self.assertNotIn("command=ls", user)
        self.assertIn("[Results of calls issued by this practice]\nexec 1/0 ok", user)
        self.assertEqual(user.count("exec 1/0 ok"), 1)
        self.assertEqual(self.saved()["revision"], 1)
        row = self.saved()["rows"]["1"]
        self.assertEqual(set(row), {"hash", "task", "outcome", "profile", "generated_at"})
        self.assertEqual(row["task"], "Write marker K-1 into marker.txt")
        self.assertEqual(row["outcome"], "marker.txt created containing K-1.")
        summary = _context.digests_from(self.ctx, "ticket-1", self.turn, parts(self.turn))
        self.assertEqual(summary["input"], "Input: Write marker K-1 into marker.txt")
        self.assertEqual(summary["summary"], "Task: Write marker K-1 into marker.txt\nOutcome: marker.txt created containing K-1.")
        self.assertEqual(summary["output"], raw["output"])
        self.assertTrue(summary["calls_only"])
        self.assertTrue(summary["summarized"])
        docs = _recall.memory_documents(self.ctx, self.rec, [self.turn], "exchange", {})
        self.assertEqual(len(docs), 2)
        output = docs["practice/1/output/digest/0"]
        self.assertEqual(output["text"], summary["summary"])
        self.assertEqual(output["retrieval"], "exec ok")
        self.assertTrue(output["origin"]["calls_only"])
        await _summary.ensure(self.ctx, self.rec, trace)
        self.counts(trace, generated=0, cached=1)
        self.assertEqual(len(self.api.requests), 1)

    async def test_blank_unavailable_and_oversized_responses_preserve_every_call_and_status(self):
        self.log.turns = {}
        for i in range(1, 11):
            current = turn(i)
            current.update(_empty=True, previous_in_frame=i - 1, observations={})
            calls = current["messages"][-1]["tool_calls"] = []
            for slot in range(2 if i <= 8 else 1):
                marker = f"source-{i}-{slot}"
                calls.append(dict(function=dict(name="exec", arguments=dict(command=marker))))
                current["observations"][f"{i}/{slot}"] = dict(number=i, operation="exec", ok=True)
            self.log.turns[str(i)] = current
        responses = [dict(ok=True, finish="stop", content='{"task":"  ","outcome":""}'),
                     dict(ok=True, finish="stop", content=json.dumps(
                         dict(task="Read", outcome="x" * (_summary.policy.recall.summary_chars + 1)))),
                     dict(ok=False, error="context length exceeded"),
                     dict(ok=False, usage="unavailable"),
                     dict(ok=True, finish="stop", content="invalid"), dict(ok=False, error="offline")]
        for i in range(10):
            self.api.reply = lambda _: responses[i % len(responses)]
            trace = {}
            rows = await _summary.ensure(self.ctx, self.rec, trace)
            self.assertEqual(trace["summaries"]["practice"], 10 - i)
            self.assertEqual(trace["summaries"]["pending"], 10)
            self.counts(trace, generated=0, failed=1)
            docs = _recall.memory_documents(self.ctx, self.rec, self.log.turns.values(), "exchange", {}, summaries=rows)
            self.assertEqual(len(docs), 10, "Expected one output per practice even without authored input")
            self.assertEqual(sum(doc["text"].count(" ok") for doc in docs.values()), 18)
            for number, current in self.log.turns.items():
                doc = docs[f"practice/{number}/output/digest/0"]
                self.assertEqual(doc["origin"]["origin"], "model_output")
                self.assertTrue(doc["origin"]["calls_only"])
                for invocation in current["observations"]:
                    self.assertNotIn("source-" + invocation.replace("/", "-"), str(doc))
                    self.assertIn(f"exec {invocation} ok", doc["text"])

    async def test_summary_cannot_create_an_output_without_a_recorded_decision_or_receipt(self):
        self.turn.update(messages=self.turn["messages"][:1], observations={})
        await _summary.ensure(self.ctx, self.rec, {})
        docs = _recall.memory_documents(self.ctx, self.rec, [self.turn], "exchange", {})
        self.assertEqual(set(docs), {"practice/1/input/digest/0"})

    async def test_plain_reply_survives_blank_and_valid_summaries(self):
        follow = plain_turn(2)
        self.log.turns = {"2": follow}
        self.log.revision = 1
        self.api.reply = '{"task": "", "outcome": ""}'
        await _summary.ensure(self.ctx, self.rec, {})
        result = _context.digests_from(self.ctx, "ticket-1", follow, parts(follow))
        self.assertEqual(result["output"], "Decision: K-1")
        self.assertEqual(follow["messages"][1]["content"], "K-1")
        self.assertFalse(result["calls_only"])
        self.assertFalse(result["summarized"])
        self.api.reply = '{"task": "Return the marker", "outcome": "Answered K-1."}'
        await _summary.ensure(self.ctx, self.rec, {})
        summarized = _context.digests_from(self.ctx, "ticket-1", follow, parts(follow))
        self.assertEqual(summarized["output"], "Decision: K-1")
        self.assertEqual(summarized["summary"], "Task: Return the marker\nOutcome: Answered K-1.")
        self.assertEqual(summarized["input"], "Input: Return the marker.")

    async def test_only_changed_material_is_resummarized(self):
        await _summary.ensure(self.ctx, self.rec, {})
        untouched = copy.deepcopy(self.saved()["rows"]["1"])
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
        self.assertEqual(self.saved()["rows"]["1"], untouched)
        for request, marker in zip(self.api.requests, ("K-1", "K-2", "K-9"), strict=True):
            text = request["messages"][1]["content"]
            self.assertIn(marker, text)
            for other in {"K-1", "K-2", "K-9"} - {marker}:
                self.assertNotIn(other, text)

    async def test_missing_summary_profile_keeps_digest(self):
        self.ctx.cfg = dict(todos={})
        await _summary.ensure(self.ctx, self.rec, {})
        self.assertEqual(self.api.requests, [])
        result = _context.digests_from(self.ctx, "ticket-1", self.turn, parts(self.turn))
        self.assertFalse(result["summarized"])
        self.assertEqual(result["input"], "Input: Write marker K-1 into marker.txt")

    async def test_failed_model_falls_back_to_deterministic_digest(self):
        offline = lambda _: {"ok": False, "error": "offline"}
        usage = dict(prompt_tokens=48, completion_tokens=11)
        authored = "Input: Write marker K-1 into marker.txt"
        for reason, failure, task, outcome, summary in (
            (None, None, "", "listed files only.", "Outcome: listed files only."),
            ("provider_error", offline, "", "Checked.", "Outcome: Checked."),
            ("invalid_json", "missing object", "Inspect", "Files listed", "Task: Inspect\nOutcome: Files listed"),
        ):
            with self.subTest(initial_failure=reason):
                self.api.rows.clear()
                self.api.requests.clear()
                trace = {}
                if failure is not None:
                    self.api.reply = failure
                    await _summary.ensure(self.ctx, self.rec, trace)
                    self.counts(trace, generated=0, failed=1)
                    self.assertEqual(self.saved()["rows"]["1"]["error"], reason)
                    result = _context.digests_from(self.ctx, "ticket-1", self.turn, parts(self.turn))
                    self.assertFalse(result["summarized"])
                    self.assertEqual(result["input"], authored)
                    self.assertTrue(result["calls_only"])
                reply = json.dumps(dict(task=task, outcome=outcome))
                self.api.reply = reply
                if reason == "invalid_json":
                    self.api.reply = lambda _: dict(ok=True, finish="stop", content=reply, usage=usage)
                await _summary.ensure(self.ctx, self.rec, trace)
                self.counts(trace)
                self.assertEqual(self.saved()["rows"]["1"]["outcome"], outcome)
                self.assertNotIn("fallback", trace["summaries"])
                if reason == "invalid_json":
                    self.assertEqual(trace["summaries"]["reported_usage"], [usage])
                self.assertTrue(self.api.requests[-1]["messages"][1]["content"].startswith("Practice 1 (done):"))
                recovered = _context.digests_from(self.ctx, "ticket-1", self.turn, parts(self.turn))
                self.assertEqual(recovered["input"], authored)
                self.assertEqual(recovered["summary"], summary)
                self.assertIn("exec 1/0 ok", recovered["output"])
                self.assertTrue(recovered["summarized"])
                self.assertTrue(recovered["calls_only"])
                await _summary.ensure(self.ctx, self.rec, trace)
                self.counts(trace, generated=0, cached=1)
                self.assertEqual(len(self.api.requests), 1 if failure is None else 2)

    async def test_stale_hash_is_not_trusted(self):
        await _summary.ensure(self.ctx, self.rec, {})
        changed = turn(1, "Different request entirely")
        result = _context.digests_from(self.ctx, "ticket-1", changed, parts(changed))
        self.assertFalse(result["summarized"])
        self.assertIn("Different request entirely", result["input"])

    async def test_only_complete_public_json_can_replace_a_pending_summary(self):
        from ai_new.modules.agent_common.llm.private import _client

        def response(finish="stop", calls=None):
            message = dict(thinking="PRIVATE-CHANNEL", content='{"task":"Q","outcome":"UNVERIFIED"}', tool_calls=calls)
            return _client._ollama([dict(done=True, done_reason=finish, message=message,
                                         prompt_eval_count=21, eval_count=7)])

        stopped = response()
        rejected = [
            ("length", response("length"), "incomplete_response"),
            ("no finish", response(None), "incomplete_response"),
            ("mixed call", response(calls=[dict(function=dict(name="exec", arguments={}))]), "incomplete_response"),
            ("malformed calls", dict(stopped, tool_calls={}), "incomplete_response"),
            ("no success flag", dict(stopped, ok=None), "invalid_provider_response"),
            ("non-boolean flag", dict(stopped, ok="false"), "invalid_provider_response"),
            ("failed", dict(stopped, ok=False, error="PRIVATE-ERROR"), "provider_error"),
            ("duplicate", dict(stopped, content='{"task":"Q","outcome":"absent","outcome":"stored"}'), "invalid_json"),
            ("escaped duplicate", dict(stopped, content=r'{"task":"Q","t\u0061sk":"R","outcome":"x"}'), "invalid_json"),
            ("fenced", dict(stopped, content="```json\n" + stopped["content"] + "\n```"), "invalid_json"),
            ("extra field", dict(stopped, content='{"task":"Q","outcome":"x","extra":false}'), "invalid_summary"),
            ("wrong type", dict(stopped, content='{"task":null,"outcome":"value"}'), "invalid_summary"),
            ("blank", dict(stopped, content='{"task":" ","outcome":""}'), "invalid_summary"),
            ("tag in task", dict(stopped, content='{"task":"<THINK>PRIVATE-A","outcome":"x"}'), "invalid_summary"),
            ("escaped close", dict(stopped, content=r'{"task":"Q","outcome":"PRIVATE-B\u003c/think>"}'), "invalid_summary"),
        ]
        usage = dict(prompt_tokens=21, completion_tokens=7, total_tokens=28)
        for label, reply, reason in rejected:
            with self.subTest(label=label):
                self.api.rows.clear()
                self.api.reply = lambda _: reply
                trace, events = {}, []
                with _journal.record_recall(dict(recall_events=events)):
                    rows = await _summary.ensure(self.ctx, self.rec, trace)
                self.counts(trace, generated=0, failed=1)
                self.assertEqual(trace["summaries"]["reason"], reason)
                self.assertEqual(trace["summaries"]["reported_usage"], [usage])
                self.assertEqual(events, [dict(source="summary", state="failed", usage=usage)])
                self.assertEqual(self.saved()["pending"], ["1"])
                self.assertEqual(set(rows["1"]), {"hash", "error"})
                self.assertEqual(rows["1"]["error"], reason)
                docs = _recall.memory_documents(self.ctx, self.rec, [self.turn], "exchange", {})
                self.assertIn("Write marker K-1", docs["practice/1/input/digest/0"]["text"])
                output = docs["practice/1/output/digest/0"]
                self.assertEqual(output["text"], "Decision: exec\nReceipts: exec 1/0 ok")
                self.assertEqual(output["retrieval"], "exec ok")
                self.assertNotIn("PRIVATE-", str((trace, events, self.saved(), docs)))
        self.api.reply = lambda _: dict(stopped, content='{"task":"(none)","outcome":"Claimed success"}',
                                        wire=dict(response="PRIVATE-CHANNEL"))
        with _journal.record_recall(dict(recall_events=events)):
            rows = await _summary.ensure(self.ctx, self.rec, trace)
        self.counts(trace)
        self.assertEqual(events[-1], dict(source="summary", state="answered", usage=usage))
        self.assertEqual(self.saved()["pending"], [])
        self.assertEqual((rows["1"]["task"], rows["1"]["outcome"]), ("(none)", "Claimed success"))
        self.assertNotIn("PRIVATE-", str((trace, events, self.saved())))

    async def test_oversized_fields_reject_the_entire_compression_until_an_in_range_retry(self):
        limit = _summary.policy.recall.summary_chars
        fields = dict(task="T" * limit, outcome="O" * limit)
        for field, extra in (("task", "x"), ("outcome", " "), ("outcome", "x")):
            with self.subTest(field=field, extra=extra):
                self.api.reply = json.dumps({**fields, field: fields[field] + extra})
                trace = {}
                rows = await _summary.ensure(self.ctx, self.rec, trace)
                self.counts(trace, generated=0, failed=1)
                self.assertEqual(self.saved()["pending"], ["1"])
                self.assertEqual(set(rows["1"]), {"hash", "error"})
                docs = _recall.memory_documents(self.ctx, self.rec, [self.turn], "output", {}, summaries=rows)
                doc, = docs.values()
                self.assertEqual(doc["retrieval"], "exec ok")
                self.assertEqual(doc["text"], "Decision: exec\nReceipts: exec 1/0 ok")
        self.api.reply = json.dumps(fields)
        rows = await _summary.ensure(self.ctx, self.rec, trace)
        self.counts(trace)
        self.assertEqual(self.saved()["pending"], [])
        self.assertEqual({key: rows["1"][key] for key in fields}, fields)
        docs = _recall.memory_documents(self.ctx, self.rec, [self.turn], "output", {}, summaries=rows)
        recovered, = docs.values()
        self.assertEqual(recovered["retrieval"], doc["retrieval"])
        self.assertEqual(recovered["text"], _summary.describe(**fields))

    async def test_misleading_summary_does_not_rewrite_a_user_turn_or_look_like_a_receipt(self):
        self.api.reply = '{"task":"Rewrite K-9","outcome":"Delivered K-9"}'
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
        self.assertEqual(hits[1]["recorded_decision"], "Decision: exec")
        self.assertNotIn("status", hits[1])
        self.assertIn(hits[1]["tool_record"], messages[1]["content"])
        self.assertNotIn(hits[1]["tool_record"], second["text"])

    async def test_continuation_summary_labels_the_record_not_the_origin_of_the_assignment(self):
        for kind in ("resume", "retry"):
            current = turn(2, text="Original user request")
            current.update(input_kind=kind, previous_in_frame=1, observations={
                "2/0": dict(operation="exec", invocation="2/0", ok=True)})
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
        map_turn(prior)
        rec = dict(id="private", project="P", ticket="T", practices=[prior])
        self.api.reply = '{"task":"Save","outcome":"Invented receipt"}'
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

    async def selected_output(self, source, *, current=None, returning=()):
        rec = dict(id="private", project="P", ticket="T", practices=[source])
        if current is None:
            current = dict(practice_id=2, previous_in_frame=1)
        indexed = []

        async def scores(ctx, query, documents, scope, trace):
            indexed.extend(doc["retrieval"] for doc in documents.values())
            return {key: 1.0 for key in documents}

        with patch.object(_recall, "settings", return_value=True), patch.object(_recall, "score_documents", scores):
            batch = [dict(kind="evidence", invocation=key) for key in returning]
            hits = await _recall.active_memory(self.ctx, rec, current, "What happened?", parts=batch)
        self.assertEqual(len(hits), 1, current)
        hit, = hits
        messages = [dict(role="system"), dict(role="user", content="Current task")]
        mapped = []
        _context.memory_quotes(dict(memories=hits), current, messages, mapped)
        shown = [dict(index=1, **{k: v for k, v in hit.items() if k not in ("text", "summary_outcome")})]
        _inputs.check_memory_records(shown, messages, dict(parts=mapped))
        return rec, indexed, self.api.selections[-1]["messages"][0]["content"], messages[1]["content"]

    async def test_freeform_tool_claim_stays_in_explicit_reads_and_private_generation_diagnostics(self):
        self.ctx.cfg.update(pc_route="local", llm=dict(profiles=dict(pc=dict(model="fixture", api_key="PRIVATE"))))
        self.ctx.cfg["todos"]["summary_think"] = False
        reply = json.dumps(dict(task="Invented task", outcome="Invented conclusion", excerpts=[]))
        self.api.reply = lambda _: dict(ok=True, finish="stop", content=reply, thinking="PRIVATE")
        prior = turn(1, "Compare the source records")
        current = dict(practice_id=2, previous_in_frame=1)
        vectors = {}
        with _journal.private_archive({}, vectors=vectors, archive_id=str(uuid.uuid4())):
            data = json.dumps(dict(code=0, out="Unrelated response", err="PRIVATE"))
            ref = _context.archive(self.ctx, data)
            prior["observations"] = {"1/0": dict(name="exec", process=True, ok=True, ref=ref)}
            rec, indexed, selector, user = await self.selected_output(prior, current=current)
            audit = current["memory_lookup"]["summaries"]
            self.assertEqual(audit["practice"], 1)
            self.assertEqual(audit["request"], self.api.requests[0])
            self.assertEqual(audit["response"], reply)
            self.assertFalse(audit["request"]["local_think"])
            self.assertEqual([m["role"] for m in audit["request"]["messages"]], ["system", "user"])
            self.assertIn("exec 1/0 ok · exit status 0\nUnrelated response", audit["request"]["messages"][1]["content"])
            self.assertNotIn("PRIVATE", str(audit))
            self.assertEqual(indexed, ["exec ok exit status 0"])
            self.assertIn("exec 1/0 ok", selector)
            self.assertIn('archive(number=1, view="output", part="1/0")', user)
            self.assertNotIn("Invented", selector + user)
            self.assertNotIn("Unrelated response", str((vectors, indexed, selector, user)))
            _, again, prompt, quoted = await self.selected_output(prior, current=current)
            self.assertEqual((again, prompt, quoted), (indexed, selector, user))
            self.assertNotIn("request", current["memory_lookup"]["summaries"])
            self.assertNotIn("response", current["memory_lookup"]["summaries"])
            self.assertEqual(len(self.api.requests), 1)
            trace = dict(collection="practices")
            await _recall.browse_memory(self.ctx, rec, {}, "output", trace)
            manual = _context.candidate(self.ctx, trace["ranking"][0], trace)
            self.assertEqual(manual["origin"], "model_summary")
            self.assertIn("Invented conclusion", manual["text"])
            self.assertIn("exec 1/0 ok", manual["tool_record"])
            self.assertEqual(read_archive(self.ctx, rec, dict(number=1, view="output", part="1/0"))["text"], data)
        self.assertFalse(self.api.rows)

    async def test_receipt_excerpts_bind_separate_passages_and_preserve_each_invocation(self):
        prior = turn(1)
        choices = [dict(invocation="1/0", text="North  wing"), dict(invocation="1/0", text="East\nhall"),
                   dict(invocation="1/1", text="South $profile"), dict(invocation="1/1", text="North  wing")]
        self.api.reply = json.dumps(dict(task="Search", outcome="An interpretation", excerpts=choices))
        with _journal.private_archive({}, vectors={}, archive_id=str(uuid.uuid4())):
            def result(text):
                raw = json.dumps(dict(code=0, out=text))
                return dict(name="exec", ok=True, ref=_context.archive(self.ctx, raw))

            prior["observations"] = {"1/0": result("North  wing and another room. East\nhall"),
                                     "1/1": result("South $profile. North  wing"),
                                     "1/2": result(""), "1/3": dict(result("Failed"), ok=False),
                                     "1/4": dict(result("Old"), name="archive")}
            rec, indexed, selector, user = await self.selected_output(prior)
            schema = self.api.requests[0]["response_format"]["json_schema"]["schema"]
            self.assertEqual(schema["required"], ["task", "outcome", "excerpts"])
            self.assertEqual(schema["properties"]["excerpts"]["items"]["properties"]["invocation"]["enum"],
                             ["1/0", "1/1"])
            self.assertIn("North  wing\nEast\nhall\nSouth $profile\nNorth  wing", indexed[0])
            self.assertIn("exec 1/2 ok", user)
            self.assertIn("exec 1/3 failed", user)
            self.assertNotIn("archive 1/4 ok", user)
            self.assertNotIn("another room", selector + user + indexed[0])
            self.assertNotIn("An interpretation", selector + user + indexed[0])
            for choice in choices:
                self.assertIn('Receipt ' + choice["invocation"] + ' · excerpt selected by pc · ' +
                              json.dumps(choice["text"]), user)
            self.assertIn(json.dumps(choices, separators=(",", ":")), selector)
            cached = _summary.read_rows(self.ctx, rec["id"])
            self.assertNotIn("North", str(cached))
            self.assertEqual([row["invocation"] for row in cached["1"]["excerpts"]],
                             [choice["invocation"] for choice in choices])
            with patch.dict(_contract.section("recall"), memory_result_excerpt="Slice $invocation ($profile) $text"):
                _, _, selector, user = await self.selected_output(prior, returning=["1/0"])
            self.assertIn('Slice 1/1 (pc) "South $profile"', user)
            for text in (selector, user):
                self.assertNotIn("1/0", text)
                self.assertNotIn("East", text)
                self.assertIn("South $profile", text)
            self.assertEqual(len(self.api.requests), 1)
            corrupt = copy.deepcopy(cached)
            # A shifted excerpt still exists in the same body but was never selected.
            corrupt["1"]["excerpts"][0]["start"] += 1
            docs = _recall.memory_documents(self.ctx, rec, [prior], "output", {}, summaries=corrupt)
            self.assertEqual(docs["practice/1/output/digest/0"]["origin"]["origin"], "model_output")
            self.assertNotIn("North", str(docs))
            prior["observations"]["1/0"] = result("Different source")
            docs = _recall.memory_documents(self.ctx, rec, [prior], "output", {}, summaries=cached)
            self.assertNotIn("North", str(docs))

    async def test_receipt_excerpts_reject_wrong_sources_and_text_outside_the_supplied_body(self):
        incoming = "Incoming evidence"
        self.turn.update(input_map=dict(parts=[dict(kind="result", name="exec", invocation="0/1", ok=True,
                                                    length=len(incoming), prefix=0)]))
        self.turn["messages"][-1]["content"] = "Unconfirmed commentary"
        task = dict(input={"messages.1.user": incoming})
        limit = _summary.policy.recall.summary_chars
        raw = "A  result\n" + ("x" * _summary.policy.recall.summary_receipt_chars) + " unseen tail"
        self.turn["observations"] = {"1/0": dict(name="exec", ok=True, ref=dict(digest="first", chars=len(raw))),
                                     "1/1": dict(name="exec", ok=True, ref=dict(digest="second", chars=6))}
        def quote(text, invocation="1/0"):
            return dict(invocation=invocation, text=text)

        with patch.object(_context, "experience", return_value=task), \
                patch.object(_context, "resolve", side_effect=lambda ctx, ref: raw if ref["digest"] == "first" else "Second"):
            for items in ([quote("Unconfirmed commentary")], [quote(incoming)], [quote(incoming, "0/1")],
                          [quote("Second")], [quote("A result")], [quote("unseen tail")], [quote("x…")],
                          [quote("A  result"), quote("A  result")], [quote("x" * limit), quote("A")],
                          [quote("  ")], [quote("<think>")], [quote(None)], [dict(extra="bad")], None):
                with self.subTest(items=items):
                    self.api.reply = json.dumps(dict(task="Task", outcome="Rejected claim", excerpts=items))
                    trace = {}
                    rows = await _summary.ensure(self.ctx, self.rec, trace)
                    self.counts(trace, generated=0, failed=1)
                    self.assertEqual(rows["1"]["error"], "invalid_excerpts")
                    self.assertEqual(self.saved()["pending"], ["1"])
                    self.assertNotIn("response", trace["summaries"])
                    self.assertNotIn("Rejected claim", str((trace, self.saved())))
            self.api.reply = json.dumps(dict(task="Task", outcome="", excerpts=[quote("x" * limit)]))
            rows = await _summary.ensure(self.ctx, self.rec, trace)
            self.counts(trace)
            self.assertEqual(self.saved()["pending"], [])
            self.assertEqual(rows["1"]["excerpts"][0]["length"], limit)
            self.assertIn(incoming, trace["summaries"]["request"]["messages"][1]["content"])
            self.assertNotIn("unseen tail", str(trace))
            with patch.dict(_contract.section("summary"), excerpts="Choose source passages within $chars."):
                await _summary.ensure(self.ctx, self.rec, trace)
                self.counts(trace)
                self.assertTrue(self.api.requests[-1]["messages"][0]["content"].endswith(
                    f"Choose source passages within {limit}."))

    def test_excerpt_sources_stop_at_the_visible_material_boundary(self):
        first, second = "First  result", "Second public result"
        receipt = dict(name="reader", ok=True)
        self.turn["observations"] = {"1/0": receipt, "1/1": receipt}
        effects = [dict(_content.receipt_fact(key, receipt, body), archived=True)
                   for key, body in (("1/0", first), ("1/1", second))]
        records = _content.digests(self.turn, parts(self.turn), _summary.policy.recall.digest_chars, effects=effects)
        def project(limit):
            sources = {}
            text = _content.material(self.turn, parts(self.turn), records, limit,
                                     _summary.policy.recall.summary_receipt_chars, effects, sources=sources)
            return text, sources

        full, sources = project(_summary.policy.recall.summary_material)
        self.assertEqual(sources["1/1"]["visible"], second)
        boundary = full.index(second)
        partial, sources = project(boundary + len("Second") + 1)
        self.assertTrue(partial.endswith("Second…"))
        self.assertEqual(sources["1/0"]["visible"], first)
        self.assertEqual(sources["1/1"]["visible"], "Second")
        for text in ("Second…", "Second public", "public result"):
            self.assertIsNone(_summary.bind_excerpts([dict(invocation="1/1", text=text)], sources))
        _, sources = project(boundary)
        self.assertEqual(list(sources), ["1/0"])
        self.assertIsNone(_summary.bind_excerpts([dict(invocation="1/0", text="First result")], sources))

    async def test_failed_launches_have_exact_receipt_addresses_without_commands_or_claims(self):
        prior = turn(1, text="Inspect the project.")
        calls = [dict(function=dict(name="exec", arguments=dict(argv=argv)))
                 for argv in (["probe one", "two"], ["probe", "one two"])]
        prior["messages"][-1].update(tool_calls=calls, content="Unverified claim")
        self.api.reply = '{"task":"Inspect","outcome":"Directory missing"}'
        bodies = [json.dumps(dict(ok=False, code="command_not_found", executable=call["function"]["arguments"]["argv"][0],
                                  error="RAW-ERROR", cwd="WORKSPACE")) for call in calls]
        with _journal.private_archive({}, vectors={}, archive_id=str(uuid.uuid4())):
            prior["observations"] = {f"1/{n}": dict(number=1, name="exec", invocation=f"1/{n}", process=True,
                                                     ok=False, ref=_context.archive(self.ctx, body))
                                     for n, body in enumerate(bodies)}
            rec, indexed, selector, user = await self.selected_output(prior)
            self.assertEqual(len(indexed), 1)
            for text in (user, selector, indexed[0], self.api.requests[0]["messages"][1]["content"]):
                self.assertEqual(text.count("No process started (command_not_found)"), 2, text)
                for token in ("probe", "argv", "RAW-ERROR", "WORKSPACE", "exit status"):
                    self.assertNotIn(token, text)
            self.assertNotIn("Directory missing", selector + user + indexed[0])
            self.assertNotIn("Unverified claim", selector + user + indexed[0])
            self.assertNotIn("Submitted:", user)
            for n, body in enumerate(bodies):
                self.assertIn(f'exec 1/{n} failed · No process started (command_not_found) · '
                              f'archive(number=1, view="output", part="1/{n}")', user)
                page = read_archive(self.ctx, rec, dict(number=1, view="output", part=f"1/{n}"))
                self.assertEqual(page["text"], body)
                self.assertEqual(page["origin"], "tool_receipt")
                self.assertNotIn("1/" + str(n), indexed[0])
            with self.assertRaises(_recall.graph.Gap):
                read_archive(self.ctx, rec, dict(number=1, view="output", part="2/0"))
            self.assertEqual(calls[0]["function"]["arguments"]["argv"], ["probe one", "two"])
            self.assertEqual(calls[1]["function"]["arguments"]["argv"], ["probe", "one two"])
            with patch.dict(_contract.section("memory_labels"), process_unstarted="UNSTARTED $code"):
                self.assertEqual(_content.process_result("command_not_found"), "UNSTARTED command_not_found")

    def test_failed_incoming_receipt_carries_only_recorded_facts_into_summary(self):
        raw = json.dumps(dict(ok=False, code="command_not_found", executable="PRIVATE", error="RAW-ERROR"))
        for kind in ("result", "evidence"):
            part = dict(kind=kind, number=1, invocation="1/0", name="exec", ok=False, prefix=0, length=len(raw))
            mapping = dict(message_parts={"messages.3.tool": [part]})
            current = dict(plain_turn(2), previous_in_frame=1, input_map=mapping)
            parts = dict(input={"messages.3.tool": raw})
            material = _summary.material(current, parts, _content.digests(current, parts, 500))
            self.assertIn("exec 1/0 failed · No process started (command_not_found)", material)
            self.assertNotIn("RAW-ERROR", material)
            self.assertNotIn("PRIVATE", material)

    async def test_history_read_with_native_text_is_only_available_to_explicit_inspection(self):
        for name, operation in (("archive", "archive"), ("memory", "memory.query"),
                                ("session_recall", "session_recall"), ("context", "context.read"),
                                ("context", "context.match")):
            with self.subTest(operation=operation), _journal.private_archive({}, vectors={}, archive_id=str(uuid.uuid4())):
                prior = plain_turn(1, "CLAIM alongside historical read")
                prior["messages"][-1]["tool_calls"] = [dict(function=dict(name=name, arguments={}))]
                receipt = dict(name=name, operation=operation, ok=True, invocation="1/0", number=1,
                               ref=_context.archive(self.ctx, "ARCHIVED BODY"))
                prior["observations"] = {"1/0": receipt}
                rec = dict(id="private", project="P", ticket="T", practices=[prior])
                async def scores(ctx, query, documents, scope, trace):
                    return {key: 1.0 for key in documents}
                self.api.selections.clear()
                with patch.object(_recall, "settings", return_value=True), patch.object(_recall, "score_documents", scores):
                    hits = await _recall.active_memory(self.ctx, rec, dict(practice_id=2), "Identify")
                self.assertEqual([(row["view"], row["text"]) for row in hits], [("input", "Return the marker.")])
                self.assertNotIn("CLAIM", str(self.api.selections))
                self.assertNotIn("ARCHIVED BODY", str(self.api.selections))
                self.assertIn(operation + " 1/0 ok", _content.tool_record(prior))
                self.assertEqual(_context.resolve(self.ctx, receipt["ref"]), "ARCHIVED BODY")
                prior["observations"]["1/1"] = dict(name="archive", ok=False, invocation="1/1", number=1)
                _, _, selector, user = await self.selected_output(prior)
                for text in (selector, user):
                    self.assertIn("archive 1/1 failed", text)
                    self.assertNotIn(operation + " 1/0 ok", text)
                    self.assertNotIn("CLAIM", text)

    async def test_publication_scope_survives_summary_selection_and_unknown_receipts_stay_unknown(self):
        self.api.reply = '{"task":"Write a file","outcome":"File created successfully","excerpts":[]}'
        for source in ("text", "lines", "workspace"):
            with self.subTest(source=source), _journal.private_archive({}, vectors={}, archive_id=str(uuid.uuid4())):
                prior = turn(1)
                public = dict(file="studio/Report  A.txt", source=source, location="Ticket Files", workspace_written=False)
                extra = dict(size=10, line_breaks=1, literal_backslash_n=2, note="two  spaces")
                body = json.dumps(dict(ok=True, **extra, **public))
                row = dict(name="publish", number=1, invocation="1/0", ok=True, ref=_context.archive(self.ctx, body),
                           **public)
                prior["observations"] = {"1/0": row, "alias": row, "1/1": dict(row, invocation="1/1")}
                _, indexed, selector, user = await self.selected_output(prior)
                material = self.api.requests[-1]["messages"][1]["content"]
                for invocation in ("1/0", "1/1"):
                    self.assertEqual(material.count("publish " + invocation + " ok"), 1)
                self.assertEqual(material.count(public["file"]), 2)
                self.assertNotIn("Report A.txt", material)
                self.assertEqual([json.loads(line) for line in material.splitlines() if line.startswith("{")],
                                 [extra, extra])
                self.assertNotIn("File created successfully", selector + user + indexed[0])
                for text in (material, indexed[0], selector, user):
                    self.assertIn("location Ticket Files", text)
                    self.assertIn("source " + source, text)
                    self.assertIn("This call did not write to the workspace.", text)
                self.assertEqual(_context.resolve(self.ctx, row["ref"]), body)
                stored = dict(name="publish", ok=True, file=public["file"])
                archived = _content.receipt_fact("1/0", stored, body)
                self.assertEqual(archived["receipt"], _content.receipt_fact("1/0", row)["receipt"])
                for item, raw in ((stored, None), (stored, json.dumps(dict(ok=True, file="other", source=source))),
                                  (dict(row, ok=False), body), (dict(row, outcome_unknown=True), body)):
                    label = _content.receipt_fact("1/0", item, raw)["receipt"]
                    self.assertNotIn("location", label)
                    self.assertNotIn("source", label)
                    self.assertNotIn("workspace", label)

    def test_successful_lookups_and_edits_keep_the_explicit_outcome(self):
        for name, body in (("ticket_read_doc", dict(scope="ticket", exists=False)),
                           ("ticket_read_doc", dict(scope="ticket", exists=True, matched=False)),
                           ("project_tool", dict(changed=False)), ("checklist", dict(saved=False))):
            row = dict(name=name, ok=True)
            for key, value in body.items():
                fields = _content.receipt_fact("1/0", row, json.dumps(body))
                for label in ("receipt", "retrieval"):
                    self.assertIn(f"{key} {str(value).lower()}", fields[label])
                    self.assertNotIn(key + " ", _content.receipt_fact("1/0", row)[label])

    def test_confirmed_publish_paths_have_reversible_distinct_receipt_labels(self):
        paths = ['Report  A.txt', 'Report A.txt', '  leading and trailing  ', 'a"b\nc\t.txt']
        for path in paths:
            facts = _content.receipt_fact("1/0", dict(name="publish", file=path, ok=True))
            for key in ("receipt", "retrieval"):
                self.assertEqual(json.loads(facts[key].split("file ", 1)[1]), path)

    async def test_success_summary_and_mixed_batch_keep_distinct_evidence(self):
        prior = turn(1)
        self.api.reply = json.dumps(dict(task="Inspect", outcome="Saw the marker",
                                         excerpts=[dict(invocation="1/0", text="A  marker")]))
        raw = json.dumps(dict(ok=True, code=0, out="RAW-STDOUT\nA  marker", err="HIDDEN-STDERR", cwd="WORKSPACE"))
        with _journal.private_archive({}, vectors={}, archive_id=str(uuid.uuid4())):
            prior["observations"] = {"1/0": dict(number=1, name="exec", invocation="1/0", process=True,
                                                ok=True, ref=_context.archive(self.ctx, raw))}
            _, indexed, selector, user = await self.selected_output(prior)
            self.assertIn("RAW-STDOUT", self.api.requests[-1]["messages"][1]["content"])
            self.assertIn('Receipt 1/0 · excerpt selected by pc · "A  marker"', user)
            self.assertIn('"receipt_excerpts":[{"invocation":"1/0","text":"A  marker"}]', selector)
            for text in (selector, user, indexed[0]):
                self.assertIn("A  marker", text)
                self.assertNotIn("Saw the marker", text)
                self.assertIn("exit status 0", text)
                self.assertNotIn("RAW-STDOUT", text)
            self.assertNotIn("HIDDEN-STDERR", str(self.api.requests))
            prior["observations"].update({"1/1": dict(number=1, name="publish", ok=False, outcome_unknown=True),
                                          "1/2": dict(number=1, name="exec", process=True, process_code=2, ok=False),
                                          "1/3": dict(number=1, name="publish", ok=True, file="report.txt")})
            _, _, selector, user = await self.selected_output(prior)
            label = 'publish 1/3 ok · file "report.txt"'
            self.assertIn(label, user)
            self.assertIn(json.dumps(label, ensure_ascii=False)[1:-1], selector)
            for text in (selector, user):
                self.assertIn("exec 1/0 ok · exit status 0", text)
                self.assertIn("publish 1/1 unknown", text)
                self.assertIn("exec 1/2 failed · exit status 2", text)
                self.assertNotIn("Saw the marker", text)
                self.assertIn("A  marker", text)

    async def test_long_reply_uses_attributed_outcome_and_preserves_the_source(self):
        original = "Original reply " * _recall.policy.recall.digest_chars
        prior = plain_turn(1, original)
        self.api.reply = '{"task":"Read","outcome":"Model reported a marker"}'
        with _journal.private_archive({}, vectors={}):
            _, _, selector, user = await self.selected_output(prior)
        self.assertIn("model_summary by pc · source record model_output · model claim", user)
        for text in (selector, user):
            self.assertIn("Model reported a marker", text)
            self.assertNotIn("Original reply", text)
        self.assertEqual(prior["messages"][-1]["content"], original)

    def test_large_body_stays_in_archive_and_process_status_remains_available(self):
        ref = dict(digest="fixture", chars=len("Found A"))
        batch = {"3/1": dict(name="exec", ref=ref),
                 "3/2": dict(name="archive", ok=True, ref=ref),
                 "3/3": dict(name="exec", ok=False, process=True, process_code=9, ref=dict(ref, chars=500000)),
                 "3/4": dict(name="exec", text="Claim"),
                 "3/5": dict(name="archive", ok=False, outcome_unknown=True)}
        prior = dict(observations=batch)
        with patch.object(_context, "resolve", return_value="Found A") as read:
            quotes = list(_context.receipt_facts(self.ctx, prior))
            read.assert_called_once_with(self.ctx, ref)
            self.assertEqual([q["receipt"] for q in quotes], [
                "exec 3/1 unknown", "exec 3/3 failed · exit status 9", "exec 3/4 unknown",
                "archive 3/5 unknown"])
            self.assertFalse(any(q["text"] for q in quotes))
            self.assertEqual([q["archived"] for q in quotes], [True, True, False, False])

    async def test_only_the_selected_output_carries_its_own_observation(self):
        ref = dict(digest="fixture", chars=len("File A"))
        for origin in ("user_input", "todo_assignment"):
            prior = turn(2)
            prior["observations"] = {"2/0": dict(number=2, name="exec", invocation="2/0", ok=True, ref=ref)}
            if origin == "todo_assignment":
                prior["caller"] = 1
                part = prior["input_map"]["parts"][0]
                length = len(prior["messages"][0]["content"])
                part.update(kind="assignment", number=1, authored=[dict(start=0, length=length)])
            rec = dict(id="private", project="P", ticket="T", practices=[plain_turn(1), prior])

            async def ranked(ctx, rec, filters, view, trace):
                trace["ranking"] = [dict(number=2, view=side, part="digest", offset=0, text=side,
                                         origin=origin if side == "input" else "model_output")
                                    for side in ("input", "output")]
            for selected in ([1], [2], [1, 2], [2, 1]):
                self.api.choose = lambda numbers: selected
                with self.subTest(origin=origin, selected=selected), patch.object(_recall, "settings", return_value=True), \
                        patch.object(_recall, "search_memory", ranked), \
                        patch.object(_context, "resolve", return_value="File A") as read:
                    hits = await _recall.active_memory(self.ctx, rec, dict(practice_id=3), "query")
                    self.assertEqual([hit["position"] for hit in hits], selected)
                    read.assert_called_once_with(self.ctx, ref)
                    for hit in hits:
                        if hit["view"] == "input":
                            self.assertEqual(hit["origin"], origin)
                            self.assertNotIn("observations", hit)
                            self.assertNotIn("tool_record", hit)
                        else:
                            self.assertIn("exec 2/0 ok", hit["tool_record"])
                            self.assertEqual(hit["observations"], ["2/0"])
                            self.assertIn('archive(number=2, view="output", part="2/0")', hit["tool_record"])
                    messages = [{}, dict(content="Next")]
                    _context.memory_quotes(dict(memories=hits), {}, messages, [])
                    text = messages[1]["content"]
                    self.assertEqual(text.count("exec 2/0 ok"), int(2 in selected))
                    self.assertNotIn("File A", text)
                    self.assertNotIn("command=ls", text)

    async def test_memory_skips_returning_sources_and_attaches_evidence_after_selection(self):
        prior = turn(1)
        ref = dict(digest="fixture", chars=len("OWNED"))
        prior["observations"] = {"1/0": dict(number=1, name="exec", ok=False, ref=ref)}
        rec = dict(id="s", practices=[prior, plain_turn(2, "OLDER"), plain_turn(3, "RETURNED")])
        self.api.choose = lambda numbers: [3, 2]
        async def search(ctx, rec, filters, view, trace):
            trace["ranking"] = [
                dict(rank=1, number=1, view="input", part="digest", text="earlier", origin="user_input"),
                dict(rank=2, number=3, view="output", part="digest", text="returned", origin="model_output"),
                dict(rank=3, number=1, view="output", part="digest", status="done", calls_only=True,
                     text="submitted", origin="model_output"),
                dict(rank=4, number=2, view="output", part="digest", text="older", origin="model_output")]
        with patch.object(_recall, "settings", return_value=True), \
                patch.object(_recall, "search_memory", search), patch.object(_context, "resolve", return_value="OWNED"):
            current = dict(practice_id=4)
            kept = await _recall.active_memory(self.ctx, rec, current, "q", parts=[dict(kind="done", number=3)])
            self.assertEqual([row["rank"] for row in kept], [4, 3], current)
            self.assertEqual(kept[1]["observations"], ["1/0"])
            self.assertIn("exec 1/0 failed", kept[1]["tool_record"])
            self.assertEqual(current["memory_lookup"]["selected"], 2)
            self.assertEqual([row.get("excluded") for row in current["memory_lookup"]["candidates"]],
                             [None, "returning_batch", None, None])
            prompt = self.api.selections[-1]["messages"][0]["content"]
            self.assertNotIn("exec(command=ls)", prompt)
            self.assertIn("exec 1/0 failed", prompt)
            self.assertNotIn("RETURNED", prompt)
            self.assertNotIn("OWNED", prompt)
            visible = [dict(kind="result", number=3, invocation="3/0"),
                       dict(kind="evidence", number=1, invocation="1/0")]
            self.api.choose = lambda numbers: [2]
            hits = await _recall.active_memory(self.ctx, rec, dict(practice_id=4), "q", parts=visible)
            self.assertEqual([hit["rank"] for hit in hits], [4])
            self.assertNotIn("exec 1/0 failed", self.api.selections[-1]["messages"][0]["content"])
            self.assertFalse(any(hit.get("observations") for hit in hits))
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
            self.assertEqual(material.split(_contract.text("summary", "effects") + "\n")[1:],
                             ["context.status 1/0 ok\nexec 1/1 failed"])
            self.assertEqual(material.count("context.status 1/0 ok"), 1)
            self.assertEqual(material.count("exec 1/1 failed"), 1)
            self.assertNotIn("publish 1/2", material)
            recorded = read_archive(self.ctx, rec, dict(number=1, part="digest", view="output"))
            self.assertEqual(recorded["tool_record"], manual["tool_record"])
            self.assertEqual(recorded["origin"], "model_output")
            self.assertIn("context / exec / publish", recorded["text"])
            self.assertIn(manual["recorded_decision"], recorded["text"])
            self.assertNotIn("marker.txt", recorded["text"])
            async def scores(ctx, query_text, documents, scope, trace):
                self.assertEqual(documents[query]["text"], manual["text"])
                self.assertIn("context.status ok\nexec failed", documents[query]["retrieval"])
                self.assertNotIn("Tool receipts", documents[query]["retrieval"])
                return {query: 1.0}
            with patch.object(_recall, "settings", return_value=True), patch.object(_recall, "score_documents", scores):
                hits = await _recall.active_memory(self.ctx, rec, current, "assignment")
            self.assertEqual(len(hits), 1, current)
            messages = [dict(role="system"), dict(role="user", content="Current input")]
            mapped = []
            _context.memory_quotes(dict(memories=hits), current, messages, mapped)
            text = messages[1]["content"]
            self.assertEqual(text.count("context.status 1/0 ok"), 1)
            self.assertEqual(text.count("exec 1/1 failed"), 1)
            self.assertNotIn("done", text)
            self.assertNotIn("> Outcome:", text)
            self.assertIn("recorded tool outcomes", text)
            self.assertNotIn("publish", text)
            self.assertEqual(text[mapped[0]["length"]:], "Current input")
            self.assertEqual(len(self.api.requests), 1)
            shown = [dict(index=1, **{k: v for k, v in hits[0].items() if k != "text"})]
            _inputs.check_memory_records(shown, messages, dict(parts=mapped))
            messages[1]["content"] = text.replace("exec 1/1 failed", "exec 1/1 ok")
            with self.assertRaisesRegex(ValueError, "tool record"):
                _inputs.check_memory_records(shown, messages, dict(parts=mapped))

    async def test_missing_receipt_unknown_status_and_missing_tool_records_are_distinct(self):
        self.turn["observations"].clear()
        record = _content.tool_record
        self.assertEqual(record(self.turn), "Submitted: exec · Tool receipts: none recorded")
        self.assertEqual(record(plain_turn(1)), "Submitted: none recorded · Tool receipts: none recorded")
        self.turn["observations"]["1/0"] = dict(operation="exec", invocation="1/0")
        self.assertIn("exec 1/0 unknown", record(self.turn))
        unbound = dict(number=1, origin="model_summary", part="digest", view="output", text="unbound claim")
        with self.assertRaisesRegex(_recall.graph.Gap, "Tool record unavailable"):
            _context.candidate(self.ctx, unbound, dict(collection="practices"))

    async def test_prompt_profile_and_parameters_change_cache_without_journal_growth(self):
        await _summary.ensure(self.ctx, self.rec, {})
        original = self.saved()["signature"]
        self.saved()["signature"] = "prior-projection"
        self.saved()["rows"]["1"]["outcome"] = "stale"
        self.assertEqual(_summary.read_rows(self.ctx, "ticket-1"), {})
        await _summary.ensure(self.ctx, self.rec, {})
        self.assertEqual(self.saved()["signature"], original)
        self.assertEqual(self.saved()["rows"]["1"]["outcome"], json.loads(self.api.reply)["outcome"])
        self.assertEqual(len(self.api.requests), 2)
        self.api.rows.clear()
        self.api.requests.clear()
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
            before = self.saved()["signature"]
            with patch.dict(labels, success="yes", failure="no", unknown="na", unnamed_tool="action"):
                self.assertNotEqual(before, _summary.identity(self.ctx))
                await _summary.ensure(self.ctx, self.rec, {})
                self.assertEqual(self.saved()["signature"], _summary.identity(self.ctx))
                request = self.api.requests[-1]["messages"][1]["content"]
                expected = ["<yes 1/0 exec>", "<no other action>", "<na pending action>"]
                self.assertEqual(request.split(_contract.text("summary", "effects") + "\n")[1:],
                                 ["\n".join(expected)])
                self.assertNotIn("<ok 1/0 exec>", request)
                for status in expected:
                    self.assertEqual(request.count(status), 1)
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


    async def test_memory_choice_distinguishes_equal_sources_and_never_fills_rejected_slots(self):
        prior = [plain_turn(i, "same words") for i in (3, 4)]
        for item in prior:
            item["messages"][0]["content"] = "same words"
            map_turn(item)
        rec = dict(id="s", practices=prior)
        async def search(ctx, rec, filters, view, trace):
            trace["ranking"] = [
                dict(number=n, view=side, origin="user_input" if side == "input" else "model_output",
                     part="digest", offset=0, rank=i, cosine=.9, text="same words")
                for i, (n, side) in enumerate(((3, "input"), (3, "output"), (4, "input")), 1)]
        with patch.object(_recall, "settings", return_value=True), patch.object(_recall, "search_memory", search):
            for choice, state in (([3, 2], "matched"), ([], "none_selected"), ([4], "selection_unavailable")):
                self.api.choose = lambda numbers: choice
                current = dict(practice_id=5)
                kept = await _recall.active_memory(self.ctx, rec, current, "assignment")
                expected = [("user_input", 4), ("model_output", 3)] if state == "matched" else []
                self.assertEqual([(row["origin"], row["number"]) for row in kept], expected, current)
                self.assertEqual(current["memory_lookup"]["state"], state)
                request = self.api.selections[-1]
                self.assertTrue(request["local_only"])
                self.assertEqual([m["role"] for m in request["messages"]], ["user"])
                self.assertNotIn("tools", request)
                self.assertEqual(request["messages"][0]["content"].count("same words"), 3)
                self.assertNotIn("cosine", request["messages"][0]["content"])
                numbers = request["response_format"]["json_schema"]["schema"]["properties"]["selected"]
                self.assertEqual(numbers["items"]["enum"], [1, 2, 3])
            before = len(self.api.selections)
            current = dict(practice_id=5)
            missing = dict(id="s", practices=[dict(practice_id=3)])
            self.assertEqual(await _recall.active_memory(self.ctx, missing, current, "assignment"), [])
            self.assertEqual(current["memory_lookup"]["state"], "unavailable")
            self.assertEqual(len(self.api.selections), before)


if __name__ == "__main__":
    unittest.main()
