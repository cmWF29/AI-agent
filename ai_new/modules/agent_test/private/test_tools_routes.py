"""Check tool routes and registration for shell cwd handling, dependency inventory, external placeholders, permissions and defaults."""
import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent import cloud, tickets, todos  # noqa: E402
from ai_new.modules.agent_common import react, tools as tm  # noqa: E402
from ai_new.modules.agent_common.tools.private import _registry  # noqa: E402


class ApiError(Exception):
    def __init__(self, msg, code="", status=400, payload=None):
        super().__init__(msg)
        self.code = code
        self.status = status
        self.payload = payload


class Api:
    def __init__(self):
        self.calls = []
        self.routes = {}
        self.registered = {}
        self.internal = {}

    def call(self, route, payload, caller=None):
        self.calls.append(("call", route, payload))
        fn = self.routes.get(route)
        if isinstance(fn, Exception):
            raise fn
        if callable(fn):
            return fn(payload)
        return fn if fn is not None else {}

    async def acall(self, route, payload, caller=None):
        self.calls.append(("acall", route, payload))
        fn = self.routes.get(route)
        if isinstance(fn, Exception):
            raise fn
        if callable(fn):
            if asyncio.iscoroutinefunction(fn):
                return await fn(payload)
            return fn(payload)
        return fn if fn is not None else {}

    def register(self, route, fn, desc="", module=None, internal=False):
        self.registered[route] = fn
        self.internal[route] = internal


class Runtime:
    def __init__(self):
        self.calls = []

    async def acall(self, name, args):
        self.calls.append((name, args))
        return {"ok": True, "name": name}


class Ctx:
    ApiError = ApiError

    def __init__(self, docs=None, routes=None):
        self.api = Api()
        self.api.routes.update(docs or {})
        self.api.routes.update(routes or {})
        self.runtime = Runtime()
        self.tools = _registry.ToolRegistry(self)


def run(coro):
    return asyncio.run(coro)


