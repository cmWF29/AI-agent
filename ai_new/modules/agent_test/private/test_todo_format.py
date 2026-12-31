"""Check the wire contract without executing model output."""
import json
import re
from string import Template
from ai_new.modules.agent_test.private._prompt_fixture import fixture_store, read_archive, native_reply, assigned, assignment, MODULES, load
from ai_new.modules.agent_test.private._prompt_fixture import prompt, prompt_pattern, builtin, memory_result, note_indices, user_input
from ai_new.modules.agent_test.private._prompt_fixture import bind_case, SessionRecord, guide as render_guide
from ai_new.modules.agent_test.private._prompt_fixture import selector_choices, selector_numbers, selector_source, selector_text
from ai_new.modules.agent.todos.private import _completion, _contract
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from ai_new.modules.agent.todos.private import _context, _execute, _format, _frames, _graph, _recall
from ai_new.modules.agent.todos.private import _schema, _tool_search


class TodoFormatTest(unittest.TestCase):
    def setUp(self):
        bind_case(self)
        from _prompt_fixture import MODULES, load
        definition = load(MODULES / "agent/todos/data/builtins.yaml")["context"]
        self.response = _schema.signatures([*_recall.controls(), dict(name="context", **definition)])

    def parse(self, *items, turn=None):
        return _format.parse_native([dict(function=i) for i in items], self.response, turn if turn is not None else {})

    def test_private_checkpoint_covers_all_module_message_catalogs(self):
        sources = load(MODULES / "agent/todos/data/execution.yaml")["checkpoint_sources"]
        copied = {name for name, paths in sources.items() if "messages.yaml" in paths}
        catalogs = {path.parent.parent.relative_to(MODULES).as_posix()
                    for path in MODULES.rglob("data/messages.yaml")}
        self.assertTrue(catalogs)
        self.assertEqual(copied, catalogs)

    def schedule(self, plan):
        return _frames.schedule(_format.parse_native(native_reply(plan)["tool_calls"], self.response, {}))

    def submit(self, rec, number, content):
        def runtime(name, data, caller=None):
            if name == "clock.now":
                return dict(ts=0)
            self.assertEqual(name, "projects.workspace")
            self.assertEqual(data, dict(id="demo", ticket="ticket", snapshot=True))
            return dict(snapshot=dict(scope="ticket", state="empty", files=[]))

        rec.update(ticket="ticket", project="demo")
        ctx = SimpleNamespace(api=SimpleNamespace(call=runtime))
        frame = rec["stack"][-1]
        if frame["state"] == "slots":
            _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=number)
        turn = rec["in_flight"] = dict(practice_id=number)
        result = native_reply(content)
        _execute.interpret(ctx, rec, turn, result, dict(tools=self.response))
        return turn

    def test_corrective_response_uses_native_calls_in_order_even_with_prose(self):
        def decide(calls, text=""):
            answer = dict(content=text, finish="stop", tool_calls=[dict(function=c) for c in calls])
            return _format.decision(answer, dict(tools=self.response), {})
        first = dict(name="memory", arguments=dict(action="search", query="a"))
        second = dict(name="memory", arguments=dict(action="search", query="b"))
        self.assertEqual(decide([first, second], "Accompanying prose."), ([first, second], None))
        with self.assertRaises(_graph.Gap):
            decide([first, dict(name="unavailable", arguments={})])

    def test_native_call_decoding_is_not_a_repair(self):
        from ai_new.modules.agent.todos.private import _compare
        call = dict(name="memory", arguments=dict(action="search", query="a"))
        request = dict(tools=self.response)
        todo = dict(name="todo", arguments=assignment("Compare the two records"))
        serialized = dict(todo, arguments=json.dumps(todo["arguments"]))
        for plan, expected in [(dict(here=[call]), ([call], None)), ("plain", ([], "plain")),
                               (dict(here=[todo]), ([todo], None)), (dict(here=[serialized]), ([todo], None))]:
            result = native_reply(plan)
            turn = {}
            self.assertEqual(_format.decision(result, request, turn), expected)
            self.assertNotIn("format_repairs", turn)
            preview = _compare._preview(result, request)
            self.assertEqual(preview["verdict"], "Proposed" if expected[0] else "Reply")
            self.assertEqual(preview["repairs"], [])
        for payload, marker in ((repr(todo["arguments"]), "single-quoted"),
                                (serialized["arguments"].replace('"goal"', '"Goal"'), "Goal -> goal")):
            result = native_reply(dict(here=[dict(todo, arguments=payload)]))
            turn = {}
            self.assertEqual(_format.decision(result, request, turn), ([todo], None))
            change, = turn["format_repairs"]
            self.assertIn(marker, change)
            self.assertEqual(_compare._preview(result, request)["repairs"], [change])
            self.assertEqual(result["tool_calls"][0]["function"]["arguments"], payload)

    def test_fitted_native_menu_is_enforced_without_rebuilding_after_the_response(self):
        from ai_new.modules.agent.todos.private import _compare
        call = dict(name="memory", arguments=dict(action="search", query="request"))
        request = dict(tools=[t for t in self.response if t["function"]["name"] == "memory"])
        refused = native_reply(dict(here=[call, dict(name="todo", arguments=assignment("Child"))]))
        accepted = native_reply(dict(here=[call]))
        with patch.object(_schema, "signatures", side_effect=AssertionError("Menu rebuilt after inference")):
            with self.assertRaises(_graph.Gap):
                _format.decision(refused, request, {})
            self.assertEqual(_compare._preview(refused, request)["verdict"], "Rejected")
            self.assertEqual(_format.decision(accepted, request, {}), ([call], None))
            self.assertEqual(_compare._preview(accepted, request)["verdict"], "Proposed")
            self.assertEqual(_compare._preview(native_reply("I have completed it."), request,
                                               pending_operations=["publish"])["verdict"], "Rejected")

    def test_archival_and_execution_errors_preserve_code_only_failures(self):
        for values, expected in ((dict(error="read failed", code="E_IO"), "read failed"),
                                 (dict(code="E_IO"), "E_IO"), ({}, "store.read")):
            ctx = SimpleNamespace(api=SimpleNamespace(call=lambda *args, **kw: dict(ok=False, **values)))
            with self.assertRaises(_graph.Gap) as read:
                _execute.read(ctx, "agent/logs", "missing")
            with self.assertRaises(_graph.Gap) as archive:
                _context.call(ctx, "store.read", module="agent/logs", path="missing")
            self.assertEqual(str(read.exception), expected)
            self.assertEqual(str(archive.exception), expected)

    def test_rejected_native_preview_preserves_call_positions_and_repairs(self):
        from ai_new.modules.agent.todos.private import _compare
        request = dict(tools=self.response)
        calls = [dict(name="Todo", arguments=assignment("Read")), dict(name="memory", arguments=dict(action="search", query=42))]
        result = native_reply(dict(here=calls))
        turn = {}
        with self.assertRaisesRegex(_graph.Gap, r"call\[2\].memory.arguments.query") as error:
            _format.decision(result, request, turn)
        preview = _compare._preview(result, request)
        self.assertEqual(preview["verdict"], "Rejected")
        self.assertEqual(preview["diagnostic"], str(error.exception))
        self.assertEqual(len(turn["format_repairs"]), 1)
        self.assertIn("Todo", turn["format_repairs"][0])
        self.assertEqual(preview["repairs"], turn["format_repairs"])

    def test_legacy_decision_schema_is_rejected_before_replay(self):
        from hive_policy import provider_tools
        from ai_new.modules.agent.todos.private import _compare
        legacy = dict(type="object", properties=dict(reply=dict(type="string")))
        body = dict(model="fixture", format=legacy, options={}, messages=[dict(role="user", content="Test")])
        payload = dict(wire=[dict(request=json.dumps(body))], exchange=0, edits=[],
                       recorded=dict(messages=body["messages"], response_format=dict(
                           type="json_schema", json_schema=dict(name="decision", schema=legacy))))
        with self.assertRaisesRegex(ValueError, "Rebuild"):
            _compare._request(SimpleNamespace(codec=json), payload)
        rebuilt = _compare._request(SimpleNamespace(codec=json), payload, rebuild=True)
        self.assertEqual(rebuilt, dict(llm_profile="pc", model="fixture"))
        recorded = dict(messages=body["messages"], tools=self.response)
        archived = dict(recorded, model="fixture", options={}, tools=provider_tools(self.response, json))
        names = [tool["function"]["name"] for tool in self.response]
        payload = dict(wire=[dict(request=json.dumps(archived))], exchange=0, edits=[],
                       recorded=recorded, operation_names=names[1:])
        with self.assertRaisesRegex(ValueError, "retired control.*Rebuild"):
            _compare._request(SimpleNamespace(codec=json), payload)
        self.assertEqual(_compare._request(SimpleNamespace(codec=json), payload, rebuild=True), rebuilt)
        self.assertEqual(_compare._request(SimpleNamespace(codec=json), dict(payload, operation_names=names))["tools"],
                         self.response)
        old = next(t for t in self.response if t["function"]["name"] == "todo")
        old["function"]["parameters"]["properties"]["reassign"] = dict(type="boolean")
        payload["operation_names"] = names
        payload["wire"][0]["request"] = json.dumps(dict(archived, tools=provider_tools(self.response, json)))
        with self.assertRaisesRegex(ValueError, re.escape(prompt("schema_errors.retired_handoff"))):
            _compare._request(SimpleNamespace(codec=json), payload)
        self.assertEqual(_compare._request(SimpleNamespace(codec=json), payload, rebuild=True), rebuilt)

    def test_recorded_nested_parameters_require_a_rebuild(self):
        from hive_policy import provider_tools
        from ai_new.modules.agent.todos.private import _compare
        messages = [dict(role="user", content="Recorded")]
        fields = dict(type="object", properties=dict(goal=dict(type="string")), required=["goal"])
        control = dict(type="function", function=dict(name="todo"))
        recorded = dict(messages=messages, tools=[control, *self.response])
        body = dict(recorded, model="fixture", options={})
        payload = dict(wire=[dict(request=json.dumps(body))], exchange=0, edits=[], recorded=recorded)
        for name, properties in (("todo", dict(input=fields)),
                                 ("checklist", dict(input=fields, action=dict(type="string")))):
            with self.subTest(name=name):
                control["function"].update(name=name, parameters=dict(type="object", properties=properties,
                                                                      required=list(properties),
                                                                      additionalProperties=False))
                payload["wire"][0]["request"] = json.dumps(dict(body, tools=provider_tools(recorded["tools"], json)))
                with self.assertRaisesRegex(ValueError, "Rebuild"):
                    _compare._request(SimpleNamespace(codec=json), payload)
                self.assertEqual(_compare._request(SimpleNamespace(codec=json), payload, rebuild=True),
                                 dict(llm_profile="pc", model="fixture"))

    def test_single_quoted_array_is_repaired_before_native_validation(self):
        tools = _schema.signatures([dict(name="exec", params=[
            dict(name="argv", type="array", items=dict(type="string"), required=True)])])
        value = r"""['sh', '-c', 'cat << \'EOF\'\n"quoted"\nEOF', "don't", 'C:\\data\\test']"""
        expected = ["sh", "-c", "cat << 'EOF'\n\"quoted\"\nEOF", "don't", r"C:\data\test"]
        op = dict(name="exec", arguments=dict(argv=value))
        native = dict(finish="stop", tool_calls=[dict(function=op, id="original")], content="")
        for result in (native, dict(native, tool_calls=[dict(function=dict(op, arguments=json.dumps(op["arguments"])))])):
            turn = {}
            operations, reply = _format.decision(result, dict(tools=tools), turn)
            self.assertIsNone(reply)
            self.assertEqual(operations, [dict(name="exec", arguments=dict(argv=expected))])
            self.assertIn("single-quoted", str(turn["format_repairs"]))
            self.assertEqual(op["arguments"]["argv"], value)
        self.assertEqual(self.parse(dict(name="memory", arguments=dict(action="search", query=value)))[0]["arguments"]["query"], value)

    def test_one_literal_label_survives_native_and_corrected_batches_without_splitting(self):
        from _prompt_fixture import MODULES, load
        builtins = load(MODULES / "agent/todos/data/builtins.yaml")
        tools = _schema.signatures([dict(name="checklist", **builtins["checklist"])])
        args = dict(action="save", path="one / label", step="Inspect", overview="Review", focus=["Evidence"])
        op = dict(name="checklist", arguments=args)
        native = dict(finish="stop", content="", tool_calls=[dict(function=op)])
        for result in (native, dict(native, tool_calls=[dict(function=dict(op, arguments=json.dumps(args)))])):
            turn = {}
            items, reply = _format.decision(result, dict(tools=tools), turn)
            self.assertIsNone(reply)
            self.assertEqual(items, [dict(name="checklist", arguments=dict(args, path=["one / label"]))])
            self.assertEqual(args["path"], "one / label")
            self.assertIn("literal label", str(turn["format_repairs"]))
        for path in ("[broken", "", "   ", False, 1, ["valid", 1]):
            bad = dict(op, arguments=dict(args, path=path))
            with self.assertRaises(_graph.Gap):
                _format.parse_native([dict(function=op), dict(function=bad)], tools, {})
        other = _schema.signatures([dict(name="exec", params=[
            dict(name="argv", type="array", items=dict(type="string"), required=True)])])
        with self.assertRaisesRegex(_graph.Gap, "array of string"):
            _format.parse_native([dict(function=dict(name="exec", arguments=dict(argv="a b")))], other, {})

    def test_source_and_checklist_references_preserve_omission_and_reject_blanks(self):
        import fastjsonschema
        definitions = load(MODULES / "agent/todos/data/builtins.yaml")
        context = dict(name="context", **definitions["context"])
        checklist = dict(name="checklist", **definitions["checklist"])
        tools = [context, _schema.checklist_choices(checklist, [dict(index=4)], addresses={"known": "observed"})]
        native = _schema.native_signatures(tools)
        parameters = {tool["function"]["name"]: tool["function"]["parameters"] for tool in native}
        validate = {name: fastjsonschema.compile(spec) for name, spec in parameters.items()}
        for name, field in (("context", "source"), ("checklist", "checklist_id")):
            self.assertTrue(parameters[name]["properties"][field]["description"].strip())

        def check(name, args, invalid=None):
            call = dict(name=name, arguments=args)
            if invalid is None:
                self.assertEqual(validate[name](args), args)
            else:
                with self.assertRaises(fastjsonschema.JsonSchemaException):
                    validate[name](args)
            for supplied in (args, json.dumps(args)):
                output = native_reply(dict(here=[dict(call, arguments=supplied)]))
                if invalid is None:
                    self.assertEqual(_format.decision(output, dict(tools=native), {}), ([call], None))
                    continue
                with self.assertRaises(_graph.Gap) as error:
                    _format.decision(output, dict(tools=native), {})
                self.assertIn(f"call[1].{name}.arguments.{invalid}", str(error.exception))
                if invalid == "source":
                    self.assertIn('context(action="list")', str(error.exception))

        for action in ("status", "list"):
            check("context", dict(action=action))
        for args in (dict(action="read", source="input/1"), dict(action="match", source="search/1", rank=1)):
            check("context", args)
            for blank in ("", " \t\n"):
                check("context", dict(args, source=blank), "source")
        run = dict(action="run", **assignment("Check"))
        check("checklist", dict(run, index=4))
        check("checklist", dict(action="open", path=["Group"]))
        check("checklist", dict(action="save", path=["Group"], overview="Review", step="Inspect", focus=["Evidence"]))
        for args in (dict(action="open", checklist_id="known"), dict(run, checklist_id="known")):
            check("checklist", args)
            for blank in ("", " \t\n"):
                check("checklist", dict(args, checklist_id=blank), "checklist_id")
        for blank in ("", " \t\n"):
            check("checklist", dict(action="read", checklist_id="known", revision=blank, step_index=0), "revision")

    def test_flat_run_assignment_requires_an_explicit_checklist(self):
        import fastjsonschema
        from _prompt_fixture import MODULES, load
        spec = dict(name="checklist", **load(MODULES / "agent/todos/data/builtins.yaml")["checklist"])
        addresses = {"version": "current"}
        tools = _schema.signatures([_schema.checklist_choices(spec, [dict(index=2), dict(index=3)], addresses=addresses)])
        values = assignment("Compare versions")

        def run(**options):
            fn = dict(name="checklist", arguments=dict(action="run", **values, **options))
            return _format.parse_native([dict(function=fn)], tools, {})[0]["arguments"]

        for selector in (dict(index=2), dict(checklist_id="version")):
            self.assertEqual(run(**selector), dict(action="run", **values, **selector))
        with self.assertRaisesRegex(_graph.Gap, r"index=2, index=3.*checklist_id.*top-level arguments"):
            run()
        for nested in (values, dict(values, goal="Different"), json.dumps(values)):
            with self.assertRaisesRegex(_graph.Gap, r"checklist.arguments.input.*top-level arguments"):
                run(index=2, input=nested)
        with self.assertRaises(_graph.Gap):
            run(index=2, checklist_id="version")

        for command in (_schema.signatures, _schema.native_signatures):
            forms = command([_schema.checklist_choices(spec, [dict(index=2)], addresses=addresses)])
            validate = fastjsonschema.compile(forms[0]["function"]["parameters"], use_default=False)
            for selector in (dict(index=2), dict(checklist_id="version")):
                base = dict(action="run", **selector)
                current = dict(base, assignment="current")
                for args in (dict(base, **values), dict(action="open", **selector)):
                    self.assertEqual(validate(args), args)
                    call = dict(name="checklist", arguments=args)
                    self.assertEqual(_format.parse_native([dict(function=call)], forms, {}), [call])
                for invalid in (base, current, dict(current, action="open"), dict(current, assignment=True),
                                dict(base, **values, revision="current"), dict(action="open", checklist_id="unseen"),
                                dict(action="run", checklist_id="unseen", **values),
                                dict(current, assignment="other"), dict(current, **values),
                                dict(current, receive=[1]), dict(current, input=values),
                                *(dict(current, **{k: v}) for k, v in values.items()),
                                *({**base, **{k: v for k, v in values.items() if k != missing}} for missing in values)):
                    with self.subTest(encoder=command.__name__, invalid=invalid):
                        with self.assertRaises(fastjsonschema.JsonSchemaException):
                            validate(invalid)
                        with self.assertRaises(_graph.Gap):
                            _format.parse_native([dict(function=dict(name="checklist", arguments=invalid))], forms, {})

            legacy = forms[0]["function"]["parameters"]["properties"]
            self.assertNotIn("assignment", legacy)
            legacy["assignment"] = dict(type="string", enum=["current"])
            with self.assertRaisesRegex(ValueError, re.escape(prompt("schema_errors.retired_assignment"))):
                _schema.check_parameters(forms)

    def test_nested_handoffs_reject_the_entire_batch_even_when_fields_agree(self):
        value = assignment("Inspect")
        earlier = dict(name="memory", arguments=dict(action="search", query="Find the report"))
        for nested in (value, dict(value, constraints="Different"), json.dumps(value)):
            for args in (dict(input=nested), dict(input=nested, **value)):
                for raw in (args, json.dumps(args)):
                    turn = {}
                    call = dict(name="todo", arguments=raw)
                    with self.assertRaisesRegex(_graph.Gap, r"call\[2\].todo.arguments.input.*top-level arguments"):
                        _format.decision(native_reply(dict(here=[earlier, call])), dict(tools=self.response), turn)
                    self.assertTrue(turn["format_error"])
                    self.assertNotIn("format_repairs", turn)

    def test_invalid_native_corrections_preserve_format_diagnostic(self):
        bad = dict(name="memory", arguments=dict(action="search", query=42))
        for response in (dict(content=json.dumps(dict(calls=[bad]))),
                         dict(content="", tool_calls=[dict(function=bad)]),
                         dict(content=""), dict(content="reply", tool_calls=[dict(function=bad)])):
            turn = dict(practice_id=2, messages=[response])
            with self.assertRaises(_graph.Gap) as error:
                _format.decision(dict(response, finish="stop"), dict(tools=self.response), turn)
            self.assertTrue(_execute.rejection(turn, str(error.exception))["format_error"])

    def test_reply_preserves_literal_text_including_json(self):
        from ai_new.modules.agent.todos.private import _compare
        args = assignment("Inspect")
        named = json.dumps(dict(todo=[args]))
        data = [args, [args], dict(other=[args]), dict(todo=[]), dict(todo=[{}]), dict(todo=["first", "second"]),
                {"To-Do": [args]}, dict(todo=[args, "second"]), dict(todo=[dict(title="Inspect")]),
                dict(todo=[args, dict(args, title="Inspect")]), dict(report=dict(todo=[args])),
                dict(memory=[dict(action="conversation", turns=[1], start=1)]), dict(todo=[dict(goal="buy milk")])]
        for text in ("A-9", "  heading\r\n  body\t  ", "Finished.", "Do not run anything.",
                     "Example: " + named, "~~~json\n" + named + "\n~~~", *map(json.dumps, data)):
            result = dict(ok=True, content=text, finish="stop", tool_calls=[])
            request = dict(tools=self.response)
            turn = {}
            self.assertEqual(_format.decision(result, request, turn), ([], text))
            self.assertEqual(result["content"], text)
            self.assertNotIn("format_repairs", turn)
            literal = json.dumps(dict(reply=text))
            self.assertEqual(_format.decision(native_reply(literal), request, {}), ([], literal))
            preview = _compare._preview(result, request)
            self.assertEqual((preview["verdict"], preview["text"]), ("Reply", text))

    def test_native_rejects_bare_operations_and_incomplete_decisions(self):
        bad_text = ("", "  ", '{"calls":[]}', '{"calls":[],"reply":"ok"}', "todo(input='x')",
                    "<tool_call>broken</tool_call>", "[tool_call]broken[/tool_call]")
        answers = [dict(finish="stop", content=text) for text in bad_text]
        answers += [dict(finish=reason, content="partial") for reason in ("length", "intercepted", "tool_calls")]
        answers += [dict(finish="stop", content="not successful", ok=False)]
        for answer in answers:
            turn = {}
            with self.assertRaises(_graph.Gap, msg=repr(answer)):
                _format.decision(answer, dict(tools=self.response), turn)
            self.assertNotIn("format_repairs", turn)

    def test_quoted_containers_do_not_evaluate_or_guess(self):
        tools = _schema.signatures([dict(name="example", params=[
            dict(name="items", type="array", required=True, items=dict(type="string"))])])
        for bad in ("['a' 'b']", "['a',", "['a', f'x']", "['a', 3]", "['a'] + ['b']",
                    r"['unterminated\']", "['a', open('file')]", "['a',]", "['abc'] # suffix"):
            result = dict(finish="stop", content="", tool_calls=[
                dict(function=dict(name="example", arguments=dict(items=["valid"]))),
                dict(function=dict(name="example", arguments=dict(items=bad)))])
            with self.assertRaises(_graph.Gap, msg=bad):
                _format.decision(result, dict(tools=tools), {})
        for args in ("{'query':'a', 'query':'b'}", "{'Query':'a','query':'b'}", "{'query': 'x' * 3}"):
            with self.assertRaises(_graph.Gap):
                self.parse(dict(name="memory", arguments=args))

    def test_empty_and_tool_shaped_text_request_a_decision_without_running_it(self):
        square = '[tool_call]\n{"name":"exec","arguments":{}}\n[/tool_call]'
        envelopes = []
        for bar in ("|", "\uff5c"):
            token = bar * 2 + "DSML" + bar * 2
            envelopes.extend((f"<{token} calls>\n</{token} calls>", f"<{token} invoke name=\"sample\">"))
        for text in (*envelopes, "", "  ", "todo(input={'goal': 'demo'})", '<tool_call>{"action":"save"}</tool_call>',
                     json.dumps(dict(todo=[assignment("First"), assignment("Second")])),
                     json.dumps([dict(memory=[dict(action="search", query="Read")])]),
                     json.dumps(dict(memory=[dict(action="conversation")])),
                     '<tool_call>{"name":"exec"', '[tool_call]{"name":"exec"', "[tool_call]...",
                     square, 'done({"input":{"message":"text"}})', 'todo({"input":"x"})',
                     '{"here":[{"name":"exec","arguments":{}}]}', '{"todo":{"goal":"read","input":{}}}',
                     '{"function":{"name":"todo","arguments":{}}}', '{"name":"exec","arguments":{}}'):
            frame = _frames.create(dict(input="practice", tools=[]))
            rec = dict(stack=[frame], meta=dict(successful=[]), messages=[])
            turn = self.submit(rec, 1, text)
            self.assertEqual(turn["operation"], "rejected")
            self.assertEqual(turn["status"], "rejected")
            self.assertEqual(turn["tool_calls"], [])
            self.assertTrue(frame["diagnostic"]["format_error"])
            self.assertEqual(frame["diagnostic"]["submitted"], text)
            self.assertEqual((frame["tools"], rec["messages"]), ([], []))
            if text.strip():
                done = dict(name="done", arguments=dict(input=text))
                self.assertEqual(_format.decision(native_reply(dict(here=[done])), dict(tools=self.response), {}),
                                 ([done], None))
        for text in ("Example: todo(input={})", "todo(input={}) is an example", "~~~\ntodo(input={})\n~~~",
                     "Example: " + square, 'Example: <tool_call>{"name":"exec"', "Example: [tool_call]..."):
            self.assertIsNone(_format.envelope_error(text, self.response))

    def test_invalid_unicode_in_corrected_calls_cannot_poison_the_journal(self):
        body = dict(name="memory", arguments=r'{"action":"search","query":"\ud8c4"}')
        turn = {}
        with self.assertRaisesRegex(_graph.Gap, "query contains an unpaired"):
            _format.decision(native_reply(dict(here=[body])), dict(tools=self.response), turn)
        self.assertTrue(turn["format_error"])
        self.assertNotIn("tool_calls", turn)
        valid = dict(name="memory", arguments=r'{"action":"search","query":"\ud83d\ude00"}')
        self.assertEqual(self.parse(valid)[0]["arguments"]["query"], "\U0001f600")
        frame = _frames.create(dict(input="practice", tools=[]))
        rec = dict(stack=[frame], meta=dict(successful=[]), messages=[])
        turn = self.submit(rec, 1, "\ud8c4")
        self.assertEqual(turn["operation"], "rejected")
        json.dumps(turn, ensure_ascii=False).encode("utf-8")

    def test_closing_cannot_discard_later_operations(self):
        close = dict(name="ticket_close", arguments=dict(verdict="accepted"))
        read = dict(name="memory", arguments=dict(action="search", query="prior decision"))
        with self.assertRaisesRegex(_graph.Gap, "only as the last call"):
            _frames.schedule([close, read])
        self.assertEqual(_frames.schedule([read, close])[2], [[read, close]])

    def test_assignment_search_preserves_values_and_archive(self):
        item, = _format.handoffs([assignment("Read file")])
        text = item["input"]
        raw = dict(kind="input", length=len(text), prefix=0, number=8, authored=item["authored"])
        query = "\n".join(assignment("Read file").values())
        projected = _recall.content
        self.assertEqual(list(projected.current_assignment({}, text, raw)), list(assignment("Read file").values()))
        plain = dict(kind="input", prefix=0, length=len(text))
        self.assertEqual(list(projected.current_assignment({}, text, plain)), [text])
        turn = dict(input_map=dict(parts=[raw]), status="done")
        records = projected.digests(turn, {"input": {"messages.1.user": text}, "output": {}}, 1000)
        self.assertEqual(records["input"], "Input: " + " ".join(query.split()))
        self.assertEqual(records["source"], dict(origin="todo_assignment"))
        calls = [dict(name="todo", arguments=assignment("Read file")),
                 dict(name="memory", arguments=dict(action="search", query="dir"))]
        response = native_reply(dict(here=calls))
        turn.update(tool_calls=response["tool_calls"], messages=[dict(response, role="assistant")])
        self.assertEqual(_format.decision(response, dict(tools=self.response), turn), (calls, None))
        records = projected.digests(turn, {"input": {"messages.1.user": text}, "output": {}}, 1000)
        self.assertEqual(records["decision"], "Decision: todo / memory")
        self.assertNotIn("query=dir", records["retrieval"]["output"])
        self.assertTrue(records["calls_only"])

    def test_handoff_is_required_before_any_operation(self):
        valid = assignment("Verify")
        transfer = dict(name="todo", arguments=dict(valid, handoff=True))
        self.assertEqual(self.parse(transfer), [transfer])
        self.assertTrue(_format.handoffs([transfer["arguments"]])[0]["handoff"])
        for params in [dict(valid, handoff=flag) for flag in (False, None, 1, "true")] + [
                dict(valid, handoff=True, receive=refs) for refs in ([], None, [1])]:
            with self.subTest(params=params), self.assertRaisesRegex(_graph.Gap, prompt_pattern("validate.handoff_exclusive")):
                self.parse(dict(name="todo", arguments=params))
        other = dict(name="todo", arguments=valid)
        for batch in ((other, transfer), (transfer, other)):
            with self.assertRaisesRegex(_graph.Gap, prompt_pattern("validate.handoff_exclusive")):
                self.parse(*batch)
        for field in valid:
            for invalid in [None, "  ", 0, [], {}]:
                with self.assertRaises(_graph.Gap):
                    self.schedule(dict(todos=[dict(valid, **{field: invalid})]))
            with self.assertRaises(_graph.Gap):
                self.schedule(dict(todos=[{k:v for k,v in valid.items() if k != field}]))
            with self.assertRaises(_graph.Gap):
                self.parse(dict(name="todo", arguments={k: v for k, v in transfer["arguments"].items() if k != field}))
        for args in (dict(input="bare"), dict(valid, extra="unknown"), dict(valid, tools=[]), {}):
            with self.assertRaises(_graph.Gap):
                self.parse(dict(name="todo", arguments=args))
        for flag in (True, False):
            legacy = dict(name="todo", arguments=dict(valid, reassign=flag))
            with self.assertRaises(_graph.Gap):
                self.parse(legacy)
            with self.assertRaises(_graph.Gap, msg="An older request schema cannot authorize the retired field"):
                _frames.schedule([legacy])
        self.assertEqual(self.schedule(dict(todos=[valid]))[1][0]["input"], assigned("Verify"))

    def test_history_scope_is_a_tool_parameter_only_when_indexed(self):
        specs = {t["name"]: t for t in _recall.controls() if t["name"] in ("memory", "done")}
        specs["memory"] = _schema.memory_reader(specs["memory"], [{}], [1])
        call = dict(name="memory", arguments={"action":"conversation", "indexed": "user"})
        self.assertEqual(_format.parse_native([dict(function=call)], _schema.signatures(list(specs.values())), {}), [call])
        with self.assertRaises(_graph.Gap):
            self.parse(call)
        for args in ({"turns": []}, {"turns": [0]}, {"turns": [1], "start": 1}):
            with self.assertRaises(_graph.Gap):
                self.parse(dict(name="memory", arguments=dict(args, action="conversation")))

    def test_direct_calls_and_delegations_preserve_order(self):
        call = dict(name="memory", arguments={"action":"search","query":"target"})
        delegate = dict(name="todo", arguments=assignment("Read"))
        second = dict(name="todo", arguments=dict(assignment("Use"), receive=[1]))
        distinct = [dict(name="memory", arguments=dict(action="search", query=q)) for q in ("before", "between", "after")]
        for first, middle, last in ([call] * 3, distinct):
            done, children, groups = _frames.schedule(self.parse(first, delegate, middle, second, last))
            self.assertIsNone(done)
            self.assertEqual(groups, [[first], [middle], [last]])
            self.assertEqual([child["input"] for child in children], [assigned("Read"), assigned("Use")])
            self.assertEqual(children[1]["receive"], [1])

    def test_no_tool_calls_returns_literal_text(self):
        for output in ("hello", '{"topic":"todo"}', 'Example: {"todo":{}}',
                       '```json\n{"name":"todo","arguments":{}}\n```'):
            rec = dict(stack=[_frames.create(dict(input="Read", tools=[]))], meta=dict(successful=[]), messages=[])
            turn = self.submit(rec, 1, output)
            self.assertEqual(turn["executed"], [])
            self.assertEqual(rec["messages"][0]["content"], output)
            self.assertEqual(rec["messages"][0]["workspace"]["files"], [])
            self.assertEqual(rec["stack"], [])

    def test_native_assignment_preserves_authored_fields_and_repairs_only_the_operation_name(self):
        turn = {}
        assignment_args = assignment("Read")
        self.assertEqual(self.parse(dict(name="Todo", arguments=assignment_args), turn=turn),
                         [dict(name="todo", arguments=assignment_args)])
        self.assertEqual(len(turn["format_repairs"]), 1)
        with self.assertRaises(_graph.Gap):
            self.parse(dict(name="todo", arguments=dict(**assignment_args, input=assignment("Other"))))

    def test_citing_a_result_does_not_select_verbatim_delivery(self):
        args = dict(input="Source: turn 2")
        def returned():
            return _frames.schedule(self.parse(dict(name="done", arguments=args)))[0]
        self.assertEqual(returned(), {"input": "Source: turn 2"})
        args["source"] = "2/0/0"
        with self.assertRaises(_graph.Gap):
            returned()
        args["append_full_output"] = args.pop("source")
        with self.assertRaises(_graph.Gap):
            returned()
        done = next(t for t in _recall.controls() if t["name"] == "done")
        spec = dict(done, params=done["params"]+[dict(name="append_full_output",enum=["2/0/0"])])
        self.response = _schema.signatures([spec])
        self.assertEqual(returned()["append_full_output"], "2/0/0")

    def test_root_done_delivers_once_after_validation(self):
        frame = _frames.create(dict(input="original request", tools=[]))
        rec = dict(stack=[frame], meta=dict(successful=[], before_done=["exec"]), messages=[])
        rejected = self.submit(rec, 1, dict(done=dict(input="too early")))
        self.assertEqual(rejected["operation"], "rejected")
        self.assertEqual(rec["messages"], [])
        rec["meta"]["successful"].append("exec")
        final = self.submit(rec, 2, dict(done=dict(input="verified output")))
        self.assertEqual(final["operation"], "done")
        self.assertEqual(rec["stack"], [])
        self.assertEqual([m["content"] for m in rec["messages"]], ["verified output"])

    def test_batch_runs_once_and_children_return_without_confirmation(self):
        parent = _frames.create(dict(input="parent", tools=[]))
        rec = dict(stack=[parent], meta=dict(successful=[]), messages=[])
        batch = [assignment("first"), dict(assignment("second"), receive=[1])]
        assigned = self.submit(rec, 1, dict(todos=[batch[0]], following=batch[1:]))
        self.assertEqual(assigned["status"], "waiting")
        self.assertEqual(parent["state"], "children")
        self.assertEqual(_completion.decision_operations(assigned, 1, {}.get), ("todo",))
        self.assertEqual(rec["meta"]["successful"], [])
        with patch.object(_context, "archive", side_effect=lambda ctx, text: text):
            for n, text in enumerate(("one", "two"), 2):
                child = _frames.child(parent)
                if n == 3:
                    self.assertEqual(child["received"][0]["ref"], "one")
                rec["stack"].append(child)
                self.submit(rec, n, dict(done=dict(input=text, deliver=n == 3)))
                self.assertEqual(rec["stack"], [parent])
        self.assertEqual([r["ref"] for r in parent["returns"]], ["one", "two"])
        self.assertEqual([m["content"] for m in rec["messages"]], ["two"])
        _frames.complete(parent)
        self.assertEqual(parent["state"], "preparing")

    def test_completion_projection_rebuilds_only_owned_events(self):
        from copy import deepcopy
        from ai_new.modules.agent.todos.private import _journal
        required = ["todo", "todo.delegate", "checklist.run", "exec", "memory.search", "publish"]
        parent = _frames.create(dict(input="Root"))
        rec = dict(stack=[parent], meta=dict(request_number=3, before_done=required), messages=[], practices=[])
        batch = self.submit(rec, 3, dict(todos=[assignment("Inspect")]))
        batch.update(todo=dict(id="todo-3", role="root"))
        rec["practices"].append(batch)
        self.assertEqual(_execute.remaining(rec), required[1:])
        child = _frames.child(parent)
        rec["stack"].append(child)
        with patch.object(_context, "archive", side_effect=lambda ctx, text: text):
            returned = self.submit(rec, 4, dict(done=dict(input="Only my claim")))
        returned.update(caller=3, destination=child["destination"],
                        todo=dict(role=child["todo_role"], parent=child["todo_parent"], index=child["todo_index"]))
        rec["practices"].append(returned)
        _completion.apply(rec["meta"], _completion.decision_operations(returned, 3, {3: batch}.get))
        self.assertEqual(_execute.remaining(rec), required[2:])

        def observation(name, *, ok=True, unknown=False, lookup_error=False):
            item = dict(name=name, arguments=dict(action="run") if name == "checklist" else {})
            frame = _frames.create(dict(input="Root", tools=[item]), 3, "/" + name)
            catalog = dict(checklist=dict(params=[dict(name="action", variants=dict(run={}))]))
            _, _, invocation = _frames.dispatch(frame, catalog)
            with patch.object(_context, "archive", return_value=dict(digest=name)):
                _frames.receive(None, frame, invocation, name, "Evidence", 3, ok, outcome_unknown=unknown)
            receipt = frame["results"][0]
            if name == "checklist":
                receipt.update(step_invocations=["3/run/0/0", "3/run/0/1"],
                               step_returns=[dict(invocation="3/run/0/0"),
                                             dict(invocation="3/run/0/1", evidence=[dict(name="exec", ok=True)])])
            batch.setdefault("observations", {})[invocation] = receipt
            _completion.record_receipt(rec["meta"], receipt, dict(vector_error=lookup_error))
            return receipt

        run = observation("checklist")
        failed = observation("exec", ok=False)
        lookup = observation("memory", lookup_error=True)
        uncertain = observation("publish", unknown=True)
        self.assertEqual(_execute.remaining(rec), required[3:])
        # Restore may see stale caches. Neither the cache nor inherited evidence can establish success.
        meta = rec["meta"]
        expected = list(meta["successful"])
        meta["successful"] = list(required)
        for receipt in (run, failed, lookup, uncertain):
            receipt["counts_for_completion"] = not receipt["counts_for_completion"]
        _completion.restore(rec)
        self.assertEqual(meta["successful"], expected)
        self.assertEqual(_execute.remaining(rec), required[3:])
        shown = _completion.results(required, [run, failed, lookup, uncertain], [batch, returned], 3)
        for operation in required[:3]:
            self.assertIn("satisfies " + operation + ".", shown)
        self.assertEqual(shown.count("no completion requirement"), 3)
        current = dict(previous=3, history=[])
        turns = rec["practices"]
        self.assertEqual(list(_completion.batch_decisions(required, current, 5, turns)), [batch, returned])
        self.assertEqual(list(_completion.batch_decisions(required, dict(current, diagnostic={}), 5, turns)), [])

        for corrupt, pending in (("role", "todo.delegate"), ("rejection", "todo"), ("truncated", "checklist.run"),
                                 ("wrong_owner", "checklist.run"), ("wrong_action", "checklist.run"),
                                 ("wrong_binding", "checklist.run"), ("missing_fingerprint", "checklist.run"),
                                 ("missing_lookup", "checklist.run"), ("missing_dispatch", "checklist.run"),
                                 ("missing_invocation", "checklist.run"), ("reordered_steps", "checklist.run"),
                                 ("missing_receipt", "checklist.run"), ("wrong_dispatch", "checklist.run")):
            with self.subTest(corrupt=corrupt):
                changed = deepcopy(rec)
                issuer, child_return = changed["practices"]
                item = issuer["observations"][run["invocation"]]
                if corrupt == "role":
                    child_return["todo"]["role"] = "step"
                elif corrupt == "rejection":
                    issuer["status"] = "rejected"
                elif corrupt == "truncated":
                    item["step_returns"].pop()
                elif corrupt == "wrong_owner":
                    item["number"] = 4
                elif corrupt == "wrong_action":
                    item["operation"] = "checklist.open"
                elif corrupt == "wrong_dispatch":
                    item["dispatch"]["operation"] = "checklist.open"
                elif corrupt == "wrong_binding":
                    item["dispatch"]["binding"] = "not the issued binding"
                elif corrupt == "missing_fingerprint":
                    del item["call_fingerprint"]
                elif corrupt == "missing_lookup":
                    del item["lookup_errors"]
                    item["counts_for_completion"] = True
                elif corrupt == "missing_dispatch":
                    del item["dispatch"]
                elif corrupt == "missing_invocation":
                    del item["invocation"]
                elif corrupt == "reordered_steps":
                    item["step_returns"].reverse()
                else:
                    del issuer["observations"][run["invocation"]]
                _completion.restore(changed)
                self.assertIn(pending, _execute.remaining(changed))
                if corrupt == "rejection":
                    self.assertIn("checklist.run", _execute.remaining(changed))

        fetched = []
        def numbered(kind, first, last, fields):
            self.assertEqual(kind, "practice")
            fetched.append((first, last))
            return {str(n): {k: v for k, v in turns[n-3].items() if k in fields} for n in range(first, last+1)}
        restored = dict(meta=dict(meta, successful=required), practices=_journal.Practices(
            SimpleNamespace(numbered=numbered), dict(last=4)))
        _completion.restore(restored)
        self.assertEqual(fetched, [(3, 4)])
        self.assertEqual(restored["meta"]["successful"], expected)
        practices = restored["practices"]
        practices.pending[3] = batch
        practices.staged[4] = returned
        self.assertEqual(list(_completion.batch_decisions(required, current, 5, practices)), turns)
        _completion.restore(restored)
        self.assertEqual(restored["meta"]["successful"], expected)
        practices.pending.clear()
        practices.staged.clear()
        restored["meta"]["before_done"] = []
        _completion.restore(restored)
        unused = deepcopy(run)
        _completion.record_receipt(restored["meta"], unused, {})
        self.assertTrue(unused["counts_for_completion"])
        self.assertEqual(restored["meta"]["successful"], [])
        self.assertEqual(fetched, [(3, 4)])

    def test_transition_identity_rejects_corrupt_waits_before_effect(self):
        import asyncio
        from copy import deepcopy
        frame = _frames.create(dict(input="Root"))
        _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=2)
        for change in (dict(target="slots"), dict(event="accept"), dict(state="children"), dict(practice=1)):
            damaged = deepcopy(frame)
            damaged["events"][-1].update(change)
            with self.assertRaises(_graph.Gap):
                _frames.rewind_request(damaged, 2)
            self.assertEqual(damaged["state"], "waiting_model")
        _frames.rewind_request(frame, 2)
        self.assertEqual(frame["state"], "preparing")
        parent = _frames.create(dict(input="Parent"))
        parent.update(state="children", batch=[dict(input="Task")], returns=[], owner=2)
        child = _frames.child(parent)
        parent["events"][-1]["slot"] = 1
        with self.assertRaises(_graph.Gap):
            _frames.collect(None, parent, child["destination"], 3, "answer", child)
        self.assertEqual(parent["returns"], [])
        frame = _frames.create(dict(input="Task", tools=[dict(name="exec", arguments=dict(argv=["example"]))]), 2)
        _, _, invocation = _frames.dispatch(frame)
        for mutation in ("operation", "event", "target", "arguments", "duplicate"):
            with self.subTest(mutation=mutation), patch.object(_execute, "invoke", AsyncMock()) as effect:
                damaged = deepcopy(frame)
                owner = dict(practice_id=2, observations={})
                if mutation == "arguments":
                    damaged["tools"][0]["arguments"]["argv"].append("changed")
                elif mutation == "duplicate":
                    owner["observations"][invocation] = dict(ok=False)
                else:
                    damaged["events"][-1][mutation] = "wrong"
                rec = dict(pending_tool=invocation, practices=[owner])
                with self.assertRaisesRegex(_graph.Gap, invocation):
                    asyncio.run(_execute.execute_slot(None, rec, damaged, {}, invocation, ""))
                effect.assert_not_awaited()
                self.assertFalse(damaged["results"])
                self.assertEqual(rec["pending_tool"], invocation)

    def test_retry_shows_only_the_unexecuted_batch_and_archive_reference(self):
        frame = _frames.create(dict(input="task", tools=[]))
        rec = dict(stack=[frame], meta=dict(successful=[]))
        rejected = dict(todos=[assignment("earlier")], following=[dict(assignment("revised"), receive=[2])])
        turn = self.submit(rec, 9, rejected)
        text, _ = _frames.assemble(None, frame)
        reason = prompt("validate.invalid_reference", label=prompt("decision_text.todo", position=2), k=2,
                        reason=prompt("validate.self_reference"), allowed=prompt("validate.earlier", value=1))
        self.assertEqual(turn["error"], reason)
        self.assertNotRegex(text, prompt_pattern("validate.receive"))
        self.assertIn(prompt("user.rejection", number=9, reason=prompt("decision_text.practice", number=9, reason=reason)), text)
        self.assertIn("revised", text)
        self.assertIn("earlier", text)
        self.assertNotIn("function", text)
        self.assertNotIn("tool_calls", text)
        self.assertEqual(turn["messages"][0]["tool_calls"], native_reply(rejected)["tool_calls"])
        self.submit(rec, 10, dict(todos=[assignment("fixed")]))
        self.assertNotIn("diagnostic", frame)
        self.assertEqual(frame["batch"][0]["input"], assigned("fixed"))

    def test_serial_copy_and_parent_return_survive_nested_work_and_reload(self):
        for ref in [0, -1, 2, 3, True, "1"]:
            with self.subTest(receive=ref), self.assertRaises(_graph.Gap):
                self.schedule(dict(todos=[assignment("one"), dict(assignment("two"), receive=[ref])]))
        batch = self.schedule(dict(todos=[assignment("first task"),dict(assignment("second task"), receive=[1]),
                                         assignment("independent"),dict(assignment("compare"), receive=[2,1])]))[1]
        parent = _frames.create(dict(input="parent context", tools=[]))
        parent.update(owner=10, state="children", batch=batch, returns=[])
        with patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref["text"]), \
                patch.object(_context, "archive", side_effect=lambda ctx, text: dict(text=text)):
            def read(frame):
                return _frames.assemble(None, frame)[0]
            first = _frames.child(parent)
            _frames.collect(None, parent, first["destination"], 11, dict(text="out-A"))
            second = _frames.child(parent)
            parent, second = json.loads(json.dumps([parent, second]))
            heading = prompt("user.received", position=1, number=11)
            self.assertEqual(read(second), assigned("second task") + "\n\n" + heading + "\nout-A")
            second.update(owner=12, state="children", batch=[dict(input="nested", tools=[])], returns=[])
            nested = _frames.child(second)
            self.assertEqual(read(nested), "nested")
            _frames.collect(None, second, nested["destination"], 13, dict(text="inner-only"))
            _frames.complete(second)
            self.assertIn("inner-only", read(second))
            self.assertEqual(read(second).count("out-A"), 1)
            _frames.collect(None, parent, second["destination"], 14, dict(text="out-B"))
            third = _frames.child(parent)
            self.assertEqual(read(third), assigned("independent"))
            _frames.collect(None, parent, third["destination"], 15, dict(text="out-C"))
            fourth = _frames.child(parent)
            self.assertLess(read(fourth).index("out-B"), read(fourth).index("out-A"))
            self.assertNotIn("out-C", read(fourth))
            _frames.collect(None, parent, fourth["destination"], 16, dict(text="out-D"))
            _frames.complete(parent)
            text = read(parent)
            self.assertNotIn("inner-only", text)
            self.assertEqual([line for line in text.splitlines() if line.startswith("out-")],
                             ["out-A", "out-B", "out-C", "out-D"])

    def test_format_repair_preserves_strings_and_rejects_ambiguity(self):
        trace = {}
        item = self.parse(dict(name="MEMORY", arguments='{"action":"search","Query":"  Case-Sensitive  "}'), turn=trace)
        self.assertEqual(item, [dict(name="memory",arguments=dict(action="search", query="  Case-Sensitive  "))])
        self.assertTrue(trace["format_repairs"])
        for args in ('{"query":"a","query":"b"}', '{"query":"a","Query":"b"}', '{"query":NaN}', '{"query":'):
            with self.assertRaises(_graph.Gap):
                self.parse(dict(name="memory", arguments=args))

    def test_invalid_native_batch_cannot_execute_a_valid_prefix(self):
        valid = dict(name="memory", arguments=dict(action="search", query="query"))
        delegate = dict(name="todo", arguments=assignment("Read"))
        invalid = [dict(name="typo", arguments={}), dict(name="memory", arguments=dict(action="read", number=0)),
                   dict(name="done", arguments=dict(input="text")), dict(name="todo", arguments={}),
                   dict(name="todo", arguments={"tools":[]})]
        for first, state, tails in ((valid, "slots", [valid, *invalid]), (delegate, "children", invalid)):
            for op in tails:
                with self.subTest(first=first["name"], invalid=op):
                    frame = _frames.create(dict(input="read", tools=[]))
                    rec = dict(stack=[frame], meta=dict(successful=[]), messages=[])
                    turn = self.submit(rec, 1, dict(here=[first, op]))
                    self.assertEqual(turn["status"], "rejected")
                    self.assertEqual((frame["tools"], rec["messages"]), ([], []))
                    self.assertNotIn("batch", frame)
                    self.assertEqual(rec["stack"], [frame])
                    self.assertIn("diagnostic", frame)
                    accepted = self.submit(rec, 2, dict(here=[first]))
                    self.assertEqual((accepted["status"], frame["state"]), ("waiting", state))
                    self.assertNotIn("diagnostic", frame)
        literal = json.dumps(delegate)
        self.assertEqual(self.schedule(dict(done=dict(input=literal)))[0]["input"], literal)

    def test_memory_actions_have_distinct_flat_signatures(self):
        call = dict(name="memory", arguments=dict(action="read", number=4,view="output"))
        self.assertEqual(self.parse(call),[call])
        for args in ({}, dict(keyword="literal"), dict(offset=10, limit=20), dict(view="input", keyword="needle")):
            current = dict(name="memory", arguments=dict(args, action="read"))
            self.assertEqual(self.parse(current), [current])
        for args in (dict(number=True), dict(view="output"), dict(result=1),
                     dict(query="x", keyword="x"), dict(number=1,query="wrong",rank=2)):
            with self.assertRaises(_graph.Gap):
                self.parse(dict(name="memory", arguments=dict(args, action="read")))
        with self.assertRaises(_graph.Gap):
            self.parse(dict(name="memory",arguments=dict(number=4)))

    def test_literal_search_alias_preserves_native_and_correction_sources(self):
        needle = "A ['x'] ? *"
        call = dict(name="memory", arguments=dict(action="read", query=needle, view="input", number=8))
        target = dict(name="memory", arguments=dict(action="read", keyword=needle, view="input", number=8))
        for args in (call["arguments"], json.dumps(call["arguments"])):
            turn = {}
            result = native_reply(dict(here=[dict(call, arguments=args)]))
            operations, _ = _format.decision(result, dict(tools=self.response), turn)
            self.assertEqual(operations, [target])
            self.assertIn("query -> keyword", str(turn["format_repairs"]))
            self.assertEqual(call["arguments"]["query"], needle)
        for keyword in (needle, "other"):
            with self.assertRaisesRegex(_graph.Gap, "one spelling"):
                self.parse(dict(name="memory", arguments=dict(action="read", keyword=keyword, query=needle)))
        self.assertEqual(self.parse(dict(name="memory", arguments=dict(action="search", query=needle)))[0]["arguments"],
                         dict(action="search", query=needle))

    def test_rejection_explains_only_the_attempted_operation(self):
        with self.assertRaises(_graph.Gap) as rejected:
            self.parse(dict(name="memory", arguments=dict(action="read", collection="tools", view="input")))
        reason = str(rejected.exception)
        self.assertIn("collection", reason)
        self.assertIn("keyword", reason)
        self.assertNotIn("memory(action=\"search\"", reason)
        self.assertNotIn("means(", reason)

    def test_identical_rejection_stops_the_retry_loop(self):
        frame = _frames.create(dict(input="Read", tools=[]))
        rec = dict(stack=[frame], meta=dict(successful=[]), messages=[], practices=[])
        invalid = dict(done={})
        rec["practices"].append(self.submit(rec, 1, invalid))
        with self.assertRaises(_graph.Gap) as repeated:
            self.submit(rec, 2, invalid)
        self.assertEqual(str(repeated.exception), prompt("invoke.repeated_invalid", reason=rec["practices"][0]["error"]))
        self.assertNotIn("batch", frame)

    def test_only_parser_failures_return_to_the_same_frame(self):
        frame = _frames.create(dict(input="Research", tools=[]))
        _frames.transition(frame, "assembled")
        rec = dict(stack=[frame], practices=[], meta=dict(successful=[]))
        error = 'error parsing tool call: {"name":"done","arguments":{"input":"not delivered"}}'
        for number in (1, 2):
            _frames.transition(frame, "request", practice=number)
            turn = rec["in_flight"] = dict(practice_id=number)
            result = dict(ok=False, code="ollama_tool_parse", error=error, parser_digest="same-parser-input")
            if number == 1:
                _execute.interpret(None, rec, turn, result, dict(tools=self.response))
                self.assertEqual(turn["error"], error)
                self.assertEqual(turn["provider_error"], "ollama_tool_parse")
                self.assertEqual(turn["status"], "rejected")
                self.assertNotIn("delivery", turn)
                self.assertFalse(frame["tools"])
                rec["practices"].append(turn)
            else:
                with self.assertRaises(_graph.Gap) as repeated:
                    _execute.interpret(None, rec, turn, result, dict(tools=self.response))
                self.assertEqual(str(repeated.exception), prompt("invoke.repeated_invalid", reason=error))
                self.assertEqual(turn["repeated_rejection"], 1)
        for code in ("llm_bad_payload", "network", "cancelled"):
            with self.assertRaisesRegex(_graph.Gap, "error parsing tool call"):
                _execute.interpret(None, rec, dict(practice_id=2), dict(result, code=code), dict(tools=self.response))

    def test_rejection_identity_ignores_provider_call_id(self):
        def output(call_id, args):
            call = dict(id=call_id, function=dict(name="todo", arguments=args))
            return dict(messages=[dict(finish="tool_calls", content=None, tool_calls=[call])])
        first = _execute.decision_payload(output("A", "bad"))
        self.assertEqual(first, _execute.decision_payload(output("B", "bad")))
        self.assertNotEqual(first, _execute.decision_payload(output("B", "corrected")))
        self.assertNotEqual(_execute.decision_payload(output("A", dict(value=True))),
                            _execute.decision_payload(output("A", dict(value=1))))
        self.assertNotEqual(first, _execute.decision_payload(dict(output("A", "bad"), provider_error="ollama_tool_parse")))

    def test_new_fields_cannot_disappear_from_forms(self):
        spec = dict(name="example", params=[dict(name="a"), dict(name="new_field")],
                    forms=[dict(required=["a"])])
        with self.assertRaisesRegex(ValueError, "new_field"):
            _schema.signatures([spec])
        spec["forms"][0]["optional"] = ["new_field"]
        self.assertIn("[new_field]", _recall.manual(spec))
        self.assertIn("new_field", _schema.arguments(spec)["anyOf"][0]["properties"])

    def test_length_never_runs_partial_batch(self):
        frame = _frames.create(dict(input="task", tools=[]))
        _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=4)
        turn = dict(practice_id=4)
        rec = dict(stack=[frame], in_flight=turn)
        _execute.interpret(None, rec, turn, dict(content='{"done":{"input":"premature"}}', finish="length"), dict(tools=self.response))
        self.assertEqual(frame["state"], "preparing")
        self.assertEqual(turn["status"], "rejected")
        self.assertNotIn("delivery", turn)
        self.assertNotIn("batch", frame)
        self.assertTrue(frame["diagnostic"]["truncated"])
        self.assertEqual(frame["diagnostic"]["text"], prompt("decision_text.practice", number=4,
                                                            reason=prompt("diagnostics.length")))

    @staticmethod
    def retry_record(data, turn):
        turn["prepared_revision"] = turn["practice_id"]
        number = turn["practice_id"]
        log = SimpleNamespace(uid="saved", revision=number)
        state = dict(journal=dict(id=log.uid, revision=number, last=number-1, depth=1),
                     meta=dict(practice_seq=number, todo_owner=True, llm_profile="pc"),
                     turn=dict(practice_id=number, prepared_revision=number),
                     preparation=dict(grants=dict(available={}), search_seq=None))
        log.read = lambda bucket, key: {str(number): state} if (bucket, key) == ("decision", number) else {}
        rec = SessionRecord(data)
        rec.log = log
        return rec

    def test_manual_release_retries_only_the_empty_failed_request(self):
        from ai_new.modules.agent.tickets.private import _pure as tickets
        frame = _frames.create(dict(input="original", tools=[]))
        _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=7)
        error = "Incomplete Ollama response. No operation ran."
        turn = dict(practice_id=7, status="failed", error=error, messages=[dict(finish=None)])
        rec = dict(id="pm", stack=[frame], messages=[], practices=[turn],
                   meta=dict(serial=True, practice_seq=7, recovery=error, blocked=dict(reason="manual_freeze")))
        _frames.block(rec)
        _execute.resume_truncated(rec)
        self.assertEqual(frame["state"], "blocked")
        for field in ("pending_tool", "in_flight"):
            locked = tickets.unfreezep(dict(sessions=[dict(rec, **{field: "pending"})]))["sessions"][0]
            _execute.resume_truncated(locked)
            self.assertEqual(frame["state"], "blocked")
        ready = self.retry_record(tickets.unfreezep(dict(sessions=[rec]))["sessions"][0], turn)
        _execute.resume_truncated(ready)
        self.assertEqual(frame["state"], "preparing")
        self.assertEqual(frame["input"], "original")
        self.assertEqual(ready["practices"], [turn])
        self.assertNotIn("recovery", ready["meta"])
        self.assertNotIn("resume_request", ready["meta"])

    def test_explicit_resume_preserves_provider_diagnostic_without_replaying_a_call(self):
        details = dict(error="Ollama stopped generation: error parsing tool call: raw='{}'",
                       provider_error="ollama_stream_error")
        for number, data in ((26, details), (4, dict(error="connection lost"))):
            with self.subTest(error=data["error"]):
                frame = _frames.create(dict(input="Preserve assignment"))
                _frames.transition(frame, "assembled")
                _frames.transition(frame, "request", practice=number)
                turn = dict(practice_id=number, status="failed", messages=[], **data)
                rec = self.retry_record(dict(stack=[frame], practices=[turn],
                                             meta=dict(practice_seq=number, recovery=turn["error"])), turn)
                _frames.block(rec)
                _execute.resume_truncated(rec)
                self.assertEqual(frame["state"], "blocked")
                rec["meta"]["resume_request"] = number
                _execute.resume_truncated(rec)
                self.assertEqual(frame["state"], "preparing")
                self.assertEqual(frame["input"], "Preserve assignment")
                self.assertEqual(_frames.dependencies(frame), [dict(source=number, kind="retry")])
                self.assertNotIn("pending_tool", rec)
                if "provider_error" in data:
                    self.assertEqual(frame["diagnostic"]["provider_input"], data["error"])
                else:
                    self.assertNotIn("diagnostic", frame)

    def test_resume_failed_preparation_keeps_receipts_and_assignment(self):
        frame = _frames.create(dict(input="Keep my goal", tools=[dict(name="exec", arguments={})]))
        frame.update(state="preparing", results=[dict(ok=True, invocation="prior")])
        rec = dict(stack=[frame], practices=[], meta=dict(recovery="capacity", practice_seq=0))
        _frames.block(rec)
        _execute.resume_truncated(rec)
        self.assertEqual(frame["state"], "blocked")
        rec["meta"]["resume_request"] = 0
        rec["pending_tool"] = "pending"
        self.assertFalse(_execute.resume_truncated(rec))
        self.assertEqual(rec["meta"]["resume_request"], 0)
        self.assertIn("recovery", rec["meta"])
        rec.pop("pending_tool")
        _execute.resume_truncated(rec)
        self.assertEqual(frame["state"], "preparing")
        self.assertNotIn("resume_request", rec["meta"])
        self.assertEqual(frame["input"], "Keep my goal")
        self.assertEqual(frame["results"], [dict(ok=True, invocation="prior")])
        self.assertNotIn("recovery", rec["meta"])

    def test_resume_only_truncated_generation(self):
        frame = _frames.create(dict(input="task", tools=[]))
        _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=6)
        rec = dict(stack=[frame], meta=dict(recovery="interrupted"), pending_tool="6/1",
                   practices=[dict(practice_id=6, status="failed", error="interrupted",
                                   tool_calls=[dict(function=dict(name="todo", arguments='{'))],
                                   messages=[dict(finish="length")])])
        _frames.block(rec)
        _execute.resume_truncated(rec)
        self.assertEqual(frame["state"], "blocked")
        rec.pop("pending_tool")
        frame["events"][-1]["invocation"] = None
        _execute.resume_truncated(rec)
        self.assertEqual(frame["state"], "preparing")
        self.assertEqual(frame["previous"], 6)
        self.assertTrue(frame["diagnostic"]["truncated"])
        self.assertNotIn("recovery", rec["meta"])

    def test_native_truncation_retries_in_place_without_dispatching_any_call(self):
        frame = _frames.create(dict(input="Read", tools=[]))
        _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=5)
        turn = dict(practice_id=5)
        rec = dict(stack=[frame], in_flight=turn, meta=dict(successful=[]))
        calls = [dict(function=dict(name="todo", arguments=args)) for args in
                 (json.dumps(assignment("First")), '{"goal":"' + 'x' * 12000)]
        _execute.interpret(None, rec, turn, dict(tool_calls=calls, finish="length", usage=dict(completion_tokens=1067)), dict(tools=self.response))
        self.assertEqual(frame["state"], "preparing")
        self.assertEqual(turn["status"], "rejected")
        self.assertEqual(turn["messages"][0]["tool_calls"], calls)
        self.assertEqual(frame["diagnostic"]["output_tokens"], 1067)
        self.assertNotIn("batch", frame)
        text, _ = _frames.assemble(None, frame)
        reason = prompt("decision_text.practice", number=5, reason=prompt("diagnostics.length"))
        self.assertIn(prompt("user.rejection", number=5, reason=reason), text)
        self.assertIn("First", text)
        self.assertIn("x" * 12000, text)
        self.assertEqual(json.loads(frame["diagnostic"]["submitted"]), [c["function"] for c in calls])
        self.assertIn(prompt("user.submitted", submission=json.dumps([c["function"] for c in calls],
                                                                    separators=(",", ":"))), text)
        _frames.transition(frame, "request", practice=6)
        next_turn = rec["in_flight"] = dict(practice_id=6)
        _execute.interpret(None, rec, next_turn, dict(tool_calls=calls[:1], finish="tool_calls"), dict(tools=self.response))
        self.assertEqual(frame["state"], "children")
        self.assertNotIn("diagnostic", frame)


