"""Compare the actual ticket entry points with scripted decisions and private temporary storage."""
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import hashlib
import json
import shutil
import sqlite3
import threading

import yaml

from hive_policy import policy
from _prompt_fixture import assignment, load
from test_ticket_path import TicketFixture, scripted_tools
from ai_new.modules.agent.todos.private import _checkpoint, _contract, _execute, _runner


class TicketExecution(TicketFixture):
    @contextmanager
    def workers(self, runtime, owners, barrier=None):
        from ai_new.modules.agent.nodes.private import _core
        completed = {}
        run = runtime._run_demand
        lease_errors = []
        acquired = {}
        write = _core._cas_doc

        def same_holder(first, second):
            return bool(first and second and all(first.get(k) == second.get(k)
                        for k in ("owner", "node", "epoch", "token", "project", "ticket")))

        def observe(ctx, path, before, value):
            result = write(ctx, path, before, value)
            owner = value.get("owner")
            if result.get("ok"):
                if owner in owners and value["state"] == "held" and (not before or before["state"] != "held"):
                    if owner in acquired:
                        lease_errors.append((path, "unexpected reacquisition"))
                    acquired[owner] = value
            elif not (result.get("conflict") and owner in owners and same_holder(before, value)
                      and same_holder(value, result.get("current"))):
                # CAS can race a heartbeat during release. Never print a lease token.
                lease_errors.append((path, result.get("code")))
            return result

        def record(demand, data):
            try:
                result = run(demand, data)
                completed[data["id"]] = (demand, result)
                return result
            finally:
                if barrier is not None:
                    barrier.abort()

        with patch.object(_core, "_cas_doc", observe), patch.object(runtime, "_run_demand", record):
            yield
            # Keep admission open while sessions enqueue their last private index pages.
            # Waiting tickets share an embedding lane and may have no future of their own.
            while True:
                with runtime._lock:
                    pending = [f for f in runtime._runs.values() if not f.done()]
                    if not pending:
                        pending = [job["future"] for job in runtime._index_busy.values()]
                    if not pending:
                        self.assertFalse(runtime._indexing, "Private index pages were left without a worker")
                        break
                for future in pending:
                    future.result(timeout=policy.acceptance.join_seconds)
        self.assertFalse(lease_errors, lease_errors)
        self.assertEqual(set(acquired), set(owners), "Each worker must acquire its own execution lease")
        for owner, held in acquired.items():
            released = _core._read_doc(runtime.ctx, _core._lease_path(owner))
            self.assertTrue(same_holder(held, released) and released["state"] == "released",
                            f"{owner} did not release the original lease after execution")
            self.assertFalse(runtime.ctx.cluster.owns(owner, held["token"]), owner)
        self.assertEqual(set(completed), set(owners), "Missing result from a dispatched worker")
        for owner, (demand, result) in completed.items():
            self.assertEqual(demand, "ticket-run")
            self.assertTrue(result.get("ok"), (owner, result.get("result")))
            self.assertNotIn("skipped", result["result"], (owner, result["result"].get("skipped")))
            saved = result["result"]["rec"]
            self.assertEqual((saved["id"], saved["meta"]["role_state"]), (owner, "completed"),
                             saved["meta"].get("recovery"))

    def setUp(self):
        super().setUp()
        self.ctx.cfg["llm"]["profiles"]["pc"].update(model="fixture",
                                                      context_length=policy.defaults.llm.context_length)

    def check_collection(self, messages, delivery, run, failed):
        first, after, second, root = messages
        self.assertIn("What does the first source say?", str(first))
        self.assertNotIn("Does the second source agree?", str(first))
        self.assertNotIn("Inspect the first source.", str(messages))
        self.assertNotIn("Inspect the second source.", str(messages))
        self.assertEqual(after[-2]["tool_calls"][0]["function"], failed)
        self.assertEqual(after[-1]["tool_call_id"], after[-2]["tool_calls"][0]["id"])
        self.assertIn("memory failed", after[-1]["content"])
        self.assertIn("Does the second source agree?", str(second))
        self.assertIn("first observation", str(second))
        self.assertNotIn("second observation", str(second))
        failure = after[-1]["content"].splitlines()[-1]
        self.assertNotIn(failure, str(second[-1]["content"]), "Sibling receives authored replies only")
        issued, one, two = root[-3:]
        self.assertEqual([item["function"] for item in issued["tool_calls"]], run)
        self.assertEqual([c["id"] for c in issued["tool_calls"]], [one["tool_call_id"], two["tool_call_id"]])
        self.assertEqual([one["role"], two["role"]], ["tool", "tool"])
        self.assertIn("first observation", one["content"], "Two Todo replies returned out of order")
        self.assertIn("second observation", two["content"])
        self.assertIn(failure, one["content"])
        self.assertEqual(delivery["content"], "collected")
        self.assertEqual([(e["name"], e["state"]) for e in delivery["evidence"]["events"]],
                         [("memory.conversation", "failed")])

    def test_missing_historical_rows_cannot_use_the_current_revision(self):
        # Current admission can still validate its anchors. Only the selected
        # earlier revision has lost the evidence required by a private fork.
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="First source")
        tid, owner = ticket["id"], ticket["pm"]
        self.steps = iter(["first reply", "second reply"])
        self.run_ticket(owner)
        self.invoke("ticket-note", id=tid, text="Added after the first decision")
        self.invoke("ticket-message", id=tid, text="Second source")
        head = self.run_ticket(owner)
        log = self.ctx.storage.journal("agent/logs", head["journal"])
        revision = log.read("decision", 1)["1"]["journal"]["revision"]
        current = self.invoke("ticket-replay", id=tid)
        source = dict(id=tid, number=1, exchange=0)
        with closing(sqlite3.connect(log.path)) as db:
            for bucket, key in (("decision", "1"), ("ticket", "state")):
                with self.subTest(bucket=bucket):
                    # Move the original row outside its published namespace.
                    with db:
                        moved = db.execute("UPDATE rows SET bucket='detached' WHERE bucket=? AND name=? AND rev<=?",
                                           (bucket, key, revision))
                        self.assertGreater(moved.rowcount, 0)
                    try:
                        self.assertEqual(self.invoke("ticket-replay", id=tid), current)
                        before = log.path.read_bytes()
                        self.steps = iter(["unexpected submission"])
                        for rebuild in (False, True):
                            rejected = self.ctx.runtime._run_demand("ticket-fork", dict(source, rebuild=rebuild))
                            self.assertFalse(rejected.get("ok"),
                                             f"Fork accepted missing {bucket} at revision {revision}, rebuild={rebuild}")
                            issue = rejected["result"]
                            self.assertEqual((issue["code"], issue["status"]), ("invalid_fork", 409))
                            self.assertIn(bucket, issue["error"])
                            self.assertIn(str(revision), issue["error"])
                            self.assertEqual(len(self.requests), 2)
                            self.assertFalse(self.ctx.forks.waiting)
                        self.assertEqual(log.path.read_bytes(), before)
                    finally:
                        with db:
                            db.execute("UPDATE rows SET bucket=? WHERE bucket='detached'", (bucket,))
        self.steps = iter(["first private reply"])
        restored = self.invoke("ticket-fork", **source)
        self.assertEqual((restored["revision"], restored["output"]), (revision, "first private reply"))
        self.assertEqual(self.invoke("ticket-replay", id=tid), current)

    def test_one_revision_through_run_recovery_and_forks(self):
        # Observe the actual producer and consumer on every entry. A syntactically
        # present call in a dead branch cannot satisfy this check.
        admitted, exchanges = [], []
        open_session, submit = _checkpoint.open_session, _contract.run

        def observe_session(*args, **kwargs):
            rec, answer = open_session(*args, **kwargs)
            admitted.append(rec)
            return rec, answer

        async def observe_demand(name, inputs):
            result = await submit(name, inputs)
            if name == "todo-infer":
                exchanges.append((inputs, result))
            return result

        self.enterContext(patch.object(_checkpoint, "open_session", observe_session))
        self.enterContext(patch.object(_contract, "run", observe_demand))
        runner = self.enterContext(patch.object(_runner, "run", wraps=_runner.run))
        consumer = self.enterContext(patch.object(_execute, "interpret", wraps=_execute.interpret))
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Inspect both sources.")
        tid, owner = ticket["id"], ticket["pm"]
        run = [dict(name="todo", arguments=assignment("What does the first source say?")),
               dict(name="todo", arguments=dict(assignment("Does the second source agree?"), receive=[1]))]
        failed = dict(name="memory", arguments=dict(action="conversation", turns=[99]))
        replies = [dict(here=[failed]), "first observation", "second observation", "collected"]
        snapshot = Path(self.enterContext(TemporaryDirectory()))

        async def capture(ctx, payload):
            # The journal writer has published this decision and has no further writes
            # until the provider returns. Copy only this temporary owner's durable data.
            if not payload.get("local_only") and len(self.turn_messages) == 1:
                for module in ("logs", "projects", "tickets"):
                    shutil.copytree(self.directory / "agent" / module, snapshot / module,
                                    ignore=shutil.ignore_patterns("*.lock"))
            return await self.fake_chat(ctx, payload)

        self.ctx.api.substitute("llm.chat", capture)
        self.steps = iter([dict(here=run), *replies])
        head = self.run_ticket(owner)
        live = self.invoke("ticket-replay", id=tid)
        self.check_collection(self.turn_messages[1:], live["messages"][-1], run, failed)
        log = self.ctx.storage.journal("agent/logs", head["journal"])
        decision = log.read("decision", 2)["2"]
        revision = decision["journal"]["revision"]
        self.assertEqual(log.first_revision("practice", 2), revision + 1)
        source = dict(id=tid, number=2, exchange=0)
        for rebuild in (False, True):
            with self.subTest(rebuild=rebuild):
                self.steps = iter(replies)
                rows = []
                for _ in replies:
                    options = dict(cursor=rows[-1]["cursor"]) if rows else dict(rebuild=rebuild)
                    rows.append(self.invoke("ticket-fork", **source, **options))
                self.assertEqual([row["state"] for row in rows], ["ready", "ready", "ready", "returned"])
                self.assertEqual({row["revision"] for row in rows}, {revision})
                submitted = [row["request"]["messages"] for row in rows]
                self.assertEqual(submitted, self.turn_messages[-len(rows):])
                if not rebuild:
                    self.assertEqual(submitted[0], self.turn_messages[1])
                self.check_collection(submitted, rows[-1]["delivery"], run, failed)
                self.assertEqual(rows[-1]["delivery"]["evidence"]["events"],
                                 live["messages"][-1]["evidence"]["events"])
                self.assertEqual([len(row["receipts"]) for row in rows], [1, 0, 0, 0])
                for index, operation, success in ((0, failed, False),):
                    receipt, = rows[index]["receipts"]
                    self.assertIs(receipt["ok"], success)
                    self.assertEqual(receipt["arguments"], operation["arguments"])
                    self.assertIn(receipt["text"], submitted[index + 1][-1]["content"])
                self.assertEqual(self.invoke("ticket-replay", id=tid), live)

        # Start another storage root at the captured wait. Recovery must dispatch
        # the original worker with its own lease and resubmit only the pending request.
        self.stop_heartbeat()
        restarted = type(self)(self._testMethodName)
        self.addCleanup(restarted.doCleanups)
        restarted.setUp()
        restarted.addCleanup(restarted.ctx.runtime.shutdown)
        shutil.copytree(snapshot, restarted.directory / "agent", dirs_exist_ok=True)
        wait = restarted.ctx.api.call("tickets.journal", dict(id=owner))["value"]
        self.assertEqual(wait["journal"], decision["journal"])
        self.assertEqual(wait["in_flight"], decision["turn"])
        restarted.steps = iter(replies)
        runtime = restarted.ctx.runtime
        runtime.dispatch = type(runtime).dispatch.__get__(runtime)
        with self.workers(runtime, [owner]):
            plan = restarted.invoke("ticket-recover")
            self.assertEqual((plan["resumed"], plan["issues"]), ([owner], []))
        restarted.check_script()
        after = restarted.invoke("ticket-replay", id=tid)
        self.assertEqual([turn["status"] for turn in after["turns"]],
                         ["done", "interrupted", "done", "done", "done", "done"])
        retried = restarted.invoke("ticket-replay", id=tid, number=3, pair=True)["detail"]
        self.assertEqual(retried["origins"]["state"]["event"], "resume_request")
        self.assertEqual(retried["input"]["messages"], restarted.turn_messages[0])
        self.check_collection(restarted.turn_messages, after["messages"][-1], run, failed)
        self.assertEqual(len(admitted), 4, "Each entry must open its own validated session once")
        direct, recorded, rebuilt, recovered = admitted
        entered = [direct, *([recorded] * len(replies)), *([rebuilt] * len(replies)), recovered]
        self.assertEqual(runner.await_count, len(entered))
        for index, (call, rec) in enumerate(zip(runner.await_args_list, entered, strict=True)):
            self.assertTrue(call.args[1] is rec, f"Runner entry {index} discarded its validated session")
        submitted = self.turn_messages + restarted.turn_messages
        self.assertEqual((len(exchanges), consumer.call_count), (len(submitted), len(submitted)))
        for index, (messages, (request, result), call) in enumerate(
                zip(submitted, exchanges, consumer.call_args_list, strict=True)):
            self.assertEqual(messages, request["messages"], f"todo-infer request {index}")
            self.assertTrue(call.args[3] is result and call.args[4] is request,
                            f"Decision {index} replaced the todo-infer request or response before interpretation")

    @scripted_tools("publish", "ticket_read_doc")
    def test_overlapping_tickets_keep_source_receipts_and_delivery_private(self):
        self.invoke("projects-create", name="shared")
        markers = ("private-alder-417", "private-copper-829")
        tickets, files, plans, submitted = {}, {}, {}, {}
        name = "source.txt"
        publish = dict(name="publish", arguments=dict(path=name))
        read = dict(name="ticket_read_doc", arguments=dict(action="read", path=name))
        original = dict(name="memory", arguments=dict(action="read", number=1, view="output", part="1/1"))
        for marker in markers:
            ticket = self.invoke("ticket-create", project="shared", goal="Read and publish the private file.")
            owner = ticket["pm"]
            tickets[owner] = ticket["id"]
            workspace = self.ctx.api.call("projects.workspace", dict(id="shared", ticket=ticket["id"]))
            path = Path(workspace["cwd"]) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(marker, encoding="utf8")
            files[owner] = path
            submitted[owner] = []
            plans[owner] = iter([dict(here=[publish, read]), dict(here=[original]), marker, "verified " + marker])
        self.assertEqual(len({path.resolve() for path in files.values()}), len(markers))
        runtime = self.ctx.runtime
        arrived = {}
        barrier = threading.Barrier(len(tickets), timeout=policy.defaults.runtime.future_timeout)
        lock = threading.Lock()

        async def respond(ctx, payload):
            if payload.get("local_only"):
                return await self.fake_chat(ctx, payload)
            owner = payload["cancel"]["id"]
            requests = submitted[owner]
            if len(requests) == 1:
                arrived[owner] = set(runtime.active_keys())
                barrier.wait()
            # The fixture has a single scripted provider. Keep selection and
            # recording of this synchronous reply atomic across worker threads.
            with lock:
                self.steps = plans[owner]
                requests.append(payload["messages"])
                return await self.fake_chat(ctx, payload)

        self.ctx.api.substitute("llm.chat", respond)
        with self.workers(runtime, tickets, barrier):
            for wakeup in runtime.dispatch.call_args_list:
                result = type(runtime).dispatch(runtime, *wakeup.args)
                self.assertIn(result["status"], {"queued", "running"}, result)
        self.check_script()
        self.assertEqual(arrived, {owner: set(tickets) for owner in tickets})
        # Independent receipts precede the reply when every fixture vector ties.
        # Exercise the last selector positions without changing the vector ranking.
        choose = self.select_candidates
        self.select_candidates = lambda kind, numbers: (
            numbers[-policy.recall.automatic_memory:] if kind == "memory" else choose(kind, numbers))
        for owner, marker in zip(tickets, markers, strict=True):
            tid = tickets[owner]
            with self.subTest(ticket=tid):
                other, = set(markers) - {marker}
                self.assertEqual(files[owner].read_text(encoding="utf8"), marker)
                self.assertEqual(len(submitted[owner]), 3)
                self.assertNotIn(marker, str(submitted[owner][0]))
                self.assertIn(marker, submitted[owner][1][-1]["content"])
                self.assertIn(marker, submitted[owner][2][-1]["content"])
                delivery = self.invoke("ticket-replay", id=tid)["messages"][-1]
                self.assertEqual((delivery["content"], delivery["files"]), (marker, [name]))
                digest = hashlib.sha256(marker.encode()).hexdigest()
                observed, = delivery["evidence"]["workspace"]["files"]
                self.assertEqual((observed["path"], observed["sha256"]), (name, digest))
                attachment = self.invoke("ticket-download", id=tid, path=name)
                self.assertEqual(bytes.fromhex(attachment["hex"]), marker.encode())
                actions = []
                for number in (1, 2):
                    detail = self.invoke("ticket-replay", id=tid, number=number, pair=True)["detail"]
                    self.assertEqual(detail["input"]["messages"], submitted[owner][number - 1])
                    actions.extend(detail["observations"].values())
                self.assertEqual([(r["name"], r["ok"]) for r in actions],
                                 [("publish", True), ("ticket_read_doc", True), ("memory", True)])
                self.assertEqual(json.loads(actions[1]["output"])["text"], marker)
                self.assertEqual(json.loads(actions[2]["output"])["text"], actions[1]["output"])
                self.steps = plans[owner]
                self.invoke("ticket-message", id=tid, text="Recall the earlier reply.")
                self.run_ticket(owner)
                detail = self.invoke("ticket-replay", id=tid, number=4, pair=True)["detail"]
                audit = detail["memory_lookup"]
                self.assertEqual(audit["query"], "Recall the earlier reply.")
                expected = [(1, "user_input"), (1, "1/0"), (1, "1/1"), (1, "submitted.1"), (3, "model_output")]
                # The read receipt already includes its arguments. Its duplicate keeps
                # a vector rank but consumes no selector position.
                self.assertEqual([(r["rank"], r.get("position"), r["number"], r["part"], r.get("excluded"))
                                  for r in audit["candidates"]],
                                 [(1, 1, 1, "user_input", None), (2, 2, 1, "1/0", None), (3, 3, 1, "1/1", None),
                                  (4, 4, 1, "submitted.1", None), (5, None, 1, "submitted.2", "duplicate"),
                                  (6, 5, 3, "model_output", None)])
                selector = audit["rerank"]
                message, = selector["request"]["messages"]
                offered = [json.loads(line) for line in message["content"].splitlines() if line.startswith('{"number":')]
                self.assertEqual([(row["number"], row["practice"]) for row in offered],
                                 [(i, n) for i, (n, _) in enumerate(expected, 1)])
                self.assertIn(marker, offered[2]["description"])
                self.assertEqual(json.loads(offered[3]["description"]), publish)
                self.assertEqual((offered[4]["origin"], offered[4]["description"]), ("model_output", marker))
                selected = list(range(1, len(expected) + 1))[-policy.recall.automatic_memory:]
                self.assertEqual(json.loads(selector["response"])["selected"], selected)
                self.assertEqual([(r["position"], r["number"], r["part"]) for r in audit["shown"]],
                                 [(i, *expected[i - 1]) for i in selected])
                self.assertIn(3, [item["number"] for item in audit["shown"]])
                self.assertEqual(detail["input"]["messages"], submitted[owner][-1])
                self.assertIn(marker, str(submitted[owner][-1]))
                replay = self.invoke("ticket-replay", id=tid)
                self.assertEqual(replay["messages"][-1]["content"], "verified " + marker)
                self.assertNotIn(other, str((submitted[owner], detail, actions, replay)))