class ToolManualTest(unittest.TestCase):
    def test_checklist_note_precedes_choice_without_steps(self):
        from ai_new.modules.agent.todos.private import _execute, _label_tree, _recall
        from ai_new.modules.agent_common.boot.private._boot import _build
        from ai_new.modules.agent_common.boot.private._context import Context
        from ai_new.modules.agent_test.private import _fixtures

        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, AI_NEW_DATA=tmp):
            root = _fixtures.stage(tmp)
            _fixtures.write_config(root, {"llm": {"base_url": "offline", "context_length": 8192}})
            ctx = Context(root)
            with patch("ai_new.modules.agent_common.http.private._server.setup"):
                _build(ctx, start_phase=False)
            policy = _execute.read(ctx, "agent/todos", "execution.yaml")
            rec = dict(id="pm-1", ticket="T1", project="note-test", kind="pm", role="pm", updated=1,
                       sources={}, todos=[], practices=[], meta=dict(todo_owner=True, request_number=1))
            tm._commands.change(ctx, rec["project"], dict(action="save", name="sample_command",
                                description="A project command.", argv=["example"]), set())

            async def prepare(number, **current):
                if current["kind"] == "child":
                    rec["stack"][-1]["task"] = current["task"]
                if current["kind"] in ("user", "child") or current.get("incoming"):
                    rec["meta"]["request_number"] = number
                turn = dict(id=f"practice/{number}", practice_id=number)
                session, request = await _execute.prepare(ctx, rec, turn, current, policy)
                system = request["messages"][0]["content"]
                self.assertNotIn("hidden step", json.dumps(request["messages"]))
                self.assertEqual(turn["offered"], [t["name"] for t in request["tools"]])
                cue = system.split("\n", 2)[2] if "note_match" in turn else None
                if cue:
                    self.assertIsInstance(cue, str)
                    self.assertIn("current goal", cue)
                    self.assertIn("background", cue)
                    self.assertIn("todo", turn["offered"])
                    self.assertIn("todo", session["format_candidates"])
                    self.assertNotIn("apply", cue)
                    args, _ = json.JSONDecoder().raw_decode(cue.split("read it with checklist ", 1)[1])
                    self.assertEqual(args, dict(action="open", path=turn["note_match"]["path"],
                                                checklist_id=turn["note_match"]["id"]))
                    cue = dict(path=turn["note_match"]["path"], note=cue, match=turn["note_match"]["method"])
                    schemas = ctx.api.call("react.schemas", {"tools": request["tools"]}, caller=None)
                    functions = [s["function"] for s in schemas if s["function"]["name"] == "checklist"]
                    self.assertEqual(len(functions), 1)
                    fields = functions[0]["parameters"]["properties"]
                    self.assertTrue({"action", "path", "overview", "step", "tree"} <= fields.keys())
                    self.assertEqual(turn["offered"].count("checklist"), 1)
                    self.assertIn("checklist", session["format_candidates"])
                    self.assertNotIn("subject", fields)
                    self.assertNotIn("apply", session["catalog"]["checklist"]["params"][0]["variants"])
                    for name in ("act", "memory"):
                        self.assertNotIn("on_input", [p["name"] for p in session["controls"][name]["params"]])
                return session, turn, cue

            rows = dict(method=dict(path=["Navigation"], overview="Helps with navigation.",
                                    step="hidden step", tree=[dict(id="a", step="hidden step 2")]),
                        other=dict(path=["Other"], overview="Explores another method.", step="hidden step 3"))

            async def score(ctx, intent, paths, scope, trace):
                self.assertEqual(paths, {"method": "Navigation\nHelps with navigation.",
                                         "other": "Other\nExplores another method."})
                return dict(method=0.8, other=0.2)

            async def retry_and_receipt(scores):
                session, turn, cue = await prepare(1, kind="user", text="Examine the input.")
                self.assertIn("shell", turn["offered"])
                self.assertEqual(cue["path"], ["Navigation"])
                self.assertIn(rows["method"]["overview"], cue["note"])
                self.assertEqual(cue["match"], "nearest_label")
                self.assertIn("sample_command", session["catalog"])
                self.assertIn("checklist", session["catalog"])
                shell = dict(id="run", function=dict(name="shell", arguments=json.dumps({"argv": ["example"]})))
                memory = dict(id="read", function=dict(name="memory", arguments={"number": 1}))
                failed = dict(new_messages=[dict(role="assistant", tool_calls=[shell, memory])],
                              failed=dict(code="format_tool", error="Multiple calls."))
                retry = await _execute.advance(ctx, rec, turn, session, failed)
                self.assertEqual(retry["kind"], "feedback")
                rec["practices"].append(turn)
                session, turn, repeated = await prepare(2, **retry)
                self.assertEqual(repeated, cue)
                self.assertTrue(turn["note_match"]["reused"])
                self.assertEqual(scores.await_count, 1)
                session["tool_receipt"] = dict(ok=True)
                receipt = await _execute.advance(ctx, rec, turn, session, dict(new_messages=[
                    dict(role="assistant", tool_calls=[shell]),
                    dict(role="tool", name="shell", tool_call_id="run", content="Result")]))
                self.assertEqual(receipt["kind"], "receipt")
                session, turn, repeated = await prepare(3, **receipt)
                self.assertEqual(repeated, cue)
                self.assertEqual(scores.await_count, 1)
                return session, cue, retry, receipt

            async def check_usage():
                prior = [dict(todo) for todo in rec["todos"]]
                first = dict(id="practice/21", practice_id=21)
                session, request = await _execute.prepare(ctx, rec, first, dict(kind="user", text="Navigation"), policy)
                entry = dict(id="method-read", type="function", function=dict(name="checklist",
                             arguments=json.dumps(dict(action="open", path=["Navigation"], checklist_id="method"))))
                async def reply(name, payload):
                    self.assertEqual(name, "llm-chat")
                    return dict(ok=True, content="", finish="tool_calls", tool_calls=[entry])

                with patch.object(ctx.runtime, "acall", side_effect=reply):
                    result = await react._route_run(ctx, request)
                outcome = await _execute.advance(ctx, rec, first, session, result)
                self.assertEqual(outcome["kind"], "receipt", result)
                self.assertIn("hidden step 2", outcome["text"])
                self.assertFalse(outcome["text"].startswith("{"))
                self.assertNotIn("dispatch", first)
                self.assertEqual(rec["todos"], prior)
                self.assertFalse(rec.get("stack"))
                next_turn = dict(id="practice/22", practice_id=22)
                resumed, request = await _execute.prepare(ctx, rec, next_turn, outcome, policy)
                self.assertIn("todo", next_turn["offered"])
                self.assertIn("act", next_turn["offered"])
                self.assertEqual(request["continuation"][-1]["content"], "Navigation")
                self.assertEqual(resumed["observation_pair"][-1]["content"], outcome["text"])
                self.assertIn("background", request["messages"][0]["content"])
                self.assertNotIn("read it with checklist", request["messages"][0]["content"])
                self.assertNotIn("hidden step", request["messages"][0]["content"])
                self.assertEqual(rec["todos"], prior)
                paths = _execute.call(ctx, "config.get", key="logs.paths")["value"]
                path = _execute.call(ctx, "sessions.record_path", paths=paths, id=rec["id"])["path"]
                _execute.checkpoint(ctx, path, None, rec)
                entry = dict(id="add", type="function", function=dict(name="todo",
                             arguments=json.dumps(dict(action="add", id="plan", text="Check the destination"))))
                with patch.object(ctx.runtime, "acall", side_effect=reply):
                    result = await react._route_run(ctx, request)
                outcome = await _execute.advance(ctx, rec, next_turn, resumed, result)
                self.assertEqual(outcome["kind"], "receipt", result)
                self.assertTrue(next_turn["receipt"]["ok"], outcome)
                self.assertEqual(rec["todos"][:-1], prior)
                self.assertEqual(rec["todos"][-1]["status"], "pending")
                self.assertFalse(rec.get("stack"))
                explicit = "Use the supplied map. Return the destination."
                dispatch = dict(id="practice/23", practice_id=23)
                session, _ = await _execute.prepare(ctx, rec, dispatch, outcome, policy)
                act = dict(id="run", function=dict(name="act", arguments=json.dumps(
                    dict(todo_id="plan", input=explicit))))
                child = await _execute.advance(ctx, rec, dispatch, session, dict(new_messages=[
                    dict(role="assistant", tool_calls=[act])]))
                self.assertEqual(child["kind"], "child")
                self.assertEqual(child["text"], explicit)
                self.assertIsNone(child["data"])
                self.assertEqual(rec["todos"][-1]["status"], "doing")

            async def check_routes(scores, cue, retry, receipt):
                with patch.object(_recall.labels, "active", return_value={"shell": {"path": ["Other"]}}):
                    _, turn, switched = await prepare(4, **receipt)
                    self.assertEqual(switched["path"], ["Other"])
                    self.assertEqual(turn["note_match"]["source"], "call")
                    self.assertFalse(turn["note_match"]["reused"])
                with patch.object(_recall.labels, "active", return_value={
                        "shell": {"paths": [["Navigation"], ["Other"]]}}):
                    _, turn, switched = await prepare(5, **receipt)
                    self.assertEqual(switched["path"], ["Navigation"])
                    self.assertIn("example", scores.await_args.args[1])
                    self.assertNotIn("Result", scores.await_args.args[1])
                original = rows["method"]["overview"]
                rows["method"]["overview"] = "Revised overview."
                _, _, revised = await prepare(6, **retry)
                self.assertEqual(revised["note"], cue["note"].replace(original, "Revised overview."))
                rows["method"].pop("overview")
                _, cleared, removed = await prepare(7, **retry)
                self.assertIsNone(removed)
                self.assertNotIn("checklist", cleared["offered"])
                rows["method"]["overview"] = original
                rec["practices"].clear()

            async def check_catalog(scores, catalog, cue):
                for name in catalog:
                    with self.subTest(name=name):
                        _, offered, note = await prepare(2, kind="search", text=name, collection="tools",
                            call=dict(id="find", function=dict(name="tools")))
                        self.assertIn(name, offered["offered"])
                        self.assertEqual(note, cue)
                        self.assertNotIn("matched_paths", offered)
                        self.assertNotIn("dispatch", offered)
                with patch.object(_recall.labels, "active", return_value={"shell": {"path": ["Other"]}}):
                    before = scores.await_count
                    _, offered, note = await prepare(3, kind="search", text="shell", collection="tools",
                        call=dict(id="find", function=dict(name="tools")))
                    self.assertIn(rows["other"]["overview"], note["note"])
                    self.assertEqual(scores.await_count, before)

            async def check_return(receipt):
                parent, caller, note = await prepare(8, kind="user", text="Navigation")
                self.assertEqual(note["path"], ["Navigation"])
                act = dict(id="child", function=dict(name="act", arguments=json.dumps({"input": "Other"})))
                child = await _execute.advance(ctx, rec, caller, parent, dict(new_messages=[
                    dict(role="assistant", tool_calls=[act])]))
                rec["practices"].append(caller)
                _, child_turn, child_note = await prepare(9, **child)
                self.assertEqual(child_note["path"], ["Other"])
                returned = _execute.frames.finish(ctx, rec, child_turn, dict(invocation="done", text="Finished"))
                _, resumed, parent_note = await prepare(10, **returned)
                self.assertEqual(parent_note, note)
                self.assertTrue(resumed["note_match"]["reused"])
                _, _, incoming = await prepare(11, incoming=["Other"], **receipt)
                self.assertEqual(incoming["path"], ["Other"])
                _, _, repeated = await prepare(12, kind="unselected", text="", reason="Choose a call.")
                self.assertEqual(repeated, incoming)
                rec["practices"].clear()

            async def check_availability(scores, receipt, cue):
                rec["meta"]["tool_access"] = "read"
                restricted, _, note = await prepare(5, kind="user", text="Read only.")
                self.assertNotIn("checklist", restricted["catalog"])
                self.assertIsNone(note)
                rec["meta"].pop("tool_access")
                _, offered, note = await prepare(6, kind="search", text="checklist/method",
                    collection="checklists", call=dict(id="find", function=dict(name="tools")))
                self.assertEqual(offered["matched_paths"], [["Navigation"]])
                self.assertIsNone(note)
                self.assertNotIn("dispatch", offered)
                scores.side_effect = None
                scores.return_value = {"checklist/method": 0.8, "checklist/other": 0.2}
                _, offered, note = await prepare(13, kind="search", text="Available operations",
                    collection="checklists", call=dict(id="find", function=dict(name="tools")))
                self.assertIsNone(note)
                expected = {"checklist/" + k: _recall.checklist_document(row) for k, row in rows.items()}
                self.assertEqual(scores.await_args.args[2], expected)
                self.assertNotIn("hidden step", json.dumps(expected))
                scores.side_effect = RuntimeError("Embedding unavailable")
                session, turn, note = await prepare(7, kind="user", text="New task")
                self.assertIsNone(note)
                self.assertIn("shell", turn["offered"])
                self.assertIn("note_error", turn)
                scores.side_effect = score
                _, turn, note = await prepare(14, **receipt)
                self.assertEqual(note, cue)
                self.assertEqual(turn["note_match"]["source"], "call")
                self.assertIn("example", scores.await_args.args[1])
                scores.side_effect = RuntimeError("Embedding unavailable")
                _, turn, note = await prepare(15, kind="search", text="shell", collection="tools",
                    call=dict(id="find", function=dict(name="tools")))
                self.assertIn("note_error", turn)
                self.assertEqual(note, cue)

            async def exercise():
                with patch.object(_label_tree, "snapshot", return_value=(None, rows)), \
                        patch.object(_recall, "settings", return_value=("offline", "model")), \
                        patch.object(_recall, "dense_scores", side_effect=score) as scores:
                    session, cue, retry, receipt = await retry_and_receipt(scores)
                    await check_routes(scores, cue, retry, receipt)
                    await check_catalog(scores, session["catalog"], cue)
                    await check_return(receipt)
                    await check_availability(scores, receipt, cue)
                    await check_usage()
            asyncio.run_coroutine_threadsafe(exercise(), ctx.api._ensure_loop()).result(30)

    def test_checklist_tree_overview(self):
        from ai_new.modules.agent.todos.private import _label_tree, _recall
        from ai_new.modules.agent_common.boot.private._boot import _build
        from ai_new.modules.agent_common.boot.private._context import Context
        from ai_new.modules.agent_test.private import _fixtures

        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, AI_NEW_DATA=tmp):
            root = _fixtures.stage(tmp)
            ctx = Context(root)
            with patch("ai_new.modules.agent_common.http.private._server.setup"):
                _build(ctx, start_phase=False)
            template = "checklist-templates.yaml"
            source = ROOT / "ai_new/modules/agent/todos/data" / template
            (root / "agent/todos" / template).write_bytes(source.read_bytes())
            _, templates = _label_tree.snapshot(ctx)
            self.assertTrue(templates)
            for row in templates.values():
                self.assertTrue(row["overview"].strip())
                self.assertNotIn("note", row)
                self.assertTrue(all("overview" not in step for step in row.get("tree", [])))
            with patch.object(_label_tree, "read", return_value=dict(checklists={
                    "custom": dict(path=["Old"], step="Run", note="Discard this text")})):
                _, rows = _label_tree.snapshot(ctx)
                self.assertEqual(rows["custom"], dict(path=["Old"], step="Run"))
                self.assertEqual(_recall.checklist_document(rows["custom"]), "Old")
            fields = dict(action="save", path=["Example"], step="Inspect {X}",
                          tree=[dict(id="e", step="Locate evidence for {X}")])
            def invoke(**kwargs):
                return _label_tree.operate(ctx, kwargs, dict(ticket="T1"))

            for extra in ({}, {"overview": " "}, {"note": "Free text"}):
                result = invoke(**fields, **extra)
                self.assertFalse(result["ok"])
                self.assertIn("overview", result["error"])
            entry = dict(fields, overview="Checks a claim against evidence.")
            nested = dict(entry, tree=[dict(id="e", step="Inspect", overview="Duplicate")])
            self.assertFalse(invoke(**nested)["ok"])
            created = invoke(**entry)
            self.assertTrue(created["ok"], created)
            key, = created["ids"]
            stored = invoke(action="list")["checklists"][key]
            self.assertNotIn("note", stored)
            document = _recall.checklist_document(stored)
            self.assertEqual(document, "Example\nChecks a claim against evidence.")
            self.assertEqual(document, _recall.checklist_document(dict(stored, step="Other", tree=[])))
            edit = dict(entry, checklist_id=key, revision=created["revision"], overview="Verifies sources.")
            changed = invoke(**edit)
            self.assertTrue(changed["ok"], changed)
            self.assertNotEqual(created["revision"], changed["revision"])
            self.assertFalse(invoke(**dict(edit, overview="Stale."))["ok"])
            stored = invoke(action="list")["checklists"][key]
            self.assertNotEqual(document, _recall.checklist_document(stored))
            self.assertEqual(stored["overview"], edit["overview"])
            self.assertFalse(invoke(action="apply", path=entry["path"])["ok"])
            second = invoke(**dict(entry, step="Different method"))
            self.assertTrue(second["ok"])
            opened = invoke(action="open", path=entry["path"], checklist_id=key)
            self.assertEqual(set(opened), {"text", "ok"})
            self.assertIn("Inspect {X}", opened["text"])
            self.assertIn("Locate evidence for {X}", opened["text"])
            self.assertNotIn("Different method", opened["text"])
            self.assertFalse(invoke(action="open", path=["Other"], checklist_id=key)["ok"])
            self.assertTrue(invoke(action="remove", checklist_id=key, revision=changed["revision"])["ok"])
            self.assertNotIn(key, invoke(action="list")["checklists"])

    def test_complete_ticket_catalog(self):
        from ai_new.modules.agent.todos.private import _execute, _recall
        from ai_new.modules.agent_common.boot.private._boot import _build
        from ai_new.modules.agent_common.boot.private._context import Context
        from ai_new.modules.agent_test.private import _fixtures

        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, AI_NEW_DATA=tmp):
            root = _fixtures.stage(tmp)
            _fixtures.write_config(root, {"server": {"host": "127.0.0.1", "port": 0}})
            ctx = Context(root)
            _build(ctx, start_phase=False)
            project = "manual-test"
            tm._commands.change(ctx, project, dict(action="save", name="sample_command",
                                description="An unexecuted project command.", argv=["example"]), set())
            owner = dict(project=project, ticket="T1", kind="pm", role="pm")
            chosen = tm._route_pick(ctx, {"project": project, "session": owner})["items"]
            catalog = {s["name"]: s for s in chosen}
            self.assertIn("sample_command", catalog)
            self.assertTrue({t["name"] for t in ctx.tools.list_tools(owner)} <= catalog.keys())
            self.assertIn("cloud_status", catalog)
            self.assertFalse({"role_spawn", "role_task", "prompt_read", "prompt_patch", "skill_audit",
                              "cloud_profile_save", "cloud_profile_delete", "cloud_profile_switch",
                              "cloud_connection_test", "cloud_probe_roundtrip", "cloud_sync_run"} & catalog.keys())
            admin = tm._route_pick(ctx, dict(project=project, session=dict(owner, role="admin")))
            self.assertIn("cloud_profile_save", {t["name"] for t in admin["items"]})
            for nested in (False, True):
                controls = {s["name"]: s for s in _recall.controls(nested)}
                session = dict(catalog=catalog, controls=controls)
                for name, spec in {**catalog, **controls}.items():
                    with self.subTest(name=name, nested=nested):
                        turn = dict(practice_id=1, messages=[], candidates=[])
                        result = _execute.show_manual(ctx, {"sources": {}}, turn, session,
                                                      {"id": "read"}, dict(action="man", input=name))
                        text = result["text"]
                        self.assertIn(name + "(", text)
                        self.assertEqual(turn["operation"], "tools.man")
                        for section in ("NAME", "SYNOPSIS", "DESCRIPTION", "OPTIONS", "EXIT STATUS", "DIAGNOSTICS"):
                            self.assertIn("\n" + section + "\n", text)
                        for field in spec.get("params", []):
                            self.assertIn("\n    " + field["name"] + " (", text)
                            for action in field.get("variants", {}):
                                self.assertIn(field["name"] + "=" + repr(action), text)
                        error = _execute.diagnostic(session, name, "Missing argument.")
                        self.assertIn("Usage: " + name + "(", error)
                        self.assertIn("input=" + repr(name), error)
            with self.assertRaisesRegex(ValueError, "No manual entry"):
                _execute.show_manual(ctx, {}, {}, dict(catalog={}, controls=controls),
                                     {"id": "read"}, dict(action="man", input="shell"))

    def test_type_errors_and_legacy_receipts(self):
        self.assertIn("quoted string", react._field_error("argv", '["ls"]', {"type": "array"}))
        self.assertIn("items[1].text", react._field_error("items", [{"text": "ok"}, {}],
                      {"type": "array", "items": {"type": "object", "required": ["text"]}}))
        self.assertIn("number", react._field_error("number", True, {"type": "integer"}))
        for schema in (react._pure.stage_schema({}), react._pure.report_blocked_schema({})):
            name = schema["function"]["name"]
            result = react._legacy_diagnostic(dict(ok=False, error="Refused"), name, [schema])
            self.assertEqual(result["error"], "Refused")
            self.assertIn("Usage: " + name + "(", result["hive_diagnostic"])


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.ctx = Ctx({"store.read": lambda p: {"value": {"tool_missing": "缺 {name}",
                                                           "tool_forbidden": "禁 {name}"}}})
        self.reg = self.ctx.tools

    def test_register_duplicate_list_and_tools_for(self):
        self.reg.register("a", "A", [], None, module="m", kinds=["role"])
        self.reg.register("b", "B", [], None, builtin=False)
        self.reg.register_demand("c", "C", [], "demand.x", kinds=None)
        with self.assertRaises(ValueError):
            self.reg.register("a", "A2", [], None)
        self.assertEqual([t["name"] for t in self.reg.list_tools()], ["a", "c"])
        self.assertEqual([t["name"] for t in self.reg.tools_for("role")], ["a", "b", "c"])
        self.assertEqual([t["name"] for t in self.reg.tools_for("other")], ["a", "b", "c"])

    def test_builtin_tools_open_to_all_kinds(self):
        """工具可用性不做会话类型收口：内置工具对任何会话类型都可见可执行。

        权限收口只留项目显式禁用——岗位名单/类型裁剪是“活干不动”的根源（PM 的
        repo_read tool_forbidden 根因回归）。
        """
        ctx = Ctx()
        tm.setup(ctx)
        for kind in ("pm", "role", "other"):
            names = [t["name"] for t in ctx.tools.tools_for(kind)]
            self.assertIn("repo_read", names)
            self.assertIn("shell", names)

    def test_pick_open_no_allow_no_kind_filter(self):
        """pick 不再按岗位名单/会话类型裁剪：全量放行，项目禁用由路由层收口。"""
        self.reg.register("a", "A", [{"name": "x"}], None, module="m", kinds=["role"])
        self.reg.register("b", "B", [], None)
        self.assertEqual([t["name"] for t in self.reg.pick(["b", "zzz"], None)], ["a", "b"])
        self.assertEqual([t["name"] for t in self.reg.pick([], "role")], ["a", "b"])
        self.assertEqual(self.reg.pick(["a"], None)[0]["params"], [{"name": "x"}])

    def test_execute_missing_and_session_defaults(self):
        self.reg.register("ro", "R", [], lambda c, a, session=None: {"ok": True},
                          kinds=["role"])
        with self.assertRaises(ApiError) as caught:
            run(self.reg.execute("nope", {}))
        self.assertEqual(caught.exception.code, "no_tool")
        # 会话类型不再收口执行：kind 与注册无关，任何会话都能跑
        self.assertEqual(run(self.reg.execute("ro", {}, session={"kind": "other"})),
                         {"ok": True})
        seen = {}

        async def fn(ctx, args, session=None):
            seen.update(args)
            return {"ok": True}

        self.reg.register("free", "F", [], fn)
        out = run(self.reg.execute("free", {}, session={"kind": "role", "ticket": "T",
                                                        "role": "pm", "id": "S"}))
        self.assertEqual(out, {"ok": True})
        self.assertEqual(seen, {"ticket": "T", "role": "pm", "session": "S"})
        self.reg.register("ticket_op", "Ticket operation", [], fn, module="tickets")
        seen.clear()
        run(self.reg.execute("ticket_op", {}, session={"ticket": "T", "role": "pm", "id": "S"}))
        self.assertEqual(seen, {"id": "T", "ticket": "T", "role": "pm", "session": "S"})
        seen.clear()
        run(self.reg.execute("free", {"id": "X", "ticket": "Y", "role": "r", "session": "s"},
                             session={"ticket": "T", "role": "pm", "id": "S"}))
        self.assertEqual(seen, {"id": "X", "ticket": "Y", "role": "r", "session": "s"})

    def test_execute_demand_defer_and_async_runtime(self):
        self.reg.register_demand("d", "D", [], "demand.d")
        out = run(self.reg.execute("d", {"x": 1}, defer=True))
        self.assertEqual(out["demand"], "demand.d")
        self.assertEqual(out["input"], {"tool": "d", "x": 1})
        out = run(self.reg.execute("d", {"x": 1}))
        self.assertEqual(out["name"], "demand.d")

    def test_execute_sync_function(self):
        self.reg.register("s", "S", [], lambda ctx, args, session=None: {"args": args})
        self.assertEqual(run(self.reg.execute("s", {"a": 1})), {"args": {"a": 1}})