class PromptGovernanceTest(unittest.TestCase):
    def setUp(self):
        bind_case(self)
        self.prompts = load(MODULES / "agent/todos/data/prompts.yaml")
        self.pc = load(MODULES / "agent_common/config/data/pc-model.yaml")

    def test_native_and_correction_prompts_keep_tool_calls_separate_from_replies(self):
        system = self.prompts["system"]
        rules = system["rules"]
        self.assertFalse({"schema", "correction", "choice"} & rules.keys())
        for key in ("batch", "native", "pending_native", "reply"):
            self.assertTrue(rules[key].strip(), key)
        self.assertNotIn("notes", system["tools"])
        self.assertTrue(self.prompts["recall"]["ranked"].strip())
        self.assertTrue(system["guidance"]["rejected"].strip())
        profile = self.pc["llm"]["profiles"]["pc"]
        self.assertFalse({"schema_first", "schema_retry", "wire_schema"} & profile.keys())
        self.assertTrue(profile["tool_delimiters"]["error"].strip())

    def test_delegation_and_receipt_wording_stays_consistent(self):
        descriptions = self.prompts["descriptions"]
        todo = builtin("todo")
        self.assertEqual(todo["desc"], descriptions["todo"])
        self.assertEqual(builtin("todo", "receive")["desc"], descriptions["receive"])
        self.assertEqual(builtin("done")["desc"], descriptions["done"])
        native = _schema.native_signatures([todo])[0]["function"]
        self.assertEqual(native["description"].count(descriptions["todo"]), 1)
        self.assertEqual(native["parameters"]["properties"]["receive"]["description"], descriptions["receive"])
        self.assertEqual(native["parameters"]["properties"]["handoff"]["description"], descriptions["handoff"])
        for requirement in ("todo", "todo.delegate"):
            forms = _schema.required_forms([requirement], {"todo": todo})
            self.assertIn("receive", forms)
            self.assertNotIn("handoff=true", forms)

    def test_native_parameters_require_per_tool_arguments(self):
        common = load(MODULES / "agent_common/tools/data/builtins.yaml")
        todos = load(MODULES / "agent/todos/data/builtins.yaml")
        specs = [
            dict(name="exec", **common["exec"]),
            dict(name="checklist", **todos["checklist"]),
            next(spec for spec in _recall.controls() if spec["name"] == "todo"),
            dict(name="done", params=[dict(name="input", type="string", required=True)]),
            dict(name="ticket_read_doc", params=[dict(name="path", type="string", required=True)]),
        ]
        native = _schema.native_signatures(specs)
        branches = {tool["function"]["name"]: tool["function"]["parameters"] for tool in native}
        self.assertEqual(list(branches), [s["name"] for s in specs])
        for tool in native:
            self.assertEqual(tool["type"], "function")
            self.assertEqual(tool["function"]["parameters"]["type"], "object")
        self.assertEqual(branches["ticket_read_doc"]["required"], ["path"])
        exec_args = branches["exec"]["properties"]
        self.assertEqual(exec_args["argv"]["type"], "array")
        self.assertEqual(exec_args["argv"]["items"], {"type": "string"})
        todo_args = branches["todo"]["properties"]
        self.assertEqual(set(todo_args), {*assignment("Inspect"), "receive", "handoff"})
        self.assertEqual(branches["todo"]["required"], list(assignment("Inspect")))
        self.assertIs(todo_args["handoff"]["enum"][0], True)
        self.assertEqual(todo_args["handoff"]["type"], "boolean")
        forms = branches["todo"]["anyOf"]
        keys = set(assignment("Inspect"))
        self.assertEqual([(set(form["properties"]), set(form["required"])) for form in forms],
                         [(keys | {"receive"}, keys), (keys | {"handoff"}, keys | {"handoff"})])
        self.assertEqual(branches["done"]["required"], ["input"])

    def test_model_visible_templates_are_complete_and_use_named_placeholders(self):
        prompts = self.prompts
        self.assertNotIn("manual", prompts["search"])
        self.assertNotIn("use_archive", prompts["lookup"])
        from string import Template
        for path, required in {
            "search.unknown": {"target"}, "lookup.unknown_fields": {"fields"},
            "observation.manual": {"name"}, "read_passage.offset": {"offset", "value"},
            "rejection.truncated": {"copies", "size"}, "requirements.unavailable": {"names"},
            "tool_matches.inspect": {"call"}, "drive.uncertain": {"name"},
        }.items():
            self.assertLessEqual(required, set(Template(prompt(path)).get_identifiers()), path)


