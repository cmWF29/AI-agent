"""Exercise ticket ownership without starting Hive or calling a model."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import yaml

from ai_new.modules.agent import sessions
from ai_new.modules.agent.sessions.private import _run_pure
from ai_new.modules.agent.todos.private import _execute, _journal
from ai_new.modules.agent_common.codec.private import _codec
from ai_new.modules.agent_common.demand_engine.private import _effects
from ai_new.modules.agent_common.runtime.private._core import Runtime
from ai_new.modules.agent_common.store.private import _panel


SID = "pm-12"
PATH = "s/pm-12.yaml"
REQUEST = {"id": SID, "path": PATH}


def context(root):
    ctx = SimpleNamespace(data_root=Path(root), codec=_codec, clock=SimpleNamespace(iso_value=str))
    ctx.storage = _panel.Storage(ctx)
    runtime = ctx.runtime = Runtime.__new__(Runtime)
    runtime.ctx, runtime._lock, runtime._runs = ctx, threading.Lock(), {}
    runtime.dispatch = Mock(return_value={"ok": True, "status": "running"})

    def call(name, payload, caller=None):
        routes = {
            "store.glob": _panel._route_glob,
            "store.read": _panel._route_read,
            "store.cas": _panel._route_cas,
            "sessions.read": sessions._route_read,
            "sessions.resume_plan": lambda _, p: _run_pure.resume_plan(p),
            "sessions.stuck_plan": lambda _, p: _run_pure.stuck_plan(p),
            "clock.now": lambda *_: {"ts": 10000},
            "clock.since": lambda *_: {"seconds": 9999},
            "config.get": lambda *_: {"value": {"session_glob": "s/*.yaml"}},
        }
        return routes[name](ctx, payload)

    ctx.api = SimpleNamespace(call=call)
    return ctx


def hold_ticket(root):
    async def wait_for_exit(*args):
        print("owned", flush=True)
        sys.stdin.readline()

    with patch.object(_execute, "ticket", return_value=("test", dict(meta={}))), patch.object(_execute, "run_serial", wait_for_exit):
        asyncio.run(_execute.run_ticket(context(root), REQUEST))


class SessionOwnershipTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.ctx = context(directory.name)
        _panel._route_cas(self.ctx, dict(module="agent/todos", path="execution.yaml", value={}))
        self.start = dict(id=SID, ticket="12", kind="pm", status="running", updated=1,
                          in_flight={"practice_id": 46}, messages=[],
                          meta=dict(todo_owner=True, serial=True, role_state="working"))
        self.save(None, self.start)

    def save(self, old, new):
        result = _panel._route_cas(self.ctx, dict(module="agent/logs", path=PATH, expected=old, value=new))
        self.assertTrue(result["ok"])

    def apply(self, plan):
        return self.ctx.runtime.apply({"effect": plan["effects"], "echo": plan})

    def test_async_publication_overlaps_preparation_and_preserves_append(self):
        entered, release = threading.Event(), threading.Event()
        rec = _journal.Session(self.ctx, self.start)
        rec["practices"].append(rec.pop("in_flight"))
        rec["stack"].append(dict(state="slots", items=["original"]))
        extra = dict(kind="human", content="another input")
        self.save(self.start, dict(self.start, updated=2000, messages=[extra]))

        def delayed(*args):
            entered.set()
            if not release.wait(3):
                raise TimeoutError("Preparation could not overlap the write")
            return _execute.checkpoint(*args)

        async def exercise():
            async with _journal.Writer() as writer:
                writer.record(delayed, self.ctx, PATH, self.start, rec)
                try:
                    self.assertTrue(await asyncio.to_thread(entered.wait, 1))
                    rec["stack"][-1]["items"].append("prepared")
                    rec["practices"].edit(46)["status"] = "updated"
                    self.assertEqual(_execute.read(self.ctx, "agent/logs", PATH)["messages"], [extra])
                    job = asyncio.create_task(writer.save(_execute.checkpoint, self.ctx, PATH, self.start, rec))
                    await asyncio.sleep(0)
                    self.assertFalse(job.done())
                finally:
                    release.set()
                final = await job
                self.assertEqual(final["messages"], [extra])
                first = dict(final, journal=dict(final["journal"], revision=1))
                initial = _journal.Session(self.ctx, first)
                self.assertEqual(initial["stack"][-1]["items"], ["original"])
                self.assertNotIn("status", initial["practices"].get(46))
                saved = _journal.Session(self.ctx, final)
                self.assertEqual(saved["stack"][-1]["items"], ["original", "prepared"])
                self.assertEqual(saved["practices"].get(46)["status"], "updated")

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
                if not release.wait(3):
                    raise TimeoutError("The archive blocked the ticket")
                raise OSError("disk full")
            self.fail(name)

        async def exercise():
            ctx = SimpleNamespace(api=SimpleNamespace(call=call))
            checkpoint = Mock()
            async with _journal.Writer() as writer:
                ref = _context.archive(ctx, "read immediately")
                try:
                    self.assertTrue(await asyncio.to_thread(entered.wait, 1))
                    self.assertEqual(_context.resolve(ctx, ref), "read immediately")
                finally:
                    release.set()
                with self.assertRaisesRegex(_journal.WriteError, "disk full"):
                    await writer.save(checkpoint, ctx, PATH, self.start, {})
                checkpoint.assert_not_called()

        asyncio.run(exercise())

    def test_interrupted_publication_and_concurrent_append(self):
        rec = _journal.Session(self.ctx, self.start)
        rec["stack"].append(dict(state="waiting_tool"))
        rec["pending_tool"] = "test/1"
        first = _execute.checkpoint(self.ctx, PATH, self.start, rec)
        rec["practices"].append(rec.pop("in_flight"))
        rec["sources"]["result/test"] = {"body": "not published"}
        rec.pop("pending_tool")
        with patch.object(_panel._files, "write_text_atomic", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                _execute.checkpoint(self.ctx, PATH, first, rec)
        old = _execute.read(self.ctx, "agent/logs", PATH)
        self.assertEqual(first, old)
        restored = _journal.Session(self.ctx, old)
        self.assertFalse(restored["practices"])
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

    def test_ticket_workers_do_not_block_each_other(self):
        from ai_new.modules.agent_common.api.private._registry import Registry
        registry = self.ctx.api = Registry(self.ctx)
        registry._check = Mock()
        registry._authorize = Mock()
        registry.transport.kind_for = lambda name: ("direct", None)
        registry.transport.send = lambda name, payload, *args, **kwargs: payload
        entered, release = threading.Event(), threading.Event()

        async def run(ctx, request):
            if request["input"]["id"] == 1:
                entered.set()
                if not release.wait(4):
                    raise TimeoutError("Second ticket blocked by the first")
            return await ctx.api.acall("test.echo", request["input"])

        registry.register("demand_engine.run", run)
        registry.register("test.echo", lambda *_: None)
        with ThreadPoolExecutor(max_workers=2) as pool:
            slow = pool.submit(self.ctx.runtime._run_demand, "session-run", {"id": 1})
            try:
                self.assertTrue(entered.wait(2))
                fast = pool.submit(self.ctx.runtime._run_demand, "session-run", {"id": 2})
                self.assertEqual(fast.result(timeout=2), {"id": 2})
            finally:
                release.set()
            self.assertEqual(slow.result(timeout=2), {"id": 1})
        registry._executor().shutdown()

    def test_recovery_plans_pass_their_declared_contracts(self):
        folder = Path(_effects.__file__).resolve().parents[1] / "data" / "demands"
        scan = sessions._route_scan_stuck(self.ctx, {"idle_minutes": 1})["effects"]
        resume = sessions._route_resume(self.ctx, {})["effects"]
        self.assertTrue(scan and resume)
        for name, actions in (("session-stuck-scan", scan), ("session-resume", resume)):
            contract = yaml.safe_load((folder / (name + ".yaml")).read_bytes())["effects"]
            self.assertTrue(_effects.check(contract, actions)["ok"])
            if name == "session-stuck-scan":
                self.assertEqual(_effects.check(contract, resume)["code"], "effect_contract_nested")

    def test_live_owner_crash_and_recovery(self):
        plan = sessions._route_resume(self.ctx, {})
        scan = sessions._route_scan_stuck(self.ctx, {"idle_minutes": 1})
        self.assertEqual(plan["resumed"], [SID])
        self.assertEqual(scan["stuck"], [SID])
        script = "from " + __name__ + " import hold_ticket; import sys; hold_ticket(sys.argv[1])"
        with subprocess.Popen([sys.executable, "-B", "-u", "-c", script, str(self.ctx.data_root)],
                              cwd=Path(__file__).resolve().parents[4], text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
            try:
                self.assertEqual(process.stdout.readline().strip(), "owned")
                self.assertEqual(sessions._route_resume(self.ctx, {})["effects"], [])
                self.assertEqual(sessions._route_scan_stuck(self.ctx, {"idle_minutes": 1})["keep"], [SID])
                self.assertEqual(self.apply(plan)["resumed"], [])
                self.assertEqual(self.apply(scan)["stuck"], [])
                duplicate = asyncio.run(_execute.run_ticket(self.ctx, REQUEST))
                self.assertEqual(duplicate["skipped"], "session_active")
                self.assertEqual(duplicate["rec"], self.start)
                self.ctx.runtime.dispatch.assert_not_called()
                with self.ctx.storage.claim("agent/logs", "pm-9") as acquired:
                    self.assertTrue(acquired)
            finally:
                process.kill()
                process.wait(timeout=10)
        retry = sessions._route_resume(self.ctx, {})
        competing = sessions._route_resume(self.ctx, {})
        self.assertEqual(self.apply(retry)["resumed"], [SID])
        self.assertEqual(self.apply(competing)["applied"][0]["skipped"], "session_changed")
        self.ctx.runtime.dispatch.assert_called_once_with(
            {"demand": "session-run", "key": SID, "queue": True, "input": {"id": SID}})

    def test_late_scan_cannot_overwrite_new_checkpoint(self):
        scan = sessions._route_scan_stuck(self.ctx, {"idle_minutes": 1})
        resume = sessions._route_resume(self.ctx, {})
        new = dict(self.start, in_flight={"practice_id": 47})
        self.save(self.start, new)
        for plan in (scan, resume):
            self.assertEqual(self.apply(plan)["applied"], [{"ok": True, "skipped": "session_changed"}])
        self.assertEqual(sessions._route_read(self.ctx, REQUEST)["value"], new)
        self.ctx.runtime.dispatch.assert_not_called()

    def test_checkpoint_survives_scan_during_model_call(self):
        async def complete(ctx, payload, before, policy):
            await asyncio.sleep(0)
            scan = sessions._route_scan_stuck(ctx, {"idle_minutes": 1})
            self.assertEqual(scan["effects"], [])
            self.assertEqual(sessions._route_resume(ctx, {})["effects"], [])
            rec = _journal.Session(ctx, before)
            rec["meta"]["role_state"] = "completed"
            rec["status"] = "idle"
            rec["practices"].append(rec.pop("in_flight"))
            return _execute.checkpoint(ctx, PATH, before, rec)

        with patch.object(_execute, "ticket", return_value=("test", dict(meta={}))), patch.object(_execute, "run_serial", complete):
            result = asyncio.run(_execute.run_ticket(self.ctx, REQUEST))
        self.assertEqual(sessions._expanded(self.ctx, result)["practices"], [{"practice_id": 46}])
        self.assertEqual(sessions._route_read(self.ctx, REQUEST)["value"], result)
        with self.ctx.storage.claim("agent/logs", SID) as acquired:
            self.assertTrue(acquired)

    def test_release_on_cancel(self):
        async def cancel(*args):
            self.assertEqual(sessions._route_resume(self.ctx, {})["effects"], [])
            raise asyncio.CancelledError()

        with patch.object(_execute, "ticket", return_value=("test", dict(meta={}))), patch.object(_execute, "run_serial", cancel):
            with self.assertRaises(asyncio.CancelledError):
                asyncio.run(_execute.run_ticket(self.ctx, REQUEST))
        self.assertEqual(sessions._route_resume(self.ctx, {})["resumed"], [SID])
