"""Offline integration through the real demand, storage, return and replay boundaries."""
import hashlib
import io
import json
from ai_new.modules.agent_test.private._prompt_fixture import native_reply, assigned, assignment
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from _fixtures import stage, write_config
from _prompt_fixture import bind_case, load, MODULES
from ai_new.modules.agent.todos.private import _contract, _context, _execute, _format, _frames, _graph, _recall, _schema
from ai_new.modules.agent_common.boot.private._boot import Context, _build


class TicketPathTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        stage(self.directory)
        write_config(self.directory, dict(server=dict(host="127.0.0.1", port=0, token=""),
                                         api=dict(internal_call_mode="enforce")))
        self.enterContext(patch.dict(os.environ, AI_NEW_DATA=str(self.directory)))
        self.ctx = Context(Path.cwd())
        _build(self.ctx, start_phase=False)
        self.addCleanup(self.ctx.http.server_close)
        self.ctx.runtime.dispatch = Mock(return_value=dict(ok=True))
        self.ctx.cfg["llm"].update(model="fixture", base_url="http://localhost:11434/v1")
        self.ctx.cfg["todos"]["embedding_model"] = "fixture"
        self.requests = []
        self.offered = []
        self.systems = []
        self.steps = iter([dict(todos=[dict(input="child", tools=[])]),
                           dict(done=dict(input="returned")), dict(done=dict(input="delivered"))])

        async def fake_chat(ctx, payload):
            messages = payload["messages"]
            offered = {t["function"]["name"]: t["function"] for t in payload["tools"]}
            self.assertIn("memory", offered)
            self.assertEqual(set(offered["todo"]["parameters"]["properties"]), {"input", "receive"})
            self.requests.append(messages[-1]["content"])
            self.offered.append(offered)
            self.systems.append(messages[0]["content"])
            reply = native_reply(next(self.steps))
            return dict(reply, wire=dict(request=json.dumps(dict(messages=messages, tools=payload["tools"])), response=json.dumps(reply)))

        async def offline(ctx, payload):
            if payload["method"] == "GET":
                return dict(ok=True, text=json.dumps(dict(models=[dict(name="fixture", digest="offline")])))
            batch = json.loads(payload["body"])["input"]
            return dict(ok=True, text=json.dumps(dict(embeddings=[[1.0, 0.0] for item in batch])))

        self.ctx.api.substitute("net.request", offline)
        self.ctx.api.substitute("net.request_stream", offline)
        self.ctx.api.substitute("llm.chat", fake_chat)

    def invoke(self, name, /, **payload):
        response = self.ctx.demand_engine.run_callable(name, payload)
        self.assertTrue(response.get("ok"), str(response)[:800])
        return response["result"]

    def test_bare_conflicting_todo_retries_once_with_schema_then_native_calls_resume(self):
        self.ctx.cfg["llm"]["schema_retry"] = True
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Original", title="Original")
        first, second = assignment("Inspect"), assignment("Publish")
        submitted = json.dumps(dict(todo=first, input=second))
        chosen = dict(name="todo", arguments=dict(input=first))
        responses = iter([submitted, json.dumps(dict(calls=[chosen])), "observed", "delivered"])
        requests = []

        async def chat(ctx, payload):
            requests.append(payload)
            result = native_reply(next(responses))
            return dict(result, wire=dict(request=json.dumps(payload), response=json.dumps(result)))

        self.ctx.api.substitute("llm.chat", chat)
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        replay = self.invoke("ticket-replay", id=ticket["id"])
        self.assertEqual([bool(r.get("tools")) for r in requests], [True, False, True, True])
        self.assertEqual([bool(r.get("response_format")) for r in requests], [False, True, False, False])
        retry = requests[1]
        self.assertEqual(retry["response_format"], _schema.correction(requests[0]["tools"]))
        self.assertIn("JSON correction", retry["messages"][0]["content"])
        self.assertIn(submitted, retry["messages"][1]["content"])
        self.assertIn("Inspect", requests[2]["messages"][1]["content"])
        self.assertNotIn("Publish", requests[2]["messages"][1]["content"])
        self.assertEqual([row["depth"] for row in replay["turns"]], [0, 0, 1, 0])
        self.assertEqual([row["content"] for row in replay["messages"]], ["delivered"])

    def test_here_keeps_owner_and_history_across_failure_delegation_and_return(self):
        self.invoke("projects-create", name="demo")
        t = self.invoke("ticket-create", project="demo", goal="Original", title="Original")

        def lookup(number):
            return dict(name="session_recall", arguments={"turns": [number]})

        self.steps = iter([
            dict(here=[lookup(3)]), dict(here=[lookup(1)]),
            dict(todos=[dict(input="child")]),
            dict(here=[lookup(1)]), dict(done=dict(input="child returned", deliver=True)),
            dict(here=[lookup(1)]), dict(done=dict(input="final"))])
        self.ctx.runtime._run_demand("ticket-run", {"id": t["pm"]})
        replay = self.invoke("ticket-replay", id=t["id"])
        self.assertEqual([r["depth"] for r in replay["turns"]], [0, 0, 0, 1, 1, 0, 0])
        self.assertEqual([r["status"] for r in replay["turns"]], ["done"] * 7)
        self.assertEqual([r["content"] for r in replay["messages"]], ["child returned", "final"])
        self.assertIn("session_recall failed", self.requests[1])
        self.assertIn("Original", self.requests[1])
        self.assertIn("child", self.requests[4])
        self.assertIn("New failed receipts: 1/0.", self.systems[1])
        self.assertNotIn("New failed receipts:", self.systems[2])
        self.assertNotIn("New failed receipts:", self.systems[5])
        order = ["receipt 1/0", "receipt 2/1", "receipt 4/0/0", "model reply in practice 5", "receipt 6/2"]
        positions = [self.requests[-1].index(part) for part in order]
        self.assertEqual(positions, sorted(positions))

    def test_interleaved_native_calls_return_in_issue_order(self):
        self.invoke("projects-create", name="demo")
        t = self.invoke("ticket-create", project="demo", goal="Original", title="Mixed")

        def lookup(number):
            return dict(name="session_recall", arguments={"turns": [number]})

        self.steps = iter([
            dict(here=[lookup(1), dict(name="todo", arguments=dict(input=assignment("Check A"))),
                       lookup(2), dict(name="todo", arguments=dict(input=assignment("Check B"), receive=[1])),
                       lookup(3)]),
            "alpha reply", "beta reply", "final reply"])
        result = self.ctx.runtime._run_demand("ticket-run", {"id": t["pm"]})
        self.assertTrue(result["ok"])
        self.assertEqual(len(self.requests), 4)
        self.assertEqual(self.requests[1], "[Parent assignment]\n" + assigned("Check A"))
        self.assertIn("alpha reply", self.requests[2])
        order = ["receipt 1/tool/0", "alpha reply", "receipt 1/tool/1", "beta reply", "receipt 1/tool/2"]
        positions = [self.requests[-1].index(part) for part in order]
        self.assertEqual(positions, sorted(positions))
        replay = self.invoke("ticket-replay", id=t["id"])
        self.assertEqual([row["depth"] for row in replay["turns"]], [0, 1, 1, 0])
        self.assertEqual([m["content"] for m in replay["messages"]], ["final reply"])
        self.assertEqual([[(link["source"], link["kind"]) for link in t["dependencies"]]
                          for t in replay["turns"]], [[], [(1, "delegate")], [(1, "delegate"), (2, "receive")],
                          [(1, "continue"), (2, "return"), (3, "return")]])
        self.assertGreater(replay["checkpoint"]["revision"], 0)
        self.assertEqual(replay["checkpoint"]["depth"], 0)
        detail = self.invoke("ticket-replay", id=t["id"], number=1, pair=True)["detail"]
        self.assertEqual(len(detail["observations"]), 3)
        self.assertEqual(sum(r["elapsed_ms"] for r in detail["observations"].values()),
                         replay["turns"][0]["timings_ms"]["tools"])
        self.assertEqual(replay["turns"][-1]["timings_ms"]["tools"], 0)

    def test_nested_mixed_receipts_reach_each_caller_in_execution_order(self):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Original")

        def lookup(number):
            return dict(name="session_recall", arguments=dict(turns=[number]))

        def delegate(label):
            return dict(name="todo", arguments=dict(input=assignment(label)))

        self.steps = iter([
            dict(here=[lookup(4), delegate("middle"), lookup(5)]),
            dict(here=[lookup(6), delegate("inner"), lookup(7)]),
            dict(here=[lookup(8)]),
            "inner reply", "middle reply", "root reply"])
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertEqual(len(self.requests), 6)
        middle = ["2/tool/0/0", "3/0/0/0", "2/tool/0/1"]
        root = ["1/tool/0", *middle, "1/tool/1"]
        for index, expected in ((-2, middle), (-1, root)):
            text = self.requests[index]
            offsets = [text.index("receipt " + key) for key in expected]
            self.assertEqual(offsets, sorted(offsets))
            self.assertIn("New failed receipts: " + ", ".join(expected) + ".", self.systems[index])
            done = self.offered[index]["done"]["parameters"]["properties"]
            self.assertEqual(done["append_full_output"]["enum"], expected)
        replay = self.invoke("ticket-replay", id=ticket["id"], number=6, pair=True)["detail"]
        self.assertEqual(replay["input"]["messages"][-1]["content"], self.requests[-1])

    def workspace_program(self, cwd=""):
        import sys
        workspace = self.ctx.api.call("projects.workspace", dict(id="demo", cwd=cwd), caller=None)
        sandbox = workspace["sandbox"]
        if sandbox["engine"] == "bwrap":
            return "python3", Path(sandbox["cwd"])
        return sys.executable, Path(workspace["cwd"])

    def test_workspace_typo_never_creates_or_runs_in_a_directory(self):
        import asyncio
        self.invoke("projects-create", name="demo")
        root = self.directory / "workspace"
        root.mkdir()
        self.invoke("projects-set-root", id="demo", root=str(root))
        session = dict(project="demo")
        python, _ = self.workspace_program()
        argv = [python, "-c", "from pathlib import Path;print(Path.cwd())"]
        for cwd in ("@project", "typo/missing", str(root / "absent")):
            result = asyncio.run(self.ctx.tools.execute("exec", dict(argv=argv, cwd=cwd), session))
            self.assertEqual(result.get("code"), "cwd_unavailable", result)
            self.assertFalse(list(root.iterdir()))
        for sub in ("", "folder"):
            if sub:
                (root / sub).mkdir()
            result = asyncio.run(self.ctx.tools.execute("exec", dict(argv=argv, cwd=sub), session))
            self.assertTrue(result["ok"], result)
            self.assertEqual(Path(result["cwd"]), root / sub)
            _, visible = self.workspace_program(sub)
            self.assertEqual(Path(result["out"].strip()), visible)
        result = asyncio.run(self.ctx.tools.execute("exec", dict(
            argv=[python, "-c", "import time; time.sleep(5)"], timeout=0.1), session))
        self.assertEqual(result.get("killed"), "timeout", result)
        self.assertIn("timed out", result["error"])
        self.assertNotIn("None", result["error"])

    def test_exec_preserves_workspace_operands_and_returns_process_status(self):
        import asyncio
        import sys
        bind_case(self)
        catalog = self.ctx.api.call("tools.pick", dict(project="demo"))["items"]
        done = next(t for t in _recall.controls() if t["name"] == "done")
        native = _schema.signatures([done, *catalog])
        source = self.directory / "sample text.txt"
        source.write_text("workspace file", encoding="utf8")
        script = "from pathlib import Path; import sys; print(Path(sys.argv[1]).read_text(encoding='utf8'))"
        args = dict(cwd=str(self.directory), argv=[sys.executable, "-c", script, source.name])
        call = dict(name="exec", arguments=args)
        decoded = _format.parse_native([dict(function=call)], native, {})
        self.assertEqual(decoded, [call])
        result = asyncio.run(self.ctx.tools.execute("exec", args))
        self.assertEqual(result["code"], 0, result)
        self.assertEqual(result["out"].strip(), "workspace file")
        source.unlink()
        failure = asyncio.run(self.ctx.tools.execute("exec", args))
        self.assertNotEqual(failure["code"], 0)
        self.assertIn(source.name, failure["err"])

    def test_quoted_argv_rejection_identifies_the_field_and_expected_type(self):
        bind_case(self)
        native = _schema.signatures(self.ctx.api.call("tools.pick", dict(project="demo"))["items"])
        def parse(argv):
            call = dict(name="exec", arguments=dict(argv=argv))
            return _format.parse_native([dict(function=call)], native, {})
        with self.assertRaises(_graph.Gap) as rejected:
            parse("['program', 'value']")
        for text in ("call[1].exec.arguments.argv", "JSON array", "string", "double-quoted"):
            self.assertIn(text, str(rejected.exception))
        self.assertEqual(parse('["program","value"]'), parse(["program", "value"]))

    def test_exec_preserves_literal_arguments_and_only_publishes_written_files(self):
        self.invoke("projects-create", name="demo")
        root = self.directory / "workspace"
        root.mkdir()
        self.invoke("projects-set-root", id="demo", root=str(root))
        ticket = self.invoke("ticket-create", project="demo", goal="Share a file")
        python, _ = self.workspace_program()
        def run(script, *args):
            return dict(name="exec", arguments=dict(argv=[python, "-c", script, *args]))
        publish = dict(name="publish", arguments=dict(path="result.txt"))
        self.steps = iter([
            dict(here=[run("import sys; print(*sys.argv[1:])", "text", ">", "result.txt", "&&", "|"), publish]),
            dict(here=[run("from pathlib import Path; Path('result.txt').write_bytes(b'written')"), publish]),
            "A reply"])
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertNotIn("shell", self.offered[0])
        argv = self.offered[0]["exec"]["parameters"]["properties"]["argv"]
        for token in (">", "&&", "|", "literal"):
            self.assertIn(token, argv["description"])
        cwd = self.offered[0]["exec"]["parameters"]["properties"]["cwd"]
        self.assertIn("workspace root", cwd["description"])
        self.assertIn("text > result.txt && |", self.requests[1])
        self.assertIn("publish failed", self.requests[1])
        self.assertIn("Confirmed publish calls in this branch: 1", self.systems[2])
        self.assertEqual([r["path"] for r in self.invoke("ticket-files", id=ticket["id"])["items"]], ["result.txt"])

    def test_exec_forwards_interpreters_and_options_without_command_filters(self):
        import asyncio
        observed = []
        async def record(ctx, payload):
            observed.append(payload["argv"])
            return dict(ok=True, code=0, out="", err="", seconds=0)
        self.ctx.api.substitute("exec.run", record)
        for command in (["sh", "-c"], ["bash", "-lc"], ["env", "MODE=demo", "dash", "-c"],
                        ["ksh", "-c"], ["zsh", "-c"]):
            argv = [*command, "printf '%s' value > item.txt"]
            result = asyncio.run(self.ctx.tools.execute("exec", dict(argv=argv)))
            self.assertTrue(result["ok"], result)
            self.assertEqual(observed.pop(), argv)

    def test_direct_and_saved_interpreters_can_write_and_publish_from_workspace(self):
        import asyncio
        import shutil
        import sys
        self.invoke("projects-create", name="demo")
        root = self.directory / "workspace"
        root.mkdir()
        self.invoke("projects-set-root", id="demo", root=str(root))
        if shutil.which("sh"):
            def writer(name):
                return ["sh", "-c", 'printf "%s" "contents" > "$1"', "writer", name]
        else:
            def writer(name):
                return [sys.executable, "-c", "import pathlib,sys; pathlib.Path(sys.argv[1]).write_bytes(b'contents')", name]
        for name in ("practice", "continue", "tools"):
            result = asyncio.run(self.ctx.tools.execute("project_tool", dict(
                action="save", name=name, description="Write a project sample.", argv=writer("saved file.txt")),
                session=dict(project="demo")))
            self.assertTrue(result["ok"], result)
        catalog = {t["name"]: t for t in self.ctx.api.call("tools.pick", dict(project="demo"))["items"]}
        old_names = ["practice", "continue", "tools"]
        self.assertEqual(_frames.requirements(dict(before_done=old_names), catalog), old_names)
        ticket = self.invoke("ticket-create", project="demo", goal="Share both files", meta=dict(before_done=["practice"]))
        self.steps = iter([
            dict(here=[dict(name="means", arguments=dict(collection="tools", query="practice"))]),
            dict(here=[dict(name="exec", arguments=dict(argv=writer("direct file.txt"))),
                       dict(name="practice", arguments={}),
                       dict(name="publish", arguments=dict(path="direct file.txt")),
                       dict(name="publish", arguments=dict(path="saved file.txt"))]),
            "A reply"])
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        for field in ("cwd", "timeout", "max_out_chars"):
            self.assertEqual(self.offered[1]["practice"]["parameters"]["properties"][field],
                             self.offered[1]["exec"]["parameters"]["properties"][field])
        files = self.invoke("ticket-files", id=ticket["id"])["items"]
        self.assertCountEqual([r["path"] for r in files], ["direct file.txt", "saved file.txt"])
        for entry in files:
            self.assertEqual((root / entry["path"]).read_bytes(), b"contents")

    def test_exec_preserves_project_exclusions_across_the_rename(self):
        import asyncio
        for name in ("shell", "exec"):
            self.ctx.api.call("store.write", dict(module="agent/projects", path="demo.yaml",
                                                  value=dict(overrides=dict(tools=[name]))), caller=None)
            session = dict(project="demo")
            offered = {row["name"] for row in self.ctx.api.call("tools.pick", session)["items"]}
            self.assertFalse({"exec", "shell", "project_tool"} & offered)
            with self.assertRaises(self.ctx.ApiError) as refused:
                asyncio.run(self.ctx.api.acall("tools.execute", dict(session=session, name="exec", args={}), caller=None))
            self.assertEqual(refused.exception.code, "no_tool")

    def test_project_exec_routes_retire_with_the_command(self):
        import asyncio
        import sys
        bind_case(self)
        self.invoke("projects-create", name="demo")
        session = dict(project="demo")

        def change(**args):
            return asyncio.run(self.ctx.tools.execute("project_tool", args, session=session))
        def catalog():
            return {t["name"]: t for t in self.ctx.api.call("tools.pick", session)["items"]}
        args = dict(action="save", name="sample", description="Sample output",
                    argv=[sys.executable, "-c", "print(17)"])
        result = change(**args)
        saved = result["definition"]
        observed = json.loads(_recall.observation(self.ctx, dict(name="project_tool", arguments=args),
                                                  result, True))
        self.assertEqual(observed, dict(name="sample", changed=True, revision=saved["revision"]))
        before = catalog()
        self.assertNotIn("print(17)", str(_schema.signatures([before["sample"]])))
        self.assertNotIn("print(17)", _recall.tool_document(self.ctx, before["sample"], {})["text"])
        label = dict(action="save", name="sample", labels=["example"])
        result = _recall.labels.operate(self.ctx, label, dict(session, catalog=before))
        self.assertTrue(result["ok"], result)
        after = catalog()
        self.assertEqual(after["sample"]["binding"], saved)
        self.assertEqual(after["sample"]["route"]["labels"], ["example"])
        invocation = dict(name="sample", args={}, session=dict(session, catalog=after))
        run = asyncio.run(self.ctx.api.acall("tools.execute", invocation, caller=None))
        self.assertEqual(run.get("out", "").strip(), "17", run)
        self.assertFalse(change(**args)["changed"])
        self.assertEqual(change(action="show", name="sample")["definition"], saved)
        self.assertTrue(change(action="remove", name="sample", revision=saved["revision"])["ok"])
        self.assertNotIn("sample", catalog())
        rejected = asyncio.run(self.ctx.api.acall("tools.execute", invocation, caller=None))
        self.assertEqual(rejected["code"], "stale_tool")
        stale = _recall.labels.operate(self.ctx, label, dict(session, catalog=before))
        self.assertEqual(stale["code"], "conflict")
        self.assertTrue(change(**args)["ok"])
        self.assertNotIn("route", catalog()["sample"])
        self.assertEqual(set(_recall.labels.read(self.ctx)["tools"]), set(before) - {"sample"})

    def test_tool_contracts_follow_catalog_through_every_form_and_receipt(self):
        bind_case(self)
        catalog = self.ctx.api.call("tools.pick", dict(project="demo"))["items"]
        stored = _recall.labels.read(self.ctx)
        active = _recall.labels.active(self.ctx, catalog, stored)
        self.assertEqual(set(active), {t["name"] for t in catalog},
                         "Review changed routes and rebind only the signatures that still match their labels.")
        self.assertEqual(set(stored["tools"]), set(active),
                         "Remove labels for retired tools before rebuilding the vector index.")
        for path in MODULES.glob("agent*/*/data/builtins.yaml"):
            for name, definition in load(path).items():
                selected = next(t for t in catalog if t["name"] == name)
                for key in ("params", "result_reader", "returns"):
                    self.assertEqual(selected.get(key), definition.get(key), (name, key))
                self.assertIn(definition["returns"]["summary"], _recall.manual(selected))
        controls = {t["name"]: t for t in _recall.controls()}
        _execute.with_index(controls)
        todo = controls.pop("todo")
        tools = [*controls.values(), *catalog, _contract.section("publication")]
        native = _schema.signatures([todo, *tools])
        allowed = {t["function"]["name"]: t["function"]["parameters"] for t in native}
        for spec in tools:
            name = spec["name"]
            if name == "done":
                continue
            schema = allowed[name]
            manual = _recall.manual(spec)
            covered = set()
            for form in schema.get("anyOf", [schema]):
                with self.subTest(name=name, form=_schema.usage(form)):
                    args = {}
                    for key, field in form["properties"].items():
                        args[key] = field["enum"][0] if "enum" in field else {
                            "string": "sample-" + key, "integer": 7, "number": 1.25,
                            "boolean": False, "array": [], "object": {}}[field["type"]]
                        if field.get("minItems"):
                            args[key] = [1] if field["items"]["type"] == "integer" else ["example"]
                    covered.update(args)
                    item = dict(name=name, arguments=args)
                    batch = [dict(input="Report the observation.", tools=[item])]
                    self.assertEqual(_format.parse_native([dict(function=item)], native, {}), [item])
                    signature = name + "(" + _schema.usage(form) + ")"
                    self.assertIn(signature, manual)
                    for ok in (False, True):
                        value = dict(ok=ok, error="test")
                        body = _recall.observation(self.ctx, item, value, ok)
                        self.assertEqual(json.loads(body), value)
                        if not ok:
                            self.assertIn("Usage: " + signature, _recall.failure_details(self.ctx, item, spec, value))
                        parent = _frames.create(dict(input="Report", tools=[]))
                        parent.update(owner=9, state="children", returns=[], batch=batch)
                        child = _frames.child(parent)
                        _, _, invocation = _frames.dispatch(child)
                        _frames.receive(self.ctx, child, invocation, name, body, 9, ok)
                        expected = json.dumps(args, ensure_ascii=False, separators=(",", ":"))
                        header = child["results"][0]["header"]
                        self.assertIn(expected, header)
                        self.assertIn(header, _frames.assemble(self.ctx, child)[0])
                        _frames.collect(self.ctx, parent, child["destination"], 10, _context.archive(self.ctx, "Reply"), child)
                        _frames.complete(parent)
                        self.assertIn(header, _frames.assemble(self.ctx, parent)[0])
            self.assertEqual(covered, {p["name"] for p in spec["params"]}, name)

    def test_archived_arguments_are_readable_and_preserve_the_failed_call(self):
        import asyncio
        bind_case(self)
        args = dict(unknown_field="x" * 500, part="messages.1.user", number=271, view="output")
        item = dict(name="archive", arguments=args)
        frame = _frames.create(dict(input="Report", tools=[item]), 4, "/0")
        sources = {}
        _, _, invocation = _frames.dispatch(frame)
        _frames.receive(self.ctx, frame, invocation, "archive", "error" * 2048, 4, False, sources=sources)
        receipt = frame["results"][0]
        _execute.bind_readers(frame, [receipt], {"context": {}})
        self.assertIn("context", frame["available"])
        text, parts = _frames.assemble(self.ctx, frame)
        focus = dict(first=5, calls=[item], text=text, parts=parts, receipts=[receipt])
        self.assertTrue(_context._reduce(focus))
        for content in (text, focus["text"]):
            self.assertIn('"part":"messages.1.user"', content)
            self.assertIn("unknown_field", content)
            self.assertNotIn(args["unknown_field"], content)
            self.assertIn(receipt["argument_source"], content)
        page = asyncio.run(_context.operate(self.ctx, dict(action="read", source=receipt["argument_source"]),
                                           dict(sources=sources)))
        self.assertTrue(page["ok"], page)
        self.assertEqual(json.loads(page["text"]), args)

    def test_unknown_part_returns_the_requested_coordinate_and_available_fields(self):
        bind_case(self)
        args = dict(number=271, view="output", part="messages.1.user")
        turn = dict(practice_id=271, input_ref=True, status="done")
        with patch.object(_context, "experience", return_value=dict(output={"assistant.0": "reply"})):
            with self.assertRaises(_graph.Gap) as error:
                _recall.read_archive(self.ctx, dict(id="example", practices=[turn]), args)
        for token in ("271", "output", "messages.1.user", "assistant.0"):
            self.assertIn(token, str(error.exception))

    def test_pause_preflights_the_entire_batch_before_writing(self):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Test", title="Test")
        tid, owner = ticket["id"], ticket["pm"]
        plan = self.ctx.api.call("tickets.freeze", {"id": tid})
        self.assertEqual(len(plan["effects"]), 2)
        del plan["effects"][1]["args"]["now"]
        with self.assertRaisesRegex(self.ctx.ApiError, "apply_freeze.in.now"):
            self.ctx.api.call("runtime.apply", {"effect": plan["effects"]})
        self.assertFalse(self.invoke("ticket-get", id=tid)["frozen"])
        self.assertEqual(self.invoke("ticket-freeze", id=tid)["locked"], [owner])
        self.ctx.runtime.dispatch.reset_mock()
        self.assertEqual(self.invoke("ticket-unfreeze", id=tid)["released"], [owner])
        self.ctx.runtime.dispatch.assert_called_once()

    def test_model_stream_through_registered_transport(self):
        from unittest.mock import AsyncMock
        from ai_new.modules.agent_common import llm, net
        from ai_new.modules.agent_common.net.private import _client
        from ai_new.modules.agent_test.private.test_net_client import Reader, Writer

        self.ctx.api.substitute("net.request_stream", net._route_request_stream)
        self.ctx.api.substitute("llm.chat", llm._route_chat)
        fragments = [b'{"message":{"content":"hel"},"done":false}\n',
                     b'{"message":{"content":"lo"},"done":true,"done_reason":"stop"}\n']
        observed = []
        with patch.object(_client, "_connect", AsyncMock(return_value=(Reader(fragments), Writer()))), \
             patch.object(_client, "_read_status", AsyncMock(return_value=(200, {}))):
            reply = self.ctx.api.call("llm.chat", dict(messages=[dict(role="user", content="hello")],
                                                       cancel=dict(id="session", since=0), stop_when=observed.append,
                                                       response_format=dict(type="json_schema", json_schema=dict(
                                                           name="answer", schema=dict(type="object")))))
        self.assertTrue(reply.get("ok"), reply.get("error"))
        self.assertEqual(reply["content"], "hello")
        self.assertEqual(observed, ["hel", "lo"])

    def test_invalid_event_invalidates_the_whole_stream(self):
        import asyncio
        from unittest.mock import AsyncMock
        from ai_new.modules.agent_common.net.private import _client
        from ai_new.modules.agent_test.private.test_net_client import Reader, Writer
        for damaged in (b'{broken', b'{"function":{"arguments":"a","arguments":"b"}}', b'[]', b'{"text":"\xff"}'):
            fragments = [b'data: {"choices":[{"delta":{"content":"before"}}]}\n',
                         b'data: ' + damaged + b'\n', b'data: {"choices":[{"delta":{"content":"after"}}]}\n', b'data: [DONE]\n']
            with patch.object(_client, "_connect", AsyncMock(return_value=(Reader(fragments), Writer()))), patch.object(
                    _client, "_read_status", AsyncMock(return_value=(200, {}))):
                reply = asyncio.run(_client.arequest_stream(self.ctx, "http://example.invalid/v1/chat/completions", retries=0))
            self.assertEqual(reply.get("code"), "invalid_stream", reply)
            self.assertNotIn("items", reply)

    def test_declared_input_precedes_side_effects(self):
        with self.assertRaisesRegex(self.ctx.ApiError, "ticket-create.input.meta"):
            self.invoke("ticket-create", project="demo", meta={"profiel": "pc"})
        with self.assertRaisesRegex(self.ctx.ApiError, "interrupt"):
            self.invoke("ticket-message", id="unknown", text="hello", interrupt=1)
        self.ctx.runtime.dispatch.assert_not_called()

    def test_login_and_logout(self):
        account = self.ctx.cfg["server"]["auth"]
        account.update(enabled=True, username="owner", salt="fixture",
                       password_hash=hashlib.sha256(b"fixture:example").hexdigest())
        self.assertTrue(self.invoke("auth-status")["enabled"])
        session = self.invoke("auth-login", username="owner", password="example", peer="local")
        self.assertEqual(session["username"], "owner")
        self.assertTrue(self.invoke("auth-logout", token=session["token"])["removed"])

    def test_project_and_ticket_management(self):
        self.invoke("projects-create", name="demo")
        self.invoke("projects-rename", id="demo", name="renamed")
        self.assertEqual(self.invoke("projects-list")["items"][0]["name"], "renamed")
        workspace = self.directory / "workspace"
        workspace.mkdir()
        self.invoke("projects-set-root", id="demo", root=str(workspace))
        self.assertIn("fixture", [item["model"] for item in self.invoke("ticket-models")["items"]])
        ticket = self.invoke("ticket-create", project="demo", title="Test")
        tid, owner = ticket["id"], ticket["pm"]
        self.invoke("ticket-edit", id=tid, project="demo", owner=owner, version=0, title="Edited", note="Note")
        self.assertEqual(self.invoke("ticket-list", project="demo")["items"][0]["title"], "Edited")
        self.assertEqual(self.invoke("ticket-note", id=tid, text="saved")["note"], "saved")
        self.invoke("ticket-delete", project="demo", ids=[tid], owners={tid: owner}, permanent=True)
        self.assertFalse(self.invoke("ticket-list", project="demo")["items"])
        self.assertTrue(workspace.is_dir())

    def test_cleanup_requires_the_reviewed_batch(self):
        path = self.directory / "agent/logs/sessions/.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("status: idle\n", encoding="utf8")
        report = self.invoke("ticket-storage")
        self.assertEqual(report["counts"]["unbound"], 1)
        denied = self.ctx.demand_engine.run_callable("ticket-history-cleanup", {"review": "stale"})
        self.assertFalse(denied["ok"])
        self.assertTrue(path.exists())
        self.invoke("ticket-history-cleanup", review=report["review"])
        self.assertFalse(path.exists())

    def test_saved_search_exposes_visible_and_readable_range(self):
        import asyncio
        bind_case(self)
        for collection in ("tools", "checklists", "practices"):
            session = dict(id="session", project="project", ticket="ticket", catalog={t["name"]: t for t in self.ctx.api.call("tools.pick", dict(project="project"))["items"]}, sources={})
            rows = [dict(candidate=str(i), rank=i, number=i, view="input", part="messages.1.user",
                         text="value " + str(i), offset=0, limit=7, chars=7) for i in range(1, 8)]
            trace = dict(collection=collection, ranking=rows, population=7, method="Cosine similarity")
            info = _recall.labels.record_search(self.ctx, session, trace, 29, "1/0/0")
            self.assertEqual(len(info["matches"]), 3)
            self.assertIn("search/29", info["read"])
            self.assertIn("1 through 7", info["read"])
            self.assertEqual(info["next"]["arguments"]["rank"], 4)
            args = dict(info["next"]["arguments"], rank=7)
            def execute(name, args):
                return asyncio.run(self.ctx.api.acall("tools.execute", dict(name=name, args=args, session=session), caller=None))
            last = execute("context", args)
            self.assertEqual(execute("tool_labels", dict(action="inspect", search=29))["ranking"][-1]["rank"], 7)
            self.assertIsInstance(execute("tool_labels", dict(action="open"))["children"], dict)
            self.assertEqual(last["ranked"], 7)
            self.assertEqual(last["match"]["text"], "value 7")
            self.assertIsNone(last["next"])

    def test_checklist_ids_resolve_and_commands_cannot_be_substituted(self):
        import asyncio
        bind_case(self)
        session = dict(id="S", project="demo", ticket="T")
        def catalog():
            return {item["name"]: item for item in self.ctx.api.call("tools.pick", dict(project="demo"))["items"]}
        def execute(name, /, **args):
            return asyncio.run(self.ctx.api.acall("tools.execute", dict(name=name, args=args, session=session), caller=None))
        index = execute("checklist", action="list")["checklists"]
        self.assertTrue(index)
        for key in index:
            opened = execute("checklist", action="open", checklist_id=key)
            self.assertIn(key, opened["read_revisions"])
        first = execute("project_tool", action="save", name="report", description="A", argv=["alpha"])["definition"]
        execute("project_tool", action="save", name="report", description="B", argv=["beta"], revision=first["revision"])
        job = dict(input="Inspect", tools=[dict(name="report", arguments={})])
        frame = _frames.create(job, 1, "/0", dict(available={"report": 1}))
        owner = dict(practice_id=1, command_revisions={"report": first["revision"]})
        _frames.dispatch(frame)
        rec = dict(session, stack=[frame], meta={"successful": []}, practices=[owner], todos=[],
                   sources={}, pending_tool=frame["waiting"])
        with patch.object(_execute.practice, "available", side_effect=lambda *args: catalog()), patch.object(_execute, "invoke") as invoke:
            asyncio.run(_execute.execute_slot(self.ctx, rec, frame, {}, frame["waiting"], ""))
            invoke.assert_not_called()
        self.assertFalse(frame["results"][0]["ok"])
        self.assertIn("No command ran", _context.resolve(self.ctx, frame["results"][0]["ref"]))

    def test_caller_lookup_resolves_long_arguments_without_inlining_them(self):
        bind_case(self)
        command = "file-" + "x" * 500
        item = dict(name="exec", arguments=dict(argv=["example", command]))
        for sources in (None, {}):
            receipt = dict(name="exec", number=1, invocation="1/0/0", ok=False, ref=_context.archive(self.ctx, "failed"))
            receipt["header"] = _frames.result_header(0, item, receipt, ctx=self.ctx, sources=sources)
            frame = _frames.create(dict(input="caller", tools=[]))
            reply = dict(number=2, invocation="1/0", evidence=[receipt], ref=_context.archive(self.ctx, "summary"))
            frame["history"] = [dict(owner=1, returns=[reply])]
            text, parts = _frames.assemble(self.ctx, frame)
            self.assertNotIn(command, text)
            lookup = _recall.content.tool_input(text, parts, [], resolve=lambda ref: _context.resolve(self.ctx, ref))
            self.assertIn("example\n" + command, lookup)
            self.assertNotIn(command, json.dumps(parts))

    def test_interrupted_dispatch_remains_readable_and_has_no_fabricated_return(self):
        bind_case(self)
        turn = dict(practice_id=1, status="interrupted", id="P1", dispatch=dict(slots=2),
                    messages=[dict(role="assistant", content="Planned")],
                    input_ref=_context.archive(self.ctx, json.dumps(dict(messages=[dict(role="user", content="Original")]))))
        rec = dict(id="S", sources={}, practices=[turn])
        for view, expected in (("input", "Original"), ("output", "Planned")):
            page = _recall.read_archive(self.ctx, rec, dict(number=1, view=view))
            self.assertEqual(page["status"], "interrupted")
            self.assertIn(expected, page["text"])
        self.assertNotIn("returned", turn["dispatch"])

    def test_bad_archive_part_survives_the_actual_ticket_return(self):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Read", title="Read")
        args = dict(number=1, view="output", part="messages.1.user")
        read = dict(name="archive", arguments=args)
        self.steps = iter([dict(todos=[dict(input="Inspect")]), dict(here=[read]),
                           dict(done=dict(input="Reported")), dict(done=dict(input="Finished"))])
        result = self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertTrue(result["ok"])
        self.assertEqual(len(self.requests), 4)
        for text in self.requests[2:]:
            self.assertIn('"part":"messages.1.user"', text)
            body, = [json.loads(line) for line in text.splitlines() if line.startswith('{"ok": false')]
            self.assertIn('Unknown output part "messages.1.user"', body["error"])
            self.assertIn('assistant.0', body["error"])
            self.assertNotIn("Usage:", body["error"])
            self.assertIn('receipt 2/0/0', text)

    def test_model_claims_neither_change_receipt_status_nor_choose_the_next_action(self):
        import asyncio
        self.invoke("projects-create", name="demo")
        failed = dict(name="archive", arguments=dict(number=999))
        for retry in (False, True):
            with self.subTest(retry=retry):
                ticket = self.invoke("ticket-create", project="demo", goal="Observe", title="Observe")
                self.requests.clear()
                branch = [dict(todos=[dict(input="Continue", tools=[])]),
                          dict(done=dict(input="Another reply"))] if retry else []
                self.steps = iter([dict(todos=[dict(input="Check")]), dict(here=[failed]),
                                   dict(done=dict(input="It worked")), *branch,
                                   dict(done=dict(input="My reply"))])
                run = self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
                self.assertTrue(run["ok"])
                rec = run["result"]["rec"]
                self.assertEqual(len(self.requests), 4 + len(branch))
                log = self.ctx.storage.journal("agent/logs", rec["journal"])
                session = dict(sources=log.read("source"))
                page = asyncio.run(_context.operate(self.ctx, dict(action="read", source="result/2/0/0"), session))
                self.assertTrue(page["ok"], page)
                self.assertFalse(json.loads(page["text"])["ok"])
                for index in {3, len(self.requests) - 1}:
                    body = self.requests[index]
                    self.assertIn("archive failed", body)
                    self.assertIn("model reply in practice 3]", body)
                    self.assertIn("It worked", body)
                    parts = log.read("practice", index + 1)[str(index + 1)]["input_map"]["parts"]
                    self.assertEqual([part["ok"] for part in parts if part["kind"] == "evidence" and "invocation" in part], [False])
                    self.assertTrue(all("ok" not in part for part in parts if part["kind"] == "done"))
                ref = rec["messages"][-1]["delivery_ref"]
                delivery = log.read("delivery", ref)[str(ref)]
                self.assertEqual(delivery["content"], "My reply")
                self.assertEqual([op["ok"] for op in delivery["operations"]], [False])

    def test_prerequisites_checked_before_creation(self):
        self.invoke("projects-create", name="demo")
        for meta in (dict(before_done=["no_such_tool"]), dict(before_done=["done"]),
                     dict(before_done=["ticket_close"]), dict(before_done=["publish"], tool_access="read")):
            result = self.ctx.demand_engine.run_callable("ticket-create", dict(project="demo", goal="Test", meta=meta))
            self.assertFalse(result["ok"])
            self.assertNotIn("runtime.apply", result["calls"])
            self.assertIn("before_done", str(result["failed"]))
        self.ctx.runtime.dispatch.assert_not_called()
        ticket = self.invoke("ticket-create", project="demo", goal="Test",
                             meta=dict(before_done=[" publish ", "session_recall", "publish"]))
        self.assertEqual(ticket["rec"]["meta"]["before_done"], ["publish", "session_recall"])

    def test_retry_reuses_created_ticket_after_project_command_retirement(self):
        import asyncio
        self.invoke("projects-create", name="demo")
        def change(**args):
            return asyncio.run(self.ctx.tools.execute("project_tool", args, session=dict(project="demo")))
        saved = change(action="save", name="sample", description="Inspect", argv=["example"])["definition"]
        opts = dict(project="demo", request_id="retry", goal="Inspect", meta=dict(before_done=["sample"]))
        first = self.invoke("ticket-create", **opts)
        self.assertTrue(change(action="remove", name="sample", revision=saved["revision"])["ok"])
        again = self.invoke("ticket-create", **opts)
        self.assertEqual(again["id"], first["id"])
        self.assertTrue(again["reused"])
        self.ctx.runtime.dispatch.assert_called_once()

    def test_ticket_round_trip(self):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Test", title="Test", request_id="r1")
        self.ctx.runtime.dispatch.assert_called_once()
        result = self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertTrue(result["ok"])
        self.assertEqual(len(self.requests), 3, result["result"]["rec"]["meta"])
        self.assertEqual(self.requests[0], "[User input]\nTest")
        self.assertEqual(self.requests[1], "[Parent assignment]\n"+assigned("child"))
        self.assertIn("returned", self.requests[2])
        tid = ticket["id"]
        replay = self.invoke("ticket-replay", id=tid)
        self.assertEqual([turn["depth"] for turn in replay["turns"]], [0, 1, 0])
        self.assertEqual([msg["content"] for msg in replay["messages"]], ["delivered"])
        review = dict(module="agent/todos", path="reviews/" + _recall.labels.revision(self.ctx, "demo") + ".yaml")
        self.ctx.api.call("store.write", dict(review, value=dict(example=True)))
        self.assertTrue(self.ctx.api.call("store.read", review).get("value"))
        self.invoke("projects-delete", id="demo", purge=True, confirm="demo", owners={tid: ticket["pm"]})
        self.assertFalse(self.ctx.api.call("store.read", review).get("value"))
        self.assertEqual([f for f in self.directory.rglob("*") if f.is_file()
                          and tid.lower() in str(f).lower() and f.suffix != ".lock"], [])

    def test_followup_retries_bind_one_position_under_the_journal_lock(self):
        from concurrent.futures import ThreadPoolExecutor
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="First")
        args = dict(id=ticket["id"], text="More", request_id="abc")
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: self.invoke("ticket-message", **args), range(6)))
        self.assertEqual(self.invoke("ticket-replay", id=ticket["id"])["queued"], 1)
        for altered in (dict(text="Change"), dict(interrupt=True), dict(request_id=" ")):
            count = self.ctx.runtime.dispatch.call_count
            failure = self.ctx.demand_engine.run_callable("ticket-message", dict(args, **altered))
            self.assertFalse(failure["ok"])
            self.assertEqual(self.ctx.runtime.dispatch.call_count, count)
        self.steps = iter(["A", "B", "C"])
        for _ in range(2):
            self.invoke("ticket-message", **args)
            self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.invoke("ticket-message", **dict(args, request_id="def"))
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertEqual(self.requests, ["[User input]\nFirst", "[User input]\nMore", "[User input]\nMore"])

    def test_profile_probe_separates_generation_and_embeddings(self):
        seen = []

        async def probe(ctx, payload):
            seen.append(payload["url"])
            self.assertEqual(payload["method"], "GET")
            if payload["url"].endswith("/api/ps"):
                return dict(ok=False, code="transport_error", error="private upstream detail")
            return dict(ok=True, text=json.dumps(dict(models=[dict(name="fixture")])))
        self.ctx.api.substitute("net.request", probe)
        self.ctx.cfg["llm"]["ollama_reasoning_effort"] = {"fixture": "low"}
        self.assertEqual(self.invoke("ticket-models")["items"][0]["reasoning"], "low")
        for switch, label in ((True, "on"), (False, "off")):
            self.ctx.cfg["llm"]["ollama_reasoning_effort"]["fixture"] = switch
            self.assertEqual(self.invoke("ticket-models")["items"][0]["reasoning"], label)
        self.assertEqual(seen, [])
        row = self.invoke("ticket-models", probe="default")["items"][0]
        self.assertCountEqual([url.split("/")[-1] for url in seen], ["ps", "tags"])
        self.assertEqual(row["generation"]["state"], "unreachable")
        self.assertEqual(row["embedding"]["state"], "installed")
        self.assertNotIn("private upstream detail", str(row))
        self.ctx.cfg["llm"]["base_url"] = "https://remote.example/v1"
        self.assertEqual(self.invoke("ticket-models", probe="default")["items"][0]["generation"]["state"], "not_probed")
        self.assertFalse(any("remote" in url for url in seen))

    def test_followup_starts_with_its_own_input(self):
        self.invoke("projects-create", name="demo")
        args = dict(project="demo", goal="Original", title="Original", request_id="r1")
        ticket = self.invoke("ticket-create", **args)
        tid = ticket["id"]
        self.assertEqual(self.invoke("ticket-create", **args)["id"], tid)
        self.ctx.runtime.dispatch.assert_called_once()
        self.steps = iter([dict(done=dict(input="first")), dict(done=dict(input="second"))])
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertTrue(self.invoke("ticket-freeze", id=tid)["frozen"])
        self.assertFalse(self.invoke("ticket-unfreeze", id=tid)["frozen"])
        self.invoke("ticket-message", id=tid, text="Followup")
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertEqual(self.requests, ["[User input]\nOriginal", "[User input]\nFollowup"])
        replay = self.invoke("ticket-replay", id=tid)
        self.assertEqual([m["content"] for m in replay["messages"] if m["kind"] == "delivery"],
                         ["first", "second"])

    def test_context_list_returns_reusable_sources_and_offsets(self):
        import asyncio
        bind_case(self)
        session = dict(sources={f"input/{i}": _context.archive(self.ctx, str(i)) for i in (1, 2)})
        def call(**args):
            return asyncio.run(_context.operate(self.ctx, args, session))
        first = call(action="list", limit=1)
        second = call(action="list", offset=first["next_offset"], limit=1)
        self.assertIsNone(second["next_offset"])
        self.assertEqual(call(action="read", source=second["items"][0]["source"])["text"], "2")

    def test_attachment_reader_without_vectors_finds_literal_across_utf8_boundary(self):
        self.ctx.cfg["todos"]["embedding_model"] = ""
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Read.", title="Files")
        tid = ticket["id"]
        needle = "A\u00e9B"
        text = "x"*65534 + needle + "x"*974000 + needle
        self.invoke("artifacts-write", layer="ticket", project="demo", ticket=tid, path="book.txt", content=text)
        def lookup(**changes):
            return self.invoke("ticket-file", **dict(dict(id=tid, path="book.txt", keyword=needle, limit=3), **changes))["result"]
        hit = lookup()
        self.assertEqual((hit["offset"], hit["text"], hit["next_match_offset"]), (65534, needle, len(text)-3))
        last = lookup(offset=hit["next_match_offset"])
        self.assertIsNone(last.get("next_match_offset"))
        self.assertEqual(last["text"], needle)
        miss = lookup(keyword="missing")
        self.assertTrue(miss["exists"])
        self.assertFalse(miss["matched"] or miss["has_more"])
        self.steps = iter([dict(here=[dict(name="ticket_read_doc",
                          arguments=dict(action="read", path="book.txt", keyword=needle))]), "Found it"])
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        pair = self.invoke("ticket-replay", id=tid, number=1, pair=True)["detail"]
        self.assertIn("ticket_read_doc", pair["offered"])
        self.assertIn("Ticket Files at request start: 1", pair["input"]["messages"][0]["content"])
        self.assertNotIn("book.txt", str(pair["input"]["messages"]))
        self.assertIn("next_match_offset", self.requests[1])
        self.assertIn("next_offset", self.requests[1])
        self.assertLess(len(self.requests[1]), 8192)

    def test_discover_ticket_paths_and_use_only_returned_values_for_reading(self):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Read the second attachment.", title="Files")
        tid = ticket["id"]
        self.assertEqual(self.invoke("ticket-files", id=tid)["items"], [])
        for path, content in (("a.txt", "first"), ("notes/second file.txt", "sample"), ("other.csv", "skip")):
            self.invoke("artifacts-write", layer="ticket", project="demo", ticket=tid, path=path, content=content)

        def call(name, **args):
            return dict(here=[dict(name=name, arguments=args)])

        def receipt():
            return json.loads(next(line for line in reversed(self.requests[-1].splitlines()) if line.startswith("{")))

        def steps():
            yield call("means", collection="tools", query="ticket_read_doc")
            self.assertIn("action='list'", self.requests[-1])
            self.assertIn("action='read'", self.requests[-1])
            self.assertNotIn("second file.txt", self.requests[-1])
            yield call("ticket_read_doc", action="list", pattern="**/*.txt", limit=1)
            first = receipt()
            self.assertEqual(first["total"], 2)
            self.assertEqual(first["items"][0]["path"], "a.txt")
            self.assertNotIn("sample", self.requests[-1])
            yield call("ticket_read_doc", action="list", pattern="**/*.txt", offset=first["next_offset"])
            listed = receipt()["items"][0]["path"]
            self.assertEqual(listed, "notes/second file.txt")
            yield call("ticket_read_doc", action="read", path=listed, limit=3)
            page = receipt()
            self.assertEqual(page["text"], "sam")
            self.assertEqual(page["path"], listed)
            yield call("ticket_read_doc", action="read", path=page["path"], offset=page["next_offset"])
            self.assertEqual(receipt()["text"], "ple")
            yield call("ticket_read_doc", action="read", path="unlisted.txt")
            self.assertFalse(receipt()["exists"])
            self.assertIn("action=list", self.requests[-1])
            yield "Returned."

        self.steps = steps()
        self.ctx.runtime._run_demand("ticket-run", {"id":ticket["pm"]})
        self.assertEqual(len(self.requests), 7, self.requests[-1][:250])

    def test_failure_returns_to_parent_once_without_suggesting_unavailable_publication(self):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Test", meta=dict(tool_access="read"))
        self.steps = iter([
            dict(todos=[dict(input="Check a turn")]),
            dict(here=[dict(name="session_recall", arguments=dict(turns=[20]))]),
            "Nothing to return.",
            dict(here=[dict(name="session_recall", arguments=dict(turns=[1]))]),
            "Finished."])
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertEqual(len(self.requests), 5)
        self.assertIn("New failed receipts: 2/0/0.", self.systems[2])
        self.assertIn("New failed receipts: 2/0/0.", self.systems[3])
        self.assertNotIn("New failed receipts:", self.systems[4])
        self.assertIn("1 failed of 2", self.systems[4])
        self.assertNotIn("publish", self.offered[3])
        self.assertNotIn("Confirmed publish calls in this branch:", self.systems[3])

    def test_process_status_drives_recovery_guidance_without_judging_text(self):
        self.invoke("projects-create", name="demo")
        t = self.invoke("ticket-create", project="demo", goal="Prepare two deliverables.")
        calls = []

        def sandbox(ctx, args, session=None):
            calls.append(args["sample"])
            if args["sample"] == 1:
                return dict(ok=True, code=1, out="", err="TypeError: slide.addTitle is not a function", seconds=0.1)
            return dict(ok=True, code=0, out="A log example: exit=1", err="", seconds=0.1)

        self.ctx.tools.register(name="sandbox", desc="Run a sample.", module="test", process=True,
                                params=[dict(name="sample", type="integer", required=True)], fn=sandbox)
        self.ctx.cfg["todos"]["embedding_model"] = ""
        self.steps = iter([
            dict(here=[dict(name="means", arguments=dict(collection="tools", query="sandbox"))]),
            dict(here=[dict(name="sandbox", arguments=dict(sample=1))]),
            dict(here=[dict(name="sandbox", arguments=dict(sample=2))]),
            "This is a reply."])
        self.ctx.runtime._run_demand("ticket-run", {"id": t["pm"]})
        self.assertEqual(calls, [1, 2])

        def detail(number):
            return self.invoke("ticket-replay", id=t["id"], number=number, pair=True)["detail"]

        first = detail(1)["input"]
        self.assertIn("Only todo creates a separate context.", first["messages"][0]["content"])
        self.assertNotIn("Call tools directly", first["messages"][0]["content"])
        definitions = self.offered[0]
        self.assertIn("sibling", definitions["todo"]["description"])
        self.assertNotIn("append_full_output", first["messages"][0]["content"])
        failed = detail(2)
        self.assertFalse(next(iter(failed["observations"].values()))["ok"])
        system, task = detail(3)["input"]["messages"]
        self.assertIn("sandbox failed", task["content"])
        self.assertIn("slide.addTitle is not a function", task["content"])
        self.assertIn("New failed receipts:", system["content"])
        self.assertIn("Confirmed publish calls in this branch: 0", system["content"])
        self.assertIn("Branch receipts: 1 failed of 2.", system["content"])
        self.assertNotIn("append_full_output", system["content"])
        last = detail(4)["input"]["messages"]
        self.assertIn("sandbox returned", last[1]["content"])
        self.assertIn("exit=1", last[1]["content"])
        self.assertNotIn("New failed receipts:", last[0]["content"])
        self.assertIn("1 failed of 3", last[0]["content"])

    def test_publish_uses_exact_workspace_source_and_ticket_scoped_copy(self):
        self.invoke("projects-create", name="demo")
        root = self.directory / "workspace"
        root.mkdir()
        self.invoke("projects-set-root", id="demo", root=str(root))
        ticket = self.invoke("ticket-create", project="demo", goal="Share")
        other = self.invoke("ticket-create", project="demo", goal="Other")
        first = root / "example.txt"
        first.write_bytes(b"root")
        nested = root / "notes/example.txt"
        nested.parent.mkdir()
        nested.write_bytes(b"nested")
        self.steps = iter([dict(here=[dict(name="means", arguments=dict(collection="manual", query="publish"))]),
                           dict(here=[dict(name="publish", arguments=dict(path="example.txt")),
                                      dict(name="publish", arguments=dict(path="notes/example.txt"))]), "A reply"])
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertIn("workspace", self.offered[0]["publish"]["description"])
        self.assertIn("workspace", self.requests[1])
        self.assertNotIn(str(root), self.requests[1])
        self.assertEqual(first.read_bytes(), b"root")
        first.write_bytes(b"new")
        nested.unlink()
        for name, expected in (("example.txt", b"root"), ("notes/example.txt", b"nested")):
            data = self.invoke("ticket-download", id=ticket["id"], path=name)
            self.assertEqual(bytes.fromhex(data["hex"]), expected)
        self.assertFalse(self.invoke("ticket-files", id=other["id"])["items"])

    def test_publish_rejects_missing_files_links_traversal_and_other_tickets(self):
        self.invoke("projects-create", name="demo")
        root = self.directory / "workspace"
        root.mkdir()
        self.invoke("projects-set-root", id="demo", root=str(root))
        ticket = self.invoke("ticket-create", project="demo", goal="Share")
        other = root / "tickets" / "other" / "example.txt"
        other.parent.mkdir(parents=True)
        other.write_bytes(b"other")
        (root / "alias").hardlink_to(other)
        (root / "example.txt").write_bytes(b"local")
        invalid = ["alias", "../example.txt", "/example.txt", "tickets/other/example.txt",
                   "C:/example.txt", ".config", "tickets", "missing/example.txt"]
        if os.name != "nt":
            (root / "linked").symlink_to(root)
            invalid.append("linked/example.txt")
        for name in invalid:
            result = self.ctx.api.call("store.ticket_output", dict(project="demo", ticket=ticket["id"], path=name), caller=None)
            self.assertFalse(result.get("ok"), name)
            self.assertNotIn(str(root), result["error"])
        self.steps = iter([dict(here=[dict(name="publish", arguments=dict(path="missing/example.txt"))]), "A reply"])
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertIn("missing/example.txt", self.requests[-1])
        self.assertFalse(self.invoke("ticket-files", id=ticket["id"])["items"])

    def private_workspace(self, ticket):
        info = self.ctx.api.call("projects.workspace", dict(id="demo", ticket=ticket), caller=None)
        folder = Path(info["cwd"])
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def test_default_workspace_is_shared_by_exec_and_publish_only_within_the_ticket(self):
        import sys
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Share")
        other = self.invoke("ticket-create", project="demo", goal="Other")
        script = "from pathlib import Path; Path('item.txt').write_bytes(b'private')"
        self.steps = iter([dict(here=[dict(name="exec", arguments=dict(argv=[sys.executable, "-c", script])),
                                      dict(name="publish", arguments=dict(path="item.txt"))]), "A reply"])
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        data = self.invoke("ticket-download", id=ticket["id"], path="item.txt")
        self.assertEqual(bytes.fromhex(data["hex"]), b"private")
        self.assertFalse((self.private_workspace(other["id"]) / "item.txt").exists())

    def test_ticket_file_names_are_literal_relative_paths(self):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Test", request_id="literal")
        tid = ticket["id"]
        folder = self.private_workspace(tid)
        names = ["note.txt", " note.txt", f"archive/tickets/{tid}/note.txt", f"projects/demo/tickets/{tid}/note.txt"]
        for name in names:
            target = folder / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(name.encode())
        self.steps = iter([dict(todos=[dict(input="save")]), dict(here=[
            dict(name="publish", arguments=dict(path=name)) for name in names]),
            dict(done=dict(input="saved")), dict(done=dict(input="delivered"))])
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        for number in (3, 4):
            pair = self.invoke("ticket-replay", id=tid, number=number, pair=True)["detail"]
            self.assertIn(f"Confirmed publish calls in this branch: {len(names)}", pair["input"]["messages"][0]["content"])
        self.assertCountEqual([r["path"] for r in self.invoke("ticket-files", id=tid)["items"]], names)
        delivery = self.invoke("ticket-replay", id=tid)["messages"][-1]
        self.assertEqual(delivery["published_count"], len(names))
        for name in names:
            self.assertEqual(self.invoke("ticket-file", id=tid, path=name)["result"]["text"], name)
            self.assertEqual(bytes.fromhex(self.invoke("ticket-download", id=tid, path=name)["hex"]), name.encode())

    def test_page_never_exceeds_byte_allowance(self):
        from ai_new.modules.agent_common.store.private import _archive_read
        source = self.directory / "bound.txt"
        source.write_bytes(b"A" + bytes.fromhex("f09f8c9f"))
        self.assertEqual(_archive_read.read_page(source, 0, 2, 3)["text"], "A")
        with self.assertRaisesRegex(ValueError, "needs 4 bytes"):
            _archive_read.read_page(source, 1, 1, 1)
        self.assertEqual(_archive_read.read_page(source, 1, 1, 4)["text"], "\U0001f31f")

    def test_file_pages_preserve_unicode_boundaries_and_binary_content(self):
        import base64
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Test", title="Test", request_id="pages")
        folder = self.private_workspace(ticket["id"])
        text = "a" * 262143 + "\u20acEND"
        raw = b"\xff" * 300000
        (folder / "unicode.txt").write_bytes(text.encode())
        (folder / "data.bin").write_bytes(raw)
        self.steps = iter([dict(todos=[dict(input="save")]), dict(here=[
            dict(name="publish", arguments=dict(path=name)) for name in ("unicode.txt", "data.bin")]),
            dict(done=dict(input="saved")), dict(done=dict(input="delivered"))])
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        for name, encoding, expected in (("unicode.txt", "utf8", text), ("data.bin", "binary", base64.b64encode(raw).decode())):
            first = self.invoke("ticket-file", id=ticket["id"], path=name)["result"]
            for n in (0, -1):
                rejected = self.ctx.demand_engine.run_callable("ticket-file", dict(id=ticket["id"], path=name, limit=n))
                self.assertFalse(rejected["ok"])
            page = self.invoke("ticket-file", id=ticket["id"], path=name, offset=65537, limit=19)["result"]
            self.assertEqual(page["text"], expected[65537:65556])
            self.assertEqual(first["encoding"], encoding)
            self.assertTrue(first["has_more"])
            last = self.invoke("ticket-file", id=ticket["id"], path=name, offset=first["next_offset"])["result"]
            self.assertFalse(last["has_more"])
            self.assertEqual(len(first["text"] + last["text"]), len(expected))
            self.assertEqual(first["text"] + last["text"], expected)

    def test_two_child_deliveries_survive_replay_and_return_to_caller(self):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Send two sections", title="Sections")
        self.steps = iter([
            dict(todos=[dict(input="First", tools=[]), dict(input="Second", tools=[])]),
            dict(done=dict(input="## Section", deliver=True)),
            dict(done=dict(input="## Section", deliver=True)),
            dict(done=dict(input="Complete"))])
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        replay = self.invoke("ticket-replay", id=ticket["id"])
        self.assertEqual([m["content"] for m in replay["messages"]], ["## Section", "## Section", "Complete"])
        self.assertEqual([m["practice"] for m in replay["messages"]], [2, 3, 4])
        self.assertEqual(self.requests[-1].count("## Section"), 2)
        self.assertNotIn("## Section", self.requests[2])

    def test_selected_tool_returns_the_written_deliverable(self):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Test", title="Test", request_id="r1")
        folder = self.private_workspace(ticket["id"])
        (Path(folder) / "result.txt").write_bytes(b"partial")
        self.steps = iter([dict(todos=[dict(input="save")]), dict(here=[
            dict(name="publish", arguments=dict(path="result.txt"))]),
            dict(done=dict(input="saved")), dict(done=dict(input="delivered"))])
        response = self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertEqual(len(self.requests), 4, str(response)[:500])
        summary = load(MODULES / "agent/todos/data/prompts.yaml")["publication"]["returns"]["summary"]
        self.assertNotIn(summary, self.requests[0])
        self.assertIn("[Parent assignment]", self.requests[1])
        self.assertNotIn("[Tool result", self.requests[1])
        self.assertIn("[Tool result", self.requests[2])
        for received in self.requests[2:]:
            self.assertEqual(received.count(summary), 1)
            self.assertIn("result.txt", received)
        self.assertIn("saved", self.requests[3])
        saved = self.invoke("ticket-file", id=ticket["id"], path="result.txt")
        self.assertEqual(saved["result"]["text"], "partial")
        page = self.invoke("ticket-file", id=ticket["id"], path="result.txt", offset=1, limit=3)
        self.assertEqual(page["result"]["text"], "art")
        self.assertEqual(page["result"]["next_offset"], 4)
        self.assertEqual(self.invoke("ticket-files", id=ticket["id"])["items"][0]["path"], "result.txt")
        download = self.invoke("ticket-download", id=ticket["id"], path="result.txt")
        self.assertEqual(bytes.fromhex(download["hex"]), b"partial")
        self.invoke("ticket-close", id=ticket["id"], verdict="accepted")
        self.assertEqual(self.invoke("ticket-get", id=ticket["id"])["status"], "closed")
        self.assertEqual(len(self.invoke("ticket-replay", id=ticket["id"])["turns"]), 4)

    def test_failed_persistence_prevents_dispatch(self):
        self.invoke("projects-create", name="demo")
        self.ctx.api.substitute("store.write", lambda ctx, p: dict(ok=False, code="disk_error"))
        response = self.ctx.demand_engine.run_callable("ticket-create",
                    dict(project="demo", goal="Test", title="Test", request_id="r1"))
        self.assertFalse(response["ok"])
        self.ctx.runtime.dispatch.assert_not_called()
        self.assertFalse(self.requests)

    def test_registered_routes_have_exactly_one_contract(self):
        import yaml

        declared = []
        for path in self.directory.glob("agent*/*/api.yaml"):
            declared.extend(yaml.safe_load(path.read_text(encoding="utf8"))["routes"])
        self.assertCountEqual(declared, self.ctx.api._routes.keys())

    def test_console_denies_internal_requests(self):
        handler = object.__new__(self.ctx.http.RequestHandlerClass)
        for path, name in (("/api/rpc/store/read", "ticket-get"),
                           ("/api/rpc/demand_engine/run", "ticket-run"),
                           ("/api/rpc/demand_engine/run", "todo-operation")):
            body = json.dumps(dict(id=name)).encode()
            handler.headers = {"Content-Length": str(len(body))}
            handler.rfile = io.BytesIO(body)
            with self.assertRaises(self.ctx.ApiError) as failure:
                handler._api("POST", path, None)
            self.assertEqual(failure.exception.code, "no_route")
        self.ctx.runtime.dispatch.assert_not_called()
