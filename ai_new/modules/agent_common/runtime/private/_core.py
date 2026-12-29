"""Schedule each active session on a bounded worker with its own event loop.

Calls within one session remain serial. Worker keys coalesce queued inputs.
"""
from __future__ import annotations

from hive_policy import module_text, policy

import asyncio
import concurrent.futures
from contextlib import contextmanager
import logging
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
        self._indexing = {}
        self._index_busy = {}
        self._foreground = {}
        self._stopping_indexes = {}
        self._stopping = False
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
            index = self._drop_index(key)
            if fut is not None:
                fut.cancel()
            return fut or index

    def shutdown(self):
        """Close admission, cancel queued futures and wait once for cooperative workers."""
        with self._lock:
            self._stopping = True
            keys = list(self._runs)
            for key in list(self._indexing):
                self._drop_index(key)
            indexing = list(self._stopping_indexes)
        pending = [f for key in keys if (f := self.signal_stop(key)) is not None and not f.done()]
        pending.extend(f for f in indexing if f and not f.done())
        self._session_pool.shutdown(wait=False, cancel_futures=True)
        if pending:
            _, waiting = concurrent.futures.wait(
                pending, timeout=self._cfg_int("runtime.future_timeout", policy.defaults.runtime.future_timeout))
            if waiting:
                logging.getLogger(__name__).warning("Session workers still stopping: %d", len(waiting))
        with self._lock:
            for key in keys:
                if key not in self._runs or self._runs[key].done():
                    self._runs.pop(key, None)
                    self._cancel.pop(key, None)

    def stop(self, key):
        """Wait for a worker to finish before a destructive effect."""
        key = str(key or "")
        if not key:
            return {"ok": False, "code": "no_key"}
        fut = self.signal_stop(key)
        with self._lock:
            pending = {f for f, owner in self._stopping_indexes.items() if owner == key and not f.done()}
        if fut is not None and not fut.done():
            pending.add(fut)
        if pending:
            concurrent.futures.wait(
                pending, timeout=self._cfg_int("runtime.future_timeout", policy.defaults.runtime.future_timeout))
        with self._lock:
            if any(not f.done() for f in pending):
                return {"ok": False, "code": "stop_pending", "key": key}
            if key not in self._runs or self._runs.get(key) is fut:
                self._runs.pop(key, None)
                self._cancel.pop(key, None)
        return {"ok": True, "key": key}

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

    @contextmanager
    def foreground_embedding(self, endpoint):
        """Foreground work proceeds immediately. Resume a waiting page on release."""
        token = object()
        with self._lock:
            active = self._foreground.setdefault(endpoint, set())
            active.add(token)
            # The worker pool may still be saturated with sessions. A queued
            # first attempt can yield once, but a turn already granted after
            # waiting cannot be displaced by an endless chain of later arrivals.
            job = self._index_busy.get(endpoint)
            if job and not job["granted"] and job["future"].cancel():
                del job["future"], self._index_busy[endpoint]
                job["wait"] = active.copy()
        try:
            yield
        finally:
            with self._lock:
                active = self._foreground[endpoint]
                active.remove(token)
                if not active:
                    del self._foreground[endpoint]
                self._submit_index(endpoint)

    def _drop_index(self, key):
        job = self._indexing.pop(key, None)
        if job:
            job["stop"].set()
            endpoint = job["endpoint"]
            future = job.get("future")
            if future:
                if future.cancel():
                    del self._index_busy[endpoint]
                elif not future.done():
                    self._stopping_indexes[future] = key
            self._submit_index(endpoint)
            return future

    def cancel_index(self, key):
        """Fence an unsuccessful owner before releasing its session claim."""
        with self._lock:
            self._drop_index(key)

    def _index_idle(self, lane, key):
        with self.ctx.storage.claim("agent/logs", lane + "/" + key, inspecting=True) as available:
            return available

    @contextmanager
    def index_purge(self, key):
        """While session admission is excluded, drain local and remote pages before removal."""
        with self.ctx.storage.claim("agent/logs", "index-purge/" + key) as acquired:
            deadline = self.ctx.clock.monotonic()["ts"] + self._cfg_int(
                "runtime.future_timeout", policy.defaults.runtime.future_timeout)
            if not acquired or key in self.active_keys() or not self.stop(key)["ok"]:
                yield False
                return
            while not self._index_idle("index-page", key):
                remaining = deadline - self.ctx.clock.monotonic()["ts"]
                if remaining <= 0:
                    yield False
                    return
                self.ctx.clock.sleep(min(remaining, policy.nodes.poll_seconds))
            yield True

    def defer_index(self, key, page, *, identity=None, staging=False, endpoint=None):
        """Keep one running page per session. A lookup replaces its next snapshot, never its in-flight batch."""
        with self._lock:
            if self._stopping or key in self._cancel:
                return
            if page is None:
                self._drop_index(key)
                return
            job = self._indexing.get(key)
            if job and (job["identity"] != identity or job["endpoint"] != endpoint):
                self._drop_index(key)
                job = None
            if not job:
                job = self._indexing[key] = dict(pages={}, identity=identity, endpoint=endpoint, stop=threading.Event())
            if not staging:
                job["pages"].clear()
            job["pages"][staging] = page
            self._submit_index(endpoint)

    def _submit_index(self, endpoint):
        """One page per endpoint. Keep waiting sessions out of the worker pool."""
        if self._stopping or endpoint in self._index_busy:
            return
        key = next((k for k, job in self._indexing.items() if job["endpoint"] == endpoint), None)
        if key is None:
            return
        job = self._indexing[key]
        active = self._foreground.get(endpoint)
        # Only the current head owns this snapshot. Cancelling it lets its
        # successor take a fresh snapshot without extending any surviving wait.
        if active and job.setdefault("wait", active.copy()).intersection(active):
            return
        self._index_busy[endpoint] = job
        job["granted"] = bool(job.pop("wait", None))
        staging, page = next(iter(job["pages"].items()))
        job["future"] = self._session_pool.submit(self._index_page, key, job, staging, page)

    def _index_page(self, key, job, staging, page):
        more = False
        try:
            stop = job["stop"]
            deadline = None
            while not stop.is_set():
                # Hold only the page claim during embedding. Session claims stay free
                # for normal input, recovery and ownership transfer on any node.
                with self.ctx.storage.claim("agent/logs", "index-page/" + key) as acquired:
                    if not self._index_idle("index-purge", key):
                        break
                    if acquired:
                        more = asyncio.run(page(stop.is_set))
                        break
                now = self.ctx.clock.monotonic()["ts"]
                if deadline is None:
                    deadline = now + self._cfg_int("runtime.future_timeout", policy.defaults.runtime.future_timeout)
                if now >= deadline:
                    break
                stop.wait(min(deadline - now, policy.nodes.poll_seconds))
        except Exception as exc:
            logging.getLogger(__name__).warning("Memory indexing paused for %s (%s)", key, type(exc).__name__)
        finally:
            with self._lock:
                self._stopping_indexes.pop(job.pop("future"), None)
                endpoint = job["endpoint"]
                del self._index_busy[endpoint]
                if self._indexing.get(key) is job:
                    pages = job["pages"]
                    if pages.get(staging) is page:
                        del pages[staging]
                        if more:
                            pages[staging] = page
                    # Reinsert at the tail even if a newer snapshot arrived mid-page.
                    del self._indexing[key]
                    if pages and not self._stopping:
                        self._indexing[key] = job
                self._submit_index(endpoint)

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
                {k: v for k, v in e.items() if k not in ("text", "hex", "content", "data", "bytes", "value", "expected", "reservation")}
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
        with self.ctx.storage.claim("agent/logs", sid) as available:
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
            if self._stopping:
                return dict(ok=False, code="runtime_stopping", key=key)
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
                failure = None
                try:
                    self._run_demand(demand, data)
                except Exception as exc:
                    failure = exc
                    logging.getLogger(__name__).error("Session demand failed for %s (%s)", key, type(exc).__name__)
                with self._lock:
                    if self._runs.get(key) is not slot.get("t"):
                        return
                    follow = self._queued_sessions.pop(key, None)
                    if not follow or self._stopping:
                        self._runs.pop(key, None)
                        self._cancel.pop(key, None)
                        if failure is not None:
                            self._drop_index(key)
                            raise failure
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
