"""Exercise the real vector engine and journal without invoking inference or tools."""
import tempfile
import unittest
from ai_new.modules.agent_test.private._prompt_fixture import bind_case
from unittest.mock import AsyncMock, patch

from ai_new.modules.agent.todos.private import _contract, _execute, _journal, _recall
from ai_new.modules.agent_common.llm.private import _client
from .test_session_ownership import context


class VectorIndexTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.ctx = context(root.name)
        self.ctx.cfg = dict(todos=dict(embedding_model="local", embedding_url="http://127.0.0.1:11434/api/embed"))
        self.vectors = {"alpha": [1., 0.], "beta": [0., 1.], "gamma": [-1., 0.]}
        self.sent = []

        async def embed(ctx, texts):
            self.sent.extend(texts)
            return [self.vectors.get(text, [1., 0.]) for text in texts]

        self.enterContext(patch.object(_recall, "embed", embed))
        self.tag = self.enterContext(patch.object(_recall, "fingerprint", AsyncMock(return_value="model-a")))

    async def test_capabilities_share_a_query_but_memory_uses_unmodified_text(self):
        model, prefix = next(iter(_contract.section("capability_queries").items()))
        self.ctx.cfg["todos"]["embedding_model"] = model
        self.vectors[prefix + "alpha"] = self.vectors["beta"]
        with _recall.run_queries(lambda: False), _recall.query_batch():
            for scope in ("tools", "checklists", ["project", "ticket", "journal"]):
                trace = {}
                result, _ = await _recall.vector_queries(self.ctx, "alpha", scope, trace)
                self.assertEqual(result, self.vectors["beta" if isinstance(scope, str) else "alpha"])
        self.assertEqual(self.sent, [prefix + "alpha", "alpha"])

    async def test_tools_and_notes_embed_and_score_one_full_frame(self):
        import asyncio
        self.vectors["alpha\nbeta"] = self.vectors["beta"]
        tools, notes = dict(automatic=True), {}
        with _recall.query_batch():
            a, b = await asyncio.gather(*(
                _recall.dense_scores(self.ctx, "alpha\nbeta", {"match": "alpha"}, scope, audit)
                for scope, audit in (("tools", tools), ("checklists", notes))))
        self.assertEqual(self.sent.count("alpha\nbeta"), 1)
        self.assertEqual(self.sent.count("alpha"), 2)
        self.assertEqual(a["match"], 0.)
        self.assertEqual(b["match"], 0.)

    async def test_assignment_survives_long_actions_without_changing_other_queries(self):
        text = "alpha\n" + "beta" * 1024
        self.vectors[text] = self.vectors["beta"]
        with _recall.query_batch(text, "alpha"):
            for scope in ("tools", "checklists", ["project", "ticket", "journal"]):
                trace = {}
                vector, _ = await _recall.vector_queries(self.ctx, text, scope, trace)
                self.assertAlmostEqual(vector[0], 2 ** -0.5)
                self.assertAlmostEqual(vector[1], 2 ** -0.5)
                self.assertEqual(trace["assignment_chars"], 5)
            event, _ = await _recall.vector_queries(self.ctx, "gamma", "checklists", {})
            self.assertEqual(event, self.vectors["gamma"])
            self.assertEqual(self.sent.count("alpha"), 1)
            self.assertEqual(self.sent.count(text), 1)
        explicit, _ = await _recall.vector_queries(self.ctx, text, "tools", {})
        self.assertEqual(explicit, self.vectors["beta"])

    async def test_recalled_times_follow_each_observation_without_fabricating_legacy_times(self):
        prior = dict(practice_id=2, started_at=0, responded_at=7)
        turn = dict(practice_id=3, started_at=29)
        rows = [dict(number=n, view=view, part="body", offset=0, limit=1, text=text,
                     **_recall.window.passage_source(prior if n == 2 else {}, dict(view=view, part="body", offset=0)))
                for n, view, text in [(2, "output", "reply"), (2, "input", "goal"), (1, "input", "legacy")]]

        async def search(ctx, rec, filters, view, trace):
            trace.update(ranking=rows, collection="practices")

        with patch.object(_recall, "search_memory", search):
            hits = await _recall.active_memory(self.ctx, dict(id="s", practices=[prior]), turn, "query", set())
        self.assertEqual([hit.get("elapsed_seconds") for hit in hits], [22, 29, None])
        messages = [{}, dict(content="current")]
        _recall.window.memory_quotes(dict(memories=hits), turn, messages, [])
        text = messages[1]["content"]
        self.assertIn("time unknown", text)
        self.assertIn("1970-01-01T08:00:07+08:00 (22 s before current practice)", text)
        self.assertLess(text.index("> goal"), text.index("> reply"))
        self.assertEqual(_recall.window.candidate(self.ctx, rows[1], dict(collection="practices"))["observed_at"],
                         "1970-01-01T08:00:00+08:00")

    async def test_current_page_exposes_only_the_read_text_with_exact_offsets(self):
        raw = 'hidden\nrow "alpha"\nrow beta\n'
        args = dict(keyword="row")
        page = await _recall.archive_page(self.ctx, {}, args, {}, assignment=raw)
        self.assertEqual(page["text"], 'row "alpha"\nrow beta\n')
        self.assertEqual(page["source"], "current_assignment")
        with self.assertRaisesRegex(_recall.graph.Gap, "No archive practice"):
            await _recall.archive_page(self.ctx, {"practices": []}, dict(args, number=12), {}, assignment=raw)
        encoded = _contract.codec().dumps(page, ensure_ascii=False)
        part = dict(kind="result", name="archive", ok=True, length=len(encoded))
        turn = dict(input_map=dict(message_parts={"messages.3.tool": [part]}))
        rows = list(_recall.content.evidence(turn, "input", "messages.3.tool", encoded, _recall.passages))
        self.assertEqual(len(rows), 1)
        start, fragment, clean = rows[0]
        self.assertEqual(encoded[start:start+len(fragment)], fragment)
        self.assertEqual(clean, page["text"])
        self.assertNotIn("hidden", fragment)

    async def test_rejected_echoes_and_fresh_receipts_leave_room_for_separate_observations(self):
        turn = dict(practice_id=7, previous_in_frame=6, input_kind="retry")
        rows = [
            dict(number=6, view="output", part="assistant.0.call.0.arguments.exec", text="invalid"),
            dict(number=5, view="input", part="messages.2.tool", text="new", receipt="4/0"),
            dict(number=4, view="output", part="assistant.0.call.0.name", text="exec"),
            dict(number=2, view="input", part="messages.3.tool", text="old", receipt="1/0")]
        async def search(ctx, rec, filters, view, trace):
            trace["ranking"] = rows
        with patch.object(_recall, "search_memory", search), patch.object(
                _recall.window, "candidate", side_effect=lambda ctx, hit, trace, record: hit):
            hits = await _recall.active_memory(self.ctx, dict(id="s", practices=[turn]), turn, "query", set(),
                                               fresh_receipts={"4/0"})
        self.assertEqual([hit["text"] for hit in hits], ["old"])

    def test_failed_operation_does_not_make_the_model_submission_a_rejection(self):
        row = dict(status="done", observations={"2/0": dict(name="exec", invocation="2/0",
                                                            submission_index=1, ok=False)})
        def source(index):
            return _recall.window.passage_source(row, dict(view="output", part=f"assistant.0.call.{index}.arguments.exec"))
        self.assertEqual(source(0), dict(origin="model_output"))
        self.assertEqual(source(1), dict(origin="model_output", receipt="2/0", receipt_ok=False, receipt_tool="exec"))

    async def test_automatic_memory_refills_from_observations_instead_of_submissions(self):
        turn = dict(practice_id=5)
        rows = [
            dict(number=4, view="output", part="assistant.0.call.0.arguments.exec", text="current call"),
            dict(number=4, view="input", part="messages.2.tool", text="receipt"),
            dict(number=3, view="output", part="assistant.0.call.0.arguments.exec", text="older call"),
            dict(number=3, view="output", part="assistant.0", status="rejected", text="unexecuted plan"),
            dict(number=3, view="input", part="messages.3.tool", receipt_ok=False, text="observed failure"),
            dict(number=2, view="input", part="messages.1.user", text="original request")]

        async def search(ctx, rec, filters, view, trace):
            trace["ranking"] = rows

        with patch.object(_recall, "search_memory", search), patch.object(
                _recall.window, "candidate", side_effect=lambda ctx, hit, trace, record: hit):
            hits = await _recall.active_memory(self.ctx, dict(id="s", practices=[turn]), turn, "query", set())
        self.assertEqual([hit["text"] for hit in hits], ["receipt", "observed failure", "original request"])
        self.assertEqual(turn["memory_lookup"]["omitted_submissions"], 3)

    async def test_automatic_memory_can_expose_an_earlier_request_beyond_the_first_page(self):
        turns = [dict(practice_id=i) for i in range(1, 13)]
        rows = [dict(number=i, view="input", part="messages.2.user", text=f"request {i}")
                for i in range(11, 0, -1)]

        async def search(ctx, rec, filters, view, trace):
            trace["ranking"] = rows

        with patch.object(_recall, "search_memory", search), patch.object(
                _recall.window, "candidate", side_effect=lambda ctx, hit, trace, record: hit):
            for width in (3, 10):
                from types import SimpleNamespace
                from hive_policy import policy
                with patch.object(_recall, "policy", SimpleNamespace(
                        recall=SimpleNamespace(**dict(policy.recall.values(), memory=width)))):
                    hits = await _recall.active_memory(self.ctx, dict(id="s", practices=turns),
                                                      turns[-1], "query", {"request 11"})
                self.assertEqual([hit["number"] for hit in hits], list(range(10, 10 - width, -1)))

    async def test_memory_refills_after_replayed_correction_and_overlapping_ranges(self):
        turn = dict(practice_id=6)
        prior = dict(practice_id=5, decision_mode="json_schema")
        def hit(number, start, text):
            return dict(number=number, view="output", part="assistant.0", offset=start, limit=len(text), text=text)
        rows = [dict(hit(5, 0, "replayed"), operation="exec"), hit(4, 4, "abcd"), hit(4, 0, "1234ab"),
                hit(4, 8, "xyz"), hit(3, 4, "another practice")]

        async def search(ctx, rec, filters, view, trace):
            trace["ranking"] = rows

        with patch.object(_recall, "search_memory", search), patch.object(
                _recall.window, "candidate", side_effect=lambda ctx, hit, trace, record: hit):
            hits = await _recall.active_memory(self.ctx, dict(id="s", practices=[prior,turn]), turn, "query", set())
        self.assertEqual([r["text"] for r in hits], ["abcd","xyz","another practice"])
        self.assertEqual(turn["memory_lookup"]["overlapping_passages"], 1)
        self.assertEqual(turn["memory_lookup"]["omitted_submissions"], 1)

    async def test_concurrent_note_queries_share_one_cold_index(self):
        import asyncio
        with _recall.query_batch():
            result = await asyncio.gather(*(
                _recall.dense_scores(self.ctx, query, {"match": "alpha"}, "checklists", {})
                for query in ("find", "beta")))
        self.assertEqual(self.sent.count("alpha"), 1)
        self.assertEqual(result, [dict(match=1.), dict(match=0.)])

    async def test_query_reuse_requires_a_success_and_the_same_embedding_identity(self):
        async def lookup():
            with _recall.query_batch():
                return await _recall.dense_scores(self.ctx, "query", {"match": "doc"}, "tools", {})
        with _recall.run_queries(lambda: False):
            with patch.object(_recall, "embed", AsyncMock(side_effect=RuntimeError("offline"))):
                with self.assertRaises(RuntimeError):
                    await lookup()
            await lookup()
            await lookup()
            self.assertEqual(self.sent.count("query"), 1)
            self.tag.return_value = "model-b"
            await lookup()
            self.assertEqual(self.sent.count("query"), 2)
        await lookup()
        self.assertEqual(self.sent.count("query"), 3)

    async def test_tool_output_is_not_an_instruction_even_when_forwarded(self):
        body = "error" * 104942
        chunks = ["inspect", body, body, "reply" + body, "sibling" + body]
        parts = [dict(kind="input"), dict(kind="result", slot=0, name="exec"),
                 dict(kind="evidence", name="archive", arguments=dict(number=7)),
                 dict(kind="done", authored_chars=5), dict(kind="received", authored_chars=7)]
        for item, text in zip(parts, chunks):
            item["length"] = len(text)
        call = dict(name="exec", arguments=dict(argv=["cat", "file"]))
        query = _recall.content.tool_input("".join(chunks), parts, [call])
        self.assertEqual(query, "inspect\nexec\ncat\nfile\narchive\n7\nreply\nsibling")
        with _recall.query_batch():
            for scope in ("tools", "checklists"):
                await _recall.dense_scores(self.ctx, query, {"match": "doc"}, scope, {})
        self.assertEqual(self.sent.count(query), 1)
        self.assertEqual(set(self.sent), {"doc", query})

    async def test_full_frame_overrules_a_matching_assignment_without_extra_queries(self):
        self.vectors["alpha\nbeta"] = self.vectors["beta"]
        trace = dict(automatic=True)
        docs = {key: dict(text=key, origin={}) for key in self.vectors if "\n" not in key}
        await _recall.ranked(self.ctx, "alpha\nbeta", docs, "tools", trace)
        self.assertEqual(trace["selected"][0], "beta")
        self.assertEqual(next(r["cosine"] for r in trace["ranking"] if r["candidate"] == "alpha"), 0.)
        self.assertEqual(self.sent.count("alpha"), 1)

    async def test_fork_copies_trained_vectors_and_leaves_no_new_entries(self):
        async def indexed(scope, rows):
            trace = {}
            await _recall.dense_scores(self.ctx, "query", rows, scope, trace)
            self.assertNotIn("vector_error", trace)
            return trace["cache"]["indexed"]

        for collection in ("tools", "checklists"):
            self.assertEqual(await indexed(collection, {"a": "alpha"}), 1)
            with _journal.private_archive({}):
                self.assertEqual(await indexed(collection, {"a": "alpha", "b": "beta"}), 1)
            self.assertEqual(await indexed(collection, {"b": "beta"}), 1)
        scope = ["sample", "ticket", "session"]
        with _journal.private_archive({}):
            self.assertEqual(await indexed(scope, {"c": "gamma"}), 1)
        self.assertEqual(await indexed(scope, {"c": "gamma"}), 1)

    async def test_catalog_revisions_routes_and_scopes(self):
        async def search(rows, scope):
            trace = {}
            scores = await _recall.dense_scores(self.ctx, "find", rows, scope, trace)
            return scores, trace["cache"]["indexed"]

        self.assertEqual(await search(dict(a="alpha", b="beta"), "tools"), (dict(a=1., b=0.), 2))
        self.assertEqual(await search(dict(b="gamma"), "tools"), (dict(b=-1.), 1))
        self.assertEqual(await search(dict(c="alpha"), "checklists"), (dict(c=1.), 1))
        self.assertEqual(await search({"checklist/c": "alpha"}, "checklists"), ({"checklist/c": 1.}, 0))
        tools = dict(b=dict(text="gamma", origin=dict(paths=[["alpha"]])))
        self.assertEqual(await _recall.score_documents(self.ctx, "find", tools, "tools", {}), {"b": 1.})
        self.tag.return_value = "model-b"
        self.assertEqual((await search(dict(b="gamma"), "tools"))[1], 1)
        self.tag.return_value = None
        for _ in range(2):
            self.assertEqual((await search(dict(b="gamma"), "tools"))[1], 1)
        self.tag.side_effect = ["model-a", "model-b"]
        with self.assertRaisesRegex(ValueError, "changed during retrieval"):
            await search(dict(c="new"), "tools")

    async def test_tool_centroid_tracks_distinct_active_routes_and_survives_reopen(self):
        self.vectors["find"] = [2 ** -.5, 2 ** -.5]
        docs = {"one": dict(text="gamma", origin=dict(paths=[["alpha"], ["beta"], ["alpha"]]))}

        async def ranking(automatic):
            trace = dict(automatic=automatic)
            await _recall.ranked(self.ctx, "find", docs, "tools", trace)
            self.assertNotIn("vector_error", trace)
            self.assertEqual(trace["selected"], ["one"])
            return trace["ranking"][0]

        first = await ranking(True)
        self.assertEqual(first["cosine"], 1.)
        self.assertTrue(first["matched_centroid"])
        self.assertNotIn("matched_label", first)
        docs["one"]["origin"]["paths"] = [["beta"], ["alpha"]]
        self.assertEqual(first["cosine"], (await ranking(True))["cosine"])
        self.assertLess((await ranking(False))["cosine"], .8)
        docs["one"]["origin"]["paths"] = [["alpha"], ["gamma"]]
        updated = await ranking(True)
        self.assertNotIn("matched_centroid", updated)
        self.assertEqual(updated["matched_label"], "alpha")
        self.assertLess(updated["cosine"], .8)

    async def test_memory_revision_views_and_incremental_read(self):
        log = self.ctx.storage.journal("agent/logs")
        rec = dict(project="P", ticket="T", id="J", practices=_journal.Practices(log, {}, []))

        def add(number, status, text):
            return ("practice", number, dict(id=f"practice/{number}", practice_id=number, status=status,
                    input_ref=text, tool="read", executed=["inspect"],
                    dispatch={} if status == "waiting" else dict(returned=True)))

        def publish(*changes):
            log._stage(changes)
            log.revision += 1

        async def search(view="exchange", **args):
            trace = {}
            await _recall.search_memory(self.ctx, rec, dict(query="find", **args), view, trace)
            self.assertNotIn("vector_error", trace)
            return [row["number"] for row in trace["ranking"]]

        publish(add(1, "done", "alpha"), add(2, "waiting", "alpha"), add(3, "done", "gamma"))
        def experience(ctx, sid, turn):
            return {"input": {"messages.1.user": turn["input_ref"]}, "output": {"assistant.0": "beta"}}

        with patch.object(_recall.window, "experience", experience):
            self.assertEqual(await search(), [1, 2, 1, 2, 3, 3])
        with patch.object(_recall.window, "experience", side_effect=AssertionError("Replayed unchanged records")):
            self.assertEqual(await search("input", before=3, tool="inspect"), [1, 2])
            self.assertEqual(await search("output"), [1, 2, 3])
            self.assertEqual(await search("output", before=3, exclude_assignment=1), [1, 2])
            self.assertEqual(await search("input", before=3, exclude_assignment=1), [2])
            self.assertEqual(await search(tool="missing"), [])
        publish(add(2, "done", "alpha"), add(1, "waiting", "gamma"))
        self.sent.clear()
        with patch.object(_recall.window, "experience", side_effect=experience) as renderer:
            self.assertEqual(await search(), [2, 1, 2, 3, 1, 3])
            self.assertEqual(renderer.call_count, 2)
            self.assertEqual(len(self.sent), 1)
            rec["ticket"] = "different"
            self.assertEqual(await search("input"), [2, 1, 3])
            self.assertEqual(renderer.call_count, 5)

    def test_only_visible_io_is_indexed(self):
        original = "  {invalid model output"
        turn = dict(practice_id=7, status="waiting", dispatch=dict(returns=[dict(ref="future")]),
                    input_ref=True, error="unseen rejection", messages=[
                        dict(role="assistant", content=original, tool_calls=[
                            dict(function=dict(name="todo", arguments="  raw arguments "))])])
        request = dict(messages=[dict(role="system", content="visible note"),
                                 dict(role="user", content="a pointer only")],
                       tools=[dict(name="callable")], format="hidden grammar")
        rec = dict(id="session", sources={"input/7": "unseen archive text"})
        with patch.object(_recall.window, "_payload", return_value=(request, {})):
            docs = _recall.memory_documents(self.ctx, rec, [turn], "exchange", {})
            original_input = _recall.window.experience(self.ctx, rec["id"], turn)["input"]
        self.assertIn("visible note", original_input.values())
        self.assertIn('[{"name":"callable"}]', original_input.values())
        self.assertEqual({row["text"] for row in docs.values()},
                         {"a pointer only", original, "  raw arguments "})

    def test_retrieval_uses_content_and_preserves_offsets(self):
        content = _recall.content
        task = '[User input]\n{"input":"keep my literal JSON"}'
        header = "\n\n[Tool result 1 · exec]\n"
        body = "a long line of text " * 210 + "last line"
        text = task + header + body
        parts = [dict(kind="input", length=len(task), prefix=0),
                 dict(kind="result", name="exec", slot=0, length=len(header + body), prefix=len(header))]
        turn = dict(input_map=dict(parts=parts))
        items = list(content.evidence(turn, "input", "messages.1.user", text, _recall.passages))
        self.assertEqual(items[0], (0, task, task))
        self.assertTrue(items[-1][-1].endswith("last line"))
        for offset, raw, clean in items[1:]:
            self.assertEqual(raw, text[offset:offset+len(raw)])
            self.assertEqual(clean, "exec\n" + raw)
        call = dict(name="exec", arguments=dict(argv=["cat", "my file"]))
        self.assertEqual(content.tool_input(text, parts, [call]), task + "\nexec\ncat\nmy file")
        self.assertEqual(content.todo(dict(input=task, tools=[call], receive=[1])), task + "\nexec\ncat\nmy file")

    def test_memory_origin_follows_recorded_sections_not_the_words(self):
        sections = [dict(kind="input", number=None), dict(kind="input", number=3),
                    dict(kind="result"), dict(kind="received"), dict(kind="done")]
        turn = dict(input_map=dict(parts=[dict(p, length=9) for p in sections]))
        for i, expected in enumerate(("user_input", "todo_assignment", "tool_result", "sibling_reply", "child_reply")):
            row = dict(view="input", part="messages.1.user", offset=i * 9)
            self.assertEqual(_recall.window.passage_source(turn, row)["origin"], expected)
        row = dict(view="output", part="assistant.0", offset=0)
        self.assertEqual(_recall.window.passage_source(turn, row)["origin"], "model_output")

    async def test_parent_can_retrieve_visible_receipt_after_index_reopen(self):
        log = self.ctx.storage.journal("agent/logs")
        rec = dict(project="P", ticket="T", id="J", practices=_journal.Practices(log, {}, []))
        body = "labelalphabetaarchived"
        parts = [dict(kind="evidence", name="exec", invocation="2/0/0", length=10, prefix=5),
                 dict(kind="done", number=3, length=4, prefix=0),
                 dict(kind="evidence", name="exec", archived=True, length=8, prefix=0)]
        turn = dict(practice_id=4, status="done", input_ref=True, input_map=dict(parts=parts))
        log._stage([("practice", 4, turn)])
        log.revision += 1
        self.vectors["exec\nalpha"] = [1., 0.]
        with patch.object(_recall.window, "experience", return_value={"input": {"messages.1.user": body}}):
            for query, expected in (("alpha", "tool_result"), ("beta", "child_reply")):
                trace = dict(collection="practices", session="J")
                await _recall.search_memory(self.ctx, rec, dict(query=query), "input", trace)
                self.assertNotIn("vector_error", trace)
                self.assertEqual(trace["population"], 2)
                self.assertEqual([hit["rank"] for hit in trace["ranking"]], [1, 2])
                result = _recall.window.candidate(self.ctx, trace["ranking"][0], trace)
                self.assertEqual((result["text"], result["origin"]), (query, expected))
                if query == "alpha":
                    self.assertEqual(result["receipt"], "2/0/0")
                else:
                    self.assertEqual(result["source_practice"], 3)
                    self.assertEqual(trace["cache"]["indexed"], 0)
        self.assertFalse(any("label" in t or "archived" in t for t in self.sent))

    def test_memory_separates_decision_values_from_protocol(self):
        content = _recall.content
        decision = ('{"decision":{"todos":[{"input":"Read it","tools":[{"name":"archive",'
                    '"arguments":{"number":27}}]}],"following":[{"input":"Combine","tools":[],"receive":[1]}]}}')
        items = list(content.evidence({}, "output", "assistant.0", decision, _recall.passages))
        self.assertEqual(items, [(0, decision, "Read it\narchive\n27\nCombine")])
        for key in ("system", "tools", "messages.0.system"):
            self.assertFalse(list(content.evidence({}, "input", key, "Never embed this", _recall.passages)))

    def test_reading_a_record_does_not_create_a_record_but_a_failed_read_does(self):
        body = '{"text":"needle","chars":6}'
        for name, action in (("memory", ""), ("archive", ""), ("session_recall", ""),
                             ("context", "match"), ("context", "read"), ("context", "list"), ("exec", "")):
            for ok in (True, False):
                part = dict(kind="result", name=name, ok=ok, length=len(body), arguments=dict(action=action))
                turn = dict(input_map=dict(message_parts={"messages.3.tool": [part]}))
                rows = list(_recall.content.memory_parts(turn, "input", "messages.3.tool", body))
                keep = not ok or action == "list" or name == "exec"
                self.assertEqual([raw for _, raw, _ in rows], [body] if keep else [], (name, action, ok))

    def test_retry_and_parent_return_follow_frame_ancestry_without_hiding_siblings(self):
        turns = [dict(practice_id=1, input_kind="user"), dict(practice_id=2, input_kind="child"),
                 dict(practice_id=3, input_kind="retry", previous_in_frame=2),
                 dict(practice_id=4, input_kind="child"),
                 dict(practice_id=5, input_kind="resume", previous_in_frame=1)]
        rec = dict(id="session", practices=turns)
        for turn, start in zip(turns, [1, 2, 2, 4, 1]):
            filters = {}
            _recall.prior_practices(rec, turn, filters)
            self.assertEqual(filters, dict(before=turn["practice_id"], exclude_assignment=start))
        for t in turns:
            part = dict(kind="input", number=None if t["practice_id"] in (1, 5) else 1, length=4)
            t.update(input_ref=True, status="done", input_map=dict(parts=[part]))
        with patch.object(_recall.window, "experience", return_value={"input": {"messages.1.user": "same"}}):
            docs = _recall.memory_documents(self.ctx, rec, turns, "input", filters)
        self.assertEqual([row["origin"]["number"] for row in docs.values()], [2, 4])

    def test_all_passages_survive_shared_vectors_and_view_filters(self):
        index = self.ctx.storage.vectors("agent/logs", "memory", ["ranking"], 2)
        with index as db:
            rows = [(f"input/{i}", i // 5 + 1, "shared", "input", True, ["read"], dict(part=i))
                    for i in range(10)]
            rows.append(("output", 1, "shared", "output", True, [], dict(part=10)))
            db.update({"shared": [1., 0.]}, expected=0, revision=1, passages=rows)
        with index as db:
            size, hits = db.ranking([1., 0.], "input", {}, revision=1)
            self.assertEqual(size, 10)
            self.assertEqual([hit[2]["part"] for hit in hits], list(range(10)))
            size, exact = db.ranking([1., 0.], "input", {}, "input/7", revision=1)
            self.assertEqual((size, exact), (10, [("input/7", None, dict(part=7))]))
            size, earlier = db.ranking([1., 0.], "exchange", dict(before=2, tool="read"), revision=1)
            self.assertEqual((size, earlier), (5, hits[:5]))

    def test_cross_partition_rank_and_atomic_cursor(self):
        index = self.ctx.storage.vectors("agent/logs", "memory", ["test"], 2)
        with index as db:
            vectors = {str(n): [0., 1.] for n in range(4096)}
            vectors["winner"] = [1., 0.]
            db.update(vectors)
            ids = db.known(["winner", "0"])
            self.assertEqual(db.scores([1., 0.], set(ids.values())), {1: 0., 4097: 1.})
            self.assertEqual(len(db.scores([1., 0.])), 4097)
            db.update({}, expected=0, revision=1, passages=[("a", 1, "winner", "input", True, [], {})])
            with self.assertRaises(ValueError):
                db.update({}, expected=0, revision=2, owners=[1])
            with self.assertRaises(KeyError):
                db.update({}, expected=1, revision=2, owners=[1], passages=[("b", 1, "bad", "input", True, [], {})])
        with index as db:
            self.assertEqual(db.cursor(), 1)
            self.assertEqual(db.ranking([1., 0.], "exchange", {}, revision=1)[1], [("a", 1., {})])
            with self.assertRaises(ValueError):
                db.ranking([1., 0.], "exchange", {}, revision=0)

    def test_truncated_output_and_provider_error(self):
        first = dict(message=dict(content="unfinished"), done=False)
        report = _client.decode_sse([first, dict(error="prediction aborted, token repeat limit reached")])
        self.assertFalse(report["ok"])
        self.assertIn("token repeat limit reached", report["error"])
        block = "x" * 418 + "!"
        turn = dict(practice_id=3, messages=[dict(content="start" + block * 140)])
        note = _execute.rejection(turn, _contract.text("diagnostics", "length"))
        self.assertTrue(note["truncated"])
        self.assertEqual(turn["repeated_suffix"], dict(characters=419, copies=140))
        self.assertIn("140 identical", note["text"])
        self.assertNotIn(_contract.text("diagnostics", "repeat"), note["text"])
        self.assertIsNone(_execute.repeated_tail("abcdefg"))
