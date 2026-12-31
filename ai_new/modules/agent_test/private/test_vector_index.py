"""Exercise the real vector engine and journal without invoking inference or tools."""
import tempfile
import unittest
from ai_new.modules.agent_test.private._prompt_fixture import bind_case, native_reply, prompt, load, memory_result, MODULES
from ai_new.modules.agent_test.private._prompt_fixture import ranker_query, ranker_response
from unittest.mock import AsyncMock, patch
from hive_policy import policy

from ai_new.modules.agent.todos.private import _contract, _execute, _graph, _journal, _recall
from ai_new.modules.agent_common.llm.private import _client
from .test_session_ownership import context


class VectorIndexTest(unittest.IsolatedAsyncioTestCase):
    def test_memory_indices_are_distinct_from_ranking_and_bound_to_one_request(self):
        turn = dict(practice_id=20, memory_lookup=dict(shown=[
            dict(index=1, rank=7, number=4, view="input"), dict(index=2, rank=1, number=16, view="output")]))
        item = dict(name="memory", arguments=dict(action="read", index=1, keyword="A", offset=3))
        bound = _recall.bind_memory(self.ctx, turn, item, {})
        self.assertEqual(bound["arguments"], dict(action="read", number=4, view="input", keyword="A", offset=3))
        self.assertEqual(item["arguments"], dict(action="read", index=1, keyword="A", offset=3))
        self.assertEqual(bound["memory_reference"], dict(index=1))
        for view in ("input", "exchange"):
            read = dict(item, arguments=dict(action="read", index=2, view=view))
            resolved = _recall.bind_memory(self.ctx, turn, read, {})
            self.assertEqual(resolved["arguments"], dict(action="read", number=16, view=view))
            self.assertEqual(resolved["memory_reference"], dict(index=2, view=view))
        for bad in (dict(number=3, index=1), dict(index=0), dict(index=True), dict(index=3)):
            with self.assertRaises(_graph.Gap):
                _recall.bind_memory(self.ctx, turn, dict(item, arguments=dict(bad, action="read")), {})
        with self.assertRaises(_graph.Gap):
            _recall.bind_memory(self.ctx, dict(practice_id=21), item, {})
        turn["memory_lookup"]["shown"][0]["number"] = 20
        with self.assertRaises(_graph.Gap):
            _recall.bind_memory(self.ctx, turn, item, {})
        turn["memory_lookup"]["shown"][0] = dict(index=1, number=4)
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

        self.transport = _recall.embed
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

    async def test_embedding_admission_rotates_long_queries_and_preserves_failure_evidence(self):
        import asyncio
        import json
        from hive_policy import load_policy

        cfg = load_policy(MODULES / "agent_common/demand_engine/data/demands",
                          {"policy.recall.embedding_dispatch_chars": 4})
        self.assertEqual(cfg.pc.resident.embedding_parallel, 1)
        entered, release = asyncio.Event(), asyncio.Event()
        sent = []
        async def network(name, payload, caller):
            self.assertEqual(name, "net.request")
            self.assertEqual(payload["timeout"], cfg.defaults.todos.embedding_timeout)
            request = json.loads(payload["body"])
            self.assertFalse(request["truncate"])
            texts = request["input"]
            sent.append(texts)
            if len(sent) == 1:
                entered.set()
                await release.wait()
            if texts == ["fail"]:
                return {"ok": False, "error": "offline"}
            if texts == ["wide"]:
                return {"ok": False, "error": "exceeds context length"}
            return dict(ok=True, text=json.dumps(dict(embeddings=[
                [1, 0] if t in ("ABCD", "wi") else [0, 1] for t in texts])))

        def codec(name, payload, caller):
            return getattr(self.ctx.codec, name.split(".")[-1])(**payload)

        self.ctx.api.acall = network
        self.ctx.api.call = codec
        with patch.object(_recall, "policy", cfg), patch.object(_recall, "embed", self.transport):
            timeout = cfg.defaults.runtime.future_timeout
            async def lookup(query, trace):
                with _recall.query_batch():
                    return await _recall.query_embedding(self.ctx, query, "tools", trace)

            trace, neighbour = {}, {}
            long = asyncio.create_task(lookup("ABCDEFGHI", trace))
            await asyncio.wait_for(entered.wait(), timeout)
            short = asyncio.create_task(self.transport(self.ctx, ["near"]))
            await asyncio.sleep(0)
            self.assertEqual(sent, [["ABCD"]], "Queued work started its HTTP timeout before slot admission")
            release.set()
            (vector, _), _ = await asyncio.wait_for(asyncio.gather(long, short), timeout)
            self.assertEqual(sent, [["ABCD"], ["near"], ["EFGH"], ["I"]])
            self.assertEqual(trace["query_segments"], [4, 4, 1])
            self.assertAlmostEqual(vector[0] / vector[1], 4 / 5)
            sent.clear()
            rows = await self.transport(self.ctx, ["a", "bc", "d", "ef", "wide"])
            self.assertEqual(sent, [["a", "bc", "d"], ["ef"], ["wide"], ["wi"], ["de"]])
            self.assertEqual(len(rows), 5)
            self.assertAlmostEqual(rows[-1][0], rows[-1][1])
            sent.clear()
            left, right = {}, {}
            with _recall.query_batch():
                outcomes = await asyncio.gather(_recall.query_embedding(self.ctx, "fail", "tools", left),
                                                _recall.query_embedding(self.ctx, "fail", "checklists", right),
                                                return_exceptions=True)
            self.assertTrue(all(isinstance(exc, _graph.Gap) for exc in outcomes))
            self.assertEqual(sent, [["fail"]])
            for audit in (left, right):
                self.assertEqual(audit["vector_error"], "offline")
                for field in ("embedding_ms", "embedding_queue_ms", "embedding_transport_ms"):
                    self.assertGreaterEqual(audit[field], 0)
                    self.assertEqual(left[field], right[field])
            await asyncio.wait_for(lookup("next", neighbour), timeout)
            self.assertEqual(sent[-1], ["next"])
            resident = cfg.pc.resident.embedding_window
            source = "x" * (resident + 1)
            keys = []
            for width in (resident, resident - 1):
                if width != resident:
                    self.ctx.cfg["todos"]["embedding_context_length"] = width
                sent.clear()
                await self.transport(self.ctx, [source])
                self.assertEqual(sent, [[source[:width]], [source[width:]]])
                self.assertEqual(_recall.vector_key_text(self.ctx, "short"), "short")
                keys.append(_recall.vector_key_text(self.ctx, source))
            self.assertNotEqual(keys[0], keys[1])
            self.assertNotIn(source, set(keys))

    async def test_stopped_background_page_withdraws_from_embedding_queue(self):
        import asyncio
        import threading
        from contextvars import Context
        from unittest.mock import Mock
        from hive_policy import listener_slot

        db = Mock()
        db.existing_known.return_value = {}
        page = _recall._pending_page(self.ctx, db, None, "model-a", {"cold": ("text", [])}, {})
        stop = threading.Event()
        self.ctx.api.call = lambda name, payload, caller: getattr(self.ctx.codec, name.split(".")[-1])(**payload)
        self.ctx.api.acall = AsyncMock(side_effect=AssertionError("Cancelled page sent a request"))
        endpoint = _recall.embedding_endpoint(self.ctx)
        with patch.object(_recall, "embed", self.transport):
            async with listener_slot(endpoint, policy.pc.resident.embedding_parallel):
                blocked = asyncio.create_task(page(stop.is_set), context=Context())
                await asyncio.sleep(0)
                self.assertFalse(blocked.done())
                stop.set()
            self.assertFalse(await asyncio.wait_for(blocked, policy.defaults.runtime.future_timeout))
        self.ctx.api.acall.assert_not_called()
        db.range_failed.assert_not_called()
        db.resume.assert_not_called()
        self.assertIsNone(_recall._run_queries.get())

        # The runtime starts each page on a worker without the originating Todo's context.
        async def network(name, payload, caller):
            self.assertEqual(name, "net.request")
            self.assertIsNone(_contract._active.get(None))
            self.assertIsNone(_recall._query_meter.get())
            self.assertEqual(_recall._triggers.get(), ())
            self.assertFalse(_recall._run_queries.get()[1]())
            return dict(ok=True, text='{"embeddings":[[1,0]]}')

        self.ctx.api.acall = AsyncMock(side_effect=network)
        with patch.object(_recall, "embed", self.transport), _recall.run_queries(lambda: True), \
                _recall.query_batch([dict(origin="assignment", query="foreground")]):
            fresh = _recall._pending_page(self.ctx, db, None, "model-a", {"cold": ("text", [])}, {})
            self.assertFalse(await asyncio.create_task(fresh(lambda: False), context=Context()))
            self.assertTrue(_recall._run_queries.get()[1]())
        self.ctx.api.acall.assert_awaited_once()
        db.resume.assert_called_once_with({"cold": [1., 0.]}, staging=None)
        db.range_failed.assert_not_called()

    async def test_capabilities_share_a_query_but_memory_uses_unmodified_text(self):
        model, prefix = next(iter(load(MODULES / "agent/todos/data/prompts.yaml")["capability_queries"].items()))
        self.ctx.cfg["todos"]["embedding_model"] = model
        for expected in (prefix, "ALT_QUERY_PREFIX\n"):
            self.sent.clear()
            self.vectors[expected + "alpha"] = self.vectors["beta"]
            edit = {} if expected == prefix else {model: expected}
            with patch.dict(_contract.section("capability_queries"), edit), \
                    _recall.run_queries(lambda: False), _recall.query_batch():
                for scope in ("tools", "checklists", ["project", "ticket", "journal"]):
                    result, _ = await _recall.vector_queries(self.ctx, "alpha", scope, {})
                    self.assertEqual(result, self.vectors["beta" if isinstance(scope, str) else "alpha"])
            self.assertEqual(self.sent, [expected + "alpha", "alpha"])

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

    async def test_reranker_covers_utf8_ranges_and_reuses_only_complete_lease_batches(self):
        import json
        from ai_new.modules.agent.todos.private import _rerank
        from hive_policy import load_policy

        cfg = load_policy(MODULES / "agent_common/demand_engine/data/demands", {"policy.reranker.threshold": .8})
        port = cfg.pc.ports.reranker
        url = self.ctx.cfg["todos"]["reranker_url"] = f"http://127.0.0.1:{port}{cfg.reranker_model.path}"
        room = cfg.reranker.context_tokens - cfg.reranker.template_tokens
        query = "q" * room + "\u5b9e\u8df5"
        long = "\u65e5\U0001f31f" * room + "END"
        docs = [long, "separate", long]
        cache, requests = {}, []
        corrupt = True

        async def rank(name, payload, caller):
            self.assertEqual((name, payload["url"]), ("net.request", url))
            body = json.loads(payload["body"])
            requests.append(body)
            rows = [dict(index=i, relevance_score=.8 if doc.endswith("END") else .79)
                    for i, doc in enumerate(body["documents"])]
            if corrupt and body["query"].endswith("\u5b9e\u8df5"):
                rows[-1]["index"] = rows[0]["index"]
            return ranker_response(rows[::-1])

        with patch.object(_rerank, "policy", cfg), patch.object(self.ctx.api, "acall", rank, create=True):
            failed, trace, reused = {}, {}, {}
            self.assertIsNone(await _rerank.rerank_documents(self.ctx, query, docs, failed, cache=cache))
            self.assertEqual(failed["reason"], "invalid_ranking")
            self.assertEqual(cache, {})
            requests.clear()
            corrupt = False
            self.assertEqual(await _rerank.rerank_documents(self.ctx, query, docs, trace, cache=cache), [1, 3])
            self.assertEqual(await _rerank.rerank_documents(self.ctx, query, docs, reused, cache=cache), [1, 3])
            self.assertTrue(all(b["reused"] for b in reused["batches"]))
            self.assertEqual(requests, [b["request"] for b in trace["batches"]])
            self.assertEqual(trace["expected_model_sha256"], cfg.reranker_model.derived_sha256)
            requests.clear()
            with patch.dict(_contract.section("reranker_instructions"), knowledge="Review \u4e66 $$query"):
                revised = {}
                self.assertEqual(await _rerank.rerank_documents(self.ctx, query, docs, revised, cache=cache), [1, 3])
                self.assertEqual(requests, [b["request"] for b in revised["batches"]])
                for batch in revised["batches"]:
                    for start, end in batch["query_ranges"]:
                        self.assertEqual(batch["request"]["query"], ranker_query(
                            "knowledge", query[start:end], instruction="Review \u4e66 $query"))
        restored, grouped = {}, {}
        self.assertTrue(any(len(b["query_ranges"]) > 1 for b in trace["batches"]))
        for batch in trace["batches"]:
            req = batch["request"]
            for start, end in batch["query_ranges"]:
                self.assertEqual(req["query"], ranker_query("knowledge", query[start:end]))
                restored[start] = query[start:end]
            self.assertEqual(batch["pair_bytes"], sum(len(req["query"].encode()) + len(doc.encode()) +
                                                       cfg.reranker.template_tokens for doc in req["documents"]))
            parts = grouped.setdefault(req["query"], [{} for _ in docs])
            self.assertEqual(len(req["documents"]), len(set(req["documents"])))
            for text, ranges in zip(req["documents"], batch["document_ranges"], strict=True):
                self.assertLessEqual(len(req["query"].encode()) + len(text.encode()), room)
                for item in ranges:
                    parts[item["number"] - 1][item["start"]] = text
        for parts in grouped.values():
            self.assertEqual(["".join(p[i] for i in sorted(p)) for p in parts], docs)
        self.assertEqual("".join(restored[i] for i in sorted(restored)), query)

    async def test_reranker_request_budget_includes_each_pair_and_each_http_timeout(self):
        import json
        from ai_new.modules.agent.todos.private import _rerank
        from hive_policy import load_policy

        settings = MODULES / "agent_common/demand_engine/data/demands"
        self.ctx.cfg["todos"]["reranker_url"] = f"http://127.0.0.1:{policy.pc.ports.reranker}{policy.reranker_model.path}"
        with self.assertRaisesRegex(ValueError, "request_pair_bytes"):
            load_policy(settings, {"policy.reranker.request_pair_bytes": policy.reranker.context_tokens - 1})
        small = load_policy(settings, {"policy.reranker.request_pair_bytes": policy.reranker.context_tokens,
                                       "policy.reranker.timeout_seconds": 17})
        received = []
        fail = False

        async def rank(name, payload, caller):
            body = json.loads(payload["body"])
            received.append((body, payload["timeout"]))
            if fail and len(received) == 2:
                return dict(ok=False, status=0, code="unreachable", error="Transport timed out")
            rows = [dict(index=i, relevance_score=.95) for i in range(len(body["documents"]))]
            return ranker_response(rows)

        sample = [str(i) + "\u4e66" * 699 for i in range(10)]
        long = [f"Document {i}" for i in range(25)]
        with patch.object(self.ctx.api, "acall", rank, create=True):
            for cfg, query, docs in [(policy, "A", ["x" * 3800]), (policy, "B", sample),
                                     (small, "C", sample), (policy, "q" * 3800, long)]:
                with self.subTest(chars=len(query), count=len(docs)), patch.object(_rerank, "policy", cfg):
                    trace = {}
                    received.clear()
                    picks = await _rerank.rerank_documents(self.ctx, query, docs, trace)
                    self.assertEqual(picks, list(range(1, len(docs) + 1)))
                    self.assertEqual([d for body, _ in received for d in body["documents"]], docs)
                    self.assertEqual(len(received), len(trace["batches"]))
                    if len(docs) > 1:
                        self.assertGreater(len(received), 1)
                    for (body, timeout), b in zip(received, trace["batches"], strict=True):
                        self.assertEqual(timeout, cfg.reranker.timeout_seconds)
                        self.assertEqual(body["query"], ranker_query("knowledge", query))
                        cost = sum(len(doc.encode()) + len(body["query"].encode()) + cfg.reranker.template_tokens
                                   for doc in body["documents"])
                        self.assertEqual(b["pair_bytes"], cost)
                        self.assertLessEqual(cost, cfg.reranker.request_pair_bytes,
                                             "Reranker batch did not charge every query-document pair")
                        self.assertIn("queued_ms", b)
                        self.assertIn("request_ms", b)
            fail, trace, cache = True, {}, {}
            received.clear()
            self.assertIsNone(await _rerank.rerank_documents(self.ctx, "B", sample, trace, cache=cache))
            self.assertEqual(len(received), 2)
            self.assertEqual(trace["batches"][-1]["error"], "Transport timed out")
            self.assertEqual(trace["state"], "unavailable")
            self.assertNotIn("selected", trace)
            self.assertEqual(cache, {})

    async def test_vector_order_and_automatic_limits_follow_the_contract(self):
        from hive_policy import load_policy
        from ai_new.modules.agent.todos.private import _rerank
        directory = MODULES / "agent_common/demand_engine/data/demands"
        query = "Read. Write"
        docs = {k: dict(text=k, origin={}) for k in "zyxw"}
        rows = {k: dict(path=[k], overview=k) for k in docs}
        # y and z tie only at display precision. x and w actually tie.
        scores = {"z": .99, "y": .9899999999, "x": -.4, "w": -.4}
        for count, depth in ((1, 2), (2, 3)):
            config = load_policy(directory, {"policy.recall.candidates": depth,
                                            "policy.recall.automatic_tools": count, "policy.recall.automatic_notes": 1,
                                            "policy.recall.automatic_memory": 1})
            self.ctx.cfg["todos"]["recall_selector"] = dict(enabled=True, backend=config.reranker.backend)
            with patch.object(_recall, "policy", config), patch.object(_rerank, "policy", config), \
                    patch.object(_recall, "score_documents", AsyncMock(return_value=scores)):
                trace = dict(automatic=True)
                ordered = await _recall.ranked(self.ctx, query, docs, "tools", trace)
                self.assertEqual(ordered, ["z", "y", "w", "x"], "Use full precision, then deterministic ties")
                self.assertEqual(trace["shortlist"], ordered[:depth])
                audit = dict(query=query, source="todo")
                matches = await _recall.choose_notes(self.ctx, rows, audit, scores)
                self.assertEqual([item["id"] for item in matches], ["z"])
                self.assertEqual([item["id"] for item in audit["shortlist"]], ordered[:depth])
                for kind, size in (("tools", count), ("notes", 1)):
                    values = [scores[k] for k in ordered[:depth]]
                    evidence = {}
                    chosen = _recall.select_vector(self.ctx, kind, values, evidence)
                    self.assertEqual(chosen, list(range(1, size+1)))
                    self.assertEqual(evidence["rerank"]["backend"], "vector")
                    self.assertEqual(evidence["rerank"]["scores"],
                                     [dict(number=n, score=score) for n, score in enumerate(values, 1)])
                    self.assertNotIn("operations", evidence["rerank"])
                    self.assertEqual(_recall.select_vector(self.ctx, kind, [], evidence), [])
                    self.assertFalse(evidence["rerank"]["selected"])
                self.ctx.cfg["todos"]["recall_selector"]["enabled"] = False
                self.assertIsNone(_recall.select_vector(self.ctx, "tools", values, evidence))
                self.assertFalse(evidence["rerank"]["selected"])

    async def test_memory_relevance_weight_only_reorders_qualified_competitors(self):
        from hive_policy import load_policy
        from ai_new.modules.agent.todos.private import _rerank
        demands = MODULES / "agent_common/demand_engine/data/demands"
        self.ctx.cfg["todos"].update(
            reranker_url=f"http://127.0.0.1:{policy.pc.ports.reranker}{policy.reranker_model.path}",
            recall_selector=dict(enabled=True, backend=policy.reranker.backend))
        field = "policy.recall.memory_relevance_weight"
        for bad in (-.1, 1.1, True, "1", float("nan")):
            with self.assertRaisesRegex(ValueError, "memory_relevance_weight"):
                load_policy(demands, {field: bad})
        texts = ["\u5b9e\u9a8c\u8bb0\u5f55", "\u5b9e\u9a8c\u8bb0\u5f55", "\u539f\u6587", "X"]
        rows = [dict(origin="user_input", practice=n, scope="root", description=s)
                for n, s in enumerate(texts, 1)]
        response = ranker_response([dict(index=i, relevance_score=score)
                                    for i, score in enumerate([1, 1, .9, .1])])
        for weight, limit, expected in ((1, 2, [1, 2]), (.75, 2, [1, 3]), (0, 2, [1, 3]), (.75, 4, [1, 2, 3])):
            config = load_policy(demands, {field: weight, "policy.recall.automatic_memory": limit})
            with patch.object(_rerank, "policy", config), patch.object(
                    self.ctx.api, "acall", AsyncMock(return_value=response), create=True) as send:
                trace = {}
                self.assertEqual(await _recall.select_recall(self.ctx, "memory", "read", rows, trace), expected)
                self.assertEqual(trace["rerank"]["ranked_documents"], [1, 2, 3])
                self.assertEqual(send.await_count, 1)

    async def test_memory_sentence_groups_preserve_offsets_and_leave_receipts_whole(self):
        import json
        from hive_policy import load_policy
        from ai_new.modules.agent.todos.private import _rerank, _content
        demands = MODULES / "agent_common/demand_engine/data/demands"
        defaults = load(demands / "platform-contract.yaml")["settings"]["recall"]
        maximum = defaults["memory_sentence_groups"]
        parts = ["Dr. Lin measured 3.14 m in the U.S. today. \r\n", "“记下读数？！”\r\n\r\n", "下一句。", "Last"]
        text = "".join(parts)
        spans = list(_rerank._sentence_ranges(text))
        self.assertEqual([text[a:b] for a, b in spans], parts)
        dense = "n.\r\n" * (maximum * 3)
        identity = _content.memory_identity()
        for count in (maximum, 2, 1):
            configured = load_policy(demands, {"policy.recall.memory_sentence_groups": count})
            with patch.object(_rerank, "policy", configured), patch.object(_content, "policy", configured):
                self.assertEqual(_content.memory_identity(), identity)
                groups = list(_rerank._sentence_ranges(dense))
                self.assertEqual(len(groups), count if count > 1 else 0)
                if groups:
                    self.assertEqual("".join(dense[a:b] for a, b in groups), dense)
                    self.assertTrue(all(dense[a:b].endswith("\r\n") for a, b in groups))
        self.ctx.cfg["todos"].update(
            reranker_url=f"http://127.0.0.1:{policy.pc.ports.reranker}{policy.reranker_model.path}",
            recall_selector=dict(enabled=True, backend=policy.reranker.backend))
        row = dict(origin="tool_receipt", description=text, scope="root", practice=1)
        response = ranker_response([dict(index=0, relevance_score=1)])
        with patch.object(self.ctx.api, "acall", AsyncMock(return_value=response), create=True) as send:
            self.assertEqual(await _recall.select_recall(self.ctx, "memory", "read", [row], {}), [1])
            doc, = json.loads(send.await_args.args[1]["body"])["documents"]
            self.assertTrue(doc.endswith(text))

    async def test_reranker_bad_contract_or_unknown_server_cannot_seed_scores(self):
        import json
        from ai_new.modules.agent.todos.private import _rerank
        self.ctx.cfg["todos"]["reranker_url"] = f"http://127.0.0.1:{policy.pc.ports.reranker}{policy.reranker_model.path}"
        cache = {}

        async def rejected(reason):
            trace = {}
            self.assertIsNone(await _rerank.rerank_documents(self.ctx, "Q", ["D"], trace, cache=cache))
            self.assertEqual((trace["state"], trace["reason"]), ("unavailable", reason))
            self.assertNotIn("selected", trace)
            self.assertEqual(cache, {})
            return trace

        with patch.object(self.ctx.api, "acall", AsyncMock(), create=True) as send:
            for group, key, invalid in (("reranker_instructions", "knowledge", "$query"),
                                        ("recall", "reranker_query", "$instruction $query $query")):
                with patch.dict(_contract.section(group)) as data:
                    del data[key]
                    for reason in ("missing_template", "invalid_template"):
                        trace = await rejected(reason)
                        self.assertEqual(trace["template"], group + "." + key)
                        data[key] = invalid
            with patch.dict(_contract.section("reranker_instructions"), knowledge="x" * policy.reranker.context_tokens):
                await rejected("context_length_exceeded")
            send.assert_not_awaited()
            scores = [dict(index=0, relevance_score=1)]
            send.return_value = dict(ok=True, status=200, text=json.dumps(dict(results=scores)))
            await rejected("reranker_model_mismatch")
            send.return_value = ranker_response(scores, model=policy.reranker_model.sha256)
            await rejected("reranker_model_mismatch")
            send.return_value = ranker_response(scores)
            self.assertEqual(await _rerank.rerank_documents(self.ctx, "Q", ["D"], {}, cache=cache), [1])
            self.assertEqual(send.await_count, 3)

    async def test_reranker_slots_cross_ticket_loops_and_survive_queue_and_handoff_cancellation(self):
        import asyncio
        from ai_new.modules.agent.todos.private import _rerank
        from hive_policy import load_policy
        from types import SimpleNamespace

        cfg = load_policy(MODULES / "agent_common/demand_engine/data/demands", {})
        self.assertGreater(cfg.reranker.parallel, 0)
        timeout = cfg.reranker.timeout_seconds
        first = "rank-a"
        second = "rank-b"
        admitted = []
        host = asyncio.get_running_loop()
        ready, remote = asyncio.Event(), asyncio.Event()
        release = {}

        async def occupy():
            gate = asyncio.Event()
            release.update(loop=asyncio.get_running_loop(), gate=gate)
            async with _rerank._slot(first):
                host.call_soon_threadsafe(ready.set)
                await asyncio.wait_for(gate.wait(), timeout)
            host.call_soon_threadsafe(remote.set)

        async def join(label, address):
            async with _rerank._slot(address):
                admitted.append(label)

        with patch.object(_rerank, "policy", SimpleNamespace(reranker=SimpleNamespace(parallel=1))):
            owner = asyncio.create_task(asyncio.to_thread(lambda: asyncio.run(occupy())))
            try:
                await asyncio.wait_for(ready.wait(), timeout)
                cancelled, next_one, final = [asyncio.create_task(join(i, first)) for i in range(3)]
                await asyncio.sleep(0)
                await asyncio.wait_for(join("independent", second), timeout)
                self.assertEqual(admitted, ["independent"])
                cancelled.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await cancelled
                release["loop"].call_soon_threadsafe(release["gate"].set)
                await asyncio.wait_for(remote.wait(), timeout)
                await asyncio.wait_for(asyncio.gather(next_one, final), timeout)
                self.assertEqual(admitted, ["independent", 1, 2])
            finally:
                if not remote.is_set() and release:
                    release["loop"].call_soon_threadsafe(release["gate"].set)
                await owner
            async with _rerank._slot(first):
                dropped = asyncio.create_task(join("abandoned", first))
                survivor = asyncio.create_task(join("survivor", first))
                await asyncio.sleep(0)
            dropped.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await dropped
            await asyncio.wait_for(survivor, timeout)
            self.assertEqual(admitted, ["independent", 1, 2, "survivor"])
            import hive_policy
            self.assertNotIn(first, hive_policy._listener_slots)

    async def test_multiline_trigger_is_embedded_once_without_prefix_weight(self):
        cfg = load(MODULES / "agent_common/demand_engine/data/demands/platform-contract.yaml")["settings"]["recall"]
        width = cfg["embedding_dispatch_chars"]
        text = ("alpha\n" + "beta" * cfg["query_chars"])[:min(width, cfg["query_chars"])]
        self.vectors[text] = self.vectors["beta"]
        for origin in ("assignment", "activity", "receipt"):
            self.sent.clear()
            with _recall.query_batch([dict(origin=origin, query=text)]):
                for scope in ("tools", "checklists", ["project", "ticket", "journal"]):
                    trace = {}
                    vector, _ = await _recall.vector_queries(self.ctx, text, scope, trace)
                    self.assertEqual(vector, self.vectors["beta"], "The single trigger vector was reweighted")
                    self.assertNotIn("assignment_chars", trace)
                event, _ = await _recall.vector_queries(self.ctx, "gamma", "checklists", {})
                self.assertEqual(event, self.vectors["gamma"])
                self.assertEqual(self.sent, [text, "gamma"])
        explicit, _ = await _recall.vector_queries(self.ctx, text, "tools", {})
        self.assertEqual(explicit, self.vectors["beta"])
        for long in ("alpha\n" + "beta" * 1024, "A0000020 " * 1104):
            self.sent.clear()
            parts = [long[start:start+width] for start in range(0, len(long), width)]
            for part in parts:
                self.vectors[part] = self.vectors["beta"]
            trace = {}
            explicit, _ = await _recall.vector_queries(self.ctx, long, "tools", trace)
            self.assertEqual(explicit, self.vectors["beta"])
            self.assertEqual(trace["query_segments"], list(map(len, parts)))
            self.assertEqual("".join(self.sent), long, "Explicit search dropped or duplicated a dispatch")

    def compound_assignment(self):
        parts = ["The morning bus leaves early", "Verify the new invoice", "Arrange the picnic"]
        query = parts[0] + "。 " + parts[1] + "，" + parts[2] + "."
        docs, rows = {}, {}
        for i, (letter, text) in enumerate(zip("pabc", [query, *parts])):
            direction = [float(j == i) for j in range(4)]
            self.vectors[text] = direction
            for number in range(1, 11):
                name = f"{letter}{number:02}"
                docs[name] = dict(text=name, origin=dict(description=name))
                rows[name] = dict(path=[name], overview="cue", focus="point", step="private step", tree=[])
                self.vectors[name] = self.vectors[_recall.checklist_document(rows[name])] = direction
        self.ctx.cfg["todos"]["recall_selector"] = dict(enabled=True, profile="pc", think=False, backend="chat")
        return query, parts, docs, rows

    async def test_compound_assignment_preserves_primary_and_reaches_selector(self):
        import json
        from ._prompt_fixture import selector_numbers, selector_choices
        query, parts, docs, rows = self.compound_assignment()
        primary = [k for k in docs if k.startswith("p")]
        expected = primary[:policy.recall.candidates]
        audit, trace, calls = {}, dict(automatic=True), []
        async def answer(name, request, caller=None):
            calls.append((name, request))
            kind = request["response_format"]["json_schema"]["name"].removesuffix("_selection")
            selected = selector_choices(kind, [len(expected)])
            return dict(ok=True, finish="stop", content=json.dumps(dict(selected=selected)))

        room = dict(ok=True, input_tokens=500, capacity=16384)
        with _recall.query_batch([dict(origin="assignment", query=query)]), \
                patch.object(self.ctx.api, "acall", answer, create=True), \
                patch.object(_recall._rerank, "measure", AsyncMock(return_value=room)):
            names = await _recall.ranked(self.ctx, query, docs, "tools", trace)
            notes = await _recall.select_note(self.ctx, {}, rows, {}, audit, query=query)
            picked = await _recall.select_recall(self.ctx, "tools", query,
                [dict(name=k, description=k) for k in names], trace)
        self.assertEqual(trace["shortlist"], expected)
        self.assertCountEqual(names, docs)
        self.assertEqual([item["id"] for item in audit["shortlist"]], expected)
        self.assertEqual([item["id"] for item in notes], expected[-1:])
        self.assertEqual([names[n-1] for n in picked], expected[-1:])
        self.assertEqual(self.sent.count(query), 1)
        self.assertFalse(set(parts) & set(self.sent), "Only the complete assignment is a retrieval query")
        self.assertEqual(len(calls), 2)
        for api, request in calls:
            self.assertEqual(api, "llm.chat")
            fields = request["response_format"]["json_schema"]["schema"]["properties"]
            self.assertEqual(selector_numbers(fields), list(range(1, len(expected)+1)))
            text = request["messages"][0]["content"]
            self.assertIn(query, text)
            self.assertIn(expected[-1], text)
            self.assertNotIn("b05", text)
            self.assertNotIn("private step", text)

    async def test_compound_assignment_limits_and_selector_pressure(self):
        import json
        from ._prompt_fixture import selector_numbers
        query, parts, _, rows = self.compound_assignment()
        depth = policy.recall.candidates

        def cost(ctx, request):
            fields = request["response_format"]["json_schema"]["schema"]["properties"]
            count = len(selector_numbers(fields))
            return dict(ok=True, input_tokens=500 if count <= room else 16384, capacity=16384)
        for room in (depth - 1, depth, depth + 1):
            audit = {}
            empty = dict(ok=True, finish="stop", content=json.dumps(dict(selected=[])))
            with _recall.query_batch([dict(origin="assignment", query=query)]), \
                    patch.object(self.ctx.api, "acall", AsyncMock(return_value=empty), create=True) as calls, \
                    patch.object(_recall._rerank, "measure", AsyncMock(side_effect=cost)):
                self.assertEqual(await _recall.select_note(self.ctx, {}, rows, {}, audit, query=query), [])
            self.assertEqual(calls.await_count, 2 if room < depth else 1)
            offered = [n for call in calls.await_args_list for n in selector_numbers(
                call.args[1]["response_format"]["json_schema"]["schema"]["properties"])]
            self.assertEqual(offered, list(range(1, depth+1)))
            self.assertFalse(set(parts) & set(self.sent))

    async def test_compound_assignment_fails_without_secondary_queries(self):
        query, parts, docs, rows = self.compound_assignment()
        embed = _recall.embed

        async def fail(ctx, texts):
            if query in texts:
                raise RuntimeError("primary query unavailable")
            return await embed(ctx, texts)

        with _recall.query_batch([dict(origin="assignment", query=query)]), \
                patch.object(_recall, "embed", fail):
            trace = dict(automatic=True)
            names = await _recall.ranked(self.ctx, query, docs, "tools", trace)
            self.assertEqual(names, [])
            self.assertEqual(trace["shortlist"], [])
            self.assertEqual(trace["vector_error"], "primary query unavailable")
            with self.assertRaisesRegex(RuntimeError, "primary query unavailable"):
                await _recall.select_note(self.ctx, {}, rows, {}, {}, query=query)
        self.assertFalse(set(parts) & set(self.sent))

    def memory_sources(self, rows):
        turns = {}
        for hit in rows:
            number = hit["number"]
            hit.setdefault("candidate", f"practice/{number}/{hit['view']}/{hit['part']}/{hit.get('offset', 0)}")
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
        return dict(id="s", practices=[turns[n] for n in sorted(turns)])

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
        rec["practices"][1].update(prior)
        with patch.object(_recall, "search_memory", search), patch.object(
                _recall, "select_recall", AsyncMock(return_value=[1, 2, 3])):
            hits = await _recall.active_memory(self.ctx, rec, turn, "query")
        self.assertNotIn("error", turn["memory_lookup"]["fulltext"])
        self.assertEqual([hit.get("elapsed_seconds") for hit in hits], [22, 29, None])
        messages = [{}, dict(content="current")]
        _recall.window.memory_quotes(dict(memories=hits), turn, messages, [])
        text = messages[1]["content"]
        self.assertNotIn("time unknown", text)
        self.assertNotIn("1970-01-01", text)
        self.assertNotIn("s before current practice", text)
        self.assertEqual(hits[0]["observed_at"], "1970-01-01T08:00:07+08:00")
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
        part = dict(kind="result", name="memory", operation="memory.read", ok=True, length=len(encoded))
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

    async def test_single_memory_source_fills_all_positions_and_exclusions_spend_none(self):
        limit = policy.recall.candidates
        text = "x" * (limit + 1)
        rec = dict(id="fixture", practices=[dict(practice_id=n, input_kind="user", input_ref=True,
                   todo=dict(role="root", goal=text)) for n in (1, 2)])

        def hit(n, offset):
            return dict(number=n, view="input", origin="user_input", part="user_input", offset=offset,
                        chars=len(text), limit=1, excerpt=True, candidate=f"{n}/{offset}", text=text[offset])

        primary = [hit(2, offset) for offset in reversed(range(len(text)))]
        excluded = dict(number=1, view="output", origin="model_output", status="waiting",
                        part="model_output", text="pending", offset=0, chars=7, limit=7,
                        candidate="practice/1/output/model_output/0")
        for others in ([], [excluded, dict(hit(1, 0), text="stale"), hit(1, 1)]):
            async def search(ctx, rec, filters, view, trace):
                trace["ranking"] = [dict(row, rank=i) for i, row in enumerate(primary + others, 1)]

            turn = dict(practice_id=3)
            with patch.object(_recall, "search_memory", search), patch.object(
                    _recall, "select_recall", AsyncMock(return_value=[limit, 1])) as select:
                matches = await _recall.active_memory(self.ctx, rec, turn, "trigger")
            self.assertNotIn("error", turn["memory_lookup"]["fulltext"])
            rows = select.await_args.args[3]
            expected = primary.copy()
            if others:
                expected.insert(1, others[-1])
                errors = [row["excluded"] for row in turn["memory_lookup"]["candidates"] if "excluded" in row]
                self.assertEqual(errors, ["unfinished", "missing_source"])
            self.assertEqual([(r["practice"], r["offset"]) for r in rows],
                             [(h["number"], h["offset"]) for h in expected[:limit]])
            self.assertEqual([r["position"] for r in matches], [limit, 1])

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

    async def test_returned_tool_output_and_replies_do_not_trigger_vector_queries(self):
        body = "error" * 104942
        chunks = ["inspect", "direct output", body, "reply" + body, "sibling" + body]
        parts = [dict(kind="input"), dict(kind="result", slot=0, name="exec", invocation="4/0"),
                 dict(kind="evidence", name="memory", operation="memory.read", invocation="3/1"),
                 dict(kind="done", invocation="3/0", authored_chars=5), dict(kind="received", authored_chars=7)]
        for item, text in zip(parts, chunks):
            item.update(length=len(text), prefix=0)
        receipts = [dict(invocation="4/0", name="exec", ok=True, visible_args=dict(argv=["cat", "file"])),
                    dict(invocation="3/1", name="memory", operation="memory.read", ok=True, visible_args=dict(action="read", number=7))]
        frame = dict(input="inspect", previous=3, results=receipts[:1], history=[dict(owner=3)])
        fragments = _recall.triggers(frame, "".join(chunks), parts)
        self.assertEqual(fragments, [])
        with _recall.query_batch(fragments) as query:
            self.assertEqual(query, "")
        self.assertEqual(self.sent, [])

    async def test_full_frame_rank_without_an_assignment_anchor(self):
        self.vectors["alpha\nbeta"] = self.vectors["beta"]
        trace = dict(automatic=True)
        docs = {key: dict(text=key, origin={}) for key in self.vectors if "\n" not in key}
        await _recall.ranked(self.ctx, "alpha\nbeta", docs, "tools", trace)
        self.assertEqual(trace["shortlist"][0], "beta")
        self.assertEqual(next(r["cosine"] for r in trace["ranking"] if r["candidate"] == "alpha"), 0.)
        self.assertEqual(self.sent.count("alpha"), 1)

    async def test_all_collections_rank_the_same_combined_work_text(self):
        self.ctx.cfg["todos"]["recall_selector"] = dict(enabled=True, backend="chat", profile="pc", think=False)
        self.vectors["middle"] = self.vectors["alpha\n\nbeta"] = [.8, .6]
        words = ["alpha", "middle", "beta"]
        docs = {name: dict(text=name, origin={}) for name in words}
        methods = {name: dict(path=[name], overview="cue", step="Hidden procedure.", focus="What changed?")
                   for name in words}
        for name in words:
            self.vectors[name + "\ncue"] = self.vectors[name]
        log = self.ctx.storage.journal("agent/logs")
        rec = dict(project="P", ticket="T", id="J", practices=_journal.Practices(log, {}))
        log._stage([("practice", n, dict(practice_id=n, input_ref=text, status="done",
                                         input_map=dict(parts=[dict(kind="input", prefix=0, length=len(text))])))
                    for n, text in enumerate(words, 1)])
        log.revision += 1

        def experience(ctx, sid, turn):
            return {"input": {"messages.1.user": turn["input_ref"]}, "output": {}}

        fragments = [dict(origin="assignment", query=word) for word in ("alpha", "beta")]
        with _recall.query_batch(fragments) as query, patch.object(_recall.window, "experience", experience):
            tools, memory, notes = dict(automatic=True), dict(automatic=True), {}
            await _recall.ranked(self.ctx, query, docs, "tools", tools)
            await _recall.search_memory(self.ctx, rec, dict(query=query), "input", memory)
            with patch.object(_recall, "select_recall", AsyncMock(return_value=[])) as selector:
                self.assertEqual(await _recall.select_note(self.ctx, {}, methods, {}, notes, query=query), [])
            self.assertEqual([m["name"] for m in selector.await_args.args[3]][0], "middle")
            self.assertEqual(self.ctx.storage.vector_inventory("agent/logs", ["checklists"]), [],
                             "Scoring a supplied method set must not publish it to the shared catalog.")
            self.assertEqual(query, "alpha\n\nbeta")
            for rows, key in ((tools["ranking"], "candidate"), (notes["shortlist"], "id"),
                              (memory["ranking"], "number")):
                self.assertEqual(rows[0][key], 2 if key == "number" else "middle")
                self.assertEqual(rows[0]["cosine"], 1.)
                self.assertNotIn("trigger", rows[0])
                self.assertEqual(len({r[key] for r in rows}), len(words))
            self.assertEqual(self.sent.count(query), 1)
            explicit = {}
            await _recall.ranked(self.ctx, query, docs, "tools", explicit)
            self.assertEqual(explicit["ranking"][0]["candidate"], "middle")
            self.assertNotIn("trigger", explicit["ranking"][0])
            self.assertEqual(self.sent.count(query), 1)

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

    async def test_catalog_revisions_and_scopes(self):
        async def search(rows, scope):
            trace = {}
            scores = await _recall.dense_scores(self.ctx, "find", rows, scope, trace)
            return scores, trace["cache"]["indexed"]

        self.assertEqual(await search(dict(a="alpha", b="beta"), "tools"), (dict(a=1., b=0.), 2))
        self.assertEqual(await search(dict(b="gamma"), "tools"), (dict(b=-1.), 1))
        self.assertEqual(await search(dict(c="alpha"), "checklists"), (dict(c=1.), 1))
        self.assertEqual(await search({"checklist/c": "alpha"}, "checklists"), ({"checklist/c": 1.}, 0))
        tools = dict(b=dict(text="gamma", origin=dict(description="gamma")))
        self.assertEqual(await _recall.score_documents(self.ctx, "find", tools, "tools", {}), {"b": -1.})
        self.tag.return_value = "model-b"
        self.assertEqual((await search(dict(b="gamma"), "tools"))[1], 1)
        self.tag.return_value = None
        for _ in range(2):
            self.assertEqual((await search(dict(b="gamma"), "tools"))[1], 1)
        self.tag.side_effect = ["model-a", "model-b"]
        with self.assertRaisesRegex(ValueError, "changed during retrieval"):
            await search(dict(c="new"), "tools")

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
        def experience(ctx, sid, turn):
            return {"input": {"messages.1.user": turn["input_ref"]}, "output": {"assistant.0": "beta"}}

        with patch.object(_recall.window, "experience", experience):
            self.assertEqual(await search(), [1, 2, 1, 3, 3])
        with patch.object(_recall.window, "experience", side_effect=AssertionError("Replayed unchanged records")):
            self.assertEqual(await search("input", before=3, tool="inspect"), [1, 2])
            self.assertEqual(await search("output"), [1, 3])
            self.assertEqual(await search("output", before=3, exclude_assignment=1), [1])
            self.assertEqual(await search("input", before=3, exclude_assignment=1), [2])
            self.assertEqual(await search(tool="missing"), [])
        publish(add(2, "done", "alpha"), add(1, "waiting", "gamma"))
        self.sent.clear()
        with patch.object(_recall.window, "experience", side_effect=experience) as renderer:
            self.assertEqual(await search(), [2, 2, 3, 1, 3])
            self.assertEqual(renderer.call_count, 2)
            self.assertEqual(len(self.sent), 1)
            rec["ticket"] = "different"
            self.assertEqual(await search("input"), [2, 1, 3])
            self.assertEqual(renderer.call_count, 5)

    def test_unanswered_or_rejected_entry_keeps_only_mapped_input_across_retries(self):
        import json
        task = "Original user input"
        request = dict(messages=[dict(role="system", content="PRIVATE"),
                                 dict(role="user", content=task + "DIAGNOSTIC")])
        mapping = dict(parts=[dict(kind="input", prefix=0, length=len(task)),
                              dict(kind="diagnostic", length=len("DIAGNOSTIC"))])
        partial = dict(message=dict(role="assistant", content="PARTIAL"))
        entry = dict(practice_id=1, input_ref=True, input_kind="user", input_map=mapping)
        retry = dict(entry, practice_id=2, status="done", dependencies=[dict(kind="retry", source=1)],
                     memory_lookup=dict(exclude_assignment=2), messages=[dict(role="assistant", content="Answer")])
        current = dict(practice_id=3, previous_in_frame=2)
        for status, wire in (("rejected", {}), ("interrupted", {}), ("failed", {}),
                             ("failed", dict(response=json.dumps(partial)))):
            with self.subTest(status=status, partial=bool(wire)), \
                    patch.object(_recall.window, "_payload", return_value=(request, wire)):
                first = dict(entry, status=status, error="DIAGNOSTIC")
                if status == "rejected":
                    first["messages"] = [dict(role="assistant", content="REJECTED")]
                rec = dict(id="session", practices=[first, retry])
                docs = _recall.memory_documents(self.ctx, rec, rec["practices"], "exchange", {})
                self.assertEqual(set(docs), {"practice/1/input/user_input/0", "practice/2/output/model_output/0"})
                item = docs["practice/1/input/user_input/0"]
                self.assertEqual(item["retrieval"], task)
                self.assertEqual(item["origin"]["origin"], "user_input")
                self.assertEqual(docs["practice/2/output/model_output/0"]["retrieval"], "Answer")
                for marker in ("PRIVATE", "PARTIAL", "REJECTED", "DIAGNOSTIC"):
                    self.assertNotIn(marker, str(docs))
                filters = {}
                _recall.prior_practices(rec, current, filters)
                self.assertEqual(filters["exclude_assignment"], 1)
                self.assertFalse(_recall.memory_documents(self.ctx, rec, rec["practices"], "input", filters))
                self.assertFalse(_recall.memory_documents(self.ctx, rec, [dict(first, input_map={})], "input", {}))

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
        self.assertEqual([row["text"] for row in docs.values()], ["a pointer only"])
        self.assertNotIn("raw arguments", str(docs))
        self.assertNotIn(original, str(docs))
        self.assertEqual({row["origin"]["part"] for row in docs.values()}, {"user_input"})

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
        self.assertEqual(list(content.current_assignment({}, text, parts[0])), [task])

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

    async def test_half_million_user_characters_resume_after_failure_and_finish_without_another_lookup(self):
        import asyncio
        import threading
        from ai_new.modules.agent_common.runtime.private._core import Runtime

        runtime = self.ctx.runtime = Runtime(self.ctx)
        self.addCleanup(runtime.shutdown)
        log = self.ctx.storage.journal("agent/logs")
        rec = dict(project="P", ticket="T", id="J", practices=_journal.Practices(log, {}))
        width, batch = policy.recall.digest_chars, policy.recall.embedding_batch
        text = "".join(str(i).ljust(width, "x") for i in range(1 + 500000 // width))[:500000]
        pieces = [text[i:i + width] for i in range(0, len(text), width)]

        def stage(number, goal):
            turn = dict(practice_id=number, status="done", input_ref=True, input_kind="user",
                        todo=dict(role="root", goal=goal), input_map=dict(parts=[dict(kind="input", length=3, prefix=0)]))
            log._stage([("practice", number, turn)])
            log.revision += 1

        async def search(*, collect_all=False):
            trace = {"automatic": True}
            page = await _recall.search_memory(self.ctx, rec, dict(query="beta"), "input", trace)
            self.assertNotIn("vector_error", trace)
            if collect_all:
                self.assertLess(len(trace["ranking"]), trace["population"])
                trace["ranking"].extend(page[2]())
            return trace

        def read(ctx, session, turn):
            return {"input": {"messages.1.user": turn["todo"]["goal"][:3]}}

        self.enterContext(patch.object(_recall.window, "experience", read))
        stage(1, text)
        with patch.object(runtime, "defer_index") as defer:
            first = await search()
            self.assertEqual(first["cache"]["pending_owners"], {"1": len(pieces) - batch})
            self.assertEqual(first["population"], batch, "Do not wait for every user range before selecting")
            self.assertEqual(len(self.sent), 1 + batch)
            self.assertIn(pieces[-1], self.sent)
            self.assertIn(pieces[(len(pieces) - 1) // 2], self.sent, "Start from the original midpoint")
            stale = defer.call_args.args[1]
            self.assertFalse(await stale(lambda: True))
            stage(2, "new")
            original = _recall.embed

            async def unavailable(ctx, texts):
                if any(text in pieces for text in texts):
                    raise _graph.Gap("Embedding server unavailable")
                return await original(ctx, texts)

            with patch.object(_recall, "embed", unavailable):
                partial = await search()
            self.assertTrue(partial["cache"]["range_failure"])
            self.assertEqual(partial["cache"]["pending_owners"], first["cache"]["pending_owners"])
            self.assertEqual({r["number"] for r in partial["ranking"]}, {1, 2})
            self.assertEqual(partial["population"], batch + 1)
            page = defer.call_args.args[1]
            self.sent.clear()
            with self.assertRaises(ValueError):
                await stale(lambda: False)
            self.assertEqual(len(self.sent), min(batch, policy.recall.background_embedding_batch))
        completed = threading.Event()

        async def finish(stopped):
            more = await page(stopped)
            if not more:
                completed.set()
            return more

        runtime.defer_index("J", finish)
        self.assertTrue(await asyncio.to_thread(completed.wait, policy.defaults.runtime.future_timeout))
        self.assertEqual(len(self.sent), len(pieces) - batch)
        self.assertEqual(len(set(self.sent)), len(self.sent), "Even a stale binding passes on its computed content")
        result = await search(collect_all=True)
        self.assertEqual(result["population"], len(pieces) + 1)
        self.assertEqual(result["cache"]["indexed"], 0)
        self.assertNotIn("pending_ranges", result["cache"])
        self.assertEqual(sorted(r["offset"] for r in result["ranking"] if r["number"] == 1),
                         list(range(0, len(text), width)))

    async def test_live_cold_history_stays_out_of_the_query_and_deleted_index(self):
        import sqlite3
        from ai_new.modules.agent_common.store.private import _journal as store

        log = self.ctx.storage.journal("agent/logs")
        goals = [f"short-{i}" for i in range(135)]
        log._stage([("practice", n, dict(practice_id=n, status="done", input_ref=True, input_kind="user",
                                         todo=dict(role="root", goal=goal))) for n, goal in enumerate(goals, 1)])
        log.revision += 1
        rec = dict(project="P", ticket="T", id="J", practices=_journal.Practices(log, dict(last=len(goals))))
        queue = self.enterContext(patch.object(self.ctx.runtime, "defer_index"))

        async def lookup():
            trace = dict(automatic=True)
            with _recall.run_queries(lambda: False), patch.object(store, "decode", wraps=store.decode) as decode:
                await _recall.search_memory(self.ctx, rec, dict(query="beta"), "input", trace)
                decode.assert_not_called()
            self.assertNotIn("vector_error", trace)
            self.assertEqual(trace["cache"]["indexed"], 0)
            return trace

        first = await lookup()
        self.assertEqual(first["cache"]["pending_practices"], len(goals))
        self.assertEqual(self.sent, ["beta"])
        batch = min(policy.recall.embedding_batch, policy.recall.background_embedding_batch)
        self.assertTrue(await queue.call_args.args[1](lambda: False))
        self.assertEqual(len(self.sent), 1 + batch)
        second = await lookup()
        self.assertEqual(second["population"], batch)
        self.assertEqual(second["cache"]["pending_ranges"], len(goals) - batch)
        self.assertEqual(self.sent[-1], "beta")
        self.assertEqual(len(self.sent), 2 + batch)
        late = queue.call_args.args[1]
        self.ctx.storage.erase_session_indexes("P", "T", "J", None)
        with self.assertRaises(sqlite3.OperationalError):
            await late(lambda: False)
        self.assertEqual(list((self.ctx.data_root / "agent/logs/vectors/memory").iterdir()), [])

    async def test_pending_ranges_follow_restart_profile_fork_and_deletion(self):
        import sqlite3
        from types import SimpleNamespace
        from ai_new.modules.agent_common.runtime.private._core import Runtime

        config = SimpleNamespace(recall=SimpleNamespace(**dict(policy.recall.values(), embedding_batch=2,
                                                              background_embedding_batch=1)))
        self.enterContext(patch.object(_recall, "policy", config))
        width = policy.recall.digest_chars
        text = "".join(str(n).ljust(width, "x") for n in range(10))
        log = self.ctx.storage.journal("agent/logs")
        log._stage([("practice", 1, dict(practice_id=1, status="done", input_ref=True, input_kind="user",
                    todo=dict(role="root", goal=text), input_map=dict(parts=[dict(kind="input", length=3, prefix=0)])))])
        log.revision += 1
        self.enterContext(patch.object(_recall.window, "experience", return_value={"input": {"messages.1.user": text[:3]}}))

        async def search(count):
            reopened = self.ctx.storage.journal("agent/logs", dict(id=log.uid, revision=log.revision))
            rec = dict(project="P", ticket="T", id="J", practices=_journal.Practices(reopened, {}))
            trace = {"automatic": True}
            await _recall.search_memory(self.ctx, rec, dict(query="beta"), "input", trace)
            self.assertNotIn("vector_error", trace)
            self.assertEqual(trace["population"], count)
            self.assertEqual(trace["cache"]["pending_ranges"], 10 - count)
            self.assertEqual(trace["cache"]["indexed"], 2)

        def restart():
            runtime = self.ctx.runtime = Runtime(self.ctx)
            self.addCleanup(runtime.shutdown)
            return self.enterContext(patch.object(runtime, "defer_index"))

        first = restart()
        await search(2)
        self.ctx.runtime.shutdown()
        again = restart()
        foreground, worker = [], first.call_args.args[1]
        original = _recall.embed

        async def overlap(ctx, texts):
            if len(texts) > 1:
                foreground.append(texts)
                with patch.object(_recall, "embed", original):
                    sent = len(self.sent)
                    self.assertTrue(await worker(lambda: False))
                    self.assertEqual(len(self.sent) - sent, config.recall.background_embedding_batch,
                                     "The background page must follow the changed batch without shrinking the foreground")
            return await original(ctx, texts)

        with patch.object(_recall, "embed", overlap):
            await search(4)
        self.assertEqual(len(foreground), 1, "Worker progress must not repeat the foreground page")
        old_page = again.call_args.args[1]
        self.tag.return_value = "model-b"
        with self.assertRaises(_graph.Gap):
            await old_page(lambda: False)
        await search(2)
        self.ctx.cfg["todos"]["embedding_model"] = "alternate"
        self.assertFalse(await again.call_args.args[1](lambda: False))
        self.ctx.cfg["todos"]["embedding_model"] = "local"
        self.tag.return_value = "model-a"
        with _journal.private_archive({}):
            await search(2)
            await search(4)
        self.assertEqual(again.call_count, 2, "A private index must not schedule background writes")
        await search(2)
        self.assertEqual(first.call_count, 1)
        index_dir = self.ctx.data_root / "agent/logs/vectors/memory"
        self.assertEqual(len(list(index_dir.glob("*.sqlite3"))), 1,
                         "Rotating the embedding model must not multiply the ticket budget")
        self.ctx.storage.erase_session_indexes("P", "T", "J", None)
        self.assertEqual(list(index_dir.iterdir()), [])
        with self.assertRaises(sqlite3.OperationalError):
            await again.call_args.args[1](lambda: False)
        self.assertEqual(list(index_dir.iterdir()), [], "A late page must not recreate a database or sidecar")

    async def test_foreground_embedding_priority_rotates_sessions_without_starving_pages(self):
        import asyncio
        import threading
        from contextlib import ExitStack

        runtime = self.ctx.runtime
        self.addCleanup(runtime.shutdown)
        endpoint = _recall.embedding_endpoint(self.ctx)
        with patch.dict(self.ctx.cfg["todos"], embedding_url=endpoint.replace("127.0.0.1", "localhost")):
            self.assertEqual(_recall.embedding_endpoint(self.ctx), endpoint)
        order = []
        started, release, independent, done = (threading.Event() for _ in range(4))
        timeout = policy.acceptance.join_seconds

        def page(key):
            async def run(stopped):
                order.append(key)
                if len(order) == 1:
                    started.set()
                    release.wait(timeout)
                if len(order) == 4:
                    done.set()
                return order.count(key) < 2
            return run

        async def other(stopped):
            independent.set()
            return False

        try:
            with ExitStack() as first:
                first.enter_context(_recall._foreground(self.ctx))
                for name in ("one", "two", "removed"):
                    runtime.defer_index(name, page(name), endpoint=endpoint)
                self.assertTrue(all(not job.get("future") for job in runtime._indexing.values()),
                                "A waiting index must leave workers free for foreground requests")
                runtime.cancel_index("removed")
                runtime.defer_index("independent", other, endpoint="another-port")
                self.assertTrue(await asyncio.to_thread(independent.wait, timeout))
                with _recall._foreground(self.ctx):
                    first.close()
                    self.assertTrue(await asyncio.to_thread(started.wait, timeout),
                                    "A later foreground request cannot starve the previous indexing turn")
                    self.assertEqual(order, ["one"])
                    self.assertFalse(runtime._indexing["two"].get("future"),
                                     "A shared endpoint may run only one background page")
                    active = runtime._indexing["one"]["future"]
                    release.set()
                    await asyncio.to_thread(active.result, timeout)
                    self.assertEqual(order, ["one"], "The next page must yield to the active foreground request")
            self.assertTrue(await asyncio.to_thread(done.wait, timeout))
            self.assertEqual(order, ["one", "two", "one", "two"], "Each finite page rejoins at the tail")
        finally:
            release.set()

    def test_cancelling_an_index_preserves_only_the_surviving_heads_wait(self):
        import threading
        from contextlib import ExitStack

        runtime = self.ctx.runtime
        self.addCleanup(runtime.shutdown)
        endpoint = _recall.embedding_endpoint(self.ctx)
        for cancel_head in (True, False):
            with self.subTest(cancel_head=cancel_head), ExitStack() as first, ExitStack() as second:
                ran = threading.Event()

                async def page(stopped):
                    ran.set()
                    return False

                first.enter_context(runtime.foreground_embedding(endpoint))
                runtime.defer_index("A", page, endpoint=endpoint)
                second.enter_context(runtime.foreground_embedding(endpoint))
                runtime.defer_index("B", page, endpoint=endpoint)
                survivor, removed = ("B", "A") if cancel_head else ("A", "B")
                job = runtime._indexing[survivor]
                runtime.cancel_index(removed)
                first.close()
                if cancel_head:
                    self.assertFalse(job.get("future") or ran.is_set(),
                                     "The new head must yield to requests active when it became eligible")
                with runtime.foreground_embedding(endpoint):
                    if cancel_head:
                        second.close()
                    self.assertTrue(ran.wait(policy.acceptance.join_seconds),
                                    "Removing a later page must not extend the head's existing wait")
                self.assertTrue(runtime.stop(survivor)["ok"])

    async def test_a_queued_page_yields_once_when_the_session_pool_is_full(self):
        import asyncio
        import threading
        from ai_new.modules.agent_common.runtime.private._core import Runtime

        self.ctx.cfg["runtime"] = dict(session_workers=1)
        runtime = self.ctx.runtime = Runtime(self.ctx)
        self.addCleanup(runtime.shutdown)
        endpoint = _recall.embedding_endpoint(self.ctx)
        busy, release, ran = (threading.Event() for _ in range(3))
        timeout = policy.acceptance.join_seconds

        def work(demand, data):
            busy.set()
            release.wait(timeout)

        async def page(stopped):
            ran.set()
            return False

        runtime._run_demand = work
        try:
            runtime.dispatch(dict(key="session", demand="ticket-run"))
            self.assertTrue(await asyncio.to_thread(busy.wait, timeout))
            runtime.defer_index("old", page, endpoint=endpoint)
            queued = runtime._indexing["old"]["future"]
            with _recall._foreground(self.ctx):
                self.assertTrue(queued.cancelled())
                self.assertFalse(runtime._indexing["old"].get("future"))
            granted = runtime._indexing["old"]["future"]
            with _recall._foreground(self.ctx):
                self.assertFalse(granted.cancelled())
                release.set()
                self.assertTrue(await asyncio.to_thread(ran.wait, timeout))
        finally:
            release.set()

    async def test_live_owner_overlaps_indexing_and_cancels_the_remaining_queue(self):
        import asyncio
        import threading
        from ai_new.modules.agent_common.runtime.private._core import Runtime

        runtime = Runtime(self.ctx)
        self.addCleanup(runtime.shutdown)
        busy, release, indexing, finish = (threading.Event() for _ in range(4))
        pages = []

        async def background(stopped):
            indexing.set()
            finish.wait(policy.acceptance.join_seconds)
            pages.append(stopped())
            return True

        def work(demand, data):
            runtime.defer_index("J", background)
            busy.set()
            release.wait(policy.acceptance.join_seconds)

        runtime._run_demand = work
        try:
            self.assertTrue(runtime.dispatch(dict(key="J", demand="ticket-run"))["ok"])
            self.assertTrue(await asyncio.to_thread(busy.wait, policy.acceptance.worker_seconds))
            self.assertTrue(await asyncio.to_thread(indexing.wait, policy.acceptance.worker_seconds))
            self.assertIn("J", runtime.active_keys())
            runtime.signal_stop("J")
        finally:
            release.set()
            finish.set()
            runtime.shutdown()
        self.assertEqual(pages, [True])
        self.assertFalse(runtime._indexing)

    async def test_session_wakeup_preserves_inflight_page_and_stop_joins_both(self):
        import asyncio
        import threading
        from ai_new.modules.agent_common.runtime.private._core import Runtime

        runtime = Runtime(self.ctx)
        entered, leave, awake, release = (threading.Event() for _ in range(4))
        timeout = policy.acceptance.worker_seconds

        async def page(stopped):
            entered.set()
            leave.wait(policy.acceptance.join_seconds)
            return not stopped()

        def work(demand, data):
            awake.set()
            release.wait(policy.acceptance.join_seconds)

        runtime._run_demand = work
        try:
            runtime.defer_index("J", page, identity="same", staging=True)
            self.assertTrue(await asyncio.to_thread(entered.wait, timeout))
            signal = runtime._indexing["J"]["stop"]
            self.assertTrue(runtime.dispatch(dict(key="J", demand="ticket-run"))["ok"])
            self.assertTrue(await asyncio.to_thread(awake.wait, timeout))
            self.assertFalse(signal.is_set(), "An ordinary dispatch must not discard a running batch")
            session = runtime._runs["J"]
            stop = asyncio.create_task(asyncio.to_thread(runtime.stop, "J"))
            self.assertTrue(await asyncio.to_thread(signal.wait, timeout))
            release.set()
            await asyncio.to_thread(session.result, timeout)
            self.assertFalse(stop.done(), "A destructive stop must also join the indexing worker")
            leave.set()
            self.assertTrue((await stop)["ok"])
            self.assertFalse(runtime._stopping_indexes)
        finally:
            leave.set()
            release.set()
            runtime.shutdown()

    async def test_changed_memory_owners_and_lookup_failures_cannot_reuse_a_stale_passage(self):
        from ai_new.modules.agent.todos.private import _dialogue
        log = self.ctx.storage.journal("agent/logs")
        rec = dict(project="P", ticket="T", id="J", practices=_journal.Practices(log, {}))
        length = _recall.policy.recall.digest_chars
        raw = "a" * length + "middle".ljust(length, "b") + "tail"
        turn = dict(practice_id=1, status="done", input_ref=True, input_kind="user",
                    todo=dict(role="root", goal=raw), input_map=dict(parts=[dict(kind="input", length=3, prefix=0)]))

        async def update(**changes):
            log._stage([("practice", 1, dict(turn, **changes))])
            log.revision += 1
            trace = dict(collection="practices", session="J")
            await _recall.search_memory(self.ctx, rec, dict(query="beta"), "input", trace)
            self.assertNotIn("vector_error", trace)
            return trace["ranking"]

        with patch.object(_recall.window, "experience", return_value={"input": {"messages.1.user": "aaa"}}):
            for change in ({}, {"status": "doing"}, {}, {"input_ref": None}, {}):
                rows = await update(**change)
                self.assertEqual(sorted(r["offset"] for r in rows), [] if change else [0, length, length * 2])
            self.assertEqual(_dialogue.indexed([dict(row, user_turn=1) for row in rows]), [1])
        for error, category in ((ValueError, "index"), (RuntimeError, "internal")):
            trace = {}
            with patch.object(_recall, "query_embedding", side_effect=error("PRIVATE-DIAGNOSTIC")), \
                    self.assertLogs(_recall.__name__, level="ERROR") as logged:
                await _recall.search_memory(self.ctx, rec, dict(query="beta"), "input", trace)
            self.assertIn("PRIVATE-DIAGNOSTIC", str(logged.output))
            self.assertNotIn("PRIVATE-DIAGNOSTIC", str(trace))
            self.assertEqual((trace["memory_failure"], trace["ranking"]), (category, []))

    async def test_child_reply_keeps_only_the_originating_practice_after_index_reopen(self):
        log = self.ctx.storage.journal("agent/logs")
        rec = dict(project="P", ticket="T", id="J", practices=_journal.Practices(log, {}))
        body = "labelalphabetaarchived"
        parts = [dict(kind="evidence", name="exec", invocation="2/0/0", length=10, prefix=5),
                 dict(kind="done", number=3, length=4, prefix=0),
                 dict(kind="evidence", name="exec", archived=True, length=8, prefix=0)]
        turn = dict(practice_id=4, status="done", input_ref=True, input_map=dict(parts=parts))
        child = dict(practice_id=3, status="done", input_ref=True, return_text="beta")
        log._stage([("practice", 3, child), ("practice", 4, turn)])
        log.revision += 1
        with patch.object(_recall.window, "experience", return_value={"input": {"messages.1.user": body}}):
            for attempt in range(2):
                trace = dict(collection="practices", session="J")
                await _recall.search_memory(self.ctx, rec, dict(query="beta"), "exchange", trace)
                self.assertNotIn("vector_error", trace)
                self.assertEqual(trace["population"], 1)
                row, = trace["ranking"]
                result = _recall.window.candidate(self.ctx, row, trace)
                self.assertEqual((result["text"], result["origin"], result["number"]), ("beta", "model_output", 3))
                if attempt:
                    self.assertEqual(trace["cache"]["indexed"], 0)
        self.assertFalse(any("label" in t or "archived" in t for t in self.sent))

    async def test_failed_receipt_keeps_literal_arguments_and_outcome_after_index_reopen(self):
        self.ctx.api.acall = AsyncMock(side_effect=AssertionError("Unexpected generation while indexing"))
        log = self.ctx.storage.journal("agent/logs")
        rec = dict(project="P", ticket="T", id="test", practices=_journal.Practices(log, {}))
        reply = native_reply(dict(here=[dict(name="exec", arguments=dict(argv=["probe-93"]))]))
        turn = dict(practice_id=1, status="done", input_ref=True, tool="exec",
                    tool_calls=reply["tool_calls"], messages=[dict(role="assistant", **reply)],
                    observations={"1/0": dict(operation="exec", invocation="1/0", ok=False,
                                              visible_args=dict(argv=["probe-93"]), process_code="command_not_found")})
        log._stage([("practice", 1, turn)])
        log.revision += 1
        with patch.object(_recall.window, "experience", return_value={"input": {}, "output": {}}):
            for attempt, source in enumerate((rec, rec, dict(rec, practices=[turn]))):
                trace = dict(collection="practices", session="test")
                await _recall.search_memory(self.ctx, source, dict(query="beta"), "output", trace)
                hits = [_recall.window.candidate(self.ctx, item, trace) for item in trace["ranking"]]
                submitted, = [item for item in hits if item["origin"] == "model_output"]
                self.assertEqual(submitted["part"], "submitted.1")
                self.assertIn("probe-93", submitted["text"])
                self.assertNotIn("command_not_found", submitted["text"])
                row, = [item for item in hits if item["origin"] == "tool_receipt"]
                self.assertEqual(row["origin"], "tool_receipt")
                for marker in ("probe-93", "command_not_found"):
                    self.assertIn(marker, row["text"])
                    self.assertTrue(any(marker in text for text in self.sent), self.sent)
                self.assertNotIn("summaries", trace)
                if attempt == 1:
                    self.assertEqual(trace["cache"]["indexed"], 0)
                    self.assertEqual(previous, row)
                previous = row
        self.ctx.api.acall.assert_not_awaited()

    async def test_journal_rechecks_the_selected_receipt_excerpt_on_each_automatic_lookup(self):
        from .test_memory_sources import Api, turn

        api = Api()
        self.ctx.api.acall = api.acall
        self.ctx.cfg["todos"].update(recall_selector=dict(enabled=True, profile="pc", think=False, backend="chat"))
        log = self.ctx.storage.journal("agent/logs")
        body = '{"code":0,"out":"Other text. Exact result"}'
        prior = turn(1)
        prior["observations"] = {"1/0": dict(name="exec", ok=True, ref=dict(digest="receipt", chars=len(body)))}
        log._stage([("practice", 1, prior)])
        log.revision += 1
        rec = dict(project="P", ticket="T", id="test", practices=_journal.Practices(log, dict(last=1)))
        with patch.object(_recall.window, "experience", return_value={"input": {}}), \
                patch.object(_recall.window, "resolve", return_value=body):
            for _ in range(2):
                current = dict(practice_id=2)
                with _recall.query_batch():
                    hits = await _recall.active_memory(self.ctx, rec, current, "alpha")
                self.assertCountEqual([(item["origin"], item["part"]) for item in hits],
                                      [("tool_receipt", "1/0"), ("model_output", "submitted.1")], current)
                submitted, = [item for item in hits if item["origin"] == "model_output"]
                self.assertIn("ls", submitted["text"])
                self.assertNotIn("Exact result", submitted["text"])
                self.assertNotIn("summaries", current["memory_lookup"])
                messages = [{}, dict(content="Current input")]
                _recall.window.memory_quotes(dict(memories=hits), current, messages, [])
                visible = messages[1]["content"]
                self.assertIn('stdout "Other text. Exact result"', visible)
                for text in (visible, api.selections[-1]["messages"][0]["content"]):
                    self.assertEqual(text.count("Exact result"), 1)
        self.assertTrue(any("Other text. Exact result" in text for text in self.sent), self.sent)

    def test_archive_digest_leaves_arguments_in_original_call(self):
        content = _recall.content
        self.assertEqual(list(content.call_names([dict(function=dict(name="memory", arguments=dict(action="read", number=27))),
                                                  dict(function=dict(name="todo", arguments="  raw arguments "))])),
                         ["memory", "todo"])
        turn = dict(practice_id=3, status="waiting", messages=[dict(role="assistant", content="",
                    tool_calls=[dict(function=dict(name="todo", arguments=dict(
                        goal="Read it", context="ctx", constraints="none", expected_output="reply")))])])
        text = content.digests(turn, {"input": {}, "output": {}}, 480)["output"]
        self.assertEqual(text, "Decision: todo")
        self.assertNotIn("Read it", text)
        self.assertNotIn("tool_calls", text)

    def test_incoming_receipts_never_become_authored_inputs(self):
        body = '{"text":"needle","chars":6}'
        for name, action in (("memory", "search"), ("memory", "find"), ("memory", "read"), ("memory", "conversation"),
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

    async def test_literal_search_and_read_share_public_parameters_and_receipt_facts(self):
        import json
        log = self.ctx.storage.journal("agent/logs")
        rec = dict(id="s", practices=_journal.Practices(log, {"last": 1}))
        path = "RUN_unique.csv"
        body = json.dumps(dict(ok=True, file=path, size=7, source="text", workspace_written=False))
        receipts = {
            "1/0": dict(name="publish", ok=True, file=path, ref=dict(digest="publish", chars=len(body)),
                        visible_args=dict(path=path, text="example", token="private-value")),
            "1/1": dict(name="exec", process=True, ok=False, process_code="spawn_failed"),
            "1/2": dict(name="archive", command_ref=dict(name="archive", revision="current"), ok=True),
            "1/3": dict(name="session_recall", process=True, ok=True),
            "1/4": dict(operation="memory.read", ok=True, visible_args=dict(query="replayed-only")),
        }
        log._stage([("practice", 1, dict(practice_id=1, status="done", input_ref=True, observations=receipts))])
        log.revision += 1
        with patch.object(_recall.window, "experience", return_value={"input": {}, "output": {}}), \
                patch.object(_recall.window, "resolve", return_value=body):
            for query, fields in ((path, {"arguments.path", "details.file"}), ("example", {"arguments.text"}),
                                  ("spawn_failed", {"details.code"}), ("archive", {"operation"}),
                                  ("session_recall", {"operation"}), ("private-value", set()),
                                  ("replayed-only", set())):
                result = await _recall.find_memory(self.ctx, rec, dict(query=query, source="tool"), dict(practice_id=2))
                self.assertEqual({r["part"].split("/public/")[-1] for r in result["matches"]}, fields, query)
                for hit in result["matches"]:
                    args = dict(number=hit["number"], view=hit["view"], part=hit["part"])
                    page = await _recall.archive_page(self.ctx, rec, args, {})
                    self.assertEqual(page["text"], query)

    async def test_text_postings_cover_original_exec_output_after_nul_and_refresh(self):
        import json
        log = self.ctx.storage.journal("agent/logs")
        rec = dict(id="s", practices=_journal.Practices(log, {"last": 1}))

        async def search(query):
            return await _recall.find_memory(self.ctx, rec, dict(query=query, source="tool"), dict(practice_id=2))

        def publish(text):
            body = json.dumps(dict(out=text))
            receipt = dict(operation="exec", invocation="1/0", ok=True, number=1,
                           ref=dict(digest="fixture", chars=len(body)))
            turn = dict(practice_id=1, input_ref=True, status="done", observations={"1/0":receipt})
            log._stage([("practice", 1, turn)])
            log.revision += 1
            return patch.object(_recall.window, "resolve", return_value=body)

        with patch.object(_recall.window, "experience", return_value={"input": {}, "output": {}}):
            with publish("head\x00TAILFOO"):
                for query in ("AI", "TAILFOO", "d\x00T"):
                    hit, = (await search(query))["matches"]
                    self.assertEqual(hit["offset"], "head\x00TAILFOO".index(query))
                    self.assertTrue(hit["text"].startswith(query))
                self.assertEqual((await search("d T"))["matches"], [], "Verify original codepoints after posting lookup")
            with publish("new\x00AFTER"):
                self.assertEqual((await search("TAILFOO"))["matches"], [])
                hit, = (await search("AFTER"))["matches"]
                self.assertEqual(hit["offset"], len("new\x00"))

    async def test_evicted_staging_and_publication_share_one_source_frontier(self):
        from hive_policy import load_policy
        from ai_new.modules.agent_common.store.private import _vectors
        config = load_policy(MODULES / "agent_common/demand_engine/data/demands", {
            "policy.storage.memory_hot_bytes": 131072, "policy.recall.embedding_batch": 4})
        self.enterContext(patch.object(_vectors, "policy", config))
        self.enterContext(patch.object(_recall, "policy", config))
        queue = self.enterContext(patch.object(self.ctx.runtime, "defer_index"))
        width = config.recall.digest_chars
        pieces = [str(i).ljust(width, "x") for i in range(64)]
        goal = "".join(pieces)
        turn = dict(practice_id=1, status="waiting", input_ref=True, input_kind="user",
                    todo=dict(role="root", goal=goal), input_map=dict(parts=[dict(kind="input", length=3, prefix=0)]),
                    memory_lookup=dict(cache=dict(model_digest="model-a", dimensions=1024)))
        self.enterContext(patch.object(_recall.window, "experience", return_value={"input": {"messages.1.user": goal[:3]}}))

        async def vectors(ctx, texts):
            self.sent.extend(texts)
            return [[1.] + [0.] * 1023 for _ in texts]

        self.enterContext(patch.object(_recall, "embed", vectors))

        async def drain():
            page = queue.call_args.args[1] if queue.called else None
            queue.reset_mock()
            while page and await page(lambda: False):
                pass

        for stage in (True, False):
            self.sent.clear()
            log = self.ctx.storage.journal("agent/logs")
            def session():
                reopened = self.ctx.storage.journal("agent/logs", dict(id=log.uid, revision=log.revision))
                return dict(project="P", ticket="T", id="J", practices=_journal.Practices(reopened, dict(last=1)))

            async def publish(row):
                log._stage([("practice", 1, row)])
                log.revision += 1
                trace = dict(automatic=True)
                with _recall.run_queries(lambda: False):
                    await _recall.search_memory(self.ctx, session(), dict(query="alpha"), "exchange", trace)
                self.assertNotIn("vector_error", trace)
                await drain()
                return trace

            if stage:
                await _recall.stage_input(self.ctx, session(), turn)
                self.assertTrue(await queue.call_args.args[1](lambda: False))
                queue.reset_mock()
                await _recall.stage_input(self.ctx, session(), turn)
                await drain()
                self.assertCountEqual(self.sent, pieces)
            waiting = await publish(turn)
            if stage:
                self.assertNotIn("pending_ranges", waiting["cache"], "Staging must survive physical eviction")
            self.assertCountEqual([s for s in self.sent if s != "alpha"], pieces)
            self.sent.clear()
            done = await publish(dict(turn, status="done", return_text="new reply"))
            self.assertTrue(done["cache"]["evicted"])
            self.assertNotIn("pending_ranges", done["cache"], "Finishing must not requeue completed input")
            self.assertEqual(self.sent, ["alpha", "new reply"])
            self.assertFalse(done["ranking"], "A changed owner must not expose an old binding")
            ready = dict(automatic=True)
            with _recall.run_queries(lambda: False):
                await _recall.search_memory(self.ctx, session(), dict(query="alpha"), "exchange", ready)
            self.assertTrue(any(hit["view"] == "input" and hit["status"] == "done" for hit in ready["ranking"]))
            self.sent.clear()
            revised = "changed".ljust(width, "x")
            await publish(dict(turn, status="done", return_text="new reply",
                               todo=dict(role="root", goal=revised + goal[width:])))
            self.assertEqual(self.sent, ["alpha", revised])
            # Resume sparse edits from the journal after a single background page.
            self.sent.clear()
            edited = [revised, *pieces[1:]]
            changed = []
            for n in range(1, len(edited), 3):
                edited[n] = f"change{n}".ljust(width, "x")
                changed.append(edited[n])
            row = dict(turn, status="done", return_text="new reply", todo=dict(role="root", goal="".join(edited)))
            log._stage([("practice", 1, row)])
            log.revision += 1
            for attempt in range(2):
                trace = dict(automatic=True)
                with _recall.run_queries(lambda: False):
                    await _recall.search_memory(self.ctx, session(), dict(query="alpha"), "exchange", trace)
                self.assertNotIn("vector_error", trace)
                if not attempt:
                    self.assertEqual(trace["cache"]["pending_practices"], 1)
                    self.assertTrue(await queue.call_args.args[1](lambda: False))
                    queue.reset_mock()
                else:
                    self.assertEqual(trace["cache"]["pending_ranges"],
                                     len(changed) - min(config.recall.background_embedding_batch, config.recall.embedding_batch))
                    await drain()
            self.assertCountEqual([s for s in self.sent if s != "alpha"], changed)

    async def test_evicted_passages_are_not_pending_and_lexical_recall_can_reheat_one(self):
        from hive_policy import load_policy
        from ai_new.modules.agent_common.store.private import _vectors
        config = load_policy(MODULES / "agent_common/demand_engine/data/demands", {
            "policy.storage.memory_hot_bytes": 131072, "policy.recall.embedding_batch": 4})
        self.enterContext(patch.object(_vectors, "policy", config))
        self.enterContext(patch.object(_recall, "policy", config))
        queue = self.enterContext(patch.object(self.ctx.runtime, "defer_index"))
        width = config.recall.digest_chars
        pieces = ["marker%04d "%i + str(i).ljust(width-11, "x") for i in range(64)]
        original = "".join(pieces)
        log = self.ctx.storage.journal("agent/logs")
        log._stage([("practice", 1, dict(practice_id=1, status="done", input_ref=True, input_kind="user",
                    todo=dict(role="root", goal=original), input_map=dict(parts=[dict(kind="input", length=3, prefix=0)])))])
        log.revision += 1
        self.enterContext(patch.object(_recall.window, "experience", return_value={"input": {"messages.1.user": original[:3]}}))

        def session():
            reopened = self.ctx.storage.journal("agent/logs", dict(id=log.uid, revision=log.revision))
            return dict(project="P", ticket="T", id="J", practices=_journal.Practices(reopened, dict(last=1)))

        async def vectors(ctx, texts):
            self.sent.extend(texts)
            return [[1.] + [0.] * 1023 for _ in texts]

        self.enterContext(patch.object(_recall, "embed", vectors))
        pending = len(pieces)
        while pending:
            trace = {}
            await _recall.search_memory(self.ctx, session(), dict(query="alpha"), "input", trace)
            self.assertNotIn("vector_error", trace)
            count = trace["cache"].get("pending_ranges", 0)
            self.assertLess(count, pending, "Eviction must not reset progress for the unfinished owner")
            pending = count
        self.assertTrue(trace["cache"]["evicted"])
        self.assertCountEqual([s for s in self.sent if s != "alpha"], pieces)
        hot = {hit["offset"] for hit in trace["ranking"]}
        colder = next(i for i in range(len(pieces)) if i * width not in hot)
        key = pieces[colder].split()[0]
        self.sent.clear()
        async def choose(ctx, kind, query, descriptions, audit):
            return [n for n, item in enumerate(descriptions, 1) if pieces[colder] in item["description"]]

        current = dict(practice_id=2)
        with patch.object(_recall, "select_recall", choose), _recall.run_queries(lambda: False):
            hits = await _recall.active_memory(self.ctx, session(), current, key)
        self.assertEqual([hit["text"] for hit in hits], [pieces[colder]], current)
        self.assertEqual(self.sent, [key])
        self.assertEqual(current["memory_lookup"]["promotion_queued"], 1)
        self.assertFalse(await queue.call_args.args[1](lambda: False))
        self.assertEqual(self.sent, [key, pieces[colder]])
        trace = {}
        await _recall.search_memory(self.ctx, session(), dict(query="alpha"), "input", trace)
        self.assertIn(colder * width, {hit["offset"] for hit in trace["ranking"]})
        self.assertEqual(trace["cache"]["indexed"], 0)
        with patch.object(_recall, "embed", side_effect=AssertionError("Literal reads are independent")):
            info = await _recall.find_memory(self.ctx, session(), dict(query="marker0001"), dict(practice_id=2))
            self.assertEqual(info["matches"][0]["offset"], width)
        log.path.unlink()
        with self.assertLogs(_recall.__name__, level="ERROR"), self.assertRaises(_graph.Gap):
            await _recall.find_memory(self.ctx, session(), dict(query="marker0001"), dict(practice_id=2))
        self.assertFalse(log.path.exists())

    def test_memory_hot_budget_reheats_cold_vectors_without_losing_occurrences(self):
        from hive_policy import load_policy
        from ai_new.modules.agent_common.store.private import _vectors
        demands = MODULES / "agent_common/demand_engine/data/demands"
        defaults = load(demands / "platform-contract.yaml")["settings"]["storage"]
        self.assertEqual(_vectors.policy.storage.memory_hot_bytes, defaults["memory_hot_bytes"])
        target = [1.] + [0.] * 1023
        identity = [["p", "a", "s"]]
        index = self.ctx.storage.vectors("agent/logs", "memory", identity, len(target))
        entries = [
            ("first", 1, "shared", "input", True, [], dict(origin="user_input", source_time=1)),
            ("second", 2, "shared", "output", True, [], dict(origin="model_output", source_time=2)),
            ("third", 3, "other", "input", True, [], dict(origin="todo_assignment", source_time=3)),
            ("last", 4, "recent", "output", True, ["read"], dict(origin="tool_receipt", source_time=4)),
        ]

        def page(db, tier="hot", **filters):
            size, rows = db.ranking(target, "exchange", dict(_tier=tier, **filters), revision=db.cursor())
            return size, [row[0] for row in rows]

        with index as db:
            db.update(dict.fromkeys(("shared", "other", "recent"), target), expected=0, revision=1,
                      passages=entries)
            self.assertEqual(page(db, "hot"), (4, ["first", "last", "second", "third"]))
        cap = index.path.stat().st_size
        small = load_policy(demands, {"policy.storage.memory_hot_bytes": cap})
        self.assertEqual(index.ranking(target, "exchange", dict(_skip=3), revision=1)[1][0][0], "third")
        self.assertEqual(index.warm(["first", "second", "absent"], 1), 1)
        with patch.object(_vectors, "policy", small), index as db:
            self.assertEqual(page(db, _take=1, _skip=2), (4, ["second"]))
            self.assertEqual(page(db, origin="user_input", since=1, until=2), (1, ["first"]))
            self.assertEqual(page(db, origin="model_output", until=2), (0, []))
            self.assertEqual(page(db, origin="todo_assignment"), (1, ["third"]))
            self.assertEqual(page(db, origin="tool_receipt", tool="read"), (1, ["last"]))
            self.assertEqual(db.warm(["third"], 0), 0)
            db.update({"new":target}, expected=1, revision=2, pending={"7":1},
                      passages=[("new", 5, "new", "input", True, [], {})])
            self.assertTrue(db.evicted, "A full SQLite file must evict rather than exceed its limit")
            self.assertEqual(page(db), (4, ["first", "last", "new", "second"]),
                             "A hit must protect both shared bindings and evict the oldest unselected vector")
            self.assertLessEqual(index.path.stat().st_size, cap, "Count every SQLite page in the ticket cap")
            with self.ctx.storage.vectors("agent/logs", "memory", identity, len(target)).detached() as fork:
                self.assertEqual(fork.warm(["last"], 2), 1)
                fork.update({}, expected=2, revision=3, owners=[2])
                self.assertEqual(page(fork)[0], 3)
            self.assertEqual(page(db)[0], 4)
            db.update(dict.fromkeys(map(str, range(500)), target))
            self.assertLessEqual(index.path.stat().st_size, cap, "Count staged vectors before publication")
            self.assertIn("499", db.known(["499"]))
            db.update({}, expected=2, revision=3, expected_pending={"7":1}, pending={},
                      passages=[("item"+str(n), n, str(n), "input", True, [], {}) for n in range(500)])
            self.assertIn("item499", page(db)[1])
            self.assertLessEqual(index.path.stat().st_size, cap)
        with patch.object(_vectors, "policy", small):
            self.assertEqual(index.promote({"shared":target}, entries[:2], revision=3), 2)
            with index as db:
                self.assertEqual(db.progress(), (3, {}))
                self.assertTrue({"first", "second"}.issubset(page(db)[1]))
                self.assertLessEqual(index.path.stat().st_size, cap)
                self.assertEqual(db.db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
        with index as db:
            db.update(dict.fromkeys(map(str, range(80)), target))
        self.assertGreater(index.path.stat().st_size, cap)
        with patch.object(_vectors, "policy", small), index as db:
            self.assertLessEqual(index.path.stat().st_size, cap, "Shrink before lowering SQLite max_page_count")
            self.assertEqual(db.progress(), (3, {}))
        tiny = load_policy(demands, {"policy.storage.memory_hot_bytes": 1})
        with patch.object(_vectors, "policy", tiny), index as db:
            self.assertTrue(db.disabled)
            self.assertFalse(index.path.exists())
        with index as db:
            self.assertFalse(db.disabled)

    def test_memory_replacement_and_deletion_retire_only_the_ticket_cache(self):
        import json
        import sqlite3
        from hashlib import sha256
        from ai_new.modules.agent_common.store.private import _vectors
        owner, other = ["p", "a", "s"], ["p", "b", "s"]
        vector = [1.,0.]

        def register(scope, model):
            return self.ctx.storage.vectors("agent/logs", "memory", [scope, "endpoint", model, "digest", None, "j"], 2)
        current, sibling = register(owner, "m1"), register(other, "m1")
        with sibling as db:
            db.update({"safe":vector})
        directory = current.path.parent

        def legacy():
            raw = json.dumps([1, "memory", [owner, "endpoint", "old", "digest", None, "j"], 2], separators=(",", ":"))
            path = directory / (sha256(raw.encode()).hexdigest() + ".sqlite3")
            db = sqlite3.connect(path)
            with db:
                db.execute("CREATE TABLE state(identity TEXT, cursor INTEGER)")
                db.execute("INSERT INTO state VALUES(?,0)", (raw,))
            db.close()
            return path
        old = legacy()
        self.assertEqual(_vectors.inventory(directory.parent, ["memory"], owner), [])
        with register(owner, "m1").detached():
            self.assertTrue(old.exists())
        with current as db:
            self.assertFalse(old.exists())
            db.update({"new":vector}, expected=0, revision=1)
        self.assertEqual(len(_vectors.inventory(directory.parent, ["memory"], owner)), 1)
        replacement = register(owner, "m2")
        with replacement as db:
            self.assertFalse(current.path.exists())
            self.assertEqual(db.cursor(), 0)
        with self.assertRaises(sqlite3.OperationalError):
            current.resume({"late":vector})
        legacy()
        self.ctx.storage.erase_session_indexes(*owner, None)
        self.assertEqual(list(directory.glob("*.sqlite3*")), [sibling.path])
        with sibling as db:
            self.assertIn("safe", db.known(["safe"]))
        with self.assertRaises(sqlite3.OperationalError):
            replacement.promote({"late":vector}, [("late",1,"late","input",True,[],{})], 0)
        self.assertFalse(replacement.path.exists())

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
        note = _execute.rejection(turn, prompt("diagnostics.length"), truncated=True)
        self.assertTrue(note["truncated"])
        self.assertEqual(turn["repeated_suffix"], dict(characters=419, copies=140))
        self.assertIn(prompt("rejection.truncated", copies=140, size=419), note["text"])
        self.assertNotIn(prompt("diagnostics.repeat"), note["text"])
        self.assertIsNone(_execute.repeated_tail("abcdefg"))
