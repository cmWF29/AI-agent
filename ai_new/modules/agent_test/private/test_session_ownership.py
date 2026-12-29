"""Exercise ticket ownership without starting Hive or calling a model."""

from hive_policy import policy
import asyncio
from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import yaml

from ai_new.modules.agent.tickets.private import _journal as owner
from ai_new.modules.agent.todos.private import _execute, _journal
from ai_new.modules.agent.nodes.private import _core as nodes_core
from ai_new.modules.agent_common.codec.private import _codec
from ai_new.modules.agent_common.api.private._errors import ApiError
from ai_new.modules.agent_common.api.private._structures import Structures
from ai_new.modules.agent.todos.private import _frames
from ai_new.modules.agent_common.demand_engine.private import _effects
from ai_new.modules.agent_common.runtime.private._core import Runtime
from ai_new.modules.agent_common.store.private import _panel


SID = "pm-12"
PATH = "s/pm-12.yaml"
REQUEST = {"id": SID, "path": PATH, "execution": yaml.safe_load((Path(__file__).resolve().parents[2] / "agent/todos/data/execution.yaml").read_text("utf-8")),
           "prompts": yaml.safe_load((Path(__file__).resolve().parents[2] / "agent/todos/data/prompts.yaml").read_text("utf-8"))}


def context(root):
    ctx = SimpleNamespace(demand_engine=Mock(), data_root=Path(root), codec=_codec, clock=SimpleNamespace(iso_value=str),
                          ApiError=ApiError)
    ctx.storage = _panel.Storage(ctx)
    defaults = Path(__file__).resolve().parents[2] / "agent_common/config/data/config.default.yaml"
    cfg = yaml.safe_load(defaults.read_text("utf-8"))
    ctx.cfg = dict(sessions=cfg["sessions"], tickets=cfg["tickets"], logs=dict(paths=dict(session="s/{id}.yaml")))
    ticket = dict(id="12", project="demo", pm=SID, status="running", title="Work", created=1,
                  updated=1, history=[dict(event="created")], meta={})
    _panel._route_cas(ctx, dict(module="agent/tickets", path="ticket.yaml", expected=None, value=ticket))
    runtime = ctx.runtime = Runtime(ctx)
    runtime.dispatch = Mock(return_value={"ok": True, "status": "running"})

    def call(name, payload, caller=None):
        routes = {
            "store.glob": _panel._route_glob,
            "store.read": _panel._route_read,
            "store.cas": _panel._route_cas,
            "store.checkpoint_available": _panel._route_checkpoint_available,
            "tickets.journal": owner.read,
            "tickets.record_path": lambda *_: {"path": "ticket.yaml"},
            "clock.now": lambda *_: {"ts": 10000},
            "clock.since": lambda *_: {"seconds": 9999},
        }
        return routes[name](ctx, payload)

    schema = Path(__file__).resolve().parents[2] / "agent_common/api/data/structures.yaml"
    ctx.api = SimpleNamespace(call=call, structures=Structures(yaml.safe_load(schema.read_text("utf-8")), {}))
    return ctx


def cluster_context(root, ident, port):
    clock = [1000.0]
    ctx = SimpleNamespace(data_root=Path(root), codec=_codec, clock=SimpleNamespace(iso_value=str),
                          cfg={"server": {"host": "127.0.0.1", "port": port},
                               "nodes": {"id": ident, "name": ident}})
    ctx.storage = _panel.Storage(ctx)
    runtime = Mock()
    runtime.active_keys.return_value = set()
    runtime.model_activity.return_value = {"queued_runs": 0, "inference": 0, "embeddings": 0}
    ctx.runtime = runtime

    def call(name, payload, caller=None):
        routes = {
            "store.glob": _panel._route_glob,
            "store.read": _panel._route_read,
            "store.cas": _panel._route_cas,
            "store.remove": _panel._route_remove,
            "clock.now": lambda *_: {"ts": clock[0]},
            "codec.nonce": lambda *_: _codec.nonce(),
            "config.get": lambda *_: {"value": {}},
        }
        return routes[name](ctx, payload) or {}

    ctx.api = SimpleNamespace(call=call)
    ctx.cluster = nodes_core.Cluster(ctx, nodes_core.local_config(ctx))
    ctx.cluster._clock = clock
    return ctx