class ShellCwdTest(unittest.TestCase):
    def setUp(self):
        self.ctx = Ctx({
            "store.read": lambda p: {"value": {"workspace_unavailable": "坏 {error}",
                                               "cwd_outside": "越界 {path}",
                                               "argv_required": "缺 argv"}},
            "exec.run": lambda p: p,
        })

    def test_no_project_and_modes(self):
        self.assertEqual(tm._shell_cwd(self.ctx, "x", None),
                         {"ok": True, "cwd": "x", "ensure": False})
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": False, "error": "boom", "code": "bad"}
        out = tm._shell_cwd(self.ctx, "x", {"project": "P"})
        self.assertEqual(out["code"], "bad")
        self.assertEqual(out["error"], "坏 boom")
        self.ctx.api.routes["store.read"] = lambda p: {"value": {}}
        out = tm._shell_cwd(self.ctx, "x", {"project": "P"})
        self.assertEqual(out["error"], "boom")
        self.ctx.api.routes["projects.workspace"] = lambda p: {"ok": True, "mode": "ticket"}
        self.assertEqual(tm._shell_cwd(self.ctx, "x", {"project": "P"})["cwd"], "x")
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": True, "mode": "root", "cwd": "/w", "sandbox": {"engine": "bwrap"}}
        self.assertEqual(tm._shell_cwd(self.ctx, "", {"project": "P"}),
                         {"ok": True, "cwd": "/w", "ensure": True,
                          "sandbox": {"engine": "bwrap"}})

    def test_outside_and_allowed(self):
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": True, "mode": "root", "cwd": "/w", "cwd_allowed": False}
        out = tm._shell_cwd(self.ctx, "x", {"project": "P"})
        self.assertEqual(out["code"], "cwd_outside")
        self.assertEqual(out["error"], "越界 /w")
        self.ctx.api.routes["store.read"] = lambda p: {"value": {}}
        out = tm._shell_cwd(self.ctx, "x", {"project": "P"})
        self.assertEqual(out["error"], "/w")
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": True, "mode": "root", "cwd": "/w", "cwd_allowed": True,
            "sandbox": {"engine": "bwrap"}}
        self.assertEqual(tm._shell_cwd(self.ctx, "x", {"project": "P"})["cwd"], "/w")

    def test_tool_shell_argv_cwd_and_exec(self):
        out = run(tm._tool_shell(self.ctx, {}))
        self.assertEqual(out["code"], "bad_request")
        self.assertEqual(out["error"], "缺 argv")
        self.ctx.api.routes["store.read"] = lambda p: {"value": {
            "argv_required": "缺 argv", "shell_wrapper_forbidden": "禁包装"}}
        self.assertFalse(tm._shell_wrapped([]))
        self.assertFalse(tm._shell_wrapped(["ls"]))
        self.assertFalse(tm._shell_wrapped(["bash", "script.sh"]))
        self.assertFalse(tm._shell_wrapped(["env", "A=1"]))
        for argv in (["bash", "-lc", "sed -i s/a/b/ x.py"],
                     ["sh", "-c", "echo x"], ["env", "A=1", "bash", "-c", "x"]):
            out = run(tm._tool_shell(self.ctx, {"argv": argv}))
            self.assertEqual(out["code"], "shell_wrapper_forbidden")
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": True, "mode": "root", "cwd": "/w", "cwd_allowed": False}
        out = run(tm._tool_shell(self.ctx, {"argv": ["echo"], "cwd": "x"},
                                 {"project": "P"}))
        self.assertEqual(out["code"], "cwd_outside")
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": True, "mode": "root", "cwd": "/w", "cwd_allowed": True}
        out = run(tm._tool_shell(self.ctx, {"argv": ["echo", 1]}, {"project": "P"}))
        self.assertEqual(out["argv"], ["echo", "1"])
        self.assertEqual(out["ensure_cwd"], True)
        self.assertEqual(out["timeout"], 300)
        # 整串命令不是 argv：按字符拆开会去 exec 一个叫 `e` 的程序
        out = run(tm._tool_shell(self.ctx, {"argv": "echo 1"}, {"project": "P"}))
        self.assertEqual(out["code"], "bad_request")

    def test_repo_read_allowlist_and_denies(self):
        for argv in (["bash", "-c", "rm x"], ["sed", "-i", "s/a/b/", "f"],
                     ["find", ".", "-delete"], ["git", "commit", "-m", "x"],
                     ["tee", "f"]):
            out = run(tm._tool_repo_read(self.ctx, {"argv": argv}))
            self.assertEqual(out["code"], "readonly_denied")
        # 参数级白名单：这些写法在旧黑名单下都放行过（sed 的 e/w、find 的
        # -fprintf/-okdir、git 的 --output/--open-files-in-pager、branch -D）。
        for argv in (["sed", "-n", "1e echo X", "f"],
                     ["sed", "-n", "1w /tmp/x", "f"],
                     ["sed", "e", "touch /tmp/x"],
                     ["sed", "-n", "1,5p;e id", "f"],
                     ["find", ".", "-fprintf", "/tmp/x", "%p"],
                     ["find", ".", "-fls", "/tmp/x"],
                     ["find", ".", "-okdir", "sh", "-c", "id", ";"],
                     ["git", "branch", "-D", "main"],
                     ["git", "branch", "new"],
                     ["git", "log", "--output=/tmp/x"],
                     ["git", "grep", "--open-files-in-pager=cmd", "pat"],
                     ["git", "-c", "core.pager=id", "log"],
                     ["ls", "--time-style=+%s"]):
            out = run(tm._tool_repo_read(self.ctx, {"argv": argv},
                                         {"project": "P"}))
            self.assertEqual(out["code"], "readonly_denied", argv)
        # argv 必须是字符串数组：字符串按字符拆开执行会跑一个叫 `i` 的程序
        out = run(tm._tool_repo_read(self.ctx, {"argv": "git status"}))
        self.assertEqual(out["code"], "bad_request")
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": True, "mode": "root", "cwd": "/w", "cwd_allowed": True}
        out = run(tm._tool_repo_read(self.ctx, {"argv": ["sed", "-n", "1,5p", "f"]},
                                     {"project": "P"}))
        self.assertEqual(out["argv"], ["sed", "-n", "1,5p", "f"])
        self.assertEqual(out["timeout"], 60)
        out = run(tm._tool_repo_read(self.ctx, {"argv": ["grep", "-rn", "wire_load"]},
                                     {"project": "P"}))
        self.assertEqual(out["code"], "readonly_denied")
        for options in (["-n"], ["-n", "--glob", "*.py"], ["--glob=*.py", "--type=py", "--color=never"]):
            argv = ["rg", *options, "wire_load", "m"]
            out = run(tm._tool_repo_read(self.ctx, {"argv": argv.copy()}, {"project": "P"}))
            self.assertEqual(out["argv"], argv)
            self.assertEqual(self.ctx.api.calls[-1][2]["argv"], argv)
        file_result = run(tm._tool_repo_read(self.ctx, {"path": "notes.txt"}, {"project": "P"}))
        self.assertEqual(file_result["argv"], ["cat", "--", "notes.txt"])
        self.assertFalse(run(tm._tool_repo_read(self.ctx, {"path": "notes.txt", "argv": ["ls"]}))["ok"])
        # cwd 收敛失败必须原样返回错误，不能继续执行检索
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": False, "code": "cwd_outside"}
        out = run(tm._tool_repo_read(self.ctx, {"argv": ["grep", "x", "m"]},
                                     {"project": "P"}))
        self.assertEqual(out["code"], "cwd_outside")
        # grep 无匹配 exit 1 且 stderr 为空：视为“没命中”，不是工具故障
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": True, "mode": "root", "cwd": "/w", "cwd_allowed": True}
        self.ctx.api.routes["exec.run"] = lambda p: {"code": 1, "err": "", "seconds": 1}
        out = run(tm._tool_repo_read(self.ctx, {"argv": ["grep", "x", "m"]},
                                     {"project": "P"}))
        self.assertTrue(out["ok"])
        self.assertFalse(out["matched"])
        self.assertEqual(out["code"], 1)