class TodoReceiptTest(unittest.TestCase):
    def setUp(self):
        bind_case(self)
        self.ctx = SimpleNamespace(api=self)

    def call(self, name, payload, caller=None):
        self.assertEqual(name, "codec.json_encode")
        return {"text": json.dumps(payload["value"])}

    def test_checklist_catalog_rejects_retired_fields_and_multiline_overviews(self):
        from ai_new.modules.agent.todos.private import _checklists
        method = dict(path=["Current"], overview="A current situation", step="Main step")
        valid = dict(checklists=dict(item=method))
        for bad in (dict(valid, initial=[]), dict(valid, questions=[]),
                    dict(checklists=dict(item=dict(method, tools=["exec"]))),
                    dict(checklists=dict(item=dict(method, note="Unapproved text"))),
                    dict(checklists=dict(item=dict(method, overview=""))),
                    *(dict(checklists=dict(item=dict(method, **{field: text})))
                      for field in ("overview", "focus")
                      for text in ("   ", "Line\nBody", "Line\n", None))):
            with self.subTest(bad=bad), patch.object(_checklists, "read", return_value=bad), self.assertRaises(ValueError):
                _checklists.snapshot(self.ctx)
        with patch.object(_checklists, "read", return_value=valid):
            old, rows = _checklists.snapshot(self.ctx)
        rows.pop("item")
        self.assertEqual(old["checklists"], dict(item=method))
        with patch.object(_checklists, "call", return_value=dict(ok=True)) as call:
            _checklists.commit(self.ctx, old, rows)
        self.assertEqual(call.call_args.kwargs["value"], dict(checklists={}))

    def test_active_yaml_supplies_tool_memory_and_error_text_once(self):
        from ai_new.modules.agent.todos.private import _checklists
        with patch.dict(_contract.section("library"), method="Selected $entry [$revision]",
                        root="Methods", placeholder="Variable {X}",
                        run_unknown="Unknown method"), \
                patch.dict(_contract.section("tool_output"), diagnostics="Troubleshooting",
                           usage="Arguments $form", stored_definitions="Archived definitions"), \
                patch.dict(_contract.section("memory_labels"), decision="Choice "), \
                patch.object(_checklists, "revision", return_value="rev"):
            rows = {"$test": dict(path=[], overview="Example", step="Read {X}")}
            result = _checklists.open_branch(self.ctx, rows, [], "$test")
            self.assertIn("Methods\n\nSelected $test [rev]\nExample\nVariable {X}", result["text"])
            spec = dict(name="probe", params=[])
            self.assertIn("Troubleshooting", _recall.manual(spec))
            self.assertIn("Arguments probe()", _recall.failure_details(
                self.ctx, dict(name="probe", arguments={}), spec, "failure"))
            turn = dict(status="done", messages=[dict(role="assistant", content="literal $test")])
            record = _recall.content.digests(turn, {"input": {}, "output": {}}, 1000)
            self.assertEqual(record["output"], "Choice literal $test")
            archive = _recall.transcript(self.ctx, dict(number=1, node="root", status="done", error=None,
                                            input=dict(messages=[], tools=[]), output=[]), include_schemas=True)
            self.assertIn("Archived definitions", archive)

    def test_effect_results_distinguish_confirmed_failed_skipped_and_unconfirmed_steps(self):
        from ai_new.modules.agent_common.runtime.private._core import Runtime
        runtime = Runtime.__new__(Runtime)
        item = dict(name="example", arguments={})
        plan = [dict(kind="demand", id="private", input={"project": "private"})] * 3
        with patch.object(runtime, "_one", side_effect=[dict(ok=True), dict(ok=False, error="rejected")]) as one:
            value = runtime.apply(dict(effect=plan, echo=dict(ok=True, path="private")))
        self.assertEqual(one.call_count, 2)
        self.assertIs(_recall.public_result(item, value), value)
        visible = _recall.public_result(item, _contract.Applied(value))
        self.assertEqual(visible["execution"], dict(succeeded=1, failed=1, not_run=1, unknown=0))
        self.assertNotIn("private", str(visible))
        self.assertEqual(str(visible).count("rejected"), 1)
        with patch.dict(_contract.section("failure_guidance"), partial="Partial fixture"):
            self.assertEqual(_recall.failure_details(self.ctx, item, None, visible), "Partial fixture")
        skipped = _recall.public_result(item, _contract.Applied(ok=False, effects=plan[:1],
                                                                applied=[dict(ok=True, skipped="busy")]))
        self.assertIn("No step ran", _recall._failure_guidance(None, skipped))
        missing = _contract.Applied(ok=True, path="private", effects=[dict(kind="update")], applied=[])
        result = _recall.public_result(dict(name="publish", arguments=dict(path="original")), missing,
                                       publish_failed=True)
        self.assertFalse(result["ok"])
        self.assertTrue(result["outcome_unknown"])
        self.assertEqual(result["path"], "original")
        self.assertEqual(result["execution"], dict(succeeded=0, failed=0, not_run=0, unknown=1))

    def test_failed_operation_keeps_diagnostics_and_partial_output_once(self):
        spec = dict(name="exec", params=[dict(name="argv", type="list", items=dict(type="string"), required=True)])
        item = dict(name="exec", arguments=dict(argv=["example"]))
        data = dict(ok=False, error="unknown flag", err="unknown flag\n", code=1, out="partial")
        receipt = _recall.observation(self.ctx, item, data, False)
        self.assertEqual(receipt.count("unknown flag"), 1)
        self.assertEqual(json.loads(receipt), {k: v for k, v in data.items() if k != "error"})
        self.assertNotIn("Usage:", _recall.failure_details(self.ctx, item, spec, data))
        declared = dict(spec, returns=dict(summary="Process exit.", failure="Fixed runtime.", host="Host error."))
        self.assertEqual(_recall.failure_details(self.ctx, item, declared, data), "Fixed runtime.")
        self.assertEqual(_recall._failure_guidance(declared, dict(code="spawn_failed")), "Host error.")
        self.assertEqual(_recall.result_guidance(declared, "exec", dict(ok=True)), "Process exit.")
        details = _recall.failure_details(self.ctx, item, spec, "missing executable")
        for token in ("Usage: exec(argv)", "manual"):
            self.assertIn(token, details)
        failed = _recall.observation(self.ctx, item, "missing executable", False)
        self.assertEqual(json.loads(failed), dict(ok=False, error="missing executable"))
        turn = dict(status="waiting", messages=[dict(role="assistant", tool_calls=[dict(function=dict(
            name="exec", arguments=dict(argv=["example"])))])],
            observations={"1/0": dict(operation="exec", invocation="1/0", ok=False)})
        record = _recall.content.digests(turn, {"input": {}, "output": {}}, 1000)["output"]
        self.assertNotIn("manual", record)
        self.assertIn("Receipts: exec 1/0 failed", record)
        self.assertEqual(_recall.observation(self.ctx, item, "error", True), "error")

    def test_guidance_distinguishes_search_paging_and_incomplete_evidence(self):
        from _prompt_fixture import MODULES, load
        specs = {item["name"]: item for item in _recall.controls()}
        for file in MODULES.glob("agent*/*/data/builtins.yaml"):
            specs.update(load(file))

        def guide(name, value):
            return _recall.result_guidance(specs[name.split(".")[0]], name, value)

        page = guide("memory.read", dict(matched=True, next_offset=30))
        self.assertIn("next_offset", page)
        self.assertIn("keyword", page)
        self.assertNotIn("omit keyword", page)
        self.assertNotIn("next_offset", guide("memory.read", dict(matched=True, next_offset=None)))
        self.assertIn("before archiving", guide("exec", dict(truncated=True)))
        self.assertNotIn("before archiving", guide("exec", dict(dropped_chars=dict(out=0, err=0))))
        self.assertIn("before archiving", guide("exec", dict(dropped_chars=dict(out=0, err=1))))
        self.assertIn("next_offset", guide("ticket_read_doc", dict(result=dict(has_more=True))))
        self.assertNotIn("next_offset", guide("ticket_read_doc", dict(result=dict(has_more=False, next_offset=0))))
        self.assertIn("No file", guide("ticket_read_doc", dict(result=dict(exists=False))))

    def test_discovery_and_receipts_follow_one_definition(self):
        spec = dict(name="probe", desc="Inspect a sample", params=[
            dict(name="target", type="string", required=True, desc="Sample identifier")],
            returns=dict(summary="Observed sample count"))
        hit = dict(candidate="probe", rank=1)
        trace = dict(ranking=[hit], matches=[hit])
        flags, fields = _recall.tool_facts(dict(tool_lookup=dict(state="selected")), [spec])
        guide = _contract.assemble(flags, fields)["tools"]
        self.assertNotIn("probe", guide)
        self.assertNotIn("Matched tools", guide)
        lookup = prompt("system.tools.search", names="")
        self.assertNotIn(lookup, guide)
        means = next(spec for spec in _recall.controls() if spec["name"] == "means")
        state = dict(tool_lookup=dict(state="selected"))
        self.assertIn(lookup, render_guide(state, [means, spec]))
        next(p for p in means["params"] if p["name"] == "collection")["enum"] = ["manual"]
        self.assertNotIn(lookup, render_guide(state, [means, spec]))
        found = _recall.tool_matches(self.ctx, "probe", [spec], trace)
        item = prompt("directory.item", name=spec["name"], purpose=json.dumps(spec["desc"]))
        self.assertIn(prompt("tool_matches.ranked", rank=hit["rank"], item=item), found)
        for fragment in ("Sample identifier", "probe(target)"):
            self.assertNotIn(fragment, found)
            self.assertIn(fragment, _recall.manual(spec))
        self.assertNotIn("Observed sample count", guide)
        self.assertEqual(_recall.result_guidance(spec, "probe", {}), "Observed sample count")
        self.assertEqual(_recall.result_guidance({}, "probe", dict(code=0, out="", err="")), "")

        archive = next(op for op in _recall.controls() if op["name"] == "memory")
        for ids in ([], ["1/0"]):
            reader = _schema.memory_reader(archive, [dict(observations=ids)], [])
            native, = _schema.native_signatures([reader])
            constrained, = _schema.signatures([reader])
            for tool in (native, constrained):
                parameters = tool["function"]["parameters"]
                definitions = parameters["properties"]
                self.assertTrue(definitions["index"]["description"])
                self.assertTrue({"search", "result"} <= definitions.keys())
                self.assertIn("part", definitions)
                forms = parameters.get("anyOf", [parameters])
                indexes = [row["properties"]["index"]["enum"] for row in forms if row["required"] == ["action", "index"]]
                self.assertEqual(indexes, [[1]])


class RecallSelectorTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        self.prompts = load(MODULES / "agent/todos/data/prompts.yaml")
        from ai_new.modules.agent_common.config.private import _loader
        profile = load(MODULES / "agent_common/config/data/pc-model.yaml")
        cfg = _loader.resolve({}, {"pc_route": "local"}, profile)
        self.ctx = SimpleNamespace(storage=fixture_store(self), api=self, cfg=cfg)
        self.options = cfg["todos"]["recall_selector"]
        self.options["backend"] = "chat"
        self.recall = SimpleNamespace(**_recall.policy.recall.values())
        self.enterContext(patch.object(_recall, "policy", SimpleNamespace(
            recall=self.recall, reranker=_recall.policy.reranker)))
        self.enterContext(patch.object(_recall._rerank, "policy", _recall.policy))
        self.scores = dict(alpha=.9, beta=.8, gamma=.7, delta=.6)
        self.rows = {k: dict(path=["Method", k], overview=k + " cue", tree=[], step="Hidden step", focus="What changed?")
                     for k in self.scores}
        self.capacity = 1000
        self.calls = []
        self.measured = []
        self.reply = dict(ok=True, content='{"selected":[]}', finish="stop")

    async def acall(self, name, payload, caller=None):
        if name == "llm.input_size":
            self.measured.append(payload["messages"])
            numbers = selector_numbers(payload["response_format"]["json_schema"]["schema"]["properties"])
            return dict(ok=True, capacity=self.capacity, input_tokens=len(numbers) * 100)
        self.calls.append((name, payload))
        return self.reply(payload) if callable(self.reply) else self.reply

    async def select(self, **events):
        turn = {}
        query = "Full request with\na second line and $symbols."
        with patch.object(_recall.checklists, "snapshot", return_value=(None, self.rows)), \
                patch.object(_recall.checklists, "revision", return_value="rev"), \
                patch.object(_recall, "dense_scores", return_value=self.scores):
            catalog = {name: dict(name=name) for name in ("checklist", "exec")}
            matches = await _recall.recall_notes(self.ctx, catalog, {}, turn, query=query, **events)
        return [m["id"] for m in matches or ()], turn["note_lookup"]

    async def test_note_choices_bind_current_facts_to_each_selected_position(self):
        self.reply["content"] = json.dumps(dict(selected=[1, 2]))
        ids, audit = await self.select()
        self.assertEqual(ids, [], "An ungrounded number list admitted Notes")
        self.assertEqual(audit["rerank"]["reason"], "invalid_selection")
        self.assertNotIn("response", audit["rerank"])
        choices = [dict(number=n, source="S2") for n in (3, 2, 4)]
        for picks in (choices, choices[:2], []):
            with self.subTest(picks=picks):
                self.reply["content"] = json.dumps(dict(selected=picks))
                ids, audit = await self.select()
                trace = audit["rerank"]
                self.assertEqual(trace["response"], self.reply["content"])
                self.assertEqual(trace["selected"], [choice["number"] for choice in picks])
                self.assertEqual(ids, [audit["shortlist"][n - 1]["id"] for n in trace["selected"]])
                self.assertEqual([row["candidate_number"] for row in audit.get("matches", [])], trace["selected"])
                self.assertNotIn("S2", str(audit.get("matches", [])))
                self.assertNotIn("S2", audit["query"])
                if picks:
                    self.assertEqual(trace["cited_sources"], {"S2": dict(origin="Assignment",
                                     text="a second line and $symbols.", candidates=trace["selected"])})
                    self.assertNotIn("tools", audit["matches"][1])
                else:
                    self.assertNotIn("cited_sources", trace)
                    self.assertNotIn("unresolved_sources", trace)
        for bad in (dict(number=1), dict(number=1, source="S3"), dict(number=1, source=True),
                    dict(number=1, basis="PRIVATE"), dict(number=1, source="<THINK>PRIVATE"),
                    dict(number=1, source="\ud800"), dict(number=1, source="alpha cue")):
            with self.subTest(bad=bad):
                self.reply["content"] = json.dumps(dict(selected=[choices[0], bad, choices[1]]))
                ids, audit = await self.select()
                self.assertEqual(ids, ["gamma", "beta"])
                self.assertEqual(audit["rerank"]["unresolved_sources"], [1])
                self.assertEqual(audit["rerank"]["cited_sources"]["S2"]["candidates"], [3, 2])
                self.assertNotIn("response", audit["rerank"])
                self.assertNotIn("PRIVATE", str(audit))

    async def test_note_citations_reuse_only_resolved_choices_and_skip_absent_sources(self):
        from ai_new.modules.agent.todos.private import _rerank
        audit = {}
        self.assertEqual(await _recall.select_recall(self.ctx, "notes", "\n ", [dict(situation="A")], audit), [])
        self.assertEqual(audit["rerank"]["state"], "no_sources")
        self.assertEqual(self.calls, [])
        with _recall.run_queries(lambda: False), patch.object(_rerank, "local_digest", return_value="one"):
            for ref in ("alpha cue", "S1", "S1"):
                self.reply["content"] = json.dumps(dict(selected=[dict(number=1, source=ref)]))
                ids, audit = await self.select()
                if ref == "alpha cue":
                    self.assertEqual(ids, [])
                    self.assertEqual(audit["rerank"]["unresolved_sources"], [1])
                else:
                    self.assertEqual(ids, ["alpha"])
                    self.assertEqual(audit["rerank"]["cited_sources"]["S1"]["text"], "Full request with")
            self.assertTrue(audit["rerank"]["reused"])
            self.assertEqual(len(self.calls), 2)

    async def test_note_source_lines_refit_as_whole_blocks_before_any_generation(self):
        task = "\n".join(f"row-{i}" for i in range(350))
        context = "inspect\nsecond input\nΩ"
        constraint = "Keep every row"
        fragments = [dict(origin="assignment", query=value) for value in (task, context, constraint)]
        query = "\n\n".join(f["query"] for f in fragments)
        measured = []
        original = self.acall

        async def sized(name, payload, caller=None):
            if name != "llm.input_size":
                return await original(name, payload, caller)
            message = payload["messages"][0]["content"]
            measured.append(message)
            return dict(ok=True, capacity=5800, input_tokens=len(message))

        picks = [dict(number=2, source="S2"), dict(number=1, source="S1"), dict(number=3, source="S3")]
        self.reply["content"] = json.dumps(dict(selected=picks))
        audit = dict(source="todo", query=query)
        with patch.object(self, "acall", sized), _recall.query_batch(fragments):
            result = await _recall.choose_notes(self.ctx, self.rows, audit, self.scores)
        self.assertEqual([item["id"] for item in result], ["beta", "alpha", "gamma"])
        self.assertEqual(len(self.calls), 1)
        trace = audit["rerank"]
        self.assertIn(selector_source(self.prompts, 350, "assignment", "row-349"), measured[0])
        self.assertTrue(all(row["input_tokens"] > row["capacity"] for row in trace["line_measurements"]))
        self.assertEqual(trace["request"]["messages"][0]["content"], measured[-1])
        self.assertNotIn("S350", measured[-1])
        self.assertEqual(trace["cited_sources"]["S1"]["text"], task)
        self.assertEqual(trace["cited_sources"]["S2"]["text"], context)
        self.assertEqual(trace["cited_sources"]["S3"]["text"], constraint)
        self.assertEqual(audit["query"], query)

    async def test_long_selector_input_keeps_every_source_and_position_on_all_three_routes(self):
        lengths = [1330, 1330, 1336, 1336, 669, 1548, 792, 2195, 1336, 792, 897, 677, 929, 1120, 1464]
        fragments = [dict(origin="assignment", query="文" + "r" * n) for n in lengths]
        candidates = [dict(description=f"CANDIDATE-{i}") for i in range(5)]
        measured = []

        async def local(name, payload, caller=None):
            if name == "llm.input_size":
                measured.append(payload)
                return dict(ok=True, capacity=16384, input_tokens=len(payload["messages"][0]["content"].encode()))
            self.assertIn(payload, measured)
            field = payload["response_format"]["json_schema"]["schema"]["properties"]["selected"]["items"]
            selected = [4]
            if field["type"] == "object":
                selected = [dict(number=4, source=field["properties"]["source"]["enum"][0])]
            return dict(ok=True, finish="stop", content=json.dumps(dict(selected=selected)))

        for kind in ("tools", "notes", "memory"):
            audit = {}
            with patch.object(self, "acall", local), _recall.query_batch(fragments) as query:
                result = await _recall.select_recall(self.ctx, kind, query, candidates, audit)
            self.assertEqual(result, [4], "Trigger pages must keep a late model choice without duplicate admissions")
            trace = audit["rerank"]
            batches = trace["batches"]
            self.assertGreater(len(batches), 1)
            offsets = {}
            sources = set()
            for batch in batches:
                self.assertFalse(batch.get("comparison"))
                request = batch["request"]
                text = request["messages"][0]["content"]
                schema = request["response_format"]["json_schema"]["schema"]["properties"]
                if kind == "notes":
                    refs = schema["selected"]["items"]["properties"]["source"]["enum"]
                    self.assertTrue(sources.isdisjoint(refs))
                    sources.update(refs)
                    for source in refs:
                        self.assertIn(source, text)
                for row in batch["trigger_ranges"]:
                    index = row["fragment"]
                    source = fragments[index-1]
                    raw = source.get("text", source["query"])
                    self.assertIn(raw[row["start"]:row["end"]], text)
                    for number in selector_numbers(schema):
                        self.assertEqual(offsets.get((number, index), 0), row["start"])
                        offsets[number, index] = row["end"]
            self.assertEqual(offsets, {(n, i): len(row.get("text", row["query"]))
                                       for n in range(1, len(candidates)+1) for i, row in enumerate(fragments, 1)})

    async def test_one_oversized_trigger_preserves_offsets_and_lets_the_model_compare_its_picks(self):
        text = "BEGIN731" + "x" * 19850 + "END559"
        candidates = [dict(description=f"CAND-{n}") for n in range(6)]
        self.recall.automatic_notes = 3
        refs, calls = [], []

        async def local(name, payload, caller=None):
            message = payload["messages"][0]["content"]
            if name == "llm.input_size":
                return dict(ok=True, capacity=16384, input_tokens=len(message.encode()))
            calls.append(message)
            field = payload["response_format"]["json_schema"]["schema"]["properties"]["selected"]["items"]
            sources = field["properties"]["source"]["enum"]
            if len(calls) <= 2:
                source, = sources
                refs.append(source)
                selected = [dict(number=n, source=source) for n in ([6, 3] if len(calls) == 1 else [2, 3, 1])]
            else:
                self.assertEqual(field["properties"]["number"]["enum"], [6, 3, 2, 1])
                self.assertEqual(sources, refs)
                selected = [dict(number=1, source=refs[1]), dict(number=6, source=refs[0])]
            return dict(ok=True, finish="stop", content=json.dumps(dict(selected=selected)))

        audit = {}
        with patch.object(self, "acall", local):
            chosen = await _recall.select_recall(self.ctx, "notes", text, candidates, audit)
        self.assertEqual(chosen, [1, 6], "Only the model may resolve competing page selections")
        self.assertEqual(len(calls), 3)
        first, second, final = audit["rerank"]["batches"]
        self.assertTrue(final["comparison"])
        self.assertIn("BEGIN731", calls[-1])
        self.assertIn("END559", calls[-1])
        self.assertIn('"head"', calls[-1])
        self.assertIn('"tail"', calls[-1])
        self.assertNotEqual(refs[0], refs[1])
        self.assertEqual("".join(final["cited_sources"][key]["text"] for key in refs), text)
        self.assertEqual(first["trigger_ranges"][0]["end"], second["trigger_ranges"][0]["start"])
        for ref, page, number in zip(refs, (first, second), (6, 1), strict=True):
            self.assertIn(page["cited_sources"][ref]["text"], page["request"]["messages"][0]["content"])
            self.assertEqual(final["cited_sources"][ref]["candidates"], [number])

    async def test_page_template_failures_report_their_own_key_without_accepting_provisional_choices(self):
        self.recall.automatic_tools = self.recall.automatic_notes = 1
        rows = [dict(description=name) for name in ("first", "second")]
        calls = []

        async def local(name, payload, caller=None):
            if name == "llm.input_size":
                return dict(ok=True, capacity=16384, input_tokens=len(payload["messages"][0]["content"].encode()))
            calls.append(payload)
            item = payload["response_format"]["json_schema"]["schema"]["properties"]["selected"]["items"]
            pick = len(calls)
            if item["type"] == "object":
                pick = dict(number=pick, source=item["properties"]["source"]["enum"][0])
            return dict(ok=True, finish="stop", content=json.dumps(dict(selected=[pick])))

        group = _contract.section("recall")
        for key, kind, generated in (("selector_range", "tools", 0), ("selector_range_id", "notes", 0),
                                      ("selector_range_id", "tools", 2), ("selector_merge", "notes", 2)):
            for value in (None, "  ", group[key] + " $", "$typo"):
                calls.clear()
                audit = {}
                with self.subTest(key=key, kind=kind, value=value), patch.dict(group), patch.object(self, "acall", local):
                    if value is None:
                        del group[key]
                    else:
                        group[key] = value
                    result = await _recall.select_recall(self.ctx, kind, "z" * 19850, rows, audit)
                    self.assertIsNone(result)
                    trace = audit["rerank"]
                    self.assertEqual(trace["state"], "unavailable")
                    self.assertEqual(trace["reason"], "missing_template" if value is None else "invalid_template")
                    self.assertEqual(trace["template"], "recall." + key)
                    self.assertNotIn("selected", trace)
                    self.assertEqual(len(calls), generated)
                    if generated:
                        first, second, failed = trace["batches"]
                        self.assertEqual([first["selected"], second["selected"]], [[1], [2]])
                        self.assertEqual(failed["template"], trace["template"])
                        self.assertNotIn("request", failed)

    async def test_oversized_middle_candidate_does_not_block_trigger_pages(self):
        rows = [dict(description=value) for value in ("first", "x" * 17000, "third")]
        query = "a" * 9925 + "b" * 9925

        async def local(name, payload, caller=None):
            message = payload["messages"][0]["content"]
            if name == "llm.input_size":
                return dict(ok=True, capacity=16384, input_tokens=len(message.encode()))
            field = payload["response_format"]["json_schema"]["schema"]["properties"]["selected"]["items"]
            selected = field["enum"]
            if fail and 3 in selected:
                return dict(ok=False, code="context_length_exceeded")
            return dict(ok=True, finish="stop", content=json.dumps(dict(selected=selected)))

        for fail in (False, True):
            audit = {}
            with patch.object(self, "acall", local):
                chosen = await _recall.select_recall(self.ctx, "tools", query, rows, audit)
            trace = audit["rerank"]
            if fail:
                self.assertIsNone(chosen)
                self.assertEqual(trace["state"], "unavailable")
                self.assertNotIn("selected", trace)
            else:
                self.assertEqual(chosen, [1, 3], "A single oversized candidate must not abort trigger paging")
                for n in chosen:
                    pages = [b for b in trace["batches"] if n in b.get("selected", ())]
                    self.assertEqual([r for b in pages for r in b["trigger_ranges"]],
                                     [dict(fragment=1, start=0, end=9925), dict(fragment=1, start=9925, end=19850)])
            self.assertEqual(trace["oversized"], [2])
            skipped, = [b for b in trace["batches"] if b.get("candidate_number") == 2]
            self.assertEqual(skipped["fitted"], 0)
            self.assertNotIn("request", skipped)

    async def test_unfittable_range_header_and_failed_trigger_page_never_grant_partial_choices(self):
        rows = [dict(description="Fixture")]
        query = "z" * 19000
        baseline = selector_text(self.prompts, "tools", 1, [dict(number=1, **rows[0])], "")
        calls, measured = [], []

        async def local(name, payload, caller=None):
            if name == "llm.input_size":
                text = payload["messages"][0]["content"]
                measured.append(text)
                size = len(text.encode())
                if narrow:
                    size += 16384 - _contract.output_reserve(16384) - len(baseline.encode()) - 1
                return dict(ok=True, capacity=16384, input_tokens=size)
            calls.append(payload)
            if len(calls) == 1:
                return dict(ok=True, finish="stop", content='{"selected":[1]}')
            return dict(ok=False, code="offline")

        with patch.object(self, "acall", local):
            for narrow in (True, False):
                audit = {}
                self.assertIsNone(await _recall.select_recall(self.ctx, "tools", query, rows, audit))
                trace = audit["rerank"]
                self.assertEqual(trace["state"], "unavailable")
                self.assertNotIn("selected", trace)
                if narrow:
                    self.assertFalse(calls)
                    self.assertEqual(len(measured), 2, "Measure the required range header before subdividing")
                else:
                    self.assertEqual(len(calls), 2)
                    self.assertEqual(trace["batches"][0]["selected"], [1])

    async def test_automatic_tool_selectors_accept_only_reference_positions(self):
        pool = [dict(name=name) for name in ("first", "second")]
        with _recall.run_queries(lambda: False), patch.object(_recall._rerank, "local_digest", return_value="v1"):
            audit = {}
            self.reply["content"] = json.dumps(dict(selected=[2], operations=["second.edit"]))
            self.assertIsNone(await _recall.select_recall(self.ctx, "tools", "Edit", pool, audit))
            self.assertNotIn("operations", audit["rerank"])
            self.reply["content"] = json.dumps(dict(selected=[2]))
            for cached in (False, True):
                self.assertEqual(await _recall.select_recall(self.ctx, "tools", "Edit", pool, audit), [2])
                self.assertNotIn("operations", audit["rerank"])
                self.assertEqual(bool(audit["rerank"].get("reused")), cached)
            self.assertEqual(len(self.calls), 2)
        for bad in (dict(operations=[]), dict(selected=[1], operations="first.edit"),
                    dict(selected=[0], operations=["first.edit"]), dict(selected=[1], extra=True)):
            self.reply["content"] = json.dumps(bad)
            self.assertIsNone(await _recall.select_recall(self.ctx, "tools", "Edit", pool, audit))
            self.assertNotIn("operations", audit["rerank"])
        self.reply["content"] = json.dumps(dict(selected=[]))
        self.assertEqual(await _recall.select_recall(self.ctx, "tools", "Edit", pool, audit), [])

    async def test_tool_reference_pages_keep_only_the_deciding_choices(self):
        pool = [dict(name=name) for name in "abcd"]
        self.capacity = 300
        for limit, final in ((2, None), (1, dict(selected=[2])), (1, dict(selected=[4])), (1, dict(selected=[]))):
            self.recall.automatic_tools = limit
            pages = [dict(selected=[2]), dict(selected=[4])]
            answers = iter(pages + ([final] if final else []))
            self.calls.clear()
            self.reply = lambda _: dict(ok=True, finish="stop", content=json.dumps(next(answers)))
            audit = {}
            choices = await _recall.select_recall(self.ctx, "tools", "Edit", pool, audit)
            self.assertEqual(choices, final["selected"] if final else [2, 4])
            self.assertNotIn("operations", audit["rerank"])
            expected = [[1, 2], [3, 4]]
            if final:
                expected.append([2, 4])
            fields = [p["response_format"]["json_schema"]["schema"]["properties"] for _, p in self.calls]
            self.assertTrue(all(set(f) == {"selected"} for f in fields))
            self.assertEqual([f["selected"]["items"]["enum"] for f in fields], expected)

    async def test_shared_candidate_count_and_selection_order_across_collections(self):
        self.capacity = 10000
        for count in (self.recall.candidates, 4):
            self.recall.candidates = count
            for kind in ("tools", "notes", "memory"):
                with self.subTest(kind=kind, count=count):
                    audit = {}
                    choices = [count, 1, 3]
                    self.reply["content"] = json.dumps(dict(selected=selector_choices(kind, choices)))
                    pool = [dict(description=f"candidate.{i}.") for i in range(1, count + 2)]
                    result = await _recall.select_recall(self.ctx, kind, "Review", pool, audit)
                    self.assertEqual(result, choices)
                    request = audit["rerank"]["request"]
                    self.assertEqual(self.calls[-1], ("llm.chat", request))
                    self.assertTrue(request["local_only"])
                    self.assertNotIn("tools", request)
                    message, = request["messages"]
                    self.assertNotIn(pool[-1]["description"], message["content"])
                    schema = request["response_format"]["json_schema"]["schema"]
                    self.assertEqual(schema["properties"]["selected"]["maxItems"],
                                     min(count, getattr(self.recall, "automatic_" + kind)))
                    item = schema["properties"]["selected"]["items"]
                    self.assertEqual(item["type"], "object" if kind == "notes" else "integer")
                    self.assertEqual(selector_numbers(schema["properties"]), list(range(1, count + 1)))

    async def test_selection_limits_bind_request_and_grammar_and_reject_overfull_responses(self):
        self.capacity = 10000
        self.recall.automatic_memory, self.recall.automatic_tools, self.recall.automatic_notes = 2, 1, 4
        pool = [dict(description=f"item {i}") for i in range(self.recall.candidates)]
        for kind, limit in (("tools", 1), ("memory", 2), ("notes", 4)):
            for picks in ([self.recall.candidates], [], list(range(1, limit + 2))):
                with self.subTest(kind=kind, picks=picks):
                    audit = {}
                    self.reply["content"] = json.dumps(dict(selected=selector_choices(kind, picks)))
                    result = await _recall.select_recall(self.ctx, kind, "Plan the trip", pool, audit)
                    trace = audit["rerank"]
                    self.assertEqual(result, picks if len(picks) <= limit else None)
                    request = trace["request"]
                    schema = request["response_format"]["json_schema"]["schema"]
                    self.assertEqual(schema["properties"]["selected"]["maxItems"], limit)
                    content = request["messages"][0]["content"]
                    query = "Plan the trip"
                    if kind == "notes":
                        query = selector_source(self.prompts, 1, "assignment", query)
                    rows = [dict(number=n, **item) for n, item in enumerate(pool, 1)]
                    self.assertEqual(content, selector_text(self.prompts, kind, limit, rows, query))
                    self.assertEqual(set(schema["properties"]), {"selected"})
                    self.assertEqual(schema["required"], ["selected"])
                    self.assertIs(schema["additionalProperties"], False)
                    criterion = self.prompts["selector_collections"][kind]
                    if kind == "memory":
                        self.assertLess(content.index(query), content.index("item 0"))
                        self.assertLess(content.index(pool[-1]["description"]), content.index(criterion))
                    else:
                        self.assertLess(content.index(criterion), content.index("item 0"))
                        self.assertLess(content.index("item 0"), content.index("Plan the trip"))
                        self.assertTrue(content.endswith("Plan the trip"))
                    self.assertEqual(content.count("Plan the trip"), 1)
                    if len(picks) > limit:
                        self.assertEqual(trace["reason"], "invalid_selection")
                        self.assertNotIn("selected", trace)

    async def test_memory_pages_and_comparison_keep_the_same_request_layout(self):
        self.recall.automatic_memory = 1
        self.capacity = 300
        query = "Compare $original with $update."
        pool = [dict(origin=origin, practice=practice, scope="root", description=value)
                for practice, value in enumerate(("Initial", "Correction"), 1)
                for origin in ("model_output", "user_input")]
        choices = iter(([2], [4], []))
        self.reply = lambda _: dict(ok=True, finish="stop", content=json.dumps(dict(selected=next(choices))))
        audit = {}
        self.assertEqual(await _recall.select_recall(self.ctx, "memory", query, pool, audit), [])
        batches = audit["rerank"]["batches"]
        self.assertTrue(batches[-1]["comparison"])
        self.assertEqual([batch["selected"] for batch in batches], [[2], [4], []])
        for (_, request), batch, positions in zip(self.calls, batches, ([1, 2], [3, 4], [2, 4]), strict=True):
            rows = [dict(number=n, **pool[n-1]) for n in positions]
            self.assertEqual(request, batch["request"])
            self.assertIn(request["messages"], self.measured)
            self.assertEqual(request["messages"][0]["content"], selector_text(self.prompts, "memory", 1, rows, query))
            self.assertEqual(selector_numbers(request["response_format"]["json_schema"]["schema"]["properties"]), positions)

    async def test_multiple_pages_use_one_final_comparison_or_fail_without_selecting_by_page(self):
        self.recall.automatic_notes = 1
        self.capacity = 400

        def answer(payload):
            numbers = selector_numbers(payload["response_format"]["json_schema"]["schema"]["properties"])
            selection = [dict(number=numbers[-1], source="S2" if numbers == [3, 4] else "S1")]
            return dict(ok=True, finish="stop", content=json.dumps(dict(selected=selection)))
        self.reply = answer
        ids, audit = await self.select()
        trace = audit["rerank"]
        self.assertEqual(ids, ["delta"])
        self.assertEqual([b["selected"] for b in trace["batches"]], [[3], [4], [4]])
        final = trace["batches"][-1]
        self.assertTrue(final["comparison"])
        grammar = final["request"]["response_format"]["json_schema"]["schema"]
        self.assertEqual(selector_numbers(grammar["properties"]), [3, 4])
        self.assertEqual(trace["cited_sources"], {"S2": dict(origin="Assignment", candidates=[4],
                                                              text="a second line and $symbols.")})
        self.capacity = 150
        ids, audit = await self.select()
        self.assertEqual(ids, [])
        trace = audit["rerank"]
        self.assertEqual(trace["reason"], "context_length_exceeded")
        self.assertTrue(trace["batches"][-1]["comparison"])
        self.assertNotIn("cited_sources", trace)
        self.assertNotIn("request", trace["batches"][-1])
        self.assertEqual(len(self.calls), 7)

    async def test_same_request_reuses_only_successful_selection_within_lease(self):
        from ai_new.modules.agent.todos.private import _rerank
        with _recall.run_queries(lambda: False), patch.object(_rerank, "local_digest", return_value="model-one") as digest:
            await self.select()
            _, hit = await self.select()
            self.assertTrue(hit["rerank"]["reused"])
            self.assertNotIn("usage", hit["rerank"])
            self.assertEqual(len(self.calls), 1)
            self.rows["alpha"]["overview"] = "Different situation"
            await self.select()
            self.assertEqual(len(self.calls), 2)
            digest.return_value = "model-two"
            await self.select()
            self.assertEqual(len(self.calls), 3)
        await self.select()
        self.assertEqual(len(self.calls), 4)
        with _recall.run_queries(lambda: False), patch.object(_rerank, "local_digest", return_value="model-two"):
            self.reply = dict(ok=False, code="offline")
            failed, audit = await self.select()
            self.assertEqual(failed, [])
            self.assertEqual(audit["rerank"]["reason"], "offline")
            self.reply = dict(ok=True, finish="stop", content=json.dumps(dict(
                selected=selector_choices("notes", [2]))))
            recovered, audit = await self.select()
            self.assertEqual(recovered, ["beta"])
            self.assertNotIn("reused", audit["rerank"])
            self.assertEqual(len(self.calls), 6)
            repeated, audit = await self.select()
            self.assertEqual(repeated, ["beta"])
            self.assertTrue(audit["rerank"]["reused"])
            self.assertEqual(audit["rerank"]["response"], self.reply["content"])
            self.assertEqual(len(self.calls), 6)

    async def test_empty_selection_admits_no_notes_and_no_tool_or_prior_exchange_is_sent(self):
        self.rows["practice.respond"] = dict(path=["Response"], step="Hidden procedure.", focus="What changed?", overview="Reply method.")
        self.scores["practice.respond"] = .25
        ids, audit = await self.select(source="user")
        self.assertEqual(ids, [])
        rerank = audit["rerank"]
        self.assertEqual((rerank["state"], rerank["selected"]), ("selected", []))
        self.assertEqual(self.calls, [("llm.chat", rerank["request"])])
        payload = rerank["request"]
        self.assertIs(payload["local_only"], True)
        self.assertEqual(payload["local_think"], self.options["think"])
        self.assertEqual(payload["llm_profile"], "pc")
        self.assertNotIn("tools", payload)
        message, = payload["messages"]
        self.assertEqual(message["role"], "user")
        prompt = message["content"]
        for line in audit["query"].splitlines():
            self.assertLess(prompt.index("alpha cue"), prompt.index(line))
            self.assertEqual(prompt.count(line), 1)
        self.assertNotIn("Hidden step", message["content"])
        self.assertIn("Reply method.", message["content"])
        self.assertNotIn("matches", audit)
        query = "\n".join(selector_source(self.prompts, n, "assignment", line)
                          for n, line in enumerate(audit["query"].splitlines(), 1))
        rows = [dict(number=n, name=item["name"], situation=self.rows[item["id"]]["overview"],
                     focus=[self.rows[item["id"]]["focus"]])
                for n, item in enumerate(audit["shortlist"], 1)]
        self.assertEqual(prompt, selector_text(self.prompts, "notes", min(len(rows), self.recall.automatic_notes),
                                               rows, query))

    async def test_selector_uses_bound_template_and_reports_missing_or_malformed_entries(self):
        group = _contract.section("recall")
        for kind, key in (("tools", "selector"), ("memory", "selector_memory"), ("notes", "selector_notes")):
            with self.subTest(kind=kind), patch.dict(group, {key: "$query\nPick $collection\n$candidates\n$limit"}):
                audit = {}
                descriptions = [dict(situation="Sample") if kind == "notes" else dict(description="Sample")]
                await _recall.select_recall(self.ctx, kind, "Current task", descriptions, audit)
                prompt = audit["rerank"]["request"]["messages"][0]["content"]
                task = selector_source(self.prompts, 1, "assignment", "Current task") if kind == "notes" else "Current task"
                self.assertTrue(prompt.startswith(task + "\nPick " + self.prompts["selector_collections"][kind]))
                del group[key]
                await _recall.select_recall(self.ctx, kind, "Current task", descriptions, audit)
                self.assertEqual(audit["rerank"]["reason"], "missing_template")
                self.assertEqual(audit["rerank"]["template"], "recall." + key)
                for broken in ("$query", "$query $collection $candidates", "$invalid $collection $query $candidates $limit",
                               "$query $query $collection $candidates $limit", None, "$$", " "):
                    group[key] = broken
                    await _recall.select_recall(self.ctx, kind, "Current task", descriptions, audit)
                    self.assertEqual(audit["rerank"]["reason"], "invalid_template")
            criteria = _contract.section("selector_collections")
            for broken in (" ", "$unknown", None):
                with patch.dict(criteria, {kind: broken}):
                    if broken is None:
                        del criteria[kind]
                    self.assertIsNone(await _recall.select_recall(self.ctx, kind, "Current task", descriptions, audit))
                    trace = audit["rerank"]
                    self.assertEqual(trace["template"], f"selector_collections.{kind}")
                    self.assertEqual(trace["reason"], "missing_template" if broken is None else "invalid_template")
        self.assertEqual(len(self.calls), 3)

    async def test_window_cuts_only_whole_candidates_and_rebinds_the_visible_indices(self):
        self.recall.automatic_notes = len(self.rows)
        self.capacity = 300
        def reverse(payload):
            numbers = selector_numbers(payload["response_format"]["json_schema"]["schema"]["properties"])
            answer = dict(selected=selector_choices("notes", numbers[::-1]))
            return dict(ok=True, finish="stop", content=json.dumps(answer))
        self.reply = reverse
        ids, audit = await self.select()
        self.assertEqual(ids, ["beta", "alpha", "delta", "gamma"])
        trace = audit["rerank"]
        first, second = trace["batches"]
        self.assertEqual(second["selected"], [4, 3])
        self.assertEqual(trace["selected"], [2, 1, 4, 3])
        request = first["request"]
        message, = request["messages"]
        self.assertNotIn("gamma cue", message["content"])
        self.assertIn("beta cue", message["content"])
        citation = selector_source(self.prompts, 1, "assignment", "Full request with")
        self.assertLess(message["content"].index("beta cue"), message["content"].index(citation))
        for batch in trace["batches"]:
            self.assertEqual(batch["cited_sources"]["S1"]["candidates"], batch["selected"])
            self.assertEqual(batch["cited_sources"]["S1"]["text"], "Full request with")
        self.assertIn(request["messages"], self.measured)
        schema = request["response_format"]["json_schema"]["schema"]["properties"]["selected"]
        self.assertEqual((schema["items"]["properties"]["number"]["enum"], schema["maxItems"]), ([1, 2], 2))
        self.capacity = 100
        ids, audit = await self.select()
        self.assertEqual(ids, [])
        self.assertEqual(audit["rerank"]["reason"], "context_length_exceeded")
        self.assertEqual(audit["rerank"]["oversized"], [1, 2, 3, 4])
        self.assertEqual(len(self.calls), 2)

    async def test_invalid_selection_blocks_automatic_matches_without_saving_private_content(self):
        for raw in ("[1]", '{"selected":[1],"selected":[2]}',
                    *[json.dumps(dict(selected=selector_choices("notes", picks)))
                      for picks in ([2, 2], [0], [5], [True], ["1"], [1, 2, 3, 4, 5])]):
            with self.subTest(raw=raw):
                self.reply.update(content=raw, wire={"thinking": "Do not retain"})
                ids, audit = await self.select()
                self.assertEqual(ids, [])
                self.assertEqual(audit["rerank"]["state"], "unavailable")
                self.assertNotIn("Do not retain", str(audit))
        self.reply.update(ok=False, code="connection_failed")
        ids, audit = await self.select()
        self.assertEqual(ids, [])
        self.assertEqual(audit["rerank"]["reason"], "connection_failed")

    async def test_all_selectors_require_complete_public_responses_before_admitting_positions(self):
        from ai_new.modules.agent.todos.private import _journal
        marker = "PRIVATE-ANSWER"
        answer = dict(ok=True, finish="stop", content=json.dumps(dict(selected=[])),
                      wire=dict(thinking=marker), usage=dict(prompt_tokens=12))
        broken = [
            (dict(answer, ok=None), "invalid_provider_response"),
            (dict(answer, ok="false"), "invalid_provider_response"),
            (dict(answer, ok=1), "invalid_provider_response"),
            (dict(answer, ok=False, code="offline"), "offline"),
            (dict(answer, finish=None), "incomplete_response"),
            (dict(answer, finish="length"), "incomplete_response"),
            (dict(answer, tool_calls={}), "incomplete_response"),
            (dict(answer, tool_calls=[{}]), "incomplete_response"),
            (dict(answer, content='{"selected":[],"selected":[1]}'), "invalid_json"),
            (dict(answer, content='{"selected":[],"explanation":"PRIVATE-ANSWER"}'), "invalid_selection"),
            (dict(answer, content=r'{"selected":["\u003cTHINK>PRIVATE-ANSWER"]}'), "invalid_selection"),
            (dict(answer, content=r'{"selected":["PRIVATE-ANSWER\ud800"]}'), "invalid_selection"),
        ]
        for kind in ("tools", "notes", "memory"):
            for self.reply, reason in broken:
                with self.subTest(kind=kind, reason=reason):
                    events, audit = [], {}
                    with _journal.record_recall(dict(recall_events=events)):
                        chosen = await _recall.select_recall(self.ctx, kind, "Review", [dict(description="A")], audit)
                    self.assertIsNone(chosen)
                    trace = audit["rerank"]
                    self.assertEqual((trace["state"], trace["reason"]), ("unavailable", reason))
                    self.assertNotIn("selected", trace)
                    self.assertNotIn(marker, str((audit, events)))
                    self.assertEqual(events, [dict(source=kind, state="failed", usage=dict(prompt_tokens=12))])
            self.reply = dict(answer, tool_calls=[], content='{"selected":[]}')
            audit = {}
            chosen = await _recall.select_recall(self.ctx, kind, "Review", [dict(description="A")], audit)
            self.assertEqual(chosen, [])
            self.assertEqual(audit["rerank"]["state"], "selected")
            self.assertNotIn(marker, str(audit))

    async def test_ranked_candidates_remain_optional_on_entry_and_selection_failure(self):
        ids, audit = await self.select(source="todo")
        self.assertEqual(ids, [], "A candidate bypassed the selector's empty answer")
        self.assertIn("delta cue", self.calls[-1][1]["messages"][0]["content"])
        self.assertNotIn("matches", audit)
        self.recall.candidates = 2
        self.reply["content"] = json.dumps(dict(selected=selector_choices("notes", [2])))
        ids, audit = await self.select()
        self.assertEqual([row["id"] for row in audit["shortlist"]], ["alpha", "beta"])
        self.assertEqual(ids, ["beta"])
        self.recall.candidates = 3
        self.reply["content"] = '{"selected":[]}'
        trace = dict(source="todo", query="Work")
        ids = await _recall.choose_notes(self.ctx, self.rows, trace, self.scores)
        self.assertEqual([row["id"] for row in trace["shortlist"]], ["alpha", "beta", "gamma"])
        self.assertEqual(ids, [])
        self.reply["content"] = json.dumps(dict(selected=selector_choices("notes", [2, 1])))
        ids = await _recall.choose_notes(self.ctx, self.rows, trace, self.scores)
        self.assertEqual([m["id"] for m in ids], ["beta", "alpha"])
        options = self.calls[-1][1]["response_format"]["json_schema"]["schema"]["properties"]
        self.assertEqual(options["selected"]["maxItems"], 3)
        self.reply = dict(ok=False, code="offline")
        ids, audit = await self.select(source="todo")
        self.assertEqual(ids, [])
        self.assertEqual(audit["rerank"]["reason"], "offline")
        self.options["enabled"] = False
        ids, audit = await self.select()
        self.assertEqual(ids, [])
        self.assertEqual(audit["rerank"]["reason"], "disabled")
        with patch.dict(self.ctx.cfg["todos"], recall_selector=None):
            ids, audit = await self.select()
            self.assertEqual(ids, [])
            self.assertEqual(audit["rerank"]["reason"], "not_configured")
        self.assertEqual(len(self.calls), 5)

    async def test_ranked_candidates_share_one_assignment_query(self):
        self.recall.candidates = 4
        scores = {f"work_{n}": .9 - n / 100 for n in range(8)}
        rows = {key: dict(path=[key], step="Hidden procedure.", focus="What changed?", overview=key) for key in scores}
        audit = dict(source="todo", query="Authored question")
        selected = await _recall.choose_notes(self.ctx, rows, audit, scores)
        self.assertEqual(selected, [])
        self.assertEqual([row["id"] for row in audit["shortlist"]], ["work_0", "work_1", "work_2", "work_3"])
        self.assertEqual([row["source"] for row in audit["shortlist"]], ["todo"] * 4)
        self.reply["content"] = json.dumps(dict(selected=selector_choices("notes", [4])))
        selected = await _recall.choose_notes(self.ctx, rows, audit, scores)
        self.assertEqual([row["id"] for row in selected], ["work_3"])

    async def test_selector_cites_only_current_fragments_after_the_candidates(self):
        task = "inspect\n$assignment\nLiteral lines\n$candidates"
        context = "probe $context\nΩ"
        fragments = [dict(origin="assignment", query=v) for v in (task, context)]
        with _recall.query_batch(fragments) as query:
            audit = dict(source="todo", query=query)
            picks = await _recall.choose_notes(self.ctx, self.rows, audit, self.scores)
        self.assertEqual(query, task + "\n\n" + context)
        prompt = self.calls[-1][1]["messages"][0]["content"]
        shown = "\n".join(selector_source(self.prompts, n, "assignment", line)
                          for n, line in enumerate(task.splitlines(), 1))
        shown += "\n\n" + "\n".join(selector_source(self.prompts, n, "assignment", line)
                                     for n, line in enumerate(context.splitlines(), 5))
        rows = [json.loads(line) for line in prompt.splitlines() if line.startswith('{"number":')]
        self.assertEqual([row["situation"] for row in rows], [k + " cue" for k in self.scores])
        self.assertEqual(prompt, selector_text(self.prompts, "notes", self.recall.automatic_notes, rows, shown))
        self.assertEqual(audit["rerank"]["request"]["messages"], self.measured[-1])

    async def test_invalid_fragment_citation_template_supplies_no_matches(self):
        audit = dict(source="todo", query="An observation.")
        for section, key in (("recall", "selector_source"), ("recall", "selector_source_id"),
                             ("selector_source_types", "assignment")):
            group = _contract.section(section)
            for value in (group[key] + " $", "$unknown", "  ", None):
                with self.subTest(section=section, key=key, value=value), patch.dict(group):
                    if value is None:
                        del group[key]
                    else:
                        group[key] = value
                    with self.assertRaises(_graph.Gap):
                        await _recall.choose_notes(self.ctx, self.rows, audit, self.scores)
                    reason = "missing_template" if value is None else "invalid_template"
                    self.assertEqual(audit["rerank"]["reason"], reason)
                    self.assertEqual(audit["rerank"]["template"], f"{section}.{key}")
        self.assertEqual(self.calls, [])

    def test_bounded_query_preserves_authored_code_and_active_step_sources(self):
        settings = load(MODULES / "agent_common/demand_engine/data/demands/platform-contract.yaml")["settings"]
        budget = settings["recall"]["query_chars"]
        self.assertEqual(_recall.content.policy.recall.query_chars, budget)
        values = [("goal", '{"status": "preserve the literal user input"}'),
                  ("context", "An earlier step"), ("step", "What changed in the plan?")]
        spans, text = [], ""
        for field, value in values:
            spans.append(dict(field=field, start=len(text), length=len(value)))
            text += value + "\n"
        parts = [dict(kind="input", length=len(text), number=3, authored=spans)]
        source = dict(step_method="nested", previous=4)
        reply = 'print({"key": "value"})'
        parts.append(dict(kind="done", length=len(reply), prefix=0, invocation="4/0"))
        fragments = _recall.triggers(dict(step_method="nested"), text, parts[:1])
        self.assertEqual([r["query"] for r in fragments], [v for _, v in values])
        self.assertEqual(_recall.triggers(source, text + reply, parts), [])
        self.assertEqual(_recall.content.bounded_fragments(fragments), fragments)
        long = [dict(r, query=r["query"] * budget) for r in fragments]
        with patch.object(_recall.content, "policy", _recall.policy):
            for size in (budget, budget // 2):
                self.recall.query_chars = size
                bounded = _recall.content.bounded_fragments(long)
                with _recall.query_batch(bounded) as query:
                    self.assertEqual(query, _recall._rerank.selector_query(bounded, {}))
                    self.assertEqual(len(query), size)
                self.assertEqual(len(bounded), len(long))
                for row, original in zip(bounded, fragments, strict=True):
                    self.assertTrue(row["excerpted"])
                    self.assertTrue(row["query"].startswith(original["query"]))
                    self.assertTrue(row["query"].endswith(original["query"]))
            self.recall.query_chars = 1
            tiny, = _recall.content.bounded_fragments(long)
            self.assertEqual(tiny["query"], values[0][1][:1])

    async def test_assignment_only_recall_does_not_infer_a_missing_goal(self):
        text = "STANDING-MARKER"
        frame = dict(input=text, previous=1, tools=[], received=[], results=[], history=[])
        parts = [dict(kind="input", length=len(text), prefix=0)]
        entry = dict(frame, previous=None)
        self.assertEqual(_recall.triggers(entry, text, parts), [dict(origin="assignment", query=text)])
        self.assertFalse(_recall.triggers(entry, text, [dict(parts[0], number=1)]))
        self.assertFalse(_recall.triggers(frame, text, parts))
        parts.append(dict(kind="done", invocation="1/0", length=6, prefix=0, authored_chars=0))
        fragments = _recall.triggers(frame, text + "copied", parts)
        self.assertFalse(fragments, "An empty authored return must not fall back to the standing assignment")
        turn = dict(practice_id=2)
        with _recall.query_batch(fragments) as query, patch.object(_recall, "dense_scores") as score:
            self.assertEqual(query, "")
            self.assertEqual(await _recall.select_note(self.ctx, {}, self.rows, frame, {}, source="todo"), [])
            self.assertEqual(await _recall.suggest_tools(self.ctx, {"alpha": {}}, query, turn), ([], None))
            self.assertEqual(await _recall.active_memory(self.ctx, {"practices": [{}]}, turn, query), [])
            score.assert_not_awaited()
        self.assertNotIn(text, str(turn))
        self.assertEqual(self.calls, [])

    def test_rejection_and_provider_retry_cannot_reopen_entry_recall(self):
        task = "Authored brief"
        parts = [dict(kind="input", length=len(task))]
        self.assertTrue(_recall.triggers({}, task, parts))
        for frame in (dict(diagnostic=dict(number=1, text="Rejected")), dict(previous=1),
                      dict(prepared_by="retry_prepare", events=[dict(event="block"), dict(event="retry_prepare")]),
                      dict(events=[dict(event="request"), dict(event="retry_request")])):
            with self.subTest(frame=frame):
                self.assertEqual(_recall.triggers(frame, task, parts), [])

    def test_assignment_fields_follow_the_configured_scope_and_order(self):
        fields = ["goal", "context", "constraints", "expected_output"]
        policy = _contract.input_policy()
        for frame, scope, names in (({}, "child", fields), (dict(step_method="m"), "step", [*fields, "step"]),
                                    (dict(reflection=True), "reflection", ["overview", "steps"])):
            text, spans = "", []
            for name in reversed(names):
                text += "WRAPPER-ONLY "
                spans.append(dict(field=name, start=len(text), length=len(name)))
                text += name
            parts = [dict(kind="input", number=1, length=len(text), authored=spans)]
            self.assertEqual(_recall.triggers(frame, text, parts), [dict(origin="assignment", query=n) for n in names])
            with patch.dict(policy["recall_assignment_fields"], {scope: names[-1:]}):
                self.assertEqual(_recall.triggers(frame, text, parts), [dict(origin="assignment", query=names[-1])])


def scripted_selection(name, payload):
    if name == "llm.input_size":
        return dict(ok=True, exact=False, capacity=8192, input_tokens=100)
    assert name == "llm.chat"
    spec = payload["response_format"]["json_schema"]
    fields = spec["schema"]["properties"]
    numbers = selector_numbers(fields)
    selected = selector_choices(spec["name"].removesuffix("_selection"), numbers[:fields["selected"]["maxItems"]])
    return dict(ok=True, finish="stop", content=json.dumps(dict(selected=selected)))


def offline_vectors(ctx, vector):
    """Exercise the registered retrieval paths with an in-memory index and an offline embedding service."""
    from pathlib import Path
    from ai_new.modules.agent_common.store.private._vectors import VectorIndex
    ctx.storage.vectors = lambda module, kind, identity, size: VectorIndex(Path(), kind, identity, size).detached()

    def send(payload):
        if payload["method"] == "GET":
            return dict(ok=True, text=json.dumps(dict(models=[dict(name="local", digest="fixture")])))
        batch = json.loads(payload["body"])["input"]
        return dict(ok=True, text=json.dumps(dict(embeddings=[vector(text) for text in batch])))

    return send


class TodoNoteTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        from ai_new.modules.agent_common.tools.private._registry import ToolRegistry
        bind_case(self)
        self.ctx = SimpleNamespace(storage=fixture_store(self), api=self, cfg={"todos": {"embedding_model": "local", "embedding_url": "http://127.0.0.1:11434/api/embed"}})
        self.ctx.tools = ToolRegistry(self.ctx)
        self.ctx.cfg["todos"]["recall_selector"] = dict(load(MODULES / "agent_common/config/data/pc-model.yaml")["todos"]["recall_selector"], backend="chat")

    def call(self, name, payload, caller=None):
        if name == "projects.workspace":
            self.assertEqual(payload, dict(id="demo", ticket="test", snapshot=True))
            return dict(snapshot=dict(scope="ticket", state="empty", files=[]))
        if name == "codec.digest":
            return {"hex": "fixture"}
        if name == "clock.now":
            return {"ts": 1}
        if name == "codec.json_decode":
            return {"value": json.loads(payload["text"])}
        if name == "codec.json_encode":
            return {"text": json.dumps(payload["value"])}
        self.fail(name)

    async def acall(self, name, payload, caller=None):
        if payload.get("local_only"):
            return scripted_selection(name, payload)
        self.assertEqual(name, "llm.input_size")
        return dict(ok=True, exact=False)

    async def test_empty_inventory_only_excludes_automatic_candidates(self):
        key = "tools.ticket_read_doc"
        rows = {key: dict(path=["Read"], overview="Existing files", step="Read", focus="Which file?", tree=[])}
        catalog = {name: dict(name=name) for name in ("checklist", "ticket_read_doc")}
        with patch.object(_recall.checklists, "snapshot", side_effect=lambda _: (None, dict(rows))), \
                patch.object(_recall.checklists, "revision", return_value="rev"), \
                patch.object(_recall, "dense_scores", return_value={key: .6}):
            for turn in ({}, dict(file_count=1), dict(file_count=0, file_error="unavailable")):
                self.assertTrue(await _recall.recall_notes(self.ctx, catalog, {}, turn, query="read"))
                self.assertNotIn("ticket_read_doc", _recall.automatic_exclusions(turn, True, "tools"))
            empty = dict(file_count=0)
            self.assertFalse(await _recall.recall_notes(self.ctx, catalog, {}, empty, query="read"))
            self.assertIn("ticket_read_doc", _recall.automatic_exclusions(empty, True, "tools"))

    def test_ticket_note_receipt_keeps_the_public_result_only(self):
        result = dict(ok=True, note="note", history_count=1, project="p", ticket="t")
        raw = dict(result, effects=[dict(kind="update", path="private")],
                   applied=[dict(ok=True, written=True, path="internal")])
        text = _recall.observation(self.ctx, dict(name="ticket_note"), raw, True)
        self.assertEqual(json.loads(text), result)
        self.assertIn("effects", raw)

    async def test_nested_batch_has_no_extra_model_calls(self):
        from ai_new.modules.agent_common.llm import _resident_counts
        self.ctx.resident_counts = _resident_counts
        self.ctx.cfg["llm"] = dict(base_url="http://localhost:11434/v1")
        self.ctx.runtime = SimpleNamespace(cancelled=lambda *_: False)
        rec = dict(id="test", ticket="test", project="demo", meta=dict(request="root", llm_profile="default"),
                   messages=[])
        catalog = {"checklist": dict(name="checklist", **load(MODULES / "agent/todos/data/builtins.yaml")["checklist"])}
        responses = iter([
            dict(todos=[assignment("first")], following=[dict(assignment("second"), receive=[1])]),
            dict(todos=[assignment("nested")]),
            "nested result", "first result", "second result", "final result",
        ])
        requests = []
        send = offline_vectors(self.ctx, lambda text: [1, 0])

        async def simulate(name, payload, caller=None):
            if name == "net.request":
                return send(payload)
            if payload.get("local_only"):
                return scripted_selection(name, payload)
            if name == "llm.input_size":
                return dict(ok=True, exact=False)
            self.assertEqual(name, "llm.chat")
            requests.append(payload["messages"])
            plan = next(responses)
            self.assertNotIn("response_format", payload)
            self.assertTrue(payload["tools"])
            return native_reply(plan)

        rows = {"method": dict(path=["Method"], step="Hidden procedure.", focus="What changed?", overview="Use this if helpful.")}
        search = _recall.active_memory

        async def partial_index(ctx, rec, turn, *args, **kwargs):
            matches = await search(ctx, rec, turn, *args, **kwargs)
            if turn["practice_id"] == 2:
                turn["memory_lookup"]["cache"] = dict(pending_ranges=7)
                return []
            return matches

        with (
            patch.object(_recall, "active_memory", partial_index),
            patch.object(self, "acall", simulate),
            patch.object(_execute.practice, "available", AsyncMock(return_value=catalog)),
            patch.object(_execute, "ticket"),
            patch.object(_execute.journal.Writer, "record"),
            patch.object(_execute.journal, "Session", side_effect=lambda ctx, row: SessionRecord(_execute.deepcopy(row))),
            patch.object(_execute, "checkpoint", side_effect=lambda ctx, path, old, new: new),
            patch.object(_execute, "demand", AsyncMock()),
            patch.object(_context, "status", AsyncMock(return_value=dict(capacity_tokens=8192))),
            patch.object(_context, "archive", side_effect=lambda ctx, text: text),
            patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref),
            patch.object(_recall.checklists, "snapshot", return_value=(None, rows)),
            patch.object(_recall.checklists, "revision", return_value="abc"),
            patch.object(_recall, "query_embedding", wraps=_recall.query_embedding) as embed,
        ):
            final = (await _execute.run_serial(self.ctx, dict(path="test"), rec, {}))["rec"]
        self.assertNotIn("recovery", final["meta"])
        self.assertEqual(len(requests), 6)
        self.assertEqual(final["stack"], [])
        self.assertEqual([t["input_kind"] for t in final["practices"]],
                         ["user", "child", "child", "resume", "child", "resume"])
        queries = ["root", *("\n\n".join(assignment(name).values()) for name in ("first", "nested", "second"))]
        self.assertEqual([c.args[1] for c in embed.await_args_list if c.args[2] == "checklists"], queries)
        self.assertEqual([c.args[1] for c in embed.await_args_list if c.args[2] == ["demo", "test", "test"]], queries[1:])
        for index in (0, 1, 2, 4):
            lookup = final["practices"][index]["memory_lookup"]
            self.assertFalse(lookup.get("error") or lookup.get("vector_error"))
        self.assertTrue(all(pair[1]["content"].count(prompt("recall.notes")) == 1 for pair in requests))
        self.assertEqual([i for i, pair in enumerate(requests)
                          if prompt("system.state.root") in pair[0]["content"]], [0, 5])
        notice = prompt("recall.pending_ranges", count=7)
        self.assertFalse(final["practices"][1]["memory_lookup"]["shown"])
        self.assertEqual([i for i, pair in enumerate(requests) if notice in pair[1]["content"]], [1, 3])
        for entry, index in ((1, 3), (0, 5)):
            for key in ("memory_lookup", "tool_lookup", "note_lookup"):
                self.assertNotIn(key, final["practices"][index])
            self.assertEqual(requests[index][1], requests[entry][1])
            self.assertIn(prompt("recall.ranked"), requests[index][1]["content"])
            self.assertEqual(requests[index][-1]["role"], "tool")
        self.assertIn("nested result", requests[3][-1]["content"])
        self.assertIn("first result", requests[4][1]["content"])
        self.assertIn("second result", requests[5][-1]["content"])
        self.assertEqual([m["content"] for m in final["messages"]], ["final result"])

        # Exercise archived trailing Notes without asking for another selection.
        from copy import deepcopy
        from ai_new.modules.agent.todos.private import _inputs
        messages = deepcopy(requests[5])
        mapping = deepcopy(final["practices"][5]["input_map"])
        note = mapping["parts"].pop()
        self.assertEqual(note["kind"], "checklist_notes")
        suffix = messages[1]["content"][-note["length"]:]
        messages[1]["content"] = messages[1]["content"][:-note["length"]]
        mapping["message_parts"]["messages.1.user"] = mapping["parts"]
        mapping["message_parts"][f"messages.{len(messages)}.user"] = [note]
        messages.append(dict(role="user", content=suffix))
        with self.assertRaisesRegex(ValueError, re.escape(prompt("input_errors.checklist"))):
            _inputs.check(messages, mapping, "native")
        recorded = dict(messages=deepcopy(messages))
        _inputs.check(messages, mapping, "native", recorded=recorded)
        messages[1]["content"] = messages[1]["content"].swapcase()
        with self.assertRaisesRegex(ValueError, re.escape(prompt("input_errors.checklist"))):
            _inputs.check(messages, mapping, "native", recorded=recorded)

    async def prepare(self, frame, kind, local, *, catalog=None, capacity=8192):
        self.ctx.cfg["llm"] = dict(base_url=local if isinstance(local, str) else "http://localhost:11434/v1" if local else "")
        frame["state"] = "preparing"
        turn = dict(practice_id=7, input_kind=kind)
        rec = dict(id="test", project="demo", ticket="test", meta={}, sources={}, practices=[], todos=[])
        if previous := frame.get("previous"):
            frame.setdefault("todo_id", f"todo-{previous}")
            turn.update(todo=_frames.todo_identity(frame), previous_in_frame=previous)
            rec["practices"].append(dict(practice_id=previous, todo=turn["todo"]))
        with patch.object(_execute.practice, "available", AsyncMock(return_value=catalog or {})):
            session = await _execute.environment(self.ctx, rec, {}, turn["practice_id"], frame)
        with patch.object(_context, "status", AsyncMock(return_value=dict(capacity_tokens=capacity))), \
                patch.object(_context, "archive", side_effect=lambda ctx, text: text):
            request = await _execute.prepare(self.ctx, rec, turn, frame, session)
        system, task = request["messages"]
        mapping = turn["input_map"]
        self.assertEqual(mapping["system_ends"][-1], len(system["content"]))
        self.assertEqual(mapping["system_order"], ["base", "rules", "tools", "notes", "state", "guidance"])
        ends = mapping["system_ends"]
        self.assertIn(prompt("system.tools.search", names=""), system["content"][ends[1]:ends[2]])
        state = system["content"][ends[3]:ends[4]]
        base = prompt("system.base.always")
        if capacity:
            window = prompt("system.base.window_note", capacity=capacity)
            self.assertEqual(system["content"].count(window), 1)
            base += "\n" + window
        else:
            self.assertNotRegex(system["content"], prompt_pattern("system.base.window_note"))
        root = prompt("system.state.root")
        if frame.get("caller"):
            position = int(frame["path"].split("/")[-1]) + 1
            self.assertIn(prompt("system.state.child", position=position, caller=frame["caller"],
                                 received=len(frame.get("received", []))), state)
            self.assertNotIn(root, state)
        else:
            self.assertIn(root, state)
            self.assertNotRegex(state, prompt_pattern("system.state.child"))
        self.assertNotIn("Input prepared at", system["content"])
        self.assertNotIn("[Decision]", system["content"][ends[4]:])
        self.assertEqual(sum(p["length"] for p in mapping["parts"]), len(task["content"]))
        self.assertNotIn("response_format",request)
        self.assertNotIn("tool_choice",request)
        background = system["content"][:ends[0]]
        self.assertEqual(background.strip(), base.strip())
        decision = system["content"][ends[0]:ends[1]]
        for rule in ("organize", "batch", "native", "reply"):
            self.assertEqual(decision.count(prompt(f"system.rules.{rule}")), 1, rule)
        for phrase in ("Meaning develops", "Memory retrieval", "Matched tools", "[Current practice"):
            self.assertNotIn(phrase, system["content"])
        todo = next(t["function"] for t in request["tools"] if t["function"]["name"] == "todo")
        self.assertIn(builtin("todo")["desc"], todo["description"])
        self.assertNotIn("starts empty", background)
        self.assertNotIn("not for a single lookup", background)
        self.assertNotIn("ignore it for ordinary conversation", system["content"])
        self.assertNotIn("Shell is named exec.", system["content"])
        self.assertNotIn("Emit one native call per turn", system["content"])
        for marker in ("additionalProperties", "[Response format]", "here=true", "todo.tools"):
            self.assertNotIn(marker, system["content"])
        return request, rec["sources"]["input/7"]

    async def test_root_request_has_source_without_copying_schemas_into_background(self):
        text = "Read the file.\nPreserve this input."
        menus = []
        for local in (True, False, "https://api.deepseek.com/anthropic"):
            request, raw = await self.prepare(_frames.create(dict(input=text, tools=[])), "user", local)
            self.assertEqual(raw, text)
            task = request["messages"][1]
            self.assertEqual(task["role"], "user")
            self.assertEqual(task["content"].split(prompt("receipt.snapshot", number=7))[0],
                             prompt("user.input", origin=prompt("user.root"), text=text) + "\n\n")
            functions = {t["function"]["name"]:t["function"] for t in request["tools"]}
            self.assertEqual([t["function"]["name"] for t in request["tools"]], ["todo", "means", "memory"])
            menus.append(request["tools"])
            self.assertIsNotNone(_format.envelope_error('done({"input":"x"})', request["tools"]))
            for literal in ('Explain done({"input":"x"})', 'read()', 'Text only', '```done({"input":"x"})```'):
                self.assertIsNone(_format.envelope_error(literal, request["tools"]))
            params = functions["todo"]["parameters"]["properties"]
            self.assertEqual(set(params), {*assignment("Inspect"), "receive", "handoff"})
            fields = params
            self.assertTrue(all(f.get("description") for f in fields.values()))
            for field, schema in fields.items():
                self.assertEqual(schema["description"], builtin("todo", field)["desc"], field)
            system = request["messages"][0]["content"]
            self.assertIn(prompt("system.rules.batch"), system)
            self.assertIn(prompt("system.rules.native"), system)
            self.assertNotIn("ticket_close", system)
            self.assertNotIn(prompt("project_command.workspace_files"), system)
            for fn in functions.values():
                self.assertNotIn(fn["description"], system)
        for menu in menus[1:]:
            self.assertEqual(menu, menus[0])
        unknown, _ = await self.prepare(_frames.create(dict(input=text, tools=[])), "user", False, capacity=None)
        self.assertEqual(unknown["tools"], menus[0])

    def test_checklist_slot_identity_and_schema_prefix(self):
        from copy import deepcopy
        from ai_new.modules.agent.todos.private import _inputs
        spec = dict(name="checklist", **load(MODULES / "agent/todos/data/builtins.yaml")["checklist"])
        matches = [dict(id=key, revision=revision) for key, revision in
                   [("a", "old"), ("b", "new"), ("a", "old"), ("a", "later")]]
        _context.number_notes(matches)
        bindings = _context.note_bindings(matches)
        self.assertEqual([m["index"] for m in matches], [1, 2, 1, 3])
        receipt_hits = [dict(id="listed", revision="shown")]
        menu = _schema.disclose(spec, bindings=bindings, hits=receipt_hits, explicit=True)
        params = {p["name"]: p for p in menu["params"]}
        self.assertEqual(params["index"]["enum"], [1, 2, 3])
        self.assertLess(list(params).index("index"), list(params).index("checklist_id"))
        for encode in (_schema.signatures, _schema.native_signatures):
            tools = encode([menu])
            params = tools[0]["function"]["parameters"]
            for channel in (params, _schema.expand(params)):
                _inputs.check_method_selectors(channel, [1, 2, 3], receipt_hits)
                changed = deepcopy(channel)
                for fields in [changed, *changed["anyOf"]]:
                    fields["properties"].get("checklist_id", {}).pop("enum", None)
                with self.assertRaisesRegex(ValueError, re.escape(prompt("input_errors.checklist"))):
                    _inputs.check_method_selectors(changed, [1, 2, 3], receipt_hits)
                for action in ("run", "open"):
                    variants = [f for f in channel["anyOf"] if f["properties"]["action"]["enum"] == [action]]
                    expected = [set()] if action == "open" else [set(assignment("Read"))]
                    self.assertEqual(len(variants), 2 + int(action == "open"))
                    for selector, excluded in (("index", "checklist_id"), ("checklist_id", "index")):
                        selected = [f for f in variants if selector in f["properties"]]
                        required = {"action", selector}
                        self.assertCountEqual([set(f["required"]) for f in selected], [required | keys for keys in expected])
                        for form in selected:
                            self.assertNotIn(excluded, form["properties"])
                            self.assertEqual(set(form["properties"]), set(form["required"]))
                            field = {**channel["properties"][selector], **form["properties"][selector]}
                            self.assertEqual(field["enum"], [1, 2, 3] if selector == "index" else ["listed"])
                            if encode is _schema.native_signatures and channel is params:
                                self.assertNotIn("enum", form["properties"][selector])
            with patch.dict(_contract.section("requirements"), by_id="KNOWN_ONLY $forms"):
                pending = _schema.required_forms(["checklist.run"], {"checklist": menu})
                choices, alternate = pending.split("KNOWN_ONLY ")
                self.assertIn("checklist(action='run', index=1|2|3, goal, context, constraints, expected_output)", choices)
                self.assertNotIn("assignment=", pending)
                self.assertNotIn("checklist(action='run', checklist_id", choices)
                self.assertIn("checklist(action='run', checklist_id", alternate)
                self.assertIn("checklist(action='open', index=1|2|3)", _schema.synopsis(menu, "open"))
        browse = _schema.disclose(spec)
        self.assertEqual(set(_schema.actions(browse)), {"list", "open"})
        self.assertNotIn("checklist_id", _schema.native_signatures([browse])[0]["function"]["parameters"]["properties"])
        retry = _contract.section("retry_confirmation")
        confirmed = dict(browse, confirm_retry=retry["name"])
        retained = _schema.native_signatures([confirmed])[0]["function"]["parameters"]
        self.assertEqual(retained["properties"][retry["name"]]["type"], retry["type"])
        _inputs.check_method_selectors(retained, [], [])
        retained["properties"][retry["name"]]["type"] = "string"
        with self.assertRaises(ValueError):
            _inputs.check_method_selectors(retained, [], [])
        restricted = _schema.disclose(spec, bindings=bindings, explicit=True)
        self.assertNotIn("checklist_id", _schema.native_signatures([restricted])[0]["function"]["parameters"]["properties"])
        self.assertNotIn("index", _schema.signatures([spec])[0]["function"]["parameters"]["properties"])
        state = dict(checklist_choices=bindings)
        turn = dict(input_map=dict(state=state))
        call = dict(name="checklist", arguments=dict(action="open", index=1))
        matches.reverse()
        self.assertEqual(_execute.bind_checklist(call, turn)["arguments"],
                         dict(action="open", checklist_id="a", revision="old"))
        for fields in (dict(index=True), dict(index=4), dict(index=1, path=["other"])):
            with self.assertRaises(_graph.Gap):
                _execute.bind_checklist(dict(name="checklist", arguments=dict(action="open", **fields)), turn)
        for action in ("open", "run"):
            task = assignment("Read") if action == "run" else {}
            direct = dict(name="checklist", arguments=dict(action=action, checklist_id="b", **task))
            with self.assertRaises(_graph.Gap):
                _execute.bind_checklist(direct, turn)
            with self.assertRaises(_graph.Gap):
                _execute.bind_checklist(direct, {})
            receipt_turn = dict(input_map=dict(state=dict(checklist_search_hits=[dict(id="b", revision="new")])))
            bound = _execute.bind_checklist(direct, receipt_turn)
            self.assertEqual(bound["arguments"], dict(direct["arguments"], revision="new"))
            self.assertNotIn("revision", direct["arguments"], "Binding must preserve the submitted call")
            for fields in (dict(path=["other"]), dict(revision="conflict")):
                invalid = dict(direct, arguments=dict(direct["arguments"], **fields))
                with self.assertRaises(_graph.Gap) as rejection:
                    _execute.bind_checklist(invalid, receipt_turn)
                self.assertEqual(str(rejection.exception), prompt("recall.conflicting_revision"))
        receipt = dict(invocation="1/0", ref=dict(chars=40), checklist_hits={"b": "shown"})
        part = dict(kind="result", invocation="1/0", length=43, prefix=3)
        mapped = dict(parts=[], message_parts={"messages.3.tool": [part]})
        hits = _recall.visible_checklist_hits({}, [receipt], mapped)
        self.assertEqual(hits, [dict(invocation="1/0", id="b", revision="shown")])
        explicit = dict(input_map=dict(state=dict(checklist_search_hits=hits)))
        self.assertEqual(_execute.bind_checklist(direct, explicit)["arguments"]["revision"], "shown")
        with self.assertRaises(_graph.Gap):
            _execute.bind_checklist(call, explicit)
        with self.assertRaises(_graph.Gap):
            ambiguous = hits + [dict(id="b", revision="different")]
            _execute.bind_checklist(direct, dict(input_map=dict(state=dict(state, checklist_search_hits=ambiguous))))
        for hidden in ([], [dict(kind="pointer", original=part)], [dict(part, archived=True)],
                       [dict(part, prefix=43)], [dict(part, length=42)], [dict(part, invocation="1/1")]):
            self.assertEqual(_recall.visible_checklist_hits({}, [receipt], dict(parts=hidden)), [])
        offered = {k: dict(name=k) for k in ("fresh", "exec", "b", "a", "checklist")}
        prior = ["exec", "a", "retired", "checklist", "b"]
        order = _schema.ordered(offered, ["exec"], prior)
        self.assertEqual([op["name"] for op in order], ["exec", "a", "checklist", "b", "fresh"])

    async def test_missing_checklist_index_describes_the_available_forms(self):
        from _prompt_fixture import MODULES, load
        checklist = load(MODULES / "agent/todos/data/builtins.yaml")["checklist"]
        tools = _schema.signatures([dict(name="checklist", **checklist)])
        args = dict(action="read", checklist_id="practice.pages", revision="1234567890abcdef")
        call = dict(function=dict(name="checklist", arguments=args))
        with self.assertRaises(_graph.Gap) as rejected:
            _format.parse_native([call], tools, {})
        for phrase in ("call[1].checklist.arguments.step_index", prompt("argument_help.checklist.step_index")):
            self.assertIn(phrase, str(rejected.exception))
        self.assertEqual(args["action"], "read")
        args["step_index"] = 0
        self.assertEqual(_format.parse_native([call], tools, {})[0]["arguments"], args)

    async def test_blank_handoff_feedback_does_not_supply_constraints(self):
        tools = _schema.signatures(_recall.controls())
        for blank in ("", "   "):
            data = dict(goal="Review", context="The workspace", constraints=blank, expected_output="Findings")
            call = dict(function=dict(name="todo", arguments=data))
            with self.assertRaises(_graph.Gap) as rejected:
                _format.parse_native([call], tools, {})
            self.assertIn("arguments.constraints", str(rejected.exception))
            self.assertIn(builtin("todo", "constraints")["desc"], str(rejected.exception))
            self.assertEqual(data["constraints"], blank)
        data.update(goal="", constraints="Limited scope")
        with self.assertRaises(_graph.Gap) as raised:
            _format.parse_native([call], tools, {})
        self.assertNotIn(builtin("todo", "constraints")["desc"], str(raised.exception))

    async def test_rejected_todo_reaches_retry_intact_without_private_fields(self):
        frame = _frames.create(dict(input="Task", tools=[]))
        _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=6)
        request = dict(tools=_schema.signatures(_recall.controls()))
        turn = dict(practice_id=6)
        rec = dict(stack=[frame], in_flight=turn, meta=dict(successful=[]))
        supplied = dict(goal="Read source", context="The project workspace.", expected_output="A report.", receive=[])
        raw = json.dumps(supplied, indent=2)
        response = dict(finish="tool_calls", content="Not an argument", reasoning_content="Private reasoning",
                        tool_calls=[dict(id="hidden-id", thinking="Hidden", function=dict(
                            name="todo", arguments=raw, reasoning_content="Hidden"))])
        _execute.interpret(self.ctx, rec, turn, response, request)
        self.assertEqual(turn["status"], "rejected")
        self.assertIn("call[1].todo.arguments.constraints", turn["error"])
        self.assertIn(builtin("todo", "constraints")["desc"], turn["error"])
        self.assertNotIn("batch", frame)
        self.assertFalse(frame["tools"])
        retry, original = await self.prepare(frame, "retry", True)
        text = retry["messages"][1]["content"]
        reason = prompt("decision_text.practice", number=6, reason=turn["error"])
        submission = json.dumps([dict(name="todo", arguments=raw)], separators=(",", ":"))
        for body in (text, original):
            self.assertIn(prompt("user.rejection", number=6, reason=reason), body)
            self.assertIn(prompt("user.submitted", submission=submission), body)
            self.assertNotIn("Hidden", body)
            self.assertNotIn("Private reasoning", body)
            self.assertNotIn("Not an argument", body)
            self.assertNotIn("hidden-id", body)
        self.assertNotIn('"constraints":', text)
        full, parts = _frames.assemble(self.ctx, frame)
        self.assertEqual(_recall.triggers(dict(frame, previous=1), full, parts), [])
        self.assertEqual([part["kind"] for part in parts], ["input", "diagnostic", "diagnostic"])
        self.assertTrue(parts[-1].get("submitted"))
        next_turn = rec["in_flight"] = dict(practice_id=7)
        fixed = dict(supplied, constraints="No network")
        _execute.interpret(self.ctx, rec, next_turn, native_reply(dict(todos=[fixed])), retry)
        self.assertEqual(frame["state"], "children")
        self.assertNotIn("diagnostic", frame)
        self.assertEqual(len(frame["batch"]), 1)
        self.assertIn("No network", frame["batch"][0]["input"])

    async def test_provider_parse_failure_survives_the_demand_and_window(self):
        frame = _frames.create(dict(input="Read the source", tools=[]))
        _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=6)
        turn = dict(practice_id=6)
        rec = dict(stack=[frame], in_flight=turn, meta=dict(successful=[]))
        error = 'error parsing tool call: {"name":"search","arguments":{"input":"unterminated'
        result = dict(ok=False, code="ollama_tool_parse", error=error)
        with patch.object(self, "acall", AsyncMock(return_value=result)):
            failed = await _contract.run("todo-infer", dict(messages=[dict(role="user", content=frame["input"])],
                                                             tools=_schema.native_signatures(_recall.controls())))
        self.assertEqual(failed["code"], "ollama_tool_parse")
        _execute.interpret(self.ctx, rec, turn, failed, dict(tools=[]))
        self.assertEqual(turn["status"], "rejected")
        request, _ = await self.prepare(frame, "retry", True)
        text = request["messages"][1]["content"]
        self.assertIn(frame["input"], text)
        self.assertIn(prompt("user.provider_rejection", number=6, reason=prompt("rejection.parse_failure")), text)
        self.assertIn(prompt("user.provider_input", error=error), text)
        self.assertEqual(text.count(error), 1)
        self.assertFalse(frame["tools"])

    async def test_oversized_rejected_call_keeps_the_error_and_an_exact_archive_location(self):
        frame = _frames.create(dict(input="Read here", tools=[]))
        _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=6)
        turn = dict(practice_id=6)
        rec = dict(stack=[frame], in_flight=turn, meta=dict(successful=[]))
        args = dict(context="source " * 30000, goal="Read", expected_output="Report")
        response = native_reply(dict(here=[dict(name="todo", arguments=args)]))
        _execute.interpret(self.ctx, rec, turn, response, dict(tools=_schema.signatures(_recall.controls())))
        request, full = await self.prepare(frame, "retry", True)
        visible = request["messages"][1]["content"]
        self.assertIn(frame["input"], visible)
        self.assertIn("call[1].todo.arguments.constraints", visible)
        reason = prompt("decision_text.practice", number=6, reason=turn["error"])
        self.assertIn(prompt("user.rejection", number=6, reason=reason), visible)
        self.assertNotIn(args["context"], visible)
        self.assertIn(args["context"], full)
        submission = json.dumps([dict(name="todo", arguments=args)], separators=(",", ":"))
        offset = full.index("\n" + prompt("user.submitted", submission=submission))
        label = prompt("notice.reference", origin=prompt("notice.submitted", number=6), start=offset)
        self.assertRegex(visible, prompt_pattern("recall.pointer_unavailable", label=label))

    async def test_deepseek_detached_receipts_are_not_unsigned_native_calls(self):
        from ai_new.modules.agent_common.llm.private import _client
        frame = _frames.create(dict(input="Read.", tools=[]))
        frame.update(previous=2, local_owner=2, submissions=[dict(number=2, ids=["", "", ""], content="", assignments=[])])
        queries = ["lookup-0", "lookup-1", "long-query" * 500]
        sources = {}
        with patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref), \
                patch.object(_context, "archive", side_effect=lambda ctx, text: text):
            for slot, query in enumerate(queries):
                frame["tools"].append(dict(name="means", arguments=dict(collection="manual", query=query)))
                _, _, invocation = _frames.dispatch(frame)
                _frames.receive(self.ctx, frame, invocation, "means", "same observation", 2, True, sources=sources)
                receipt = frame["results"][-1]
                receipt["detail"] = "Guidance" if slot == 1 else ""
                if receipt["detail"]:
                    receipt["header"] += "\n" + receipt["detail"]
            _frames.transition(frame, "assembled")
            reader = load(MODULES / "agent/todos/data/builtins.yaml")["context"]
            request, _ = await self.prepare(frame, "resume", _client.DEEPSEEK,
                                            catalog={"context": dict(reader, name="context")})
            source = frame["results"][-1]["argument_source"]
            args = dict(action="read", source=source)
            pages = []
            while True:
                _format.parse_native([dict(function=dict(name="context", arguments=args))], request["tools"], {})
                page = await _context.operate(self.ctx, args, dict(sources=sources))
                pages.append(page["text"])
                if page["next_offset"] is None:
                    break
                self.assertGreater(page["next_offset"], args.get("offset", 0))
                args["offset"] = page["next_offset"]
            self.assertEqual(json.loads("".join(pages)), frame["tools"][-1]["arguments"])
        wire = _client.messages_payload(dict(request, model="fixture", stream=True), json.loads)
        self.assertEqual([m["role"] for m in wire["messages"]], ["user"])
        body = wire["messages"][0]["content"]
        self.assertLess(body.index("Read."), body.index("same observation"))
        for receipt in frame["results"]:
            self.assertIn(receipt["header"] + "\nsame observation", body)
        for value in ("Read.", "Guidance", "lookup-0", "lookup-1"):
            self.assertEqual(body.count(value), 1)
        self.assertNotIn(queries[-1], body)
        self.assertIn(source, body)
        self.assertIn("context", [tool["name"] for tool in wire["tools"]])

    async def test_practice_state_follows_shared_prefix_even_when_results_arrive(self):
        frame = _frames.create(dict(input="Read.", tools=[]))
        first, _ = await self.prepare(frame, "user", True)
        frame = _frames.create(dict(input="Read.", tools=[]))
        frame["history"] = [dict(owner=2, returns=[dict(number=3, invocation="2/0", ref="Receipt")])]
        with patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref):
            resumed, _ = await self.prepare(frame, "resume", True)
        state = prompt("system.state.root")
        before = first["messages"][0]["content"].split(state, 1)[0]
        after = resumed["messages"][0]["content"].split(state, 1)[0]
        self.assertEqual(before, after)
        self.assertRegex(before, prompt_pattern("system.tools.search"))
        self.assertEqual([t["function"]["name"] for t in first["tools"]], [t["function"]["name"] for t in resumed["tools"]])
        self.assertNotIn("Receipt", first["messages"][1]["content"])
        self.assertIn("Receipt", resumed["messages"][1]["content"])
        initial = prompt("user.input", origin=prompt("user.root"), text="Read.")
        self.assertTrue(first["messages"][1]["content"].startswith(initial))
        self.assertTrue(resumed["messages"][1]["content"].startswith(initial))

    def test_root_todo_goal_is_the_user_message_that_opened_it(self):
        rec = dict(meta=dict(practice_seq=3))
        first = _frames.create(dict(input="Write the CSV file.", tools=[]))
        turn = _execute.new_turn(rec, first)
        self.assertEqual(turn["todo"], dict(id="todo-4", parent=None, role="root",
                                            goal="Write the CSV file.", index=1))
        rec["meta"]["practice_seq"] = 4
        same = _execute.new_turn(rec, first)
        self.assertEqual(same["todo"]["id"], "todo-4")
        self.assertEqual(same["todo"]["goal"], "Write the CSV file.")
        rec["meta"]["practice_seq"] = 6
        second = _frames.create(dict(input="Now publish the table.", tools=[]))
        follow = _execute.new_turn(rec, second)
        self.assertEqual(follow["todo"], dict(id="todo-7", parent=None, role="root",
                                              goal="Now publish the table.", index=1))

    async def test_repeated_output_does_not_displace_assignment(self):
        task = "Read the original task. " * 35
        frame = _frames.create(dict(input=task, tools=[]))
        frame.update(caller=4, path="4/0", previous=6)
        last = dict(practice_id=6, messages=[dict(content="repeated operation " * 300)],
                    usage=dict(completion_tokens=8170))
        frame["diagnostic"] = _execute.rejection(last, prompt("diagnostics.length"), truncated=True)
        request, _ = await self.prepare(frame, "retry", True)
        system, user = request["messages"]
        origin = prompt("user.child")
        self.assertTrue(user["content"].startswith(prompt("user.input", origin=origin, text=task)))
        self.assertIn(prompt("rejection.truncated", copies=300, size=len("repeated operation ")), user["content"])
        self.assertNotRegex(user["content"], prompt_pattern("recall.pointer"))
        self.assertNotRegex(user["content"], prompt_pattern("recall.assignment_source"))

    async def test_receipts_share_remaining_space_after_the_prefix_and_output_reserve(self):
        settings = load(MODULES / "agent_common/demand_engine/data/demands/platform-contract.yaml")["settings"]["context"]
        capacity = 16384
        reserve = min(settings["output_reserve"], capacity // settings["reserve_divisor"])
        system, goal, header = "System", "Compare reports.", "Header"
        room = capacity - reserve - len(system + goal + header * 2)
        share = room // settings["receipt_divisor"]
        small = "a" * (share // 3)
        large = "b" * (share - len(small))

        async def measure(name, payload, caller=None):
            self.assertEqual(name, "llm.input_size")
            used = sum(len(m["content"]) for m in payload["messages"])
            return dict(ok=True, exact=True, capacity=capacity, input_tokens=used)

        for padding in ("", "x" * settings["receipt_divisor"]):
            task = goal + padding
            parts = [dict(kind="input", length=len(task))]
            for slot, body in enumerate((small, large)):
                parts.append(dict(kind="result", name="exec", number=6, invocation=f"6/{slot}", slot=slot,
                                  length=len(header + body), prefix=len(header), ok=True))
            focus = dict(first=7, previous=6, text=task + header + small + header + large, parts=parts,
                         calls=[], receipts=[dict(name="exec", ref=dict(chars=len(b))) for b in (small, large)])
            with patch.object(self, "acall", measure):
                messages = await _context.fit(self.ctx, dict(capacity_tokens=capacity), focus, {}, system, [])
            content = messages[-1]["content"]
            self.assertIn(task, content)
            self.assertIn(small, content)
            self.assertEqual(large in content, not padding, "A longer prefix must reduce the shared batch budget")

    async def test_oversized_receipt_does_not_displace_a_short_assignment(self):
        task = "Read the original task. " * 12
        body = "12345" * 105000
        label = prompt("notice.result", value=1, item_name="memory", status=prompt("receipt.returned"),
                       id="6/0", target="")
        omitted = prompt("recall.pointer_unavailable", label=label, chars=len(body))
        for tools in ([], [dict(builtin("exec"), name="exec")]):
            with self.subTest(exec_available=bool(tools)):
                focus = dict(first=7, text=task + body, calls=[], receipts=[dict(name="memory", ref=dict(chars=len(body)))],
                             parts=[dict(kind="input", length=len(task)),
                                    dict(kind="result", name="memory", number=6, invocation="6/0",
                                         length=len(body), slot=0, ok=True)])
                turn, renders = {}, []

                def render(visible, has_file):
                    renders.append(has_file)
                    return "System"

                with patch.object(_context._workspace, "write_excerpt", side_effect=_graph.Gap("Disk unavailable")) as write:
                    system, user = await _context.fit(self.ctx, dict(capacity_tokens=16384), focus, turn,
                                                      "", tools, render=render)
                self.assertEqual(write.call_count, int(bool(tools)))
                self.assertEqual(renders, [True, False] if tools else [False],
                                 "A failed workspace write must remove the file binding before rendering again")
                self.assertEqual(system["content"], "System")
                self.assertIn(prompt("recall.overflow_unavailable"), user["content"])
                self.assertEqual(user["content"], "\n\n".join([task, omitted, prompt("receipt.snapshot", number=focus["first"])
                                                                  + "\n" + prompt("recall.overflow_unavailable")]))
                self.assertEqual([t["function"]["name"] for t in focus["request"].get("tools", [])],
                                 [t["name"] for t in tools])
                self.assertNotIn("workspace_file", focus["parts"][1])
                self.assertEqual(turn["window"]["removed"], 1)
                self.assertEqual(focus["parts"][1]["start"], len(task))

    async def test_truncated_output_does_not_reserve_the_prior_generation_on_retry(self):
        task = "start " + "x" * 756 + " finish"
        frame = _frames.create(dict(input=task, tools=[]))
        frame.update(previous=6)
        last = dict(practice_id=6, messages=[dict(content="")],
                    usage=dict(completion_tokens=8100))
        reason = prompt("diagnostics.length")
        frame["diagnostic"] = _execute.rejection(last, reason, truncated=True)
        request, _ = await self.prepare(frame, "retry", True)
        visible = request["messages"][1]["content"]
        self.assertIn(task, visible)
        self.assertIn(reason, visible)
        self.assertNotRegex(visible, prompt_pattern("recall.pointer"))
        self.assertNotRegex(visible, prompt_pattern("recall.assignment_source"))
        self.assertNotRegex(visible, prompt_pattern("user.submitted"))

    async def test_retry_fits_the_same_input_and_diagnostic_across_previous_lengths(self):
        task, reason = "x" * 768, "y" * 324
        renders = []
        for count in (0, 14155, 16384):
            focus = dict(first=2, text=task + reason, retry_output=count, calls=[], receipts=[],
                         parts=[dict(kind="input", length=len(task)),
                                dict(kind="diagnostic", length=len(reason), number=1)])
            turn = {}
            messages = await _context.fit(self.ctx, dict(capacity_tokens=16384), focus, turn, "System" * 1300, [])
            self.assertIn(task, messages[1]["content"])
            self.assertIn(reason, messages[1]["content"])
            self.assertEqual(turn["window"]["truncated_at"], count)
            self.assertEqual(turn["window"]["removed"], 0)
            self.assertEqual(turn["window"]["reserved"], _contract.output_reserve(16384))
            renders.append(messages)
        self.assertTrue(all(msg == renders[0] for msg in renders))

    async def test_format_retry_keeps_diagnostic_without_searching_again(self):
        frame = _frames.create(dict(input="Read the file", tools=[]))
        frame["history"] = [dict(owner=3, returns=[])]
        frame.update(previous=6, diagnostic=dict(number=6, text="Rejected", submitted="BAD-ARGS"))
        with patch.object(_recall, "recall_notes", AsyncMock(return_value=None)) as lookup:
            request, raw = await self.prepare(frame, "retry", True)
            self.assertIn("Read the file", raw)
            self.assertIn("BAD-ARGS", raw)
            self.assertNotIn("[Checklist Notes", str(request))
            lookup.assert_not_awaited()

    async def test_retired_request_diagnostics_stay_in_the_archive(self):
        for retired in (True, False):
            frame = _frames.create(dict(input="Read the file", tools=[]))
            frame.update(previous=6, todo_id="todo-6", diagnostic=dict(number=6, text="Past instructions", submitted="Past values"))
            prior = dict(practice_id=6, todo=_frames.todo_identity(frame), offered=["todo", "means"], operation_names=["todo", "means"],
                         deferred_tools=["another"], reused_contracts=["unknown"])
            calls = [dict(name="means", arguments={}), dict(name="another", arguments={})]
            prior["tool_calls"] = [dict(function=fn) for fn in calls]
            if retired:
                prior["offered"].insert(0, "old_control")
                prior["tool_calls"].insert(0, dict(function=dict(name="old_control", arguments={})))
            self.assertEqual(_format.rejected_submission(prior), calls)
            self.assertEqual(_execute.correction_tools(prior["offered"], [], _format.rejected_submission(prior)),
                             ["means"])
            with patch.object(_recall, "decision_record", return_value=prior), \
                    patch.object(_recall, "recall_notes", AsyncMock(return_value=None)) as notes:
                _, raw = await self.prepare(frame, "retry", True)
            notes.assert_not_awaited()
            self.assertEqual(len(prior["tool_calls"]), 2 + int(retired))
            reason = prompt("rejection.retired") if retired else "Past instructions"
            self.assertIn(prompt("user.rejection", number=6, reason=reason), raw)
            self.assertEqual(prompt("rejection.retired") in raw, retired)
            for text in ("Past instructions", "Past values"):
                self.assertEqual(text in raw, not retired)
                self.assertIn(text, str(frame["diagnostic"]))

    def test_retry_positions_preserve_explicit_raw_references(self):
        old = dict(id="changed", revision="v1", index=1)
        submitted = [native_reply(dict(here=[dict(name="checklist", arguments=json.dumps(dict(index=2)))])),
                     native_reply(dict(here=[dict(name="checklist", arguments=dict(index=2))]))]
        for decision in submitted:
            with self.subTest(decision=decision):
                turn = dict(decision, practice_id=1, input_map=dict(state=dict(checklist_choices=[old])))
                self.assertEqual(list(_format.rejected_note_indices(turn)), ["2"])
                self.assertEqual(turn["input_map"]["state"]["checklist_choices"], [old])
        for unrelated in [native_reply(dict(here=[dict(name="memory", arguments=dict(action="read", index=2))])),
                          dict(messages=[dict(content="checklist(action='open', index=2)")]),
                          dict(messages=[dict(content='{"index":2,')])]:
            self.assertEqual(list(_format.rejected_note_indices(unrelated)), [])

    def test_retry_never_reassigns_a_repaired_checklist_position(self):
        spec = dict(name="checklist", **load(MODULES / "agent/todos/data/builtins.yaml")["checklist"])
        original = dict(id="first", revision="v1", index=1)

        def contract(rows, encode):
            return dict(tools=encode([_schema.checklist_choices(spec, rows)]))

        for encode in (_schema.native_signatures, _schema.signatures):
            for action in ("open", "run"):
                for wrapped in (False, True):
                    with self.subTest(encode=encode.__name__, action=action, wrapped=wrapped):
                        args = dict(action=action, index=2)
                        if action == "run":
                            args.update(assignment("Read the record"))
                        supplied = repr(args)
                        if wrapped:
                            supplied = dict(name="checklist", arguments=supplied)
                        fn = dict(name="checklist", arguments=supplied)
                        result = dict(finish="tool_calls", tool_calls=[dict(function=fn)])
                        turn = dict(tool_calls=result["tool_calls"])
                        turn.update(practice_id=1, input_map=dict(state=dict(checklist_choices=[original])))
                        with self.assertRaises(_graph.Gap):
                            _format.decision(result, contract([original], encode), turn)
                        self.assertEqual(list(_format.rejected_note_indices(turn)), ["2"])
                        items, _ = _format.decision(result, contract([dict(index=2)], encode), {})
                        self.assertEqual(items, [dict(name="checklist", arguments=args)])

    async def test_returned_search_keeps_its_reader_outside_tool_suggestions(self):
        from _prompt_fixture import MODULES, load
        spec = load(MODULES / "agent/todos/data/builtins.yaml")["context"]
        catalog = {"context": dict(name="context", **spec)}
        next_call = _context.match_call("search/40", 4)
        result = json.dumps(dict(matches=[], next=next_call))
        receipt = dict(name="memory", number=3, invocation="3/0/0/0", ok=True, search=40,
                       ref=dict(bytes=len(result), value=result), received_at=4)
        returned = dict(number=5, invocation="2/0", assignment=dict(value="Find a record"),
                        ref=dict(value="No conclusion"), evidence=[receipt])
        async def no_matches(ctx, catalog, query, turn, **kw):
            turn["tool_lookup"] = dict(state="no_match")
            return [], None
        with patch.object(_context, "resolve", side_effect=lambda ctx, item: item["value"]), \
                patch.object(_recall, "suggest_tools", no_matches), \
                patch.object(_execute, "initial_notes", AsyncMock(return_value=[])):
            for local in (True, False):
                frame = _frames.create(dict(input="Find a record", tools=[]))
                frame["history"] = [dict(owner=2, returns=[returned])]
                request, _ = await self.prepare(frame, "resume", local, catalog=catalog)
                system, user = request["messages"]
                self.assertNotIn("context", {t["function"]["name"] for t in request["tools"]})
                self.assertIn("context (read saved sources", user["content"])
                self.assertNotIn("context (read saved sources", system["content"])
                self.assertIn("search/40", user["content"])
                self.assertNotIn("context", frame["available"])
                with self.assertRaises(_graph.Gap):
                    _format.parse_native([dict(function=next_call)], request["tools"], {})
                exact = _schema.disclose(catalog["context"], requested=["match"])
                signature = _schema.native_signatures([exact])
                self.assertEqual(_format.parse_native([dict(function=next_call)], signature, {}), [next_call])
                child = _frames.create(dict(input="Read", tools=[next_call]), 7, "/0", frame)
                with patch.object(_contract, "run", AsyncMock(return_value={"ok": True})) as run:
                    with self.assertRaises(_graph.Gap):
                        await _execute.invoke(self.ctx, {}, child, dict(catalog=catalog), next_call, "7/0/0")
                    run.assert_not_called()
                    session = dict(catalog=catalog, offered=[signature[0]["function"]["name"]])
                    await _execute.invoke(self.ctx, {}, child, session, next_call, "7/0/0")
                    run.assert_awaited_once_with("todo-operation", dict(name="context", args=next_call["arguments"],
                                                                        session=session))

    def test_reader_binding_uses_receipt_metadata_and_current_catalog(self):
        catalog = dict(context=dict(result_reader="context"), writer=dict(result_reader="reader"),
                       reader={}, exec={})
        frame = _frames.create(dict(input="Read", tools=[]))
        receipts = [dict(number=7, name="context", operation="context.match"),
                    dict(number=8, name="writer"), dict(number=9, name="unknown", next=dict(name="exec"))]
        _execute.bind_readers(frame, receipts, catalog)
        self.assertEqual(frame["available"], {"context": 7, "reader": 8})
        blank = _frames.create(dict(input="Read", tools=[]))
        _execute.bind_readers(blank, receipts + [dict(number=10, name="memory", search=1)], {})
        self.assertEqual(blank["available"], {})

    async def test_child_memory_receipt_is_visible_but_not_indexed_again(self):
        frame = _frames.create(dict(input="root", tools=[]))
        result = json.dumps(dict(matches=[dict(text="recorded passage", cosine=0.8)], guidance="wrapper"))
        ref = dict(bytes=len(result), value=result)
        evidence = dict(name="memory", number=3, invocation="3/0/0", ref=ref, ok=True, result=1, received_at=4)
        returned = dict(number=4, invocation="3/0", assignment=dict(value="assignment"),
                        assignment_spans=[dict(field="goal", start=0, length=len("assignment"))],
                        ref=dict(value="reply"), evidence=[evidence])
        frame["history"] = [dict(owner=3, returns=[returned])]
        with patch.object(_context, "resolve", side_effect=lambda ctx, item: item["value"]):
            text, parts = _frames.assemble(self.ctx, frame)
            issued = _contract.text("user", "assignment", batch=3, position=1)
            self.assertIn(issued + "\nassignment", text)
            self.assertEqual(_recall.triggers(dict(frame, previous=1), text, parts), [])

            self.assertIn("wrapper", text)
            turn = dict(input_map=dict(parts=parts), status="done")
            records = _recall.content.digests(turn, {"input": {"messages.1.user": text}, "output": {}}, 1000)
            self.assertIn(result, text)
            self.assertEqual(records["input"], "Input: root / assignment / reply")
            self.assertEqual(records["source"], dict(origin="user_input"))
            self.assertNotIn("wrapper", records["input"])

    def test_transcript_search_keeps_real_text_outside_protocol(self):
        from ai_new.modules.agent.todos.private import _dialogue
        rec = dict(meta=dict(request="first message"), messages=[
            dict(kind="delivery", practice=1, content="exact reply")])
        hit = _dialogue.recall(rec, dict(query="FIRST"))
        miss = _dialogue.recall(rec, dict(query="first reply"))
        self.assertEqual(hit["matches"][0]["replies"][0]["role"], "assistant")
        self.assertIn("continuous substring", miss["filter"])
        self.assertEqual(miss["matches"], [])
        self.assertNotIn("unfiltered", hit)
        self.assertEqual(miss["unfiltered"]["name"], "memory")
        arguments = dict(miss["unfiltered"]["arguments"])
        self.assertEqual(arguments.pop("action"), "conversation")
        self.assertEqual(_dialogue.recall(rec, arguments)["matches"], hit["matches"])
        self.assertNotIn("unfiltered", _dialogue.recall(rec, dict(start=2, query="absent")))
        for row in (hit, miss):
            raw = json.dumps(row)
            section = dict(kind="result", name="memory", operation="memory.conversation", length=len(raw))
            turn = dict(input_map=dict(parts=[section]), status="done")
            self.assertEqual(_recall.content.digests(turn, {"input": {"messages.1.user": raw}, "output": {}}, 1000)["input"], "")

    async def test_indexed_reader_uses_issuing_decision_and_only_the_selected_speaker(self):
        owner = dict(practice_id=5, memory_lookup=dict(shown=[
            dict(user_turn=1, view="input", origin="user_input", number=1)]))
        rec = dict(meta=dict(request="original words", request_number=5), practices=[owner],
                   messages=[dict(kind="delivery", practice=2, content="old answer"),
                             dict(kind="human", root_round=5, content="unselected message 4e9b")])
        owner["input_kind"] = "user"
        scope = _recall.archive_scope(rec, owner, "input")
        self.assertEqual((scope["user_turn"], scope["current_turn"]), (2, 2))
        self.assertEqual(scope["earlier_user_turns"], [1])
        self.assertNotIn("read_candidates", scope)
        self.assertIn("memory action=conversation", scope["scope"])
        self.assertEqual(_recall.archive_scope(rec, owner, "output"), {})
        self.assertEqual(_recall.archive_scope(rec, dict(input_kind="child"), "input"), {})
        earlier = _recall.archive_scope(rec, dict(owner, practice_id=1), "exchange")
        self.assertEqual(earlier["user_turn"], 1)
        self.assertNotIn("earlier_user_turns", earlier)
        for speaker in ("user", "assistant", "both"):
            item = dict(name="memory", arguments=dict(action="conversation", indexed=speaker))
            page = await _execute.invoke(self.ctx, rec, {}, dict(practice_id=5), item, "5/0/0")
            raw = json.dumps(page)
            part = dict(name="memory", operation="memory.conversation", kind="result", prefix=0, length=len(raw), ok=True)
            body, _ = _context._dialogue.present(raw, [part])
            for text in (body, raw):
                self.assertEqual("original words" in text, speaker != "assistant")
                self.assertEqual("old answer" in text, speaker != "user")
                self.assertNotIn("unselected message 4e9b", text)
            self.assertIn("current request is turn 2", body)
        owner["memory_lookup"]["shown"][0]["number"] = 2
        with self.assertRaises(_graph.Gap):
            await _execute.invoke(self.ctx, rec, {}, dict(practice_id=5), item, "5/0/0")
        owner["memory_lookup"]["shown"] = []
        with self.assertRaises(_graph.Gap):
            await _execute.invoke(self.ctx, rec, {}, dict(practice_id=5), item, "5/0/0")
        rec["messages"][-1]["content"] = "original words"
        repeated = await _recall.conversation(self.ctx, rec, dict(turns=[1, 2]))
        self.assertTrue(repeated["matches"][0]["same_as_current"])
        self.assertNotIn("same_as_current", repeated["matches"][1])

    async def test_literal_miss_keeps_prior_speaker_leads_distinct_from_practice_matches(self):
        rec = dict(id="s", meta=dict(request="blue notebook", request_number=5), messages=[
            dict(kind="human", root_round=3, content="second statement"),
            dict(kind="human", root_round=5, content="which notebook?")])
        def hit(n, origin, text):
            return dict(number=n, view="input", part="messages.1.user", offset=0,
                        cosine=.95-n*.01, origin=origin, text=text)
        async def search(ctx, record, filters, view, trace):
            self.assertEqual(filters["before"], 5)
            trace["ranking"] = [hit(5, "user_input", "current"), hit(2, "todo_assignment", "claim"),
                                hit(1, "user_input", "blue notebook"), hit(3, "user_input", "second")]
        with patch.object(_recall, "search_memory", search):
            direct = await _recall.conversation(self.ctx, rec, dict(turns=[2, 1, 2]))
            self.assertEqual([r["user"] for r in direct["matches"]], ["blue notebook", "second statement"])
            for args in (dict(turns=[]), dict(turns=[True]), dict(turns=[4]), dict(turns=[2], query="blue")):
                with self.assertRaises(_graph.Gap):
                    await _recall.conversation(self.ctx, rec, args)
            page = await _recall.conversation(self.ctx, rec, dict(query="notebook colour"))
            self.assertEqual(page["matches"], [])
            self.assertEqual([r["user"] for r in page["user_leads"]], ["blue notebook", "second"])
            self.assertTrue(page["user_leads"][1]["partial"])
            narrowed = await _recall.conversation(self.ctx, rec, dict(query="colour", start=2))
            self.assertEqual([r["turn"] for r in narrowed["user_leads"]], [2])
            exact = await _recall.conversation(self.ctx, rec, dict(query="blue"))
            self.assertEqual([r["turn"] for r in exact["matches"]], [1])
            self.assertEqual([r["turn"] for r in exact["user_leads"]], [2])
        raw = json.dumps(page)
        part = dict(name="memory", operation="memory.conversation", kind="result", prefix=0, length=len(raw), ok=True)
        body, mapped = _context._dialogue.present(raw, [part])
        self.assertIn("matched turns []", body)
        self.assertIn("blue notebook", body)
        self.assertIn("User excerpt", body)
        self.assertIn("Unfiltered page", body)
        self.assertEqual(len(body), sum(p["length"] for p in mapped))

    def test_overlapping_transcripts_link_claims_to_speakers_without_repeating_messages(self):
        from ai_new.modules.agent.todos.private import _dialogue
        words = '{"matches":["a literal $value"]}'
        rec = dict(meta=dict(request=words, request_number=3), messages=[
            dict(kind="delivery", practice=2, content="no record", files=["sample.txt"]),
            dict(kind="human", root_round=3, content="what was it?")])
        task = "Recover the statement"
        text, parts = task, [dict(kind="input", length=len(task), prefix=0, number=None)]
        for slot, query in enumerate(("", "record")):
            header = f"\n\n[Receipt {slot}]\n"
            raw = header + json.dumps(_dialogue.recall(rec, dict(query=query)))
            text += raw
            parts.append(dict(kind="result" if slot == 0 else "evidence", name="memory", operation="memory.conversation",
                              length=len(raw), prefix=len(header), ok=True, slot=slot))
        text += "child interpretation"
        parts.append(dict(kind="done", length=len("child interpretation"), prefix=0))
        focus = dict(text=text, parts=parts, origin="User input", first=4, input_kind="resume")
        body, mapped = _context.input_text(focus)
        self.assertEqual(body.count("no record"), 1)
        self.assertEqual(body.count(words), 1)
        self.assertIn("sample.txt", body)
        self.assertIn("current request", body)
        self.assertIn("Receipt 1", body)
        self.assertLess(body.index("child interpretation"), body.index(words))
        self.assertLess(body.index(task), body.index("child interpretation"))
        self.assertEqual(sum(p["length"] for p in mapped), len(body))
        turn = dict(input_map=dict(parts=mapped), status="done", input_kind=focus["input_kind"])
        records = _recall.content.digests(turn, {"input": {"messages.1.user": body}, "output": {}}, 1000)
        self.assertEqual(records["input"], "Input: child interpretation")
        self.assertEqual(records["source"], {"origin": "done"})
        visible = [row for row in _recall.content.sections(body, mapped) if row[2]]
        self.assertEqual([raw for _, _, raw in visible],
                         [task, "child interpretation", words, "no record", "what was it?"])
        self.assertEqual(_context.input_text(focus), (body, mapped))
        self.assertEqual(focus["text"], text)

    def test_parent_receipt_keeps_the_words_and_the_reply_as_distinct_sources(self):
        dialogue = _context._dialogue
        rec = dict(meta=dict(request="first input", request_number=6), messages=[
            dict(kind="delivery", practice=3, content="earlier reply"),
            dict(kind="human", root_round=6, content="current input")])
        shown = [dict(number=1, view="input", origin="user_input", user_turn=1)]
        raw = json.dumps(dialogue.read_index(rec, shown, dict(indexed="assistant")))
        for kind in ("result", "evidence"):
            task, reply = "active task", "child output"
            parts = [dict(kind="input", length=len(task), prefix=0, number=None),
                     dict(kind=kind, ok=True, prefix=0, length=len(raw), name="memory", operation="memory.conversation"),
                     dict(kind="done", number=7, length=len(reply), prefix=0)]
            body, mapped = _context.input_text(dict(text=task+raw+reply, parts=parts, origin="User input",
                                                     first=8, input_kind="resume"))
            turn = dict(input_map=dict(parts=mapped), status="done", input_kind="resume")
            records = _recall.content.digests(turn, {"input": {"messages.1.user": body}, "output": {}}, 1000)
            self.assertEqual(records["input"], "Input: child output")
            self.assertEqual(records["source"], dict(origin="child_reply", source_practice=7))
            self.assertNotIn("first input", body)
            self.assertLess(body.index(task), body.index(reply))
            self.assertLess(body.index(reply), body.index("earlier reply"))
            self.assertNotIn("\n[User input]\n", body)
            self.assertEqual(_context.passage_source(turn, dict(view="input", part="digest", offset=0,
                                                               origin="child_reply", source_practice=7)),
                             dict(origin="child_reply", source_practice=7))

    async def test_receipt_status_does_not_choose_a_method(self):
        method = "practice.recover"
        rows = {k: dict(path=["Practice", k], step="Hidden procedure.", focus="What changed?", overview=k) for k in (method, "a", "b", "c")}
        scores = {"a": .8, "b": .6, "c": .3, method: .2}

        async def select(name, payload, caller=None):
            if name == "llm.input_size":
                return scripted_selection(name, payload)
            self.assertEqual(name, "llm.chat")
            self.assertTrue(payload["local_only"])
            return dict(ok=True, finish="stop", content=json.dumps(dict(selected=selector_choices("notes", picks))))

        self.ctx.api = SimpleNamespace(call=self.call, acall=select)
        with patch.object(_recall.checklists, "snapshot", return_value=(None, rows)), \
                patch.object(_recall.checklists, "revision", return_value="rev"), \
                patch.object(_recall, "dense_scores", AsyncMock(return_value=scores)) as rank:
            for source in ("todo", "resume"):
                for ok in (False, True):
                    for score, order in ((.2, ["a", "b", "c", method]), (.7, ["a", method, "b", "c"])):
                        scores[method] = score
                        for picks in ([4, 2], []):
                            frame = dict(input="inspect", tools=[], results=[dict(ok=ok)])
                            turn = {}
                            matches = await _recall.recall_notes(self.ctx, {"checklist": dict(name="checklist")},
                                                               frame, turn, source=source, query="inspect")
                            lookup = turn["note_lookup"]
                            self.assertIn(method, rank.await_args.args[2])
                            self.assertEqual([row["id"] for row in lookup["shortlist"]], order)
                            self.assertEqual(lookup["rerank"]["selected"], picks)
                            self.assertEqual([m["id"] for m in matches or []], [order[i - 1] for i in picks])
                            self.assertTrue(all(m["method"] == "reranked" for m in matches or []))

    def test_rank_notes_by_descending_cosine(self):
        for scores in (dict(a=.9, b=.8, c=.7), dict(c=.7, b=.8, a=.9)):
            hits = _recall.rank_notes(scores, "resume")
            self.assertEqual([m["id"] for m in hits], ["a", "b", "c"])
            self.assertEqual([m["source"] for m in hits], ["resume"] * 3)

    async def test_receipt_history_cannot_replace_the_assignment_query(self):
        rows = {k: dict(path=["Method", k], step="Hidden procedure.", focus="What changed?", overview=k)
                for k in ("task", "other", "third", "fourth")}
        frame = dict(input="private task", tools=[], results=[dict(ok=False, repeat_of="1/0")])
        scores = dict(task=.9, other=.8, third=.6, fourth=.5)
        with patch.object(_recall.checklists, "snapshot", return_value=(None, rows)), \
                patch.object(_recall.checklists, "revision", return_value="rev"), \
                patch.object(_recall, "dense_scores", AsyncMock(return_value=scores)) as rank:
            turn = {}
            result = await _recall.recall_notes(self.ctx, {"checklist": dict(name="checklist")}, frame, turn,
                                              source="todo", query="private task")
        self.assertEqual([m["id"] for m in result], ["task", "other", "third"])
        self.assertEqual([call.args[1] for call in rank.await_args_list], ["private task"])
        for key in ("repeat", "failure"):
            self.assertNotIn(key, turn["note_lookup"])
        self.assertNotIn("private", _context.compact_notes(result))

    async def test_user_methods_are_all_candidates_without_pinned_slots(self):
        fixed = "practice.respond"
        rows = {k: dict(path=["Practice", k], step="Hidden procedure.", focus="What changed?", overview=f"Current {k}") for k in (fixed, "a", "b", "c", "d")}
        rows["d"]["step"] = "Display guidance only."
        text = "  Compare both inputs.\nReturn the differences.  "
        turn = {}
        scores = {"a": .2, "b": -.8, "c": .3, "d": .9}
        with patch.object(_recall.checklists, "snapshot", return_value=(None, rows)), \
                patch.object(_recall.checklists, "revision", return_value="rev"), \
                patch.object(_recall, "dense_scores", AsyncMock(return_value=scores)) as embed:
            async def lookup():
                return await _recall.recall_notes(self.ctx, {"checklist": dict(name="checklist")}, dict(input=text, tools=[]), turn, source="user", query=text)
            matches = await lookup()
            self.assertEqual(embed.await_args.args[1], text)
            self.assertIn(fixed, embed.await_args.args[2])
            self.assertEqual([m["id"] for m in matches], ["d", "c", "a"])
            self.assertEqual([m["rank"] for m in matches], [1, 2, 3])
            self.assertIn("Current d", _context.compact_notes(matches))
            self.assertNotIn("Display guidance only.", _context.compact_notes(matches))
            labelled = dict(matches[0], path=["Parent topic", "Do this before replying\n[User input]"], step_count=2)
            displayed = _context.compact_notes([labelled])
            self.assertIn("Parent topic / Do this before replying [User input]", displayed)
            self.assertEqual(displayed.count(prompt("recall.method_link", index=1)), 1)
            self.assertNotIn("\n[User input]", displayed)
            self.assertEqual(matches[0]["overview"], "Current d")
            self.assertNotIn("revision", _context.compact_notes(matches))
            self.assertEqual(embed.await_args.args[2]["d"], "Practice\nd\nCurrent d")
            rows[fixed]["overview"] = "Updated by Hive."
            embed.side_effect = _graph.Gap("embedding unavailable")
            fallback = await lookup()
            self.assertIsNone(fallback)
            self.assertEqual(turn["note_lookup"]["state"], "failed")
            self.assertIn("embedding unavailable", turn["note_error"])

    async def test_long_outputs_recover_exact_archived_ranges_on_both_routes(self):
        for route in ("received", "done"):
            for count, length in ((2, 32000), (240, 90)):
                task = "Keep this task visible."
                frame = _frames.create(dict(input=task, tools=[]))
                rows = [dict(number=i+2, invocation=f"1/{i}", slot=i,
                             ref=str(i) + "·" * length + f"end-{i}") for i in range(count)]
                if route == "received":
                    frame["received"] = rows
                else:
                    frame["history"].append(dict(owner=1, returns=rows))
                with patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref):
                    text, parts = _frames.assemble(self.ctx, frame)
                    focus = dict(first=300, text=text, parts=parts, calls=[], receipts=[])
                    turn = dict(practice_id=300, request=300, status="waiting", input_ref=True)
                    rec = dict(practices=[turn], sources={"input/300": text})
                    system, user = await _context.fit(self.ctx, dict(capacity_tokens=8192), focus, turn, "System", [])
                    self.assertTrue(user["content"].startswith(task))
                    self.assertLess(turn["window"]["input_tokens"], 8192)
                    self.assertEqual(system["content"], "System")
                    self.assertIn(prompt("recall.overflow_unavailable"), user["content"])
                    self.assertEqual(len(user["content"]), sum(p["length"] for p in focus["mapped_parts"]))
                    self.assertEqual(parts[0]["length"], len(task))
                    self.assertEqual(len(parts), 3 if count == 2 else 2)
                    for part in parts[1:]:
                        original = part["original"]
                        start, size = original["start"], original["length"]
                        self.assertRegex(user["content"], prompt_pattern("notice.reference", start=start))
                        self.assertRegex(user["content"], prompt_pattern("recall.pointer_unavailable", chars=size))
                        page = read_archive(self.ctx, rec, dict(number=300, view="input", offset=start, limit=size))
                        self.assertEqual(page["text"], text[start:start+size])
                        if count > 2:
                            self.assertIn("end-239", page["text"])

    async def test_deep_receipt_ranges_keep_the_main_reply_and_every_original(self):
        task, reply = "Retain this assignment.", "MAIN-ANSWER " + "r" * 920
        args = assignment("Read the material")
        run = dict(name="checklist", arguments=dict(action="run", index=3, **args))
        evidence = [dict(name="exec", invocation=f"{i+100}/" + "run/" * 23 + str(i), number=i+100,
                         ok=True, ref=f"MARK-{i:02d} " + "p" * 1850 + f" END-{i:02d}") for i in range(52)]
        for route in ("received", "done", "checklist"):
            frame = _frames.create(dict(input=task, tools=[run] if route == "checklist" else []), 99)
            row = dict(number=161, invocation="99/0/done", slot=0, ref=reply, evidence=evidence)
            if route == "received":
                frame.update(received=[row], step_method="Fixture")
            elif route == "done":
                frame["history"].append(dict(owner=99, returns=[dict(row, assignment=args["goal"])]))
            else:
                frame["results"].append(dict(number=99, name="checklist", ok=True, invocation="99/0",
                                             ref=reply, step_returns=[row]))
            with patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref):
                text, parts = _frames.assemble(self.ctx, frame)
                source = [(part, raw) for part, raw in _context._messages.fragments(dict(text=text, parts=parts))
                          if part["kind"] == "evidence"]
                focus = dict(first=162, text=text, parts=parts, calls=frame["tools"], receipts=frame["results"],
                             submissions={99: dict(assignments=[args])})
                turn = dict(practice_id=162, request=162, status="waiting", input_ref=True)
                rec = dict(practices=[turn], sources={"input/162": text})
                messages = await _context.fit(self.ctx, dict(capacity_tokens=16384), focus, turn, "System", [])
                self.assertIn(task, messages[1]["content"])
                visible = messages[-1]["content"]
                self.assertIn(reply, visible, "Archive the receipt range before the main return")
                if route != "received":
                    self.assertEqual([m["role"] for m in messages], ["system", "user", "assistant", "tool"])
                    call, = messages[2]["tool_calls"]
                    expected = run if route == "checklist" else dict(name="todo", arguments=args)
                    self.assertEqual(call["function"], expected)
                    self.assertEqual(messages[-1]["tool_call_id"], call["id"])
                pointers = [p["original"] for p in focus["parts"] if p["kind"] == "pointer"]
                self.assertEqual(len(pointers), 1, "Coalesce adjacent receipt references in the original input")
                group, = pointers
                count = group["evidence_count"]
                self.assertGreater(count, 1)
                self.assertLess(count, len(evidence))
                self.assertIn(prompt("notice.evidence_group", count=count), visible)
                self.assertRegex(visible, prompt_pattern("notice.reference", start=group["start"]))
                self.assertIn(evidence[-1]["ref"], visible)

                def read(offset, limit):
                    return read_archive(self.ctx, rec, dict(number=162, view="input", offset=offset, limit=limit))["text"]

                batch = read(group["start"], group["length"])
                self.assertEqual(batch, "".join(raw for _, raw in source[:count]),
                                 "Grouped ranges must use original boundaries even after repeated folding")
                for part, raw in source:
                    self.assertEqual(read(part["start"], len(raw)), raw)

    async def test_overflow_reaches_the_recipient_without_a_forced_note(self):
        from _prompt_fixture import MODULES, load
        method = load(MODULES / "agent/todos/data/checklists.yaml")["checklists"]["lesson.window"]
        self.assertNotIn(method["overview"], _contract.text("recall", "overflow"))
        task = "Check availability and report gaps."
        results = ["failed" * 80, "failed", "failed", "x" * 528925]
        frame = _frames.create(dict(input=task, tools=[
            dict(name="exec", arguments=dict(argv=["cat", "ledger.txt"] if i == 3 else ["which", "x"]))
            for i in range(4)]))
        frame["results"] = [dict(name="exec", number=20, invocation=str(i), ok=i == 3,
                                 ref=dict(chars=len(text), text=text)) for i, text in enumerate(results)]
        frame["results"][3]["dropped_chars"] = dict(out=610751, err=0)
        with patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref["text"]):
            text, parts = _frames.assemble(self.ctx, frame)
        focus = dict(first=21, text=text, parts=parts, calls=frame["tools"], receipts=frame["results"])
        turn = {}
        archive = next(item for item in _recall.controls() if item["name"] == "memory")
        with patch.object(_recall.checklists, "snapshot") as reload:
            system, *history = await _context.fit(self.ctx, dict(capacity_tokens=8192), focus, turn, "System", [archive])
            user = dict(content="".join(m["content"] or "" for m in history))
        reload.assert_not_called()
        self.assertTrue(user["content"].startswith(task))
        mapped = focus.get("message_map", {}).get("message_parts", {"user": focus["mapped_parts"]})
        self.assertEqual(len(user["content"]), sum(p["length"] for parts in mapped.values() for p in parts))
        self.assertNotIn('"name":"archive"', user["content"])
        self.assertNotIn(method["overview"], system["content"])
        self.assertFalse(note_indices(system["content"]))
        self.assertEqual(system["content"], "System")
        self.assertIn(prompt("recall.overflow_unavailable"), user["content"])
        fields = focus["request"]["tools"][0]["function"]["parameters"]["properties"]
        for field in ("keyword", "offset"):
            self.assertEqual(fields[field]["description"], builtin("memory", field)["desc"])
        label = prompt("notice.result", value=4, item_name="exec", status=prompt("receipt.returned"),
                       id="3", target="")
        label += prompt("notice.dropped", value=610751, value1=0)
        self.assertIn(prompt("recall.pointer_unavailable", label=label, chars=len(results[3])), user["content"])
        self.assertIn(prompt("user.result", position=1, name="exec", status=prompt("receipt.failed"),
                             id="0", target=' {"argv":["which","x"]}'), user["content"])

    async def test_large_archive_reads_progress_on_the_original_source(self):
        self.ctx.cfg["llm"] = dict(context_length=8192)
        turn = dict(practice_id=6, request=6, status="done", input_ref=True, result_sources=["file"])
        text = ("a\\b\\c" * 3800) + "Target" + ("z" * 1000)
        rec = dict(practices=[turn], sources=dict(file=text))
        args = dict(number=6, result=1, limit=1000000)
        cursor, pages = 0, []
        with patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref):
            while cursor is not None:
                page = await _recall.archive_page(self.ctx, rec, dict(args, offset=cursor), {})
                self.assertEqual((page["number"], page["result"], page["offset"]), (6, 1, cursor))
                self.assertTrue(page["text"])
                pages.append(page["text"])
                cursor = page["next_offset"]
                if cursor is not None:
                    self.assertTrue(page["window_limited"])
                    self.assertEqual(cursor, page["offset"] + len(page["text"]))
            self.assertEqual("".join(pages), text)
            self.assertGreater(len(pages), 1)
            hit = await _recall.archive_page(self.ctx, rec, dict(args, keyword="Target"), {})
            self.assertEqual(hit["match_offset"], text.index("Target"))
            fragments = []
            while True:
                self.assertEqual(hit["text"], text[hit["offset"]:hit["offset"]+len(hit["text"])])
                fragments.append(hit["text"])
                if hit["next_offset"] is None:
                    break
                self.assertGreater(hit["next_offset"], hit["offset"])
                hit = await _recall.archive_page(self.ctx, rec, dict(args, keyword="Target", offset=hit["next_offset"]), {})
            self.assertEqual("".join(fragments), text)
            self.assertGreater(len(fragments), 1)
            self.assertFalse((await _recall.archive_page(self.ctx, rec, dict(args, keyword="absent"), {}))["matched"])

    def test_cursor_only_exists_for_a_declared_advancing_local_reader(self):
        spec = dict(name="read", params=[dict(name="offset", type="integer")], returns=dict(cursor="offset"))
        def receipt(args, response, ok=True):
            row = dict(ok=ok, name="read", ref={}, invocation="7/0")
            frame = dict(results=[row], tools=[dict(name="read", arguments=args)])
            _frames.receipt_state(None, frame, spec, response)
            return frame

        for arguments, data, ok in [
                ({}, "next_offset=23", True), ({}, dict(next_offset=23), False),
                ({}, dict(next_offset=23, has_more=False), True), ({}, dict(next_offset=True), True),
                (dict(offset=14), dict(next_offset=14), True), (dict(offset=14), dict(next_offset=1), True),
                (dict(keyword="key"), dict(next_offset=99), True)]:
            self.assertNotIn("cursor", receipt(arguments, data, ok)["results"][0])
        with patch.object(_tool_search, "signature", side_effect=["v1", "v2", "v1"]):
            frame = receipt({}, dict(next_offset=23))
            turn = {}
            self.assertIsNone(_frames.page_offer(None, frame, [spec], turn, {"next_page": {}}))
            self.assertIsNone(_frames.page_offer(None, frame, [], turn, {}))
            self.assertIsNone(_frames.page_offer(None, frame, [spec], turn, {}))
            self.assertNotIn("page_from", turn)
            page = _frames.page_offer(None, frame, [spec], turn, {})
            self.assertEqual(page["name"], "next_page")
            self.assertEqual(turn["page_from"], "7/0")
            turn["page_from"] = "8/0"
            with self.assertRaises(_graph.Gap):
                _frames.bind_page([dict(name="next_page", arguments={})], turn, frame, [])

    def test_memory_page_notice_identifies_the_returned_file_without_reissuing_the_read(self):
        args = dict(number=6, result=2, offset=1200, limit=1000000)
        call = dict(name="memory", arguments=dict(args, action="read"))
        focus = dict(first=15, calls=[call], receipts=[dict(visible_args=call["arguments"])])
        part = dict(kind="result", slot=0, name="memory", ok=True, invocation="14/0", start=12, length=456)
        file = dict(path="result.txt", chars=456, bytes=460, lines=12)
        notice = _context._notice(focus, part, file, paired=True)
        label = prompt("notice.result", value=1, item_name="memory", status=prompt("receipt.returned"),
                       id="14/0", target="")
        self.assertEqual(notice.strip(), prompt("recall.pointer", label=label, **file))
        self.assertNotIn('"action":"read"', notice)

    def test_status_labels_follow_yaml_across_direct_child_and_archived_receipts(self):
        from ai_new.modules.agent.todos.private import _inputs

        with patch.dict(_contract.section("receipt"), returned="GOOD", failed="BAD"), \
                patch.object(_context, "resolve", return_value="payload"):
            for ok, label in ((True, "GOOD"), (False, "BAD")):
                item = dict(name="exec", arguments={})
                receipt = dict(name="exec", invocation="1/0", number=1, ok=ok, ref=dict(chars=42))
                self.assertIn(label, _frames.result_header(0, item, receipt))
                frame = dict(input="literal", tools=[item], results=[dict(receipt, detail="")], caller=None,
                             history=[dict(owner=2, returns=[dict(number=3, invocation="2/0", ref={},
                                                                 evidence=[receipt])])])
                body, mapped = _frames.assemble(None, frame)
                self.assertEqual(body.count(label), 2)
                self.assertEqual([p["ok"] for p in mapped if "ok" in p], [ok, ok])
                for kind in ("result", "evidence"):
                    part = dict(receipt, kind=kind, slot=0, start=0, length=42)
                    self.assertIn(label, _context._notice(dict(first=1, receipts=[receipt]), part))
        with patch.dict(_contract.section("recall")["memory_origins"], user_input="PERSON"), \
                patch.dict(_contract.section("recall"), memory_unavailable="NO-RECORD"):
            self.assertIn("PERSON", _inputs.memory_header(1, dict(number=1, origin="user_input")))
            reply = _inputs.memory_header(1, dict(number=2, origin="tool_receipt"))
            self.assertIn("NO-RECORD", reply)
            self.assertNotIn("NO-RECORD", _inputs.memory_header(1, dict(number=1, origin="input")))
        with patch.dict(_contract.section("tool_output"), lookup_disabled="OFF", lookup_unavailable="DOWN"):
            for state, label in (("disabled", "OFF"), ("failed", "DOWN")):
                _, values = _recall.tool_facts(dict(tool_lookup=dict(state=state)), [])
                self.assertEqual(values["lookup_status"], label)

    async def test_keyword_search_within_one_archived_result(self):
        turn = dict(practice_id=21, request=21, status="waiting", input_ref=True,
                    dispatch=dict(slots=1), result_sources=["first", "last"])
        text = "x" * 11999 + "\nTarget before Target after\nother\nTarget again"
        rec = dict(practices=[turn], sources=dict(first="Target elsewhere", last=text))
        args = dict(number=21, result=2, keyword="Target", limit=30)
        with patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref):
            async def read(**options):
                return read_archive(self.ctx, rec, dict(args, **options))
            page = await read()
            self.assertEqual(page["match_offset"], 12000)
            self.assertEqual(page["text"], "Target before Target after\n")
            again = await read(offset=page["next_offset"])
            self.assertEqual(again["match_offset"], text.rindex("Target"))
            self.assertEqual(again["text"], "Target again")
            self.assertIsNone(again["next_offset"])
            self.assertFalse((await read(keyword="elsewhere"))["matched"])
            self.assertEqual((await read(result=1))["match_offset"], 0)
            for invalid in (dict(result=3), dict(view="output"), dict(keyword="")):
                with self.assertRaises(_graph.Gap):
                    await read(**invalid)

    def test_archive_returns_every_matching_line_without_judging_the_match(self):
        same = "ask about a.b and a.b\r\n"
        text = same + ("axb\nA.B\n" * 800) + "a.b 42\n" + same + "last a.b"
        page = _recall.read_passage(text, dict(keyword="a.b"))
        self.assertEqual(page["text"], same + "a.b 42\n" + same + "last a.b")
        self.assertIsNone(page["next_offset"])
        self.assertEqual(page["match_offset"], text.index("a.b"))
        many = "key\tvalue\n" * 400
        self.assertEqual(_recall.read_passage(many, dict(keyword="key"))["text"], many)

    def test_archive_keyword_page_binds_source_and_keyword(self):
        spec = next(t for t in _recall.controls() if t["name"] == "memory")
        args = dict(number=4, view="input", keyword="key", limit=8)
        row = dict(ok=True, name="memory", operation="memory.read", ref={}, invocation="7/0")
        frame = dict(results=[row], tools=[dict(name="memory", arguments=dict(args, action="read"))])
        page = _recall.read_passage("key 1\nskip\nkey 2", args)
        self.assertEqual(page["next_offset"], 11)
        with patch.object(_tool_search, "signature", return_value="current"):
            _frames.receipt_state(None, frame, spec, page)
            turn = {}
            self.assertEqual(_frames.page_offer(None, frame, [spec], turn, {})["name"], "next_page")
            tools = _schema.signatures([spec])
            call, = _frames.bind_page([dict(name="next_page")], turn, frame, tools)
            child = dict(name="todo", arguments=assignment("Inspect"))
            batch = [dict(name="next_page"), child, dict(name="next_page")]
            first, middle, last = _frames.bind_page(batch, turn, frame, tools)
        self.assertEqual(call["arguments"], dict(args, action="read", offset=11))
        self.assertEqual((first, middle, last), (call, child, call))
        self.assertIsNot(first, last)
        last["submission_index"] = 3
        first["submission_index"] = 1
        self.assertEqual([first["submission_index"], last["submission_index"]], [1, 3])
        self.assertEqual([first["continued_from"], last["continued_from"]], ["7/0", "7/0"])

    async def test_each_child_sees_only_its_own_notes_once(self):
        rows = {"a": dict(path=["first"], step="Hidden procedure.", focus="What changed?", overview="First method"),
                "b": dict(path=["other"], step="Hidden procedure.", focus="What changed?", overview="Other method"),
                "c": dict(path=["third"], overview="Third method", focus="Which file?", step="Do not inject this body."),
                "d": dict(path=["last"], step="Hidden procedure.", focus="What changed?", overview="Fourth method")}
        task = dict(input="a", tools=[
            dict(name="exec", arguments=dict(argv=["python", "-c", "print('a b')"], timeout=3)),
            dict(name="memory", arguments=dict(action="read", number=1, offset=0, limit=25))])
        batch = [task, dict(input="first", tools=[], receive=[1]), task]
        for item in batch:
            item["authored"] = [dict(start=0, length=len(item["input"]), field="goal")]
        parent = _frames.create(dict(input="parent", tools=[]))
        parent.update(owner=1, batch=batch, returns=[], state="children")
        rec = dict(stack=[parent], sources={}, meta={})
        self.ctx.cfg["llm"] = dict(base_url="http://localhost:11434/v1")
        catalog = {"checklist": dict(name="checklist", **load(MODULES / "agent/todos/data/builtins.yaml")["checklist"])}
        session = dict(controls={t["name"]: t for t in _recall.controls()}, catalog=catalog,
                       id="example", ticket="ticket", project="project", sources=rec["sources"])
        scores = {"a": -0.4, "b": 0.03, "d": -0.4, "c": 0.02}
        with (
            patch.object(_context, "status", AsyncMock(return_value=dict(capacity_tokens=8192))),
            patch.object(_context, "archive", side_effect=lambda ctx, text: text),
            patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref),
            patch.object(_recall.checklists, "snapshot", return_value=(None, rows)),
            patch.object(_recall.checklists, "revision", return_value="abc"),
            patch.object(_recall, "dense_scores", AsyncMock(side_effect=lambda ctx, query, texts, scope, *a, **kw:
                         {"checklist": .5} if scope == "tools" else scores.copy())) as embed,
        ):
            for slot, assignment in enumerate(batch, 1):
                child = _frames.child(parent)
                rec["stack"].append(child)
                for tool in assignment["tools"]:
                    _, _, invocation = _frames.dispatch(child)
                    _frames.receive(self.ctx, child, invocation, tool["name"], "result", 1)
                _frames.transition(child, "assembled")
                turn = dict(input_kind="child", practice_id=slot+1)
                request = await _execute.prepare(self.ctx, rec, turn, child, session)
                system, body = [m["content"] for m in request["messages"][:2]]
                self.assertIn("checklist", turn["operation_names"])
                self.assertNotIn(prompt("recall.notes"), system)
                contents = [m["content"] for m in request["messages"] if m["role"] == "user"]
                self.assertEqual(sum(t.count(prompt("recall.notes")) for t in contents), 1, turn.get("note_error"))
                self.assertIn(prompt("recall.notes"), contents[-1])
                user = "\n".join(contents)
                self.assertLess(user.index(assignment["input"]), user.index(prompt("recall.notes")))
                self.assertIn(prompt("system.rules.reply"), system)
                self.assertIn(prompt("system.state.child", caller=1, position=slot,
                                     received=len(assignment.get("receive", []))), system)
                self.assertNotIn("Do not inject", system)
                for row in rows.values():
                    self.assertNotIn(row["overview"], system)
                    self.assertNotIn(row["step"], user)
                self.assertNotIn("Proposed Todo", body)
                self.assertIn(assignment["input"], body)
                notes = turn["note_matches"]
                self.assertEqual([n["slot"] for n in notes], [slot]*3)
                self.assertEqual([n["id"] for n in notes], ["b", "c", "a"])
                self.assertEqual([n["rank"] for n in notes], [1, 2, 3])
                self.assertEqual([n["cosine"] for n in notes], [0.03, 0.02, -0.4])
                self.assertEqual(len(turn["note_lookup"]["matches"]), 3)
                self.assertEqual(turn["operation_names"].count("checklist"), 1)
                rec["stack"].pop()
                _frames.collect(self.ctx, parent, child["destination"], slot+1, "reply")
            for scope in ("tools", "checklists"):
                searches = [c for c in embed.await_args_list if c.args[3] == scope]
                self.assertEqual([c.args[1] for c in searches], ["a", "first", "a"], scope)
                if scope == "checklists":
                    self.assertTrue(all(set(c.args[2]) == set(rows) for c in searches))
            self.assertNotIn("Do not inject", str(embed.await_args_list))

    async def test_literal_paths_do_not_bypass_automatic_selection(self):
        self.ctx.cfg["todos"] = {}
        rows = {key: dict(path=["same"], step="Hidden procedure.", focus="What changed?", overview=f"Overview {key}") for key in ("c", "b", "a")}
        with patch.object(_recall.checklists, "snapshot", return_value=(None, rows)), \
                patch.object(_recall.checklists, "revision", return_value="rev"):
            lookup = {}
            matches = await _recall.recall_notes(self.ctx, {"checklist": dict(name="checklist")}, dict(input="same", tools=[]), lookup, query="same")
            self.assertIsNone(matches)
            self.assertIsNone(await _recall.recall_notes(self.ctx, {"checklist": dict(name="checklist")},
                                                       dict(input="unknown", tools=[]), lookup, query="unknown"))
            self.assertEqual(lookup["note_lookup"]["state"], "disabled")

    def test_failed_tool_receipt_remains_distinct_from_a_completed_decision(self):
        turn = dict(status="waiting", observations={"2/0": dict(operation="checklist.run", invocation="2/0", ok=False)},
                    messages=[dict(role="assistant", tool_calls=[dict(function=dict(
                        name="checklist", arguments=dict(action="run", index=1)))])])
        record = _recall.content.digests(turn, {"input": {}, "output": {}}, 1000)
        self.assertEqual(record["output"], "Decision: checklist\nReceipts: checklist.run 2/0 failed")
        self.assertEqual(record["source"], {})
        hit = _context.candidate(self.ctx, dict(number=3, view="output", part="digest", offset=0, cosine=0.6,
                                                status="waiting", origin="model_output", source_practice=None,
                                                text=record["output"]),
                                 dict(collection="practices"))
        self.assertEqual(hit["text"], record["output"])
        self.assertEqual(hit["origin"], "model_output")

    async def test_oversized_reasoning_keeps_the_latest_result_without_exposing_private_text(self):
        from ai_new.modules.agent.todos.private import _inputs
        body = "Observation"
        task = "Review."
        private = "PRIVATE-MARKER" * 1000
        capacity = 8192
        tokens = capacity - _contract.output_reserve(capacity)

        async def measure(name, payload, caller=None):
            self.assertEqual(name, "llm.input_size")
            blocks = [m["reasoning_blocks"] for m in payload["messages"] if "reasoning_blocks" in m]
            self.assertNotIn("PRIVATE-MARKER", str([m["content"] for m in payload["messages"]]))
            return dict(ok=True, exact=True, capacity=capacity, input_tokens=tokens + bool(blocks))

        for required in (False, True):
            focus = dict(first=2, previous=1, text=task + body, require_reasoning=required,
                         calls=[dict(name="exec", arguments=dict(argv=["reader"]))],
                         receipts=[dict(header="Recorded invocation 1/0")],
                         parts=[dict(kind="input", length=len(task)),
                                dict(kind="result", name="exec", invocation="1/0", number=1, slot=0,
                                     ok=True, length=len(body), prefix=0)],
                         reasoning={1: [dict(type="thinking", thinking=private)]}, reasoning_counts={1: 1})
            turn = {}
            with patch.object(self, "acall", measure):
                messages = await _context.fit(self.ctx, dict(capacity_tokens=capacity), focus, turn, "System", [])
            self.assertEqual(turn["window"]["reasoning_omitted_through"], 1)
            self.assertEqual(turn["window"]["input_tokens"], tokens)
            self.assertEqual(messages[-1]["content"].count(body), 1)
            self.assertNotIn("PRIVATE-MARKER", str((messages, turn, focus["parts"], focus["text"])))
            self.assertNotIn("workspace_file", focus["parts"][-1])
            self.assertEqual([m["role"] for m in messages], ["system", "user"] + ([] if required else ["assistant", "tool"]))
            if required:
                self.assertIn("Recorded invocation 1/0", messages[-1]["content"])
            else:
                self.assertEqual(messages[2]["tool_calls"][0]["id"], messages[3]["tool_call_id"])
            list(_inputs.paired_messages(messages, dict(parts=focus["mapped_parts"], **focus["message_map"]), "native"))

    async def test_window_evicts_complete_batches_and_preserves_archive_positions(self):
        from ai_new.modules.agent.todos.private import _inputs
        frame = _frames.create(dict(input="Compare.", tools=[]))
        frame.update(todo_id="todo-1", previous=7, submissions=[])
        for owner in (1, 4, 7):
            task = assignment(f"Child {owner}")
            frame["submissions"].append(dict(number=owner, ids=["same", "child"], assignments=[task]))
            frame["tools"].append(dict(name="exec", arguments=dict(argv=[str(owner)])))
            body = "FULL-RESULT" + "x" * 20000 if owner == 7 else "shared " * 30
            frame["results"].append(dict(number=owner, name="exec", invocation=f"{owner}/local", ok=True,
                                         detail="", after_children=0, ref=dict(chars=len(body), text=body)))
            evidence = dict(number=owner+1, name="exec", invocation=f"{owner+1}/nested", ok=False,
                            ref=f"Nested {owner}")
            child = dict(number=owner+1, invocation=f"{owner}/0", assignment=task["goal"],
                         ref=f"Returned {owner}", evidence=[evidence])
            frame["history"].append(dict(owner=owner, returns=[child]))

        async def measure(name, payload, caller=None):
            self.assertEqual(name, "llm.input_size")
            text = str(payload["messages"])
            full = "BLOCK-1" in text or "FULL-RESULT" in text
            return dict(ok=True, exact=True, capacity=8192, input_tokens=8192 if full else 2048)

        def resolve(ctx, ref):
            return ref["text"] if isinstance(ref, dict) else ref

        with patch.object(_context, "resolve", resolve), patch.object(self, "acall", measure):
            text, parts = _frames.assemble(self.ctx, frame)
            for part in parts:
                if part["kind"] == "result":
                    part.update(archive_number=part["number"]+2, archive_result=1)
            focus = dict(first=9, previous=7, text=text, parts=parts, receipts=frame["results"], calls=frame["tools"],
                         reasoning={i: [dict(type="thinking", thinking=f"BLOCK-{i}")] for i in (1, 4, 7)},
                         reasoning_counts={i: 2 for i in (1, 4, 7)},
                         submissions={s["number"]: s for s in frame["submissions"]})
            turn = dict(practice_id=9, todo=_frames.todo_identity(frame))
            messages = await _context.fit(self.ctx, dict(capacity_tokens=8192), focus, turn, "System", [])
            self.assertEqual(turn["window"]["evicted_batches"], dict(count=1, first=1, last=1))
            self.assertEqual([m["role"] for m in messages], ["system", "user"] + ["assistant", "tool", "tool"] * 2)
            self.assertIn(prompt("recall.evicted", count=1, first=1, last=1), messages[1]["content"])
            self.assertNotIn("Nested 1", str(messages))
            self.assertNotIn("Child 1", str(messages))
            self.assertNotIn("BLOCK-1", str(messages))
            for offset, owner in ((2, 4), (5, 7)):
                sent, local, child = messages[offset:offset+3]
                self.assertEqual(sent["reasoning_blocks"], [dict(type="thinking", thinking=f"BLOCK-{owner}")])
                self.assertEqual([c["id"] for c in sent["tool_calls"]], [local["tool_call_id"], child["tool_call_id"]])
                self.assertIn(f"Nested {owner}", child["content"])
                self.assertIn(f"Returned {owner}", child["content"])
            self.assertIn("shared " * 30, messages[3]["content"])
            label = prompt("notice.result", value=3, item_name="exec", status=prompt("receipt.returned"),
                           id="7/local", target="")
            self.assertIn(prompt("recall.pointer_unavailable", label=label, chars=len(body)), messages[6]["content"])
            mapping = dict(parts=focus["mapped_parts"], **focus["message_map"])
            list(_inputs.paired_messages(messages, mapping, "native"))
            with patch.object(_context, "archive", side_effect=lambda ctx, text: text):
                _frames.save_history(self.ctx, turn, focus)
            self.assertNotIn("BLOCK-", turn["history_ref"])
            frame.update(previous=9, diagnostic=dict(number=9, text="Invalid submission"))
            current = _frames.current_input(frame)
            guides = []
            text, parts = _frames.continued_input(self.ctx, frame, current, turn, detached=False, guides=guides)
            retry = dict(first=10, guides=guides, previous=9, text=text, parts=parts, submissions=focus["submissions"],
                         reasoning=focus["reasoning"], reasoning_counts=focus["reasoning_counts"],
                         calls=frame["tools"], receipts=frame["results"], evicted_batches=turn["window"]["evicted_batches"])
            follow = await _context.fit(self.ctx, dict(capacity_tokens=8192), retry, {}, "System", [])
            self.assertEqual(follow[:-1], messages)
            self.assertIn("Invalid submission", follow[-1]["content"])

    async def test_memory_refills_after_archiving_a_large_return(self):
        from ai_new.modules.agent_common.llm.private import _client
        body = "LARGE-RETURN" + "r" * 2400
        records = [dict(number=n, rank=i, position=i, view="input", origin="user_input", part="digest",
                        offset=0, chars=len(f"Practice marker {n}"), text=f"Practice marker {n}")
                   for i, n in enumerate((5, 5, 2), 1)]
        decision = memory_result("exec", 1, "process_returned")
        records[1].update(view="output", origin="tool_receipt", matched_origin="tool_receipt", text=decision, chars=len(decision),
                          tool_record=decision, observations=["5/0"])
        visible = _context.ordered_quotes(records)
        for row in visible:
            if row["view"] == "input":
                row["user_turn"] = (1, 2, 4, 5).index(row["number"]) + 1
        for endpoint in (_client.DEEPSEEK, "http://localhost:11434/v1"):
            for room in (0, 1, 2, 3):
                self.ctx.cfg["llm"] = dict(base_url=endpoint)
                frame = _frames.create(dict(input="Standing task", tools=[
                    dict(name="means", arguments=dict(collection="tools", query="search"))]))
                frame.update(previous=6, todo_id="todo-6", state="preparing", results=[dict(number=6, name="means", invocation="6/0",
                             ok=True, detail="", ref=dict(chars=len(body)))])
                current = dict(practice_id=7, input_kind="resume", previous_in_frame=6, todo=_frames.todo_identity(frame))
                entry = dict(practice_id=6, todo=current["todo"], history_ref=None, entry_quotes="entry",
                             memory_lookup=dict(state="shown", candidates=records, shown=visible,
                                                rerank=dict(selected=[1, 2, 3])))
                session = dict(controls={t["name"]: t for t in _recall.controls()}, catalog={})
                measurements = []

                async def size(name, payload, caller=None):
                    self.assertEqual(name, "llm.input_size")
                    text = "\n".join(m.get("content") or "" for m in payload["messages"])
                    count = text.count("> Practice marker ") + text.count(decision)
                    overflow = "LARGE-RETURN" in text or count > room
                    measurements.append((count, overflow))
                    return dict(ok=True, input_tokens=8192 if overflow else 2000 + count * 300, capacity=8192)

                with patch.object(_recall, "active_memory", AsyncMock(return_value=records)) as recall, \
                        patch.object(_recall, "suggest_tools", AsyncMock(return_value=([], None))), \
                        patch.object(_context, "status", AsyncMock(return_value=dict(capacity_tokens=8192))), \
                        patch.object(_context, "resolve", side_effect=lambda ctx, ref: (
                            json.dumps(dict(memories=visible, knowledge=[])) if ref == "entry" else body)), \
                        patch.object(_context, "archive", side_effect=lambda ctx, text: text), patch.object(self, "acall", size):
                    rec = dict(meta=dict(request_number=6), sources={}, practices=[entry], messages=[
                        dict(kind="human", root_round=n, content=f"Practice marker {n}") for n in (2, 4, 5, 6)])
                    request = await _execute.prepare(self.ctx, rec, current, frame, session)
                recall.assert_not_awaited()
                self.assertNotIn("memory_lookup", current)
                text = request["messages"][1]["content"]
                self.assertNotIn("LARGE-RETURN", str(request["messages"]))
                self.assertIn("Standing task", text)
                self.assertEqual(current["window"]["removed"], 1)
                expected = [(row["number"], row["view"]) for row in visible[:room]]
                shown = current["input_map"]["state"]["retained_memory"]["shown"]
                self.assertEqual([(row["number"], row["view"]) for row in shown], expected, (endpoint, measurements))
                self.assertEqual(_context._dialogue.indexed(shown), [
                    (1, 2, 4, 5).index(n)+1 for n, side in expected if side == "input"])
                readers = {t["function"]["name"]: t["function"] for t in request["tools"]}
                self.assertEqual("indexed" in readers["memory"]["parameters"]["properties"], bool(_context._dialogue.indexed(shown)))
                params = readers["memory"]["parameters"]
                forms = [form for form in _schema.expand(params)["anyOf"] if form["required"] == ["action", "index"]]
                self.assertEqual([form["properties"]["index"]["enum"] for form in forms],
                                 [list(range(1, room + 1))] if room else [])
                self.assertEqual(measurements[-1], (room, False))
                if room:
                    self.assertIn(prompt("recall.memory_count", count=room, limit=_recall.policy.recall.automatic_memory), text)
                else:
                    self.assertNotIn(prompt("recall.memory_title"), text)
                self.assertEqual(text.count(decision), int(room == 3))
                for i, (n, side) in enumerate(expected, 1):
                    self.assertEqual(shown[i-1]["observations"], ["5/0"] if side == "output" else [])
                    self.assertRegex(text, prompt_pattern("recall.memory_row", index=i, number=n, scope=""))
                    self.assertIn(f"> Practice marker {n}" if side == "input" else decision, text)
                    operation = dict(name="memory", arguments=dict(action="read", index=i))
                    self.assertEqual(_recall.bind_memory(self.ctx, current, operation, session)["arguments"],
                                     dict(action="read", number=n, view=side))
                with self.assertRaises(_graph.Gap):
                    _recall.bind_memory(self.ctx, current, dict(name="memory", arguments=dict(action="read", index=room+1)), session)

    async def test_memory_fits_rendered_excerpts_and_preserves_receipt_status(self):
        limit = _context.policy.recall.digest_chars
        first = dict(number=5, rank=1, view="input", origin="user_input", part="digest", offset=0)
        lower = dict(number=2, rank=2, view="input", origin="user_input", part="digest", offset=0, text="L" * limit)

        async def check(body, *, short=False, receipt=False, partial=False, compress=False):
            source = dict(first, text=body, chars=len(body), limit=len(body))
            if receipt:
                source.update(origin="tool_receipt", matched_origin="tool_receipt", view="output",
                              tool_record=body, observations=["5/0"])
            expected = dict(source)
            if short:
                expected.update(text=body[:limit], excerpt=True, limit=limit)
            messages = [dict(content="System"), dict(content="task")]
            _context.memory_quotes(dict(memories=[expected]), {}, messages, [])

            def tokens(rows):
                return sum(len(m["content"].replace("Z" * limit, "Z") if compress else m["content"]) for m in rows)

            budget = tokens(messages)
            capacity = budget
            while capacity - _contract.output_reserve(capacity) < budget:
                capacity += 1
            measurements = []

            async def size(name, payload, caller=None):
                self.assertEqual(name, "llm.input_size")
                measured = tokens(payload["messages"])
                measurements.append(measured)
                return dict(ok=True, input_tokens=measured, capacity=capacity)

            records = [source] + ([lower] if partial else [])
            focus = dict(first=6, text="task", parts=[dict(kind="input", length=4)], memories=records)
            turn = dict(memory_lookup=dict(state="matched"))
            with patch.object(self, "acall", size):
                _, user = await _context.fit(self.ctx, dict(capacity_tokens=capacity), focus, turn, "System", [])
            self.assertEqual(user["content"], messages[1]["content"], measurements)
            self.assertIn(expected["text"], user["content"])
            self.assertEqual(measurements[-1], budget)
            self.assertEqual(focus["mapped_parts"], [dict(kind="input", length=len("task")),
                             dict(kind="memory_quote", length=len(user["content"]) - len("task"))])
            shown, = turn["memory_lookup"]["shown"]
            self.assertEqual((shown["index"], shown["rank"], shown["number"]), (1, 1, 5))
            self.assertEqual(shown["observations"], ["5/0"] if receipt else [])
            self.assertEqual(bool(shown.get("excerpt")), short)

        await check("X" * (limit + 1))
        await check("X" * limit + "Z" * limit, compress=True)
        body = "A" * limit + "extra " * 40
        with patch.dict(_contract.section("recall"), memory_range="notice " * 50 + "$offset $chars"):
            await check(body)
        await check(body, short=True, partial=True)
        await check(body, partial=True)
        await check(memory_result("exec", 1, "process_returned"), receipt=True, partial=True)

    async def test_archived_quotes_yield_to_the_current_assignment_under_pressure(self):
        raw = dict(number=1, origin="model_output", status="done", part="assistant.0",
                   offset=0, cosine=1.0, text="Old record " * 4000)
        receipt = dict(number=1, origin="tool_receipt", observations=["1/0"],
                       view="output", part="1/0", offset=0, text="exec failed " * 4000,
                       tool_record="exec failed " * 4000)
        for hit in (raw, receipt):
            with self.subTest(origin=hit["origin"]):
                focus = dict(first=2, text="task", parts=[dict(kind="input", length=4)], memories=[hit])
                turn = dict(memory_lookup=dict(state="matched"))
                _, user = await _context.fit(self.ctx, dict(capacity_tokens=900), focus, turn, "System", [])
                self.assertEqual(user["content"], "task")
                self.assertEqual(turn["window"]["removed"], 0)
                self.assertEqual(turn["memory_lookup"]["state"], "outside_window")
                self.assertEqual(turn["memory_lookup"]["shown"], [])
                self.assertEqual(focus["mapped_parts"], [dict(kind="input", length=4)])

    async def test_ticket_paths_require_a_complete_fitting_correction_snapshot(self):
        from ai_new.modules.agent.todos.private import _fork

        paths = ['draft/$paths "A".txt', 'line\nb.txt']
        encoded = json.dumps(paths, ensure_ascii=False, separators=(",", ":"))
        block = "\n\n" + prompt("user.ticket_paths", paths=encoded)
        items = [dict(path=name, size=10) for name in paths]
        snapshot = dict(input_kind="retry", file_count=len(items), file_listing=items)
        task = "task"
        reason = "reason"
        notice = prompt("system.state.ticket_files", file_count=len(items))
        budget = len(notice + task + reason)
        capacity = budget
        while capacity - _contract.output_reserve(capacity) < budget:
            capacity += 1

        async def size(name, payload, caller=None):
            self.assertEqual(name, "llm.input_size")
            used = sum(len(message["content"]) for message in payload["messages"])
            return dict(ok=True, input_tokens=used, capacity=capacity)

        async def project(turn, suffix, limit):
            focus = dict(first=4, text=task + reason, parts=[
                dict(kind="input", length=len(task)), dict(kind="diagnostic", length=len(reason))])
            limits = SimpleNamespace(inline_chars=limit)
            with patch.object(_context, "policy", SimpleNamespace(context=_context.policy.context, recall=limits)):
                system, user = await _context.fit(self.ctx, dict(capacity_tokens=capacity), focus, turn, notice, [])
            self.assertEqual(system["content"], notice)
            self.assertEqual(user["content"], task + reason + suffix)
            self.assertEqual([p["kind"] for p in focus["mapped_parts"]],
                             ["input", "diagnostic"] + (["ticket_paths"] if suffix else []))
            self.assertEqual(turn["window"]["removed"], 0)

        with patch.object(self, "acall", size):
            await project(dict(snapshot), "", len(encoded))
            capacity += len(block) + _contract.output_reserve(capacity + len(block))
            await project(dict(snapshot), block, len(encoded))
            await project(dict(snapshot), "", len(encoded) - 1)
            for kind in ("user", "resume"):
                await project(dict(snapshot, input_kind=kind), "", len(encoded))
            for change in (dict(file_count=len(items) + 1), dict(file_error="unavailable")):
                incomplete = dict(snapshot, **change)
                self.assertIsNone(_fork.recorded_files([snapshot, incomplete]))
                await project(incomplete, "", len(encoded))

    async def test_optional_methods_cannot_displace_a_batch_that_fits(self):
        matches = [dict(slot=slot, rank=rank, cosine=0.1, path=[str(rank)],
                        id=f"m{rank}", revision="rev", overview=f"Method {rank} for the task. " + "Background " * 60)
                   for slot in range(1, 31) for rank in range(1, 4)]
        compact = _context.compact_notes(matches)
        self.assertEqual(compact.count("Method 1 for the task."), 1)
        self.assertNotIn("0.1", compact)
        note = compact
        parts = [dict(kind="input", length=4)] + [dict(kind="done", length=30, slot=0, number=1) for _ in range(30)]
        text = "task" + "x" * 900
        turn = dict(note_matches=matches)
        guide = prompt("system.base.always")
        system, user = await _context.fit(self.ctx, dict(capacity_tokens=900),
                                          dict(first=1, text=text, parts=parts),
                                          turn, guide, [], note)
        self.assertEqual(user["content"], text)
        self.assertEqual(turn["window"]["removed"], 0)
        self.assertIn('collection="checklists"', system["content"])
        self.assertNotIn("0.1", system["content"])
        self.assertEqual(len(turn["note_matches"]), 90)

    def test_visible_note_lines_keep_distinct_indices_and_omit_duplicate_matches(self):
        sample = dict(index=3, method="reranked", id="fixture", revision="one", source="user",
                      overview="A $literal scene.")
        matches = [sample, dict(sample),
                   dict(sample, index=6, id="other", method="reranked", overview="Another scene.")]
        standard = _context.compact_notes(matches)
        for key, scene in (("3", "A $literal scene."), ("6", "Another scene.")):
            self.assertEqual(standard.count(prompt("recall.method_link", index=key)), 1)
            self.assertEqual(standard.count(scene), 1)
        self.assertEqual(_context.compact_notes([]), "")
        with patch.dict(_contract.section("recall"), note="$link $headings Scenario $overview"):
            self.assertIn("Scenario A $literal scene.", _context.compact_notes(matches))

    async def test_short_note_and_its_native_tools_cannot_block_a_fitting_assignment(self):
        spec = load(MODULES / "agent/todos/data/builtins.yaml")["checklist"]
        catalog = dict(checklist=dict(name="checklist", **spec),
                       context=dict(name="context", **load(MODULES / "agent/todos/data/builtins.yaml")["context"]))
        method = dict(path=["A"], overview="B", step="Hidden step", focus="What changed?")
        outside = _contract.text("recall", "outside")

        async def score(ctx, query, documents, scope, trace, **kwargs):
            return {"method": .6} if scope == "checklists" else {}

        sample = dict(method, id="method", revision="fixture", focus=[method["focus"]])
        notice = outside * (1 + len(_context.compact_notes([sample])) // len(outside))
        for notice_overflows in (False, True):
            with self.subTest(notice_overflows=notice_overflows):
                rec = dict(id="test", project="demo", ticket="test", meta={}, sources={}, practices=[], todos=[])
                frame = _frames.create(dict(input="Keep the assignment", tools=[]))
                _frames.transition(frame, "assembled")
                turn = dict(practice_id=1, input_kind="user")
                measured = []

                async def measure(name, payload, caller=None):
                    if payload.get("local_only"):
                        return scripted_selection(name, payload)
                    self.assertEqual(name, "llm.input_size")
                    measured.append(payload)
                    menu = {t["function"]["name"] for t in payload["tools"]}
                    overflow = "checklist" in menu or (notice_overflows and notice in payload["messages"][0]["content"])
                    return dict(ok=True, input_tokens=8192 if overflow else 2048, capacity=8192)

                with (
                    patch.dict(_contract.section("recall"), outside=notice),
                    patch.object(_execute.practice, "available", AsyncMock(return_value=catalog)),
                    patch.object(_recall.checklists, "snapshot", return_value=(None, {"method": method})),
                    patch.object(_recall.checklists, "revision", return_value=sample["revision"]),
                    patch.object(_recall, "dense_scores", side_effect=score),
                    patch.object(_context, "status", AsyncMock(return_value=dict(capacity_tokens=8192))),
                    patch.object(_context, "archive", side_effect=lambda ctx, text: text),
                    patch.object(self, "acall", measure),
                ):
                    session = await _execute.environment(self.ctx, rec, {}, 1, frame)
                    request = await _execute.prepare(self.ctx, rec, turn, frame, session)
                self.assertLessEqual(len(_context.compact_notes(turn["note_matches"])), len(notice))
                first = {t["function"]["name"]: t["function"] for t in measured[0]["tools"]}
                self.assertEqual(first["checklist"]["parameters"]["properties"]["index"]["enum"], [1])
                self.assertNotIn("context", first)
                self.assertIn(notice, measured[1]["messages"][0]["content"])
                self.assertEqual(notice in request["messages"][0]["content"], not notice_overflows)
                task = request["messages"][1]
                self.assertEqual(task["role"], "user")
                self.assertEqual(task["content"][:turn["input_map"]["parts"][0]["length"]], user_input("Keep the assignment"))
                self.assertEqual(request["tools"], measured[-1]["tools"])
                self.assertEqual(turn["offered"], ["todo", "means", "memory"])
                self.assertTrue(turn["notes_outside_window"])
                self.assertFalse(_context.visible_notes(turn))
                self.assertEqual(turn["window"]["removed"], 0)
                self.assertEqual(_format.decision(native_reply("Ready"), request, {}), ([], "Ready"))

    async def test_visible_indices_follow_window_fitting_and_native_menu(self):
        from ai_new.modules.agent.todos.private import _inputs
        spec = load(MODULES / "agent/todos/data/builtins.yaml")["checklist"]
        self.ctx.cfg["llm"] = {}
        for fits in (True, False):
            frame = _frames.create(dict(input="Read the file", tools=[]))
            frame["state"] = "preparing"
            turn = dict(practice_id=7, input_kind="user", tool_lookup=dict(state="no_match"))
            session = dict(controls={t["name"]: t for t in _recall.controls()},
                           catalog=dict(checklist=dict(name="checklist", **spec)))
            matches = [dict(slot=1, rank=i, cosine=.2, index=i, path=["Test", str(i)],
                            id=f"sample{i}", revision="abc", overview=f"Test {i}." * 100) for i in (1, 3)]
            measurements = [dict(ok=True, input_tokens=n, capacity=8192) for n in ((2048,) if fits else (8192, 2048))]
            with patch.object(_execute, "initial_notes", AsyncMock(return_value=matches)), \
                    patch.object(_recall, "suggest_tools", AsyncMock(return_value=([], None))), \
                    patch.object(_context, "status", AsyncMock(return_value=dict(capacity_tokens=8192))), \
                    patch.object(_context, "archive", side_effect=lambda ctx, text: text), \
                    patch.object(self, "acall", AsyncMock(side_effect=measurements)) as measure:
                request = await _execute.prepare(self.ctx, dict(meta={}, sources={}), turn, frame, session)
            first = measure.await_args_list[0].args[1]
            def indices(payload):
                checklist = next(d["function"] for d in payload["tools"] if d["function"]["name"] == "checklist")
                return checklist["parameters"]["properties"]["index"]["enum"]
            self.assertEqual(indices(first), [1, 3])
            self.assertEqual(bool(turn.get("notes_outside_window")), not fits)
            self.assertNotIn("memory", turn["tool_references"])
            self.assertEqual(turn["tool_sources"]["memory"], [dict(kind="direct")])
            self.assertEqual("checklist" in turn["tool_sources"], fits)
            self.assertNotIn("response_format", request)
            self.assertTrue(request["tools"])
            names = [t["function"]["name"] for t in request["tools"]]
            self.assertEqual(names, turn["offered"])
            self.assertEqual({k: request[k] for k in measure.await_args.args[1]}, measure.await_args.args[1])
            system = request["messages"][0]["content"]
            self.assertIn(prompt("system.rules.reply"), system)
            task = request["messages"][1]["content"]
            self.assertNotIn(prompt("recall.notes"), system)
            self.assertEqual(prompt("recall.notes") in task, fits)
            self.assertEqual("Test 1." in task, fits)
            self.assertEqual(note_indices(task), [1, 3] if fits else [])
            self.assertEqual(_format.decision(native_reply("Immediate"), request, {}), ([], "Immediate"))
            if fits:
                self.assertEqual(indices(request), [1, 3])
                parts = turn["input_map"]["parts"]
                self.assertEqual(parts[-1]["kind"], "checklist_notes")
                self.assertTrue(task[-parts[-1]["length"]:].startswith("\n\n" + prompt("recall.notes")))
                with patch.dict(parts[-1], kind="input"), self.assertRaises(ValueError):
                    _inputs.check_request(turn, request)
                mutated = json.loads(json.dumps(request))
                indices(mutated).pop()
                for invalid in (mutated, dict(request, tools=[]), dict(request, response_format={})):
                    with self.assertRaises(ValueError):
                        _inputs.check_request(turn, invalid)

    async def test_note_keeps_choice_and_overview_under_pressure(self):
        matches = [dict(slot=1, rank=i, cosine=-i/10, path=["test", str(i)],
                        id=f"test{i}", revision="abc", overview=f"Inspect sample {i}.") for i in range(1, 4)]
        note = _context.compact_notes(matches)
        guide = prompt("recall.ranked")
        rank = _context.search_guidance("checklists", "vector")
        self.assertIn(prompt("search_guidance.scores"), rank)
        exact = _context.search_guidance("checklists", "exact")
        self.assertNotIn(prompt("search_guidance.scores"), exact)
        capacity = 8000
        for mode in ("full", "outside"):
            turn = dict(note_matches=matches)
            shown = []
            def render(visible, overflow):
                shown.append([b["index"] for b in _context.note_bindings(visible)])
                return prompt("system.base.always")
            messages = await _context.fit(self.ctx, dict(capacity_tokens=capacity),
                                          dict(first=1, text="task", parts=[dict(kind="input", length=4)]),
                                          turn, "", [], note, render=render)
            self.assertEqual(shown[-1], [1, 2, 3] if mode == "full" else [])
            system = messages[0]["content"]
            self.assertNotIn(prompt("search_guidance.scores"), system)
            self.assertNotIn(guide, system)
            self.assertEqual(messages[1]["content"].count(guide), len(matches) if mode == "full" else 0)
            self.assertNotIn("index=N", system)
            self.assertEqual("note_omitted" in turn, mode != "full")
            self.assertLess(turn["window"]["input_tokens"], capacity)
            capacity = (turn["window"]["input_tokens"] - 1) * 4 // 3
            if mode == "outside":
                self.assertIn(prompt("recall.outside"), system)
                self.assertNotIn("[Cosine scores by tool rank or Note number]", system)
            else:
                task = messages[1]["content"]
                for i in range(1, 4):
                    self.assertIn(f"Inspect sample {i}.", task)
                    self.assertIn(prompt("recall.method_link", index=i), task)
                    self.assertNotIn(f"test{i}", task)
                self.assertNotIn("Cosine scores", task)
                self.assertNotIn("abc", task)
            self.assertEqual([item["revision"] for item in turn["note_matches"]], ["abc"] * 3)
            self.assertEqual(messages[1]["content"], "task" + ("\n\n" + note if mode == "full" else ""))


class RetrievalInputTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        self.ctx = SimpleNamespace(storage=fixture_store(self), api=self, cfg={"todos": {"embedding_model": "local", "embedding_url": "http://127.0.0.1:11434/api/embed"}})
        self.ctx.cfg["todos"]["recall_selector"] = dict(load(MODULES / "agent_common/config/data/pc-model.yaml")["todos"]["recall_selector"], backend="chat")

    def call(self, name, payload, caller=None):
        self.assertEqual(name, "codec.json_encode")
        return {"text": json.dumps(payload["value"])}

    async def test_embedding_placement_follows_the_effective_pc_profile(self):
        from ai_new.modules.agent_common.config.private import _loader
        from scripts import pc_model
        from unittest.mock import patch

        async def send(name, payload, caller=None):
            self.assertEqual(name, "net.request")
            body = json.loads(payload["body"])
            if startup is not None:
                self.assertEqual(body, dict(startup, input=["sample"]),
                                 "The resident warmup and live embedding must request the same model and options.")
            if expected is None:
                self.assertNotIn("num_gpu", body.get("options", {}))
            else:
                self.assertEqual(body["options"]["num_gpu"], expected)
            self.assertFalse(body["truncate"])
            self.assertEqual(body.get("options", {}).get("num_ctx"), window)
            self.assertEqual(body["options"]["num_batch"], resident["embedding_batch_tokens"])
            self.assertEqual(body.get("keep_alive"), keep_alive)
            return dict(ok=True, text='{"embeddings":[[1,0]]}')
        self.ctx.api = SimpleNamespace(acall=send, call=lambda name, data, caller=None:
            {"value": json.loads(data["text"])} if name == "codec.json_decode" else self.call(name, data))
        directory = MODULES / "agent_common/config/data"
        profile = load(directory / "pc-model.yaml")
        defaults = load(directory / "config.default.yaml")
        contract = load(MODULES / "agent_common/demand_engine/data/demands/platform-contract.yaml")
        declared = contract["settings"]["pc"]["todos"]
        resident = contract["settings"]["pc"]["resident"]
        self.assertEqual(declared["embedding_gpu_layers"], 0, "The supplied PC reserves GPU memory for chat and ranking.")
        self.assertLess(declared["embedding_keep_alive"], 0, "Keep the CPU embedding model resident.")
        for route in ("local", "relay"):
            self.ctx.cfg = _loader.resolve(defaults, {"pc_route": route}, profile)
            for overrides in ({}, {"embedding_model": "embedding:alternate", "embedding_keep_alive": 15,
                                   "embedding_gpu_layers": 12, "embedding_context_length": 8192}):
                self.ctx.cfg["todos"].update(overrides)
                expected = overrides.get("embedding_gpu_layers", declared["embedding_gpu_layers"])
                keep_alive = overrides.get("embedding_keep_alive", declared["embedding_keep_alive"])
                window = overrides.get("embedding_context_length", resident["embedding_window"])
                with patch.object(pc_model, "startup_settings", return_value={
                        "todos." + key: value for key, value in overrides.items()}):
                    startup = pc_model.resident_settings()["embedding"]
                self.assertEqual(await _recall.embed(self.ctx, ["sample"]), [[1., 0.]])
        startup = None
        self.ctx.cfg["todos"].pop("embedding_gpu_layers")
        for expected in (None, 12):
            if expected is not None:
                self.ctx.cfg["todos"]["embedding_gpu_layers"] = expected
            self.assertEqual(await _recall.embed(self.ctx, ["sample"]), [[1., 0.]])
        self.ctx.cfg["todos"]["embedding_gpu_layers"] = -1
        with self.assertRaises(_graph.Gap):
            await _recall.embed(self.ctx, ["sample"])

    async def test_original_text_reaches_memory_search_and_rank_paging(self):
        text = "task alpha with unique detail"
        entries = [dict(practice_id=i, id=f"practice/{i}", status="done", input_ref=True,
                        input_map=dict(parts=[dict(kind="input", prefix=0, length=len(text))]))
                   for i in range(1, 5)]
        rec = dict(project="p", ticket="t", id="s", practices=entries)
        session = dict(project="p", ticket="t", id="s", sources={}, practice_id=5, catalog={"context": {}})
        sent = []

        def vector(value):
            sent.append(value)
            return [1, 0] if value == "detail" else [0.3 if "unique detail" in value else -0.5, 1]

        send = offline_vectors(self.ctx, vector)

        async def simulate(name, payload, caller=None):
            self.assertEqual(name, "net.request")
            return send(payload)

        def experience(ctx, sid, turn):
            return {"input": {"messages.1.user": text}, "output": {}}
        with patch.object(self, "acall", simulate, create=True), patch.object(_context, "experience", experience), \
                patch.object(_context, "archive", side_effect=lambda ctx, text: text), \
                patch.object(_context, "resolve", side_effect=lambda ctx, text: text), \
                patch.object(_context, "call", side_effect=lambda ctx, name, **kw: (
                    {"value": json.loads(kw["text"])} if name == "codec.json_decode" else self.call(name, kw))):
            result = await _recall.lookup(self.ctx, rec, dict(query="detail"), session, "test")
            self.assertEqual(sent[0], "detail")
            self.assertTrue(any(text in body for body in sent[1:]), sent)
            self.assertEqual(len(result["matches"]), 3)
            self.assertEqual(result["ranked"], len(entries))
            self.assertIn("suggestion", result["guidance"])
            self.assertIn("weak", result["guidance"])
            fourth = await _context.match(self.ctx, session, result["next"]["arguments"])
            self.assertEqual(fourth["match"]["rank"], 4)
            hits = result["matches"] + [fourth["match"]]
            self.assertEqual(len({hit["number"] for hit in hits}), 4)
            for hit in hits:
                self.assertEqual(hit["text"], text)
                self.assertEqual(hit["part"], "user_input")
                args = {k: hit[k] for k in ("view", "part", "number", "offset", "limit")}
                page = read_archive(self.ctx, rec, args)
                self.assertEqual(hit["text"], page["text"])

    async def test_explicit_tool_search_ranks_each_definition_once(self):
        docs = {key: dict(text=key, origin=dict(name=key)) for key in ("alpha", "beta", "gamma", "delta")}
        trace = {"collection": "tools"}
        async def scores(ctx, query, texts, scope, trace):
            self.assertEqual(query, "find a resource")
            self.assertEqual(texts, {name: name for name in docs})
            return {key: 0.45 if key == "alpha" else 0.15 for key in texts}
        with patch.object(_recall, "dense_scores", scores):
            await _recall.ranked(self.ctx, "find a resource", docs, "tools", trace)
        self.assertEqual(trace["selected"], ["alpha", "beta", "delta"])
        self.assertCountEqual([row["candidate"] for row in trace["ranking"]], docs.keys())


class TodoToolSuggestionTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        self.ctx = SimpleNamespace(storage=fixture_store(self), api=self, cfg=dict(todos=dict(embedding_model="local", embedding_url="http://127.0.0.1:11434/api/embed"),
                                                    llm=dict(context_length=16384)))
        self.ctx.cfg["todos"]["recall_selector"] = dict(load(MODULES / "agent_common/config/data/pc-model.yaml")["todos"]["recall_selector"], backend="chat")
        self.catalog = {name: dict(name=name, desc="Observe " + name, params=[])
                        for name in ("alpha", "beta", "gamma", "delta", "exec")}
        self.session = dict(controls={t["name"]: t for t in _recall.controls()}, catalog=self.catalog,
                            id="example", project="project", ticket="ticket", sources={})
        self.scores = dict(alpha=.9, beta=.8, gamma=.7, delta=.1)

    def call(self, name, payload, caller=None):
        if name == "codec.json_encode":
            return dict(text=json.dumps(payload["value"]))
        if name == "codec.digest":
            return dict(hex="test")
        self.fail(name)

    async def acall(self, name, payload, caller=None):
        if payload.get("local_only"):
            return scripted_selection(name, payload)
        self.assertEqual(name, "llm.input_size")
        return dict(ok=True, exact=False)

    async def test_complete_query_on_both_native_routes_and_no_inheritance(self):
        self.catalog["epsilon"] = dict(name="epsilon", desc="Observe epsilon", params=[])
        transport = self.acall

        async def select_subset(name, payload, caller=None):
            if name == "llm.chat" and payload.get("local_only"):
                choices = selector_numbers(payload["response_format"]["json_schema"]["schema"]["properties"])
                self.assertEqual(choices, [1, 2, 3, 4])
                return dict(ok=True, finish="stop", content=json.dumps(dict(selected=choices[:-1])))
            return await transport(name, payload, caller)

        self.enterContext(patch.object(self, "acall", select_subset))
        for url in ("http://localhost:11434/v1", ""):
            self.ctx.cfg["llm"].update(base_url=url)
            parent = dict(batch=[{}, dict(input="Read", tools=[])], returns=[{}])
            frame = _frames.create(dict(input="Read", tools=[], authored=[dict(start=0, length=4, field="goal")]), 1, "/1")
            frame.update(state="preparing", received=[dict(slot=0, number=2, invocation="1/0", ref="From sibling")])
            frame["available"]["delta"] = 1
            turn = dict(practice_id=5, input_kind="child")
            rec = dict(meta={}, sources={"search/5": "existing"}, stack=[parent, frame])
            self.session["sources"] = rec["sources"]
            with patch.object(_context, "archive", side_effect=lambda ctx, text: text), \
                    patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref), \
                    patch.object(_recall, "dense_scores", AsyncMock(return_value=dict(alpha=.9, beta=.8, gamma=.7,
                                                                                       epsilon=.6))) as scores:
                request = await _execute.prepare(self.ctx, rec, turn, frame, self.session)
            full = rec["sources"]["input/5"]
            self.assertIn("From sibling", full)
            self.assertEqual(scores.await_args.args[1], "Read")
            self.assertNotIn("assignment_length", scores.await_args.args[4])
            self.assertFalse({"todo", "means", "exec", "delta"} & scores.await_args.args[2].keys())
            self.assertIn("done", scores.await_args.args[2])
            self.assertNotIn("memory", scores.await_args.args[2])
            self.assertIn("memory", self.session["controls"])
            self.assertEqual(turn["operation_names"][:4], ["todo", "means", "exec", "memory"])
            self.assertEqual(rec["sources"]["search/5"], "existing")
            self.assertEqual(json.loads(rec["sources"]["search/6"])["query"], "Read")
            self.assertEqual(turn["retrieval"]["offered"], [])
            self.assertEqual(turn["retrieval"]["referenced"], ["alpha", "beta", "gamma"])
            self.assertEqual(turn["tool_lookup"]["shortlist"], ["alpha", "beta", "gamma", "epsilon"])
            rerank = turn["tool_lookup"]["rerank"]
            self.assertIn("Observe epsilon", rerank["request"]["messages"][0]["content"])
            self.assertEqual(rerank["selected"], [1, 2, 3])
            self.assertEqual(frame["available"], {"delta": 1})
            self.assertEqual(len(turn["operation_names"]), len(set(turn["operation_names"])))
            choices = {t["function"]["name"]:t["function"] for t in request["tools"]}
            fields = choices["todo"]["parameters"]["properties"]
            self.assertEqual(set(fields), {*assignment("Inspect"), "receive", "handoff"})
            self.assertEqual(fields["receive"]["description"], _contract.section("descriptions")["receive"])
            body = request["messages"][1]["content"]
            self.assertEqual(body.count("From sibling"), 1)
            self.assertLess(body.index(user_input("Read", "child")), body.index("From sibling"))
            if url:
                self.assertTrue(body.startswith(user_input("Read", "child")))
                self.assertIn(_contract.section("system")["guidance"]["no_calls"], body)
                self.assertNotIn("Attached calls", request["messages"][0]["content"])
                self.assertIn(_contract.section("system")["rules"]["batch"], _recall.manual(next(t for t in _recall.controls() if t["name"] == "todo")))
            self.assertEqual(sum(part["length"] for part in turn["input_map"]["parts"]), len(body))
            self.assertNotIn("response_format", request)
            self.assertTrue(request["tools"])
            expected = {name: [dict(kind="direct")] for name in ("todo", "means", "exec", "memory")}
            expected["delta"] = [dict(kind="frame", number=1)]
            system = request["messages"][0]["content"]
            for position, name in enumerate(("alpha", "beta", "gamma"), 1):
                self.assertEqual(turn["tool_references"][name], [dict(kind="selected", search=6, candidate=position)])
                self.assertNotIn(name, choices)
                self.assertIn("Observe " + name, body)
                self.assertNotIn("Observe " + name, system)
            self.assertNotIn("epsilon", body + system)
            self.assertEqual(turn["tool_sources"], expected)
            self.assertCountEqual([r["function"]["name"] for r in request["tools"]], expected.keys())

    async def test_only_explicit_lookup_shortcuts_exact_name(self):
        turn = dict(practice_id=3)
        with patch.object(_recall, "dense_scores", AsyncMock(return_value=self.scores)) as scores:
            self.catalog["alpha"]["managed_by"] = "delta"
            choices, trace = await _recall.suggest_tools(self.ctx, self.catalog, "alpha", turn)
            limits = load(MODULES / "agent_common/demand_engine/data/demands/platform-contract.yaml")["settings"]["recall"]
            order = sorted(self.scores, key=self.scores.get, reverse=True)
            self.assertEqual(trace["selected"], order[:min(limits["candidates"], limits["automatic_tools"])])
            self.assertEqual([c["name"] for c in choices], trace["selected"])
            choices = await _recall.candidates(self.ctx, list(self.catalog.values()), "alpha", {})
            self.assertEqual([c["name"] for c in choices], ["alpha"])
            scores.assert_awaited_once()

    def test_display_moves_only_the_assignment_and_keeps_archived_offsets(self):
        task = "Send the line."
        context = ["\n\nFrom sibling", "\n\nTool result", "\n\nEarlier task", "\n\nReturned text"]
        original = task + "".join(context)
        kinds = ["input", "received", "result", "assignment", "done"]
        parts = [dict(kind=k, length=len(text)) for k, text in zip(kinds, [task, *context])]
        focus = dict(first=6, origin="Parent assignment", text=original, parts=parts, input_kind="resume")
        origin = "Parent assignment"
        body, mapped = _context.input_text(focus)
        self.assertEqual(body, prompt("user.input", origin=origin, text=task) + "".join(context))
        self.assertEqual(focus["text"], original)
        self.assertEqual([p["kind"] for p in focus["parts"]], kinds)
        self.assertEqual([p["kind"] for p in mapped], kinds)
        self.assertEqual(sum(p["length"] for p in mapped), len(body))
        self.assertEqual(_context.input_text(focus), (body, mapped))
        pointer = dict(kind="pointer", length=5, start=0, original=parts[0])
        shortened = dict(focus, text="saved" + "".join(context), parts=[pointer, *parts[1:]])
        body, mapped = _context.input_text(shortened)
        self.assertEqual(body, prompt("user.input", origin=origin, text="saved") + "".join(context))
        self.assertEqual(mapped[0]["original"], pointer["original"])
        self.assertEqual(body[mapped[0]["prefix"]:mapped[0]["length"] - mapped[0]["suffix"]], "saved")
        self.assertEqual(sum(p["length"] for p in mapped), len(body))

    def test_input_template_infix_keeps_literal_assignment_and_offsets_across_projections(self):
        from ai_new.modules.agent.todos.private import _content, _messages
        task = "literal $origin $text [end] and [User input]"
        origin = "User input"
        rendered = f"[{origin}] {task} [end]"
        payload = dict(kind="input", length=len(task), prefix=0, number=None)
        fresh = dict(first=1, origin=origin, text=task, parts=[payload])
        receipt = "\n\n[Receipt]\nvalue"
        returned = dict(fresh, input_kind="resume", text=task + receipt,
                        parts=[payload, dict(kind="result", length=len(receipt), name="exec")])
        with patch.dict(_contract.section("user"), input="[$origin] $text [end]"):
            messages, native = _messages.compose(fresh, "system")
            self.assertEqual(messages[1]["content"], rendered)
            self.assertEqual(_context.input_text(fresh), (rendered, native))
            for focus in (fresh, returned, dict(returned, input_kind="child")):
                body, mapped = _context.input_text(focus)
                self.assertEqual(body.count(rendered), 1)
                self.assertEqual(len(body), sum(p["length"] for p in mapped))
                spans = [(offset, raw) for p, offset, raw in _content.sections(body, mapped)
                         if p["kind"] == "input"]
                self.assertEqual(spans, [(body.index(task), task)])
            native_returned, _ = _messages.compose(returned, "system")
            self.assertTrue(native_returned[1]["content"].startswith(rendered))
            unmapped = dict(kind="input", length=len(rendered))
            self.assertEqual(list(_content.sections(rendered, [unmapped])), [])
            data = {"input": {"messages.1.user": rendered}}
            self.assertEqual(_content.digests({"status": "done"}, data, 1000)["input"], "")
        with patch.dict(_contract.section("user"), field="[$key] $value [end]"):
            fields = assignment(task)
            row, = _format.handoffs([fields])
            part = dict(kind="assignment", authored=row["authored"])
            self.assertEqual(_content.assignment_text(part, row["input"]), "\n".join(fields.values()))
            self.assertEqual(_content.assignment_text(dict(kind="assignment"), row["input"]), "")

    async def test_scores_follow_definitions_and_retain_source_and_rank(self):
        tools = [dict(name="first", desc="Description one."), dict(name="second", desc="Description two.")]
        trace = dict(collection="tools")
        documents = {t["name"]: _recall.tool_document(self.ctx, t) for t in tools}
        with patch.object(_recall, "dense_scores", AsyncMock(return_value=dict(first=.8123, second=-.25))):
            await _recall.ranked(self.ctx, "query", documents, "tools", trace)
        rows = trace["ranking"]
        self.assertEqual([(r["candidate"], r["rank"], r["cosine"], r["description"]) for r in rows],
                         [("first", 1, .8123, "Description one."), ("second", 2, -.25, "Description two.")])
        guide = render_guide(dict(tool_lookup={"state": "matched"}), tools)
        self.assertNotIn("0.8123", guide)
        result = _recall.tool_matches(self.ctx, "query", tools, dict(matches=rows))
        self.assertLess(result.index("Description one."), result.index("Description two."))
        expected = [prompt("tool_matches.ranking")]
        for row in rows:
            item = prompt("directory.item", name=row["candidate"], purpose=json.dumps(row["description"]))
            expected.append(prompt("tool_matches.ranked", rank=row["rank"], item=item))
        self.assertEqual(result, "\n".join(expected))
        self.assertNotIn("0.8123", result)
        self.assertNotIn("-0.2500", result)

    async def test_embedding_failure_does_not_choose_an_operation(self):
        turn = dict(practice_id=3)
        with patch.object(_recall, "dense_scores", side_effect=_graph.Gap("offline")):
            choices, trace = await _recall.suggest_tools(self.ctx, self.catalog, "alpha", turn)
        self.assertEqual(choices, [])
        self.assertEqual(turn["tool_lookup"]["error"], "offline")
        self.assertIn("unavailable", render_guide(turn, choices))

    def test_large_receipt_is_archived_without_becoming_intent(self):
        frame = _frames.create(dict(input="Task", tools=[]))
        body = "x" * 22000 + "tail"
        prior = dict(name="exec", invocation="1/0/0", number=1, result=1, received_at=2,
                     ok=True, ref=dict(bytes=len(body), value=body))
        frame["history"] = [dict(owner=1, returns=[dict(number=2, invocation="1/0",
                                    ref=dict(value="reply"), evidence=[prior])])]
        with patch.object(_context, "resolve", side_effect=lambda ctx, item: item["value"]):
            text, parts = _frames.assemble(self.ctx, frame)
        self.assertEqual(_recall.triggers(dict(frame, previous=1), text, parts), [])
        focus = dict(first=3, text=text, parts=parts)
        self.assertTrue(_context._reduce(focus))
        pointer = next(item for item in parts if item["kind"] == "pointer")
        self.assertEqual(pointer["original"]["invocation"], prior["invocation"])
        archived = text[pointer["start"]:pointer["start"]+pointer["original"]["length"]]
        self.assertTrue(archived.endswith(body))

    def test_short_receipts_can_be_paged_without_losing_the_latest_result(self):
        text = "goal"*200 + "z"*800 + "latest"
        parts = [dict(kind="input", number=1, length=800)]
        receipts = []
        for i in range(21):
            parts.append(dict(kind="result", slot=i, length=40 if i<20 else 6, name="exec", ok=True))
            receipts.append(dict(header="exec result", ref=dict(chars=40)))
        focus = dict(text=text, parts=parts, receipts=receipts, first=22)
        self.assertTrue(_context._reduce(focus))
        self.assertTrue(focus["text"].startswith("goal"))
        self.assertTrue(focus["text"].endswith("latest"))
        self.assertEqual(parts[1]["original"], dict(kind="history", start=800, length=800))

    def test_overflow_preserves_the_active_goal_until_history_and_returns_are_paged(self):
        lengths = [510, 2400, 910]
        parts = [dict(kind=kind, length=size, number=i, slot=0) for i, (kind, size) in
                 enumerate(zip(("input", "assignment", "done"), lengths))]
        focus = dict(text="A"*510 + "B"*2400 + "C"*910, parts=parts, first=7)
        for i in (1, 2):
            kind = ("input", "assignment", "done")[i]
            self.assertTrue(_context._reduce(focus))
            self.assertEqual(parts[i]["original"]["kind"], kind)
            self.assertEqual(parts[i]["start"], sum(lengths[:i]))
        self.assertTrue(_context._reduce(focus))
        self.assertEqual(parts[0]["kind"], "input")
        self.assertEqual(parts[1]["original"]["kind"], "outputs")
        self.assertEqual(parts[1]["original"]["length"], 3310)
        self.assertFalse(_context._reduce(focus))
        self.assertTrue(focus["text"].startswith("A"*510))

    def test_multiline_assignment_excerpts_keep_configured_edges_and_source_offsets(self):
        from pathlib import Path
        import tempfile
        import yaml
        from hive_policy import load_policy
        from _prompt_fixture import DEMANDS

        def check(edge):
            for header in ("", "[Caller]\n"):
                body = " \r\nΩ\n" + "a\n😀b" * edge + "\nEnd\n "
                field = dict(field="goal", start=len(header), length=len(body))
                part = dict(authored=[field]) if header else {}
                excerpt, spans = _context.assignment_excerpt(header + body, part)
                offset = len(header) + edge
                gap = _contract.text("recall", "assignment_gap", start=offset, length=len(body) - edge - edge)
                self.assertEqual(excerpt, header + body[:edge] + "\n" + gap + "\n" + body[-edge:],
                                 "Assignment excerpt differs from the configured character ranges.")
                self.assertEqual([(s["source_start"], s["length"]) for s in spans],
                                 [(len(header), edge), (len(header) + len(body) - edge, edge)])
                query = _recall.content.assignment_text(dict(authored=spans), excerpt)
                self.assertEqual(query, body[:edge] + "\n" + body[-edge:])
                for head, tail in ((" ", "z"), ("a", "\t"), ("\n", " ")):
                    raw = head * edge + "omitted" + tail * edge
                    field = dict(field="goal", start=len(header), length=len(raw))
                    excerpt, spans = _context.assignment_excerpt(header + raw, dict(authored=[field]))
                    expected = head * edge + "\n" + tail * edge
                    self.assertEqual(_recall.content.assignment_text(dict(authored=spans), excerpt), expected)
                    ranges = [dict(span, start=span["source_start"]) for span in spans]
                    original = dict(kind="input", length=len(header + raw), authored=ranges, number=1)
                    self.assertEqual(list(_recall.content.current_assignment({}, header + raw, original)),
                                     [head * edge, tail * edge])
                for length in (edge, edge + edge):
                    sample = body[:length]
                    text, (span,) = _context.assignment_excerpt(sample, {})
                    self.assertEqual(text, sample)
                    self.assertEqual((span["source_start"], span["start"], span["length"]), (0, 0, length))

        platform = load(DEMANDS / "platform-contract.yaml")
        check(platform["settings"]["context"]["assignment_edge_chars"])
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            (path / "ticket-fork.yaml").write_bytes((DEMANDS / "ticket-fork.yaml").read_bytes())
            platform["settings"]["context"]["assignment_edge_chars"] = 9
            (path / "platform-contract.yaml").write_text(yaml.safe_dump(platform), encoding="utf-8")
            with patch.object(_context, "policy", load_policy(path, {})):
                check(9)

    def test_long_checklist_excerpts_preserve_literal_fields_and_ranges(self):
        original = assignment("Test the submitted file.")
        original["context"] = "begin" + " middle" * 9000 + "end"
        item, = _format.handoffs([original], shared=True)
        text = item["input"] + "\nStep 1\nCheck both edges."
        step = dict(field="step", start=text.index("Check both"), length=len("Check both edges."))
        part = dict(kind="input", number=1, length=len(text), authored=[*item["authored"], step])
        excerpt, spans = _context.assignment_excerpt(text, part)
        self.assertIn(original["goal"], excerpt)
        self.assertIn(original["expected_output"], excerpt)
        self.assertIn("Check both edges.", excerpt)
        self.assertNotIn(" middle"*500, excerpt)
        for span in spans:
            a, b, size = span["start"], span["source_start"], span["length"]
            self.assertEqual(excerpt[a:a+size], text[b:b+size])
        query = _recall.content.assignment_text(dict(part, authored=spans), excerpt)
        self.assertNotIn("offset", query)
        self.assertNotIn("Step 1", query)
        self.assertIn(original["constraints"], query)

    async def test_long_input_is_embedded_in_order_without_truncation(self):
        text, segments, trace = "0123456789abcdefg", [], {}

        async def embed(ctx, inputs):
            part = inputs[0]
            if len(part) > 4:
                raise _graph.Gap("Input exceeds context length")
            segments.append(part)
            return [[1, 0] if part[0] == "0" else [0, 1]]

        with patch.object(_recall, "embed", embed):
            result = await _recall.full_query(self.ctx, "tools", text, trace)
        self.assertEqual("".join(segments), text)
        self.assertEqual(trace["query_segments"], list(map(len, segments)))
        self.assertAlmostEqual(result[0] / result[1], 4 / 13)

    def test_return_preserves_assignment_and_reply_or_leaves_parent_waiting(self):
        parent = _frames.create(dict(input="Compare", tools=[]))
        parent.update(owner=3, state="children", returns=[], batch=[dict(input="Find A", tools=[])])
        child = _frames.child(parent)
        child["state"] = "returning"
        rec = dict(stack=[parent, child], meta=dict(successful=[]))
        turn = dict(practice_id=4)
        with patch.object(_context, "archive", side_effect=["Report A", OSError("full")]):
            with self.assertRaisesRegex(OSError, "full"):
                _execute.finish(self.ctx, rec, child, turn, dict(input="Report A"))
        self.assertEqual(parent["state"], "waiting_child")
        self.assertEqual(parent["waiting"], child["destination"])
        self.assertEqual(parent["returns"], [])
        with patch.object(_context, "archive", side_effect=lambda ctx, text: text) as archive:
            _execute.finish(self.ctx, rec, child, turn, dict(input="Report A"))
            archive.assert_called_with(self.ctx, "Find A")
        self.assertEqual(rec["stack"], [parent])
        self.assertEqual(parent["returns"][0]["ref"], "Report A")
        self.assertEqual(parent["returns"][0]["assignment"], "Find A")

    async def test_slot_uses_issuing_decision_and_current_catalog(self):
        for offered, present in ((True, True), (False, True), (True, False)):
            item = dict(name="alpha", arguments={})
            frame = _frames.create(dict(input="Report", tools=[item]), 3, "/1")
            owner = dict(practice_id=3, offered=["alpha"] if offered else [],
                         retrieval=dict(automatic=True, offered=[] if offered else ["alpha"]))
            rec = dict(practices=[owner, dict(practice_id=4)],
                       meta=dict(successful=[], practice_seq=4), sources={})
            session = dict(self.session, catalog=self.catalog if present else {})
            with patch.object(_execute, "environment", AsyncMock(return_value=session)), \
                    patch.object(_context, "archive", side_effect=lambda ctx, text: text), \
                    patch.object(self.ctx.api, "acall", AsyncMock(return_value=dict(ok=True))) as dispatch:
                invocation, environment = await _execute.dispatch_slot(self.ctx, rec, frame, {})
                await _execute.execute_slot(self.ctx, rec, frame, environment, invocation, "")
            self.assertEqual(frame["results"][0]["ok"], offered and present)
            self.assertEqual(frame["results"][0]["collected_after"], 4)
            self.assertEqual(dispatch.await_count, int(offered and present))
            if offered and present:
                route, payload = dispatch.await_args.args
                self.assertEqual((route, payload["name"], payload["args"]), ("tools.execute", "alpha", {}))
                self.assertEqual(payload["session"]["invocation_id"], invocation)
            self.assertEqual(owner["observations"][invocation], frame["results"][0])
            self.assertEqual(frame["available"], {})
