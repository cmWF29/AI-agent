"""Check the wire contract without executing model output."""
import json
from ai_new.modules.agent_test.private._prompt_fixture import bind_case, SessionRecord, guide as render_guide
from ai_new.modules.agent.todos.private import _contract
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from ai_new.modules.agent.todos.private import _context, _execute, _format, _frames, _graph, _recall
from ai_new.modules.agent.todos.private import _schema


class TodoFormatTest(unittest.TestCase):
    def setUp(self):
        bind_case(self)
        tools = [spec for spec in _recall.controls() if spec["name"] != "todo"]

        from _prompt_fixture import MODULES, load
        definition = load(MODULES / "agent/todos/data/builtins.yaml")["context"]
        tools.append(dict(name="context", **definition))
        entries = [s["function"] for s in _schema.signatures(tools)
                   if s["function"]["name"] in {t["name"] for t in tools}]
        self.response = _format.response_format(entries)

    def decode(self, text, turn=None):
        batch = _format.decode(text, self.response, turn if turn is not None else {})
        _frames.validate(batch)
        return batch

    def submit(self, rec, number, content):
        frame = rec["stack"][-1]
        if frame["state"] == "slots":
            _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=number)
        turn = rec["in_flight"] = dict(practice_id=number)
        result = dict(content=json.dumps(content), finish="stop")
        _execute.interpret(None, rec, turn, result, self.response)
        return turn

    def test_response_shape_leaves_the_operation_to_the_model(self):
        guide = _contract.section("system")["rules"]["json"]
        example, _ = json.JSONDecoder().raw_decode(guide[guide.index("{"):])
        call = example["here"][0]
        self.assertEqual(call, dict(name="<operation>", arguments={}))
        for name, args in (("session_recall", {}), ("session_recall", {"turns": [1, 3]}),
                           ("session_recall", {"query": "topic"}), ("memory", {"query": "topic"})):
            call.update(name=name, arguments=args)
            self.assertEqual(self.decode(json.dumps(example)), [example])
            delegated = dict(todos=[dict(input="Read", tools=[call])])
            self.assertEqual(self.decode(json.dumps(delegated)), delegated["todos"])
        for args in ({"turns": []}, {"turns": [0]}, {"turns": [1], "start": 1}):
            call.update(name="session_recall", arguments=args)
            with self.assertRaises(ValueError):
                self.decode(json.dumps(example))

    def test_here_is_explicit_exclusive_and_shared_by_providers(self):
        call = dict(name="session_recall", arguments={})
        here = dict(here=[call])
        self.assertEqual(_format.decode(json.dumps(dict(decision=here)), self.response, {}, wrapped="todo"), [here])
        for data in (dict(here=[]), dict(here=[call, call]), dict(here=[dict(name="done", arguments=dict(input="x"))]),
                     dict(here=[call], todos=[]), dict(here=[call], done=dict(input="x")), dict(todos=[dict(tools=[call])])):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.decode(json.dumps(data))
        native = dict(function=dict(name="todo", arguments=dict(here=True, tools=[call])))
        self.assertEqual(_execute.parse_calls(None, dict(tool_calls=[native])), [here])
        with self.assertRaises(ValueError):
            _frames.validate(_execute.parse_calls(None, dict(tool_calls=[native, native])))
        stream = _frames.BatchStream()
        self.assertTrue(stream(json.dumps(dict(here=[call, call]))))

    def test_history_scope_is_a_tool_parameter_only_when_indexed(self):
        specs = {t["name"]: t for t in _recall.controls() if t["name"] in ("session_recall", "done")}
        _execute.with_index(specs)
        schema = _format.response_format([s["function"] for s in _schema.signatures(list(specs.values()))])
        call = dict(name="session_recall", arguments={"indexed": "user"})
        batch = dict(todos=[dict(tools=[call], input="Read the selected messages")])
        self.assertEqual(_format.decode(json.dumps(batch), schema, {}), batch["todos"])
        wrapped = dict(decision=dict(batch, following=None))
        self.assertEqual(_format.decode(json.dumps(wrapped), schema, {}, wrapped=True), batch["todos"])
        with self.assertRaises(ValueError):
            self.decode(json.dumps(batch))

    def test_citing_a_result_does_not_select_verbatim_delivery(self):
        args = dict(input="Source: turn 2")
        batch = [dict(tools=[dict(name="done", arguments=args)])]
        self.assertEqual(_frames.validate(batch), {"input": "Source: turn 2"})
        args["source"] = "2/0/0"
        with self.assertRaises(_graph.Gap):
            _frames.validate(batch)
        args["append_full_output"] = args.pop("source")
        self.assertEqual(_frames.validate(batch)["append_full_output"], "2/0/0")

    def test_root_done_delivers_once_after_validation(self):
        frame = _frames.create(dict(input="original request", tools=[]))
        rec = dict(stack=[frame], meta=dict(successful=[], before_done=["shell"]), messages=[])
        rejected = self.submit(rec, 1, dict(done=dict(input="too early")))
        self.assertEqual(rejected["operation"], "todo.rejected")
        self.assertEqual(rec["messages"], [])
        rec["meta"]["successful"].append("shell")
        with patch.object(_execute, "call", return_value=dict(ts=0)):
            final = self.submit(rec, 2, dict(done=dict(input="verified output")))
        self.assertEqual(final["operation"], "todo.done")
        self.assertEqual(rec["stack"], [])
        self.assertEqual([m["content"] for m in rec["messages"]], ["verified output"])

    def test_batch_runs_once_and_children_return_without_confirmation(self):
        parent = _frames.create(dict(input="parent", tools=[]))
        rec = dict(stack=[parent], meta=dict(successful=[]), messages=[])
        batch = [dict(input="first", tools=[]), dict(input="second", tools=[], receive=[1])]
        assigned = self.submit(rec, 1, dict(todos=[batch[0]], following=batch[1:]))
        self.assertEqual(assigned["status"], "waiting")
        self.assertEqual(parent["state"], "children")
        self.assertEqual(rec["meta"]["successful"], ["todo"])
        with patch.object(_context, "archive", side_effect=lambda ctx, text: text), patch.object(
                _execute, "call", return_value=dict(ts=0)):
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

    def test_retry_references_rejected_output_without_copying_it(self):
        frame = _frames.create(dict(input="task", tools=[]))
        rec = dict(stack=[frame], meta=dict(successful=[]))
        rejected = dict(todos=[dict(input="earlier", tools=[])], following=[dict(input="revised", receive=[2], tools=[])])
        turn = self.submit(rec, 9, rejected)
        text, _ = _frames.assemble(None, frame)
        self.assertIn("references itself", turn["error"])
        self.assertNotIn("must be an array", text)
        self.assertIn("archive, number 9, view output", text)
        self.assertNotIn("revised", text)
        self.assertEqual(json.loads(turn["messages"][0]["content"]), rejected)
        self.submit(rec, 10, dict(todos=[dict(input="fixed", tools=[])]))
        self.assertNotIn("diagnostic", frame)
        self.assertEqual(frame["batch"][0]["input"], "fixed")

    def test_return_and_siblings(self):
        result = dict(input="value", deliver=True)
        self.assertEqual(_frames.validate(self.decode(json.dumps(dict(done=result)))), result)
        expected = [dict(input="one", tools=[]), dict(input="two", tools=[
            dict(name="archive", arguments=dict(number=3, limit=4))])]
        self.assertEqual(self.decode(json.dumps(dict(todos=[expected[0]], following=expected[1:]))), expected)

    def test_schema_and_frame_check_different_receive_constraints(self):
        validate = _format.fastjsonschema.compile(self.response["json_schema"]["schema"], use_default=False)
        work = dict(input="Check this fact", tools=[])
        for invalid in (dict(todos=[]), dict(todos=[dict(work, receive=[1])]),
                        dict(todos=[work], done=dict(input="premature"))):
            with self.assertRaises(_format.fastjsonschema.JsonSchemaException):
                validate(invalid)
        later = dict(work, receive=[2])
        decision = dict(todos=[work], following=[later])
        validate(decision)
        with self.assertRaisesRegex(_graph.Gap, "references itself"):
            self.decode(json.dumps(decision))
        decision["todos"] = [work] * 256
        decision["following"].append(work)
        self.assertEqual(self.decode(json.dumps(decision)), [work] * 256 + [later, work])

    def test_repeat_rejects_whole_batch_and_returns_note_to_same_frame(self):
        frame = _frames.create(dict(input="Read the record", tools=[]))
        rec = dict(stack=[frame], meta=dict(successful=[]), messages=[])
        first = dict(name="archive", arguments=dict(number=5, limit=20))
        second = dict(name="archive", arguments=dict(limit=20, number=5))
        work = dict(input="Read", tools=[first])
        for decision in (dict(todos=[dict(input="Read", tools=[first, second])]),
                         dict(todos=[work], following=[dict(input="Inspect", tools=[second])])):
            turn = self.submit(rec, 1, decision)
            self.assertEqual(turn["operation"], "todo.rejected")
            self.assertNotIn("batch", frame)
            self.assertEqual(frame["state"], "preparing")
            self.assertIn(_contract.text("diagnostics", "repeat"), frame["diagnostic"]["text"])
        self.submit(rec, 2, dict(todos=[work]))
        self.assertEqual(frame["batch"], [work])

    def test_stream_compares_complete_operations_only(self):
        text = 'A quoted example "}]\\" and repeated text ' * 6
        first = dict(name="shell", arguments=dict(argv=["echo", text], extra={"n": 1}))
        second = dict(name="shell", arguments=dict(extra={"n": 1}, argv=["echo", text]))
        other = dict(name="shell", arguments=dict(argv=[text, "echo"], extra={"n": 1}))
        prefix = dict(todos=[dict(input=text, tools=[first, other])])
        self.assertIsNone(_frames.BatchStream()(json.dumps(prefix)))
        self.assertIsNone(_frames.BatchStream()(json.dumps(dict(done=dict(input=json.dumps(prefix) * 3)))))
        raw = json.dumps(dict(prefix, following=[dict(input=text, tools=[second])]))
        self.assertIsNone(_frames.BatchStream()(raw))
        _frames.validate(json.loads(raw)["todos"] + json.loads(raw)["following"])
        raw = json.dumps(dict(todos=[dict(input=text, tools=[other, first, second])]))
        end = raw.rindex(json.dumps(second)) + len(json.dumps(second))
        watch = _frames.BatchStream()
        for char in raw[:end-1]:
            self.assertIsNone(watch(char))
        self.assertIn("Operation 3 repeats Operation 2", watch(raw[end-1:]))
        self.assertIn(_contract.text("diagnostics", "repeat"), _frames.BatchStream()(raw))
        self.assertIsNone(_frames.BatchStream()(json.dumps(prefix)))

    def test_ollama_keeps_fields_named_description(self):
        from ai_new.modules.agent_common.llm.private import _client
        field = dict(type="string", description="Tell the model about this value.", minLength=1)
        schema = dict(anyOf=[dict(type="object", properties=dict(description=field))])
        grammar = _client.ollama_grammar(schema)
        self.assertEqual(grammar["anyOf"][0]["properties"]["description"], dict(type="string", minLength=1))
        self.assertIn("description", field)

    def test_receive_in_both_protocols_rejects_invalid_edges_before_dispatch(self):
        for refs in ([0], [-1], [2], [3], [True], ["1"], 1, None):
            batch = [dict(input="first", tools=[]), dict(input="second", receive=refs, tools=[])]
            with self.subTest(receive=refs), self.assertRaises(_graph.Gap):
                self.decode(json.dumps(dict(todos=[batch[0]], following=batch[1:])))
            with self.assertRaises(_graph.Gap):
                _frames.validate(batch)
        with self.assertRaises(_graph.Gap):
            _frames.validate([dict(receive=[], tools=[dict(name="done", arguments=dict(input="result"))])])

    def test_serial_copy_and_parent_return_survive_nested_work_and_reload(self):
        batch = self.decode(json.dumps(dict(todos=[dict(input="first task", tools=[])], following=[
            dict(input="second task", receive=[1], tools=[]),
            dict(input="independent", tools=[]),
            dict(input="compare", receive=[2, 1], tools=[])])))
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
            self.assertEqual(read(second), "second task\n\n[Received from Todo 1 · done.input · practice 11]\nout-A")
            second.update(owner=12, state="children", batch=[dict(input="nested", tools=[])], returns=[])
            nested = _frames.child(second)
            self.assertEqual(read(nested), "nested")
            _frames.collect(None, second, nested["destination"], 13, dict(text="inner-only"))
            _frames.complete(second)
            self.assertIn("inner-only", read(second))
            self.assertEqual(read(second).count("out-A"), 1)
            _frames.collect(None, parent, second["destination"], 14, dict(text="out-B"))
            third = _frames.child(parent)
            self.assertEqual(read(third), "independent")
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
        text = 'Read "x" } ] with spaces.'
        raw = json.dumps(dict(todos=[dict(input=text, tools=[])]))
        for sample in (raw.replace("[]}", "[}"), "Model output\n```json\n" + raw + "\n```"):
            turn = {}
            self.assertEqual(self.decode(sample, turn), [dict(input=text, tools=[])])
            self.assertTrue(turn["format_changes"])
        for sample in (raw[:-1], raw + raw, raw + "\n```json\n" + raw + "\n```"):
            with self.assertRaises(_graph.Gap):
                self.decode(sample)

    def test_strict_provider_cannot_dispatch_two_direct_memory_calls(self):
        frame = _frames.create(dict(input="read", tools=[]))
        rec = dict(stack=[frame], meta=dict(successful=[]), messages=[])
        _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=1)
        turn = rec["in_flight"] = dict(practice_id=1, strict_tool=True)
        calls = [dict(function=dict(name="memory", arguments=json.dumps(dict(query=str(n))))) for n in (1, 2)]
        _execute.interpret(None, rec, turn, dict(finish="tool_calls", tool_calls=calls), self.response)
        self.assertEqual(turn["status"], "rejected")
        self.assertEqual(frame["state"], "preparing")
        self.assertNotIn("batch", frame)
        self.assertEqual(rec["meta"]["successful"], [])
        self.assertEqual(rec["messages"], [])
        _frames.transition(frame, "request", practice=2)
        turn = rec["in_flight"] = dict(practice_id=2, strict_tool=True)
        decision = dict(todos=[dict(input="read", tools=[])], following=None)
        call = dict(function=dict(name="todo", arguments=json.dumps(dict(decision=decision))))
        _execute.interpret(None, rec, turn, dict(finish="tool_calls", tool_calls=[call]), self.response)
        self.assertEqual(frame["batch"], [dict(input="read", tools=[])])
        self.assertNotIn("diagnostic", frame)

    def test_strict_optional_fields_and_native_done(self):
        payload = dict(decision=dict(todos=[dict(input="Read", tools=[
            dict(name="archive", arguments=dict(number=7, keyword=None, limit=8))])], following=None))
        batch = _format.decode(json.dumps(payload), self.response, {}, wrapped="todo")
        self.assertNotIn("receive", batch[0])
        self.assertEqual(batch[0]["tools"][0]["arguments"], dict(number=7, limit=8))
        result = _format.decode('{"input":"ready","deliver":null}', self.response, {}, wrapped="done")
        self.assertEqual(result[0]["tools"][0], dict(name="done", arguments=dict(input="ready")))
        with self.assertRaises(_graph.Gap):
            _format.decode('{"input":null}', self.response, {}, wrapped="done")

    def test_operation_names_are_exact_and_nested_done_is_recoverable(self):
        for name in ("MeAns", "me-ans", "done"):
            with self.subTest(name=name), self.assertRaises(_graph.Gap):
                self.decode(json.dumps(dict(todos=[dict(input="work", tools=[dict(name=name, arguments={})])])))

    def test_identical_rejection_stops_the_retry_loop(self):
        frame = _frames.create(dict(input="Read", tools=[]))
        rec = dict(stack=[frame], meta=dict(successful=[]), messages=[], practices=[])
        invalid = dict(todos=[dict(input="Read", tools=[dict(name="done", arguments={})])])
        rec["practices"].append(self.submit(rec, 1, invalid))
        with self.assertRaisesRegex(_graph.Gap, "same invalid decision"):
            self.submit(rec, 2, invalid)
        self.assertNotIn("batch", frame)

    def test_rejection_identity_ignores_provider_call_id(self):
        def output(call_id, args):
            call = dict(id=call_id, function=dict(name="todo", arguments=args))
            return dict(messages=[dict(finish="tool_calls", content=None, tool_calls=[call])])
        first = _execute.decision_payload(output("A", "bad"))
        self.assertEqual(first, _execute.decision_payload(output("B", "bad")))
        self.assertNotEqual(first, _execute.decision_payload(output("B", "corrected")))

    def test_format_preserves_argument_text(self):
        text = ' A_"B"\\d+  '
        turn = {}
        call = dict(Name="means", Arguments=json.dumps(dict(Query=text, Collection="tools")))
        self.assertEqual(self.decode(json.dumps(dict(todos=[dict(input="task", tools=[call])])), turn),
                         [dict(input="task", tools=[dict(name="means", arguments=dict(query=text, collection="tools"))])])
        self.assertTrue(turn["format_changes"])

    def test_numbered_result_search_is_not_a_ticket_query(self):
        args = dict(number=21, result=4, keyword="Section 10", offset=500)
        todo = dict(input="Find the boundary", tools=[dict(name="archive", arguments=args)])
        self.assertEqual(self.decode(json.dumps(dict(todos=[todo]))), [todo])
        args.pop("number")
        args["query"] = "section"
        with self.assertRaises(_graph.Gap):
            self.decode(json.dumps(dict(todos=[todo])))

    def test_archive_and_recall_have_separate_signatures(self):
        calls = [dict(name="memory", arguments=dict(query="the earlier assignment", view="input")),
                 dict(name="archive", arguments=dict(number=3, view="output", part="assistant.0", offset=9)),
                 dict(name="archive", arguments=dict(number=3, view="input", result=1, keyword="example"))]
        todo = dict(input="Compare the original passages.", tools=calls)
        self.assertEqual(self.decode(json.dumps(dict(todos=[todo]))), [todo])
        for name, args in [("memory", dict(number=3)), ("archive", dict(query="example")),
                           ("archive", dict(number=3, part="tools", view="input", result=2)),
                           ("archive", dict(number=3, view="output", result=1))]:
            with self.subTest(name=name, args=args), self.assertRaises(_graph.Gap):
                todo = dict(input="Read", tools=[dict(name=name, arguments=args)])
                self.decode(json.dumps(dict(todos=[todo])))

    def test_native_and_structured_reject_the_same_mixed_archive_forms(self):
        controls = {spec["name"]: spec for spec in _recall.controls()}
        spec = _execute.todo_spec(None, controls["todo"], [controls["archive"], controls["done"]])
        native = _schema.signatures([spec])
        args = dict(number=1, result=2, view="input", part="messages.1.user")
        batch = [dict(input="Read", tools=[dict(name="archive", arguments=args)])]
        with self.assertRaises(_graph.Gap):
            _format.validate_native(batch, native)
        with self.assertRaises(_graph.Gap):
            self.decode(json.dumps(dict(todos=batch)))
        del args["result"]
        _format.validate_native(batch, native)
        self.assertEqual(self.decode(json.dumps(dict(todos=batch))), batch)

    def test_new_fields_cannot_disappear_from_forms(self):
        spec = dict(name="example", params=[dict(name="a"), dict(name="new_field")],
                    forms=[dict(required=["a"])])
        with self.assertRaisesRegex(ValueError, "new_field"):
            _schema.signatures([spec])
        spec["forms"][0]["optional"] = ["new_field"]
        self.assertIn("[new_field]", _recall.manual(spec))
        self.assertIn("new_field", _schema.arguments(spec)["anyOf"][0]["properties"])

    def test_reject_conflicts_without_guessing(self):
        for text in ('{"done":{"input":"a","input":"b"}}', '{"done":{"input":"a","Input":"b"}}',
                     '{"done":{"input":"ok"},"todos":[{"input":"x","tools":[]}]}', '{"todos":[{"tools":[]}]}',
                     '{"todos":[{"input":"a","tools":[]}],"following":[{"input":"b","tools":"not JSON"}]}',
                     '{"todos":[{"input":"a","tools":[],"receive":[1]}]}',
                     '{"done":{"input":"ok","deliver":"true"}}', '{"done":{"input":"unfinished"'):
            with self.subTest(text=text), self.assertRaises(_graph.Gap):
                self.decode(text)

    def test_reject_wrong_fields_before_dispatch(self):
        for name, args in [("memory", dict(number=2, query="x")), ("memory", dict(query="x", collection="tools")),
                           ("memory", dict(number=1, before=2)), ("context", dict(action="read")),
                           ("context", dict(action="list", source="input/1")), ("unavailable", {}),
                           ("todo", {}), ("means", dict(query="x", collection="*"))]:
            with self.subTest(name=name, args=args), self.assertRaises(_graph.Gap):
                work = dict(input="task", tools=[dict(name=name, arguments=args)])
                self.decode(json.dumps(dict(todos=[dict(input="earlier", tools=[])], following=[work])))

    def test_length_never_runs_partial_batch(self):
        frame = _frames.create(dict(input="task", tools=[]))
        _frames.transition(frame, "assembled")
        _frames.transition(frame, "request", practice=4)
        turn = dict(practice_id=4)
        rec = dict(stack=[frame], in_flight=turn)
        _execute.interpret(None, rec, turn, dict(content='{"done":{"input":"premature"}}', finish="length"), self.response)
        self.assertEqual(frame["state"], "preparing")
        self.assertEqual(turn["status"], "rejected")
        self.assertNotIn("delivery", turn)
        self.assertNotIn("batch", frame)
        self.assertIn("output limit", frame["diagnostic"]["text"])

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
        ready = tickets.unfreezep(dict(sessions=[rec]))["sessions"][0]
        _execute.resume_truncated(ready)
        self.assertEqual(frame["state"], "preparing")
        self.assertEqual(frame["input"], "original")
        self.assertEqual(ready["practices"], [turn])
        self.assertNotIn("recovery", ready["meta"])
        self.assertNotIn("resume_request", ready["meta"])

    def test_resume_failed_preparation_keeps_receipts_and_assignment(self):
        frame = _frames.create(dict(input="Keep my goal", tools=[dict(name="shell", arguments={})]))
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
                 ('{"input":"First","tools":[]}', '{"input":"' + 'x' * 12000)]
        _execute.interpret(None, rec, turn, dict(tool_calls=calls, finish="length", usage=dict(completion_tokens=1067)))
        self.assertEqual(frame["state"], "preparing")
        self.assertEqual(turn["status"], "rejected")
        self.assertEqual(turn["messages"][0]["tool_calls"], calls)
        self.assertEqual(frame["diagnostic"]["output_tokens"], 1067)
        self.assertNotIn("batch", frame)
        text, _ = _frames.assemble(None, frame)
        self.assertIn("output limit", text)
        self.assertNotIn("First", text)
        self.assertNotIn("xxxx", text)
        self.assertIn("number 5, view output", text)
        _frames.transition(frame, "request", practice=6)
        next_turn = rec["in_flight"] = dict(practice_id=6)
        _execute.interpret(None, rec, next_turn, dict(tool_calls=calls[:1], finish="tool_calls"))
        self.assertEqual(frame["state"], "children")
        self.assertNotIn("diagnostic", frame)


