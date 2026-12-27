"""Check the wire contract without executing model output."""
import json
from itertools import product
from ai_new.modules.agent_test.private._prompt_fixture import read_archive, native_reply, assigned, assignment, MODULES, load
from ai_new.modules.agent_test.private._prompt_fixture import bind_case, SessionRecord, guide as render_guide
from ai_new.modules.agent_test.private._prompt_fixture import selector_choices, selector_numbers
from ai_new.modules.agent.todos.private import _completion, _contract
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from ai_new.modules.agent.todos.private import _context, _execute, _format, _frames, _graph, _recall
from ai_new.modules.agent.todos.private import _schema


def schema_request(tools, indices=()):
    return dict(response_format=_schema.correction(tools, indices))


def decision_request(tools, turn):
    return schema_request(tools) if turn["decision_mode"] == "json_schema" else dict(tools=tools)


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

    def test_corrective_response_may_contain_a_single_unambiguous_native_batch(self):
        def decide(calls, text=""):
            answer = dict(content=text, finish="stop", tool_calls=[dict(function=c) for c in calls])
            return _format.decision(answer, schema_request(self.response), dict(decision_mode="json_schema"))
        first = dict(name="memory", arguments=dict(query="a"))
        second = dict(name="memory", arguments=dict(query="b"))
        self.assertEqual(decide([first, second]), ([first, second], None))
        with self.assertRaises(_graph.Gap):
            decide([first], '{"reply":"another decision"}')
        with self.assertRaises(_graph.Gap):
            decide([first, dict(name="unavailable", arguments={})])

    def test_schema_call_decoding_is_not_a_repair(self):
        from ai_new.modules.agent.todos.private import _compare
        call = dict(name="memory", arguments=dict(query="a"))
        request = dict(response_format=_schema.correction(self.response))
        for obj, expected in [(dict(calls=[call]), ([call], None)), (dict(reply="plain"), ([], "plain"))]:
            result = dict(finish="stop", content=json.dumps(obj))
            turn = dict(decision_mode="json_schema")
            self.assertEqual(_format.decision(result, request, turn), expected)
            self.assertNotIn("format_repairs", turn)
            preview = _compare._preview(result, request)
            self.assertEqual(preview["verdict"], "Proposed" if "calls" in obj else "Reply")
            self.assertEqual(preview["repairs"], [])

    def test_fitted_grammar_is_enforced_without_rebuilding_after_the_response(self):
        from ai_new.modules.agent.todos.private import _compare
        request = dict(response_format=_schema.correction(self.response, allow_reply=False))
        refused = dict(finish="stop", content=json.dumps(dict(reply="I have completed it.")))
        call = dict(name="memory", arguments=dict(query="request"))
        accepted = dict(finish="stop", content=json.dumps(dict(calls=[call])))
        native = dict(finish="tool_calls", tool_calls=[dict(function=call)])
        with patch.object(_schema, "correction", side_effect=AssertionError("Submission rebuilt after inference")):
            with self.assertRaises(_graph.Gap):
                _format.decision(refused, request, {})
            self.assertEqual(_compare._preview(refused, request)["verdict"], "Rejected")
            for candidate in (accepted, native):
                self.assertEqual(_format.decision(candidate, request, {}), ([call], None))
                self.assertEqual(_compare._preview(candidate, request)["verdict"], "Proposed")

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

    def test_public_note_responses_are_bound_to_visible_indices_without_mandatory_use(self):
        from ai_new.modules.agent.todos.private import _compare, _content
        questions = {"2": "First situation. Apply here?", "5": "Second situation. Apply here?"}
        form = _schema.correction(self.response, [2, 5], note_questions=questions)
        schema = form["json_schema"]["schema"]
        for branch in schema["anyOf"]:
            self.assertEqual(branch["required"][0], "note_responses")
            field = branch["properties"]["note_responses"]
            self.assertEqual(field["required"], ["2", "5"])
            self.assertFalse(field["additionalProperties"])
            self.assertEqual({k: v["description"] for k, v in field["properties"].items()}, questions)
        responses = {"2": dict(applies_to_current_practice="yes", use_checklist="no", how=None),
                     "5": dict(applies_to_current_practice="no", use_checklist="undecided", how="Any text.")}
        call = dict(name="memory", arguments=dict(query="a"))
        for obj, expected in [(dict(calls=[call]), ([call], None)), (dict(reply="plain"), ([], "plain"))]:
            text = json.dumps(dict(note_responses=responses, **obj))
            result = dict(finish="stop", content=text)
            turn = dict(decision_mode="json_schema", note_response_indices=[2, 5], note_questions=questions,
                        messages=[dict(role="assistant", content=text)])
            self.assertEqual(_format.decision(result, dict(response_format=form), turn), expected)
            self.assertEqual(turn["note_responses"], responses)
            self.assertEqual(turn["messages"][0]["content"], text)
            self.assertNotIn("format_repairs", turn)
            submitted = list(_content.submitted_decisions(turn))
            self.assertEqual(submitted, [(expected[1] or "", turn.get("tool_calls", ()))])
            preview = _compare._preview(result, dict(response_format=form))
            self.assertEqual(preview["verdict"], "Proposed" if "calls" in obj else "Reply")

    def test_note_choices_are_independent_and_have_no_execution_effect(self):
        options = ("yes", "no", "undecided")
        fields = _contract.input_policy()["note_response_fields"]
        for name in ("applies_to_current_practice", "use_checklist"):
            self.assertEqual(fields[name]["enum"], list(options))
            self.assertTrue(all(type(value) is str for value in fields[name]["enum"]))
        self.assertEqual(_contract.note_choices(), '"yes", "no", "undecided"')
        for applies, use, how in product(options, options, (None, "Unverified claim.")):
            choice = dict(applies_to_current_practice=applies, use_checklist=use, how=how)
            result = dict(finish="stop", content=json.dumps(dict(note_responses={"1": choice}, reply="Done")))
            turn = dict(decision_mode="json_schema", note_response_indices=[1])
            self.assertEqual(_format.decision(result, schema_request(self.response, [1]), turn), ([], "Done"))
            self.assertNotIn("tool_calls", turn)
            self.assertEqual(turn["note_responses"]["1"], choice)
        with patch.dict(fields["use_checklist"], enum=[True, False, "undecided"]):
            with self.assertRaisesRegex(ValueError, "quoted strings"):
                _schema.note_response_schema([1])

    def test_string_note_schema_is_rejected_before_replay(self):
        from ai_new.modules.agent.todos.private import _compare
        from ai_new.modules.agent_common.llm.private import _client
        current = _schema.correction(self.response, [1], note_questions={"1": "Use here?"})
        wire = _client.ollama_grammar(current["json_schema"]["schema"])
        for branch in wire["anyOf"]:
            branch["properties"]["note_responses"]["properties"]["1"] = dict(
                type="string", minLength=1, description="Use here?")
        body = dict(format=wire, options={}, messages=[dict(role="user", content="Test")])
        with self.assertRaisesRegex(ValueError, "structured choices"):
            _compare._request(SimpleNamespace(codec=json),
                              dict(wire=[dict(request=json.dumps(body))], exchange=0, edits=[],
                                   recorded=dict(messages=body["messages"], response_format=current)))
        result = dict(finish="stop", content='{"note_responses":{"1":"Old answer"},"reply":"Legacy"}')
        self.assertEqual(_compare._preview(result, dict(response_format=current))["verdict"], "Rejected")
        with self.assertRaisesRegex(_graph.Gap, "applies_to_current_practice"):
            _format.decision(result, dict(response_format=current), dict(decision_mode="json_schema", note_response_indices=[1]))

    def test_note_response_grammar_and_validator_reject_invalid_shapes_before_dispatch(self):
        from ai_new.modules.agent_common.llm.private import _client
        import fastjsonschema
        schema = _schema.correction(self.response, [3], note_questions={"3": "Apply here?"})
        validate = fastjsonschema.compile(_client.ollama_grammar(schema["json_schema"]["schema"]))
        example = dict(applies_to_current_practice="no", use_checklist="yes", how=None)
        call = dict(name="memory", arguments=dict(query="test"))
        bad = ["File ready.", None, {}, dict(example, extra="no"), dict(example, how=""),
               dict(example, how=False), dict(example, how=[]), dict(example, use_checklist=True),
               dict(example, applies_to_current_practice="maybe"),
               *({k: v for k, v in example.items() if k != missing} for missing in example)]
        for value in [*bad, dict(example, how="  ")]:
            doc = dict(note_responses={"3": value}, calls=[call])
            if value in bad:
                with self.assertRaises(fastjsonschema.JsonSchemaException):
                    validate(doc)
            turn = dict(decision_mode="json_schema", note_response_indices=[3])
            with self.assertRaisesRegex(_graph.Gap, 'note_responses.*"3".*use_checklist.*"undecided".*how'):
                _format.decision(dict(finish="stop", content=json.dumps(doc)), dict(response_format=schema), turn)
            self.assertNotIn("tool_calls", turn)
            self.assertNotIn("note_responses", turn)
            self.assertNotIn("format_repairs", turn)

    def test_note_question_contract_checks_the_visible_section_and_both_alternatives(self):
        from ai_new.modules.agent.todos.private import _inputs
        questions = {"3": "Current situation. Use here?", "7": "Other situation. Use here?"}
        messages = [dict(role="system", content="Base\n" + "\n".join(questions.values()))]
        mapping = dict(system_order=["base", "notes"], system_ends=[4, len(messages[0]["content"])])
        turn = dict(input_map=mapping, note_response_indices=[3, 7], note_questions=questions)
        for stale in ({"3": "Missing"}, {**questions, "8": "Extra"}, {**questions, "7": " "}):
            with self.assertRaisesRegex(ValueError, "Note response contract"):
                _schema.correction(self.response, [3, 7], note_questions=stale)
        fmt = _schema.correction(self.response, [3, 7], note_questions=questions)
        _inputs._check_note_contract(turn, messages, fmt, [3, 7])
        for replacement in ("Stale", "Extra Other"):
            mutated = [dict(messages[0], content=messages[0]["content"].replace("Other", replacement))]
            mapping["system_ends"][-1] = len(mutated[0]["content"])
            with self.assertRaisesRegex(ValueError, "displayed questions"):
                _inputs._check_note_contract(turn, mutated, fmt, [3, 7])
        mapping["system_ends"][-1] = len(messages[0]["content"])
        missing = json.loads(json.dumps(fmt))
        missing["json_schema"]["schema"]["anyOf"].pop()
        with self.assertRaisesRegex(ValueError, "Note response contract"):
            _inputs._check_note_contract(turn, messages, missing, [3, 7])
        for index in range(len(fmt["json_schema"]["schema"]["anyOf"])):
            stale = json.loads(json.dumps(fmt))
            branch = stale["json_schema"]["schema"]["anyOf"][index]
            branch["properties"]["note_responses"]["properties"]["7"]["description"] = "Stale"
            with self.assertRaisesRegex(ValueError, "Note response contract"):
                _inputs._check_note_contract(turn, messages, stale, [3, 7])

    def test_missing_or_invalid_public_responses_block_all_calls_and_literal_repair(self):
        call = dict(name="memory", arguments=dict(query="a"))
        for text in ("hello", '{"reply":"hello"}', '{"note_responses":{"1":"a","1":"b"},"reply":"hi"}',
                     *(json.dumps(dict(note_responses=bad, calls=[call])) for bad in
                       [None, [], {}, {"1": False}, {"1": " "}, {"1": ""}, {"2": "a"}, {"1": "a", "2": "b"}])):
            with self.subTest(text=text):
                turn = dict(decision_mode="json_schema", note_response_indices=[1])
                with self.assertRaisesRegex(_graph.Gap, 'note_responses.*"1"'):
                    _format.decision(dict(finish="stop", content=text), schema_request(self.response, [1]), turn)
                self.assertTrue(turn["format_error"])
                self.assertNotIn("note_responses", turn)
                self.assertNotIn("format_repairs", turn)
        result = dict(finish="tool_calls", tool_calls=[dict(function=call)])
        with self.assertRaisesRegex(_graph.Gap, "note_responses"):
            _format.decision(result, schema_request(self.response, [1]), dict(decision_mode="json_schema", note_response_indices=[1]))
        empty = dict(decision_mode="json_schema", note_response_indices=[])
        self.assertEqual(_format.decision(result, schema_request(self.response), empty), ([call], None))
        self.assertEqual(_schema.correction(self.response, []), _schema.correction(self.response))

    def test_single_quoted_array_is_repaired_before_both_correction_channels_are_checked(self):
        tools = _schema.signatures([dict(name="exec", params=[
            dict(name="argv", type="array", items=dict(type="string"), required=True)])])
        value = r"""['sh', '-c', 'cat << \'EOF\'\n"quoted"\nEOF', "don't", 'C:\\data\\test']"""
        expected = ["sh", "-c", "cat << 'EOF'\n\"quoted\"\nEOF", "don't", r"C:\data\test"]
        op = dict(name="exec", arguments=dict(argv=value))
        native = dict(finish="stop", tool_calls=[dict(function=op, id="original")], content="")
        text = dict(finish="stop", content=json.dumps(dict(calls=[op])))
        for result in (native, text):
            turn = dict(decision_mode="json_schema")
            request = schema_request(tools)
            with patch.object(_format, "_check_correction", wraps=_format._check_correction) as check:
                operations, reply = _format.decision(result, request, turn)
            self.assertIsNone(reply)
            self.assertEqual(operations, [dict(name="exec", arguments=dict(argv=expected))])
            check.assert_called_once_with({"calls": operations}, request["response_format"]["json_schema"]["schema"], ())
            self.assertIn("single-quoted", turn["format_repairs"][0])
            self.assertEqual(turn["format_repairs"][1:], [_contract.text("repair", "native")] if result is native else [])
            self.assertEqual(op["arguments"]["argv"], value)
        self.assertEqual(self.parse(dict(name="memory", arguments=dict(query=value)))[0]["arguments"]["query"], value)

    def test_one_literal_label_survives_native_and_corrected_batches_without_splitting(self):
        from _prompt_fixture import MODULES, load
        builtins = load(MODULES / "agent/todos/data/builtins.yaml")
        tools = _schema.signatures([dict(name="checklist", **builtins["checklist"])])
        args = dict(action="save", path="one / label", step="Inspect", overview="Review")
        op = dict(name="checklist", arguments=args)
        native = dict(finish="stop", content="", tool_calls=[dict(function=op)])
        text = dict(finish="stop", content=json.dumps(dict(calls=[op])))
        for mode, result in (("native", native), ("json_schema", native), ("json_schema", text)):
            turn = dict(decision_mode=mode)
            items, reply = _format.decision(result, decision_request(tools, turn), turn)
            self.assertIsNone(reply)
            self.assertEqual(items, [dict(name="checklist", arguments=dict(args, path=["one / label"]))])
            self.assertEqual(args["path"], "one / label")
            self.assertIn("literal label", turn["format_repairs"][0])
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
        tools = [context, _schema.checklist_choices(checklist, [dict(index=4)])]
        native = _schema.native_signatures(tools)
        request = schema_request(_schema.signatures(tools))
        schema = request["response_format"]["json_schema"]["schema"]
        validate = fastjsonschema.compile(schema)
        shown = _schema.decision_forms(schema, _contract.input_policy()["signature_help"])
        for name, field in (("context", "source"), ("checklist", "checklist_id")):
            prop = next(t["function"] for t in native if t["function"]["name"] == name)
            self.assertIn(prop["parameters"]["properties"][field]["description"], shown)

        def check(name, args, invalid=None):
            call = dict(name=name, arguments=args)
            body = dict(calls=[call])
            candidates = [(dict(tools=native), dict(finish="tool_calls", tool_calls=[dict(function=call)])),
                          (request, dict(finish="stop", content=json.dumps(body)))]
            if invalid is None:
                self.assertEqual(validate(body), body)
            else:
                with self.assertRaises(fastjsonschema.JsonSchemaException):
                    validate(body)
            for channel, output in candidates:
                if invalid is None:
                    self.assertEqual(_format.decision(output, channel, {}), ([call], None))
                    continue
                with self.assertRaises(_graph.Gap) as error:
                    _format.decision(output, channel, {})
                self.assertIn(f"call[1].{name}.arguments.{invalid}", str(error.exception))
                if invalid == "source":
                    self.assertIn('context(action="list")', str(error.exception))

        for action in ("status", "list"):
            check("context", dict(action=action))
        for args in (dict(action="read", source="input/1"), dict(action="match", source="search/1", rank=1)):
            check("context", args)
            for blank in ("", " \t\n"):
                check("context", dict(args, source=blank), "source")
        run = dict(action="run", input=assignment("Check"))
        check("checklist", dict(run, index=4))
        check("checklist", dict(action="open", path=["Group"]))
        check("checklist", dict(action="save", path=["Group"], overview="Review", step="Inspect"))
        for args in (dict(action="open", checklist_id="known"), dict(run, checklist_id="known")):
            check("checklist", args)
            check("checklist", dict(args, revision="observed"))
            for blank in ("", " \t\n"):
                check("checklist", dict(args, checklist_id=blank), "checklist_id")
                check("checklist", dict(args, revision=blank), "revision")

    def test_run_wraps_assignments_without_selecting_a_checklist(self):
        from _prompt_fixture import MODULES, load
        spec = dict(name="checklist", **load(MODULES / "agent/todos/data/builtins.yaml")["checklist"])
        tools = _schema.signatures([_schema.checklist_choices(spec, [dict(index=2), dict(index=3)])])
        values = assignment("Compare versions")

        def run(**options):
            fn = dict(name="checklist", arguments=dict(action="run", **values, **options))
            return _format.parse_native([dict(function=fn)], tools, {})[0]["arguments"]

        for selector in (dict(index=2), dict(checklist_id="version", revision="current")):
            self.assertEqual(run(**selector), dict(action="run", input=values, **selector))
        with self.assertRaisesRegex(_graph.Gap, r"index=2, index=3.*known checklist_id.*input contains"):
            run()
        with self.assertRaisesRegex(_graph.Gap, "disagree"):
            run(index=2, input=dict(values, goal="Different"))
        with self.assertRaises(_graph.Gap):
            run(index=2, checklist_id="version")

    def test_duplicate_handoff_fields_require_exact_agreement(self):
        value = assignment("Inspect")
        op = dict(name="todo", arguments=dict(input=value, **value))
        turn = {}
        self.assertEqual(self.parse(op, turn=turn), [dict(name="todo", arguments=dict(input=value))])
        self.assertIn("identical", turn["format_repairs"][0])
        op["arguments"]["constraints"] = value["constraints"] + " "
        with self.assertRaisesRegex(_graph.Gap, "disagree on constraints"):
            self.parse(op)

    def test_invalid_corrections_keep_the_schema_for_both_channels(self):
        bad = dict(name="memory", arguments=dict(query=42))
        for response in (dict(content=json.dumps(dict(calls=[bad]))),
                         dict(content="", tool_calls=[dict(function=bad)]),
                         dict(content='{"reply":'), dict(content="reply", tool_calls=[dict(function=bad)])):
            turn = dict(practice_id=2, messages=[response], decision_mode="json_schema")
            with self.assertRaises(_graph.Gap) as error:
                _format.decision(dict(response, finish="stop"), schema_request(self.response), turn)
            self.assertTrue(_execute.rejection(turn, str(error.exception))["schema_retry"])

    def test_reply_encoding_follows_the_selected_channel(self):
        from ai_new.modules.agent.todos.private import _compare
        for text in ("A-9", "  heading\r\n  body\t  ", "Finished.", "Do not run anything."):
            result = dict(ok=True, content=text, finish="stop", tool_calls=[])
            turn = dict(decision_mode="json_schema")
            self.assertEqual(_format.decision(result, dict(tools=self.response), {}), ([], text))
            with self.assertRaises(_graph.Gap):
                _format.decision(result, schema_request(self.response), turn)
            self.assertEqual(result["content"], text)
            self.assertNotIn("format_repairs", turn)
            result["content"] = json.dumps(dict(reply=text))
            self.assertEqual(_format.decision(result, schema_request(self.response), turn), ([], text))
            preview = _compare._preview(result, dict(response_format=_schema.correction(self.response)))
            self.assertEqual((preview["verdict"], preview["text"]), ("Reply", text))

    def test_schema_rejects_unframed_and_incomplete_decisions(self):
        bad_text = ("", "  ", "\ud800", '{"reply":', '{"reply":"ok","reply":"x"}',
                    '{"calls":[]}', '{"calls":[],"reply":"ok"}', '["bad"', '{}',
                    'before {"reply":"ok"}', 'reply: "unfinished"', "unknown_tool(x=2)",
                    "exec(", "prefix\ntodo(input='x')", "<tool_call>broken", "truncated</tool_call>",
                    "<|tool_call_start|>", "<think>unfinished", "```json\n{", "[tool_call]")
        answers = [dict(finish="stop", content=text) for text in bad_text]
        answers += [dict(finish=reason, content="partial") for reason in ("length", "intercepted", "tool_calls")]
        answers += [dict(finish="stop", content="not successful", ok=False)]
        for answer in answers:
            turn = dict(decision_mode="json_schema")
            with self.assertRaises(_graph.Gap, msg=repr(answer)):
                _format.decision(answer, schema_request(self.response), turn)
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
                _format.decision(result, schema_request(tools), dict(decision_mode="json_schema"))
        for args in ("{'query':'a', 'query':'b'}", "{'Query':'a','query':'b'}", "{'query': 'x' * 3}"):
            with self.assertRaises(_graph.Gap):
                self.parse(dict(name="memory", arguments=args))

    def test_empty_and_tool_shaped_text_request_a_decision_without_running_it(self):
        square = '[tool_call]\n{"name":"exec","arguments":{}}\n[/tool_call]'
        for text in ("", "  ", "todo(input={'goal': 'demo'})", '<tool_call>{"action":"save"}</tool_call>',
                     square, 'done({"input":{"message":"text"}})', 'todo({"input":"x"})',
                     '{"here":[{"name":"exec","arguments":{}}]}', '{"todo":{"goal":"read","input":{}}}',
                     '{"function":{"name":"todo","arguments":{}}}', '{"name":"exec","arguments":{}}'):
            frame = _frames.create(dict(input="practice", tools=[]))
            rec = dict(stack=[frame], meta=dict(successful=[]), messages=[])
            turn = self.submit(rec, 1, text)
            self.assertEqual(turn["operation"], "rejected")
            self.assertEqual(turn["status"], "rejected")
            self.assertTrue(frame["diagnostic"]["schema_retry"])
            self.assertEqual(frame["diagnostic"]["submitted"], text)
            self.assertEqual((frame["tools"], rec["messages"]), ([], []))
            literal = dict(finish="stop", content=json.dumps(dict(reply=text)))
            if text.strip():
                self.assertEqual(_format.decision(literal, schema_request(self.response), dict(decision_mode="json_schema")),
                                 ([], text))
        for text in ("Example: todo(input={})", "todo(input={}) is an example", "~~~\ntodo(input={})\n~~~",
                     "Example: " + square):
            self.assertIsNone(_format.envelope_error(text, self.response))

    def test_invalid_unicode_in_corrected_calls_cannot_poison_the_journal(self):
        body = r'{"calls":[{"name":"memory","arguments":{"query":"\ud8c4"}}]}'
        turn = dict(decision_mode="json_schema")
        with self.assertRaisesRegex(_graph.Gap, "query contains an unpaired"):
            _format.decision(dict(content=body, finish="stop"), schema_request(self.response), turn)
        self.assertTrue(turn["format_error"])
        self.assertNotIn("tool_calls", turn)
        valid = r'{"reply":"\ud83d\ude00"}'
        self.assertEqual(_format.correction(valid, schema_request(self.response), {}), ([], "\U0001f600"))
        frame = _frames.create(dict(input="practice", tools=[]))
        rec = dict(stack=[frame], meta=dict(successful=[]), messages=[])
        turn = self.submit(rec, 1, "\ud8c4")
        self.assertEqual(turn["operation"], "rejected")
        json.dumps(turn, ensure_ascii=False).encode("utf-8")

    def test_closing_cannot_discard_later_operations(self):
        close = dict(name="ticket_close", arguments=dict(verdict="accepted"))
        read = dict(name="memory", arguments=dict(query="prior decision"))
        with self.assertRaisesRegex(_graph.Gap, "only as the last call"):
            _frames.schedule([close, read])
        self.assertEqual(_frames.schedule([read, close])[2], [[read, close]])

    def test_assignment_search_preserves_values_and_archive(self):
        item, = _format.handoffs([dict(input=assignment("Read file"))])
        text = item["input"]
        raw = dict(kind="input", length=len(text), prefix=0, number=8, authored=item["authored"])
        query = "\n".join(assignment("Read file").values())
        projected = _recall.content
        self.assertEqual(projected.tool_input(text, [raw], []), query)
        self.assertEqual(projected.tool_input(text, [dict(kind="input", prefix=0, length=len(text))], []), text)
        turn = dict(input_map=dict(parts=[raw]), status="done")
        records = projected.digests(turn, {"input": {"messages.1.user": text}, "output": {}}, 1000)
        self.assertEqual(records["input"], "Input: " + " ".join(query.split()))
        self.assertEqual(records["source"], dict(origin="todo_assignment"))
        calls = [dict(name="todo", arguments=dict(input=assignment("Read file"))),
                 dict(name="memory", arguments=dict(query="dir"))]
        turn["decision_mode"] = "json_schema"
        response = dict(content=json.dumps(dict(calls=calls)), finish="stop")
        self.assertEqual(_format.decision(response, schema_request(self.response), turn), (calls, None))
        records = projected.digests(turn, {"input": {"messages.1.user": text}, "output": {}}, 1000)
        self.assertEqual(records["decision"], "Decision: todo / memory")
        self.assertNotIn("query=dir", records["retrieval"]["output"])
        self.assertTrue(records["calls_only"])

    def test_handoff_is_required_before_any_operation(self):
        valid = assignment("Verify")
        for field in valid:
            for invalid in [None, "  ", 0, [], {}]:
                with self.assertRaises(_graph.Gap):
                    self.schedule(dict(todos=[dict(input=dict(valid, **{field: invalid}))]))
            with self.assertRaises(_graph.Gap):
                self.schedule(dict(todos=[dict(input={k:v for k,v in valid.items() if k != field})]))
        for args in (dict(input="bare"), dict(input=dict(valid, extra="unknown")), dict(input=valid, tools=[]), {}):
            with self.assertRaises(_graph.Gap):
                self.parse(dict(name="todo", arguments=args))
        self.assertEqual(self.schedule(dict(todos=[dict(input=valid)]))[1][0]["input"], assigned("Verify"))

    def test_history_scope_is_a_tool_parameter_only_when_indexed(self):
        specs = {t["name"]: t for t in _recall.controls() if t["name"] in ("session_recall", "done")}
        _execute.with_index(specs)
        call = dict(name="session_recall", arguments={"indexed": "user"})
        self.assertEqual(_format.parse_native([dict(function=call)], _schema.signatures(list(specs.values())), {}), [call])
        with self.assertRaises(_graph.Gap):
            self.parse(call)
        for args in ({"turns": []}, {"turns": [0]}, {"turns": [1], "start": 1}):
            with self.assertRaises(_graph.Gap):
                self.parse(dict(name="session_recall", arguments=args))

    def test_direct_calls_and_delegations_preserve_order(self):
        call = dict(name="memory", arguments={"query":"target"})
        delegate = dict(name="todo", arguments=dict(input=assignment("Read")))
        second = dict(name="todo", arguments=dict(input=assignment("Use"), receive=[1]))
        distinct = [dict(name="memory", arguments=dict(query=q)) for q in ("before", "between", "after")]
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

    def test_provider_envelopes_go_to_correction_not_delivery(self):
        for bar in ("|", "\uff5c"):
            token = bar * 2 + "DSML" + bar * 2
            for text in (f"<{token} calls>\n</{token} calls>", f"<{token} invoke name=\"sample\">"):
                for mode in ("native", "json_schema"):
                    turn = dict(decision_mode=mode)
                    with self.assertRaises(_graph.Gap):
                        _format.decision(dict(finish="stop", content=text), decision_request(self.response, turn), turn)
                    self.assertNotIn("tool_calls", turn)
                literal = json.dumps(dict(reply=text))
                self.assertEqual(_format.correction(literal, schema_request(self.response), {}), ([], text))

    def test_schema_decision_is_atomic_and_can_choose_literal_json(self):
        call = dict(name="todo", arguments=dict(input=assignment("Read")))
        for text in ['{"reply":"A","reply":"B"}', '{"calls":[]}', '{"reply":" "}',
                     json.dumps(dict(calls=[call], reply="B")),
                     json.dumps(dict(calls=[call, dict(name="unknown", arguments={})])),
                     json.dumps(dict(calls=[call, dict(name="todo", arguments={})]))]:
            with self.assertRaises(_graph.Gap):
                _format.correction(text, schema_request(self.response), {})
        literal = json.dumps(call)
        self.assertEqual(_format.correction(json.dumps(dict(reply=literal)), schema_request(self.response), {}), ([], literal))

    def test_flat_native_assignment_is_wrapped_only_when_complete(self):
        turn = {}
        assignment_args = assignment("Read")
        self.assertEqual(self.parse(dict(name="Todo", arguments=assignment_args), turn=turn),
                         [dict(name="todo", arguments=dict(input=assignment_args))])
        self.assertEqual(len(turn["format_repairs"]), 2)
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
        batch = [dict(input="first", tools=[]), dict(input="second", tools=[], receive=[1])]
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
        required = ["todo", "todo.delegate", "checklist.run", "exec", "memory.query", "publish"]
        parent = _frames.create(dict(input="Root"))
        rec = dict(stack=[parent], meta=dict(request_number=3, before_done=required), messages=[], practices=[])
        batch = self.submit(rec, 3, dict(todos=[dict(input="Inspect")]))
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
        rejected = dict(todos=[dict(input="earlier", tools=[])], following=[dict(input="revised", receive=[2], tools=[])])
        turn = self.submit(rec, 9, rejected)
        text, _ = _frames.assemble(None, frame)
        self.assertIn("references itself", turn["error"])
        self.assertNotIn("must be an array", text)
        self.assertIn("archive, number 9, view output", text)
        self.assertIn("revised", text)
        self.assertIn("earlier", text)
        self.assertNotIn("function", text)
        self.assertNotIn("tool_calls", text)
        self.assertEqual(turn["messages"][0]["tool_calls"], native_reply(rejected)["tool_calls"])
        self.submit(rec, 10, dict(todos=[dict(input="fixed", tools=[])]))
        self.assertNotIn("diagnostic", frame)
        self.assertEqual(frame["batch"][0]["input"], assigned("fixed"))

    def test_receive_rejects_invalid_edges_before_dispatch(self):
        for ref in [0, -1, 2, 3, True, "1"]:
            with self.assertRaises(_graph.Gap):
                self.schedule(dict(todos=[dict(input="one"),dict(input="two", receive=[ref])]))

    def test_serial_copy_and_parent_return_survive_nested_work_and_reload(self):
        batch = self.schedule(dict(todos=[dict(input="first task"),dict(input="second task",receive=[1]),
                                         dict(input="independent"),dict(input="compare", receive=[2,1])]))[1]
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
            self.assertEqual(read(second), assigned("second task") + "\n\n[Received from Todo 1 · reply · practice 11]\nout-A")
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
        item = self.parse(dict(name="MEMORY", arguments='{"Query":"  Case-Sensitive  "}'), turn=trace)
        self.assertEqual(item, [dict(name="memory",arguments=dict(query="  Case-Sensitive  "))])
        self.assertTrue(trace["format_repairs"])
        for args in ('{"query":"a","query":"b"}', '{"query":"a","Query":"b"}', '{"query":NaN}', '{"query":'):
            with self.assertRaises(_graph.Gap):
                self.parse(dict(name="memory", arguments=args))

    def test_invalid_native_batch_cannot_execute_a_valid_prefix(self):
        valid = dict(name="memory", arguments=dict(query="query"))
        for op in (valid, dict(name="typo",arguments={}), dict(name="archive",arguments=dict(number=0)),
                   dict(name="done",arguments=dict(input="text")),dict(name="todo",arguments={"tools":[]})):
            frame = _frames.create(dict(input="read",tools=[]))
            rec = dict(stack=[frame],meta=dict(successful=[]))
            turn = self.submit(rec,1,dict(here=[valid, op]))
            self.assertEqual(turn["status"],"rejected")
            self.assertEqual(frame["tools"],[])
            self.assertNotIn("batch",frame)
            self.assertEqual(rec["stack"], [frame])
            self.assertIn("diagnostic", frame)

    def test_direct_archive_and_recall_have_separate_signatures(self):
        call = dict(name="archive", arguments=dict(number=4,view="output"))
        self.assertEqual(self.parse(call),[call])
        for args in ({}, dict(keyword="literal"), dict(offset=10, limit=20), dict(view="input", keyword="needle")):
            current = dict(name="archive", arguments=args)
            self.assertEqual(self.parse(current), [current])
        for args in (dict(number=True), dict(view="output"), dict(result=1),
                     dict(query="x", keyword="x"), dict(number=1,query="wrong",rank=2)):
            with self.assertRaises(_graph.Gap):
                self.parse(dict(name="archive", arguments=args))
        with self.assertRaises(_graph.Gap):
            self.parse(dict(name="memory",arguments=dict(number=4)))

    def test_literal_search_alias_preserves_native_and_correction_sources(self):
        needle = "A ['x'] ? *"
        call = dict(name="archive", arguments=dict(query=needle, view="input", number=8))
        target = dict(name="archive", arguments=dict(keyword=needle, view="input", number=8))
        for channel in ("native", "json_schema"):
            turn = dict(decision_mode=channel)
            result = (dict(finish="stop", content=json.dumps(dict(calls=[call]))) if channel == "json_schema"
                      else dict(finish="tool_calls", tool_calls=[dict(function=call)]))
            operations, _ = _format.decision(result, decision_request(self.response, turn), turn)
            self.assertEqual(operations, [target])
            self.assertIn("query -> keyword", str(turn["format_repairs"]))
            self.assertEqual(call["arguments"]["query"], needle)
        for keyword in (needle, "other"):
            with self.assertRaisesRegex(_graph.Gap, "one spelling"):
                self.parse(dict(name="archive", arguments=dict(keyword=keyword, query=needle)))
        self.assertEqual(self.parse(dict(name="memory", arguments=dict(query=needle)))[0]["arguments"],
                         dict(query=needle))

    def test_rejection_explains_only_the_attempted_operation(self):
        with self.assertRaises(_graph.Gap) as rejected:
            self.parse(dict(name="archive", arguments=dict(collection="tools", view="input")))
        reason = str(rejected.exception)
        self.assertIn("collection", reason)
        self.assertIn("keyword", reason)
        self.assertNotIn("memory(", reason)
        self.assertNotIn("means(", reason)

    def test_identical_rejection_stops_the_retry_loop(self):
        frame = _frames.create(dict(input="Read", tools=[]))
        rec = dict(stack=[frame], meta=dict(successful=[]), messages=[], practices=[])
        invalid = dict(done={})
        rec["practices"].append(self.submit(rec, 1, invalid))
        with self.assertRaisesRegex(_graph.Gap, "same invalid decision"):
            self.submit(rec, 2, invalid)
        self.assertNotIn("batch", frame)

    def test_only_parser_failures_return_to_the_same_frame(self):
        frame = _frames.create(dict(input="Research", tools=[]))
        _frames.transition(frame, "assembled")
        rec = dict(stack=[frame], practices=[], meta=dict(successful=[]))
        error = 'error parsing tool call: {"name":"done","arguments":{"input":"not delivered"}}'
        for number in (1, 2):
            _frames.transition(frame, "request", practice=number)
            turn = rec["in_flight"] = dict(practice_id=number)
            result = dict(ok=False, code="ollama_tool_parse", error=error)
            if number == 1:
                _execute.interpret(None, rec, turn, result, dict(tools=self.response))
                self.assertEqual(turn["error"], error)
                self.assertEqual(turn["provider_error"], "ollama_tool_parse")
                self.assertEqual(turn["status"], "rejected")
                self.assertNotIn("delivery", turn)
                self.assertFalse(frame["tools"])
                rec["practices"].append(turn)
            else:
                with self.assertRaisesRegex(_graph.Gap, "same invalid decision"):
                    _execute.interpret(None, rec, turn, result, dict(tools=self.response))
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
        self.assertIn("output limit", frame["diagnostic"]["text"])

    @staticmethod
    def retry_record(data, turn):
        turn["prepared_revision"] = turn["practice_id"]
        number = turn["practice_id"]
        log = SimpleNamespace(uid="saved", revision=number)
        state = dict(journal=dict(id=log.uid, revision=number, last=number-1, depth=1),
                     meta=dict(practice_seq=number, note_responses=False, todo_owner=True, llm_profile="pc"),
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
        _execute.resume_truncated(rec)
        self.assertEqual(frame["state"], "preparing")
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
        self.assertNotIn("recovery", rec["meta"])

    def test_native_truncation_retries_in_place_without_dispatching_any_call(self):
        frame = _frames.create(dict(input="Read", tools=[]))
        _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=5)
        turn = dict(practice_id=5)
        rec = dict(stack=[frame], in_flight=turn, meta=dict(successful=[]))
        calls = [dict(function=dict(name="todo", arguments=args)) for args in
                 (json.dumps(dict(input=assignment("First"))), '{"input":"' + 'x' * 12000)]
        _execute.interpret(None, rec, turn, dict(tool_calls=calls, finish="length", usage=dict(completion_tokens=1067)), dict(tools=self.response))
        self.assertEqual(frame["state"], "preparing")
        self.assertEqual(turn["status"], "rejected")
        self.assertEqual(turn["messages"][0]["tool_calls"], calls)
        self.assertEqual(frame["diagnostic"]["output_tokens"], 1067)
        self.assertNotIn("batch", frame)
        text, _ = _frames.assemble(None, frame)
        self.assertIn("output limit", text)
        self.assertIn("First", text)
        self.assertIn("x" * 12000, text)
        self.assertEqual(json.loads(frame["diagnostic"]["submitted"]), [c["function"] for c in calls])
        self.assertIn("number 5, view output", text)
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

    def test_summary_prompt_only_requests_compression_and_preserves_source(self):
        system = self.prompts["summary"]["system"]
        self.assertIn("A request or reply cannot confirm execution", system)
        self.assertIn("Attribute effects to their receipts", system)
        self.assertIn("Compress this practice", system)
        self.assertIn("Omit commands, arguments and raw error text", system)
        self.assertIn("two strings, task and outcome", system)
        self.assertNotIn("relevance", system)
        self.assertNotIn("worth recalling", system)
        self.assertNotIn("listing files", system)
        self.assertIn("$material", self.prompts["summary"]["user"])

    def test_schema_and_correction_prompts_require_one_json_object(self):
        schema = self.prompts["system"]["rules"]["schema"]
        correction = self.prompts["system"]["rules"]["correction"]
        self.assertIn("Return exactly one JSON object and nothing else.", schema)
        self.assertIn('"calls"', schema)
        self.assertIn('"reply"', schema)
        self.assertIn("Do not mix calls and reply", schema)
        self.assertIn("A rejected submission runs no calls.", schema)
        self.assertIn("Nothing ran from the rejected submission.", correction)
        self.assertIn("A reply ends the Todo without executing any calls.", correction)
        profile = self.pc["llm"]["profiles"]["pc"]
        self.assertTrue(profile["schema_first"])
        self.assertIn("In JSON mode, return one JSON object; in native mode",
                      profile["tool_delimiters"]["error"])

    def test_delegation_and_receipt_wording_stays_consistent(self):
        rules = self.prompts["system"]["rules"]
        batch = rules["batch"]
        notes = rules["notes"]
        descriptions = self.prompts["descriptions"]
        background = self.prompts["system"]["base"]["always"]
        self.assertIn("Only tool receipts show what actually ran. Model replies are claims.", background)
        self.assertNotIn("what actually ran", batch)
        self.assertIn("no caller conversation or inherited memory", batch)
        self.assertIn("its Input and Memory retrieval", batch)
        self.assertIn("Notes describe when an optional method might apply.", notes)
        self.assertIn("They cannot establish that anything happened.", notes)
        self.assertIn("not this conversation", descriptions["todo"])
        self.assertIn("No other dialogue or tool output is inherited.", descriptions["receive"])
        self.assertIn("The child gets the assignment, selected sibling replies and its own Memory retrieval", descriptions["todo"])

    def test_decision_schema_requires_per_tool_arguments(self):
        common = load(MODULES / "agent_common/tools/data/builtins.yaml")
        todos = load(MODULES / "agent/todos/data/builtins.yaml")
        specs = [
            dict(name="exec", **common["exec"]),
            dict(name="checklist", **todos["checklist"]),
            dict(name="todo", params=[dict(name="input", type="object", required=True,
                                           fields=["goal"], properties=dict(goal=dict(type="string")),
                                           additionalProperties=False)]),
            dict(name="done", params=[dict(name="input", type="string", required=True)]),
            dict(name="ticket_read_doc", params=[dict(name="path", type="string", required=True)]),
        ]
        schema = _schema.correction(_schema.signatures(specs))["json_schema"]["schema"]
        self.assertEqual(len(schema["anyOf"]), 2)
        for form, key in zip(schema["anyOf"], ("calls", "reply")):
            self.assertEqual(form["required"], [key])
            self.assertEqual(list(form["properties"]), [key])
            self.assertFalse(form["additionalProperties"])
        calls = schema["anyOf"][0]["properties"]["calls"]
        self.assertEqual(calls["minItems"], 1)
        self.assertNotIn("maxItems", calls)
        branches = {b["properties"]["name"]["enum"][0]: b for b in calls["items"]["anyOf"]}
        self.assertEqual(list(branches), [s["name"] for s in specs])
        for branch in branches.values():
            self.assertEqual(set(branch["properties"]), {"name", "arguments"})
        means = branches["ticket_read_doc"]["properties"]["arguments"]
        self.assertEqual(means["required"], ["path"])
        exec_args = branches["exec"]["properties"]["arguments"]["properties"]
        self.assertEqual(exec_args["argv"]["type"], "array")
        self.assertEqual(exec_args["argv"]["items"], {"type": "string"})
        todo_args = branches["todo"]["properties"]["arguments"]["properties"]
        self.assertEqual(todo_args["input"]["required"], ["goal"])
        self.assertEqual([tool["function"]["name"] for tool in _schema.correction_tools(schema)],
                         [s["name"] for s in specs])

    def test_model_visible_templates_are_complete_and_use_named_placeholders(self):
        prompts = self.prompts
        self.assertNotIn("manual", prompts["search"])
        self.assertNotIn("use_archive", prompts["lookup"])
        self.assertIn('"$target"', prompts["search"]["unknown"])
        self.assertIn("${fields}", prompts["lookup"]["unknown_fields"])
        self.assertIn('"$name"', prompts["observation"]["manual"])
        self.assertIn("$offset", prompts["read_passage"]["offset"])
        self.assertIn("${value}", prompts["read_passage"]["offset"])
        self.assertIn("${copies} identical blocks of ${size} characters each",
                      prompts["rejection"]["truncated"])
        self.assertIn("${names}", prompts["requirements"]["unavailable"])
        self.assertIn("$call", prompts["tool_matches"]["inspect"])
        self.assertIn("${name}", prompts["drive"]["uncertain"])


