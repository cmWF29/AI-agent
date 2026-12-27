"""Schedule each active session on a bounded worker with its own event loop.

Calls within one session remain serial. Worker keys coalesce queued inputs.
"""
from __future__ import annotations

from hive_policy import module_text, policy

import asyncio
import concurrent.futures
import threading

STORE_ROUTES = {
    "write": "store.write",
    "update": "store.update",
    "remove": "store.remove",
    "remove_dir": "store.remove_dir",
    "write_text": "store.write_text",
    "write_workspace_text": "store.write_workspace_text",
    "write_bytes": "store.write_bytes",
}

class Runtime:
    def __init__(self, ctx):
        self.ctx = ctx
        self._model_calls = {}
        self._embeddings = 0
        self._runs = {}      # key -> concurrent.futures.Future（后台会话任务）
        self._cancel = {}
        self._queued_sessions = {}
        self._lock = threading.Lock()
        self._session_pool = concurrent.futures.ThreadPoolExecutor(
            max_workers=self._cfg_int("session_workers", policy.defaults.runtime.session_workers),
            thread_name_prefix="session")

    def _cfg_int(self, key, default):
        name = key.split(".")[-1]
        cfg = getattr(self.ctx, "cfg", None) or {}
        rt = cfg.get("runtime") or {}
        try:
            return int(rt.get(name) or default)
        except (TypeError, ValueError):
            return default

    # ---- 打断位 ----
    def cancelled(self, key, since):
        """Include local expiry in cancellation polls for running commands."""
        owner = str(key or "")
        if (self._cancel.get(owner) or 0) > (since or 0):
            return True
        cluster = getattr(self.ctx, "cluster", None)
        return bool(cluster and hasattr(cluster, "expired") and cluster.expired(owner))

    def signal_stop(self, key):
        """Notify an owner without holding up other owners' heartbeats."""
        with self._lock:
            self._cancel[key] = self._now()
            fut = self._runs.get(key)
            self._queued_sessions.pop(key, None)
            if fut is not None:
                fut.cancel()
            return fut

    def stop(self, key):
        """Wait for a worker to finish before a destructive effect."""
        key = str(key or "")
        if not key:
            return {"ok": False, "code": "no_key"}
        fut = self.signal_stop(key)
        if fut is not None and not fut.done():
            self._await_future(fut)
        with self._lock:
            if fut is not None and not fut.done():
                return {"ok": False, "code": "stop_pending", "key": key}
            if self._runs.get(key) is fut:
                self._runs.pop(key, None)
                self._cancel.pop(key, None)
        return {"ok": True, "key": key}

    def _await_future(self, fut):
        """等后台任务收尾；等待失败不掀翻删除链路。"""
        try:
            fut.result(timeout=self._cfg_int("runtime.future_timeout", policy.defaults.runtime.future_timeout))
        except Exception:  # noqa: BLE001
            pass

    def model_call(self, key, delta):
        with self._lock:
            n = self._model_calls.get(key, 0) + delta
            if n:
                self._model_calls[key] = n
            else:
                self._model_calls.pop(key, None)

    def embedding_call(self, delta):
        with self._lock:
            self._embeddings += delta

    def model_activity(self, owners):
        with self._lock:
            return dict(embeddings=self._embeddings, inference=sum(self._model_calls.values()),
                        unbound_calls=sum(n for key, n in self._model_calls.items() if key not in owners),
                        queued_runs=len(self._queued_sessions),
                        active_sessions=sum(k in owners and not f.done() for k, f in self._runs.items()))

    def worker_state(self, key):
        with self._lock:
            future = self._runs.get(key)
            if not future or future.done():
                return "idle"
            return "running" if future.running() else "queued"

    def active_keys(self):
        """当前仍在跑的后台任务钥匙集合；供自愈扫描区分僵死记录与在途任务。"""
        with self._lock:
            return {k for k, f in self._runs.items() if not f.done()}

    def _now(self):
        return (self.ctx.api.call("clock.now", {}, caller=None) or {}).get("ts") or 0

    def call(self, demand, data=None):
        """同步跑一条需求并拿结果：在当前线程同步轨执行，不回投事件循环等待。

        能力内嵌套的需求链由同步纯能力编排而成；若经 async 路由回投 loop，执行器
        线程会占线等嵌套协程收口，并发占满池后形成循环等待。这里直接走同步引擎，
        当前线程跑完即返回，断掉"池线程 ↔ loop"的等待环。
        """
        resp = self.ctx.demand_engine.run_callable(demand, data or {}) or {}
        return resp.get("result") or {}

    async def acall(self, demand, data=None):
        """异步轨跑一条需求并拿结果：协程内 await，结果收口到能力面。"""
        resp = await self.ctx.demand_engine.arun_callable(demand, data or {}) or {}
        return resp.get("result") or {}

    async def apply_demand(self, effect):
        """Await one demand effect without blocking the event loop or dropping failure details."""
        if effect.get("kind") != "demand" or not effect.get("id"):
            return {"ok": False, "code": "invalid_demand_effect"}
        return await self.ctx.api.acall("demand_engine.run", {
            "id": effect["id"], "input": effect.get("input") or {}}, caller=None)

    def apply(self, payload):
        """照单执行：单个 effect、或一串 effect，空则什么都不做。"""
        raw = (payload or {}).get("effect")
        items = raw if isinstance(raw, list) else ([raw] if raw else [])
        for index, item in enumerate(items):
            route = STORE_ROUTES.get(item.get("kind"))
            if route:
                body = {key: value for key, value in item.items() if key != "kind"}
                self.ctx.api.structures.request(route, body)
                if route == "store.update":
                    self.ctx.api.structures.update_args(body["fn"], body["args"], f"effect[{index}]")
        recovery_batch = bool(items) and all(item.get("kind") == "session_recover" for item in items)
        applied = []
        for item in items:
            result = self._one(item or {})
            applied.append(result)
            if not recovery_batch and isinstance(result, dict) and result.get("ok") is False:
                break
        failed = [i for i, x in enumerate(applied)
                  if isinstance(x, dict) and x.get("ok") is False]
        ok = not failed
        if not items:
            ok = True
        echo = (payload or {}).get("echo")
        if isinstance(echo, dict):
            for effect, result in zip(items, applied):
                if (isinstance(effect, dict) and effect.get("kind") == "session_recover"
                        and (not result.get("ok") or result.get("skipped"))):
                    if "resumed" in echo:
                        echo["resumed"] = [sid for sid in echo["resumed"] if sid != effect["key"]]
                    if not result.get("ok"):
                        reason = result.get("error") or result.get("code") or module_text("agent_common/runtime", "recovery_failed")
                        echo.setdefault("issues", []).append(dict(path=effect["path"], reason=reason))
            # effects 保留骨架（kind/path/动作参数），剔掉内联正文与二进制：
            # 整份索引/台账塞回模型会让回执膨胀到几十 KB 并被截断，模型误判写失败；
            # 但 dispatch 这类小 effect 是编排契约，必须完整回带。
            echo["effects"] = [
                {k: v for k, v in e.items() if k not in ("text", "hex", "content", "data", "bytes", "value", "expected")}
                for e in items if isinstance(e, dict)]
            echo["applied"] = applied
            # 上游已判失败时不能被“没有落盘失败”洗成成功。
            echo["ok"] = ok and echo.get("ok") is not False
            if failed:
                echo["failed"] = failed
                failure = applied[failed[0]]
                # An echoed ticket state is not the failed operation's HTTP status.
                echo.pop("status", None)
                if type(failure.get("status")) is int:
                    echo["status"] = failure["status"]
                echo["code"] = failure.get("code") or "effect_failed"
                echo["error"] = failure.get("error") or module_text("agent_common/runtime", "effect_failed", index=failed[0], code=echo["code"])
                for field in ("errno", "strerror", "outcome_unknown"):
                    if field in failure:
                        echo[field] = failure[field]
            return echo
        return {"ok": ok, "applied": applied, "count": len(applied),
                "skipped": not items, "failed": failed}

    def _recover_session(self, effect):
        sid = effect["key"]
        if sid in self.active_keys():
            return {"ok": True, "skipped": "session_active"}
        with self.ctx.storage.claim("agent/logs", sid, inspecting=True) as available:
            if not available:
                return {"ok": True, "skipped": "session_active"}
            saved = self.ctx.api.call("store.cas", {
                "module": "agent/logs", "path": effect["path"],
                "expected": effect["expected"], "value": effect["value"]}, caller=None)
            if saved.get("conflict"):
                return {"ok": True, "skipped": "session_changed"}
            if not saved.get("ok"):
                return saved
        return self.dispatch({"demand": effect["id"], "key": sid, "queue": True, "input": {"id": sid}})

    def _one(self, effect):
        kind = effect.get("kind")
        try:
            if kind == "session_recover":
                return self._recover_session(effect)
            if kind == "demand":
                return self.ctx.api.call("demand_engine.run", {
                    "id": effect.get("id"), "input": effect.get("input") or {}}, caller=None)
            if kind == "dispatch":
                # A final write can commit before its lease expires and reply afterwards.
                try:
                    self.ctx.storage.check_claims()
                except Exception as exc:
                    return dict(ok=False, kind=kind, code="dispatch_unverified",
                                error=module_text("agent_common/runtime", "dispatch_unverified", error=exc),
                                outcome_unknown=bool(getattr(exc, "outcome_unknown", False)))
                return self.dispatch({"demand": effect.get("id"),
                                       "key": effect.get("key"),
                                       "queue": bool(effect.get("queue")),
                                       "input": effect.get("input") or {}})
            route = STORE_ROUTES.get(kind)
            if not route:
                return {"ok": False, "code": "unknown_effect", "kind": kind}
            body = {k: v for k, v in effect.items() if k != "kind"}
            return self.ctx.api.call(route, body, caller=None)
        except Exception as exc:  # noqa: BLE001 —— 单条 effect 失败不掀翻整串，记成失败结果交上层兜底
            result = {"ok": False, "code": "apply_error", "kind": kind, "error": str(exc)}
            if getattr(exc, "outcome_unknown", False):
                result["outcome_unknown"] = True
                result["reason"] = getattr(exc, "reason", None) or type(exc).__name__
            if isinstance(exc, OSError):
                if exc.errno is not None:
                    result["errno"] = exc.errno
                if exc.strerror:
                    result["strerror"] = exc.strerror
            return result

    def dispatch(self, payload):
        """Queue a wakeup for an active owner or start its next run."""
        demand = (payload or {}).get("demand") or ""
        if not demand:
            return {"ok": False, "code": "no_demand"}
        key = str((payload or {}).get("key") or demand)
        data = (payload or {}).get("input") or {}
        quiet = bool((payload or {}).get("queue"))
        if demand == "ticket-run":
            cluster = getattr(self.ctx, "cluster", None)
            if cluster is not None and hasattr(cluster, "admit") and not cluster.admit():
                return {"ok": True, "key": key, "status": "deferred",
                        "interrupted": False, "deferred": "node_not_accepting"}
        with self._lock:
            prev = self._runs.get(key)
            active = bool(prev and not prev.done())
            if active:
                if not prev.running() and quiet:
                    return {"ok": True, "key": key, "status": "queued", "interrupted": False}
                if not quiet:
                    self._cancel[key] = self._now()
                self._queued_sessions[key] = (demand, data)
                return {"ok": True, "key": key, "status": "queued", "interrupted": not quiet}
            slot = {}
            fut = self._session_pool.submit(self._work, key, slot, demand, data)
            slot["t"] = fut
            self._runs[key] = fut
            return {"ok": True, "key": key, "status": "running" if fut.running() else "queued", "interrupted": False}

    def _work(self, key, slot, demand, data):
        """One owner reads durable inputs. A wake-up never waits for another pool worker."""
        try:
            while True:
                with self._lock:
                    if self._runs.get(key) is not slot.get("t"):
                        return
                self._run_demand(demand, data)
                with self._lock:
                    if self._runs.get(key) is not slot.get("t"):
                        return
                    follow = self._queued_sessions.pop(key, None)
                    if not follow:
                        self._runs.pop(key, None)
                        self._cancel.pop(key, None)
                        return
                    self._cancel.pop(key, None)
                    demand, data = follow
        finally:
            with self._lock:
                if self._runs.get(key) is slot.get("t"):
                    self._runs.pop(key, None)
                    self._cancel.pop(key, None)
                    self._queued_sessions.pop(key, None)

    def _run_demand(self, demand, data):
        return asyncio.run(self.ctx.api.acall("demand_engine.run", {"id": demand, "input": data}, caller=None))