class RouteTest(unittest.TestCase):
    def _ctx(self):
        ext = {"e1": {"desc": "e", "demand": "d1", "deps": {"cli": ["git"], "pip": ["x"],
                                                             "env": ["TOKEN"], "config": ["c"]}},
               "e2": {"desc": "bad"},
               "e3": {"desc": "e3", "deps": {"pip": ["miss"]}},
               "": {"desc": "blank"}, "b1": {"desc": "clash"},
               "s1tool": {"desc": "disabled", "skill": "s1"}}
        skills = {"s1": {"status": "disabled"}}
        project = {"tools": ["dis"]}
        ctx = Ctx({
            "store.read": lambda p: (
                {"value": ext} if p.get("path") == "tools.yaml" else
                {"value": skills} if p.get("path") == "skills.yaml" else
                {"value": project} if p.get("path") == "P.yaml" else
                {"value": {"workspace_unavailable": "坏 {error}", "cwd_outside": "越界 {path}",
                           "tool_disabled": "禁 {name}", "tool_unavailable": "缺 {name}",
                           "tool_missing": "无 {name}"}}),
            "library.disabled_skills": lambda p: {"ids": ["s1"]},
            "projects.override_parts": lambda p: {"tools": ["dis"]},
            "host.which": lambda p: {"found": p["name"] != "bad"},
            "host.importable": lambda p: {"importable": p["name"] not in ("bad", "miss")},
            "host.env": lambda p: {"value": "v"},
            "config.get": lambda p: {"value": "v"},
            "host.readiness": lambda p: {"ready": p["tool"].get("name") != "e2"},
            "host.executable": lambda p: {"path": "/py"},
            "exec.run": lambda p: {"ok": p["argv"][-1] != "bad"},
        })
        ctx.ext = ext
        ctx.tools.register("b1", "B1", [], lambda c, a, session=None: {"ok": True},
                           module="m", kinds=["role"])
        return ctx

    def test_project_external(self):
        ctx = self._ctx()
        ext, disabled, names = tm._project_external(ctx, None)
        self.assertEqual(names, [])
        self.assertIn("e1", ext)
        self.assertEqual(disabled, ["s1"])
        _, _, names = tm._project_external(ctx, "P")
        self.assertEqual(names, ["dis"])

    def test_pick(self):
        ctx = self._ctx()
        out = tm._route_pick(ctx, {"project": "P", "tools": ["b1"], "kind": "role"})
        self.assertEqual([x["name"] for x in out["items"]],
                         ["b1", "e1", "e2", "e3"])
        out = tm._route_pick(ctx, {"kind": "role"})
        self.assertIn("e1", [x["name"] for x in out["items"]])

    def test_registered_array_schemas(self):
        ctx = self._ctx()
        for module in (tm, cloud, tickets, todos, react):
            module.setup(ctx)
        selected = ctx.api.registered["tools.pick"](ctx, {"kind": "pm"})
        schemas = ctx.api.registered["react.schemas"]({"tools": selected["items"]})
        functions = {row["function"]["name"]: row["function"] for row in schemas}
        expected = {
            "shell": ("argv", "string", True),
            "repo_read": ("argv", "string", False),
            "cloud_profile_save": ("categories", "string", True),
            "ticket_split": ("children", "object", True),
            "todo": ("items", "object", False),
        }
        for name, (key, item_type, required) in expected.items():
            with self.subTest(tool=name):
                params = functions[name]["parameters"]
                prop = params["properties"][key]
                self.assertEqual(prop["type"], "array")
                self.assertEqual(prop["items"]["type"], item_type)
                self.assertEqual(key in params["required"], required)

        for name in ("shell", "repo_read"):
            with self.subTest(command=name):
                fn = functions[name]
                props = fn["parameters"]["properties"]
                for desc in [fn["description"], *(p["description"] for p in props.values())]:
                    self.assertTrue(desc and desc.isascii(), desc)
                desc = props["argv"]["description"]
                example = json.loads(desc[desc.index("["):desc.rindex("]") + 1])
                self.assertIsInstance(example, list)
                self.assertTrue(example and all(isinstance(arg, str) for arg in example))
                self.assertTrue(run(tm.execute(ctx, name, {"argv": example}))["ok"])
                error = run(tm.execute(ctx, name, {"argv": " ".join(example)}))
                self.assertEqual(error["code"], "bad_request")

    def test_ticket_prompt_and_todo_guidance(self):
        import yaml
        from ai_new.modules.agent import library

        messages = ROOT / "ai_new/modules/agent/todos/data/messages.yaml"
        todo = yaml.safe_load(messages.read_text(encoding="utf-8"))
        ctx = Ctx({"store.read": lambda p: {"value": todo if p["module"] == "agent/todos" else {}}})
        for module in (tm, tickets, library, todos, react):
            module.setup(ctx)
        selected = ctx.api.registered["tools.pick"](ctx, {"kind": "pm"})
        schemas = ctx.api.registered["react.schemas"]({"tools": selected["items"]})
        functions = {row["function"]["name"]: row["function"] for row in schemas}
        expected = {
            "ticket_note": (["text"], ["history_count"]),
            "ticket_read_doc": (["path"], ["result.exists", "result.text", "result.truncated"]),
            "ticket_status": ([], ["role_state", "not_found"]),
            "ticket_close": (["verdict"], ["children_open", "verdict", "done"]),
            "ticket_split": (["children"], ["children"]),
            "todo": (["action"], ["todos", "counts", "not_found"]),
        }
        for name, (required, fields) in expected.items():
            with self.subTest(tool=name):
                fn = functions[name]
                params = fn["parameters"]
                self.assertCountEqual(params["required"], required)
                for field in fields:
                    self.assertIn(field, fn["description"])
                for desc in [fn["description"], *(p["description"] for p in params["properties"].values())]:
                    self.assertTrue(desc and desc.isascii(), desc)
        self.assertFalse({"role_spawn", "role_task", "prompt_read", "prompt_patch"} & functions.keys())
        session = {"id": "PM", "ticket": "T1", "role": "pm"}
        for name, args, demand in [
            ("ticket_note", {"text": "done"}, "ticket-note"),
            ("ticket_read_doc", {"path": "docs/check.md"}, "ticket-file"),
            ("ticket_close", {"verdict": "accepted"}, "ticket-close"),
        ]:
            with self.subTest(bridge=name):
                result = run(ctx.tools.execute(name, args, session=session, defer=True))
                self.assertEqual(result["demand"], demand)
                self.assertEqual(result["input"]["id"], session["ticket"])
                for key, value in args.items():
                    self.assertEqual(result["input"][key], value)
        note = run(ctx.tools.execute("ticket_note", {"id": "T2", "text": "done"},
                                     session={"id": "global"}, defer=True))
        self.assertEqual(note["input"]["id"], "T2")

    def test_external_array_schemas_follow_declarations(self):
        ctx = self._ctx()
        ctx.ext["sample"] = {"params": [
            {"name": "argv", "type": "array", "items": {"type": "integer", "minimum": 1}},
            {"name": "entries", "type": "list"},
        ]}
        tm.setup(ctx)
        tm.start(ctx)
        react.setup(ctx)
        selected = ctx.api.registered["tools.pick"](ctx, {"kind": "pm"})
        schemas = ctx.api.registered["react.schemas"]({"tools": selected["items"]})
        fn = next(row["function"] for row in schemas if row["function"]["name"] == "sample")
        props = fn["parameters"]["properties"]
        self.assertEqual(props["argv"]["type"], "array")
        self.assertEqual(props["argv"]["items"], {"type": "integer", "minimum": 1})
        self.assertEqual(props["entries"]["items"], {})

    def test_execute_disabled_unready_and_builtin(self):
        ctx = self._ctx()
        with self.assertRaises(ApiError) as caught:
            run(tm._route_execute(ctx, {"name": "dis", "session": {"project": "P"}}))
        self.assertEqual(caught.exception.code, "no_tool")
        ctx.api.routes["projects.override_parts"] = lambda p: {"tools": []}
        ctx.api.routes["host.readiness"] = lambda p: {"ready": False, "missing": ["x"]}
        with self.assertRaises(ApiError) as caught:
            run(tm._route_execute(ctx, {"name": "b1"}))
        self.assertEqual(caught.exception.code, "tool_unavailable")
        self.assertEqual(caught.exception.payload["missing"], ["x"])
        ctx.api.routes["host.readiness"] = lambda p: {"ready": True}
        out = run(tm._route_execute(ctx, {"name": "b1", "defer": True}))
        self.assertEqual(out, {"ok": True})

    def test_execute_external_and_missing(self):
        ctx = self._ctx()
        ctx.api.routes["host.readiness"] = lambda p: {"ready": True}
        out = run(tm._route_execute(ctx, {"name": "e1", "args": {"tool": "x", "a": 1}}))
        self.assertEqual(out["tool"], "e1")
        with self.assertRaises(ApiError) as caught:
            run(tm._route_execute(ctx, {"name": "nope"}))
        self.assertEqual(caught.exception.code, "no_tool")

    def test_snapshot_dedup_and_empty(self):
        ctx = self._ctx()
        snap = tm._collect_snapshot(ctx, [
            {"deps": {"cli": ["git", "git", ""], "pip": ["x", "x", ""],
                      "env": ["TOKEN", "TOKEN", ""], "config": ["c", "c", ""]}},
            {"deps": {}},
        ])
        self.assertEqual(snap, {"cli": {"git": True}, "pip": {"x": True},
                                "env": {"TOKEN": "v"}, "config": {"c": "v"}})

    def test_external_run_known_unknown(self):
        ctx = self._ctx()
        out = tm._route_external_run(ctx, {"tool": "e1", "args": {"tool": "z", "a": 1}})
        self.assertEqual(out["tool"], "e1")
        out = tm._route_external_run(ctx, {"tool": "nope"})
        self.assertEqual(out["code"], "external_pending")
        self.assertEqual(out["tool"], "nope")

    def test_list_scope_and_deps(self):
        ctx = self._ctx()
        out = tm._route_list(ctx, {"scope": "builtin"})
        self.assertEqual([x["name"] for x in out["items"]], ["b1"])
        out = tm._route_list(ctx, {"scope": "external", "disabled": ["s1"],
                                   "external": ctx.ext})
        self.assertIn("e1", [x["name"] for x in out["items"]])
        out = tm._route_deps(ctx, {"external": {}, "disabled": []})
        self.assertIn("ready", out)

    def test_install_missing(self):
        ctx = self._ctx()

        async def go():
            out = await tm._route_install_missing(ctx, {"disabled": [], "external": ctx.ext})
            self.assertEqual(out["installs"][0]["pkg"], "miss")
            self.assertTrue(out["installs"][0]["ok"])
            ctx.api.routes["exec.run"] = lambda p: {"ok": False, "error": "e"}
            out = await tm._route_install_missing(ctx, {"disabled": [], "external": ctx.ext})
            self.assertFalse(out["ready"])
            ctx.tools._tools.clear()
            out = await tm._route_install_missing(ctx, {"disabled": [], "external": {}})
            self.assertEqual(out["installs"], [])
        asyncio.run(go())

    def test_setup_start_register_shell(self):
        ctx = self._ctx()
        tm.setup(ctx)
        self.assertIn("tools.execute", ctx.api.registered)
        self.assertTrue(ctx.tools.has("shell"))
        tm.register(ctx, "x", "X", [], lambda c, a, session=None: {"ok": True})
        self.assertTrue(ctx.tools.has("x"))
        tm.start(ctx)
        self.assertTrue(ctx.tools.has("e1"))
        self.assertFalse(ctx.tools.has("missing"))
        self.assertFalse(ctx.tools.has("s1tool"))
        self.assertEqual(tm.list_tools(ctx), ctx.tools.list_tools())
        self.assertEqual(run(tm.execute(ctx, "x", {})), {"ok": True})


if __name__ == "__main__":
    unittest.main()