def hold_ticket(root):
    async def wait_for_exit(*args):
        print("owned", flush=True)
        sys.stdin.readline()

    with patch.object(_execute, "ticket", return_value=("test", dict(meta={}))), patch.object(_execute, "run_serial", wait_for_exit):
        asyncio.run(_execute.run_ticket(context(root), REQUEST))


class ClusterNodeTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = directory.name
        self.a = cluster_context(self.root, "node-a", 9001)
        self.b = cluster_context(self.root, "node-b", 9002)

    def advance(self, seconds):
        for ctx in (self.a, self.b):
            ctx.cluster._clock[0] += seconds

    def test_heartbeat_between_inspection_and_remove_preserves_active_node(self):
        self.a.cluster.register()
        self.b.cluster.register()
        self.advance(nodes_core.policy.nodes.ttl_seconds + 1)
        original = self.a.api.call
        removes = []

        def race(name, payload, caller=None):
            if name == "store.remove":
                removes.append(payload)
                self.b.cluster.heartbeat_once()
            return original(name, payload, caller=caller)

        with patch.object(self.a.api, "call", race):
            result = self.a.cluster.control(dict(id="node-b", action="remove"))
        self.assertEqual(len(removes), 1)
        self.assertEqual(result.get("code"), "node_active", result)
        present = {row["id"]: row for row in self.a.cluster.list_nodes()["nodes"]}
        self.assertEqual(present["node-b"]["state"], "online")

    def test_registration_heartbeat_and_membership_controls(self):
        self.a.cluster.register()
        self.b.cluster.register()
        listed = self.a.cluster.list_nodes()
        self.assertEqual([row["id"] for row in listed["nodes"]], ["node-a", "node-b"])
        self.assertTrue(all(row["state"] == "online" for row in listed["nodes"]))
        self.assertTrue(listed["nodes"][0]["is_self"])
        self.assertFalse(listed["nodes"][1]["is_self"])

        result = self.a.cluster.control({"id": "node-b", "action": "drain", "reason": "maintenance"})
        self.assertTrue(result["ok"])
        self.b.cluster.heartbeat_once()
        self.assertFalse(self.b.cluster.admit())
        self.assertEqual(
            next(row for row in self.a.cluster.list_nodes()["nodes"] if row["id"] == "node-b")["state"],
            "draining")

        self.assertTrue(self.a.cluster.control({"id": "node-b", "action": "offline"})["ok"])
        self.b.cluster.heartbeat_once()
        self.assertFalse(self.b.cluster.admit())
        self.assertTrue(self.a.cluster.control({"id": "node-b", "action": "online"})["ok"])
        self.b.cluster.heartbeat_once()
        self.assertTrue(self.b.cluster.admit())

        self.advance(nodes_core.policy.nodes.ttl_seconds + 1)
        self.a.cluster.heartbeat_once()
        stale = next(row for row in self.a.cluster.list_nodes()["nodes"] if row["id"] == "node-b")
        self.assertEqual(stale["state"], "offline")
        self.assertTrue(stale["removable"])
        self.assertTrue(self.a.cluster.control({"id": "node-b", "action": "remove"})["ok"])
        self.assertEqual([row["id"] for row in self.a.cluster.list_nodes()["nodes"]], ["node-a"])
        self.assertFalse(self.a.cluster.control({"id": "node-b", "action": "online"})["ok"])

    def test_lease_blocks_other_node_and_survives_failover_takeover(self):
        self.a.cluster.register()
        self.b.cluster.register()
        first = self.a.cluster.acquire("run-t0034", ticket="0034", project="demo")
        self.assertTrue(first["ok"])
        self.assertFalse(self.b.cluster.acquire("run-t0034", ticket="0034", project="demo")["ok"])
        self.assertFalse(self.a.cluster.acquire("run-t0034", ticket="0034", project="demo")["ok"])
        self.assertEqual(self.a.cluster.list_nodes()["nodes"][0]["active_tickets"], 1)

        self.advance(nodes_core.policy.nodes.lease_ttl_seconds + 1)
        self.b.cluster.heartbeat_once()
        second = self.b.cluster.acquire("run-t0034", ticket="0034", project="demo")
        self.assertTrue(second["ok"])
        self.assertEqual(second["epoch"], first["epoch"] + 1)
        stale_release = self.a.cluster.release("run-t0034", first["token"])
        self.assertFalse(stale_release["released"])
        leased = next(row for row in self.b.cluster.list_nodes()["nodes"] if row["id"] == "node-b")
        self.assertEqual(leased["active_tickets"], 1)
        self.assertEqual(leased["leases"][0]["ticket"], "0034")
        self.assertTrue(self.b.cluster.release("run-t0034", second["token"])["released"])
        self.assertEqual(
            next(row for row in self.b.cluster.list_nodes()["nodes"] if row["id"] == "node-b")["active_tickets"],
            0)

    def test_runtime_defers_ticket_runs_when_node_is_not_admitting(self):
        runner = Runtime(SimpleNamespace(cfg=dict(runtime=dict(session_workers=1)),
                                         cluster=SimpleNamespace(admit=lambda: False)))
        try:
            result = runner.dispatch({"key": "run-1", "demand": "ticket-run", "input": {"id": "run-1"}})
            self.assertEqual(result["status"], "deferred")
            self.assertEqual(result["deferred"], "node_not_accepting")
            self.assertFalse(runner.active_keys())
        finally:
            runner._session_pool.shutdown()

    def test_run_ticket_acquires_and_releases_cluster_lease(self):
        ctx = context(self.root)
        start = dict(id=SID, ticket="12", project="demo", kind="ticket", status="queued", updated=1, messages=[],
                     meta=dict(todo_owner=True, request="work", llm_profile="default"))
        _panel._route_cas(ctx, dict(module="agent/logs", path=PATH, expected=None, create=True, value=start))
        with patch.object(_execute, "ticket", return_value=("test", dict(meta={}))), \
                patch.object(_execute, "run_serial", AsyncMock(return_value=start)) as execute:
            cluster = SimpleNamespace(
                acquire=Mock(return_value={"ok": True, "token": "token-1"}),
                release=Mock(return_value={"ok": True, "released": True}))
            ctx.cluster = cluster
            result = asyncio.run(_execute.run_ticket(ctx, REQUEST))
            self.assertEqual(result, start)
            cluster.acquire.assert_called_once_with(SID, ticket="12", project="demo")
            cluster.release.assert_called_once_with(SID, "token-1")

            cluster.acquire = Mock(return_value={"ok": False, "code": "node_not_accepting"})
            denied = asyncio.run(_execute.run_ticket(ctx, REQUEST))
            self.assertEqual(denied["skipped"], "node_not_accepting")
            execute.assert_awaited_once()
            cluster.release.assert_called_once()

    def test_offline_node_yields_leases_for_immediate_takeover(self):
        self.a.cluster.register()
        self.b.cluster.register()
        first = self.a.cluster.acquire("run-t0034", ticket="0034", project="demo")
        self.assertTrue(first["ok"])
        self.assertFalse(self.b.cluster.acquire("run-t0034", ticket="0034", project="demo")["ok"])
        controlled = self.b.cluster.control({"id": "node-a", "action": "offline"})
        self.assertTrue(controlled["ok"])
        second = self.b.cluster.acquire("run-t0034", ticket="0034", project="demo")
        self.assertTrue(second["ok"])
        self.assertEqual(second["epoch"], first["epoch"] + 1)
        self.a.cluster.heartbeat_once()
        self.assertFalse(self.a.cluster.admit())
        self.assertFalse(self.a.cluster.release("run-t0034", first["token"])["released"])
        self.assertTrue(self.b.cluster.release("run-t0034", second["token"])["released"])


class SessionOwnershipTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.ctx = context(directory.name)
        _panel._route_cas(self.ctx, dict(module="agent/todos", path="execution.yaml", expected=None, value={}))
        queued = dict(id=SID, ticket="12", project="demo", kind="ticket", status="queued", updated=1, messages=[],
                      meta=dict(todo_owner=True, request="work", llm_profile="default"))
        self.save(None, queued)
        running = _journal.Session(self.ctx, queued)
        self.ticket = _execute.read(self.ctx, "agent/tickets", "ticket.yaml")
        running.stage_ticket(self.ticket)
        frame = _frames.create(dict(input="work", tools=[]))
        frame.update(state="waiting_model", events=[dict(state="preparing", event="request", target="waiting_model",
                                                        practice=1)])
        running["stack"].append(frame)
        _journal.stage_preparation(running, frame)
        running.update(status="running", in_flight={"practice_id": 1})
        running["meta"].update(serial=True, role_state="working", practice_seq=1)
        self.start = _execute.checkpoint(self.ctx, PATH, queued, running)

    def save(self, old, new):
        result = _panel._route_cas(self.ctx, dict(module="agent/logs", path=PATH, expected=old, value=new))
        self.assertTrue(result["ok"])

    def apply(self, plan):
        return self.ctx.runtime.apply({"effect": plan["effects"], "echo": plan})

    def test_admission_and_execution_share_the_same_inbox_and_owner(self):
        from ai_new.modules.agent_test.private._prompt_fixture import bind_case
        import hive_policy

        bind_case(self)
        for path in (owner, _journal):
            self.assertIs(path.bound, hive_policy.journal_bound, "Use the common three-field ownership check.")
            self.assertIs(path.pending, hive_policy.pending_messages, "Use the common inbound cursor.")
            self.assertIs(path.interrupt_allowed, hive_policy.interrupt_allowed, "Bind the same acknowledgement.")
            self.assertIs(path.can_wake, hive_policy.can_wake, "Do not repeat the blocked operation.")
            self.assertIs(path.idle, hive_policy.journal_idle, "Use the same completed owner and inbox check.")
            self.assertIs(path.resume_requested, hive_policy.resume_requested, "Match the original failed request.")
        messages = [dict(kind="human", content="past"), dict(kind="delivery", practice=1),
                    dict(kind="human", content="queued"), dict(kind="human", content="new", interrupt=True)]
        rec = dict(self.start, messages=messages, meta=dict(self.start["meta"], human_count=1))
        self.assertEqual(owner.pending(rec), messages[2:])
        self.assertEqual(_journal.pending(rec), messages[2:])
        paths = dict(ticket_path="ticket.yaml")
        self.assertEqual(_execute.ticket(self.ctx, rec, paths)[1]["project"], rec["project"])
        for field in ("id", "ticket", "project"):
            with self.subTest(field=field), self.assertRaises(_execute.graph.Gap):
                _execute.ticket(self.ctx, dict(rec, **{field: "different"}), paths)
        changed = dict(self.ticket, project="elsewhere")
        result = self.ctx.api.call("store.cas", dict(module="agent/tickets", path="ticket.yaml",
                                                    expected=self.ticket, value=changed))
        self.assertTrue(result["ok"])
        self.assertEqual(owner.recover(self.ctx, {})["effects"], [])

    def test_async_publication_overlaps_preparation_and_preserves_append(self):
        entered, release = threading.Event(), threading.Event()
        rec = _journal.Session(self.ctx, self.start)
        rec["practices"].append(rec.pop("in_flight"))
        rec["stack"].append(_frames.create(dict(input="original", tools=[])))
        extra = dict(kind="human", content="another input")
        self.save(self.start, dict(self.start, updated=2000, messages=[extra]))

        def delayed(*args):
            entered.set()
            if not release.wait(policy.acceptance.api_seconds):
                raise TimeoutError("Preparation could not overlap the write")
            return _execute.checkpoint(*args)

        async def exercise():
            async with _journal.Writer() as writer:
                writer.record(delayed, self.ctx, PATH, self.start, rec)
                try:
                    self.assertTrue(await asyncio.to_thread(entered.wait, 1))
                    rec["stack"][-1]["input"] += " prepared"
                    rec["practices"].edit(1)["status"] = "updated"
                    self.assertEqual(_execute.read(self.ctx, "agent/logs", PATH)["messages"], [extra])
                    job = asyncio.create_task(writer.save(_execute.checkpoint, self.ctx, PATH, self.start, rec))
                    await asyncio.sleep(0)
                    self.assertFalse(job.done())
                finally:
                    release.set()
                final = await job
                self.assertEqual(final["messages"], [extra])
                first = dict(final, journal=dict(final["journal"], revision=self.start["journal"]["revision"] + 1))
                initial = _journal.Session(self.ctx, first)
                self.assertEqual(initial["stack"][-1]["input"], "original")
                self.assertNotIn("status", initial["practices"].get(1))
                saved = _journal.Session(self.ctx, final)
                self.assertEqual(saved["stack"][-1]["input"], "original prepared")
                self.assertEqual(saved["practices"].get(1)["status"], "updated")

        asyncio.run(exercise())

    def test_async_archive_read_and_failed_write_fence(self):
        from ai_new.modules.agent.todos.private import _context
        import hashlib
        import json
        entered, release = threading.Event(), threading.Event()

        def call(name, args, caller=None):
            if name == "codec.digest":
                return dict(hex=hashlib.sha256(args["text"].encode()).hexdigest())
            if name == "codec.json_encode":
                return dict(text=json.dumps(args["value"]))
            if name == "codec.json_decode":
                return dict(value=json.loads(args["text"]))
            if name == "store.write_text":
                entered.set()
                if not release.wait(policy.acceptance.api_seconds):
                    raise TimeoutError("The archive blocked the ticket")
                raise OSError("disk full")
            self.fail(name)

        async def exercise():
            ctx = SimpleNamespace(api=SimpleNamespace(call=call), codec=_codec)
            checkpoint = Mock()
            async with _journal.Writer() as writer:
                writer.archive_id = self.ctx.storage.journal("agent/logs").uid
                ref = _context.archive(ctx, "read immediately")
                self.assertEqual(ref["archive_id"], writer.archive_id)
                try:
                    self.assertTrue(await asyncio.to_thread(entered.wait, 1))
                    self.assertEqual(_context.resolve(ctx, ref), "read immediately")
                finally:
                    release.set()
                with self.assertRaisesRegex(_journal.WriteError, "disk full"):
                    await writer.save(checkpoint, ctx, PATH, self.start, {})
                with self.assertRaisesRegex(_journal.WriteError, "disk full"):
                    await writer.save(checkpoint, ctx, PATH, self.start, {})
                checkpoint.assert_not_called()

        asyncio.run(exercise())

    def test_interrupted_publication_and_concurrent_append(self):
        rec = _journal.Session(self.ctx, self.start)
        rec["practices"].append(rec.pop("in_flight"))
        rec["stack"].pop()
        rec["stack"].append(dict(_frames.create(dict(input="wait", tools=[])), state="waiting_tool"))
        rec["pending_tool"] = "test/1"
        first = _execute.checkpoint(self.ctx, PATH, self.start, rec)
        rec["sources"]["result/test"] = {"body": "not published"}
        rec.pop("pending_tool")
        with patch.object(_panel._files, "write_text_atomic", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                _execute.checkpoint(self.ctx, PATH, first, rec)
        old = _execute.read(self.ctx, "agent/logs", PATH)
        self.assertEqual(first, old)
        restored = _journal.Session(self.ctx, old)
        self.assertEqual(restored["practices"].last, 1)
        self.assertFalse(restored["sources"])
        self.assertEqual(restored["pending_tool"], "test/1")
        new = dict(old, messages=[dict(kind="human", content="follow up")], updated=12000)
        self.save(old, new)
        restored["stack"][-1]["state"] = "blocked"
        final = _execute.checkpoint(self.ctx, PATH, old, restored)
        self.assertEqual(final["messages"], new["messages"])
        self.assertEqual(_journal.Session(self.ctx, first)["stack"][-1]["state"], "waiting_tool")
        self.assertFalse(_journal.Session(self.ctx, final)["sources"])
        self.assertEqual(_journal.Session(self.ctx, final)["stack"][-1]["state"], "blocked")
        stale = _journal.Session(self.ctx, old)
        with self.assertRaises(_execute.graph.Gap):
            _execute.checkpoint(self.ctx, PATH, old, stale)

    def test_saturated_pool_stops_queued_work_and_signals_active_owner_immediately(self):
        runner = Runtime(SimpleNamespace(cfg=dict(runtime=dict(session_workers=1))))
        runner._now = lambda: 2
        started, release, finished = threading.Event(), threading.Event(), threading.Event()
        executed = []

        def perform(demand, data):
            executed.append(data["id"])
            if data["id"] == "active":
                started.set()
                release.wait(policy.acceptance.join_seconds)
            else:
                finished.set()

        runner._run_demand = perform
        def send(key, value):
            return runner.dispatch(dict(key=key, demand="ticket-run", input=dict(id=value)))

        try:
            send("first", "active")
            self.assertTrue(started.wait(policy.acceptance.worker_seconds))
            send("second", "removed")
            self.assertEqual(runner.worker_state("second"), "queued")
            self.assertTrue(runner.stop("second")["ok"])
            self.assertEqual(runner.worker_state("second"), "idle")
            self.assertTrue(send("first", "next")["interrupted"])
            self.assertTrue(runner.cancelled("first", 1))
            release.set()
            self.assertTrue(finished.wait(policy.acceptance.worker_seconds))
        finally:
            release.set()
            runner._session_pool.shutdown()
        self.assertEqual(executed, ["active", "next"])
        self.assertFalse(runner.active_keys())

    def test_ticket_workers_do_not_block_each_other(self):
        from ai_new.modules.agent_common.api.private._registry import Registry
        registry = self.ctx.api = Registry(self.ctx)
        registry._check = Mock()
        registry._authorize = Mock()
        entered, release = threading.Event(), threading.Event()

        async def run(ctx, request):
            if request["input"]["id"] == 1:
                entered.set()
                if not release.wait(policy.acceptance.release_seconds):
                    raise TimeoutError("Second ticket blocked by the first")
            return await ctx.api.acall("test.echo", request["input"])

        registry.register("demand_engine.run", run)
        registry.register("test.echo", lambda ctx, payload: payload)
        with ThreadPoolExecutor(max_workers=2) as pool:
            slow = pool.submit(self.ctx.runtime._run_demand, "ticket-run", {"id": 1})
            try:
                self.assertTrue(entered.wait(policy.acceptance.worker_seconds))
                fast = pool.submit(self.ctx.runtime._run_demand, "ticket-run", {"id": 2})
                self.assertEqual(fast.result(timeout=policy.acceptance.worker_seconds), {"id": 2})
            finally:
                release.set()
            self.assertEqual(slow.result(timeout=policy.acceptance.worker_seconds), {"id": 1})
        registry._executor().shutdown()

    def test_recovery_write_failure_cannot_skip_other_owners(self):
        plan = owner.recover(self.ctx, {})
        failed = dict(plan["effects"][0], key="other", path="failed.yaml")
        plan["effects"].insert(0, failed)
        plan["resumed"].insert(0, "other")
        recover = self.ctx.runtime._recover_session

        def first_fails(effect):
            if effect["key"] == "other":
                raise OSError("Storage unavailable")
            return recover(effect)

        with patch.object(self.ctx.runtime, "_recover_session", first_fails):
            result = self.apply(plan)
        self.assertFalse(result["ok"])
        self.assertEqual(result["issues"], [dict(path="failed.yaml", reason="Storage unavailable")])
        self.assertEqual(result["resumed"], [SID])
        self.ctx.runtime.dispatch.assert_called_once()

    def test_a_damaged_neighbor_cannot_hide_an_eligible_checkpoint(self):
        from unittest.mock import patch
        original = self.ctx.api.call

        def read(name, payload, caller=None):
            if name == "store.glob":
                return {"items": ["broken.yaml", *original(name, payload)["items"]]}
            if name == "store.read" and payload["path"] == "broken.yaml":
                return dict(exists=True, bad=True, value=None)
            return original(name, payload, caller=caller)

        with patch.object(self.ctx.api, "call", read), self.assertLogs(level="WARNING"):
            plan = owner.recover(self.ctx, {})
        self.assertEqual(plan["resumed"], [SID])
        self.assertEqual(plan["issues"][0]["path"], "broken.yaml")

    def test_missing_checkpoint_and_inline_history_are_never_scheduled_or_updated(self):
        missing = dict(self.start)
        missing.pop("journal")
        for malformed in (missing, dict(self.start, practices=[])):
            self.save(self.start, malformed)
            with self.assertLogs(level="WARNING"):
                plan = owner.recover(self.ctx, {})
            self.assertEqual(plan["effects"], [])
            self.assertEqual(plan["issues"][0]["path"], PATH)
            self.assertIn("journal checkpoint", plan["issues"][0]["reason"])
            result = owner.append(self.ctx, dict(owner=SID, ticket="12", project="demo", rec=malformed, text="change"))
            self.assertEqual(result["code"], "invalid_journal")
            self.assertFalse(owner.reusable(self.ctx, malformed))
            self.save(malformed, self.start)

    def test_recovery_plans_pass_their_declared_contracts(self):
        folder = Path(_effects.__file__).resolve().parents[1] / "data" / "demands"
        actions = owner.recover(self.ctx, {})["effects"]
        self.assertTrue(actions)
        contract = yaml.safe_load((folder / "ticket-recover.yaml").read_bytes())["effects"]
        self.assertTrue(_effects.check(contract, actions)["ok"])
        self.assertEqual(_effects.check(dict(contract, demands=[]), actions)["code"], "effect_contract_nested")

    def test_live_owner_crash_and_recovery(self):
        plan = owner.recover(self.ctx, {})
        self.assertEqual(plan["resumed"], [SID])
        script = "from " + __name__ + " import hold_ticket; import sys; hold_ticket(sys.argv[1])"
        with subprocess.Popen([sys.executable, "-B", "-u", "-c", script, str(self.ctx.data_root)],
                              cwd=Path(__file__).resolve().parents[4], text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
            try:
                self.assertEqual(process.stdout.readline().strip(), "owned")
                self.assertEqual(owner.recover(self.ctx, {})["effects"], [])
                self.assertEqual(self.apply(plan)["resumed"], [])
                duplicate = asyncio.run(_execute.run_ticket(self.ctx, REQUEST))
                self.assertEqual(duplicate["skipped"], "session_active")
                self.assertEqual(duplicate["rec"], self.start)
                self.ctx.runtime.dispatch.assert_not_called()
                with self.ctx.storage.claim("agent/logs", "pm-9") as acquired:
                    self.assertTrue(acquired)
            finally:
                process.kill()
                process.wait(timeout=policy.acceptance.process_seconds)
        retry = owner.recover(self.ctx, {})
        competing = owner.recover(self.ctx, {})
        self.assertEqual(self.apply(retry)["resumed"], [SID])
        self.assertEqual(self.apply(competing)["applied"][0]["skipped"], "session_changed")
        self.ctx.runtime.dispatch.assert_called_once_with(
            {"demand": "ticket-run", "key": SID, "queue": True, "input": {"id": SID}})

    def test_late_scan_cannot_overwrite_new_checkpoint(self):
        resume = owner.recover(self.ctx, {})
        advanced = _journal.Session(self.ctx, self.start)
        advanced["practices"].append(advanced.pop("in_flight"))
        advanced["stack"].pop()
        new = _execute.checkpoint(self.ctx, PATH, self.start, advanced)
        for plan in (resume,):
            self.assertEqual(self.apply(plan)["applied"], [{"ok": True, "skipped": "session_changed"}])
        self.assertEqual(owner.read(self.ctx, REQUEST)["value"], new)
        self.ctx.runtime.dispatch.assert_not_called()

    def test_checkpoint_survives_scan_during_model_call(self):
        async def complete(ctx, payload, before, policy):
            await asyncio.sleep(0)
            self.assertEqual(owner.recover(ctx, {})["effects"], [])
            rec = _journal.Session(ctx, before)
            rec["meta"]["role_state"] = "completed"
            rec["status"] = "idle"
            rec["practices"].append(rec.pop("in_flight"))
            rec["stack"].pop()
            return _execute.checkpoint(ctx, PATH, before, rec)

        with patch.object(_execute, "ticket", return_value=("test", dict(meta={}))), patch.object(_execute, "run_serial", complete):
            result = asyncio.run(_execute.run_ticket(self.ctx, REQUEST))
        self.assertEqual(list(_journal.Session(self.ctx, result)["practices"]), [{"practice_id": 1, "prepared_revision": 1}])
        self.assertEqual(owner.read(self.ctx, REQUEST)["value"], result)
        with self.ctx.storage.claim("agent/logs", SID) as acquired:
            self.assertTrue(acquired)

    def test_release_on_cancel(self):
        async def cancel(*args):
            self.assertEqual(owner.recover(self.ctx, {})["effects"], [])
            raise asyncio.CancelledError()

        with patch.object(_execute, "ticket", return_value=("test", dict(meta={}))), patch.object(_execute, "run_serial", cancel):
            with self.assertRaises(asyncio.CancelledError):
                asyncio.run(_execute.run_ticket(self.ctx, REQUEST))
        self.assertEqual(owner.recover(self.ctx, {})["resumed"], [SID])
