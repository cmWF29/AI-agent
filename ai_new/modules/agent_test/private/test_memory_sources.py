"""Check provenance of literal Memory passages independently of model judgments."""
import copy
import hashlib
import json
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from ai_new.modules.agent_test.private._prompt_fixture import fixture_store, DEMANDS, bind_case, load
from ai_new.modules.agent.todos.private import _content, _context, _contract, _journal, _recall


class Api:
    def __init__(self):
        self.rows = {}
        self.selections = []
        self.choose = lambda numbers: numbers

    def call(self, name, payload, caller=None):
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
                dict(selected=self.choose(numbers))))
        raise AssertionError(f"Unexpected generation {spec}")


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


class MemorySourcesTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        self.api = Api()
        selector = dict(enabled=True, profile="pc", think=False, backend="chat")
        self.ctx = SimpleNamespace(storage=fixture_store(self), cfg=dict(todos=dict(recall_selector=selector)), api=self.api)

    def test_literal_ranges_preserve_equal_and_similar_records_without_copying_continuations(self):
        width = _recall.policy.recall.digest_chars
        piece = "Heading  two".ljust(width * 3 // 4, "x") + "\n"
        tail = "Tail".ljust(width // 2, "y")
        text = piece * 2 + tail
        turns = [dict(practice_id=n, input_ref=True, input_kind="user", status="done",
                      todo=dict(role="root", goal=raw), return_text=raw)
                 for n, raw in enumerate((text, text, text + "!"), 1)]
        turns.append(dict(turns[0], practice_id=4, input_kind="resume", previous_in_frame=1, return_text=""))
        docs = _recall.memory_documents(self.ctx, dict(id="isolated"), turns, "exchange", {})
        expected = {(n, kind, i * len(piece)): value
                    for n, end in enumerate((tail, tail, tail + "!"), 1)
                    for kind in ("user_input", "model_output") for i, value in enumerate((piece, piece, end))}
        seen = {}
        for row in docs.values():
            origin = row["origin"]
            address = origin["number"], origin["part"], origin["offset"]
            self.assertNotIn(address, seen)
            self.assertEqual(row["text"], row["retrieval"])
            self.assertEqual(len(row["text"]), origin["limit"])
            seen[address] = row["text"]
        self.assertEqual(seen, expected, "Every independently authored range must survive indexing")

    def test_natural_ranges_preserve_boundaries_and_literal_coordinates(self):
        width = load(DEMANDS / "platform-contract.yaml")["settings"]["recall"]["digest_chars"]
        head = "🌱" + "a" * (width * 3 // 4)
        tail = "b" * (width // 2)
        sentence = head + " Done. "
        at_cap = sentence.ljust(width - len(" 3."), "c") + " 3."
        for left, right in (
            (head + "\r\n\r\n", "New\nline. " + tail),
            (head + "\n", "New line. " + tail),
            (head + "。", "下一句 " + tail),
            (head + "！”", "下一句 " + tail),
            (head + " Done. ", "Next word " + tail),
            (head + " Done. Again? ", "Next word " + tail),
            (sentence, at_cap[len(sentence):] + "14 " + tail),
            (at_cap, " " + tail),
            (head + " one  ", "3.14" + tail),
            ("x" * width, tail),
        ):
            raw = left + right
            turn = dict(practice_id=1, input_ref=True, input_kind="user", status="done",
                        todo=dict(role="root", goal=raw))
            docs = _recall.memory_documents(self.ctx, dict(id="isolated"), [turn], "input", {})
            observed = sorted((r["origin"]["offset"], r["origin"]["limit"], r["text"]) for r in docs.values())
            self.assertEqual(observed, [(0, len(left), left), (len(left), len(right), right)],
                             "Use natural boundaries and preserve original character offsets")
            for row in docs.values():
                self.assertLessEqual(len(row["retrieval"]), width)
                self.assertEqual(row["origin"]["chars"], len(raw))
                self.assertEqual(row["text"], row["retrieval"])

        original = _content.memory_identity()
        with patch.dict(_contract.input_policy(), memory_passage_boundaries=["~"]):
            self.assertNotEqual(_content.memory_identity(), original, "Changed boundaries require a fresh index")
            left = head + "~"
            self.assertEqual(list(_recall._source_ranges(left + tail)), [(0, left), (len(left), tail)])

    async def test_browse_stops_at_next_matching_practice(self):
        log = self.ctx.storage.journal("agent/logs")
        practices = _journal.Practices(log, {"last": 7})
        loaded = []
        def get(number):
            loaded.append(number)
            return plain_turn(number) if number != 6 else dict(plain_turn(number), status="failed")
        with patch.object(practices, "get", get):
            trace = {}
            await _recall.browse_memory(self.ctx, dict(id="s", practices=practices),
                                        dict(limit=1, origin="model_output"), "exchange", trace)
        self.assertEqual(loaded, [7, 6, 5])
        self.assertEqual((trace["next_before"], trace["population"], trace["selected"]), (7, None, [7]))

    async def test_only_matching_admitted_receipts_cover_their_submissions(self):
        source = turn(1)
        receipt = source["observations"]["1"]
        receipt.update(name="exec", submission_index=0)
        rec = dict(id="s", practices=[source])
        async def search(ctx, rec, filters, view, trace):
            docs = _recall.memory_documents(ctx, rec, [source], "output", {})
            trace["ranking"] = [dict(doc["origin"], text=doc["text"], candidate=key, rank=i)
                                for i, (key, doc) in enumerate(docs.items(), 1) if i <= count]
        with patch.object(_context, "experience", return_value=parts(source)), patch.object(
                _recall, "search_memory", search):
            for count, argument, expected in ((1, "ls", ["submitted.1"]), (2, "ls", ["1/0"]),
                                              (2, "changed", ["submitted.1", "1/0"])):
                receipt["visible_args"] = dict(command=argument)
                current = dict(practice_id=2)
                kept = await _recall.active_memory(self.ctx, rec, current, "Comparison")
                self.assertEqual([row["part"] for row in kept], expected, current)

    async def test_lexical_only_rejected_call_is_explicit_without_automatic_selection(self):
        source = turn(1)
        source.update(status="rejected", observations={}, responded_at=1700000000)
        message = source["messages"][-1]
        message.update(content="Accompanying text", thinking="PRIVATE_THOUGHT")
        message["tool_calls"][0]["function"]["arguments"] = json.dumps(
            dict(command="Kestrel398", token="PRIVATE_VALUE"))
        rec = dict(id="s", practices=[source])
        current = dict(practice_id=2)
        async def pending(ctx, rec, filters, view, trace):
            trace.update(ranking=[], cache=dict(pending_ranges=1))
        with patch.object(_context, "experience", return_value=parts(source)), patch.object(
                _recall, "search_memory", pending):
            kept = await _recall.active_memory(self.ctx, rec, current, "Kestrel398")
            self.assertEqual(kept, [])
            self.assertEqual(self.api.selections, [])
            hit, = current["memory_lookup"]["candidates"]
            self.assertEqual((hit["part"], hit["lexical_rank"], hit["excluded"]), ("rejected.1", 1, "unfinished"))
            result = await _recall.find_memory(self.ctx, rec, dict(query="Kestrel398", source="assistant"), current)
            explicit, = result["matches"]
            self.assertEqual(explicit["part"], "rejected.1")
            fields = {item["part"]: item["body"] for item in _content.model_fields(source)}
            self.assertEqual(fields["commentary.1"], message["content"])
            self.assertEqual(json.loads(fields["rejected.1"]), dict(name="exec", arguments=dict(command="Kestrel398")))
            self.assertNotIn("PRIVATE", str(fields))

    def test_mixed_calls_keep_public_commentary_and_failed_read_arguments(self):
        source = turn(1)
        message = source["messages"][-1]
        message.update(content="Inspect both", thinking="PRIVATE_TRACE")
        for index, ok in enumerate((True, False), 1):
            fn = dict(name="memory", arguments=dict(action="read", number=index))
            message["tool_calls"].append(dict(function=fn))
            source["observations"][f"1/{index}"] = dict(name="memory", ok=ok, submission_index=index)
        fields = {row["part"]: row["body"] for row in _content.model_fields(source)}
        self.assertEqual(set(fields), {"commentary.1", "submitted.1", "submitted.3"})
        self.assertEqual(fields["commentary.1"], message["content"])
        self.assertEqual(json.loads(fields["submitted.3"]), fn)
        self.assertNotIn("PRIVATE_TRACE", str(fields))

    def test_public_receipt_excludes_private_fields_and_replayed_sources(self):
        raw = json.dumps(dict(text="literal  value", internal="SAMPLE_PLAN"))
        ref = dict(chars=len(raw), digest="example")
        row = dict(name="reader", number=1, invocation="1/0", ok=True, ref=ref,
                   visible_args=dict(query="probe", token="SAMPLE_TOKEN"))
        reads = {"1/0": row, "copy": row, "1/1": dict(row, invocation="1/1"),
                 "1/2": dict(row, invocation="1/2", name="memory")}
        for n, record in enumerate((dict(name="archive"), dict(name="session_recall"),
                                    dict(operation="memory.query"), dict(operation="memory.read"),
                                    dict(operation="memory.find"), dict(operation="context.read"),
                                    dict(name="context", arguments=dict(action="match"))), start=3):
            key = f"1/{n}"
            reads[key] = dict(number=1, invocation=key, ok=True, ref=ref, **record)
        opening = dict(practice_id=1, status="done", input_ref=True, observations=reads)
        replay = dict(opening, practice_id=2, input_kind="resume")
        with patch.object(_context, "resolve", return_value=raw):
            docs = _recall.memory_documents(self.ctx, dict(id="s"), [opening, replay], "output", {})
            literal = _recall.literal.public_tool_fields(self.ctx, opening)
        self.assertEqual({key.split("/public/")[0] for key in literal}, {"1/0", "1/1"},
                         "Literal and vector indexes must exclude the same replayed public evidence")
        version = _content.memory_identity()
        with patch.dict(_contract.input_policy(), memory_readbacks={"readers": [], "operations": []}):
            self.assertNotEqual(_content.memory_identity(), version)
            self.assertEqual(set(dict(_content.own_receipts(opening))), {row["invocation"] for row in reads.values()})
        self.assertCountEqual([r["origin"]["invocation"] for r in docs.values()], ["1/0", "1/1"])
        for row in docs.values():
            for key in ("retrieval", "text"):
                self.assertIn("probe", row[key])
                self.assertIn("literal  value", row[key])
                self.assertNotIn("SAMPLE_PLAN", row[key], "Internal result field reached Memory")
                self.assertNotIn("SAMPLE_TOKEN", row[key])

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

    def test_historical_schema_envelopes_remain_readable_and_native_json_stays_literal(self):
        literal = '{"reply":"literal data"}'
        for mode, public in [("native", literal), ("json_schema", json.dumps(dict(reply=literal))),
                             ("json_schema", "unwrapped answer")]:
            item = dict(plain_turn(1, public), decision_mode=mode)
            self.assertEqual(_content.public_reply(item), literal if public != "unwrapped answer" else public)
            item["status"] = "rejected"
            self.assertEqual(_content.public_reply(item), "")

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

    def test_large_body_stays_in_archive_and_process_status_remains_available(self):
        ref = dict(digest="fixture", chars=len("Found A"))
        batch = {"3/1": dict(name="exec", ref=ref),
                 "3/2": dict(name="memory", ok=True, ref=ref),
                 "3/3": dict(name="exec", ok=False, process=True, process_code=9, ref=dict(ref, chars=500000)),
                 "3/4": dict(name="exec", text="Claim"),
                 "3/5": dict(name="memory", ok=False, outcome_unknown=True)}
        prior = dict(observations=batch)
        with patch.object(_context, "resolve", return_value="Found A") as read:
            quotes = list(_context.receipt_facts(self.ctx, prior))
            read.assert_called_once_with(self.ctx, ref)
            self.assertEqual([q["receipt"] for q in quotes], [
                "exec 3/1 unknown", "exec 3/3 failed · exit status 9", "exec 3/4 unknown",
                "memory 3/5 unknown"])
            self.assertFalse(any(q["fields"] for q in quotes))
            self.assertEqual([q["archived"] for q in quotes], [True, True, False, False])

    def test_memory_origin_coverage_advances_only_on_admission(self):
        def nominate(rows, skipped=()):
            ranking = [dict(number=number, view="input", rank=rank, **({"origin": origin} if origin is not None else {}))
                       for rank, (number, origin) in enumerate(rows, 1)]
            before = copy.deepcopy(ranking)
            considered, selected = {}, []
            for hit, row in _recall._memory_nominations(ranking, considered):
                if hit["rank"] in skipped:
                    row["excluded"] = "duplicate"
                    continue
                selected.append(hit["rank"])
                # Quote resolution can change the audit label without changing the vector origin.
                row.update(position=len(selected), origin="resolved")
            self.assertEqual(ranking, before)
            self.assertEqual(len(considered), len(rows))
            return selected

        for origin in ("same", None):
            rows = [(n, origin) for n in (1, 1, 2, 3, 3)]
            self.assertEqual(nominate(rows), [1, 3, 2, 4, 5])
        for missing in (None, "", " "):
            rows = [(1, "a"), (2, "a"), (3, missing), (4, "b"), (5, "a"),
                    (6, "b"), (7, "c"), (7, "c"), (9, "a")]
            self.assertEqual(nominate(rows, skipped={1, 4}), [2, 6, 3, 7, 5, 9, 8])

    async def test_memory_choice_distinguishes_equal_sources_and_never_fills_rejected_slots(self):
        prior = [plain_turn(i, "same words") for i in (3, 4)]
        for item in prior:
            item["messages"][0]["content"] = "same words"
            item.update(input_kind="user", todo=dict(role="root", goal="same words"))
            map_turn(item)
        rec = dict(id="s", practices=prior)
        async def search(ctx, rec, filters, view, trace):
            trace["ranking"] = [
                dict(candidate=f"practice/{n}/{side}/digest/0", number=n, view=side, origin="user_input" if side == "input" else "model_output",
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
                prompt = request["messages"][0]["content"]
                for marker in ("cosine", "observed_at", "elapsed_seconds", "none recorded"):
                    self.assertNotIn(marker, prompt)
                offers = [json.loads(line) for line in prompt.splitlines() if line.startswith('{"number":')]
                self.assertEqual([item["practice"] for item in offers], [3, 3, 4])
                numbers = request["response_format"]["json_schema"]["schema"]["properties"]["selected"]
                self.assertEqual(numbers["items"]["enum"], [1, 2, 3])
            before = len(self.api.selections)
            current = dict(practice_id=5)
            missing = dict(id="s", practices=[dict(practice_id=3)])
            with patch.object(_context, "candidate", side_effect=_recall.graph.Gap("Missing source")):
                self.assertEqual(await _recall.active_memory(self.ctx, missing, current, "assignment"), [])
            self.assertEqual(current["memory_lookup"]["state"], "unavailable")
            self.assertEqual(len(self.api.selections), before)


if __name__ == "__main__":
    unittest.main()
