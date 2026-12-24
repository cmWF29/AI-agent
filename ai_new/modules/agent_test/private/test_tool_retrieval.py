"""Check tool indexing with a local vector store and a deterministic embedding stub."""
import copy
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from ai_new.modules.agent.todos.private import _execute, _recall, _tool_labels
from ai_new.modules.agent_common.codec.private import _codec
from ._prompt_fixture import bind_case
from .test_session_ownership import context


class ToolRetrievalTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.ctx = context(root.name)
        self.ctx.cfg = dict(todos=dict(embedding_model="fixture", embedding_url="http://127.0.0.1:11434/api/embed"))
        original = self.ctx.api.call

        def call(name, payload, caller=None):
            if name == "codec.json_encode":
                return _codec.json_encode(**payload)
            if name == "codec.digest":
                return _codec.digest(**payload)
            return original(name, payload, caller=caller)

        self.ctx.api.call = call
        self.tool = dict(name="inspect", module="fixture", desc="Inspect a record.",
                         params=[dict(name="action", required=True, variants={
                             "find": dict(required=["query"]), "browse": dict(optional=["limit"])}),
                                 dict(name="query", desc="Literal excerpt.", default="dynamic-default"),
                                 dict(name="limit", type="integer", minimum=1)])
        self.sent = []

        async def embed(ctx, texts):
            self.sent.extend(texts)
            return [[1., 0.] if "literal excerpt" in text.lower() else [0., 1.] for text in texts]

        self.enterContext(patch.object(_recall, "embed", embed))
        self.enterContext(patch.object(_recall, "fingerprint", AsyncMock(return_value="fixture-model")))

    async def lookup(self, *tools):
        turn = {}
        await _recall.candidates(self.ctx, list(tools), "literal excerpt", turn, automatic=True)
        trace = turn["retrieval"]
        self.assertNotIn("vector_error", trace)
        self.assertNotIn("label_error", trace)
        return trace

    async def test_explicit_search_includes_active_controls_without_granting_them(self):
        async def search(catalog, query):
            session = dict(controls=_execute.controls_for(catalog), catalog=catalog, practice_id=1, search_id=1)
            frame = dict(available={})
            with patch.object(_tool_labels, "record_search",
                              side_effect=lambda ctx, s, t, n, i: dict(method=t["method"], matches=t["ranking"][:3])):
                result = await _execute.search(self.ctx, frame, session, dict(collection="tools", query=query), "1/0")
            self.assertFalse(frame["available"].keys() & session["controls"].keys())
            return result

        catalog = {"exec": dict(name="exec", params=[], desc="Run a program.")}
        for name in ("publish", "todo", "memory", "exec"):
            result = await search(catalog, name)
            self.assertIn("exact ID · " + name, result)
        self.assertEqual(self.sent, [])
        await search(catalog, "deliver a file")
        self.assertTrue(any(text.startswith("publish") for text in self.sent))
        result = await search({}, "publish")
        self.assertNotIn("· publish", result)
        self.assertNotIn("exact ID", result)

    async def test_direct_tool_can_win_even_as_the_only_candidate(self):
        runner = dict(name="exec", module="fixture", desc="Read a literal excerpt.", params=[])
        for catalog in ({"exec": runner}, {"exec": runner, "other": dict(runner, name="other", desc="Other")}):
            items, trace = await _recall.suggest_tools(self.ctx, catalog, "literal excerpt", dict(practice_id=1))
            self.assertEqual(items[0], runner)
            self.assertEqual(trace["selected"][0], "exec")
            self.assertEqual(sum(item["name"] == "exec" for item in items), 1)

    async def test_parameter_edits_reindex_only_the_changed_document(self):
        fixed = dict(name="count", module="fixture", desc="Count records.", params=[])
        runner = dict(name="exec", module="fixture", desc="Always offered.", params=[])
        tools = self.tool, fixed, runner
        initial = await self.lookup(*tools)
        self.assertEqual(initial["cache"]["indexed"], 3)
        self.assertEqual(initial["selected"], ["inspect", "count", "exec"])
        self.assertEqual((await self.lookup(*tools))["cache"]["hits"], 3)
        self.tool["params"][1]["desc"] = "Regular expression."
        changed = await self.lookup(*tools)
        self.assertEqual(changed["cache"]["indexed"], 1)
        self.assertEqual(changed["cache"]["hits"], 2)
        self.assertEqual(changed["selected"], ["count", "exec", "inspect"])
        self.assertIn("Regular expression.", self.sent[-1])
        self.assertIn("Always offered.", "".join(self.sent))
        self.tool["params"][0]["variants"]["lookup"] = self.tool["params"][0]["variants"].pop("find")
        self.assertEqual((await self.lookup(*tools))["cache"]["indexed"], 1)
        self.assertIn("lookup", self.sent[-1])
        self.assertNotIn("find", self.sent[-1])

    def test_only_authored_descriptions_and_callable_fields_are_indexed(self):
        tool = dict(self.tool, module="project_command", desc="Runner fixed argv: private-command",
                    binding=dict(desc="Read a named record.", argv=["private-argument"], project="hidden-scope"),
                    arguments=dict(query="private-query"), returns=dict(summary="result-wrapper"))
        tool["params"].extend([
            dict(name="format", enum=["text", "html"]),
            dict(name="extra", type="object", properties=dict(
                locale=dict(type="string", description="Preferred language.", pattern="unused-regex")))])
        doc = _recall.tool_document(self.ctx, tool, dict(paths=[["Look up records"]]))
        for part in ("inspect", "Read a named record.", "Look up records", "find", "browse", "query",
                     "Literal excerpt.", "limit", "format", "text", "html", "locale", "Preferred language."):
            self.assertIn(part, doc["text"])
        for excluded in ("private-", "dynamic-default", "result-wrapper", "hidden-scope", "unused-regex",
                         "properties", "required", "optional", "variants", "minimum", "type", "enum"):
            self.assertNotIn(excluded, doc["text"])
        self.assertNotIn("private-", doc["origin"]["description"])

    async def test_stale_signature_is_visible_and_labels_survive_for_explicit_rebinding(self):
        catalog = {"inspect": self.tool}
        session = dict(catalog=catalog)
        save = dict(action="save", name="inspect", labels=["Look up records"])
        result = _tool_labels.operate(self.ctx, save, session)
        self.assertTrue(result["ok"], result)
        prior = copy.deepcopy(_tool_labels.read(self.ctx))
        first = await self.lookup(self.tool)
        self.assertEqual(first["ranking"][0]["paths"], [["Look up records"]])
        self.tool["params"][1]["desc"] = "Phrase to locate."
        second = await self.lookup(self.tool)
        self.assertEqual(second["ranking"][0]["paths"], [])
        old = prior["tools"]["inspect"]["signature"]
        fresh = _tool_labels.signature(self.ctx, self.tool)
        self.assertNotEqual(old, fresh)
        expected = dict(inspect=dict(stored=old, current=fresh))
        self.assertEqual(second["stale_routes"], expected)
        report = _tool_labels.operate(self.ctx, dict(action="pending"), session)
        self.assertEqual(report["stale_routes"], expected)
        self.assertEqual(_tool_labels.read(self.ctx), prior)
        show = _tool_labels.operate(self.ctx, dict(action="show", name="inspect"), session)
        self.assertEqual(show["stale"]["labels"], save["labels"])
        result = _tool_labels.operate(self.ctx, dict(save, revision=show["revision"]), session)
        self.assertTrue(result["ok"], result)
        restored = await self.lookup(self.tool)
        self.assertNotIn("stale_routes", restored)
        self.assertEqual(restored["ranking"][0]["paths"], [["Look up records"]])
