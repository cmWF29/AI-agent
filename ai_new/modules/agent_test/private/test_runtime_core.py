"""运行设施：defer 队列持久化、打断位、草稿槽订阅、effect 照单执行、后台接管。"""
from __future__ import annotations

import asyncio
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common.runtime.private import _core as r  # noqa: E402


class Future:
    def __init__(self, done=False, result=None, error=None):
        self._done = done
        self._result = result
        self._error = error
        self.cancelled = False

    def done(self):
        return self._done

    def cancel(self):
        self.cancelled = True

    def result(self, timeout=None):
        self.last_timeout = timeout
        if self._error:
            raise self._error
        return self._result


class Api:
    def __init__(self):
        self.calls = []
        self.fail = set()

    def call(self, name, payload=None, caller=None):
        self.calls.append(name)
        if name in self.fail:
            raise ValueError("x")
        if name == "store.read":
            return {"value": {"items": [{"hook": "a"}]}}
        if name == "clock.now":
            return {"ts": 1}
        return {"ok": True}


class Engine:
    def run_callable(self, demand, data):
        return {"result": {"x": 1}}

    async def arun_callable(self, demand, data):
        return {"result": {"x": 2}}


class Ctx:
    def __init__(self):
        self.cfg = {"runtime": {"session_workers": "bad"}}
        self.api = Api()
        self.demand_engine = Engine()


