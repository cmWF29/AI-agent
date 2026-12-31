"""Direct ticket lifecycle and per-call dialogue."""
import tempfile
import hashlib
import json
from ai_new.modules.agent_test.private._prompt_fixture import fixture_store, read_archive, native_reply, assignment, prompt
from types import SimpleNamespace
import unittest
from ai_new.modules.agent_test.private._prompt_fixture import bind_case, SessionRecord, MODULES, load
from unittest.mock import Mock, patch

from ai_new.modules.agent.todos.private import _execute
from ai_new.modules.agent.todos.private import _schema
from ai_new.modules.agent.tickets import _route_close
from ai_new.modules.agent_common.api.private._errors import ApiError
from hive_policy import workspace_excerpt_path


class TicketJournalTest(unittest.TestCase):
    def test_close_finishes_the_owner_without_delivery(self):
        turn = dict(practice_id=2, tool="ticket_close", status="waiting", receipt=dict(ok=True))
        rec = dict(meta=dict(role_state="working"), status="running", stack=[dict(caller=1)],
                   practices=[dict(practice_id=1, status="waiting"), turn], messages=[],
                   next_input=dict(kind="receipt"))
        _execute.close_journal(rec, turn, dict(id="T", verdict="accepted"))
        self.assertEqual(rec["practices"][0]["status"], "interrupted")
        self.assertEqual(rec["practices"][1]["closure"]["verdict"], "accepted")
        self.assertEqual(turn["status"], "done")
        self.assertTrue(turn["receipt"]["ok"])
        self.assertFalse(rec["messages"])
        self.assertEqual(rec["status"], "idle")
        self.assertNotIn("next_input", rec)
        self.assertFalse(rec["stack"])

    def test_inline_history_and_missing_archive_sources_cannot_stand_in_for_a_checkpoint(self):
        from ai_new.modules.agent.todos.private import _context, _graph, _journal, _recall
        bind_case(self)
        for field, value in (("stack", []), ("sources", {}), ("practices", [])):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "journal checkpoint"):
                _journal.Session(None, {field: value})
        turn = dict(practice_id=4)
        with self.assertRaisesRegex(_graph.Gap, "source is missing"):
            _recall.render(None, dict(sources={"message/user/4": "unbound"}), turn, "input")
        with self.assertRaisesRegex(_graph.Gap, "source is missing"):
            _context.candidate(None, dict(number=4, view="input"), dict(collection="practices"))
        for initial, diagnostic in ((dict(kind="receipt"), "next_input.kind.*user.*receipt"),
                                    (dict(kind="user"), "next_input.text.*string")):
            rec = dict(meta={}, next_input=dict(initial))
            with self.assertRaisesRegex(_graph.Gap, diagnostic):
                _execute.start(rec)
            self.assertEqual(rec["next_input"], initial)

    def test_self_close_never_stops_or_purges_the_caller(self):
        from ai_new.modules.agent import tickets
        from ai_new.modules.agent.tickets.private import _pure
        ctx = Mock(cfg=load(MODULES / "agent_common/config/data/config.default.yaml"))
        close = load(MODULES / "agent/tickets/data/builtins.yaml")["ticket_close"]
        ctx.tools.parameter.return_value = next(p for p in close["params"] if p["name"] == "verdict")
        ticket = dict(id="T", project="P", pm="S", status="running", history=[])
        owner = dict(id="S", project="P", ticket="T", meta=dict(todo_owner=True))

        def call(route, payload, caller=None):
            if route == "store.read":
                return dict(value=ticket if payload["module"] == "agent/tickets" else owner)
            if route == "store.glob":
                return dict(items=["sessions/S.yaml"])
            if route == "clock.now":
                return dict(iso="now")
            if route == "store.update":
                self.assertEqual((payload["module"], payload["path"], payload["fn"]),
                                 ("agent/tickets", "ticket.yaml", "tickets.record_event"))
                ticket.update(_pure.record_event(dict(payload["args"], rec=ticket)))
                return dict(ok=True, written=True, value=ticket)
            if route in ("logs.purge", "store.remove", "store.remove_dir"):
                return dict(ok=True)
            return getattr(_pure, route.split(".")[1])(payload)

        ctx.api.call.side_effect = call
        with patch.object(tickets, "_ticket_path", return_value="ticket.yaml"), \
                patch.object(tickets, "_project_state", return_value={}), \
                patch.object(tickets, "_msg_tpl", return_value={}):
            out = _route_close(ctx, dict(id="T", session="S", verdict="accepted"))
        ctx.tools.parameter.assert_called_once_with("ticket_close", "verdict")
        self.assertEqual(out["status"], "closed")
        self.assertEqual(ticket["verdict"], "accepted")
        self.assertEqual([entry["event"] for entry in ticket["history"]], ["closed"])
        ctx.runtime.stop.assert_not_called()
        self.assertFalse({"logs.purge", "store.remove", "store.remove_dir"} &
                         {call.args[0] for call in ctx.api.call.call_args_list})


class FrameWindowTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bind_case(self)
        from ai_new.modules.agent_common.llm import _resident_counts
        self.files = {}
        self.excerpts = {}
        self.limit = 8192
        self.schema_tokens = 0
        self.exact = True
        self.ctx = SimpleNamespace(storage=fixture_store(self), cfg={"llm": dict(base_url="http://localhost:11434/v1", context_length=16384)},
                                   resident_counts=_resident_counts,
                                   api=self, ApiError=ApiError, runtime=SimpleNamespace(cancelled=lambda *_: False))
        self.rec = dict(id="offline", ticket="T", project="P", kind="ticket",
                        meta=dict(todo_owner=True, request="original goal", llm_profile="default"),
                        messages=[])
        self.prompts = []
        self.results = []

    def snapshot_ticket(self, ctx, rec, payload, *, snapshot=False):
        if snapshot:
            rec.stage_ticket(dict(id="T", pm="offline", project="P", status="running", title="Original", created=1,
                                  updated=1, history=[dict(event="created")], meta={}))

    def call(self, route, p, caller=None):
        if route == "codec.json_encode":
            return dict(text=json.dumps(p["value"]))
        if route == "codec.json_decode":
            try:
                return dict(value=json.loads(p["text"]))
            except json.JSONDecodeError:
                return dict(ok=False)
        if route == "codec.digest":
            return dict(hex=hashlib.sha256(p["text"].encode()).hexdigest())
        if route == "store.write_text":
            self.files[p["path"]] = p["text"]
            return dict(ok=True)
        if route == "store.read_text":
            return dict(exists=True, value=self.files[p["path"]])
        if route == "store.workspace_excerpt":
            path = workspace_excerpt_path(p["digest"])
            if "text" in p:
                self.assertEqual(hashlib.sha256(p["text"].encode()).hexdigest(), p["digest"])
                self.excerpts[path] = p["text"]
            return dict(state="ready", path=path) if path in self.excerpts else dict(state="missing")
        if route == "clock.now":
            return dict(ts=10)
        if route == "projects.workspace":
            self.assertEqual(p, dict(id=self.rec["project"], ticket=self.rec["ticket"], snapshot=True))
            return dict(ok=True, snapshot=dict(scope="private", state="absent", files=[]))
        self.fail(route)

    def test_delivery_distinguishes_unavailable_workspace_from_contract_failure(self):
        from ai_new.modules.agent.todos.private import _frames
        frame = _frames.create(dict(input="Deliver", tools=[]))
        def deliver():
            return _execute.delivery_record(self.ctx, self.rec, frame, 1, "1/done", "Reply")

        self.assertEqual(deliver()["workspace"], dict(scope="private", state="absent", files=[]))
        normal = self.call
        def unavailable(route, payload, caller=None):
            if route == "projects.workspace":
                raise OSError("Disk unavailable")
            return normal(route, payload, caller)

        with patch.object(self, "call", side_effect=unavailable), self.assertLogs(_execute.__name__, "ERROR"):
            result = deliver()
        self.assertEqual(result["content"], "Reply")
        self.assertEqual(result["workspace"], dict(scope="unknown", state="unavailable", files=[]))
        with self.assertRaises(AssertionError):
            _execute.delivery_record(self.ctx, dict(self.rec, project="different"), frame, 1, "1/done", "Reply")

    async def acall(self, route, p, caller=None):
        if route == "llm.input_size":
            if not self.exact:
                return dict(ok=True, exact=False)
            self.assertNotIn("response_format", p)
            overhead = self.schema_tokens if p.get("tools") else 0
            return dict(ok=True, exact=True, capacity=self.limit, input_tokens=overhead + len(json.dumps(p["messages"])) // 3)
        self.assertEqual(route, "llm.chat")
        self.prompts.append("".join(m["content"] or "" for m in p["messages"][1:]))
        step = next(self.answers)
        self.assertTrue(p["tools"])
        self.assertNotIn("response_format", p)
        reply = step if isinstance(step, dict) and "finish" in step else native_reply(step)
        return dict(reply, wire=dict(request=json.dumps(dict(messages=p["messages"], tools=p["tools"])), response=json.dumps(reply)))

    async def simulate(self, *answers, blocked=False, notes=()):
        self.answers = iter(answers)
        catalog = {"exec": dict(name="exec", desc="Run", params=[dict(name="argv", type="list", items=dict(type="string"))])}
        if notes:
            catalog["checklist"] = dict(name="checklist", **load(MODULES / "agent/todos/data/builtins.yaml")["checklist"])
        with (
            patch.object(_execute.practice, "available", return_value=catalog),
            patch.object(_execute, "initial_notes", return_value=notes),
            patch.object(_execute, "ticket"),
            patch.object(_execute.journal.Writer, "record"),
            patch.object(_execute.journal, "Session", side_effect=lambda ctx, row: SessionRecord(_execute.deepcopy(row))),
            patch.object(_execute, "checkpoint", side_effect=lambda ctx, path, old, new: json.loads(json.dumps(new))),
            patch.object(_execute, "demand"),
            patch.object(_execute, "invoke", side_effect=self.results),
        ):
            result = await _execute.run_serial(self.ctx, dict(path="session", ticket_path="ticket"), self.rec, {})
        self.assertIs(result["ok"], True)
        self.rec = result["rec"]
        self.assertEqual((self.rec["status"], self.rec["meta"]["role_state"]),
                         ("idle", "blocked" if blocked else "completed"), self.rec["meta"].get("recovery"))
        if blocked:
            self.assertTrue(self.rec["meta"]["recovery"])
        else:
            self.assertNotIn("recovery", self.rec["meta"])
            self.assertEqual(self.rec["stack"], [])
        self.assertIsNone(next(self.answers, None))

    @staticmethod
    def todo(text):
        return dict(todos=[assignment(text)])

    @staticmethod
    def direct(*tools):
        return dict(here=[dict(name=name, arguments=args) for name, args in tools])

    @staticmethod
    def done(output):
        return output

    async def page(self, number, **options):
        return read_archive(self.ctx, self.rec, dict(number=number, **options))

    def assert_workspace_copy(self, text, message):
        path = workspace_excerpt_path(hashlib.sha256(text.encode()).hexdigest())
        self.assertEqual(self.excerpts[path], text)
        self.assertEqual(message.count(path), 1)
        return path

    def entry_guide(self, number):
        refs = [prompt("directory.item", name=name, purpose=purpose)
                for name, purpose in prompt("deferred_tools").items()]
        directory = prompt("directory.list", tools=prompt("directory.separator").join(refs))
        return "\n\n" + prompt("receipt.snapshot", number=number) + directory

    def assert_assignment_copy(self, text, message):
        path = self.assert_workspace_copy(text, message)
        self.assertIn(prompt("recall.assignment_source", path=path, chars=len(text)), message)

    async def test_waiting_archive_exposes_only_the_submitted_output(self):
        self.enterContext(_execute.journal.private_archive({}, archive_id=SessionRecord.log.uid))
        request = json.dumps(dict(messages=[dict(role="user", content="original")], tools=[]))
        turn = dict(id="node", practice_id=13, status="waiting", input_ref=_execute.window.archive(self.ctx, request),
                    messages=[dict(role="assistant", content="submitted assignment")],
                    dispatch=dict(returns=[dict(ref="unfinished return")]))
        self.rec.update(practices=[turn], stack=[dict(owner=13)], sources={})
        field = await self.page(13, view="output", part="assistant.0")
        self.assertEqual(field["text"], "submitted assignment")
        for view in ("output", "exchange"):
            page = await self.page(13, view=view)
            self.assertIn(field["text"], page["text"])
            self.assertIn("waiting", page["text"])
            self.assertNotIn("unfinished return", page["text"])

    async def test_here_restores_the_next_slot_without_replaying_the_first(self):
        first = dict(name="exec", arguments=dict(argv=["one"]))
        second = dict(name="exec", arguments=dict(argv=["two"]))
        from .test_session_ownership import context
        from ai_new.modules.agent.todos.private import _journal
        executed = []

        async def run(ctx, rec, frame, session, item, invocation):
            executed.append(item["arguments"]["argv"])
            return ["first observation", "second observation"][len(executed)-1]

        with tempfile.TemporaryDirectory() as root:
            store = context(root)
            self.ctx.storage = store.storage
            self.structures = store.api.structures
            owner = dict(module="agent/logs", path="sessions/offline.yaml")
            created = store.api.call("store.cas", dict(owner, expected=None, value=self.rec))
            self.assertTrue(created.get("written"), created)
            payload = dict(path=owner["path"], ticket_path="ticket")
            self.answers = iter([dict(here=[first, second]), self.done("complete")])
            catalog = {"exec": dict(name="exec", params=[dict(name="argv", type="list", items=dict(type="string"))])}
            with (
                patch.object(_execute.practice, "available", return_value=catalog),
                patch.object(_execute, "initial_notes", return_value=[]),
                patch.object(_execute, "ticket", self.snapshot_ticket),
                patch.object(_execute, "demand"),
                patch.object(_execute, "invoke", side_effect=run),
            ):
                self.ctx.runtime.cancelled = lambda *_: bool(executed)
                paused = await _execute.run_serial(self.ctx, payload, self.rec, {})
                saved = store.api.call("store.read", owner)["value"]
                self.assertTrue(paused["ok"])
                self.assertEqual(saved, paused["rec"])
                self.assertEqual(executed, [["one"]])
                restored = _journal.Session(self.ctx, saved)
                self.assertEqual(len(restored["stack"]), 1)
                self.assertEqual(restored["stack"][0]["local_owner"], 1)
                self.assertEqual(len(restored["stack"][0]["results"]), 1)
                self.ctx.runtime.cancelled = lambda *_: False
                result = await _execute.run_serial(self.ctx, payload, saved, {})
                self.assertTrue(result["ok"])
                self.assertEqual(result["rec"]["meta"]["role_state"], "completed")
                self.assertEqual(result["rec"]["summary"], "complete")
                self.assertNotIn("recovery", result["rec"]["meta"])
                self.assertEqual(result["rec"]["journal"]["depth"], 0)
        self.assertEqual(executed, [["one"], ["two"]])
        self.assertEqual(len(self.prompts), 2)
        self.assertEqual(self.prompts[-1].count("first observation"), 1)
        self.assertEqual(self.prompts[-1].count("second observation"), 1)
        self.assertIn("original goal", self.prompts[-1])

    async def test_large_list_does_not_reappear_when_a_later_batch_is_small(self):
        original = ("catalog entry " * 2500).ljust(40000, "x")
        self.results = [original] + [f"new observation {i}" for i in range(8)]
        calls = [self.direct(("exec", {} if i < 2 else dict(argv=[str(i)]))) for i in range(9)]
        await self.simulate(*calls, self.done("finished"))
        path = self.assert_workspace_copy(original, self.prompts[1])
        self.assertEqual(self.rec["sources"]["result/1/0"]["chars"], len(original))
        for index, prompt in enumerate(self.prompts[2:], 2):
            self.assertIn("original goal", prompt)
            self.assertNotIn("catalog entry", prompt)
            self.assertEqual(prompt.count("receipt 1/0"), 1)
            self.assertEqual(prompt.count(path), 1)
            for i in range(index-1):
                self.assertEqual(prompt.count(f"new observation {i}"), 1)
            self.assertEqual(self.rec["practices"][index]["result_sources"], [f"result/{index}/{index-1}"])
        page = await self.page(2, view="input", result=1, offset=34000, limit=200)
        self.assertEqual(page["text"], original[34000:34200])

    async def test_receipt_fits_alone_but_not_beside_task_and_schemas(self):
        self.limit = 16384
        self.schema_tokens = 5000
        task = self.rec["meta"]["request"] = "Keep this task visible. ".ljust(300, "a")
        self.results = ["x" * 36000]
        await self.simulate(self.direct(("exec", dict(argv=["sample"]))), self.done("finished"))
        self.assertIn(task, self.prompts[-1])
        self.assertIn("receipt 1/0", self.prompts[-1])
        self.assert_workspace_copy(self.results[0], self.prompts[-1])
        self.assertEqual(self.rec["practices"][-1]["window"]["removed"], 1)

    async def test_child_receipt_pressure_preserves_the_root_goal_and_paired_return(self):
        self.limit = 16384
        self.schema_tokens = 3100
        task = self.rec["meta"]["request"] = "Produce both files and publish them.".ljust(200, "a")
        self.results = [f"observation-{i} " + "x" * 4000 for i in range(36)]
        calls = [("exec", dict(argv=[str(i)])) for i in range(36)]
        await self.simulate(self.direct(*calls[:3]), self.todo("Create both requested files"),
                            self.direct(*calls[3:]), self.done("child report"), self.done("returned"))
        current = self.prompts[-1]
        self.assertIn(task, current)
        self.assertIn("child report", current)
        turn = self.rec["practices"][-1]
        mapping = turn["input_map"]["message_parts"]
        self.assertTrue(any(k.endswith(".tool") and any(p["kind"] == "done" for p in parts)
                            for k, parts in mapping.items()))
        self.assertGreater(turn["window"]["removed"], 0)
        raw = _execute.window.resolve(self.ctx, self.rec["sources"]["input/5"])
        self.assertNotIn("evicted_batches", turn["window"])
        for body in self.results[:3]:
            self.assertEqual(current.count(body), 1, "Paging child evidence must preserve the earlier fitting batch")
        for body in self.results[3:]:
            if body not in current:
                self.assert_workspace_copy(body, current)
        for index in range(36):
            self.assertEqual(raw.count(f"observation-{index} "), 1)

    async def test_truncated_call_retains_assignment_and_only_the_latest_rejection(self):
        self.limit = 16384
        self.schema_tokens = 5000
        task = self.rec["meta"]["request"] = "Original requirements. ".ljust(200, "a")
        calls = [self.direct(("exec", dict(argv=[str(i)]))) for i in range(19)]
        self.results = [f"Receipt {i} " + "x" * 620 for i in range(18)]
        self.results.append(dict(ok=False, error="Latest command did not run"))
        invalid = dict(finish="stop", content="")
        truncated = dict(finish="length", content="partial", usage=dict(completion_tokens=6999))
        await self.simulate(*calls[:2], invalid, *calls[2:], truncated, self.done("finished"))
        retry = self.rec["practices"][-1]
        self.assertEqual(retry["practice_id"], 22)
        self.assertGreaterEqual(retry["window"]["output_tokens"], retry["window"]["reserved"])
        self.assertEqual(retry["window"]["input_tokens"] + retry["window"]["output_tokens"], self.limit)
        self.assertFalse(retry["input_map"]["short_input"])
        message = self.prompts[-1]
        self.assertIn(task, message)
        self.assertIn("Latest command did not run", self.prompts[-2])
        header = prompt("user.result", position=len(calls), id="20/18", name="exec", status=prompt("receipt.failed"), target="")
        self.assertIn(header, self.prompts[-2])
        self.assertEqual(message.count("Latest command did not run"), 1)
        self.assertIn(header, message)
        self.assertNotIn(self.rec["practices"][2]["error"], message)
        reason = prompt("decision_text.practice", number=21, reason=prompt("diagnostics.length"))
        self.assertIn(prompt("user.rejection", number=21, reason=reason), message)
        self.assertEqual(retry["window"]["truncated_at"], truncated["usage"]["completion_tokens"])
        parts = [part for group in retry["input_map"]["message_parts"].values() for part in group]
        self.assertEqual(sum(p["length"] for p in parts), len(message))
        self.assertEqual([p["kind"] for p in parts],
                         ["input", "return_guide"] + ["result"] * len(calls) + ["diagnostic", "return_guide"])
        self.assertEqual([p["number"] for p in parts if p["kind"] == "return_guide"], [1, 22])
        self.assertEqual(message[parts[0]["length"]:parts[0]["length"] + parts[1]["length"]], self.entry_guide(1))
        self.assertTrue(message[-parts[-1]["length"]:].startswith("\n\n" + prompt("receipt.snapshot", number=22)))
        self.assertNotIn("memory_lookup", retry)
        self.assertNotIn(prompt("recall.memory_vector_error"), message)
        self.assertNotIn("result_sources", retry)
        restored = await self.page(21, view="input", result=1, limit=500)
        self.assertIn("Latest command did not run", restored["text"])

    async def test_optional_retry_space_does_not_displace_short_inputs(self):
        self.limit = 16384
        self.schema_tokens = 6400
        task = self.rec["meta"]["request"] = "Keep this exact assignment. ".ljust(350, "a")
        self.results = ["Latest result " + "x" * 620]
        truncated = dict(finish="length", content="partial", usage=dict(completion_tokens=6999))
        await self.simulate(self.direct(("exec", dict(argv=["sample"]))), truncated, self.done("finished"))
        retry = self.rec["practices"][-1]
        self.assertGreater(retry["window"]["output_tokens"], 6999)
        self.assertEqual(retry["window"]["removed"], 0)
        self.assertIn(task, self.prompts[-1])
        self.assertIn(self.results[0], self.prompts[-2])
        self.assertEqual(self.prompts[-1].count(self.results[0]), 1)
        self.assertIn(self.rec["practices"][-2]["error"], self.prompts[-1])

    async def test_long_rejected_arguments_retain_their_own_archive_range(self):
        previous = "Previous observation."
        self.results = [previous]
        large = "q" * 60000 + "tail"
        call = dict(type="function", function=dict(name="exec", arguments=dict(argv=[large])))
        truncated = dict(finish="length", tool_calls=[call], usage=dict(completion_tokens=3700))
        await self.simulate(self.direct(("exec", dict(argv=["sample"]))), truncated, self.done("finished"))
        retry = self.rec["practices"][-1]
        user = self.prompts[-1]
        self.assertIn("original goal", user)
        self.assertEqual(user.count(previous), 1)
        self.assertIn(previous, self.prompts[-2])
        self.assertIn(self.rec["practices"][-2]["error"], user)
        self.assertNotIn(large, user)
        self.assertIn(prompt("notice.submitted", number=2), user)
        parts = [part for group in retry["input_map"]["message_parts"].values() for part in group]
        self.assertEqual(len(user), sum(p["length"] for p in parts))
        pointer, = [p for p in parts if p["kind"] == "pointer"]
        self.assertTrue(pointer["original"]["submitted"])
        start = pointer["start"]
        raw = _execute.window.resolve(self.ctx, self.rec["sources"]["input/3"])
        self.assert_workspace_copy(raw[start:start + pointer["original"]["length"]], user)
        self.assertIn(large, raw[start:start + pointer["original"]["length"]])
        page = await self.page(3, view="input", offset=start, limit=200)
        self.assertEqual(page["text"], raw[start:start + 200])

    async def test_incremental_nested_return_and_restart(self):
        from .test_session_ownership import context
        from ai_new.modules.agent.todos.private import _journal
        with tempfile.TemporaryDirectory() as root:
            store = context(root)
            self.ctx.storage = store.storage
            self.structures = store.api.structures
            self.results = ["first observation", "second observation"]
            self.answers = iter([self.todo("child goal"), self.direct(("exec", {})), self.todo("nested goal"),
                                 self.done("private finding"), self.todo("next question"), self.direct(("exec", {})),
                                 self.done("second finding"), self.done("child report"), self.done("final")])
            owner = dict(module="agent/logs", path="sessions/offline.yaml")
            created = store.api.call("store.cas", dict(owner, expected=None, value=self.rec))
            self.assertTrue(created.get("written"), created)
            with (
                patch.object(_execute.practice, "available", return_value={"exec": dict(name="exec", desc="Run", params=[dict(name="argv", type="list", items=dict(type="string"))])}),
                patch.object(_execute, "initial_notes", return_value=[]),
                patch.object(_execute, "ticket", self.snapshot_ticket),
                patch.object(_execute, "demand"),
                patch.object(_execute, "invoke", side_effect=self.results),
            ):
                result = await _execute.run_serial(self.ctx, dict(path=owner["path"], ticket_path="ticket"),
                                                   self.rec, {})
            saved = store.api.call("store.read", owner)["value"]
            self.assertEqual(saved, result["rec"])
            self.assertNotIn("recovery", saved["meta"])
            self.assertNotIn("practices", saved)
            self.assertEqual(saved["journal"]["depth"], 0)
            expanded = _journal.Session(store, saved)
            self.assertEqual(expanded.log.read("delivery", expanded["messages"][-1]["delivery_ref"])[str(expanded["messages"][-1]["delivery_ref"])]["content"], "final")
            self.assertEqual(len(list(expanded["practices"])), 9)
            for number, prompt in enumerate(self.prompts, 1):
                wire = json.loads(self.files[f"wire/offline/practice-{number}.jsonl"])["wire"]
                request = json.loads(wire["request"])
                self.assertTrue(request["tools"])
                self.assertEqual("".join(m["content"] or "" for m in request["messages"][1:]), prompt)
            self.assertEqual(json.loads(wire["response"]), native_reply("final"))
            from ai_new.modules.agent.todos.private import _replay
            ticket = dict(id="T", pm="offline", project="P")
            with (patch.object(_replay, "bound_session", return_value=dict(ticket=ticket, value=dict(saved))),
                  patch.object(_replay.window, "call", return_value={}),
                  patch.object(_replay.window, "resolve", return_value="{}")):
                detail = _replay.replay(store, dict(id="T", number=9, pair=True))["detail"]
                self.assertEqual(detail["delivery"]["output"], "final")
            self.assertEqual(saved["summary"], "final")
            self.rec = _journal.Session(store, saved)
            with patch.object(_journal.Practices, "__iter__", side_effect=AssertionError("full scan")):
                page = await self.page(3, result=1)
                self.assertEqual(page["text"], self.results[0])

        root, before_child, child, nested, resumed, before_other, other, last, final = self.prompts
        self.assertNotIn(root, child)
        self.assertIn("child goal", before_child)
        self.assertIn("next question", before_other)
        self.assertNotIn("child goal", nested)
        self.assertIn("private finding", resumed)
        self.assertIn("second observation", other)
        self.assertIn("first observation", child)
        self.assertEqual(resumed.count("first observation"), 1)
        self.assertEqual(last.count("first observation"), 1)
        self.assertEqual(last.count("private finding"), 1)
        self.assertNotIn("first observation", before_other)
        self.assertNotIn("private finding", before_other)
        self.assertLess(last.index("first observation"), last.index("private finding"))
        self.assertLess(last.index("private finding"), last.index("second finding"))
        self.assertEqual(last.count("second finding"), 1)
        self.assertIn("child report", final)
        self.assertNotIn("private finding", final)

    async def test_fifo_and_numbered_recall(self):
        self.results = ["early" * 2400, "recent"]
        self.limit = 4096
        await self.simulate(self.todo("read"), self.direct(("exec", {"argv": ["first"]}), ("exec", {"argv": ["second"]})), self.done("child report"), self.done("end"))
        self.assertIn("recent", self.prompts[2])
        self.assertNotIn("early" * 100, self.prompts[2])
        content, offset = "", 0
        while offset is not None:
            page = await self.page(3, result=1, offset=offset, limit=500)
            content += page["text"]
            if page["next_offset"] is not None:
                self.assertGreater(page["next_offset"], offset)
                self.assertLessEqual(page["next_offset"], len(self.results[0]))
            offset = page["next_offset"]
        self.assertEqual(content, self.results[0])
        self.assertEqual((await self.page(4, view="input"))["previous_in_frame"], 1)
        self.assertIn("child report", (await self.page(1, view="output"))["text"])

    async def test_large_return_stays_readable_by_caller_number(self):
        self.limit = 4096
        await self.simulate(self.todo("child"), self.done("X" * 16000 + "tail"), self.done("final"))
        self.assertIn("original goal", self.prompts[-1])
        copy, = self.excerpts.values()
        self.assertIn("X" * 16000 + "tail", copy)
        self.assert_workspace_copy(copy, self.prompts[-1])
        self.assertNotIn("tail", self.prompts[-1])
        self.assertIn("tail", (await self.page(1, view="output", offset=15900))["text"])

    async def test_local_window_and_queued_correction(self):
        self.exact = False
        self.results = ["first" * 13000]
        self.rec["messages"].append(dict(kind="human", content="updated requirement"))
        await self.simulate(self.todo("child"), self.direct(("exec", {})), self.done("child report"),
                            self.done("original response"), self.done("updated response"))
        window = self.rec["practices"][2]["window"]
        self.assertFalse(window["exact"])
        self.assertEqual(window["capacity"], 16384)
        self.assertEqual(window["removed"], 1)
        self.assertNotIn("first" * 200, self.prompts[2])
        self.assertIn("child report", self.prompts[3])
        self.assertEqual(self.rec["practices"][4]["memory_lookup"]["state"], "no_new_text")
        self.assertEqual(self.prompts[4], prompt("user.input", origin=prompt("user.root"), text="updated requirement")
                         + "\n\n" + prompt("recall.memory_vector_error") + self.entry_guide(5))

    async def test_oversize_input_and_new_root(self):
        self.rec["meta"]["request"] = "input" * 7000 + "end"
        await self.simulate(self.done("first"))
        self.assert_assignment_copy(self.rec["meta"]["request"], self.prompts[0])
        self.assertNotIn("input" * 100, self.prompts[0])
        self.rec["messages"].append(dict(kind="human", content="new goal"))
        await self.simulate(self.done("second"))
        self.assertEqual(self.rec["practices"][1]["memory_lookup"]["state"], "no_new_text")
        self.assertEqual(self.prompts[1], prompt("user.input", origin=prompt("user.root"), text="new goal")
                         + "\n\n" + prompt("recall.memory_vector_error") + self.entry_guide(2))
        self.assertIn("end", (await self.page(1, view="input", offset=34900))["text"])

    async def test_current_long_input_survives_page_changes_and_correction(self):
        first, last = "Read the designated records.", "Return the requested fields in order."
        task = first + "\n" + "record\n"*9000 + last
        edge = _execute.window.policy.context.assignment_edge_chars
        self.rec["meta"]["request"] = task
        pages = ("previous page", "", "new page")
        self.results = [json.dumps(dict(number=n, view="input", offset=n, text=page))
                        for n, page in enumerate(pages, 1)]
        calls = [self.direct(("memory", dict(action="read", number=n, view="input", offset=n)))
                 for n in range(1, len(pages) + 1)]
        with patch.object(_execute.recall, "active_memory", wraps=_execute.recall.active_memory) as lookup:
            await self.simulate(*calls, dict(finish="stop", content=""), self.done("final"))
        excerpt = task[:edge] + "\n" + task[-edge:]
        self.assertEqual(len(self.prompts), len(calls) + 2)
        self.assertEqual([call.args[3] for call in lookup.await_args_list], [excerpt])
        for index, message in enumerate(self.prompts):
            self.assertIn(task[:edge], message)
            self.assertIn(task[-edge:], message)
            self.assert_assignment_copy(task, message)
            parts = self.rec["practices"][index]["input_map"]["parts"]
            assignment, = [part for part in parts if part["kind"] == "input"]
            self.assertEqual(assignment["source_number"], 1)
            self.assertNotIn("record\n"*100, message)
            for number, result in enumerate(self.results, 1):
                self.assertEqual(message.count(result), int(index >= number))
            raw = _execute.window.resolve(self.ctx, self.rec["sources"][f"input/{index+1}"])
            self.assertTrue(raw.startswith(task))

    async def test_archived_child_uses_its_own_source_on_resume(self):
        child = dict(goal="Find the issue.", context="Long context\n"*4000,
                     constraints="Keep the source intact.", expected_output="Give the location.")
        self.results = ["child receipt"]
        await self.simulate(dict(todos=[child]), self.direct(("exec", {})),
                            self.done("child reply"), self.done("parent reply"))
        issued, = self.rec["practices"][0]["messages"][0]["tool_calls"]
        self.assertEqual(issued["function"], dict(name="todo", arguments=child))
        for index, message in enumerate(self.prompts[1:3], 1):
            self.assert_assignment_copy(prompt("user.brief", **child), message)
            parts = self.rec["practices"][index]["input_map"]["parts"]
            assignment, = [part for part in parts if part["kind"] == "input"]
            self.assertEqual(assignment["source_number"], 2)
            self.assertIn(child["goal"], message)
            self.assertIn(child["constraints"], message)
            self.assertIn(child["expected_output"], message)
            self.assertNotIn("original goal", message)
        self.assertIn("child receipt", self.prompts[2])
        self.assertIn("original goal", self.prompts[3])

    async def test_delegated_memory_returns_receipts_and_reply_to_caller(self):
        invoke = _execute.invoke
        outputs = {"memory": "private excerpt", "exec": "private observation"}

        async def run(ctx, rec, frame, session, item, invocation):
            if item["name"] == "means":
                return await invoke(ctx, rec, frame, session, item, invocation)
            return outputs[item["name"]]

        self.results = run
        method = dict(id="fixture", source="user", method="reranked", revision="1",
                      tools=["memory"], overview="Review past entries.")
        load_memory = self.direct(("means", dict(collection="tools", query="memory")))
        await self.simulate(self.todo("read"), load_memory, self.direct(("memory", dict(action="search", query="goal")), ("exec", {})),
                            self.done("memory answer"), self.done("final"), notes=[method])
        _, discovery, reading, child, parent = self.rec["practices"]
        self.assertIn("memory", discovery["offered"])
        self.assertIn(dict(kind="direct"), discovery["tool_sources"]["memory"])
        self.assertEqual(discovery["tool_sources"]["memory"], [dict(kind="direct")])
        self.assertEqual(discovery["input_map"]["state"]["checklist_choices"],
                         [dict(index=1, id=method["id"], revision=method["revision"])])
        lookup, = discovery["observations"].values()
        self.assertEqual((lookup["operation"], lookup["ok"], lookup["offered"]), ("means.tools", True, ["memory"]))
        self.assertIn("exact ID · memory", self.prompts[2])
        self.assertIn("memory", reading["offered"])
        self.assertIn("lookup", [source["kind"] for source in reading["tool_sources"]["memory"]])
        self.assertEqual([row["name"] for row in reading["observations"].values()], ["memory", "exec"])
        memory, _ = reading["observations"].values()
        self.assertIn("memory", child["offered"])
        for recipient in (child, parent):
            self.assertIn("memory", recipient["offered"])
            self.assertIn(dict(kind="direct"), recipient["tool_sources"]["memory"])
            self.assertIn(dict(kind="memory_search", operation="memory.search", number=reading["practice_id"],
                               invocation=memory["invocation"]), recipient["tool_sources"]["memory"])
            self.assertFalse(any(s["kind"] == "lookup" for s in recipient["tool_sources"]["memory"]))
        for value in outputs.values():
            self.assertNotIn(value, self.prompts[1])
            self.assertNotIn(value, self.prompts[2])
            self.assertIn(value, self.prompts[3])
            self.assertIn(value, self.prompts[4])
        self.assertNotIn("original goal", self.prompts[3])
        self.assertIn("memory answer", self.prompts[4])

    async def test_window_too_small_keeps_saved_result(self):
        def shrink(*args):
            self.limit = 10
            return "returned once"
        self.results = shrink
        await self.simulate(self.todo("read"), self.direct(("exec", {})), blocked=True)
        self.assertEqual(len(self.prompts), 2)
        self.assertIn("window", self.rec["meta"]["recovery"])
        ref = self.rec["sources"]["result/2/0/0"]
        self.assertEqual(_execute.window.resolve(self.ctx, ref), "returned once")
        self.assertEqual(len(self.rec["practices"]), 2)
