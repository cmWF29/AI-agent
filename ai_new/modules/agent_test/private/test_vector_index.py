"""Exercise the real vector engine and journal without invoking inference or tools."""
import tempfile
import unittest
from ai_new.modules.agent_test.private._prompt_fixture import bind_case
from unittest.mock import AsyncMock, patch
from hive_policy import policy

from ai_new.modules.agent.todos.private import _contract, _execute, _graph, _journal, _recall
from ai_new.modules.agent_common.llm.private import _client
from .test_session_ownership import context


class VectorIndexTest(unittest.IsolatedAsyncioTestCase):
    def test_memory_indices_are_distinct_from_ranking_and_bound_to_one_request(self):
        turn = dict(practice_id=20, memory_lookup=dict(shown=[
            dict(index=1, rank=7, number=4), dict(index=2, rank=1, number=16)]))
        item = dict(name="archive", arguments=dict(index=1, keyword="A", offset=3))
        bound = _recall.bind_memory(self.ctx, turn, item, {})
        self.assertEqual(bound["arguments"], dict(number=4, keyword="A", offset=3))
        self.assertEqual(item["arguments"], dict(index=1, keyword="A", offset=3))
        for bad in (dict(number=3, index=1), dict(index=0), dict(index=True), dict(index=3)):
            with self.assertRaises(_graph.Gap):
                _recall.bind_memory(self.ctx, turn, dict(item, arguments=bad), {})
        with self.assertRaises(_graph.Gap):
            _recall.bind_memory(self.ctx, dict(practice_id=21), item, {})
        turn["memory_lookup"]["shown"][0]["number"] = 20
        with self.assertRaises(_graph.Gap):
            _recall.bind_memory(self.ctx, turn, item, {})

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

    async def test_cold_query_overlaps_inventory_and_rechecks_before_reuse(self):
        import asyncio
        entered = asyncio.Event()
        checked = asyncio.Event()

        async def digest(ctx):
            checked.set()
            await asyncio.wait_for(entered.wait(), 2)
            return "new"

        async def compute(ctx, texts):
            entered.set()
            await asyncio.wait_for(checked.wait(), 2)
            return [self.vectors["alpha"]]

        with _recall.run_queries(lambda: False), patch.object(_recall, "fingerprint", digest), \
                patch.object(_recall, "embed", AsyncMock(side_effect=compute)) as calls:
            for reused in (False, True):
                with _recall.query_batch():
                    trace = {}
                    _, identity = await _recall.query_embedding(self.ctx, "alpha", "tools", trace)
                    self.assertEqual(identity, "new")
                    self.assertIn("inventory_ms", trace)
                    self.assertEqual("embedding_ms" in trace, not reused)
                    self.assertEqual(bool(trace.get("query_reused")), reused)
            self.assertEqual(calls.await_count, 1)

    async def test_inventory_is_bound_to_one_endpoint_and_decision(self):
        from ai_new.modules.agent.todos.private import _rerank
        endpoint = "http://localhost:9000"
        profile = dict(model="abc", base_url=endpoint + "/v1")
        self.ctx.cfg["llm"] = dict(ollama_ports=[9000, 9001], profiles=dict(pc=profile))
        with patch.object(self.ctx.api, "acall", AsyncMock(return_value={"ok": False}), create=True) as send:
            with _recall.query_batch():
                _rerank.remember_inventory(endpoint + "/api/tags", [{"name":"abc", "digest":"version"}])
                self.assertEqual(await _rerank.local_digest(self.ctx, "pc"), "version")
                self.assertEqual(send.await_count, 0)
                profile["base_url"] = "http://localhost:9001/v1"
                self.assertIsNone(await _rerank.local_digest(self.ctx, "pc"))
            profile["base_url"] = endpoint + "/v1"
            self.assertIsNone(await _rerank.local_digest(self.ctx, "pc"))
            self.assertEqual(send.await_count, 2)

    async def test_embedding_overlaps_refresh_but_index_uses_the_finished_generation(self):
        import asyncio
        entered = asyncio.Event()
        trace = {}
        async def refresh(*args):
            await asyncio.wait_for(entered.wait(), 2)
            trace["summaries"] = dict(generation="fresh", fallback="fallback")
            return {"summary": "ready"}
        async def embed(*args):
            entered.set()
            return [[1., 0.]]
        with patch.object(_recall, "summary_snapshot", refresh), patch.object(_recall, "embed", embed), \
                patch.object(self.ctx.storage, "vectors") as open_index:
            summaries, _ = await _recall.memory_query(self.ctx, {}, "text", ["p", "t", "s"], trace, "s")
        self.assertEqual(summaries, {"summary": "ready"})
        self.assertEqual(open_index.call_args.args[2][-1], "fresh")
        self.assertNotIn("fallback", open_index.call_args.args[2])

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

    def memory_sources(self, rows):
        turns = {}
        for hit in rows:
            number = hit["number"]
            current = turns.setdefault(number, dict(practice_id=number, input_ref=f"source/{number}",
                                                    status="done", messages=[]))
            if hit["view"] == "input":
                key = "messages.1.user"
                current["source"] = {key: hit["text"]}
                current["input_map"] = dict(parts=[dict(kind="input", prefix=0, length=len(hit["text"]))])
            else:
                current["messages"] = [dict(role="assistant", content=hit["text"])]
        self.enterContext(patch.object(_recall.window, "experience", side_effect=lambda ctx, sid, item:
                                       dict(input=item.get("source", {}), output={})))
        return dict(id="s", practices=turns)

    async def test_recalled_times_follow_each_observation_without_fabricating_missing_times(self):
        prior = dict(practice_id=2, started_at=0, responded_at=7)
        turn = dict(practice_id=3, started_at=29)
        rows = []
        for n, view, text in [(2, "output", "reply"), (2, "input", "goal"), (1, "input", "legacy")]:
            row = dict(number=n, view=view, part="digest", offset=0, limit=len(text), text=text)
            rows.append(dict(row, **_recall.window.passage_source(prior if n == 2 else {}, row)))

        async def search(ctx, rec, filters, view, trace):
            trace.update(ranking=rows, collection="practices")

        rec = self.memory_sources(rows)
        rec["practices"][2].update(prior)
        with patch.object(_recall, "search_memory", search), patch.object(
                _recall, "select_recall", AsyncMock(return_value=[1, 2, 3])):
            hits = await _recall.active_memory(self.ctx, rec, turn, "query")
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
        first = raw.index("row")
        self.assertEqual((page["searched_from"], page["offset"], page["match_offset"]), (0, first, first))
        self.assertIsNone(page["next_offset"])
        short = await _recall.archive_page(self.ctx, {}, dict(args, limit=3), {}, assignment=raw)
        self.assertEqual((short["text"], short["next_offset"]), ("row", first + 3))
        rest = await _recall.archive_page(self.ctx, {}, dict(args, offset=short["next_offset"]), {}, assignment=raw)
        self.assertEqual(short["text"] + rest["text"], page["text"])
        with self.assertRaisesRegex(_recall.graph.Gap, "No archive practice"):
            await _recall.archive_page(self.ctx, {"practices": []}, dict(args, number=12), {}, assignment=raw)
        encoded = _contract.codec().dumps(page, ensure_ascii=False)
        part = dict(kind="result", name="archive", ok=True, length=len(encoded))
        turn = dict(input_map=dict(message_parts={"messages.3.tool": [part]}), status="done")
        self.assertEqual(_recall.content.digests(turn, {"input": {"messages.3.tool": encoded}, "output": {}}, 1000)["input"], "")
        self.assertNotIn("hidden", encoded)

    async def test_automatic_memory_keeps_distinct_records_and_skips_only_same_record(self):
        turn = dict(practice_id=5)
        rows = [
            dict(number=4, view="output", part="digest", text="same", origin="model_output"),
            dict(number=3, view="input", part="digest", text="same", origin="user_input"),
            dict(number=3, view="output", part="digest", text="same", origin="model_output"),
            dict(number=4, view="output", part="digest", text="same", origin="model_output"),
            dict(number=2, view="input", part="digest", text="original", origin="user_input")]

        async def search(ctx, rec, filters, view, trace):
            trace["ranking"] = rows

        with patch.object(_recall, "search_memory", search), patch.object(
                _recall, "select_recall", AsyncMock(return_value=[1, 2, 3, 4])) as select:
            hits = await _recall.active_memory(self.ctx, self.memory_sources(rows), turn, "query")
        self.assertEqual(len(select.await_args.args[3]), 4)
        self.assertEqual(turn["memory_lookup"]["candidates"][3]["excluded"], "duplicate")
        self.assertEqual([(hit["number"], hit["view"], hit["text"]) for hit in hits],
                         [(4, "output", "same"), (3, "input", "same"),
                          (3, "output", "same"), (2, "input", "original")])
        self.assertEqual(turn["memory_lookup"]["selected"], 4)

    async def test_memory_selector_can_choose_the_last_user_candidate_without_a_prior_turn_cutoff(self):
        from types import SimpleNamespace
        limit = policy.recall.candidates
        rows = [dict(number=i, view="input", origin="user_input", part="digest", text=f"request {i}")
                for i in range(limit + 1, 0, -1)]
        rec = self.memory_sources(rows)

        async def search(ctx, rec, filters, view, trace):
            trace["ranking"] = rows

        for width in (limit, 3):
            config = SimpleNamespace(recall=SimpleNamespace(**dict(policy.recall.values(), candidates=width)))
            with patch.object(_recall, "search_memory", search), patch.object(_recall, "policy", config), \
                    patch.object(_recall, "select_recall", AsyncMock(return_value=[width])) as choose:
                hits = await _recall.active_memory(self.ctx, rec, dict(practice_id=limit + 2), "query")
            offered = choose.await_args.args[3]
            self.assertEqual([h["description"] for h in offered], [hit["text"] for hit in rows[:width]])
            self.assertEqual([hit["number"] for hit in hits], [rows[width - 1]["number"]])

    async def test_dispatched_child_retrieves_only_from_its_assignment(self):
        rec = dict(id="s", meta=dict(request_number=5), practices=[dict(practice_id=1)])
        seen = {}
        async def search(ctx, record, filters, view, trace):
            seen.update(filters, view=view)
            trace["ranking"] = []
        turn = dict(practice_id=2, input_kind="child")
        with patch.object(_recall, "search_memory", search):
            hits = await _recall.active_memory(self.ctx, rec, turn, "child's own assignment")
        self.assertEqual(hits, [])
        self.assertEqual(seen["query"], "child's own assignment")
        self.assertEqual(seen["before"], 2)
        self.assertEqual(seen["view"], "exchange")
        self.assertEqual(turn["memory_lookup"]["query"], "child's own assignment")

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

    async def test_full_frame_rank_without_an_assignment_anchor(self):
        self.vectors["alpha\nbeta"] = self.vectors["beta"]
        trace = dict(automatic=True)
        docs = {key: dict(text=key, origin={}) for key in self.vectors if "\n" not in key}
        await _recall.ranked(self.ctx, "alpha\nbeta", docs, "tools", trace)
        self.assertEqual(trace["shortlist"][0], "beta")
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
            self.assertEqual(trace["shortlist" if automatic else "selected"], ["one"])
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
        rec = dict(project="P", ticket="T", id="J", practices=_journal.Practices(log, {}))

        def add(number, status, text):
            return ("practice", number, dict(id=f"practice/{number}", practice_id=number, status=status,
                    input_ref=text, tool="read", executed=["inspect"],
                    input_map=dict(parts=[dict(kind="input", prefix=0, length=len(text))]),
                    messages=[dict(role="assistant", content="beta")],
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
        self.vectors.update({"Input: alpha": [1., 0.], "Decision: beta": [0., 1.], "Input: gamma": [-1., 0.]})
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
                    input_map=dict(parts=[dict(kind="input", prefix=0, length=len("a pointer only"))]),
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
                         {"Input: a pointer only", "Decision: {invalid model output / todo"})
        self.assertNotIn("raw arguments", str(docs))
        self.assertEqual({row["origin"]["part"] for row in docs.values()}, {"digest"})

    def test_retrieval_uses_content_and_preserves_offsets(self):
        content = _recall.content
        task = '[User input]\n{"input":"keep my literal JSON"}'
        header = "\n\n[Tool result 1 · exec]\n"
        body = "a long line of text " * 210 + "last line"
        text = task + header + body
        parts = [dict(kind="input", length=len(task), prefix=0),
                 dict(kind="result", name="exec", slot=0, length=len(header + body), prefix=len(header))]
        turn = dict(input_map=dict(parts=parts), status="done")
        record = content.digests(turn, {"input": {"messages.1.user": text}, "output": {}}, 1000)
        self.assertEqual(record["input"], "Input: " + " ".join(task.split()))
        self.assertEqual(record["source"], dict(origin="user_input"))
        self.assertNotIn("long line", record["input"])
        self.assertNotIn("last line", record["input"])
        call = dict(name="exec", arguments=dict(argv=["cat", "my file"]))
        self.assertEqual(content.tool_input(text, parts, [call]), task + "\nexec\ncat\nmy file")
        self.assertEqual(content.todo(dict(input=task, tools=[call], receive=[1])), task + "\nexec\ncat\nmy file")

    def test_memory_origin_follows_recorded_sections_not_the_words(self):
        content = _recall.content
        cases = [("input", None, "user_input"), ("input", 3, "todo_assignment"),
                 ("assignment", None, "todo_assignment"), ("received", 4, "sibling_reply"),
                 ("done", 5, "child_reply")]
        for kind, number, expected in cases:
            part = dict(kind=kind, number=number, length=4, prefix=0)
            if expected == "todo_assignment":
                part["authored"] = [dict(field="goal", start=0, length=4)]
            turn = dict(input_map=dict(parts=[part]), status="done")
            records = content.digests(turn, {"input": {"messages.1.user": "same"}, "output": {}}, 1000)
            source = dict(origin=expected)
            if kind in ("received", "done"):
                source["source_practice"] = number
            self.assertEqual(records["source"], source)
            row = dict(view="input", part="digest", offset=0, origin=expected)
            self.assertEqual(_recall.window.passage_source(turn, row)["origin"], expected)
        for kind, name in (("result", "exec"), ("evidence", "exec")):
            turn = dict(input_map=dict(parts=[dict(kind=kind, name=name, length=4)]), status="done")
            records = content.digests(turn, {"input": {"messages.2.tool": "body"}, "output": {}}, 1000)
            self.assertEqual(records["input"], "")
        turn = dict(practice_id=8, status="done", messages=[dict(role="assistant", content="done")])
        self.assertEqual(_recall.window.passage_source(turn, dict(view="output", part="digest", offset=0))["origin"],
                         "model_output")

    async def test_parent_can_retrieve_digest_after_index_reopen(self):
        log = self.ctx.storage.journal("agent/logs")
        rec = dict(project="P", ticket="T", id="J", practices=_journal.Practices(log, {}))
        body = "labelalphabetaarchived"
        parts = [dict(kind="evidence", name="exec", invocation="2/0/0", length=10, prefix=5),
                 dict(kind="done", number=3, length=4, prefix=0),
                 dict(kind="evidence", name="exec", archived=True, length=8, prefix=0)]
        turn = dict(practice_id=4, status="done", input_ref=True, input_map=dict(parts=parts))
        log._stage([("practice", 4, turn)])
        log.revision += 1
        with patch.object(_recall.window, "experience", return_value={"input": {"messages.1.user": body}}):
            trace = dict(collection="practices", session="J")
            await _recall.search_memory(self.ctx, rec, dict(query="beta"), "input", trace)
            self.assertNotIn("vector_error", trace)
            self.assertEqual(trace["population"], 1)
            result = _recall.window.candidate(self.ctx, trace["ranking"][0], trace)
            self.assertEqual((result["text"], result["origin"], result["source_practice"]),
                             ("Input: beta", "child_reply", 3))
            again = {}
            await _recall.search_memory(self.ctx, rec, dict(query="beta"), "input", again)
            self.assertEqual(again["cache"]["indexed"], 0)
        self.assertFalse(any("label" in t or "archived" in t for t in self.sent))

    async def test_indexed_summary_gets_its_tool_record_after_ranking_even_on_cache_hit(self):
        self.ctx.cfg["todos"]["summary_profile"] = "pc"
        self.ctx.api.acall = AsyncMock(return_value=dict(
            ok=True, finish="stop", content='{"task":"Check","outcome":"All delivered"}'))
        log = self.ctx.storage.journal("agent/logs")
        rec = dict(project="P", ticket="T", id="test", practices=_journal.Practices(log, {}))
        turn = dict(practice_id=1, status="done", input_ref=True, decision_mode="json_schema",
                    tool_calls=[dict(function=dict(name="context", arguments=dict(action="status")))],
                    observations={"1/0": dict(operation="context.status", invocation="1/0", ok=True,
                                              text="RECEIPT_BODY")})
        log._stage([("practice", 1, turn)])
        log.revision += 1
        with patch.object(_recall.window, "experience", return_value={"input": {"messages.1.user": "request"}}):
            for _ in range(2):
                trace = dict(collection="practices", session="test")
                await _recall.search_memory(self.ctx, rec, dict(query="beta"), "output", trace)
                row, = trace["ranking"]
                self.assertNotIn("tool_record", row)
                match = _recall.window.candidate(self.ctx, row, trace)
                self.assertIn("All delivered", match["text"])
                self.assertEqual(match["recorded_decision"], "Decision: context")
                self.assertEqual(match["tool_record"], "Submitted: context · Tool receipts: context.status 1/0 ok")
                self.assertNotIn("RECEIPT_BODY", str(match))
        self.assertEqual(self.ctx.api.acall.await_count, 1)
        self.assertEqual(trace["cache"]["indexed"], 0)
        self.assertIn("context.status ok", self.sent)
        self.assertFalse(any("All delivered" in text for text in self.sent))
        self.assertFalse(any("Tool receipts:" in text or "RECEIPT_BODY" in text for text in self.sent))

    async def test_journal_rechecks_the_selected_receipt_excerpt_on_each_automatic_lookup(self):
        from .test_memory_summary import Api, turn

        api = Api()
        api.reply = ('{"task":"Review","outcome":"Unverified assertion",'
                     '"excerpts":[{"invocation":"1/0","text":"Exact result"}]}')
        self.ctx.api.acall = api.acall
        self.ctx.cfg["todos"].update(summary_profile="pc", recall_selector=dict(enabled=True, profile="pc", think=False))
        log = self.ctx.storage.journal("agent/logs")
        body = '{"code":0,"out":"Other text. Exact result"}'
        prior = turn(1)
        prior["observations"] = {"1/0": dict(name="exec", ok=True, ref=dict(digest="receipt", chars=len(body)))}
        log._stage([("practice", 1, prior)])
        log.revision += 1
        rec = dict(project="P", ticket="T", id="test", practices=_journal.Practices(log, dict(last=1)))
        with patch.object(_recall.window, "experience", return_value={"input": {}}), \
                patch.object(_recall.window, "resolve", return_value=body):
            for generated in (1, 0):
                current = dict(practice_id=2)
                with _recall.query_batch():
                    hits = await _recall.active_memory(self.ctx, rec, current, "alpha")
                self.assertEqual(len(hits), 1, current)
                self.assertEqual(current["memory_lookup"]["summaries"]["generated"], generated)
                self.assertEqual(hits[0]["summary_excerpts"], [dict(invocation="1/0", text="Exact result")])
                messages = [{}, dict(content="Current input")]
                _recall.window.memory_quotes(dict(memories=hits), current, messages, [])
                visible = messages[1]["content"]
                self.assertIn('Receipt 1/0 · excerpt selected by pc · "Exact result"', visible)
                self.assertIn("Exact result", api.selections[-1]["messages"][0]["content"])
                self.assertNotIn("Unverified assertion", str((self.sent, api.selections, visible)))
                self.assertNotIn("Other text", str((self.sent, api.selections, visible)))
        self.assertIn("exec ok exit status 0\nExact result", self.sent)
        self.assertEqual(len(api.requests), 1)

    async def test_misleading_compression_keeps_failure_searchable_in_journal_and_fork(self):
        self.ctx.cfg["todos"]["summary_profile"] = "pc"
        self.ctx.api.acall = AsyncMock(return_value=dict(
            ok=True, finish="stop", content='{"task":"Other task","outcome":"Claimed success"}'))
        log = self.ctx.storage.journal("agent/logs")
        turns = [dict(practice_id=1, status="done", input_ref=True, messages=[dict(role="assistant", content="Reply")]),
                 dict(practice_id=2, status="done", input_ref=True, decision_mode="json_schema",
                      tool="exec", tool_calls=[dict(function=dict(name="exec", arguments=dict(command="probe-93")))],
                      observations={"2/0": dict(operation="exec", invocation="2/0", ok=False,
                                               process_code="command_not_found")})]
        log._stage([("practice", t["practice_id"], t) for t in turns])
        log.revision += 1
        rec = dict(project="P", ticket="T", id="test", practices=_journal.Practices(log, {}))

        async def embed(ctx, texts):
            for text in texts:
                for mechanical in ("probe-93", "Decision:", "Submitted:", "Receipts:", "Task:", "Outcome:", "2/0"):
                    self.assertNotIn(mechanical, text)
                if "command_not_found" in text:
                    self.assertNotIn("Claimed success", text)
            return [self.vectors["beta" if "command_not_found" in text else "alpha"] for text in texts]

        async def check(current):
            trace = dict(collection="practices", session=current["id"])
            await _recall.search_memory(self.ctx, current, dict(query="command_not_found"), "output", trace)
            self.assertNotIn("vector_error", trace)
            self.assertEqual([row["number"] for row in trace["ranking"]], [2, 1],
                             "The recorded failure must remain in the one output vector for its practice")
            hit = _recall.window.candidate(self.ctx, trace["ranking"][0], trace)
            self.assertEqual(hit["origin"], "model_summary")
            self.assertIn("Claimed success", hit["text"])
            self.assertEqual(hit["recorded_decision"], "Decision: exec")
            self.assertIn("exec 2/0 failed · No process started (command_not_found)", hit["tool_record"])

        with patch.object(_recall.window, "experience", return_value={"input": {}}), patch.object(_recall, "embed", embed):
            await check(rec)
            await check(rec)
            with _journal.private_archive({}, vectors={}):
                await check(dict(rec, practices=turns))

    async def test_stale_compression_keeps_the_verified_decision_in_automatic_selection_only(self):
        from .test_memory_summary import Api, turn
        from ai_new.modules.agent.todos.private import _summary

        api = Api()
        api.reply = '{"task":"Invented","outcome":"Claimed success"}'
        self.ctx.api.acall = api.acall
        self.ctx.cfg["todos"].update(summary_profile="pc", recall_selector=dict(enabled=True, profile="pc", think=False))
        log = self.ctx.storage.journal("agent/logs")
        prior = turn(1)
        prior["observations"]["1"]["ok"] = False
        log._stage([("practice", 1, prior)])
        log.revision += 1
        rec = dict(project="P", ticket="T", id="test", practices=_journal.Practices(log, dict(last=1)))
        trace = dict(collection="practices", session=rec["id"])
        with patch.object(_recall.window, "experience", return_value={"input": {}}) as experience:
            await _recall.search_memory(self.ctx, rec, dict(query="alpha"), "output", trace)
            indexed, = trace["ranking"]
            self.assertEqual(indexed["origin"], "model_summary")
            self.assertIn("Claimed success", _recall.window.candidate(self.ctx, indexed, trace)["text"])
            path = dict(module="agent/logs", path=_summary.store_path(log.uid))
            cached = self.ctx.api.call("store.read", path)["value"]
            row = cached["rows"]["1"]
            variants = {"missing": {}, "invalid": {"1": None}, "hash": {"1": dict(row, hash="different")},
                        "replaced": {"1": dict(row, generated_at="later")}, "bad field": {"1": dict(row, outcome=None)}}
            for name, rows in variants.items():
                with self.subTest(change=name):
                    updated = self.ctx.api.call("store.cas", dict(path, value=dict(cached, rows=rows)))
                    self.assertTrue(updated["ok"])
                    with self.assertRaisesRegex(_graph.Gap, "changed after this search"):
                        _recall.window.candidate(self.ctx, indexed, trace)
                    current = dict(practice_id=2)
                    with _recall.query_batch():
                        hits = await _recall.active_memory(self.ctx, rec, current, "alpha")
                    self.assertEqual(len(hits), 1, current)
                    candidate, = current["memory_lookup"]["candidates"]
                    self.assertTrue(candidate["stale_summary"])
                    self.assertEqual(candidate["origin"], "model_output")
                    hit, = hits
                    self.assertEqual((hit["origin"], hit["matched_origin"]), ("tool_receipt", "model_output"))
                    self.assertNotIn("summary_profile", hit)
                    self.assertNotIn("summarized_at", hit)
                    self.assertEqual(hit["text"], "exec 1/0 failed")
                    self.assertIn("exec 1/0 failed", hit["tool_record"])
                    prompt = api.selections[-1]["messages"][0]["content"]
                    self.assertNotIn("exec(command=ls)", prompt)
                    self.assertIn("exec 1/0 failed", prompt)
                    self.assertNotIn('"model_summary"', prompt)
                    messages = [{}, dict(content="Current input")]
                    _recall.window.memory_quotes(dict(memories=hits), current, messages, [])
                    self.assertIn("exec 1/0 failed", messages[1]["content"])
                    self.assertNotIn("exec(command=ls)", messages[1]["content"])
                    self.assertNotIn("Claimed success", str(messages) + prompt)
            experience.side_effect = _graph.Gap("Unavailable original")
            api.selections.clear()
            self.assertEqual(await _recall.active_memory(self.ctx, rec, dict(practice_id=2), "alpha"), [])
            self.assertFalse(api.selections)

    async def test_summary_retry_and_changed_config_replace_stale_vectors_without_journal_growth(self):
        self.ctx.cfg["pc_route"] = "local"
        self.ctx.cfg["todos"]["summary_profile"] = "pc"
        self.ctx.cfg["llm"] = dict(profiles=dict(pc=dict(model="first")))
        self.ctx.api.acall = AsyncMock(side_effect=[
            dict(ok=True, finish="length", content='{"task":"NEW","outcome":"TRUNCATED"}'),
            dict(ok=True, finish="stop", content='{"task":"NEW","outcome":"first"}'),
            dict(ok=True, finish="stop", content='{"task":"NEW","outcome":"second"}'),
            dict(ok=True, finish="stop", content='{"task":"","outcome":""}')])
        log = self.ctx.storage.journal("agent/logs")
        rec = dict(project="P", ticket="T", id="test", practices=_journal.Practices(log, {}))
        turn = dict(practice_id=1, status="done", input_ref=True,
                    messages=[dict(role="assistant", content="old")])
        log._stage([("practice", 1, turn)])
        log.revision += 1

        async def search():
            trace = dict(collection="practices", session="test")
            await _recall.search_memory(self.ctx, rec, dict(query="beta"), "output", trace)
            self.assertNotIn("vector_error", trace)
            texts = [_recall.window.candidate(self.ctx, hit, trace)["text"] for hit in trace["ranking"]]
            return texts, trace

        with patch.object(_recall.window, "experience", return_value={"input": {"messages.1.user": "Input here"}}):
            fallback, trace = await search()
            self.assertEqual(fallback, ["Decision: old"])
            self.assertEqual(trace["summaries"]["failed"], 1)
            self.assertEqual(trace["summaries"]["reason"], "incomplete_response")
            self.assertNotIn("TRUNCATED", str((trace, self.sent)))
            first, trace = await search()
            self.assertIn("Outcome: first", first[0])
            self.assertEqual(trace["summaries"]["pending"], 0)
            self.assertIn("old\nNEW\nfirst", self.sent)
            self.assertEqual(trace["ranking"][0]["origin"], "model_summary")
            self.ctx.cfg["pc_route"] = "relay"
            self.ctx.cfg["todos"]["embedding_url"] = "http://localhost:12345/api/embed"
            same, trace = await search()
            self.assertEqual(same, first)
            self.assertEqual(trace["cache"]["indexed"], 0)
            self.assertEqual(trace["summaries"]["calls"], 0)
            self.assertEqual(self.ctx.api.acall.await_count, 2)
            self.ctx.cfg["llm"]["profiles"]["pc"]["model"] = "another"
            changed, _ = await search()
            self.assertIn("Outcome: second", changed[0])
            template = _contract.section("summary")
            with patch.dict(template, system=template["system"] + " Updated."):
                empty, trace = await search()
                self.assertEqual(empty, ["Decision: old"])
                self.assertEqual(trace["summaries"]["pending"], 1)
            self.assertEqual(self.ctx.api.acall.await_count, 4)

    async def test_summary_backfill_updates_the_same_index_after_an_independent_lookup(self):
        self.ctx.cfg["todos"]["summary_profile"] = "pc"
        self.ctx.api.acall = AsyncMock(side_effect=[
            dict(ok=False, code="offline"),
            dict(ok=True, finish="stop", content='{"task":"Recovery","outcome":"Second"}'),
            dict(ok=True, finish="stop", content='{"task":"","outcome":""}'),
            dict(ok=True, finish="stop", content='{"task":"Recovery","outcome":"Third"}'),
            dict(ok=True, finish="stop", content='{"task":"Recovery","outcome":"First"}')])
        log = self.ctx.storage.journal("agent/logs")
        rec = dict(project="P", ticket="T", id="test", practices=_journal.Practices(log, {}))
        log._stage([("practice", i, dict(practice_id=i, status="done", input_ref=True,
                    messages=[dict(role="assistant", content=f"Original {i}")])) for i in (1, 2, 3)])
        log.revision += 1

        async def search():
            trace = dict(collection="practices", session="test")
            await _recall.search_memory(self.ctx, rec, dict(query="beta"), "output", trace)
            self.assertNotIn("vector_error", trace)
            return {r["number"]: _recall.window.candidate(self.ctx, r, trace)["text"] for r in trace["ranking"]}

        with patch.object(_recall.window, "experience", return_value={"input": {"messages.1.user": "Input here"}}), \
                patch.object(self.ctx.storage, "vectors", wraps=self.ctx.storage.vectors) as indexes:
            self.assertEqual(await search(), {i: f"Decision: Original {i}" for i in (1, 2, 3)})
            self.assertEqual(self.ctx.api.acall.await_count, 1)
            # A listing can refresh a summary without synchronizing an embedding index.
            await _recall.browse_memory(self.ctx, rec, {}, "output", {})
            updated = await search()
            self.assertEqual(updated, {1: "Decision: Original 1", 2: "Task: Recovery\nOutcome: Second",
                                       3: "Decision: Original 3"})
            third = await search()
            self.assertEqual(third[3], "Task: Recovery\nOutcome: Third")
            self.assertEqual(third[1], "Decision: Original 1")
            complete = await search()
            self.assertEqual(complete[1], "Task: Recovery\nOutcome: First")
            self.assertEqual(await search(), complete)
            self.assertEqual(self.ctx.api.acall.await_count, 5)
            self.assertEqual(len({str(call.args[2]) for call in indexes.call_args_list}), 1)
            self.assertEqual(self.sent.count("Original 1"), 1)
            self.assertEqual(log.revision, 1)

    def test_memory_keeps_submission_names_and_leaves_arguments_in_archive(self):
        content = _recall.content
        self.assertEqual(list(content.call_names([dict(function=dict(name="archive", arguments=dict(number=27))),
                                                  dict(function=dict(name="todo", arguments="  raw arguments "))])),
                         ["archive", "todo"])
        turn = dict(practice_id=3, status="waiting", messages=[dict(role="assistant", content="",
                    tool_calls=[dict(function=dict(name="todo", arguments=dict(input=dict(
                        goal="Read it", context="ctx", constraints="none", expected_output="reply"))))])])
        text = content.digests(turn, {"input": {}, "output": {}}, 480)["output"]
        self.assertEqual(text, "Decision: todo")
        self.assertNotIn("Read it", text)
        self.assertNotIn("tool_calls", text)

    def test_tool_receipts_never_become_memory_records(self):
        body = '{"text":"needle","chars":6}'
        for name, action in (("memory", ""), ("archive", ""), ("session_recall", ""),
                             ("context", "match"), ("context", "read"), ("context", "list"), ("exec", "")):
            for ok in (True, False):
                part = dict(kind="result", name=name, ok=ok, length=len(body), arguments=dict(action=action))
                turn = dict(input_map=dict(message_parts={"messages.3.tool": [part]}), status="done")
                records = _recall.content.digests(turn, {"input": {"messages.3.tool": body}, "output": {}}, 1000)
                self.assertEqual(records["input"], "", (name, action, ok))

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
            part = dict(kind="input", number=None if t["practice_id"] in (1, 5) else 1, length=4, prefix=0)
            if part["number"]:
                part["authored"] = [dict(field="goal", start=0, length=4)]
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
            size = policy.storage.vector_partition
            vectors = {str(n): [0., 1.] for n in range(size)}
            vectors["winner"] = [1., 0.]
            db.update(vectors)
            ids = db.known(["winner", "0"])
            self.assertEqual(db.scores([1., 0.], set(ids.values())), {1: 0., size + 1: 1.})
            self.assertEqual(len(db.scores([1., 0.])), size + 1)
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