class TodoReceiptTest(unittest.TestCase):
    def setUp(self):
        bind_case(self)
        self.ctx = SimpleNamespace(api=self)

    def call(self, name, payload, caller=None):
        self.assertEqual(name, "codec.json_encode")
        return {"text": json.dumps(payload["value"])}

    def test_failed_operation_keeps_diagnostics_and_partial_output_once(self):
        spec = dict(name="shell", params=[dict(name="argv", type="list", required=True)])
        item = dict(name="shell", arguments=dict(argv=["example"]))
        data = dict(ok=False, error="unknown flag", err="unknown flag\n", code=1, out="partial")
        receipt = _recall.observation(self.ctx, item, data, False)
        self.assertEqual(receipt.count("unknown flag"), 1)
        self.assertEqual(json.loads(receipt), {k: v for k, v in data.items() if k != "error"})
        self.assertNotIn("Usage:", _recall.failure_details(self.ctx, item, spec, data))
        details = _recall.failure_details(self.ctx, item, spec, "missing executable")
        for token in ("Usage: shell(argv)", "manual"):
            self.assertIn(token, details)
        failed = _recall.observation(self.ctx, item, "missing executable", False)
        self.assertEqual(json.loads(failed), dict(ok=False, error="missing executable"))
        self.assertNotIn("manual", _recall.content.receipt_text("shell", failed))
        self.assertEqual(_recall.observation(self.ctx, item, "error", True), "error")

    def test_guidance_distinguishes_search_paging_and_incomplete_evidence(self):
        from _prompt_fixture import MODULES, load
        specs = {item["name"]: item for item in _recall.controls()}
        for file in MODULES.glob("agent*/*/data/builtins.yaml"):
            specs.update(load(file))

        def guide(name, value):
            return _recall.result_guidance(specs[name], name, value)

        page = guide("archive", dict(next_match_offset=7, next_offset=30))
        self.assertIn("next_match_offset", page)
        self.assertIn("omit keyword", page)
        self.assertIn("before archiving", guide("shell", dict(truncated=True)))
        self.assertNotIn("before archiving", guide("shell", dict(dropped_chars=dict(out=0, err=0))))
        self.assertIn("before archiving", guide("shell", dict(dropped_chars=dict(out=0, err=1))))
        self.assertIn("next_offset", guide("ticket_read_doc", dict(result=dict(has_more=True))))
        self.assertNotIn("next_offset", guide("ticket_read_doc", dict(result=dict(has_more=False, next_offset=0))))
        self.assertIn("No file", guide("ticket_read_doc", dict(result=dict(exists=False))))

    def test_discovery_and_receipts_follow_one_definition(self):
        spec = dict(name="probe", desc="Inspect a sample", params=[
            dict(name="target", type="string", required=True, desc="Sample identifier")],
            returns=dict(summary="Observed sample count"))
        hit = dict(candidate="probe", rank=1)
        trace = dict(ranking=[hit], matches=[hit])
        flags, fields = _recall.tool_facts(dict(tool_lookup=dict(state="selected")), [spec], ["probe"], trace, True)
        self.assertTrue(flags["suggestions"])
        found = _recall.tool_matches(self.ctx, "probe", [spec], trace)
        for text in (fields["suggestions"], found, _recall.manual(spec)):
            self.assertIn("Sample identifier", text)
            self.assertIn("probe(target)", text)
        _, idle = _recall.tool_facts(dict(tool_lookup=dict(state="empty_catalog")), [spec], [], None, True)
        self.assertNotIn("Sample identifier", idle["signatures"])
        self.assertNotIn("Observed sample count", fields["suggestions"])
        self.assertEqual(_recall.result_guidance(spec, "probe", {}), "Observed sample count")
        self.assertEqual(_recall.result_guidance({}, "probe", dict(code=0, out="", err="")), "")


class TodoNoteTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        self.ctx = SimpleNamespace(api=self, cfg={"todos": {"embedding_model": "local"}})

    def call(self, name, payload, caller=None):
        if name == "codec.digest":
            return {"hex": "fixture"}
        if name == "clock.now":
            return {"ts": 1}
        if name == "codec.json_encode":
            return {"text": json.dumps(payload["value"])}
        if name == "react.schemas":
            return _pure.schemas(payload)
        self.fail(name)

    async def acall(self, name, payload, caller=None):
        self.assertEqual(name, "llm.input_size")
        return dict(ok=True, exact=False)

    async def test_nested_batch_has_no_extra_model_calls(self):
        self.ctx.cfg["llm"] = dict(base_url="http://localhost:11434/v1")
        self.ctx.runtime = SimpleNamespace(cancelled=lambda *_: False)
        rec = dict(id="test", ticket="test", meta=dict(request="root"), messages=[])
        session = dict(controls={t["name"]: t for t in _recall.controls()},
                       catalog={"checklist": dict(name="checklist", desc="Read", params=[])})
        responses = iter([
            dict(todos=[dict(input="first", tools=[])], following=[dict(input="second", tools=[], receive=[1])]),
            dict(todos=[dict(input="nested", tools=[])]),
            dict(done=dict(input="nested result")),
            dict(done=dict(input="first result")),
            dict(done=dict(input="second result")),
            dict(done=dict(input="final result")),
        ])
        requests = []

        async def simulate(name, payload, caller=None):
            if name == "llm.input_size":
                return dict(ok=True, exact=False)
            self.assertEqual(name, "llm.chat")
            requests.append(payload["messages"])
            return dict(content=json.dumps(next(responses)), finish="stop")

        rows = {"method": dict(path=["Method"], overview="Use this if helpful.")}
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
            patch.object(_recall, "dense_scores", AsyncMock(return_value={"method": 0.6})) as embed,
        ):
            final = (await _execute.run_serial(self.ctx, dict(path="test"), rec, {}))["rec"]
        self.assertNotIn("recovery", final["meta"])
        self.assertEqual([t["input_kind"] for t in final["practices"]],
                         ["user", "child", "child", "resume", "child", "resume"])
        self.assertEqual([c.args[1] for c in embed.await_args_list], [
            "root", "first", "nested", "first\nnested\nnested result",
            "second\nfirst result", "root\nfirst\nfirst result\nsecond\nsecond result"])
        self.assertEqual([i for i, pair in enumerate(requests) if "Optional Checklist Notes" in pair[0]["content"]],
                         list(range(6)))
        for index in (3, 5):
            self.assertIn("Returned results", requests[index][0]["content"])
            self.assertNotIn("fixed Checklist Note", requests[index][0]["content"])
        self.assertIn("nested result", requests[3][1]["content"])
        self.assertIn("first result", requests[4][1]["content"])
        self.assertIn("second result", requests[5][1]["content"])
        self.assertEqual([m["content"] for m in final["messages"]], ["final result"])

    async def prepare(self, frame, kind, local, *, catalog=None):
        self.ctx.cfg["llm"] = dict(base_url=local if isinstance(local, str) else "http://localhost:11434/v1" if local else "")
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
        self.assertEqual(mapping["system_order"], ["base", "rules", "tools", "notes", "scores", "state", "guidance"])
        ends = mapping["system_ends"]
        self.assertIn("Callable here", system["content"][ends[1]:ends[2]])
        self.assertTrue(system["content"][ends[4]:ends[5]].startswith("\n[Current practice "))
        self.assertIn("[Your turn]", system["content"][ends[5]:])
        self.assertEqual(sum(p["length"] for p in mapping["parts"]), len(task["content"]))
        self.assertTrue(system["content"].startswith("[System background · Hive]"))
        self.assertIn("Meaning arises from praxis.", system["content"])
        for marker in ("additionalProperties", "Example with", "[Response format]"):
            self.assertNotIn(marker, system["content"])
        if local and turn["with_results"]:
            self.assertIn(_contract.section("system")["rules"]["batch"], system["content"])
            self.assertNotIn("Return them with Done", system["content"])
        elif local:
            if turn.get("strict_tool"):
                self.assertIn("inside decision", system["content"])
            else:
                self.assertIn(_contract.section("system")["rules"]["json"], system["content"])
            self.assertIn(_contract.section("system")["rules"]["batch"], system["content"])
        return request, rec["sources"]["input/7"]

    async def test_root_request_has_source_without_copying_schemas_into_background(self):
        text = "Read the file.\nPreserve this input."
        for local in (True, False):
            request, raw = await self.prepare(_frames.create(dict(input=text, tools=[])), "user", local)
            self.assertEqual(raw, text)
            self.assertEqual(request["messages"][1], dict(role="user", content="[User input]\n" + text))
            if local:
                self.assertTrue(request["response_format"]["json_schema"]["strict"])
            else:
                self.assertEqual([s["function"]["name"] for s in request["tools"]], ["todo"])
                self.assertEqual(request["tool_choice"]["function"]["name"], "todo")

    async def test_providers_share_decision_schema_and_explain_strict_envelope(self):
        requests = []
        for url in ("http://localhost:11434/v1", "https://api.deepseek.com/anthropic"):
            request, _ = await self.prepare(_frames.create(dict(input="Read.", tools=[])), "user", url)
            requests.append(request)
        from ai_new.modules.agent_common.llm.private import _client
        strict = dict(requests[1]["response_format"]["json_schema"])
        description = strict.pop("description")
        self.assertEqual(requests[0]["response_format"], dict(type="json_schema", json_schema=strict))
        wire = _client.strict_todo(strict["schema"], description)
        self.assertEqual(wire["function"]["description"], _contract.section("system")["rules"]["strict"])
        self.assertIn(description, requests[1]["messages"][0]["content"])
        self.assertEqual(requests[0]["messages"][1], requests[1]["messages"][1])
        self.assertIn("inside decision", requests[1]["messages"][0]["content"])
        self.assertEqual(set(requests[0]), {"messages", "response_format"})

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
        self.assertIn("Callable here", before)
        self.assertEqual(first["response_format"], resumed["response_format"])
        self.assertNotIn("Receipt", first["messages"][1]["content"])
        self.assertIn("Receipt", resumed["messages"][1]["content"])
        self.assertTrue(resumed["messages"][1]["content"].endswith("[User input]\nRead."))

    async def test_repeated_output_does_not_displace_assignment(self):
        task = "Read the original task. " * 35
        frame = _frames.create(dict(input=task, tools=[]))
        frame.update(caller=4, path="4/0", previous=6)
        last = dict(practice_id=6, messages=[dict(content="repeated operation " * 300)],
                    usage=dict(completion_tokens=8170))
        frame["diagnostic"] = _execute.rejection(last, _contract.text("diagnostics", "length"))
        request, _ = await self.prepare(frame, "retry", True)
        system, user = request["messages"]
        self.assertIn("Parent assignment", user["content"])
        self.assertTrue(user["content"].startswith("[Parent assignment]\n" + task))
        self.assertIn("300 identical", user["content"])
        self.assertNotIn("Saved in Archive", user["content"])

    async def test_no_retry_when_the_previous_truncation_cannot_fit(self):
        focus = dict(first=2, text="task", retry_output=8100, calls=[], receipts=[],
                     parts=[dict(kind="input", length=4)])
        with self.assertRaisesRegex(_graph.Gap, "8101 output tokens"):
            await _context.fit(self.ctx, dict(capacity_tokens=8192), focus, {}, "System" * 100, [])

    async def test_retry_recovers_output_room_without_moving_the_memory_offset(self):
        focus = dict(first=2, text="task" + "x" * 3000, retry_output=1400, calls=[], receipts=[],
                     parts=[dict(kind="input", length=4), dict(kind="done", length=3000, slot=0, number=1)])
        turn = {}
        _, task = await _context.fit(self.ctx, dict(capacity_tokens=2000), focus, turn, "System", [])
        self.assertIn('"offset":4', task["content"])
        self.assertGreaterEqual(2000 - turn["window"]["input_tokens"], 1400)

    async def test_format_retry_does_not_start_a_new_note_search(self):
        frame = _frames.create(dict(input="Read the file", tools=[]))
        frame["history"] = [dict(owner=3, returns=[])]
        with patch.object(_recall, "label_note", AsyncMock()) as lookup:
            request, raw = await self.prepare(frame, "retry", True)
            self.assertEqual(raw, "Read the file")
            self.assertNotIn("Optional Checklist Notes", str(request))
            lookup.assert_not_awaited()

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
                self.assertIn("context", system["content"].split("Callable here in Todo tools: ")[1].split(".")[0])
                self.assertIn("search/40", user["content"])
                self.assertEqual(frame["available"], {"context": 3})
                if local:
                    plan = dict(todos=[dict(input="Inspect the next entry", tools=[next_call])])
                    batch = _format.decode(json.dumps(plan), request["response_format"], {})
                    _frames.validate(batch)
                else:
                    params = request["tools"][0]["function"]["parameters"]
                    self.assertIn("context", params["properties"]["tools"]["items"]["properties"]["name"]["enum"])
                child = _frames.create(dict(input="Read", tools=[next_call]), 7, "/0", frame)
                with patch.object(_contract, "run", AsyncMock(return_value={"ok": True})) as run:
                    await _execute.invoke(self.ctx, {}, child, dict(catalog=catalog), next_call, "7/0/0")
                    run.assert_awaited_once()

    def test_reader_binding_uses_receipt_metadata_and_current_catalog(self):
        catalog = dict(context=dict(result_reader="context"), writer=dict(result_reader="reader"),
                       reader={}, shell={})
        frame = _frames.create(dict(input="Read", tools=[]))
        receipts = [dict(number=7, name="context", operation="context.match"),
                    dict(number=8, name="writer"), dict(number=9, name="unknown", next=dict(name="shell"))]
        _execute.bind_readers(frame, receipts, catalog)
        self.assertEqual(frame["available"], {"context": 7, "reader": 8})
        blank = _frames.create(dict(input="Read", tools=[]))
        _execute.bind_readers(blank, receipts + [dict(number=10, name="memory", search=1)], {})
        self.assertEqual(blank["available"], {})

    async def test_resume_searches_returned_receipts_before_window_fitting(self):
        frame = _frames.create(dict(input="root", tools=[]))
        result = json.dumps(dict(matches=[dict(text="recorded passage", cosine=0.8)], guidance="wrapper"))
        ref = dict(bytes=len(result), value=result)
        evidence = dict(name="memory", number=3, invocation="3/0/0", ref=ref, ok=True, result=1, received_at=4)
        returned = dict(number=4, invocation="3/0", assignment=dict(value="assignment"),
                        ref=dict(value="reply"), evidence=[evidence])
        frame["history"] = [dict(owner=3, returns=[returned])]
        with patch.object(_context, "resolve", side_effect=lambda ctx, item: item["value"]):
            text, parts = _frames.assemble(self.ctx, frame)
            expected = "root\nassignment\nmemory\nrecorded passage\nreply"
            issued = _contract.text("user", "assignment", batch=3, position=1)
            self.assertIn(issued + "\nassignment", text)
            self.assertEqual(_recall.content.tool_input(text, parts, []), expected)
            self.assertIn("wrapper", text)
            turn = dict(input_map=dict(parts=parts))
            passages = list(_recall.content.memory_parts(turn, "input", "messages.1.user", text))
            visible = [result]
            self.assertEqual([raw for _, raw, _ in passages], ["root", "assignment", *visible, "reply"])
            self.assertEqual("\n".join(clean for _, _, clean in passages), expected)
            for offset, raw, _ in passages:
                self.assertEqual(text[offset:offset+len(raw)], raw)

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
        for row, expected in ((hit, "first message\nexact reply"), (miss, "")):
            self.assertEqual(_recall.content.receipt_text("session_recall", json.dumps(row)), expected)
            raw = json.dumps(row)
            section = dict(kind="result", name="session_recall", length=len(raw))
            turn = dict(input_map=dict(parts=[section]))
            self.assertEqual(list(_recall.content.memory_parts(turn, "input", "messages.1.user", raw)),
                             [(0, raw, ("session_recall\n" + expected).strip())])

    async def test_indexed_reader_uses_issuing_decision_and_only_the_selected_speaker(self):
        owner = dict(practice_id=5, conversation_index=dict(turns=[dict(turn=1, cosine=.5)]))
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
            for text in (body, _recall.content.receipt_text("session_recall", raw)):
                self.assertEqual("original words" in text, speaker != "assistant")
                self.assertEqual("old answer" in text, speaker != "user")
                self.assertNotIn("unselected message 4e9b", text)
            self.assertIn("current request is turn 2", body)
        owner.pop("conversation_index")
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
            index = await _recall.conversation_index(self.ctx, rec, dict(input_kind="user"), "colour")
            self.assertEqual(index["count"], 2)
            self.assertEqual([r["turn"] for r in index["turns"]], [1, 2])
            self.assertNotIn("blue notebook", str(index))
            async def child_search(ctx, record, filters, view, trace):
                self.assertEqual(filters, dict(query="own assignment", before=5))
                trace["ranking"] = [hit(3, "user_input", "second")]
            with patch.object(_recall, "search_memory", child_search):
                child = await _recall.conversation_index(self.ctx, rec, dict(input_kind="child"), "own assignment")
                self.assertEqual([r["turn"] for r in child["turns"]], [2])
                self.assertNotIn("second", str(child))
            for kind in ("resume", "retry"):
                self.assertFalse(await _recall.conversation_index(self.ctx, rec, dict(input_kind=kind), "colour"))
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
        self.assertIn("Browse without", body)
        self.assertEqual(len(body), sum(p["length"] for p in mapped))

    def test_overlapping_transcripts_link_claims_to_speakers_without_repeating_messages(self):
        from ai_new.modules.agent.todos.private import _dialogue
        words = '{"matches":["a literal $value"]}'
        rec = dict(meta=dict(request=words, request_number=3), messages=[
            dict(kind="delivery", practice=2, content="no record", files=["sample.txt"]),
            dict(kind="human", root_round=3, content="what was it?")])
        task = "Recover the statement"
        text, parts = task, [dict(kind="input", length=len(task), number=None)]
        for slot, query in enumerate(("", "record")):
            header = f"\n\n[Receipt {slot}]\n"
            raw = header + json.dumps(_dialogue.recall(rec, dict(query=query)))
            text += raw
            parts.append(dict(kind="result" if slot == 0 else "evidence", name="session_recall",
                              length=len(raw), prefix=len(header), ok=True, slot=slot))
        text += "child interpretation"
        parts.append(dict(kind="done", length=len("child interpretation")))
        focus = dict(text=text, parts=parts, origin="User input", first=4, with_results=True)
        body, mapped = _context.input_text(focus)
        self.assertEqual(body.count("no record"), 1)
        self.assertEqual(body.count(words), 1)
        self.assertIn("sample.txt", body)
        self.assertIn("current request", body)
        self.assertIn("Receipt 1", body)
        self.assertLess(body.index("child interpretation"), body.index(words))
        self.assertTrue(body.endswith(task))
        self.assertEqual(sum(p["length"] for p in mapped), len(body))
        turn = dict(input_map=dict(parts=mapped))
        passages = list(_recall.content.memory_parts(turn, "input", "messages.1.user", body))
        self.assertEqual([raw for _, raw, _ in passages],
                         ["child interpretation", "no record", words, "what was it?", task])
        for offset, raw, clean in passages:
            self.assertEqual(body[offset:offset+len(raw)], clean)
        for index, speaker in ((1, "assistant"), (2, "user")):
            row = dict(view="input", part="messages.1.user", offset=passages[index][0])
            self.assertEqual(_context.passage_source(turn, row)["origin"], "transcript_" + speaker)
        self.assertEqual(_context.input_text(focus), (body, mapped))
        self.assertEqual(focus["text"], text)

    def test_parent_receipt_keeps_the_words_and_the_reply_as_distinct_sources(self):
        dialogue = _context._dialogue
        rec = dict(meta=dict(request="first input", request_number=6), messages=[
            dict(kind="delivery", practice=3, content="earlier reply"),
            dict(kind="human", root_round=6, content="current input")])
        raw = json.dumps(dialogue.read_index(rec, dict(turns=[dict(turn=1)]), dict(indexed="assistant")))
        for kind in ("result", "evidence"):
            task, reply = "active task", "child output"
            parts = [dict(kind="input", length=len(task), number=None),
                     dict(kind=kind, ok=True, prefix=0, length=len(raw), name="session_recall"),
                     dict(kind="done", number=7, length=len(reply), prefix=0)]
            body, mapped = _context.input_text(dict(text=task+raw+reply, parts=parts, origin="User input",
                                                     first=8, with_results=True))
            turn = dict(input_map=dict(parts=mapped))
            passages = list(_recall.content.memory_parts(turn, "input", "messages.1.user", body))
            self.assertEqual([t for _, t, _ in passages], [reply, "earlier reply", task])
            self.assertNotIn("first input", body)
            self.assertTrue(body.endswith(task))
            self.assertLess(body.index("earlier reply"), body.index("[User input]"))
            for offset, text, clean in passages:
                self.assertEqual(body[offset:offset+len(text)], clean)
            hit = dict(view="input", part="messages.1.user", offset=passages[1][0])
            self.assertEqual(_context.passage_source(turn, hit),
                             dict(origin="transcript_assistant", source_turn=1, source_practice=3))
            self.assertEqual(_context.passage_source(turn, dict(hit, offset=passages[0][0])),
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
                        self.assertTrue(all(m["method"] == "nearest_label" for m in matches))

    async def test_user_note_uses_current_pinned_method_then_three_distinct_matches(self):
        fixed = _contract.text("recall", "pinned_user_method")
        rows = {k: dict(path=["Practice", k], overview=f"Current {k}") for k in (fixed, "a", "b", "c", "d")}
        rows["d"]["overview"] += "\nDisplay guidance only."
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
            self.assertNotIn(fixed, embed.await_args.args[2])
            self.assertEqual([m["id"] for m in matches], [fixed, "d", "c", "a"])
            self.assertNotIn("cosine", matches[0])
            self.assertEqual([m["rank"] for m in matches[1:]], [1, 2, 3])
            self.assertIn("fixed Checklist Note", _context.compact_notes(self.ctx, matches))
            self.assertIn("Display guidance only.", _context.compact_notes(self.ctx, matches))
            self.assertIn("Display guidance only.", _context.compact_notes(self.ctx, matches, paths=False))
            self.assertEqual(embed.await_args.args[2]["d"], "Practice\nd\nCurrent d")
            rows[fixed]["overview"] = "Updated by Hive."
            embed.side_effect = _graph.Gap("embedding unavailable")
            fallback = await lookup()
            self.assertEqual([m["overview"] for m in fallback], ["Updated by Hive."])
            self.assertEqual(turn["note_lookup"]["state"], "partial")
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
                        page = _recall.read_archive(self.ctx, rec, dict(number=300, view="input", offset=start, limit=size))
                        self.assertEqual(page["text"], text[start:start+size])
                        if count > 2:
                            self.assertIn("end-239", page["text"])

    async def test_archive_note_reaches_the_recipient(self):
        from _prompt_fixture import MODULES, load
        method = load(MODULES / "agent/todos/data/label-tree.yaml")["checklists"]["lesson.window"]
        self.assertNotIn(method["overview"], _contract.text("recall", "overflow"))
        task = "Check availability and report gaps."
        results = ["failed" * 80, "failed", "failed", "x" * 528925]
        frame = _frames.create(dict(input=task, tools=[
            dict(name="shell", arguments=dict(argv=["cat", "ledger.txt"] if i == 3 else ["which", "x"]))
            for i in range(4)]))
        frame["results"] = [dict(name="shell", number=20, invocation=str(i), ok=i == 3,
                                 ref=dict(chars=len(text), text=text)) for i, text in enumerate(results)]
        frame["results"][3]["dropped_chars"] = dict(out=610751, err=0)
        with patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref["text"]):
            text, parts = _frames.assemble(self.ctx, frame)
        focus = dict(first=21, text=text, parts=parts, calls=frame["tools"], receipts=frame["results"],
                     checklist_available=True, checklist_open=True)
        turn = {}
        with patch.object(_recall.checklists, "snapshot", return_value=(None, {"current": method})), \
                patch.object(_recall.checklists, "revision", return_value="rev"):
            system, user = await _context.fit(self.ctx, dict(capacity_tokens=8192), focus, turn, "System", [])
        self.assertEqual(turn["window_note"]["id"], "current")
        self.assertTrue(user["content"].startswith(task))
        self.assertEqual(len(user["content"]), sum(p["length"] for p in focus["parts"]))
        for phrase in (method["overview"], "keyword", "offset", "checklist", "rev"):
            self.assertIn(phrase, system["content"])
        for phrase in ("Tool result 1", "Tool result 4", "ledger.txt", "610751", "Saved in Archive",
                       '"number":21', '"result":4'):
            self.assertIn(phrase, user["content"])

    async def test_keyword_search_within_one_archived_result(self):
        turn = dict(practice_id=21, request=21, status="waiting", input_ref=True,
                    dispatch=dict(slots=1), result_sources=["first", "last"])
        text = "x" * 12000 + "Target before Target after"
        rec = dict(practices=[turn], sources=dict(first="Target elsewhere", last=text))
        args = dict(number=21, result=2, keyword="Target", limit=16)
        with patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref):
            async def read(**options):
                return _recall.read_archive(self.ctx, rec, dict(args, **options))
            page = await read()
            self.assertEqual(page["match_offset"], 12000)
            self.assertIn("Target", page["text"])
            again = await read(offset=page["next_match_offset"])
            self.assertEqual(again["match_offset"], text.rindex("Target"))
            self.assertIsNone(again["next_match_offset"])
            self.assertFalse((await read(keyword="elsewhere"))["matched"])
            self.assertEqual((await read(result=1))["match_offset"], 0)
            for invalid in (dict(result=3), dict(view="output"), dict(keyword="")):
                with self.assertRaises(_graph.Gap):
                    await read(**invalid)

    async def test_each_child_sees_only_its_own_notes_once(self):
        rows = {"a": dict(path=["first"], overview="First method"),
                "b": dict(path=["other"], overview="Other method"),
                "c": dict(path=["third"], overview="Third method", step="Do not inject this body."),
                "d": dict(path=["last"], overview="Fourth method")}
        task = dict(input="a", tools=[
            dict(name="shell", arguments=dict(argv=["python", "-c", "print('a b')"], timeout=3)),
            dict(name="archive", arguments=dict(number=1, offset=0, limit=25))])
        batch = [task, dict(input="first", tools=[], receive=[1]), task]
        parent = _frames.create(dict(input="parent", tools=[]))
        parent.update(owner=1, batch=batch, returns=[], state="children")
        rec = dict(stack=[parent], sources={}, meta={})
        self.ctx.cfg["llm"] = dict(base_url="http://localhost:11434/v1")
        catalog = {"checklist": dict(name="checklist", desc="Open a checklist", params=[])}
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
                system, body = [m["content"] for m in request["messages"]]
                self.assertIn("checklist", turn["operation_names"])
                self.assertEqual(system.count("[Optional Checklist Notes]"), 1)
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
                "a\nshell\npython\n-c\nprint('a b')\n3\nresult\narchive\n1\n0\n25\nresult", "first\nreply",
                "a\nshell\npython\n-c\nprint('a b')\n3\nresult\narchive\n1\n0\n25\nresult"])
            self.assertEqual(tools.await_count, len(batch))
            self.assertTrue(all(set(c.args[2]) == set(rows) for c in embed.await_args_list))
            self.assertNotIn("Do not inject", str(embed.await_args_list))

    async def test_literal_labels_do_not_invent_similarity(self):
        self.ctx.cfg["todos"] = {}
        rows = {key: dict(path=["same"], overview=f"Overview {key}") for key in ("c", "b", "a")}
        with patch.object(_recall.checklists, "snapshot", return_value=(None, rows)), \
                patch.object(_recall.checklists, "revision", return_value="rev"):
            lookup = {}
            matches = await _recall.label_note(self.ctx, {"checklist": {}}, dict(input="same", tools=[]), lookup)
            self.assertEqual([m["id"] for m in matches], ["a", "b", "c"])
            self.assertTrue(all("cosine" not in m for m in matches))
            self.assertIsNone(await _recall.label_note(self.ctx, {"checklist": {}},
                                                       dict(input="unknown", tools=[]), lookup))
            self.assertEqual(lookup["note_lookup"]["state"], "no_match")

    async def test_optional_methods_cannot_displace_a_batch_that_fits(self):
        matches = [dict(slot=slot, rank=rank, cosine=0.1, path=[str(rank)],
                        id=f"m{rank}", revision="rev", overview=f"Method {rank} for the task.")
                   for slot in range(1, 31) for rank in range(1, 4)]
        compact = _context.compact_notes(self.ctx, matches)
        self.assertEqual(compact.count("Method 1 for the task."), 1)
        self.assertNotIn("0.1", compact)
        scores = _context.recall_scores({}, matches)
        self.assertEqual(scores.count("=0.1"), 90)
        self.assertIn("Todo 30 Notes: 1=0.1 2=0.1 3=0.1", scores)
        note = compact
        parts = [dict(kind="input", length=4)] + [dict(kind="done", length=30, slot=0, number=1) for _ in range(30)]
        text = "task" + "x" * 900
        turn = dict(note_matches=matches)
        system, user = await _context.fit(self.ctx, dict(capacity_tokens=900),
                                          dict(first=1, text=text, parts=parts),
                                          turn, _contract.section("system")["rules"]["notes"] + "\n" + _contract.section("system")["rules"]["scores"], [], note)
        self.assertEqual(user["content"], text)
        self.assertEqual(turn["window"]["removed"], 0)
        self.assertIn("collection=checklists", system["content"])
        self.assertEqual(len(turn["note_matches"]), 90)

    async def test_note_keeps_choice_and_overview_under_pressure(self):
        matches = [dict(slot=1, rank=i, cosine=-i/10, path=["test", str(i)],
                        id=f"test{i}", revision="abc", overview=f"Inspect sample {i}.") for i in range(1, 4)]
        note = _context.compact_notes(self.ctx, matches)
        rules = "\n".join((_contract.section("system")["rules"]["notes"], _contract.section("system")["rules"]["scores"]))
        capacity = 8000
        for mode in ("full", "compact", "outside"):
            turn = dict(note_matches=matches)
            messages = await _context.fit(self.ctx, dict(capacity_tokens=capacity),
                                          dict(first=1, text="task", parts=[dict(kind="input", length=4)]),
                                          turn, rules, [], note)
            system = messages[0]["content"]
            for phrase in ("Decide which, if any, fit", "how to use them", "weak", "reject all", "probability"):
                self.assertIn(phrase, system)
            self.assertEqual("note_omitted" in turn, mode != "full")
            self.assertLess(turn["window"]["input_tokens"], capacity)
            capacity = (turn["window"]["input_tokens"] - 1) * 4 // 3
            if mode == "outside":
                self.assertIn("exceeded this window", system)
                self.assertNotIn("[Cosine scores by rank]", system)
                self.assertIn("collection=checklists", system)
            else:
                for i in range(1, 4):
                    self.assertIn(f"Inspect sample {i}.", system)
                    self.assertIn(f"{i}=-0.{i}", system.split("[Cosine scores by rank]")[1])
                    self.assertIn(f"test{i}", system)
                self.assertIn("abc", system)
            self.assertEqual(messages[1]["content"], "task")


class RetrievalInputTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        self.ctx = SimpleNamespace(api=self, cfg={"todos": {"embedding_model": "local"}})

    def call(self, name, payload, caller=None):
        self.assertEqual(name, "codec.json_encode")
        return {"text": json.dumps(payload["value"])}

    async def test_original_text_reaches_memory_search_and_rank_paging(self):
        entries = [dict(practice_id=i, id=f"practice/{i}", status="done", input_ref=True)
                   for i in range(1, 5)]
        rec = dict(project="p", ticket="t", id="s", practices=entries)
        session = dict(project="p", ticket="t", id="s", sources={}, practice_id=5, catalog={"context": {}})
        def experience(ctx, sid, turn):
            return {"input": {"messages.1.user": "unasked preview " + "x" * 4000 + "unique detail"}, "output": {}}
        async def scores(ctx, query, docs, scope, trace, *, groups=None):
            return {key: 0.3 if "unique detail" in text else -0.5 for key, text in docs.items()}
        with patch.object(_recall, "dense_scores", scores), patch.object(_context, "experience", experience), \
                patch.object(_context, "archive", side_effect=lambda ctx, text: text), \
                patch.object(_context, "resolve", side_effect=lambda ctx, text: text), \
                patch.object(_context, "call", side_effect=lambda ctx, name, **kw: (
                    {"value": json.loads(kw["text"])} if name == "codec.json_decode" else self.call(name, kw))):
            result = await _recall.lookup(self.ctx, rec, dict(query="detail"), session, "test")
            self.assertEqual(len(result["matches"]), 3)
            count = len(list(_recall.passages(experience(None, None, None)["input"]["messages.1.user"])))
            self.assertGreater(count, 1)
            self.assertEqual(result["ranked"], len(entries) * count)
            last = await _context.match(self.ctx, session, dict(result["next"]["arguments"], rank=result["ranked"]))
            self.assertEqual(last["match"]["rank"], result["ranked"])
            self.assertNotIn("unique detail", last["match"]["text"])
            self.assertIn("closer", result["guidance"])
            self.assertIn("weak", result["guidance"])
            fourth = await _context.match(self.ctx, session, result["next"]["arguments"])
            self.assertEqual(fourth["match"]["rank"], 4)
            for hit in result["matches"] + [fourth["match"]]:
                self.assertNotIn("unasked preview", json.dumps(hit))
                self.assertIn("unique detail", hit["text"])
                args = {k: hit[k] for k in ("view", "part", "number", "offset", "limit")}
                self.assertGreater(args["offset"], 1000)
                page = _recall.read_archive(self.ctx, rec, args)
                self.assertEqual(hit["text"], page["text"])

    async def test_one_tool_with_multiple_routes_occupies_one_rank(self):
        docs = {key: dict(text=key, origin=dict(paths=[[key, "find"], [key, "locate"]]))
                for key in ("alpha", "beta", "gamma", "delta")}
        trace = {"collection": "tools"}
        async def scores(ctx, query, texts, scope, trace, *, groups=None):
            return {key: 0.45 if "alpha\n" in text else 0.15 for key, text in texts.items()}
        with patch.object(_recall, "dense_scores", scores):
            await _recall.ranked(self.ctx, "find a resource", docs, "tools", trace)
        self.assertEqual(len(set(trace["selected"])), 3)
        self.assertEqual(trace["ranking"][0]["matched_label"], "alpha\nfind")
        self.assertEqual(trace["selected"][0], "alpha")
        self.assertEqual(len(trace["ranking"]), 4)


class TodoToolSuggestionTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        self.ctx = SimpleNamespace(api=self, cfg=dict(todos=dict(embedding_model="local"),
                                                    llm=dict(context_length=16384)))
        self.catalog = {name: dict(name=name, desc="Observe " + name, params=[])
                        for name in ("alpha", "beta", "gamma", "delta", "shell")}
        self.session = dict(controls={t["name"]: t for t in _recall.controls()}, catalog=self.catalog,
                            id="example", project="project", ticket="ticket", sources={})
        self.scores = dict(alpha=.9, beta=.8, gamma=.7, delta=.1)

    def call(self, name, payload, caller=None):
        if name == "codec.json_encode":
            return dict(text=json.dumps(payload["value"]))
        if name == "codec.digest":
            return dict(hex="test")
        if name == "react.schemas":
            return _pure.schemas(payload)
        self.fail(name)

    async def acall(self, name, payload, caller=None):
        self.assertEqual(name, "llm.input_size")
        return dict(ok=True, exact=False)

    async def test_complete_query_in_both_formats_and_no_inheritance(self):
        for url in ("http://localhost:11434/v1", ""):
            self.ctx.cfg["llm"]["base_url"] = url
            parent = dict(batch=[{}, dict(input="Read", tools=[])], returns=[{}])
            frame = _frames.create(dict(input="Read", tools=[]), 1, "/1")
            frame.update(state="preparing", received=[dict(slot=0, number=2, invocation="1/0", ref="From sibling")])
            frame["available"]["delta"] = 1
            turn = dict(practice_id=5, input_kind="child")
            rec = dict(meta={}, sources={"search/5": "existing"}, stack=[parent, frame])
            self.session["sources"] = rec["sources"]
            with patch.object(_context, "archive", side_effect=lambda ctx, text: text), \
                    patch.object(_context, "resolve", side_effect=lambda ctx, ref: ref), \
                    patch.object(_recall.labels, "read", return_value={"tools": {}}), \
                    patch.object(_recall, "dense_scores", AsyncMock(return_value=self.scores.copy())) as scores:
                request = await _execute.prepare(self.ctx, rec, turn, frame, self.session)
            full = rec["sources"]["input/5"]
            self.assertIn("From sibling", full)
            self.assertEqual(scores.await_args.args[1], "Read\nFrom sibling")
            self.assertNotIn("assignment_length", scores.await_args.args[4])
            self.assertNotIn("shell", scores.await_args.args[2])
            self.assertEqual(rec["sources"]["search/5"], "existing")
            self.assertEqual(json.loads(rec["sources"]["search/6"])["query"], "Read\nFrom sibling")
            self.assertEqual(turn["retrieval"]["offered"], ["alpha", "beta", "gamma"])
            self.assertEqual(frame["available"], {"delta": 1})
            self.assertEqual(len(turn["operation_names"]), len(set(turn["operation_names"])))
            if url:
                schema = request["response_format"]["json_schema"]["schema"]
                fields = schema["anyOf"][0]["properties"]["following"]["items"]["properties"]
                choices = fields["tools"]["items"]["anyOf"]
            else:
                fields = request["tools"][0]["function"]["parameters"]["properties"]
                choices = fields["tools"]["items"]["oneOf"]
            self.assertEqual(fields["tools"]["description"], _contract.section("descriptions")["tools"])
            expected_receive = _contract.section("descriptions")["structured_receive" if url else "receive"]
            self.assertEqual(fields["receive"]["description"], expected_receive)
            body = request["messages"][1]["content"]
            self.assertEqual(body.count("From sibling"), 1)
            self.assertLess(body.index("[Parent assignment]"), body.index("From sibling"))
            if url:
                self.assertTrue(body.startswith("[Parent assignment]\nRead"))
                self.assertIn(_contract.section("system")["guidance"]["no_calls"], request["messages"][0]["content"])
                self.assertNotIn("Attached calls", request["messages"][0]["content"])
                self.assertIn(_contract.section("system")["rules"]["batch"], _format.manual("todo"))
            self.assertEqual(sum(part["length"] for part in turn["input_map"]["parts"]), len(body))
            names = {option["properties"]["name"]["enum"][0] for option in choices}
            self.assertTrue(set(self.catalog) <= names)
            self.assertIn("Observe alpha", request["messages"][0]["content"])

    async def test_only_explicit_lookup_shortcuts_exact_name(self):
        turn = dict(practice_id=3)
        with patch.object(_recall.labels, "read", return_value={"tools": {}}), \
                patch.object(_recall, "dense_scores", AsyncMock(return_value=self.scores)) as scores:
            _, trace = await _recall.suggest_tools(self.ctx, self.catalog, "delta", turn)
            self.assertEqual(trace["selected"], ["alpha", "beta", "gamma"])
            choices = await _recall.candidates(self.ctx, list(self.catalog.values()), "delta", {})
            self.assertEqual([c["name"] for c in choices], ["delta"])
            scores.assert_awaited_once()

    def test_display_moves_only_the_assignment_and_keeps_archived_offsets(self):
        task = "Send the line."
        context = ["\n\nFrom sibling", "\n\nTool result", "\n\nEarlier task", "\n\nReturned text"]
        original = task + "".join(context)
        kinds = ["input", "received", "result", "assignment", "done"]
        parts = [dict(kind=k, length=len(text)) for k, text in zip(kinds, [task, *context])]
        focus = dict(first=6, origin="Parent assignment", text=original, parts=parts, with_results=True)
        body, mapped = _context.input_text(focus)
        self.assertEqual(body, "".join(context) + "\n\n[Parent assignment]\n" + task)
        self.assertEqual(focus["text"], original)
        self.assertEqual([p["kind"] for p in focus["parts"]], kinds)
        self.assertEqual([p["kind"] for p in mapped], kinds[1:] + ["return_guide", "input"])
        self.assertEqual(sum(p["length"] for p in mapped), len(body))
        self.assertEqual(_context.input_text(focus), (body, mapped))
        pointer = dict(kind="pointer", length=5, start=0, original=parts[0])
        shortened = dict(focus, text="saved" + "".join(context), parts=[pointer, *parts[1:]])
        body, mapped = _context.input_text(shortened)
        self.assertTrue(body.endswith("[Parent assignment]\nsaved"))
        self.assertEqual(mapped[-1], pointer)
        self.assertEqual(sum(p["length"] for p in mapped), len(body))

    def test_scores_follow_definitions_and_retain_source_and_rank(self):
        tools = [dict(name="first", desc="Description one."), dict(name="second", desc="Description two.")]
        rows = [dict(candidate="first", rank=1, cosine=.81234), dict(candidate="second", rank=2, cosine=-.25)]
        guide = render_guide(dict(tool_lookup={"state": "matched"}), tools, dict(ranking=rows))
        self.assertNotIn("0.8123", guide)
        notes = [dict(source="user", rank=1, cosine=.25), dict(slot=2, rank=1, cosine=.125),
                 dict(method="pinned")]
        scores = _context.recall_scores(dict(tool_scores=_recall.tool_scores(rows)), notes)
        self.assertEqual(scores.splitlines()[2:], ["Tools: 1=0.8123 2=-0.2500", "Request match Notes: 1=0.25",
                                                   "Todo 2 Notes: 1=0.125"])
        result = _recall.tool_matches(self.ctx, "query", tools, dict(method="Cosine similarity", matches=rows))
        self.assertLess(result.index("Description two."), result.index("1=0.8123"))
        self.assertEqual(_context.recall_scores({}, [dict(method="pinned")]), "")

    async def test_embedding_failure_does_not_choose_an_operation(self):
        turn = dict(practice_id=3)
        with patch.object(_recall.labels, "read", return_value={"tools": {}}), \
                patch.object(_recall, "dense_scores", side_effect=_graph.Gap("offline")):
            choices, trace = await _recall.suggest_tools(self.ctx, self.catalog, "alpha", turn)
        self.assertEqual(choices, [])
        self.assertEqual(turn["tool_lookup"]["error"], "offline")
        self.assertIn("unavailable", render_guide(turn, choices, trace))

    def test_receipt_size_does_not_preempt_recall(self):
        frame = _frames.create(dict(input="Task", tools=[]))
        body = "x" * 22000 + "tail"
        prior = dict(name="shell", invocation="1/0/0", number=1, result=1, received_at=2,
                     ok=True, ref=dict(bytes=len(body), value=body))
        frame["history"] = [dict(owner=1, returns=[dict(number=2, invocation="1/0",
                                    ref=dict(value="reply"), evidence=[prior])])]
        with patch.object(_context, "resolve", side_effect=lambda ctx, item: item["value"]):
            text, parts = _frames.assemble(self.ctx, frame)
        self.assertIn(body, _recall.content.tool_input(text, parts, []))
        focus = dict(first=3, text=text, parts=parts)
        self.assertTrue(_context._reduce(focus))
        pointer = next(item for item in parts if item["kind"] == "pointer")
        self.assertEqual(pointer["original"]["invocation"], prior["invocation"])
        archived = text[pointer["start"]:pointer["start"]+pointer["original"]["length"]]
        self.assertTrue(archived.endswith(body))

    def test_short_receipts_can_be_paged_without_losing_the_latest_result(self):
        text = "goal" + "z"*800 + "latest"
        parts = [dict(kind="input", number=1, length=4)]
        receipts = []
        for i in range(21):
            parts.append(dict(kind="result", slot=i, length=40 if i<20 else 6, name="shell", ok=True))
            receipts.append(dict(header="Shell result", ref=dict(chars=40)))
        focus = dict(text=text, parts=parts, receipts=receipts, first=22)
        self.assertTrue(_context._reduce(focus))
        self.assertTrue(focus["text"].startswith("goal"))
        self.assertTrue(focus["text"].endswith("latest"))
        self.assertEqual(parts[1]["original"], dict(kind="history", start=4, length=800))

    def test_overflow_preserves_order_across_kinds_and_sizes(self):
        lengths = [510, 2400, 910]
        parts = [dict(kind=kind, length=size, number=i, slot=0) for i, (kind, size) in
                 enumerate(zip(("input", "assignment", "done"), lengths))]
        focus = dict(text="A"*510 + "B"*2400 + "C"*910, parts=parts, first=7)
        for i, kind in enumerate(("input", "assignment", "done")):
            self.assertTrue(_context._reduce(focus))
            self.assertEqual(parts[i]["original"]["kind"], kind)
            self.assertEqual(parts[i]["start"], sum(lengths[:i]))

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
            _, _, invocation = _frames.dispatch(frame)
            owner = dict(practice_id=3, retrieval=dict(automatic=True, offered=["alpha"] if offered else []))
            rec = dict(practices=[owner, dict(practice_id=4)], pending_tool=invocation, meta=dict(successful=[]), sources={})
            session = dict(self.session, catalog=self.catalog if present else {})
            with patch.object(_execute, "environment", AsyncMock(return_value=session)), \
                    patch.object(_context, "archive", side_effect=lambda ctx, text: text), \
                    patch.object(self.ctx.api, "acall", AsyncMock(return_value=dict(ok=True))) as dispatch:
                await _execute.execute_slot(self.ctx, rec, frame, {}, invocation, "")
            self.assertEqual(frame["results"][0]["ok"], offered and present)
            self.assertEqual(dispatch.await_count, int(offered and present))
            self.assertEqual(frame["available"], {})