class RuntimeTest(unittest.TestCase):
    def setUp(self):
        self.ctx = Ctx()
        with mock.patch.object(r.Runtime, "_restore_hooks"):
            self.rt = r.Runtime(self.ctx)

    def test_restore_and_cfg(self):
        self.rt._restore_hooks()
        self.assertEqual(self.rt._hook_queue, [{"hook": "a"}])
        self.ctx.api.fail.add("store.read")
        self.rt._restore_hooks()
        self.assertEqual(self.rt._hook_queue, [])
        self.assertEqual(self.rt._cfg_int("runtime.hook_batch", 3), 3)
        self.assertEqual(self.rt._queue_path(), "hook-queue.yaml")
        self.ctx.cfg["logs"] = {"paths": {"hook_queue": "q"}}
        self.assertEqual(self.rt._queue_path(), "q")

    def test_hook_queue(self):
        self.rt.enqueue_hook("a", {"level": "warn", "data": {"x": 1}})
        self.assertEqual(self.rt.pending_hooks(), 1)
        self.ctx.api.fail.add("store.write")
        self.rt.enqueue_hook("b", None)
        self.assertEqual(self.rt.pending_hooks(), 2)
        for i in range(r.HOOK_QUEUE_LIMIT + 5):
            self.rt.enqueue_hook("x", {})
        self.assertEqual(self.rt.pending_hooks(), r.HOOK_QUEUE_LIMIT)
        batch = self.rt.claim_hooks(1)
        self.assertEqual(len(batch), 1)
        self.assertEqual(self.rt.pending_hooks(), r.HOOK_QUEUE_LIMIT,
                         "认领只标 in-flight，不摘除")
        self.assertEqual(len(self.rt.claim_hooks()), 10, "已 in-flight 的下批不再重复认领")
        # 派发失败：事件放回队尾重试，不静默消失
        self.assertEqual(self.rt.nack_hooks([batch[0]["seq"]], "boom")["requeued"], 1)
        self.assertEqual(self.rt.pending_hooks(), r.HOOK_QUEUE_LIMIT)
        for _ in range(5):
            seq = self.rt.claim_hooks(1)[0]["seq"]
            self.rt.nack_hooks([seq], "boom")
        # 超过 attempts 上限才丢弃
        self.assertLess(self.rt.pending_hooks(), r.HOOK_QUEUE_LIMIT)
        self.assertTrue(any("已丢弃" in e for e in self.rt._hook_poll_errors))
        self.rt.clear_hooks()
        self.assertEqual(self.rt.pending_hooks(), 0)

    def test_stop_and_cancel(self):
        self.assertEqual(self.rt.stop("")["code"], "no_key")
        fut = Future(done=False)
        self.rt._runs["k"] = fut
        self.rt._cancel["k"] = 1
        self.assertTrue(self.rt.cancelled("k", 0))
        self.assertTrue(self.rt.active_keys())
        out = self.rt.stop("k")
        self.assertTrue(out["ok"])
        self.assertTrue(fut.cancelled)
        fut = Future(done=True, error=ValueError("x"))
        self.rt._runs["k2"] = fut
        self.rt.stop("k2")
        self.assertNotIn("k2", self.rt._runs)
        self.assertNotIn("k2", self.rt._cancel)
        self.assertEqual(self.rt.active_keys(), set())
        self.rt.ctx.cfg["runtime"]["future_timeout"] = 1
        self.rt._await_future(Future(done=True, error=ValueError("x")))

    def test_stream(self):
        self.rt.stream_put("", "x")
        self.rt.stream_put("k", None)
        ev = self.rt.stream_subscribe("k")
        self.rt.stream_put("k", "a")
        self.rt.stream_put("k", "b")
        snap = self.rt.stream_get("k")
        self.assertEqual((snap["text"], snap["running"]), ("ab", True))
        at = snap["at"]
        self.assertGreater(at, 0)
        self.assertEqual(self.rt.stream_get("")["text"], "")
        self.assertEqual(self.rt.stream_get("none")["text"], "")
        self.assertTrue(ev.is_set())
        self.assertEqual(self.rt.stream_events("k", cursor=None, timeout=0)["cursor"], at)
        self.assertEqual(self.rt.stream_events("k", cursor=at, timeout=0)["items"], [])
        self.assertEqual(self.rt.stream_events("none", timeout=0)["items"][0]["text"], "")
        self.rt.stream_clear("")
        self.rt.stream_clear("k")
        self.assertFalse(self.rt.stream_get("k")["running"])
        self.assertIsNone(self.rt.stream_subscribe(""))
        self.rt.stream_unsubscribe("", ev)
        self.rt.stream_unsubscribe("k", None)
        self.rt.stream_unsubscribe("k", ev)
        ev2 = self.rt.stream_subscribe("k")
        self.rt.stream_unsubscribe("k", threading.Event())
        self.rt.stream_unsubscribe("k", ev2)
        self.assertEqual(self.rt._subs.get("k"), [])
        self.rt.ctx.cfg["runtime"]["stream_timeout"] = 0
        self.assertEqual(self.rt.stream_events("k")["blocked"], True)

    def test_apply(self):
        self.assertEqual(self.rt.apply({})["skipped"], True)
        self.rt.ctx.api.call = lambda *a, **k: {"ok": True}
        self.assertEqual(self.rt.apply({"effect": [{"kind": "write"}]})["count"], 1)
        self.assertEqual(self.rt.apply({"effect": {"kind": "write"}})["count"], 1)
        echo = {"x": 1}
        self.assertIs(self.rt.apply({"effect": [], "echo": echo}), echo)
        self.assertEqual(echo["applied"], [])
        self.rt.ctx.api.call = lambda *a, **k: {"ok": False, "code": "write_failed"}
        out = self.rt.apply({"effect": [{"kind": "write"}]})
        self.assertFalse(out["ok"])
        self.assertEqual(out["failed"], [0])
        echo2 = {"x": 1}
        out2 = self.rt.apply({"effect": [{"kind": "write"}], "echo": echo2})
        self.assertIs(out2, echo2)
        self.assertFalse(out2["ok"])
        self.assertEqual(out2["failed"], [0])

    def test_stream_cursor_is_strictly_increasing(self):
        """同一毫秒两次写入：游标不同，按旧游标不会漏掉新事件（R-13）。"""
        self.rt.stream_put("k", "a")
        first = self.rt.stream_get("k")["at"]
        self.rt.stream_put("k", "b")
        second = self.rt.stream_get("k")["at"]
        self.assertGreater(second, first, "同毫秒更新也必须换游标")
        # 用旧游标拉取：必须看得见新快照，而不是空 items
        got = self.rt.stream_events("k", cursor=first, timeout=0)
        self.assertEqual(got["items"][0]["text"], "ab")
        self.assertEqual(got["cursor"], second)

    def test_apply_atomic_stops_before_settle(self):
        """原子串：正文写失败就停，settle 不得执行（否则台账 done、正文丢失）。"""
        calls = []

        def call(name, payload=None, caller=None):
            calls.append(name)
            if name == "store.write":
                return {"ok": False, "code": "write_failed"}
            return {"ok": True}

        self.rt.ctx.api.call = call
        out = self.rt.apply({"atomic": True, "effect": [
            {"kind": "write"}, {"kind": "settle", "key": "k1"}]})
        self.assertFalse(out["ok"])
        self.assertEqual(out["count"], 1, "失败后不得继续执行后续 effect")
        self.assertNotIn("store.settle", calls, "台账不得先于正文结算")

    def test_one(self):
        self.assertEqual(self.rt._one({"kind": "demand", "id": "d"})["ok"], True)
        with mock.patch.object(self.rt, "dispatch", return_value={"ok": True}) as d:
            self.rt._one({"kind": "dispatch", "id": "d"})
            d.assert_called_once()
        self.assertEqual(self.rt._one({"kind": "nope"})["code"], "unknown_effect")
        self.ctx.api.fail.add("store.write")
        self.assertEqual(self.rt._one({"kind": "write"})["code"], "apply_error")

    def test_call(self):
        self.assertEqual(self.rt._run_demand("d", {}), {"ok": True})
        self.assertEqual(self.rt.call("d"), {"x": 1})
        self.assertEqual(asyncio.run(self.rt.acall("d")), {"x": 2})

    def test_dispatch(self):
        self.assertEqual(self.rt.dispatch({})["code"], "no_demand")
        with mock.patch.object(self.rt._session_pool, "submit", return_value=Future()) as sub:
            out = self.rt.dispatch({"demand": "d"})
            self.assertTrue(out["ok"])
            sub.assert_called_once()
        fut = Future(done=False)
        self.rt._runs["k"] = fut
        with mock.patch.object(self.rt._session_pool, "submit", return_value=Future()):
            self.assertTrue(self.rt.dispatch({"demand": "d", "key": "k"})["interrupted"])

    def test_work(self):
        prev = Future(done=False, error=ValueError("x"))
        slot = {"t": "self", "token": 1}
        self.rt._runs["k"] = "self"
        self.rt._run_tokens["k"] = 1
        with mock.patch.object(self.rt, "_run_demand") as rd:
            self.rt._work("k", slot, prev, "d", {})
            rd.assert_called_once()
        self.assertEqual(prev.last_timeout, 30)
        self.rt._runs["k"] = "self"
        self.rt._run_tokens["k"] = 1
        with mock.patch.object(self.rt, "_run_demand") as rd:
            self.rt._work("k", slot, prev, "d", {}, quiet=True)
            rd.assert_called_once()
        # quiet 也要有界：timeout=None 会把池线程永久占死
        self.assertEqual(prev.last_timeout, 90)
        slot2 = {"t": "other", "token": 2}
        self.rt._runs["k"] = "self"
        self.rt._run_tokens["k"] = 1
        with mock.patch.object(self.rt, "_run_demand") as rd:
            self.rt._work("k", slot2, None, "d", {})
            rd.assert_not_called()

    def test_stop_timeout_marks_orphan_instead_of_pretending_settled(self):
        """stop 超时不能当成已收尾：在途任务随后照旧落盘，会把删掉的会话写回来。"""
        import concurrent.futures as cf
        self.rt._runs["slow"] = Future(error=cf.TimeoutError("still running"))
        out = self.rt.stop("slow")
        self.assertFalse(out["settled"])
        self.assertIn("slow", self.rt.orphan_keys())
        self.assertIn("slow", self.rt._cancel, "打断位要留着，在途任务才知道自己被停")
        self.assertTrue(any("orphan" in e for e in self.rt._hook_poll_errors))

    def test_dispatch_busy_on_concurrent_same_key(self):
        """同一把钥匙正在占坑时并发第二次 dispatch：回 busy，不排第三棒进池。"""
        self.rt._dispatch_guard["k"] = True
        self.assertEqual(self.rt.dispatch({"demand": "d", "key": "k"})["code"], "busy")

    def test_work_gives_up_when_prev_never_settles(self):
        """上一棒界内没退出就放弃本棒，不并发硬闯；放弃必须留痕。"""
        import concurrent.futures as cf
        prev = Future(error=cf.TimeoutError("slow"))
        before = len(self.rt._hook_poll_errors)
        with mock.patch.object(self.rt, "_run_demand") as rd:
            self.rt._work("k2", {"token": 7}, prev, "d", {})
            rd.assert_not_called()
        self.assertEqual(len(self.rt._hook_poll_errors), before + 1)

    def _loop(self):
        loop = asyncio.new_event_loop()
        t = threading.Thread(target=loop.run_forever, daemon=True)
        t.start()
        self.ctx.api._ensure_loop = lambda: loop
        self.addCleanup(lambda: (loop.call_soon_threadsafe(loop.stop), t.join(2),
                                 loop.close()))
        return loop

    def test_hook_poller(self):
        class Hooks:
            def __init__(self):
                self.n = 0
                self.boom = False
                self.soft = False
                self.errors = []

            def pending(self):
                return self.n > 0

            async def drain_async(self):
                self.n -= 1
                if self.soft:
                    self.errors.append({"hook": "h", "error": "bad"})
                elif self.boom:
                    raise ValueError("x")

        self._loop()
        hooks = Hooks()
        self.ctx.hooks = hooks
        self.assertFalse(self.rt._poll_hooks_once())
        hooks.n = 1
        self.assertTrue(self.rt._poll_hooks_once())
        hooks.boom = True
        hooks.n = 1
        self.assertFalse(self.rt._poll_hooks_once())
        self.assertEqual(self.rt._hook_poll_errors, ["x"])
        hooks.boom = False
        hooks.soft = True
        hooks.n = 1
        self.assertTrue(self.rt._poll_hooks_once())
        self.assertEqual(len(self.rt._hook_poll_errors), 2)
        self.ctx.cfg["runtime"]["hook_poll"] = 0
        self.assertEqual(self.rt._hook_poll_seconds(), 2)
        self.ctx.cfg["runtime"]["hook_poll"] = "bad"
        self.assertEqual(self.rt._hook_poll_seconds(), 2)
        del self.ctx.hooks
        self.assertFalse(self.rt._poll_hooks_once())

    def test_hook_poller_thread(self):
        class Hooks:
            async def drain_async(self):
                self.drained.set()

        self._loop()
        hooks = Hooks()
        hooks.drained = threading.Event()
        hooks.pending = lambda: True
        self.ctx.hooks = hooks
        with mock.patch.object(self.rt, "_hook_poll_seconds", return_value=0.01):
            self.assertTrue(self.rt.start_hook_poller())
            self.assertTrue(hooks.drained.wait(2))
            health = self.rt.hooks_health()
            self.assertTrue(health["alive"])
            self.assertEqual(health["pending"], 0)
            self.assertFalse(self.rt.start_hook_poller())
            self.rt.stop_hook_poller()
            self.rt.stop_hook_poller()
        self.assertIsNone(self.rt._hook_poll_thread)

    def test_start(self):
        from ai_new.modules.agent_common import runtime as rmod
        self.ctx.runtime = self.rt
        self.assertTrue(rmod.start(self.ctx))
        self.rt.stop_hook_poller()


if __name__ == "__main__":
    unittest.main()
