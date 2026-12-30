"""Check tool indexing with a local vector store and a deterministic embedding stub."""
import asyncio
import copy
import json
from pathlib import Path
from types import SimpleNamespace

from scripts import local
from ai_new.modules.agent_common.config.private import _loader
from ai_new.modules.agent_common.tools.private import _commands
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from ai_new.modules.agent.todos.private import _execute, _journal, _recall, _rerank, _tool_search
from ai_new.modules.agent_common.codec.private import _codec
from ._prompt_fixture import MODULES, bind_case, load, registered_tools
from .test_session_ownership import context
from .test_ticket_path import TicketFixture, scripted_tools


class ToolSourcesTest(TicketFixture):
    def decisions(self, *steps):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Inspect the evidence")
        self.steps = iter(steps)
        self.run_ticket(ticket["pm"])
        self.assertEqual(len(self.offered), len(steps))
        timeline = self.invoke("ticket-replay", id=ticket["id"])["turns"]
        self.assertEqual(len(timeline), len(steps))
        turns = []
        for index, definitions in enumerate(self.offered):
            turn = self.invoke("ticket-replay", id=ticket["id"], number=index + 1)["detail"]
            self.assertEqual(turn["status"], timeline[index]["status"])
            if turn["status"] == "rejected":
                self.assertFalse(timeline[index]["executed"])
                self.assertFalse(turn.get("observations"))
            origins = turn["origins"]["tools"]
            self.assertEqual(set(origins), set(definitions))
            self.assertTrue(all(origins.values()), origins)
            self.assertNotIn("tool_sources", str(turn["input"]))
            references = turn["origins"]["references"]
            self.assertEqual(references, turn["tool_references"])
            self.assertFalse(set(references).intersection(definitions))
            self.assertNotIn("tool_references", str(turn["input"]))
            turns.append(turn)
        return turns

    def call(self, name, **args):
        return dict(here=[dict(name=name, arguments=args)])

    def test_generation_records_follow_real_calls_and_explicit_memory(self):
        calls = []

        async def measured(ctx, payload):
            if not payload.get("local_only"):
                calls.append("main")
                return dict(await self.fake_chat(ctx, payload), usage=dict(prompt_tokens=10, completion_tokens=2))
            grammar = payload["response_format"]["json_schema"]
            self.assertTrue(grammar.get("name"), grammar)
            calls.append(grammar["name"].removesuffix("_selection"))
            return dict(await self.fake_chat(ctx, payload), usage=dict(prompt_tokens=2000, cache_hit_tokens=0))

        self.ctx.api.substitute("llm.chat", measured)
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Original", meta=dict(limits=dict(tokens=100)))
        self.steps = iter(["First", self.call("memory", action="search", query="Original"), "Done"])
        self.run_ticket(ticket["pm"])
        self.invoke("ticket-message", id=ticket["id"], text="Recall prior work")
        self.run_ticket(ticket["pm"])
        replay = self.invoke("ticket-replay", id=ticket["id"])
        turns = replay["turns"]
        self.assertEqual([t["main_status"] for t in turns], ["answered"] * 3, calls)
        self.assertEqual(replay["lifetime"]["tokens"], 36)
        events = [e for t in turns for e in t["recall_events"] if e["state"] != "reused"]
        self.assertCountEqual([e["source"] for e in events], [k for k in calls if k != "main"])
        self.assertEqual(set(calls), {"main", "tools", "notes", "memory"})
        self.assertTrue(all(e["usage"]["cache_hit_tokens"] == 0 for e in events))
        self.assertEqual(calls.count("main"), 3)
        self.assertNotIn("recall_events", str(self.turn_messages))
        self.assertNotIn("reported_usage", str(self.turn_messages))
        self.assertNotIn("messages", str(events))
        lookup = self.invoke("ticket-replay", id=ticket["id"], number=2)["detail"]
        self.assertNotIn("summaries", lookup["memory_lookup"])
        self.assertNotIn("summaries", lookup["search"])
        self.assertIn("Original", str(lookup["search"]))
        self.assertEqual(turns, self.invoke("ticket-replay", id=ticket["id"])["turns"])
        self.steps = iter(["Branch"])
        branch = self.invoke("ticket-fork", id=ticket["id"], number=1, exchange=0, rebuild=True)
        self.assertEqual(branch["state"], "returned")
        self.steps = iter([self.call("memory", action="search", query="Original"), "Branch"])
        branch = self.invoke("ticket-fork", id=ticket["id"], number=2, exchange=0)
        self.assertEqual(branch["state"], "ready")
        self.assertNotIn("summaries", branch["memory_lookup"])
        self.assertIn("Original", branch["receipts"][0]["text"])
        finish = self.invoke("ticket-fork", cursor=branch["cursor"], id=ticket["id"], number=2, exchange=0)
        self.assertEqual(finish["state"], "returned")
        self.assertEqual(turns, self.invoke("ticket-replay", id=ticket["id"])["turns"])
        self.assertEqual(set(calls), {"main", "tools", "notes", "memory"})
        self.assertEqual(lookup, self.invoke("ticket-replay", id=ticket["id"], number=2)["detail"])

    def test_selector_events_exclude_sizing_and_reuse_but_include_failed_batches(self):
        bind_case(self)
        turn = dict(recall_events=[])
        calls = []

        async def sized(ctx, payload):
            ids = payload["response_format"]["json_schema"]["schema"]["properties"]["selected"]["items"]["enum"]
            return dict(ok=True, exact=True, capacity=10000, input_tokens=100 if len(ids) == 1 else 20000)

        async def answer(ctx, payload):
            calls.append(payload)
            if len(calls) == 2:
                return dict(ok=False, wire=dict(request="{}", response="{}"), usage=dict(prompt_tokens=7))
            if len(calls) == 3:
                raise RuntimeError("interrupted")
            return dict(await self.fake_chat(ctx, payload), usage=dict(prompt_tokens=0, completion_tokens=0))

        async def select():
            docs = [dict(description=k) for k in ("Alpha", "Beta")]
            with _recall.run_queries(lambda: False), _journal.record_recall(turn), \
                    patch.object(_rerank, "local_digest", return_value="offline"):
                for items in (docs[:1], docs, docs[1:]):
                    await _recall.select_recall(self.ctx, "tools", "Review", items, {})

        self.ctx.api.substitute("llm.input_size", sized)
        self.ctx.api.substitute("llm.chat", answer)
        asyncio.run(select())
        self.assertEqual(turn["recall_events"], [
            dict(source="tools", state="answered", usage=dict(prompt_tokens=0, completion_tokens=0)),
            dict(source="tools", state="reused"),
            dict(source="tools", state="failed", usage=dict(prompt_tokens=7)),
            dict(source="tools", state="failed")])
        self.assertEqual(len(calls), 3)

    def test_resumed_slot_preserves_usage_and_failed_main_response(self):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Inspect", meta=dict(limits=dict(rounds=1)))
        self.steps = iter([self.call("means", collection="manual", query="todo")])
        suspended = self.run_ticket(ticket["pm"], state="working")
        self.assertEqual(suspended["meta"]["exceeded"], "rounds")
        paused = self.invoke("ticket-replay", id=ticket["id"])
        self.assertEqual(paused["status"], "frozen")
        first, = paused["turns"]
        self.assertEqual(first["main_status"], "answered")
        self.assertTrue(first["recall_events"])
        self.assertIsNone(first["usage"])

        async def failed(ctx, payload):
            if payload.get("local_only"):
                return await self.fake_chat(ctx, payload)
            return dict(ok=False, wire=dict(request="{}", response="{}"), usage=dict(prompt_tokens=0))

        self.ctx.api.substitute("llm.chat", failed)
        self.invoke("ticket-unfreeze", id=ticket["id"])
        blocked = self.run_ticket(ticket["pm"], state="blocked")
        self.assertTrue(blocked["meta"]["recovery"])
        restored, error = self.invoke("ticket-replay", id=ticket["id"])["turns"]
        self.assertEqual(restored["executed"], ["means"])
        self.assertEqual(restored["recall_events"], first["recall_events"])
        self.assertEqual(error["main_status"], "failed")
        self.assertEqual(error["usage"], dict(prompt_tokens=0))

    @scripted_tools("publish")
    def test_first_readers_identify_publication_and_memory_receipts_then_expire(self):
        self.select_candidates = lambda kind, numbers: []
        published, searched, inspected, end = self.decisions(
            self.call("publish", path="answer.txt", text="Example"),
            self.call("memory", action="search", query="Earlier"),
            self.call("means", collection="manual", query="memory"), "Done")
        self.assertNotIn("ticket_read_doc", published["offered"])
        key, = published["observations"]
        self.assertTrue(published["observations"][key]["ok"])
        sources = searched["origins"]["tools"]
        self.assertEqual(sources["ticket_read_doc"],
                         [dict(kind="published_file", operation="publish", number=1, invocation=key)])
        key, = searched["observations"]
        self.assertTrue(searched["observations"][key]["ok"])
        search = searched["observations"][key]["search"]
        for name, reason in (("context", "search_reader"), ("memory", "memory_search")):
            expected = dict(kind=reason, number=2, invocation=key, operation="memory.search", search=search)
            group = "tools" if name == "memory" else "references"
            self.assertIn(expected, inspected["origins"][group][name])
            self.assertNotIn(expected, end["origins"][group].get(name, []))
        self.assertIn(dict(kind="direct"), end["origins"]["tools"]["memory"])
        self.assertNotIn("ticket_read_doc", inspected["origins"]["tools"])
        self.assertNotIn("published_file", str(self.turn_messages))

    def test_explicit_lookup_failed_call_and_correction_preserve_their_own_round(self):
        self.select_candidates = lambda kind, numbers: []
        lookup, failed, rejected, correction = self.decisions(
            self.call("means", collection="tools", query="ticket_read_doc"),
            self.call("ticket_read_doc", action="read", path="../missing.txt"),
            self.call("publish", path="unused", text="Rejected"), "End")
        key, = lookup["observations"]
        self.assertTrue(lookup["observations"][key]["ok"])
        self.assertIn(dict(kind="lookup", number=1, operation="means.tools", invocation=key,
                           search=lookup["observations"][key]["search"]),
                      failed["origins"]["tools"]["ticket_read_doc"])
        key, = failed["observations"]
        self.assertFalse(failed["observations"][key]["ok"])
        self.assertIn(dict(kind="failed_call", number=2, operation="ticket_read_doc.read", invocation=key),
                      rejected["origins"]["tools"]["ticket_read_doc"])
        self.assertEqual(rejected["status"], "rejected")
        restored = correction["origins"]["tools"]
        self.assertIn(dict(kind="correction", number=3), restored["ticket_read_doc"])
        self.assertIn(dict(kind="requested", number=3), restored["publish"])
        for row in (failed, rejected, correction):
            self.assert_no_automatic_recall(row)
        self.assertEqual(self.offered[3]["ticket_read_doc"], self.offered[2]["ticket_read_doc"])
        self.assertNotIn("failed_call", str(restored))

    def test_concurrent_selection_note_and_direct_reasons_use_visible_positions(self):
        self.select_candidates = lambda kind, numbers: numbers[:1]
        method = dict(overview="Read a practice.", path=["Test"], step="Inspect.", focus="What happened?")
        with patch.object(_recall.checklists, "snapshot", return_value=(None, {"internal_method": method})):
            turn, = self.decisions("Done")
        sources = turn["origins"]["tools"]
        self.assertEqual(turn["tool_lookup"]["shortlist"][0], "checklist")
        self.assertNotIn("checklist", turn["tool_references"])
        self.assertCountEqual(sources["checklist"], [
            dict(kind="checklist_index", index=1),
            dict(kind="selected", candidate=1, search=turn["tool_lookup"]["search"])])
        self.assertEqual(sources["exec"], [dict(kind="direct")])
        self.assertIn("action", self.offered[0]["checklist"]["parameters"]["properties"])
        self.assertNotIn("internal_method", str((sources, turn["tool_references"], self.turn_messages)))

    def test_note_selection_diagnostics_bind_facts_to_candidates_before_display_numbering(self):
        methods = {
            "private_a": dict(path=["Compare"], overview="Records to compare.", step="Inspect.", focus="What differs?"),
            "private_b": dict(path=["Save"], overview="A file to deliver.", step="Save.", focus="Which file?"),
            "private_c": dict(path=["Inspect"], overview="Unclear routing.", step="Check.", focus="Which route?"),
        }
        self.select_candidates = lambda kind, numbers: [3, 1] if kind == "notes" else []
        with patch.object(_recall.checklists, "snapshot", return_value=(None, methods)):
            turn, = self.decisions("Done")
        lookup = turn["note_lookup"]
        trace = lookup["rerank"]
        self.assertEqual(trace["selected"], [3, 1])
        self.assertEqual(json.loads(trace["response"])["selected"], [
            dict(number=3, source="S1"), dict(number=1, source="S1")])
        self.assertEqual(trace["cited_sources"]["S1"], dict(origin="Assignment", text="Inspect the evidence",
                                                           candidates=[3, 1]))
        prompt = trace["request"]["messages"][0]["content"]
        self.assertIn("S1 · Assignment · Inspect the evidence", prompt)
        self.assertEqual(prompt.count(lookup["query"]), 1)
        rows = [json.loads(line) for line in prompt.splitlines() if line.startswith('{"number":')]
        self.assertEqual(rows, [dict(number=i, name=row["path"][0], situation=row["overview"], focus=[row["focus"]])
                                for i, row in enumerate(methods.values(), 1)])
        self.assertNotIn("private_", prompt)
        self.assertNotIn("S1 · Assignment", str((self.turn_messages, lookup["matches"], lookup["query"])))
        self.assertEqual([(row["candidate_number"], row["index"]) for row in turn["note_matches"]],
                         [(3, 1), (1, 2)])
        self.assert_recall_menu(turn, self.offered[0], indices=[1, 2])
        self.assertNotIn(methods["private_b"]["overview"], self.systems[0])
        self.assertFalse(turn.get("observations"))

    def test_replay_never_borrows_an_earlier_explanation_for_an_unattributed_offer(self):
        from ai_new.modules.agent.todos.private import _replay
        previous = dict(practice_id=1, offered=["alpha"], tool_sources=dict(alpha=[dict(kind="selected")]))
        turn = dict(practice_id=2, previous_in_frame=1, input_map={"first": 2}, offered=["alpha"])
        for broken in (None, "invalid", {}, dict(alpha="invalid"), dict(alpha=[None]), dict(alpha=[])):
            with self.subTest(broken=broken):
                turn["tool_sources"] = broken
                self.assertEqual(_replay._origins(dict(practices=[previous]), {}, turn)["tools"], {"alpha": []})

    def test_new_diagnostic_records_require_typed_reason_and_registration_fields(self):
        structures = self.ctx.api.structures
        valid = dict(kind="published_file", operation="publish", number=1, invocation="1/0")
        structures.validate("ToolSource", valid, "origin")
        structures.validate("CommandGrant", dict(name="run", revision="rev", invocation="1/0"), "grant")
        with self.assertLogs(level="WARNING"):
            recorded = _execute.tool_origins(self.ctx, [dict(name="alpha"), dict(name="beta")],
                                              dict(alpha=[dict(valid, number="bad")], beta=[valid]))
        self.assertEqual(recorded, dict(alpha=[], beta=[valid]))
        for name, row in [("ToolSource", dict(valid, number="1")), ("ToolSource", dict(number=1)),
                          ("CommandGrant", dict(name="run", revision="rev", invocation="1/0", number="1"))]:
            with self.subTest(name=name, row=row), self.assertRaises(self.ctx.ApiError):
                structures.validate(name, row, "origin")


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

    def test_passive_disclosure_is_local_and_does_not_grow_later_prompts(self):
        from ai_new.modules.agent.todos.private import _format, _frames, _schema
        frame = _frames.create(dict(input="test"))
        tool = dict(name="sample", params=[dict(name="path", required=True)])
        session = dict(catalog={"sample": tool})
        native = _schema.native_signatures([tool])
        validate = _execute.native_validation
        validate(self.ctx, frame, {}, native, [], session)
        self.assertFalse(frame["available"])
        current = []
        self.assertEqual(validate(self.ctx, frame, {}, current, [], session), [])
        call = [dict(function=dict(name="sample", arguments=dict(path="x")))]
        turn = {}
        actual = validate(self.ctx, frame, turn, current, call, session)
        self.assertEqual(current, [])
        self.assertEqual(turn["reused_contracts"], ["sample"])
        self.assertEqual(_format.parse_native(call, actual, turn)[0]["arguments"], {"path": "x"})
        with self.assertRaises(_recall.graph.Gap):
            _format.parse_native([dict(function=dict(name="sample", arguments={}))], actual, turn)
        child = _frames.create(dict(input="child"), previous=frame)
        self.assertFalse(validate(self.ctx, child, {}, [], call, session))
        self.assertFalse(validate(self.ctx, frame, {}, [], call, dict(catalog={})))
        self.assertFalse(validate(self.ctx, frame, {}, [], [
            dict(function=dict(name="missing", arguments=dict(query="Out of scope.")))], session))
        tool["desc"] = "Changed contract"
        self.assertFalse(validate(self.ctx, frame, {}, [], call, session))

    def test_checkpoint_runtime_is_verified_before_staging_and_bound_to_destination(self):
        import hashlib
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            binary = root / "binary"
            binary.write_bytes(b"fixture")
            spec = dict(executable="runtime.exe", sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                        commands=["ls", "find"])
            stage, dest = root / "stage", root / "site"
            info = local.bind_checkpoint(stage, dest, binary, spec)
            self.assertEqual(info["commands"], spec["commands"])
            self.assertEqual(info["sha256"], spec["sha256"])
            self.assertEqual(Path(info["path"]).name, spec["executable"])
            staged = stage / Path(info["path"]).relative_to(dest)
            self.assertEqual(staged.read_bytes(), b"fixture")
            binary.write_bytes(b"different")
            with self.assertRaises(ValueError):
                local.bind_checkpoint(stage, dest, binary, spec)
            self.assertEqual(staged.read_bytes(), b"fixture")

    def test_clean_install_binds_local_models_without_private_history(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new machine"
            local.provision(root)
            config = root / "agent_common/config"
            cfg = _loader.resolve(load(config / "config.default.yaml"), load(config / "config.yaml"),
                                  load(config / "pc-model.yaml"))
            self.assertEqual(cfg["llm"]["base_url"].removesuffix("/v1"),
                             cfg["todos"]["embedding_url"].removesuffix("/api/embed"))
            self.assertTrue(cfg["todos"]["embedding_model"])
            self.assertEqual(cfg["llm"]["model"], cfg["llm"]["profiles"]["pc"]["model"])
            self.assertEqual({p.parent.name for p in (root / "agent/logs").rglob("*.sqlite3")}, {"tools", "checklists"})
            self.assertFalse((root / "agent/logs/journals").exists())
            self.assertFalse((root / "renderer").exists())
            self.assertEqual(load(root / "agent_common/tools/project-commands.yaml"), {})
            with self.assertRaises(FileExistsError):
                local.provision(root)
            with self.assertRaises(FileNotFoundError):
                local.provision(Path(temp) / "failed", Path(temp) / "absent")
            self.assertFalse((Path(temp) / "failed").exists())

    def test_portable_methods_keep_reviewed_library_ids_and_sources(self):
        released = load(MODULES / "agent/todos/data/checklists.yaml")["checklists"]
        # One existing Library ID per reviewed package, independent of future wording edits.
        examples = ("92cb9714c0e4f73a", "487e6ea07f5c3e8d", "07c0ca86840d8844", "7270a1b8360cdbdf")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "fresh"
            local.provision(root)
            path = root / "agent/todos/checklists.yaml"
            installed = load(path)["checklists"]
            self.assertFalse(set(examples) - installed.keys(), "Keep the original Library IDs during release sync.")
            for key in examples:
                with self.subTest(method=key):
                    method = installed[key]
                    self.assertEqual(method, released[key])
                    self.assertEqual(set(method), {"path", "overview", "focus", "step", "tree", "provenance"})
                    source = method["provenance"]
                    self.assertTrue(source["adaptation"].strip() and source["license"].strip())
                    for field in ("source", "license_url"):
                        self.assertTrue(source[field].startswith("https://"), source[field])
                        self.assertIn("/" + source["version"] + "/", source[field])
            before = path.read_bytes()
            local.install_skills(root, [released[key]["path"][-1] for key in examples])
            self.assertEqual(path.read_bytes(), before, "Named installation must reuse each released method.")

    def test_named_install_preserves_each_heading_and_repeats_without_changes(self):
        from hashlib import sha256

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "fresh"
            local.provision(root)
            path = root / "agent/todos/checklists.yaml"
            catalog = load(path)
            plain = catalog["checklists"].pop("practice.reflect")
            backed = catalog["checklists"].pop("office.office.minutes")
            combined = catalog["checklists"].pop("82835592773a002b")
            secondary, = combined["additional_sources"]
            other_digest = secondary["source_sha256"]
            other = _codec.unpack_text(catalog["originals"].pop(other_digest))
            self.assertEqual(sha256(other.encode()).hexdigest(), other_digest)
            catalog["originals"].pop(combined["source_sha256"])
            digest = backed["source_sha256"]
            markdown = _codec.unpack_text(catalog["originals"].pop(digest))
            self.assertEqual(sha256(markdown.encode()).hexdigest(), digest)
            local.write_yaml(path, catalog)
            names = [m["path"][-1] for m in (plain, combined, backed)]
            local.install_skills(root, names)
            catalog = load(path)
            methods = {tuple(m["path"]): m for m in catalog["checklists"].values()}
            for method in (plain, combined, backed):
                installed = methods[tuple(method["path"])]
                self.assertEqual([m["focus"] for m in (installed, *installed["tree"])],
                                 [m["focus"] for m in (method, *method["tree"])])
                self.assertEqual(installed.get("source_sha256"), method.get("source_sha256"))
                self.assertEqual(installed.get("additional_sources"), method.get("additional_sources"))
            self.assertEqual(_codec.unpack_text(catalog["originals"][digest]), markdown)
            self.assertEqual(_codec.unpack_text(catalog["originals"][other_digest]), other)
            before = path.read_bytes()
            local.install_skills(root, names)
            self.assertEqual(path.read_bytes(), before)

            replacement = markdown + "\r\nLocal revision\r\n"
            catalog["originals"][other_digest] = _codec.pack_text(replacement)
            local.write_yaml(path, catalog)
            before = path.read_bytes()
            with self.assertRaisesRegex(RuntimeError, "integrity check"):
                local.install_skills(root, [names[1]])
            self.assertEqual(path.read_bytes(), before)
            catalog["originals"][other_digest] = _codec.pack_text(other)
            catalog["originals"][digest] = _codec.pack_text(replacement)
            local.write_yaml(path, catalog)
            before = path.read_bytes()
            with self.assertRaisesRegex(RuntimeError, "integrity check"):
                local.install_skills(root, [names[-1]])
            self.assertEqual(path.read_bytes(), before)

            changed = sha256(replacement.encode()).hexdigest()
            methods[tuple(backed["path"])]["source_sha256"] = changed
            catalog["originals"][changed] = catalog["originals"].pop(digest)
            local.write_yaml(path, catalog)
            before = path.read_bytes()
            with self.assertRaisesRegex(ValueError, "Existing method differs"):
                local.install_skills(root, [names[-1]])
            self.assertEqual(path.read_bytes(), before)

    def test_release_rebuild_starts_empty_and_indexes_optional_renderer_without_a_binding(self):
        import os
        from ai_new.modules.agent_common.boot.private import _release

        image = load(MODULES / "agent_common/demand_engine/data/demands/ticket-models.yaml")["installation"]["image"]
        for collection in ("tools", "checklists"):
            with self.subTest(collection=collection), patch.dict(os.environ, AI_NEW_DATA="", AI_NEW_NODE_CONFIG=""), \
                    patch.object(_release, "update_seed") as publish:
                self.sent.clear()
                local.refresh_seed(collection)
                publish.assert_called_once()
                checkout, relative, payload = publish.call_args.args
                self.assertEqual(checkout, local.ROOT)
                self.assertEqual(Path(relative).parent.as_posix(), f"agent/logs/vectors/{collection}")
                self.assertTrue(payload.startswith(b"SQLite format 3"))
                self.assertEqual(any(image["description"].strip() in text for text in self.sent), collection == "tools")
                self.assertFalse(any("service.yaml" in text for text in self.sent))

    def test_shipped_vectors_cover_current_catalog_and_checklist_cues(self):
        from contextlib import closing
        from hashlib import sha256
        import sqlite3
        from ai_new.modules.agent.todos.private import _contract

        data = MODULES / "agent/todos/data"
        catalog = {}
        for path in MODULES.glob("*/**/data/builtins.yaml"):
            owner = path.parent.parent.relative_to(MODULES).as_posix()
            handlers = {k: self.fail for k, v in load(path).items() if not v.get("demand")}
            catalog.update((tool["name"], tool) for tool in registered_tools(owner, handlers))
        self.assertIn("exec", catalog)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "fresh machine"
            models = Path(temp) / "local weights"
            image = load(MODULES / "agent_common/demand_engine/data/demands/ticket-models.yaml")["installation"]["image"]
            for name in [image["server"], *image["weights"].values()]:
                path = models / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            local.provision(root, models)
            commands = load(root / "agent_common/tools/project-commands.yaml")
            bound = commands["*"][image["name"]]
            self.assertEqual(Path(bound["argv"][-1]), root / "renderer/service.yaml")
            self.assertTrue((root / "renderer/service.key").is_file())
            self.assertNotIn("activity", bound)
            exposed = list(catalog.values())
            with patch.object(_commands, "read", return_value=commands):
                _commands.expose(SimpleNamespace(tools=SimpleNamespace(has=catalog.__contains__)),
                                 "fresh", exposed, set())
            catalog.update((tool["name"], tool) for tool in exposed)
            self.assertIn(image["name"], catalog)
        catalog = _tool_search.eligible(dict(catalog=catalog, controls=_execute.controls_for(catalog)))
        documents = {name: _recall.tool_document(self.ctx, spec)["text"] for name, spec in catalog.items()}
        cues = {}
        for key, item in load(data / "checklists.yaml")["checklists"].items():
            cues[key] = "\n".join([*item["path"], item["overview"].strip()])
            self.assertEqual(_recall.checklist_document(item), cues[key],
                             f"Checklist search key must contain only path and situation for {key}")
            focus = "\n".join([cues[key], *filter(None, TicketFixture.method_focus(item))])
            cues[f"{key}/focus"] = focus
            self.assertEqual(_recall.checklist_focus_document(item), focus,
                             f"Supplemental Checklist view must append the ordered focus titles for {key}")
            self.assertNotIn("tools", item, f"Unexpected embedded tool list in method {key}")
        for scope, rows in (("tools", documents), ("checklists", cues)):
            seeds = list((MODULES / "agent/logs/data/vectors" / scope).glob("*.sqlite3"))
            self.assertEqual(len(seeds), 1, f"Check the shipped {scope} seed for the configured embedding model.")
            with closing(sqlite3.connect(seeds[0].as_uri() + "?mode=ro", uri=True)) as db:
                known = {row[0] for row in db.execute("SELECT digest FROM content")}
            expected = {sha256(v.encode()).hexdigest() for v in rows.values()}
            missing = [k for k, v in rows.items() if sha256(v.encode()).hexdigest() not in known]
            self.assertFalse(missing, f"Embed changed {scope} documents before release: {missing}")
            self.assertEqual(known, expected,
                             f"Refresh only the release {scope} index using python -B scripts/local.py --refresh-seed {scope}. "
                             f"Unexpected vectors: {sorted(known - expected)}. Missing vectors: {sorted(expected - known)}")
        summary = _contract.section("deferred_tools")["publish"]
        for source in ("text", "lines", "workspace file"):
            self.assertIn(source, summary)

    async def lookup(self, *tools):
        turn = {}
        await _recall.candidates(self.ctx, list(tools), "literal excerpt", turn, automatic=True)
        trace = turn["retrieval"]
        self.assertNotIn("vector_error", trace)
        return trace

    async def test_explicit_search_discloses_eligible_controls_without_executing_them(self):
        async def search(catalog, query):
            session = dict(controls=_execute.controls_for(catalog), catalog=catalog, practice_id=1, search_id=1)
            frame = dict(available={})
            with patch.object(_tool_search, "record_search",
                              side_effect=lambda ctx, s, t, n, i: dict(
                                  matches=t["ranking"][:_recall.policy.recall.tools])) as record:
                result = await _execute.search(self.ctx, frame, session, dict(collection="tools", query=query), "1/0")
            record.assert_called_once()
            ranked = [row["candidate"] for row in record.call_args.args[2]["ranking"]]
            if query in catalog or query in session["controls"]:
                self.assertEqual(ranked, [query])
            else:
                self.assertIn("publish", ranked)
            self.assertEqual(frame["available"], {}, "Only a returned receipt may change the next decision")
            self.assertIn("publish", session["controls"])
            self.assertEqual(session["offered_by_lookup"], ranked[:_recall.policy.recall.tools])
            if query not in catalog and query not in session["controls"]:
                self.assertNotIn("disclosed_actions", session)
                self.assertIn("Matching entry forms", result)
            return result

        catalog = {"exec": dict(name="exec", params=[], desc="Run a program.")}
        for name in ("publish", "todo", "memory", "exec"):
            result = await search(catalog, name)
            self.assertIn("exact ID · " + name, result)
        self.assertEqual(self.sent, [])
        await search(catalog, "deliver a file")
        self.assertTrue(any(text.startswith("publish") for text in self.sent))
        result = await search({}, "publish")
        self.assertIn("exact ID · publish", result)
        await search({}, "deliver a file")

    async def test_direct_tool_can_win_even_as_the_only_candidate(self):
        runner = dict(name="exec", module="fixture", desc="Read a literal excerpt.", params=[])
        self.ctx.cfg["todos"]["recall_selector"] = dict(load(MODULES / "agent_common/config/data/pc-model.yaml")["todos"]["recall_selector"], backend="chat")
        submitted = []

        async def select(name, payload, caller=None):
            if name == "llm.input_size":
                return dict(ok=True, capacity=4096, input_tokens=100)
            self.assertEqual(name, "llm.chat")
            submitted.append(payload)
            return answer

        self.ctx.api.acall = select
        for catalog in ({"exec": runner}, {"exec": runner, "other": dict(runner, name="other", desc="Other")}):
            for state, answer in (
                ("matched", dict(ok=True, finish="stop", content='{"selected":[1]}')),
                ("no_match", dict(ok=True, finish="stop", content='{"selected":[]}')),
                ("failed", dict(ok=False, error="selection unavailable")),
            ):
                with self.subTest(catalog=list(catalog), state=state):
                    submitted.clear()
                    turn = dict(practice_id=1)
                    items, trace = await _recall.suggest_tools(self.ctx, catalog, "literal excerpt", turn)
                    self.assertEqual(len(submitted), 1)
                    self.assertIn("exec", submitted[0]["messages"][0]["content"])
                    self.assertEqual(turn["tool_lookup"]["state"], state)
                    self.assertEqual(items, [runner] if state == "matched" else [])
                    self.assertEqual(trace["selected"], ["exec"] if state == "matched" else [])

    async def test_parameter_edits_reindex_only_the_changed_document(self):
        fixed = dict(name="count", module="fixture", desc="Count records.", params=[])
        runner = dict(name="exec", module="fixture", desc="Always offered.", params=[])
        tools = self.tool, fixed, runner
        initial = await self.lookup(*tools)
        self.assertEqual(initial["cache"]["indexed"], 3)
        self.assertEqual(initial["shortlist"], ["inspect", "count", "exec"])
        self.assertEqual((await self.lookup(*tools))["cache"]["hits"], 3)
        self.tool["params"][1]["desc"] = "Regular expression."
        changed = await self.lookup(*tools)
        self.assertEqual(changed["cache"]["indexed"], 1)
        self.assertEqual(changed["cache"]["hits"], 2)
        self.assertEqual(changed["shortlist"], ["count", "exec", "inspect"])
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
            dict(name="extra__locale", type="string", desc="Preferred language.", pattern="unused-regex")])
        doc = _recall.tool_document(self.ctx, tool)
        for part in ("inspect", "Read a named record.", "find", "browse", "query",
                     "Literal excerpt.", "limit", "format", "text", "html", "extra__locale", "Preferred language."):
            self.assertIn(part, doc["text"])
        for excluded in ("private-", "dynamic-default", "result-wrapper", "hidden-scope", "unused-regex",
                         "properties", "required", "optional", "variants", "minimum", "type", "enum"):
            self.assertNotIn(excluded, doc["text"])
        self.assertNotIn("private-", doc["origin"]["description"])