class TodoReceiptTest(unittest.TestCase):
    def setUp(self):
        bind_case(self)
        self.ctx = SimpleNamespace(api=self)

    def call(self, name, payload, caller=None):
        self.assertEqual(name, "codec.json_encode")
        return {"text": json.dumps(payload["value"])}

    def test_checklist_catalog_rejects_retired_fields_and_multiline_overviews(self):
        from ai_new.modules.agent.todos.private import _label_tree
        method = dict(path=["Current"], overview="A current situation", step="Main step")
        valid = dict(checklists=dict(item=method))
        for bad in (dict(valid, initial=[]), dict(valid, questions=[]),
                    dict(checklists=dict(item=dict(method, note="Unapproved text"))),
                    *(dict(checklists=dict(item=dict(method, overview=text)))
                      for text in ("", "Line\nBody", "Line\n", None))):
            with self.subTest(bad=bad), patch.object(_label_tree, "read", return_value=bad), self.assertRaises(ValueError):
                _label_tree.snapshot(self.ctx)
        with patch.object(_label_tree, "read", return_value=valid):
            old, rows = _label_tree.snapshot(self.ctx)
        rows.pop("item")
        self.assertEqual(old["checklists"], dict(item=method))
        with patch.object(_label_tree, "call", return_value=dict(ok=True)) as call:
            _label_tree.commit(self.ctx, old, rows)
        self.assertEqual(call.call_args.kwargs["value"], dict(checklists={}))

    def test_active_yaml_supplies_tool_memory_and_error_text_once(self):
        from ai_new.modules.agent.todos.private import _label_tree, _tool_labels
        with patch.dict(_contract.section("library"), method="Selected $entry [$revision]",
                        root="Methods", linked="Use $tools", placeholder="Variable {X}",
                        run_unknown="Unknown method"), \
                patch.dict(_contract.section("routes"), add="No labels recorded"), \
                patch.dict(_contract.section("tool_output"), diagnostics="Troubleshooting",
                           usage="Arguments $form", stored_definitions="Archived definitions"), \
                patch.dict(_contract.section("memory_labels"), decision="Choice "), \
                patch.object(_label_tree, "revision", return_value="rev"):
            rows = {"$test": dict(path=[], overview="Example", step="Read {X}", tools=["$tool"])}
            result = _label_tree.open_branch(self.ctx, rows, [], "$test")
            self.assertIn("Methods\n\nSelected $test [rev]\nUse $tool\nExample\nVariable {X}", result["text"])
            spec = dict(name="probe", params=[])
            self.assertIn("Troubleshooting", _recall.manual(spec))
            self.assertIn("Arguments probe()", _recall.failure_details(
                self.ctx, dict(name="probe", arguments={}), spec, "failure"))
            with patch.object(_tool_labels, "revision", return_value="rev"), \
                    patch.object(_tool_labels, "signature", return_value="sig"):
                route = _tool_labels.route_snapshot(self.ctx, spec, {})
                self.assertEqual(route["guidance"], "No labels recorded")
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
        spec = dict(name="exec", params=[dict(name="argv", type="list", required=True)])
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
            return _recall.result_guidance(specs[name], name, value)

        page = guide("archive", dict(matched=True, next_offset=30))
        self.assertIn("next_offset", page)
        self.assertIn("keyword", page)
        self.assertNotIn("omit keyword", page)
        self.assertNotIn("next_offset", guide("archive", dict(matched=True, next_offset=None)))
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
        hit = dict(candidate="probe", rank=1, matched_label="sample tag")
        trace = dict(ranking=[hit], matches=[hit])
        flags, fields = _recall.tool_facts(dict(tool_lookup=dict(state="selected")), [spec], ["probe"], trace)
        self.assertTrue(flags["suggestions"])
        hidden, fields_hidden = _recall.tool_facts(dict(tool_lookup=dict(state="selected")), [], ["probe"], trace)
        self.assertFalse(hidden["suggestions"])
        self.assertFalse(hidden["lookup_failed"])
        self.assertNotIn("probe", fields_hidden["suggestions"])
        found = _recall.tool_matches(self.ctx, "probe", [spec], trace)
        for view in (found, fields["suggestions"]):
            self.assertIn('probe via label "sample tag"', view)
        for text in (found, _recall.manual(spec)):
            self.assertIn("Sample identifier", text)
            self.assertIn("probe(target)", text)
        _, idle = _recall.tool_facts(dict(tool_lookup=dict(state="empty_catalog")), [spec], [], None)
        self.assertEqual(idle["suggestions"], "")
        self.assertNotIn("Observed sample count", fields["suggestions"])
        self.assertEqual(_recall.result_guidance(spec, "probe", {}), "Observed sample count")
        self.assertEqual(_recall.result_guidance({}, "probe", dict(code=0, out="", err="")), "")


class RecallSelectorTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        from ai_new.modules.agent_common.config.private import _loader
        profile = load(MODULES / "agent_common/config/data/pc-model.yaml")
        cfg = _loader.resolve({}, {"pc_route": "local"}, profile)
        self.ctx = SimpleNamespace(api=self, cfg=cfg)
        self.options = cfg["todos"]["recall_selector"]
        self.recall = SimpleNamespace(**_recall.policy.recall.values())
        self.enterContext(patch.object(_recall, "policy", SimpleNamespace(recall=self.recall)))
        self.scores = dict(alpha=.9, beta=.8, gamma=.7, delta=.6)
        self.rows = {k: dict(path=["Method", k], overview=k + " cue", tree=[], step="Hidden step")
                     for k in self.scores}
        self.capacity = 1000
        self.calls = []
        self.measured = []
        self.reply = dict(ok=True, content='{"requested_capability":"A capability","selected":[]}', finish="stop")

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
            matches = await _recall.label_note(self.ctx, {"checklist": {}}, {}, turn, query=query, **events)
        return [m["id"] for m in matches or ()], turn["note_lookup"]

    async def test_note_choices_bind_current_facts_to_each_selected_position(self):
        self.rows["beta"]["tools"] = ["exec"]
        self.reply["content"] = json.dumps(dict(requested_capability="Review", selected=[1, 2, 3, 4]))
        ids, audit = await self.select()
        self.assertEqual(ids, [], "An ungrounded number list admitted Notes and their linked tools")
        self.assertEqual(audit["rerank"]["reason"], "invalid_selection")
        self.assertNotIn("response", audit["rerank"])
        choices = [dict(number=n, source="S2") for n in (3, 2, 4, 1)]
        for picks in (choices, choices[:2], []):
            with self.subTest(picks=picks):
                self.reply["content"] = json.dumps(dict(requested_capability="Review", selected=picks))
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
                    self.assertEqual(audit["matches"][1]["tools"], ["exec"])
                else:
                    self.assertNotIn("cited_sources", trace)
                    self.assertNotIn("unresolved_sources", trace)
        for bad in (dict(number=1), dict(number=1, source="S3"), dict(number=1, source=True),
                    dict(number=1, basis="PRIVATE"), dict(number=1, source="<THINK>PRIVATE"),
                    dict(number=1, source="\ud800"), dict(number=1, source="alpha cue")):
            with self.subTest(bad=bad):
                self.reply["content"] = json.dumps(dict(requested_capability="Review",
                                                        selected=[choices[0], bad, choices[1]]))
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
                self.reply["content"] = json.dumps(dict(requested_capability="Review",
                                                        selected=[dict(number=1, source=ref)]))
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
        activity = "inspect\nsecond input\nΩ"
        query = task + "\n" + activity
        receipts = [dict(invocation="7/0", name="probe", ok=False, delegated=False)]
        measured = []
        original = self.acall

        async def sized(name, payload, caller=None):
            if name != "llm.input_size":
                return await original(name, payload, caller)
            message = payload["messages"][0]["content"]
            measured.append(message)
            return dict(ok=True, capacity=5800, input_tokens=len(message))

        picks = [dict(number=2, source="S2"), dict(number=1, source="S1"), dict(number=3, source="S3")]
        self.reply["content"] = json.dumps(dict(requested_capability="Review", selected=picks))
        audit = dict(source="resume", query=query)
        with patch.object(self, "acall", sized), _recall.query_batch(query, task, evidence=receipts):
            result = await _recall.choose_notes(self.ctx, self.rows, audit, self.scores)
        self.assertEqual([item["id"] for item in result], ["beta", "alpha", "gamma"])
        self.assertEqual(len(self.calls), 1)
        trace = audit["rerank"]
        self.assertIn("S350 · Assignment · row-349", measured[0])
        self.assertTrue(all(row["input_tokens"] > row["capacity"] for row in trace["line_measurements"]))
        self.assertEqual(trace["request"]["messages"][0]["content"], measured[-1])
        self.assertNotIn("S350", measured[-1])
        self.assertEqual(trace["cited_sources"]["S1"]["text"], task)
        self.assertEqual(trace["cited_sources"]["S2"]["text"], activity)
        self.assertIn("probe 7/0 failed", trace["cited_sources"]["S3"]["text"])
        self.assertEqual(audit["query"], query)

    async def test_shared_candidate_count_and_selection_order_across_collections(self):
        self.capacity = 10000
        for count in (self.recall.candidates, 4):
            self.recall.candidates = count
            for kind in ("tools", "notes", "memory"):
                with self.subTest(kind=kind, count=count):
                    audit = {}
                    choices = [count, 1, 3, 2]
                    self.reply["content"] = json.dumps(dict(requested_capability="Review",
                                                            selected=selector_choices(kind, choices)))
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
                    item = schema["properties"]["selected"]["items"]
                    self.assertEqual(item["type"], "object" if kind == "notes" else "integer")
                    self.assertEqual(selector_numbers(schema["properties"]), list(range(1, count + 1)))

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
                requested_capability="Read", selected=selector_choices("notes", [2]))))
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
        self.rows["practice.respond"] = dict(path=["Response"], overview="Reply method.")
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
            self.assertLess(prompt.index(line), prompt.index("alpha cue"))
            self.assertEqual(prompt.count(line), 1)
        self.assertNotIn("Activity in this Todo", prompt)
        self.assertNotIn("Hidden step", message["content"])
        self.assertIn("Reply method.", message["content"])
        self.assertNotIn("matches", audit)
        self.assertIn("requested_capability", prompt)
        self.assertIn("selected to []", prompt)
        self.assertNotIn("the user's request", message["content"])

    async def test_selector_uses_bound_template_and_reports_missing_or_malformed_entries(self):
        group = _contract.section("recall")
        for kind, key in (("tools", "selector"), ("memory", "selector"), ("notes", "selector_notes")):
            with self.subTest(kind=kind), patch.dict(group, {key: "$query\nPick $collection\n$candidates"}):
                audit = {}
                descriptions = [dict(situation="Sample") if kind == "notes" else dict(description="Sample")]
                await _recall.select_recall(self.ctx, kind, "Current task", descriptions, audit)
                prompt = audit["rerank"]["request"]["messages"][0]["content"]
                task = "S1 · Assignment · Current task" if kind == "notes" else "Current task"
                self.assertTrue(prompt.startswith(task + "\nPick " + _contract.text("selector_collections", kind)))
                del group[key]
                await _recall.select_recall(self.ctx, kind, "Current task", descriptions, audit)
                self.assertEqual(audit["rerank"]["reason"], "missing_template")
                self.assertEqual(audit["rerank"]["template"], "recall." + key)
                for broken in ("$query", "$invalid $collection $query $candidates",
                               "$query $query $collection $candidates", None, "$$"):
                    group[key] = broken
                    await _recall.select_recall(self.ctx, kind, "Current task", descriptions, audit)
                    self.assertEqual(audit["rerank"]["reason"], "invalid_template")
        self.assertEqual(len(self.calls), 3)

    async def test_window_cuts_only_whole_candidates_and_rebinds_the_visible_indices(self):
        self.capacity = 300
        def reverse(payload):
            numbers = selector_numbers(payload["response_format"]["json_schema"]["schema"]["properties"])
            answer = dict(requested_capability="Probe", selected=selector_choices("notes", numbers[::-1]))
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
        self.assertLess(message["content"].index("S2 · Assignment"), message["content"].index("alpha cue"))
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
        for raw in ("[1]", '{"requested_capability":"test","selected":[1],"selected":[2]}',
                    *[json.dumps(dict(requested_capability="Do not retain", selected=selector_choices("notes", picks)))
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
        answer = dict(ok=True, finish="stop", content=json.dumps(dict(requested_capability=marker, selected=[1])),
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
            (dict(answer, content='{"requested_capability":"PRIVATE-ANSWER","selected":[],"selected":[1]}'), "invalid_json"),
            (dict(answer, content=r'{"requested_capability":"\u003cTHINK>PRIVATE-ANSWER","selected":[]}'), "invalid_selection"),
            (dict(answer, content=r'{"requested_capability":"PRIVATE-ANSWER\ud800","selected":[]}'), "invalid_selection"),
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
            self.reply = dict(answer, tool_calls=[], content='{"requested_capability":"Review","selected":[]}')
            audit = {}
            chosen = await _recall.select_recall(self.ctx, kind, "Review", [dict(description="A")], audit)
            self.assertEqual(chosen, [])
            self.assertEqual(audit["rerank"]["state"], "selected")
            self.assertNotIn(marker, str(audit))

    async def test_receipt_failure_and_repeat_are_selectable_without_forcing_notes(self):
        self.rows["delta"]["tools"] = ["exec"]
        ids, audit = await self.select(returned_tools=("exec",))
        self.assertEqual(ids, [], "A linked candidate bypassed the selector's empty answer")
        self.assertEqual(audit["linked_candidates"], ["delta"])
        self.assertIn("delta cue", self.calls[-1][1]["messages"][0]["content"])
        self.assertNotIn("matches", audit)
        self.recall.candidates = 2
        self.reply["content"] = json.dumps(dict(requested_capability="Review", selected=selector_choices("notes", [2])))
        ids, audit = await self.select(returned_tools=("exec",))
        self.assertEqual([row["id"] for row in audit["shortlist"]], ["alpha", "beta"])
        self.assertEqual(ids, ["beta"])
        self.assertNotIn("via_tools", audit["matches"][0])
        self.scores["delta"] = .81
        ids, audit = await self.select(returned_tools=("exec",))
        self.assertEqual(ids, ["delta"])
        self.assertEqual(audit["matches"][0]["via_tools"], ["exec"])
        self.assertEqual(audit["matches"][0]["method"], "reranked")
        self.recall.candidates = 3
        self.reply["content"] = '{"requested_capability":"Review","selected":[]}'
        trace = dict(source="resume", query="Work")
        ids = await _recall.choose_notes(self.ctx, self.rows, trace, self.scores,
                                         failure=dict(gamma=.99), repeat=dict(delta=.98))
        self.assertEqual([row["id"] for row in trace["shortlist"]], ["gamma", "delta", "alpha"])
        self.assertEqual(ids, [], "An event candidate bypassed the selector's empty answer")
        self.reply["content"] = json.dumps(dict(requested_capability="Review", selected=selector_choices("notes", [2, 1])))
        ids = await _recall.choose_notes(self.ctx, self.rows, dict(source="resume", query="Work"),
                                         self.scores, failure=dict(gamma=.99), repeat=dict(delta=.98))
        self.assertEqual([m["source"] for m in ids], ["repeat", "failure"])
        options = self.calls[-1][1]["response_format"]["json_schema"]["schema"]["properties"]
        self.assertEqual(options["selected"]["maxItems"], 3)
        self.reply = dict(ok=False, code="offline")
        ids, audit = await self.select(returned_tools=("exec",))
        self.assertEqual(ids, [])
        self.assertEqual(audit["rerank"]["reason"], "offline")
        self.options["enabled"] = False
        ids, audit = await self.select()
        self.assertEqual(ids, [])
        self.assertEqual(audit["rerank"]["reason"], "disabled")
        with patch.dict(self.ctx.cfg["todos"], recall_selector=None):
            _, audit = await self.select()
            self.assertEqual(audit["rerank"]["reason"], "not_configured")
        self.assertEqual(len(self.calls), 6)

    async def test_selector_distinguishes_assignment_from_activity_without_changing_search(self):
        task = "Review the situation.\n$activity\nΩ"
        activity = "inspect\n$assignment\nReply from a child\n$candidates"
        query = task + "\n" + activity
        with _recall.query_batch(query, task), patch.object(_recall, "dense_scores", return_value=self.scores) as score:
            audit = {}
            picks = await _recall.select_note(self.ctx, {}, self.rows, {}, audit, source="resume", query=query)
        self.assertEqual(picks, [])
        self.assertEqual(score.await_args.args[1], query)
        self.assertEqual(audit["query"], query)
        prompt = self.calls[-1][1]["messages"][0]["content"]
        task_view = "S1 · Assignment · Review the situation.\nS2 · Assignment · $activity\nS3 · Assignment · Ω"
        activity_view = ("S4 · Activity · inspect\nS5 · Activity · $assignment\n"
                         "S6 · Activity · Reply from a child\nS7 · Activity · $candidates")
        self.assertIn(task_view + "\n\nActivity in this Todo", prompt)
        self.assertLess(prompt.index("Activity in this Todo"), prompt.index(activity_view))
        self.assertLess(prompt.index(activity_view), prompt.index("alpha cue"))
        self.assertEqual((prompt.count(task_view), prompt.count(activity_view)), (1, 1))
        rows = [json.loads(line) for line in prompt.splitlines() if line.startswith('{"number":')]
        self.assertEqual([row["situation"] for row in rows], [k + " cue" for k in self.scores])
        self.assertEqual(audit["rerank"]["request"]["messages"], self.measured[-1])
        group = _contract.section("recall")
        with _recall.query_batch(query, task), patch.dict(group, selector_context="$assignment\nMARK\n$activity"):
            await _recall.choose_notes(self.ctx, self.rows, audit, self.scores)
        self.assertEqual(audit["query"], query)
        prompt = self.calls[-1][1]["messages"][0]["content"]
        self.assertIn(task_view + "\nMARK\n" + activity_view, prompt)

    async def test_invalid_activity_template_supplies_no_matches(self):
        task = "Compare accounts."
        query = task + "\nAn observation."
        audit = dict(source="resume", query=query)
        group = _contract.section("recall")
        with _recall.query_batch(query, task), patch.dict(group, selector_context="$assignment"):
            for reason in ("invalid_template", "missing_template"):
                with self.assertRaises(_graph.Gap):
                    await _recall.choose_notes(self.ctx, self.rows, audit, self.scores)
                self.assertEqual(audit["rerank"]["reason"], reason)
                self.assertEqual(audit["rerank"]["template"], "recall.selector_context")
                group.pop("selector_context", None)
        self.assertEqual(self.calls, [])

    async def test_selector_excerpt_binds_length_and_reader_access_once_without_changing_the_query(self):
        task = "Top $chars\nTail $access"
        activity = "probe\n$assignment"
        query = task + "\n" + activity
        group = _contract.section("recall")
        audit = dict(source="resume", query=query)
        with patch.dict(group, selector_excerpt="SIZE $chars · $access", selector_no_archive="NO READER"), \
                _recall.query_batch(query, task, excerpt=dict(chars=1024, archive=False)):
            await _recall.choose_notes(self.ctx, self.rows, audit, self.scores)
            prompt = audit["rerank"]["request"]["messages"][0]["content"]
            self.assertIn("S1 · Excerpt notice · SIZE 1024 · NO READER\nS2 · Assignment · Top $chars\n"
                          "S3 · Assignment · Tail $access\n\nActivity in this Todo", prompt)
            self.assertIn("S4 · Activity · probe\nS5 · Activity · $assignment", prompt)
            self.assertEqual(audit["query"], query)
            group["selector_excerpt"] += " $chars"
            with self.assertRaises(_graph.Gap):
                await _recall.choose_notes(self.ctx, self.rows, audit, self.scores)
            self.assertEqual(audit["rerank"]["template"], "recall.selector_excerpt")
            self.assertEqual(audit["rerank"]["reason"], "invalid_template")
        self.assertEqual(len(self.calls), 1)

    async def test_rejection_search_competes_with_assignment_and_respects_selection(self):
        self.recall.candidates = 2
        query = "Original task"
        diagnostic = dict(number=2, schema_retry=True, text="HIDDEN-REASON", submitted="HIDDEN-ARGS")
        event = _recall.rejection_event(diagnostic, ["exec", "exec"])
        self.assertEqual(event, dict(number=2, kind="protocol", tools=["exec"]))
        group = _contract.section("recall")
        with patch.dict(group, protocol_query="PROTOCOL", rejected_tools=" NAMES $names",
                        rejection_query="REJECTED", interrupted_query="INTERRUPTED"):
            self.assertEqual(_recall.rejection_query(_recall.rejection_event(dict(number=1))), "REJECTED")
            for fields in (dict(truncated=True), dict(provider_input="PRIVATE-PROVIDER-ERROR")):
                interrupted = _recall.rejection_event(dict(diagnostic, **fields))
                self.assertEqual(_recall.rejection_query(interrupted), "INTERRUPTED")
            for secondary, selected, expected in (
                    (dict(delta=.95, alpha=.2), [2, 1], ["alpha", "delta"]),
                    (dict(delta=.95), [], []), (dict(delta=.95), [3], []),
                    (dict(delta=.01), [1, 2], ["alpha", "beta"]),
                    (RuntimeError("offline"), [1], ["alpha"])):
                turn = {}
                self.reply["content"] = json.dumps(dict(requested_capability="Review",
                                                        selected=selector_choices("notes", selected)))
                with patch.object(_recall.checklists, "snapshot", return_value=(None, self.rows)), \
                        patch.object(_recall.checklists, "revision", return_value="v"), \
                        patch.object(_recall, "dense_scores", AsyncMock(side_effect=[self.scores, secondary])) as rank, \
                        _recall.query_batch(query, query, evidence=[event]):
                    matches = await _recall.label_note(self.ctx, {"checklist": {}}, {}, turn, source="retry",
                                                       query=query, rejection=event)
                audit = turn["note_lookup"]
                self.assertEqual([c.args[1] for c in rank.await_args_list], [query, "PROTOCOL NAMES exec"])
                self.assertEqual(audit["query"], query)
                self.assertNotIn("HIDDEN-", str(audit))
                self.assertNotIn("failure", audit)
                self.assertNotIn("returned_tools", audit)
                self.assertEqual(len(audit["shortlist"]), 2)
                self.assertEqual([m["id"] for m in matches or ()], expected)
                prompt = audit["rerank"]["request"]["messages"][0]["content"]
                self.assertNotIn("PROTOCOL NAMES", prompt)
                if "delta" in expected:
                    self.assertEqual([r["source"] for r in matches], ["retry", "rejection"])
                    self.assertIn("Submission rejected before execution", _context.compact_notes(matches))
                if selected == [3]:
                    self.assertEqual(audit["rerank"]["reason"], "invalid_selection")
                if isinstance(secondary, Exception):
                    self.assertEqual(audit["state"], "partial")
                    self.assertEqual(audit["rejection"]["error"], "offline")

    async def test_current_receipts_reach_only_local_selectors_in_input_order(self):
        frame = dict(step_method="step", received=[dict(evidence=[
            dict(invocation="8/1", name="exec", process=True, ok=False),
            dict(invocation="8/2", name="ticket_read_doc", operation="ticket_read_doc.read", ok=True,
                 attributes=dict(scope="ticket", exists=True, matched=False), text="PRIVATE-OUTPUT")])])
        receipts = [dict(invocation="9/0", name="exec", ok=True, process=True, process_code=0),
                    dict(invocation="9/1", name="publish", ok=False, outcome_unknown=True),
                    dict(invocation="9/2", name="exec", ok=False, process=True, process_code=7, repeat_of="3/0"),
                    dict(invocation="9/3", name="publish", ok=True, file="note.txt", source="lines",
                         location="Ticket Files", workspace_written=False, text="PRIVATE-OUTPUT")]
        # A checkpoint without process_code keeps the original code inside the receipt.
        old = json.dumps(dict(code="spawn_failed", error="PRIVATE-DIAGNOSTIC"))
        text = old + "PRIVATE-OUTPUT"
        parts = [dict(kind="evidence", invocation="8/1", length=len(old), prefix=0),
                 dict(kind="evidence", invocation="8/2", length=0),
                 dict(kind="result", invocation="9/0", length=len("PRIVATE-OUTPUT")),
                 dict(kind="result", invocation="9/1", length=0),
                 dict(kind="result", invocation="9/2", length=0),
                 dict(kind="result", invocation="9/3", length=0)]
        evidence = _recall.selector_evidence(frame, receipts, text, parts)
        self.assertNotIn("PRIVATE-", str(evidence))
        group = _contract.section("recall")
        query = "Task $events\nexec\n$assignment"
        with _recall.query_batch(query, "Task $events", evidence=evidence), \
                patch.dict(group, selector_evidence="$query\nOUTCOMES\n$events"):
            for kind in ("tools", "notes", "memory"):
                self.assertEqual(await _recall.select_recall(self.ctx, kind, query, [dict(description="Candidate")], {}), [])
                payload = self.calls[-1][1]
                self.assertTrue(payload["local_only"])
                self.assertEqual(payload["messages"], self.measured[-1])
                prompt = payload["messages"][0]["content"]
                activity = "S2 · Activity · exec\nS3 · Activity · $assignment" if kind == "notes" else "exec\n$assignment"
                events = ["Task $events", activity, "OUTCOMES", "Receipt from another Todo",
                          "exec 8/1 failed", "No process started (spawn_failed)",
                          "ticket_read_doc.read 8/2 ok · scope ticket · exists true · matched false", "Tool receipt",
                          "exec 9/0 ok", "exit status 0", "publish 9/1 unknown", "exec 9/2 failed",
                          "exit status 7", "same content as 3/0", "publish 9/3 ok", "location Ticket Files",
                          "source lines", "This call did not write to the workspace.", "Candidate\""]
                offsets = [prompt.index(event) for event in events]
                self.assertEqual(offsets, sorted(offsets))
                self.assertNotIn("PRIVATE-", prompt)
                if kind == "notes":
                    self.assertIn("S4 · Delegated receipt · Receipt from another Todo · exec 8/1 failed", prompt)
                    self.assertIn("S6 · Receipt · Tool receipt · exec 9/0 ok", prompt)
            for bad in ("$query", "$query $events $events", "$query $unknown"):
                group["selector_evidence"] = bad
                audit = {}
                self.assertIsNone(await _recall.select_recall(self.ctx, "notes", query, [dict(description="A")], audit))
                self.assertEqual(audit["rerank"]["template"], "recall.selector_evidence")
                self.assertEqual(audit["rerank"]["reason"], "invalid_template")
            self.assertEqual(len(self.calls), 3)


def scripted_selection(name, payload):
    if name == "llm.input_size":
        return dict(ok=True, exact=False, capacity=8192, input_tokens=100)
    assert name == "llm.chat"
    spec = payload["response_format"]["json_schema"]
    numbers = selector_numbers(spec["schema"]["properties"])
    selected = selector_choices(spec["name"].removesuffix("_selection"), numbers[:3])
    return dict(ok=True, finish="stop", content=json.dumps(dict(requested_capability="fixture", selected=selected)))


class TodoNoteTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        self.ctx = SimpleNamespace(api=self, cfg={"todos": {"embedding_model": "local", "embedding_url": "http://127.0.0.1:11434/api/embed"}})
        self.ctx.cfg["todos"]["recall_selector"] = load(MODULES / "agent_common/config/data/pc-model.yaml")["todos"]["recall_selector"]

    def call(self, name, payload, caller=None):
        if name == "projects.workspace":
            self.assertEqual(payload, dict(id="demo", ticket="test", snapshot=True))
            return dict(snapshot=dict(scope="ticket", state="empty", files=[]))
        if name == "config.get" and payload["key"] == "sessions.context.tool_output_chars":
            from hive_policy import policy
            return {"value": policy.defaults.sessions.context.tool_output_chars}
        if name == "codec.digest":
            return {"hex": "fixture"}
        if name == "clock.now":
            return {"ts": 1}
        if name == "codec.json_encode":
            return {"text": json.dumps(payload["value"])}
        self.fail(name)

    async def acall(self, name, payload, caller=None):
        if payload.get("local_only"):
            return scripted_selection(name, payload)
        self.assertEqual(name, "llm.input_size")
        return dict(ok=True, exact=False)

    async def test_returned_tool_and_vector_hit_share_one_current_method(self):
        entry = dict(path=["A"], step="Read", tree=[], tools=["first", "second"], overview="Marker")
        rows = {"one": entry}
        candidate = dict(id="one", method="nearest_label", source="resume", cosine=0.5)
        catalog = dict(checklist={}, first={})
        with patch.object(_recall.checklists, "snapshot", return_value=(None, rows)), \
                patch.object(_recall, "select_note", return_value=[candidate]) as select:
            inputs = dict(source="resume", returned_tools=("first", "second"), query="request")
            note, = await _recall.label_note(self.ctx, catalog, {}, {}, **inputs)
            self.assertEqual(note["via_tools"], ["first", "second"])
            self.assertEqual((note["rank"], note["cosine"]), (1, 0.5))
            self.assertEqual(_execute.note_tools([note], catalog, {}), {"first": ["one"]})
            self.assertEqual(note["unavailable_tools"], ["second"])
            rendered = _context.compact_notes([note])
            self.assertEqual(rendered.count("Marker"), 1)
            self.assertIn("Linked to returned first, second", rendered)
            self.assertIn("[Candidate Note 1]", rendered)
            select.side_effect = OSError("offline")
            turn = {}
            self.assertIsNone(await _recall.label_note(self.ctx, catalog, {}, turn, **inputs))
            self.assertEqual(turn["note_lookup"]["state"], "failed")
            self.assertEqual(turn["note_error"], "offline")
            entry["tools"] = []
            self.assertIsNone(await _recall.label_note(self.ctx, catalog, {}, {}, **inputs))

    async def test_receipt_links_share_the_ranked_budget_without_transitive_disclosure(self):
        scores = dict(task=.9, method=.8, other=.7, linked=.6, unused=.5, extra=.4)
        rows = {k: dict(path=[k], step=k, overview=k, tree=[],
                        tools=["exec", k] if k in ("linked", "unused", "extra") else []) for k in scores}
        catalog = {k: {} for k in ("checklist", "exec", *scores)}
        with patch.object(_recall.checklists, "snapshot", return_value=(None, rows)), \
                patch.object(_recall, "dense_scores", return_value=scores):
            turn = {}
            notes = await _recall.label_note(self.ctx, catalog, {}, turn, source="resume",
                                             query="request", returned_tools=("exec",))
            self.assertEqual(turn["note_lookup"]["linked_candidates"], ["extra", "linked", "unused"])
            self.assertEqual([n["id"] for n in notes], ["task", "method", "other"])
            self.assertFalse(_execute.note_tools(notes, catalog, {}))
            self.assertIn("linked", [r["id"] for r in turn["note_lookup"]["shortlist"]])

    async def test_empty_inventory_only_excludes_automatic_candidates(self):
        key = "tools.ticket_read_doc"
        rows = {key: dict(path=["Read"], overview="Existing files", step="Read", tree=[], tools=["ticket_read_doc"])}
        catalog = dict(checklist={}, ticket_read_doc={})
        with patch.object(_recall.checklists, "snapshot", side_effect=lambda _: (None, dict(rows))), \
                patch.object(_recall, "dense_scores", return_value={key: .6}):
            for turn in ({}, dict(file_count=1), dict(file_count=0, file_error="unavailable")):
                self.assertTrue(await _recall.label_note(self.ctx, catalog, {}, turn, query="read"))
                self.assertNotIn("ticket_read_doc", _recall.automatic_exclusions(turn, True, "tools"))
            empty = dict(file_count=0)
            self.assertFalse(await _recall.label_note(self.ctx, catalog, {}, empty, query="read"))
            self.assertIn("ticket_read_doc", _recall.automatic_exclusions(empty, True, "tools"))
            self.assertTrue(await _recall.label_note(self.ctx, catalog, {}, empty, query="read", returned_tools=("ticket_read_doc",)))

    def test_ticket_note_receipt_keeps_the_public_result_only(self):
        result = dict(ok=True, note="note", history_count=1, project="p", ticket="t")
        raw = dict(result, effects=[dict(kind="update", path="private")],
                   applied=[dict(ok=True, written=True, path="internal")])
        text = _recall.observation(self.ctx, dict(name="ticket_note"), raw, True)
        self.assertEqual(json.loads(text), result)
        self.assertIn("effects", raw)

    async def test_nested_batch_has_no_extra_model_calls(self):
        self.ctx.cfg["llm"] = dict(base_url="http://localhost:11434/v1")
        self.ctx.runtime = SimpleNamespace(cancelled=lambda *_: False)
        rec = dict(id="test", ticket="test", project="demo", meta=dict(request="root", note_responses=False, llm_profile="default"),
                   messages=[])
        session = dict(controls={t["name"]: t for t in _recall.controls()},
                       catalog={"checklist": dict(name="checklist", **load(MODULES / "agent/todos/data/builtins.yaml")["checklist"])})
        responses = iter([
            dict(todos=[dict(input="first", tools=[])], following=[dict(input="second", tools=[], receive=[1])]),
            dict(todos=[dict(input="nested", tools=[])]),
            "nested result", "first result", "second result", "final result",
        ])
        requests = []

        async def simulate(name, payload, caller=None):
            if payload.get("local_only"):
                return scripted_selection(name, payload)
            if name == "llm.input_size":
                return dict(ok=True, exact=False)
            self.assertEqual(name, "llm.chat")
            requests.append(payload["messages"])
            plan = next(responses)
            if payload.get("response_format") and isinstance(plan, str):
                plan = json.dumps(dict(reply=plan))
            return native_reply(plan)

        rows = {"method": dict(path=["Method"], overview="Use this if helpful.")}

        async def scores(ctx, query, documents, scope, trace, **kwargs):
            return {name: 0.6 for name in documents}

        with (
            patch.object(self, "acall", simulate),
            patch.object(_execute, "environment", AsyncMock(return_value=session)),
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
            patch.object(_recall, "dense_scores", AsyncMock(side_effect=scores)) as embed,
        ):
            final = (await _execute.run_serial(self.ctx, dict(path="test"), rec, {}))["rec"]
        self.assertNotIn("recovery", final["meta"])
        self.assertEqual(len(requests), 6)
        self.assertEqual(final["stack"], [])
        self.assertEqual([t["input_kind"] for t in final["practices"]],
                         ["user", "child", "child", "resume", "child", "resume"])
        clean = lambda goal: "\n".join(assignment(goal).values())
        queries = [
            "root", clean("first"), clean("nested"), clean("first")+"\n"+clean("nested")+"\nnested result",
            clean("second")+"\nfirst result", "root\n"+clean("first")+"\nfirst result\n"+clean("second")+"\nsecond result"]
        self.assertEqual([c.args[1] for c in embed.await_args_list if c.args[3] == "checklists"], queries)
        self.assertEqual([c.args[1] for c in embed.await_args_list if c.args[3] == ["demo", "test", "test"]], queries[1:])
        self.assertFalse(any(t["memory_lookup"].get("error") for t in final["practices"]))
        self.assertEqual([i for i, pair in enumerate(requests) if "[Checklist Notes" in pair[0]["content"]],
                         list(range(6)))
        self.assertEqual([i for i, pair in enumerate(requests)
                          if "Root Todo. The current Input is the user's message" in pair[0]["content"]], [0, 5])
        for index in (3, 5):
            self.assertIn("Assignment and calls", requests[index][0]["content"])
            self.assertNotIn("Pinned Checklist Note", requests[index][0]["content"])
        self.assertEqual(requests[3][-1]["role"], "tool")
        self.assertIn("nested result", requests[3][-1]["content"])
        self.assertIn("first result", requests[4][1]["content"])
        self.assertIn("second result", requests[5][-1]["content"])
        self.assertEqual([m["content"] for m in final["messages"]], ["final result"])

    async def prepare(self, frame, kind, local, *, catalog=None):
        self.ctx.cfg["llm"] = dict(base_url=local if isinstance(local, str) else "http://localhost:11434/v1" if local else "",
                                  schema_first=False)
        frame["state"] = "preparing"
        session = dict(controls={t["name"]: t for t in _recall.controls()}, catalog=catalog or {})
        turn = dict(practice_id=7, input_kind=kind)
        rec = dict(meta={}, sources={})
        with patch.object(_context, "status", AsyncMock(return_value=dict(capacity_tokens=8192))), \
                patch.object(_context, "archive", side_effect=lambda ctx, text: text):
            request = await _execute.prepare(self.ctx, rec, turn, frame, session)
        system, task = request["messages"]
        mapping = turn["input_map"]
        self.assertEqual(mapping["system_ends"][-1], len(system["content"]))
        self.assertEqual(mapping["system_order"], ["base", "rules", "tools", "notes", "state", "guidance"])
        ends = mapping["system_ends"]
        self.assertIn('means(collection="tools"', system["content"][ends[1]:ends[2]])
        self.assertTrue(system["content"][ends[3]:ends[4]].startswith("\n[Current practice "))
        self.assertNotIn("[Decision]", system["content"][ends[4]:])
        self.assertEqual(sum(p["length"] for p in mapping["parts"]), len(task["content"]))
        self.assertNotIn("response_format",request)
        self.assertNotIn("tool_choice",request)
        self.assertTrue(system["content"].startswith("[Hive system contract]"))
        background = system["content"][:ends[0]]
        for phrase in ("The Input is the task", "Only tool receipts show what actually ran",
                       "The child sees only that input", "Act autonomously",
                       "Checklist Notes: optional reusable methods", "Ticket Files"):
            self.assertIn(phrase, background)
        for phrase in ("- Todo:", "- Tools:", "- Memory:", "- Checklist Notes:", "- Ticket Files:"):
            self.assertEqual(background.count(phrase), 1)
        self.assertIn("done", background)
        self.assertIn("You decide what to delegate", background)
        self.assertNotIn("starts empty", background)
        self.assertNotIn("not for a single lookup", background)
        self.assertNotIn("ignore it for ordinary conversation", system["content"])
        self.assertNotIn("Shell is named exec.", system["content"])
        self.assertIn("without a lookup", system["content"])
        self.assertNotIn("Emit one native call per turn", system["content"])
        self.assertIn(_contract.section("system")["rules"]["batch"],system["content"])
        for marker in ("additionalProperties", "[Response format]", "here=true", "todo.tools"):
            self.assertNotIn(marker, system["content"])
        return request, rec["sources"]["input/7"]

    async def test_root_request_has_source_without_copying_schemas_into_background(self):
        text = "Read the file.\nPreserve this input."
        menus = []
        for local in (True, False, "https://api.deepseek.com/anthropic"):
            request, raw = await self.prepare(_frames.create(dict(input=text, tools=[])), "user", local)
            self.assertEqual(raw, text)
            self.assertEqual(request["messages"][1], dict(role="user", content="[User input]\n" + text))
            functions = {t["function"]["name"]:t["function"] for t in request["tools"]}
            self.assertEqual([t["function"]["name"] for t in request["tools"]], ["todo", "means"])
            menus.append(request["tools"])
            self.assertIsNotNone(_format.envelope_error('done({"input":"x"})', request["tools"]))
            for literal in ('Explain done({"input":"x"})', 'read()', 'Text only', '```done({"input":"x"})```'):
                self.assertIsNone(_format.envelope_error(literal, request["tools"]))
            params = functions["todo"]["parameters"]["properties"]
            self.assertEqual(set(params), {"input","receive"})
            fields = params["input"]["properties"]
            self.assertTrue(all(f.get("description") for f in fields.values()))
            help_text = fields["constraints"]["description"]
            self.assertIn('write "none"', help_text)
            self.assertEqual(help_text, _contract.section("argument_help")["todo.input.constraints"])
            system = request["messages"][0]["content"]
            self.assertIn("The menu shows what you can call now", system)
            self.assertIn("A successful publish receipt confirms storage in Ticket Files", system)
            self.assertIn("Hive attaches files published by this branch to its delivered reply", system)
            self.assertIn("Reply text creates no files. Fenced code is displayed, never run", system)
            self.assertIn("When results return, this Todo stays open", system)
            self.assertIn("A reply or done ends this Todo", system)
            self.assertIn("A successful ticket_close ends the entire ticket", system)
        for menu in menus[1:]:
            self.assertEqual(menu, menus[0])

    def test_checklist_slot_identity_and_schema_prefix(self):
        spec = dict(name="checklist", **load(MODULES / "agent/todos/data/builtins.yaml")["checklist"])
        matches = [dict(id=key, revision=revision) for key, revision in
                   [("a", "old"), ("b", "new"), ("a", "old"), ("a", "later")]]
        _context.number_notes(matches)
        bindings = _context.note_bindings(matches)
        self.assertEqual([m["index"] for m in matches], [1, 2, 1, 3])
        menu = _schema.checklist_choices(spec, bindings)
        params = {p["name"]: p for p in menu["params"]}
        self.assertEqual(params["index"]["enum"], [1, 2, 3])
        self.assertLess(list(params).index("index"), list(params).index("checklist_id"))
        for encode in (_schema.signatures, _schema.native_signatures):
            tools = encode([menu])
            schema = _schema.correction(tools)["json_schema"]["schema"]
            wire = schema["anyOf"][0]["properties"]["calls"]["items"]["properties"]["arguments"]
            for channel in (wire, tools[0]["function"]["parameters"]):
                for action in ("run", "open"):
                    indexed, known = [f for f in channel["anyOf"] if f["properties"]["action"]["enum"] == [action]]
                    self.assertIn("index", indexed["required"])
                    self.assertNotIn("checklist_id", indexed["properties"])
                    self.assertIn("checklist_id", known["properties"])
                    self.assertNotIn("index", known["properties"])
            with patch.dict(_contract.section("requirements"), by_id="KNOWN_ONLY $forms"):
                shown = _schema.decision_forms(schema, {})
                pending = _schema.required_forms(["checklist.run"], {"checklist": menu})
                for text in (shown, pending):
                    choices, alternate = text.split("KNOWN_ONLY ")
                    self.assertIn("checklist(action='run', index=1|2|3, input)", choices)
                    self.assertNotIn("checklist(action='run', checklist_id", choices)
                    self.assertIn("checklist(action='run', checklist_id", alternate)
                self.assertIn("checklist(action='open', index=1|2|3)", shown.split("KNOWN_ONLY ")[0])
        self.assertIs(_schema.checklist_choices(spec, []), spec)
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
        offered = {k: dict(name=k) for k in ("fresh", "exec", "b", "a", "checklist")}
        prior = ["exec", "a", "retired", "checklist", "b"]
        order = _schema.ordered(offered, ["exec"], prior)
        self.assertEqual([op["name"] for op in order], ["exec", "a", "checklist", "b", "fresh"])

    async def test_missing_checklist_index_describes_the_available_forms(self):
        from _prompt_fixture import MODULES, load
        checklist = load(MODULES / "agent/todos/data/builtins.yaml")["checklist"]
        tools = _schema.signatures([dict(name="checklist", **checklist)])
        args = dict(action="read", checklist_id="practice.pages", revision="v")
        call = dict(function=dict(name="checklist", arguments=args))
        with self.assertRaises(_graph.Gap) as rejected:
            _format.parse_native([call], tools, {})
        for phrase in ("call[1].checklist.arguments.step_index", "zero-based", 'action="open"'):
            self.assertIn(phrase, str(rejected.exception))
        self.assertEqual(args["action"], "read")
        args["step_index"] = 0
        self.assertEqual(_format.parse_native([call], tools, {})[0]["arguments"], args)

    async def test_blank_handoff_feedback_does_not_supply_constraints(self):
        tools = _schema.signatures(_recall.controls())
        for blank in ("", "   "):
            data = dict(goal="Review", context="The workspace", constraints=blank, expected_output="Findings")
            call = dict(function=dict(name="todo", arguments=dict(input=data)))
            with self.assertRaisesRegex(_graph.Gap, r'input\.constraints.*"none"'):
                _format.parse_native([call], tools, {})
            self.assertEqual(data["constraints"], blank)
        data.update(goal="", constraints="Limited scope")
        with self.assertRaises(_graph.Gap) as raised:
            _format.parse_native([call], tools, {})
        self.assertNotIn('write "none"', str(raised.exception))

    async def test_rejected_todo_reaches_retry_intact_without_private_fields(self):
        frame = _frames.create(dict(input="Task", tools=[]))
        _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=6)
        request = dict(tools=_schema.signatures(_recall.controls()))
        turn = dict(practice_id=6)
        rec = dict(stack=[frame], in_flight=turn, meta=dict(successful=[]))
        supplied = dict(input=dict(goal="Read source", context="The project workspace.",
                                   expected_output="A report."), receive=[])
        raw = json.dumps(supplied, indent=2)
        response = dict(finish="tool_calls", content="Not an argument", reasoning_content="Private reasoning",
                        tool_calls=[dict(id="hidden-id", thinking="Hidden", function=dict(
                            name="todo", arguments=raw, reasoning_content="Hidden"))])
        _execute.interpret(self.ctx, rec, turn, response, request)
        self.assertEqual(turn["status"], "rejected")
        self.assertIn("call[1].todo.arguments.input.constraints", turn["error"])
        self.assertIn('write "none"', turn["error"])
        self.assertNotIn("batch", frame)
        self.assertFalse(frame["tools"])
        retry, original = await self.prepare(frame, "retry", True)
        text = retry["messages"][1]["content"]
        for body in (text, original):
            self.assertIn(turn["error"], body)
            self.assertIn("archive, number 6, view output", body)
            self.assertIn(json.dumps(dict(name="todo", arguments=raw), separators=(",", ":")), body)
            self.assertNotIn("Hidden", body)
            self.assertNotIn("Private reasoning", body)
            self.assertNotIn("Not an argument", body)
            self.assertNotIn("hidden-id", body)
        self.assertNotIn('"constraints":', text)
        full, parts = _frames.assemble(self.ctx, frame)
        self.assertEqual(_recall.content.tool_input(full, parts, []), "Task")
        self.assertEqual([part["kind"] for part in parts], ["input", "diagnostic", "diagnostic"])
        self.assertTrue(parts[-1].get("submitted"))
        next_turn = rec["in_flight"] = dict(practice_id=7)
        fixed = {**supplied, "input": dict(supplied["input"], constraints="No network")}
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
            failed = await _contract.run("todo-infer", dict(messages=[dict(role="user", content=frame["input"])]))
        self.assertEqual(failed["code"], "ollama_tool_parse")
        _execute.interpret(self.ctx, rec, turn, failed, dict(tools=[]))
        self.assertEqual(turn["status"], "rejected")
        request, _ = await self.prepare(frame, "retry", True)
        text = request["messages"][1]["content"]
        self.assertIn(frame["input"], text)
        self.assertIn("Ollama could not parse the tool call", text)
        self.assertEqual(text.count(error), 1)
        self.assertFalse(frame["tools"])

    async def test_oversized_rejected_call_keeps_the_error_and_an_exact_archive_location(self):
        frame = _frames.create(dict(input="Read here", tools=[]))
        _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=6)
        turn = dict(practice_id=6)
        rec = dict(stack=[frame], in_flight=turn, meta=dict(successful=[]))
        args = dict(input=dict(context="source " * 30000, goal="Read", expected_output="Report"))
        response = native_reply(dict(here=[dict(name="todo", arguments=args)]))
        _execute.interpret(self.ctx, rec, turn, response, dict(tools=_schema.signatures(_recall.controls())))
        request, full = await self.prepare(frame, "retry", True)
        visible = request["messages"][1]["content"]
        self.assertIn(frame["input"], visible)
        self.assertIn("call[1].todo.arguments.input.constraints", visible)
        self.assertIn("number 6, view output", visible)
        self.assertNotIn(args["input"]["context"], visible)
        self.assertIn(args["input"]["context"], full)
        self.assertIn('"offset":' + str(full.index("\n[Rejected calls in submission order]")), visible)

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
        before = first["messages"][0]["content"].split("[Current practice", 1)[0]
        after = resumed["messages"][0]["content"].split("[Current practice", 1)[0]
        self.assertEqual(before, after)
        self.assertIn('means(collection="tools"', before)
        self.assertEqual([t["function"]["name"] for t in first["tools"]], [t["function"]["name"] for t in resumed["tools"]])
        self.assertNotIn("Receipt", first["messages"][1]["content"])
        self.assertIn("Receipt", resumed["messages"][1]["content"])
        standing = _contract.text("user", "standing", origin="User input")
        self.assertTrue(first["messages"][1]["content"].startswith("[User input]\nRead."))
        self.assertTrue(resumed["messages"][1]["content"].endswith("[" + standing + "]\nRead."))
        self.assertNotIn("\n[User input]\n", resumed["messages"][1]["content"])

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
        frame["diagnostic"] = _execute.rejection(last, _contract.text("diagnostics", "length"))
        request, _ = await self.prepare(frame, "retry", True)
        system, user = request["messages"]
        standing = _contract.text("user", "standing", origin="Parent assignment")
        self.assertTrue(user["content"].startswith(f"[{standing}]\n" + task))
        self.assertIn("300 identical", user["content"])
        self.assertNotIn("Saved in Archive", user["content"])

    async def test_oversized_receipt_does_not_displace_a_short_assignment(self):
        task = "Read the original task. " * 12
        body = "12345" * 105000
        focus = dict(first=7, text=task + body, calls=[], receipts=[dict(name="archive", ref=dict(chars=len(body)))],
                     parts=[dict(kind="input", length=len(task)),
                            dict(kind="result", name="archive", length=len(body), slot=0, ok=True)])
        turn = {}
        _, user = await _context.fit(self.ctx, dict(capacity_tokens=16384), focus, turn, "System", [])
        self.assertIn(task, user["content"])
        self.assertIn('"result":1', user["content"])
        self.assertEqual(turn["window"]["removed"], 1)
        self.assertEqual(focus["parts"][1]["start"], len(task))

    async def test_truncated_output_does_not_reserve_the_prior_generation_on_retry(self):
        task = "start " + "x" * 756 + " finish"
        frame = _frames.create(dict(input=task, tools=[]))
        frame.update(previous=6)
        last = dict(practice_id=6, decision_mode="json_schema", messages=[dict(content="")],
                    usage=dict(completion_tokens=8100))
        reason = _contract.text("diagnostics", "length")
        frame["diagnostic"] = _execute.rejection(last, reason)
        request, _ = await self.prepare(frame, "retry", True)
        visible = request["messages"][1]["content"]
        self.assertIn(task, visible)
        self.assertIn(reason, visible)
        self.assertNotIn("Saved in Archive", visible)
        self.assertNotIn("Rejected calls in submission order", visible)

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

    async def test_format_retry_searches_again_and_honors_empty_selection(self):
        frame = _frames.create(dict(input="Read the file", tools=[]))
        frame["history"] = [dict(owner=3, returns=[])]
        frame.update(previous=6, diagnostic=dict(number=6, text="Rejected", submitted="BAD-ARGS"))
        with patch.object(_recall, "label_note", AsyncMock(return_value=None)) as lookup:
            request, raw = await self.prepare(frame, "retry", True)
            self.assertIn("Read the file", raw)
            self.assertIn("BAD-ARGS", raw)
            self.assertNotIn("[Checklist Notes", str(request))
            lookup.assert_awaited_once()
            self.assertEqual(lookup.await_args.kwargs["query"], "Read the file")
            self.assertEqual(lookup.await_args.kwargs["returned_tools"], ())

    def test_retry_positions_keep_revisions_distinct_and_reserve_raw_references(self):
        old = dict(id="changed", revision="v1", index=1)
        def structured(value):
            return dict(decision_mode="json_schema", messages=[dict(content=json.dumps(value))])

        submitted = [dict(tool_calls=[dict(function=dict(name="checklist", arguments=json.dumps(dict(index=2))))]),
                     structured(dict(calls=[dict(name="checklist", arguments=dict(index=2))])),
                     structured(dict(calls=[], note_responses={"2": {}}))]
        for decision in submitted:
            with self.subTest(decision=decision):
                turn = dict(decision, practice_id=1, input_map=dict(state=dict(checklist_choices=[old])))
                rows = [dict(id="changed", revision="v2"), dict(id="changed", revision="v1")]
                _context.number_notes(rows, **_execute.correction_slots(dict(practices=[turn]), 1))
                self.assertEqual([m["index"] for m in rows], [3, 1])
                self.assertEqual(rows[1], old)
        for unrelated in [structured(dict(calls=[dict(name="archive", arguments=dict(index=2))])),
                          structured(dict(reply="checklist(action='open', index=2)")),
                          dict(decision_mode="json_schema", messages=[dict(content='{"index":2,')])]:
            self.assertEqual(list(_format.rejected_note_indices(unrelated)), [])

    def test_retry_never_reassigns_a_repaired_checklist_position(self):
        spec = dict(name="checklist", **load(MODULES / "agent/todos/data/builtins.yaml")["checklist"])
        original = dict(id="first", revision="v1", index=1)

        def contract(rows, structured):
            tools = _schema.signatures([_schema.checklist_choices(spec, rows)])
            return schema_request(tools) if structured else dict(tools=tools)

        for structured in (False, True):
            for action in ("open", "run"):
                for wrapped in (False, True):
                    with self.subTest(structured=structured, action=action, wrapped=wrapped):
                        args = dict(action=action, index=2)
                        if action == "run":
                            args["input"] = assignment("Read the record")
                        supplied = repr(args)
                        if wrapped:
                            supplied = dict(name="checklist", arguments=supplied)
                        fn = dict(name="checklist", arguments=supplied)
                        if structured:
                            body = json.dumps(dict(calls=[fn]))
                            result = dict(finish="stop", content=body)
                            turn = dict(decision_mode="json_schema", messages=[dict(content=body)])
                        else:
                            result = dict(finish="tool_calls", tool_calls=[dict(function=fn)])
                            turn = dict(tool_calls=result["tool_calls"])
                        turn.update(practice_id=1, input_map=dict(state=dict(checklist_choices=[original])))
                        with self.assertRaises(_graph.Gap):
                            _format.decision(result, contract([original], structured), turn)
                        rows = [dict(id="different", revision="v1")]
                        _context.number_notes(rows, **_execute.correction_slots(dict(practices=[turn]), 1))
                        self.assertEqual(rows[0]["index"], 3)
                        with self.assertRaises(_graph.Gap):
                            _format.decision(result, contract(rows, structured), {})
                        items, _ = _format.decision(result, contract([dict(index=2)], structured), {})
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
                self.assertIn("context", {t["function"]["name"] for t in request["tools"]})
                self.assertIn("search/40", user["content"])
                self.assertEqual(frame["available"], {"context": 3})
                self.assertEqual(_format.parse_native([dict(function=next_call)],request["tools"],{}), [next_call])
                child = _frames.create(dict(input="Read", tools=[next_call]), 7, "/0", frame)
                with patch.object(_contract, "run", AsyncMock(return_value={"ok": True})) as run:
                    await _execute.invoke(self.ctx, {}, child, dict(catalog=catalog), next_call, "7/0/0")
                    run.assert_awaited_once_with("todo-operation", dict(name="context", args=next_call["arguments"],
                                                                        session=dict(catalog=catalog)))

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
            self.assertEqual(_recall.content.tool_input(text, parts, []), "root\nassignment\nmemory\nreply")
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
        self.assertEqual(miss["unfiltered"]["name"], "session_recall")
        self.assertEqual(_dialogue.recall(rec, miss["unfiltered"]["arguments"])["matches"], hit["matches"])
        self.assertNotIn("unfiltered", _dialogue.recall(rec, dict(start=2, query="absent")))
        for row in (hit, miss):
            raw = json.dumps(row)
            section = dict(kind="result", name="session_recall", length=len(raw))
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
        self.assertEqual(scope["read_candidates"], dict(name="session_recall", arguments=dict(turns=[1])))
        self.assertEqual(_recall.archive_scope(rec, owner, "output"), {})
        self.assertEqual(_recall.archive_scope(rec, dict(input_kind="child"), "input"), {})
        earlier = _recall.archive_scope(rec, dict(owner, practice_id=1), "exchange")
        self.assertEqual(earlier["user_turn"], 1)
        self.assertNotIn("read_candidates", earlier)
        for speaker in ("user", "assistant", "both"):
            item = dict(name="session_recall", arguments=dict(indexed=speaker))
            page = await _execute.invoke(self.ctx, rec, {}, dict(practice_id=5), item, "5/0/0")
            raw = json.dumps(page)
            part = dict(name="session_recall", kind="result", prefix=0, length=len(raw), ok=True)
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
        part = dict(name="session_recall", kind="result", prefix=0, length=len(raw), ok=True)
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
            parts.append(dict(kind="result" if slot == 0 else "evidence", name="session_recall",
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
        self.assertTrue(body.endswith(task))
        self.assertEqual(sum(p["length"] for p in mapped), len(body))
        turn = dict(input_map=dict(parts=mapped), status="done")
        records = _recall.content.digests(turn, {"input": {"messages.1.user": body}, "output": {}}, 1000)
        self.assertEqual(records["input"], "Input: child interpretation / Recover the statement")
        self.assertEqual(records["source"], {"origin": "done"})
        visible = [row for row in _recall.content.sections(body, mapped) if row[2]]
        self.assertEqual([raw for _, _, raw in visible],
                         ["child interpretation", "no record", words, "what was it?", task])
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
                     dict(kind=kind, ok=True, prefix=0, length=len(raw), name="session_recall"),
                     dict(kind="done", number=7, length=len(reply), prefix=0)]
            body, mapped = _context.input_text(dict(text=task+raw+reply, parts=parts, origin="User input",
                                                     first=8, input_kind="resume"))
            turn = dict(input_map=dict(parts=mapped), status="done")
            records = _recall.content.digests(turn, {"input": {"messages.1.user": body}, "output": {}}, 1000)
            self.assertEqual(records["input"], "Input: child output / active task")
            self.assertEqual(records["source"], dict(origin="child_reply", source_practice=7))
            self.assertNotIn("first input", body)
            self.assertTrue(body.endswith(task))
            self.assertLess(body.index("earlier reply"), body.index("Standing task"))
            self.assertNotIn("\n[User input]\n", body)
            self.assertEqual(_context.passage_source(turn, dict(view="input", part="digest", offset=0,
                                                               origin="child_reply", source_practice=7)),
                             dict(origin="child_reply", source_practice=7))

    async def test_receipt_status_does_not_choose_a_method(self):
        method = "practice.recover"
        rows = {k: dict(path=["Practice", k], overview=k) for k in (method, "a", "b", "c")}
        scores = {"a": .8, "b": .6, "c": .3, method: .2}
        with patch.object(_recall.checklists, "snapshot", return_value=(None, rows)), \
                patch.object(_recall.checklists, "revision", return_value="rev"), \
                patch.object(_recall, "dense_scores", AsyncMock(return_value=scores)) as rank:
            for source in ("todo", "resume"):
                for ok in (False, True):
                    for score, expected in ((.2, ["a", "b", "c"]), (.7, ["a", method, "b"])):
                        scores[method] = score
                        frame = dict(input="inspect", tools=[], results=[dict(ok=ok)])
                        matches = await _recall.label_note(self.ctx, {"checklist": {}}, frame, {}, source=source)
                        self.assertIn(method, rank.await_args.args[2])
                        self.assertEqual([m["id"] for m in matches], expected)
                        self.assertTrue(all(m["method"] == "reranked" for m in matches))

    def test_rank_by_cosine_across_queries_without_reserved_slots(self):
        high, low = dict(a=.9, b=.8, c=.7), dict(d=.5, e=.4)
        for primary, extra in ((high, low), (low, high)):
            hits = _recall.rank_notes(primary, "resume", failure=extra)
            self.assertEqual([m["id"] for m in hits], ["a", "b", "c", "d", "e"])
            self.assertEqual(hits[3]["source"], "failure" if primary is high else "resume")

    async def test_repeat_search_uses_only_the_event_and_reader_name_without_guaranteeing_a_match(self):
        rows = {k: dict(path=["Method", k], overview=k) for k in ("task", "other", "failure", "repeat")}
        frame = dict(input="private task", tools=[], results=[dict(ok=True, repeat_of="1/0", text="private body")])
        scores = [dict(task=.9, other=.8), dict(failure=.6), dict(repeat=.5)]
        with patch.object(_recall.checklists, "snapshot", return_value=(None, rows)), \
                patch.object(_recall.checklists, "revision", return_value="rev"), \
                patch.object(_recall, "dense_scores", AsyncMock(side_effect=scores)) as rank:
            turn = {}
            result = await _recall.label_note(self.ctx, {"checklist": {}}, frame, turn, source="resume",
                                              query="private task", failed_tools=["first"], repeated_tools=["reader"])
        self.assertEqual([m["id"] for m in result], ["task", "other", "failure"])
        self.assertEqual(rank.await_args_list[-1].args[1], _contract.text("recall", "repeat_query", names="reader"))
        self.assertEqual(turn["note_lookup"]["shortlist"][-1]["source"], "repeat")
        self.assertNotIn("Repeated content", _context.compact_notes(result))
        self.assertNotIn("private", str(turn["note_lookup"]["repeat"]))
        self.assertNotIn("private", _context.compact_notes(result))
        best, = _recall.rank_notes(dict(task=.8), "resume", repeat=dict(task=.7))
        self.assertEqual((best["id"], best["source"], best["cosine"]), ("task", "resume", .8))

    async def test_failure_search_uses_only_names_and_preserves_primary_hits_on_failure(self):
        rows = {k: dict(path=["Practice", k], overview=k) for k in ("a", "b", "c", "d")}
        frame = dict(input="inspect", tools=[], results=[dict(ok=False, error="private body")])
        primary = dict(a=.8, b=.6, c=.3, d=.2)
        for extra in (dict(a=.9, b=.1, c=.2, d=.7), RuntimeError("offline")):
            turn = {}
            with patch.object(_recall.checklists, "snapshot", return_value=(None, rows)), \
                    patch.object(_recall.checklists, "revision", return_value="rev"), \
                    patch.object(_recall, "dense_scores", AsyncMock(side_effect=[primary.copy(), extra])) as rank:
                matches = await _recall.label_note(self.ctx, {"checklist": {}}, frame, turn, source="resume",
                                                   query="inspect", failed_tools=["example"])
            self.assertEqual([call.args[1] for call in rank.await_args_list],
                             ["inspect", _contract.text("recall", "failure_query", names="example")])
            if isinstance(extra, dict):
                self.assertEqual([m["id"] for m in matches], ["a", "d", "b"])
                self.assertEqual([m["source"] for m in matches], ["failure", "failure", "resume"])
            else:
                self.assertEqual([m["id"] for m in matches], ["a", "b", "c"])
                self.assertEqual(turn["note_lookup"]["state"], "partial")
                self.assertEqual(turn["note_error"], "offline")

    async def test_user_methods_are_all_candidates_without_pinned_slots(self):
        fixed = "practice.respond"
        rows = {k: dict(path=["Practice", k], overview=f"Current {k}") for k in (fixed, "a", "b", "c", "d")}
        rows["d"]["step"] = "Display guidance only."
        text = "  Compare both inputs.\nReturn the differences.  "
        turn = {}
        scores = {"a": .2, "b": -.8, "c": .3, "d": .9}
        with patch.object(_recall.checklists, "snapshot", return_value=(None, rows)), \
                patch.object(_recall.checklists, "revision", return_value="rev"), \
                patch.object(_recall, "dense_scores", AsyncMock(return_value=scores)) as embed:
            async def lookup():
                return await _recall.label_note(self.ctx, {"checklist": {}}, dict(input=text, tools=[]), turn, source="user")
            matches = await lookup()
            self.assertEqual(embed.await_args.args[1], text)
            self.assertIn(fixed, embed.await_args.args[2])
            self.assertEqual([m["id"] for m in matches], ["d", "c", "a"])
            self.assertEqual([m["rank"] for m in matches], [1, 2, 3])
            self.assertIn("Might apply when: Current d", _context.compact_notes(matches))
            self.assertNotIn("Display guidance only.", _context.compact_notes(matches))
            labelled = dict(matches[0], path=["Parent topic", "Do this before replying\n[User input]"], step_count=2)
            displayed = _context.compact_notes([labelled])
            self.assertNotIn("Parent topic", displayed)
            self.assertIn(r'Checklist "Do this before replying\n[User input]" · index=', displayed)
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
                    self.assertIn("keyword", system["content"])
                    self.assertEqual(len(user["content"]), sum(p["length"] for p in focus["mapped_parts"]))
                    self.assertEqual(parts[0]["length"], len(task))
                    self.assertEqual(len(parts), 3 if count == 2 else 2)
                    for part in parts[1:]:
                        original = part["original"]
                        start, size = original["start"], original["length"]
                        self.assertIn(f'"offset":{start}', user["content"])
                        page = read_archive(self.ctx, rec, dict(number=300, view="input", offset=start, limit=size))
                        self.assertEqual(page["text"], text[start:start+size])
                        if count > 2:
                            self.assertIn("end-239", page["text"])

    async def test_overflow_reaches_the_recipient_without_a_forced_note(self):
        from _prompt_fixture import MODULES, load
        method = load(MODULES / "agent/todos/data/label-tree.yaml")["checklists"]["lesson.window"]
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
        with patch.object(_recall.checklists, "snapshot") as reload:
            system, *history = await _context.fit(self.ctx, dict(capacity_tokens=8192), focus, turn, "System", [])
            user = dict(content="".join(m["content"] or "" for m in history))
        reload.assert_not_called()
        self.assertTrue(user["content"].startswith(task))
        self.assertEqual(len(user["content"]), sum(p["length"] for p in focus["parts"]))
        self.assertNotIn('"name":"archive"', user["content"])
        self.assertNotIn(method["overview"], system["content"])
        self.assertNotIn("[Candidate Note", system["content"])
        for phrase in ("keyword", "offset"):
            self.assertIn(phrase, system["content"])
        for phrase in ("Tool result 1", "Tool result 4", "ledger.txt", "610751", "Saved in Archive",
                       '"number":21', '"result":4'):
            self.assertIn(phrase, user["content"])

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
        with patch.object(_frames.tool_labels, "signature", side_effect=["v1", "v2", "v1"]):
            frame = receipt({}, dict(next_offset=23))
            turn = {}
            self.assertIsNone(_frames.page_offer(None, frame, [spec], turn, {"next_page": {}}))
            self.assertIsNone(_frames.page_offer(None, frame, [spec], turn, {}))
            self.assertNotIn("page_from", turn)
            page = _frames.page_offer(None, frame, [spec], turn, {})
            self.assertEqual(page["name"], "next_page")
            self.assertEqual(turn["page_from"], "7/0")
            turn["page_from"] = "8/0"
            with self.assertRaises(_graph.Gap):
                _frames.bind_page([dict(name="next_page", arguments={})], turn, frame, [])

    def test_archived_page_points_to_the_original_source(self):
        args = dict(number=6, result=2, offset=1200, limit=1000000)
        focus = dict(first=15, calls=[dict(name="archive", arguments=args)], receipts=[{}])
        notice = _context._notice(focus, dict(kind="result", slot=0, name="archive", ok=True))
        self.assertIn('"number":6', notice)
        self.assertIn('"result":2', notice)
        self.assertIn('"offset":1200', notice)
        self.assertNotIn("1000000", notice)
        self.assertNotIn('"number":15', notice)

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
        with patch.dict(_contract.section("memory_labels"), unknown="NO-VALUE"):
            self.assertIn("NO-VALUE", _inputs.memory_header(1, dict(number=1, origin="user_input")))
            summary = _inputs.memory_header(1, dict(number=2, origin="model_summary"))
            self.assertEqual(summary.count("NO-VALUE"), 2)
            self.assertNotIn("NO-VALUE", _inputs.memory_header(1, dict(number=1, origin="input", status="done")))
        with patch.dict(_contract.section("tool_output"), lookup_disabled="OFF", lookup_unavailable="DOWN"):
            for state, label in (("disabled", "OFF"), ("failed", "DOWN")):
                _, values = _recall.tool_facts(dict(tool_lookup=dict(state=state)), [], [], {})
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
        spec = next(t for t in _recall.controls() if t["name"] == "archive")
        args = dict(number=4, view="input", keyword="key", limit=8)
        row = dict(ok=True, name="archive", ref={}, invocation="7/0")
        frame = dict(results=[row], tools=[dict(name="archive", arguments=args)])
        page = _recall.read_passage("key 1\nskip\nkey 2", args)
        self.assertEqual(page["next_offset"], 11)
        with patch.object(_frames.tool_labels, "signature", return_value="current"):
            _frames.receipt_state(None, frame, spec, page)
            turn = {}
            self.assertEqual(_frames.page_offer(None, frame, [spec], turn, {})["name"], "next_page")
            call, = _frames.bind_page([dict(name="next_page")], turn, frame, _schema.signatures([spec]))
        self.assertEqual(call["arguments"], dict(args, offset=11))

    async def test_each_child_sees_only_its_own_notes_once(self):
        rows = {"a": dict(path=["first"], overview="First method"),
                "b": dict(path=["other"], overview="Other method"),
                "c": dict(path=["third"], overview="Third method", step="Do not inject this body."),
                "d": dict(path=["last"], overview="Fourth method")}
        task = dict(input="a", tools=[
            dict(name="exec", arguments=dict(argv=["python", "-c", "print('a b')"], timeout=3)),
            dict(name="archive", arguments=dict(number=1, offset=0, limit=25))])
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
            patch.object(_recall.labels, "read", return_value={"tools": {}}),
            patch.object(_recall, "score_documents", AsyncMock(return_value={"checklist": .5})) as tools,
            patch.object(_recall, "dense_scores", AsyncMock(return_value=scores)) as embed,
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
                self.assertEqual(system.count("[Checklist Notes · optional candidates]"), 1)
                self.assertNotIn("Do not inject", system)
                self.assertNotIn("review", system.lower())
                self.assertNotIn("Proposed Todo", body)
                self.assertIn(assignment["input"], body)
                notes = turn["note_matches"]
                self.assertEqual([n["slot"] for n in notes], [slot]*3)
                self.assertEqual([n["id"] for n in notes], ["b", "c", "a"])
                self.assertEqual([n["rank"] for n in notes], [1, 2, 3])
                self.assertEqual([n["cosine"] for n in notes], [0.03, 0.02, -0.4])
                self.assertEqual(len(turn["note_lookup"]["matches"]), 3)
                self.assertEqual(tools.await_args.args[1], _recall.content.tool_input(
                    *_frames.assemble(self.ctx, child), child["tools"]))
                self.assertEqual(turn["operation_names"].count("checklist"), 1)
                rec["stack"].pop()
                _frames.collect(self.ctx, parent, child["destination"], slot+1, "reply")
            self.assertEqual([c.args[1] for c in embed.await_args_list], [
                "a\nexec\npython\n-c\nprint('a b')\n3\narchive\n1\n0\n25", "first\nreply",
                "a\nexec\npython\n-c\nprint('a b')\n3\narchive\n1\n0\n25"])
            self.assertEqual(tools.await_count, len(batch))
            self.assertTrue(all(set(c.args[2]) == set(rows) for c in embed.await_args_list))
            self.assertNotIn("Do not inject", str(embed.await_args_list))

    async def test_literal_labels_do_not_bypass_automatic_selection(self):
        self.ctx.cfg["todos"] = {}
        rows = {key: dict(path=["same"], overview=f"Overview {key}") for key in ("c", "b", "a")}
        with patch.object(_recall.checklists, "snapshot", return_value=(None, rows)), \
                patch.object(_recall.checklists, "revision", return_value="rev"):
            lookup = {}
            matches = await _recall.label_note(self.ctx, {"checklist": {}}, dict(input="same", tools=[]), lookup)
            self.assertIsNone(matches)
            self.assertIsNone(await _recall.label_note(self.ctx, {"checklist": {}},
                                                       dict(input="unknown", tools=[]), lookup))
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

    async def test_memory_refills_after_archiving_a_large_return(self):
        from ai_new.modules.agent_common.llm.private import _client
        body = "LARGE-RETURN" + "r" * 2400
        records = [dict(number=n, rank=i, position=i, view="input", origin="user_input", part="digest",
                        offset=0, chars=len(f"Practice marker {n}"), text=f"Practice marker {n}")
                   for i, n in enumerate((5, 5, 2), 1)]
        decision = "exec 5/0 ok"
        records[1].update(view="output", origin="tool_receipt", matched_origin="model_summary", text=decision, chars=len(decision),
                          tool_record=decision, observations=["5/0"], summary_profile="pc",
                          summary_excerpts=[dict(invocation="5/0", text="Owned result")])
        for endpoint in (_client.DEEPSEEK, "http://localhost:11434/v1"):
            for room in (0, 1, 2, 3):
                self.ctx.cfg["llm"] = dict(base_url=endpoint, schema_first=True)
                frame = _frames.create(dict(input="Standing task", tools=[
                    dict(name="means", arguments=dict(collection="tools", query="search"))]))
                frame.update(previous=6, state="preparing", results=[dict(number=6, name="means", invocation="6/0",
                             ok=True, detail="", ref=dict(chars=len(body)))])
                current = dict(practice_id=7, input_kind="resume", previous_in_frame=6,
                               memory_lookup=dict(state="matched", candidates=records,
                                                  rerank=dict(selected=[1, 2, 3])), tool_lookup=dict(state="no_match"))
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
                        patch.object(_context, "resolve", return_value=body), \
                        patch.object(_context, "archive", side_effect=lambda ctx, text: text), patch.object(self, "acall", size):
                    rec = dict(meta=dict(request_number=6), sources={}, messages=[
                        dict(kind="human", root_round=n, content=f"Practice marker {n}") for n in (2, 4, 5, 6)])
                    request = await _execute.prepare(self.ctx, rec, current, frame, session)
                recall.assert_awaited_once()
                text = request["messages"][1]["content"]
                self.assertNotIn("LARGE-RETURN", text)
                self.assertIn("Standing task", text)
                self.assertEqual(current["window"]["removed"], 1)
                expected = sorted((row["number"], row["view"]) for row in records[:room])
                shown = current["memory_lookup"]["shown"]
                self.assertEqual([(row["number"], row["view"]) for row in shown], expected, (endpoint, measurements))
                self.assertEqual(_context._dialogue.indexed(shown), [
                    (1, 2, 4, 5).index(n)+1 for n, side in expected if side == "input"])
                spec = next(t["function"] for t in _schema.request_tools(request)
                            if t["function"]["name"] == "session_recall")
                self.assertEqual("indexed" in spec["parameters"]["properties"], bool(room))
                self.assertEqual(measurements[-1], (room, False))
                self.assertEqual(text.count(decision), int(room >= 2))
                self.assertEqual(text.count("Owned result"), int(room >= 2))
                self.assertEqual(text.count("Receipt 5/0 · excerpt selected by pc"), int(room >= 2))
                for i, (n, side) in enumerate(expected, 1):
                    self.assertEqual(shown[i-1]["observations"], ["5/0"] if side == "output" else [])
                    self.assertIn(f"[Memory {i} · practice {n} ", text)
                    self.assertIn(f"> Practice marker {n}" if side == "input" else decision, text)
                    operation = dict(name="archive", arguments=dict(index=i))
                    self.assertEqual(_recall.bind_memory(self.ctx, current, operation, session)["arguments"]["number"], n)
                with self.assertRaises(_graph.Gap):
                    _recall.bind_memory(self.ctx, current, dict(name="archive", arguments=dict(index=room+1)), session)

    async def test_memory_fits_the_rendered_excerpt_and_keeps_status_before_summary(self):
        limit = _context.policy.recall.digest_chars
        first = dict(number=5, rank=1, view="input", origin="user_input", part="digest", offset=0)
        lower = dict(number=2, rank=2, view="input", origin="user_input", part="digest", offset=0, text="L" * limit)

        async def check(body, *, short=False, receipt=False, summarized=False, partial=False, compress=False):
            source = dict(first, text=body, chars=len(body), limit=len(body))
            if receipt:
                source.update(origin="tool_receipt", matched_origin="model_summary", view="output",
                              tool_record=body, observations=["5/0"])
            expected = dict(source)
            if short:
                expected.update(text=_context.content.clip(body, limit), excerpt=True, limit=limit)
            if receipt:
                source.update(summary_profile="pc", summary_excerpts=[dict(invocation="5/0", text="Quoted result")])
            if summarized:
                expected.update(source)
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
            self.assertEqual("Quoted result" in user["content"], summarized)
            self.assertEqual(measurements[-1], budget)
            self.assertEqual(focus["mapped_parts"][0]["length"], len(user["content"]) - len("task"))
            shown, = turn["memory_lookup"]["shown"]
            self.assertEqual((shown["index"], shown["rank"], shown["number"]), (1, 1, 5))
            self.assertEqual(shown["observations"], ["5/0"] if receipt else [])
            self.assertEqual("summary_profile" in shown, summarized)
            self.assertEqual(bool(shown.get("excerpt")), short)

        await check("X" * (limit + 1))
        await check("X" * limit + "Z" * limit, compress=True)
        body = "A" * limit + "extra " * 40
        with patch.dict(_contract.section("recall"), memory_excerpt="notice " * 50 + "$index $view"):
            await check(body)
        await check(body, short=True, partial=True)
        await check(body, partial=True)
        await check("exec 5/0 ok", receipt=True, partial=True)
        await check("exec 5/0 ok", receipt=True, summarized=True, partial=True)

    async def test_archived_quotes_yield_to_the_current_assignment_under_pressure(self):
        raw = dict(number=1, origin="model_output", status="done", part="assistant.0",
                   offset=0, cosine=1.0, text="Old record " * 4000)
        summary = dict(number=1, origin="model_summary", summary_profile="pc", source_origin="user_input",
                       view="output", part="digest", offset=0, text="Claim",
                       tool_record="Submitted: exec · Tool receipts: " + "exec failed " * 4000)
        for hit in (raw, summary):
            with self.subTest(origin=hit["origin"]):
                focus = dict(first=2, text="task", parts=[dict(kind="input", length=4)], memories=[hit])
                turn = dict(memory_lookup=dict(state="matched"))
                _, user = await _context.fit(self.ctx, dict(capacity_tokens=900), focus, turn, "System", [])
                self.assertEqual(user["content"], "task")
                self.assertEqual(turn["window"]["removed"], 0)
                self.assertEqual(turn["memory_lookup"]["state"], "outside_window")
                self.assertEqual(turn["memory_lookup"]["shown"], [])
                self.assertEqual(focus["mapped_parts"], [dict(kind="input", length=4)])

    async def test_optional_methods_cannot_displace_a_batch_that_fits(self):
        matched = _context.ranked_heading(dict(source="user", method="vector", cosine=.2))
        self.assertEqual(matched, "[Matched to the user input]")
        matches = [dict(slot=slot, rank=rank, cosine=0.1, path=[str(rank)],
                        id=f"m{rank}", revision="rev", overview=f"Method {rank} for the task.")
                   for slot in range(1, 31) for rank in range(1, 4)]
        compact = _context.compact_notes(matches)
        self.assertEqual(compact.count("Method 1 for the task."), 1)
        self.assertNotIn("0.1", compact)
        note = compact
        parts = [dict(kind="input", length=4)] + [dict(kind="done", length=30, slot=0, number=1) for _ in range(30)]
        text = "task" + "x" * 900
        turn = dict(note_matches=matches)
        system, user = await _context.fit(self.ctx, dict(capacity_tokens=900),
                                          dict(first=1, text=text, parts=parts),
                                          turn, _contract.section("system")["rules"]["notes"] + "\n" + _contract.section("system")["rules"]["scores"], [], note)
        self.assertEqual(user["content"], text)
        self.assertEqual(turn["window"]["removed"], 0)
        self.assertIn('collection="checklists"', system["content"])
        self.assertNotIn("0.1", system["content"])
        self.assertEqual(len(turn["note_matches"]), 90)

    def test_only_visible_experimental_notes_ask_their_own_question_once(self):
        sample = dict(index=3, method="reranked", id="fixture", revision="one", source="user",
                      overview="A $literal scene.", tools=["checklist"])
        matches = [sample, dict(sample, method="linked", via_tools=["checklist"]),
                   dict(sample, index=6, id="other", method="reranked", overview="Another scene.")]
        standard = _context.compact_notes(matches)
        questions = _context.note_questions(matches)
        experimental = _context.compact_notes(matches, note_responses=True)
        self.assertEqual(list(questions), ["3", "6"])
        for key, scene in (("3", "A $literal scene."), ("6", "Another scene.")):
            question = questions[key]
            self.assertIn(f"[Candidate Note {key}]", question)
            self.assertIn(f"Might apply when: {scene}\nDoes this situation apply to the current practice?", question)
            self.assertIn("Would you use this Checklist here, and if so, how?", question)
            self.assertEqual(experimental.count(question), 1)
            self.assertEqual(standard.count(scene), 1)
            self.assertNotIn("Tools linked", question)
        self.assertNotIn("Does this situation apply", standard)
        self.assertEqual(_context.compact_notes([], note_responses=True), "")
        self.assertEqual(_context.note_questions([]), {})
        with patch.dict(_contract.section("recall"), note_question="$note\nAn updated question?"):
            updated = _context.note_questions(matches)
            self.assertEqual(_context.compact_notes(matches), standard)
            self.assertIn(updated["3"], _context.compact_notes(matches, note_responses=True))
            self.assertTrue(updated["3"].endswith("An updated question?"))

    async def test_experimental_note_keys_follow_window_fitting_and_native_fallback(self):
        from ai_new.modules.agent.todos.private import _inputs
        spec = load(MODULES / "agent/todos/data/builtins.yaml")["checklist"]
        self.ctx.cfg["llm"] = dict(schema_first=False)
        for fits in (True, False):
            frame = _frames.create(dict(input="Read the file", tools=[]))
            frame["state"] = "preparing"
            turn = dict(practice_id=7, input_kind="user", tool_lookup=dict(state="no_match"))
            session = dict(controls={t["name"]: t for t in _recall.controls()},
                           catalog=dict(checklist=dict(name="checklist", **spec)))
            matches = [dict(slot=1, rank=i, cosine=.2, index=i, path=["Test", str(i)],
                            id=f"sample{i}", revision="abc", overview=f"Test {i}." * 100,
                            tools=["archive"]) for i in (1, 3)]
            measurements = [dict(ok=True, input_tokens=n, capacity=8192) for n in ((2048,) if fits else (8192, 2048))]
            with patch.object(_execute, "initial_notes", AsyncMock(return_value=matches)), \
                    patch.object(_recall, "suggest_tools", AsyncMock(return_value=([], None))), \
                    patch.object(_context, "status", AsyncMock(return_value=dict(capacity_tokens=8192))), \
                    patch.object(_context, "archive", side_effect=lambda ctx, text: text), \
                    patch.object(self, "acall", AsyncMock(side_effect=measurements)) as measure:
                request = await _execute.prepare(self.ctx, dict(meta={}, sources={}), turn, frame,
                                                 session, note_responses=True)
            first = measure.await_args_list[0].args[1]["response_format"]["json_schema"]["schema"]
            self.assertEqual(first["anyOf"][0]["properties"]["note_responses"]["required"], ["1", "3"])
            self.assertEqual(bool(turn.get("notes_outside_window")), not fits)
            self.assertEqual(turn["note_response_indices"], [1, 3] if fits else [])
            self.assertEqual(turn["tool_sources"].get("archive", []),
                             [dict(kind="note", index=i) for i in (1, 3)] if fits else [])
            self.assertEqual("checklist" in turn["tool_sources"], fits)
            self.assertEqual("response_format" in request, fits)
            self.assertEqual("tools" in request, not fits)
            self.assertEqual({k: request[k] for k in measure.await_args.args[1]}, measure.await_args.args[1])
            system = request["messages"][0]["content"]
            self.assertEqual("public Note responses" in system, fits)
            self.assertEqual("Test 1." in system, fits)
            if fits:
                with self.assertRaisesRegex(ValueError, "decision grammar"):
                    _inputs.check_request(turn, dict(request, tools=[]))
                mutated = json.loads(json.dumps(request))
                schema = mutated["response_format"]["json_schema"]["schema"]
                calls = schema["anyOf"][0]["properties"]["calls"]
                calls["items"] = {}
                with self.assertRaisesRegex(ValueError, "decision grammar"):
                    _inputs.check_request(turn, mutated)
                self.assertIn('exact Note keys: "1", "3"', system)
                self.assertIn('Choose independently from "yes", "no", "undecided".', system)
                self.assertIn("An answer cannot execute a tool or deliver a result.", system)
                self.assertEqual(list(turn["note_questions"]), ["1", "3"])
                question = turn["note_questions"]["3"]
                self.assertEqual(system.count(question), 1)
                for branch in request["response_format"]["json_schema"]["schema"]["anyOf"]:
                    fields = branch["properties"]["note_responses"]["properties"]
                    self.assertEqual(list(fields), ["1", "3"])
                    self.assertEqual(fields["3"]["description"], question)
                self.assertNotIn("Use native tool calls", system)
                turn["note_response_indices"] = [3]
                with self.assertRaisesRegex(ValueError, "Note response contract"):
                    _inputs.check_request(turn, request)
            else:
                self.assertIn("Use native tool calls", system)
                self.assertEqual(turn["note_questions"], {})
                self.assertNotIn("Does this situation apply", system)
                self.assertNotIn("decision_mode", turn)

    def test_note_choice_policy_reaches_prompt_schema_and_rejection_together(self):
        fields = _contract.input_policy()["note_response_fields"]
        values = ["first", "second", "unsure"]
        shape = {key: dict(fields[key], enum=values) for key in ("applies_to_current_practice", "use_checklist")}
        with patch.dict(fields, shape):
            choices = _contract.note_choices()
            values_for_prompt = dict(note_response_keys='"7"', note_choices=choices,
                                     names="", number=1, started_at="now")
            rules = _contract.assemble(dict(note_responses=True), values_for_prompt)["rules"]
            self.assertEqual(choices, '"first", "second", "unsure"')
            self.assertIn(choices, rules)
            self.assertIn(choices, _format._invalid_decision([7]))
            actual = _schema.note_response_schema([7])["properties"]["7"]["properties"]
            for field in shape:
                self.assertEqual(actual[field]["enum"], values)

    async def test_note_keeps_choice_and_overview_under_pressure(self):
        matches = [dict(slot=1, rank=i, cosine=-i/10, path=["test", str(i)],
                        id=f"test{i}", revision="abc", overview=f"Inspect sample {i}.") for i in range(1, 4)]
        note = _context.compact_notes(matches)
        rules = "\n".join((_contract.section("system")["rules"]["notes"], _contract.section("system")["rules"]["scores"]))
        capacity = 8000
        for mode in ("full", "outside"):
            turn = dict(note_matches=matches)
            shown = []
            def render(visible, overflow):
                shown.append([b["index"] for b in _context.note_bindings(visible)])
                return rules
            messages = await _context.fit(self.ctx, dict(capacity_tokens=capacity),
                                          dict(first=1, text="task", parts=[dict(kind="input", length=4)]),
                                          turn, rules, [], note, render=render)
            self.assertEqual(shown[-1], [1, 2, 3] if mode == "full" else [])
            system = messages[0]["content"]
            for phrase in ("optional method", "cannot establish", 'checklist(action="open"',
                           "never success probability", "N is the Note number in this request only"):
                self.assertIn(phrase, system)
            self.assertEqual("note_omitted" in turn, mode != "full")
            self.assertLess(turn["window"]["input_tokens"], capacity)
            capacity = (turn["window"]["input_tokens"] - 1) * 4 // 3
            if mode == "outside":
                self.assertIn("exceeded this window", system)
                self.assertNotIn("[Cosine scores by tool rank or Note number]", system)
                self.assertIn('collection="checklists"', system)
            else:
                for i in range(1, 4):
                    self.assertIn(f"Inspect sample {i}.", system)
                    self.assertIn(f"[Candidate Note {i}]", system)
                    self.assertNotIn(f"test{i}", system)
                self.assertNotIn("Cosine scores", system)
                self.assertNotIn("abc", system)
            self.assertEqual([item["revision"] for item in turn["note_matches"]], ["abc"] * 3)
            self.assertEqual(messages[1]["content"], "task")


class RetrievalInputTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        self.ctx = SimpleNamespace(api=self, cfg={"todos": {"embedding_model": "local", "embedding_url": "http://127.0.0.1:11434/api/embed"}})
        self.ctx.cfg["todos"]["recall_selector"] = load(MODULES / "agent_common/config/data/pc-model.yaml")["todos"]["recall_selector"]

    def call(self, name, payload, caller=None):
        self.assertEqual(name, "codec.json_encode")
        return {"text": json.dumps(payload["value"])}

    async def test_embedding_device_is_not_pinned_to_cpu(self):
        async def send(name, payload, caller=None):
            self.assertEqual(name, "net.request")
            body = json.loads(payload["body"])
            if expected is None:
                self.assertNotIn("num_gpu", body.get("options", {}))
            else:
                self.assertEqual(body["options"]["num_gpu"], expected)
            self.assertFalse(body["truncate"])
            self.assertEqual(body["options"]["num_ctx"], 8192)
            return dict(ok=True, text='{"embeddings":[[1,0]]}')
        self.ctx.api = SimpleNamespace(acall=send, call=lambda name, data, caller=None:
            {"value": json.loads(data["text"])} if name == "codec.json_decode" else self.call(name, data))
        self.ctx.cfg["todos"].update(embedding_model="another-model", embedding_context_length=8192, embedding_keep_alive=-1)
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
        def experience(ctx, sid, turn):
            return {"input": {"messages.1.user": text}, "output": {}}
        async def scores(ctx, query, docs, scope, trace, *, groups=None):
            return {key: 0.3 if "unique detail" in text else -0.5 for key, text in docs.items()}
        with patch.object(_recall, "dense_scores", scores), patch.object(_context, "experience", experience), \
                patch.object(_context, "archive", side_effect=lambda ctx, text: text), \
                patch.object(_context, "resolve", side_effect=lambda ctx, text: text), \
                patch.object(_context, "call", side_effect=lambda ctx, name, **kw: (
                    {"value": json.loads(kw["text"])} if name == "codec.json_decode" else self.call(name, kw))):
            result = await _recall.lookup(self.ctx, rec, dict(query="detail"), session, "test")
            self.assertEqual(len(result["matches"]), 3)
            self.assertEqual(result["ranked"], len(entries))
            self.assertIn("suggestion", result["guidance"])
            self.assertIn("weak", result["guidance"])
            fourth = await _context.match(self.ctx, session, result["next"]["arguments"])
            self.assertEqual(fourth["match"]["rank"], 4)
            hits = result["matches"] + [fourth["match"]]
            self.assertEqual(len({hit["number"] for hit in hits}), 4)
            for hit in hits:
                self.assertEqual(hit["text"], "Input: " + text)
                self.assertEqual(hit["part"], "digest")
                args = {k: hit[k] for k in ("view", "part", "number", "offset", "limit")}
                page = read_archive(self.ctx, rec, args)
                self.assertEqual(hit["text"], page["text"])

    async def test_one_tool_with_multiple_routes_occupies_one_rank(self):
        docs = {key: dict(text=key, origin=dict(paths=[[key, "find"], [key, "locate"]]))
                for key in ("alpha", "beta", "gamma", "delta")}
        trace = {"collection": "tools"}
        async def scores(ctx, query, texts, scope, trace, *, groups=None):
            return {key: 0.45 if "alpha\n" in text else 0.15 for key, text in texts.items()}
        with patch.object(_recall, "dense_scores", scores):
            await _recall.ranked(self.ctx, "find a resource", docs, "tools", trace)
        self.assertEqual(trace["selected"], ["alpha", "beta", "delta"])
        self.assertEqual(trace["ranking"][0]["matched_label"], "alpha\nfind")
        self.assertCountEqual([row["candidate"] for row in trace["ranking"]], docs.keys())


class TodoToolSuggestionTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        self.ctx = SimpleNamespace(api=self, cfg=dict(todos=dict(embedding_model="local", embedding_url="http://127.0.0.1:11434/api/embed"),
                                                    llm=dict(context_length=16384)))
        self.ctx.cfg["todos"]["recall_selector"] = load(MODULES / "agent_common/config/data/pc-model.yaml")["todos"]["recall_selector"]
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

    async def test_complete_query_in_both_formats_and_no_inheritance(self):
        self.catalog["epsilon"] = dict(name="epsilon", desc="Observe epsilon", params=[])
        for url, structured in product(("http://localhost:11434/v1", ""), (False, True)):
            self.ctx.cfg["llm"].update(base_url=url, schema_first=structured)
            parent = dict(batch=[{}, dict(input="Read", tools=[])], returns=[{}])
            frame = _frames.create(dict(input="Read", tools=[], authored=[dict(start=0, length=4, field="goal")]), 1, "/1")
            frame.update(state="preparing", received=[dict(slot=0, number=2, invocation="1/0", ref="From sibling")])
            frame["available"]["delta"] = 1
            turn = dict(practice_id=5, input_kind="child")
            rec = dict(meta={}, sources={"search/5": "existing"}, stack=[parent, frame])
            self.session["sources"] = rec["sources"]
            with patch.object(_context, "archive", side_effect=lambda ctx, text: text), \
                    patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref), \
                    patch.object(_recall.labels, "read", return_value={"tools": {}}), \
                    patch.object(_recall, "dense_scores", AsyncMock(return_value=dict(alpha=.9, beta=.8, gamma=.7,
                                                                                       epsilon=.6))) as scores:
                request = await _execute.prepare(self.ctx, rec, turn, frame, self.session)
            full = rec["sources"]["input/5"]
            self.assertIn("From sibling", full)
            self.assertEqual(scores.await_args.args[1], "Read\nFrom sibling")
            self.assertNotIn("assignment_length", scores.await_args.args[4])
            self.assertFalse({"todo", "means", "exec", "delta"} & scores.await_args.args[2].keys())
            self.assertTrue({"archive", "session_recall", "done"} <= scores.await_args.args[2].keys())
            self.assertNotIn("memory", scores.await_args.args[2])
            self.assertIn("memory", self.session["controls"])
            self.assertEqual(turn["operation_names"][:3], ["todo", "means", "exec"])
            self.assertEqual(rec["sources"]["search/5"], "existing")
            self.assertEqual(json.loads(rec["sources"]["search/6"])["query"], "Read\nFrom sibling")
            self.assertEqual(turn["retrieval"]["offered"], ["alpha", "beta", "gamma"])
            self.assertEqual(turn["tool_lookup"]["shortlist"], ["alpha", "beta", "gamma", "epsilon"])
            rerank = turn["tool_lookup"]["rerank"]
            self.assertIn("Observe epsilon", rerank["request"]["messages"][0]["content"])
            self.assertEqual(rerank["selected"], [1, 2, 3])
            self.assertEqual(frame["available"], {"delta": 1})
            self.assertEqual(len(turn["operation_names"]), len(set(turn["operation_names"])))
            choices = {t["function"]["name"]:t["function"] for t in _schema.request_tools(request)}
            fields = choices["todo"]["parameters"]["properties"]
            self.assertEqual(set(fields), {"input","receive"})
            self.assertEqual(fields["receive"]["description"], _contract.section("descriptions")["receive"])
            body = request["messages"][1]["content"]
            self.assertEqual(body.count("From sibling"), 1)
            self.assertLess(body.index("[Parent assignment]"), body.index("From sibling"))
            if url:
                self.assertTrue(body.startswith("[Parent assignment]\nRead"))
                self.assertIn(_contract.section("system")["guidance"]["no_calls"], request["messages"][0]["content"])
                self.assertNotIn("Attached calls", request["messages"][0]["content"])
                self.assertIn(_contract.section("system")["rules"]["batch"], _recall.manual(_recall.controls()[3]))
            self.assertEqual(sum(part["length"] for part in turn["input_map"]["parts"]), len(body))
            self.assertEqual("response_format" in request, structured)
            self.assertEqual("tools" in request, not structured)
            expected = {name: [dict(kind="direct")] for name in ("todo", "means", "exec")}
            expected["delta"] = [dict(kind="frame", number=1)]
            for position, name in enumerate(("alpha", "beta", "gamma"), 1):
                expected[name] = [dict(kind="selected", search=6, candidate=position)]
            self.assertEqual(turn["tool_sources"], expected)
            self.assertCountEqual([r["function"]["name"] for r in _schema.request_tools(request)], expected.keys())
            self.assertIn("Observe alpha", choices["alpha"]["description"])

    async def test_only_explicit_lookup_shortcuts_exact_name(self):
        turn = dict(practice_id=3)
        with patch.object(_recall.labels, "read", return_value={"tools": {}}), \
                patch.object(_recall, "dense_scores", AsyncMock(return_value=self.scores)) as scores:
            self.catalog["alpha"]["managed_by"] = "delta"
            choices, trace = await _recall.suggest_tools(self.ctx, self.catalog, "alpha", turn)
            self.assertEqual(trace["selected"], ["alpha", "beta", "gamma"])
            self.assertEqual([c["name"] for c in choices], trace["selected"])
            choices = await _recall.candidates(self.ctx, list(self.catalog.values()), "alpha", {})
            self.assertEqual([c["name"] for c in choices], ["alpha", "delta"])
            scores.assert_awaited_once()

    def test_display_moves_only_the_assignment_and_keeps_archived_offsets(self):
        task = "Send the line."
        context = ["\n\nFrom sibling", "\n\nTool result", "\n\nEarlier task", "\n\nReturned text"]
        original = task + "".join(context)
        kinds = ["input", "received", "result", "assignment", "done"]
        parts = [dict(kind=k, length=len(text)) for k, text in zip(kinds, [task, *context])]
        focus = dict(first=6, origin="Parent assignment", text=original, parts=parts, input_kind="resume")
        standing = _contract.text("user", "standing", origin="Parent assignment")
        body, mapped = _context.input_text(focus)
        self.assertEqual(body, "".join(context) + "\n\n[" + standing + "]\n" + task)
        self.assertEqual(focus["text"], original)
        self.assertEqual([p["kind"] for p in focus["parts"]], kinds)
        self.assertEqual([p["kind"] for p in mapped], kinds[1:] + ["return_guide", "input"])
        self.assertEqual(sum(p["length"] for p in mapped), len(body))
        self.assertEqual(_context.input_text(focus), (body, mapped))
        pointer = dict(kind="pointer", length=5, start=0, original=parts[0])
        shortened = dict(focus, text="saved" + "".join(context), parts=[pointer, *parts[1:]])
        body, mapped = _context.input_text(shortened)
        self.assertTrue(body.endswith("[" + standing + "]\nsaved"))
        self.assertEqual(mapped[-1], pointer)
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
            standing = _contract.text("user", "standing", origin=origin)
            standing_rendered = f"[{standing}] {task} [end]"
            for focus, expected in ((fresh, rendered), (returned, standing_rendered),
                                    (dict(returned, input_kind="child"), rendered)):
                body, mapped = _context.input_text(focus)
                self.assertEqual(body.count(expected), 1)
                self.assertEqual(len(body), sum(p["length"] for p in mapped))
                spans = [(offset, raw) for p, offset, raw in _content.sections(body, mapped)
                         if p["kind"] == "input"]
                self.assertEqual(spans, [(body.index(task), task)])
            native_returned, _ = _messages.compose(returned, "system")
            self.assertTrue(native_returned[1]["content"].startswith(standing_rendered))
            self.assertFalse(native_returned[1]["content"].startswith("[User input]"))
            unmapped = dict(kind="input", length=len(rendered))
            self.assertEqual(list(_content.sections(rendered, [unmapped])), [])
            data = {"input": {"messages.1.user": rendered}}
            self.assertEqual(_content.digests({"status": "done"}, data, 1000)["input"], "")
        with patch.dict(_contract.section("user"), field="[$key] $value [end]"):
            fields = assignment(task)
            row, = _format.handoffs([dict(input=fields)])
            part = dict(kind="assignment", authored=row["authored"])
            self.assertEqual(_content.assignment_text(part, row["input"]), "\n".join(fields.values()))
            self.assertEqual(_content.assignment_text(dict(kind="assignment"), row["input"]), "")

    async def test_scores_follow_definitions_and_retain_source_and_rank(self):
        tools = [dict(name="first", desc="Description one."), dict(name="second", desc="Description two.")]
        trace = dict(collection="tools")
        documents = {t["name"]: _recall.tool_document(self.ctx, t, {}) for t in tools}
        with patch.object(_recall, "dense_scores", AsyncMock(return_value=dict(first=.8123, second=-.25))):
            await _recall.ranked(self.ctx, "query", documents, "tools", trace)
        rows = trace["ranking"]
        self.assertEqual([(r["candidate"], r["rank"], r["cosine"], r["description"]) for r in rows],
                         [("first", 1, .8123, "Description one."), ("second", 2, -.25, "Description two.")])
        guide = render_guide(dict(tool_lookup={"state": "matched"}), tools, dict(ranking=rows))
        self.assertNotIn("0.8123", guide)
        result = _recall.tool_matches(self.ctx, "query", tools, dict(method="Cosine similarity", matches=rows))
        self.assertLess(result.index("Description one."), result.index("Description two."))
        self.assertIn("Rank 1", result)
        self.assertIn("Rank 2", result)
        self.assertNotIn("0.8123", result)
        self.assertNotIn("-0.2500", result)

    async def test_embedding_failure_does_not_choose_an_operation(self):
        turn = dict(practice_id=3)
        with patch.object(_recall.labels, "read", return_value={"tools": {}}), \
                patch.object(_recall, "dense_scores", side_effect=_graph.Gap("offline")):
            choices, trace = await _recall.suggest_tools(self.ctx, self.catalog, "alpha", turn)
        self.assertEqual(choices, [])
        self.assertEqual(turn["tool_lookup"]["error"], "offline")
        self.assertIn("unavailable", render_guide(turn, choices, trace))

    def test_large_receipt_is_archived_without_becoming_intent(self):
        frame = _frames.create(dict(input="Task", tools=[]))
        body = "x" * 22000 + "tail"
        prior = dict(name="exec", invocation="1/0/0", number=1, result=1, received_at=2,
                     ok=True, ref=dict(bytes=len(body), value=body))
        frame["history"] = [dict(owner=1, returns=[dict(number=2, invocation="1/0",
                                    ref=dict(value="reply"), evidence=[prior])])]
        with patch.object(_context, "resolve", side_effect=lambda ctx, item: item["value"]):
            text, parts = _frames.assemble(self.ctx, frame)
        self.assertEqual(_recall.content.tool_input(text, parts, []), "Task\nexec\nreply")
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
                    original = dict(kind="input", length=len(header + raw), authored=ranges)
                    self.assertEqual(_recall.content.tool_input(header + raw, [original], ()), expected)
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
        item, = _format.handoffs([dict(input=original)], shared=True)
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
