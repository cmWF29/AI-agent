"""运行设施实现：效果执行 + 后台调度（有界池复用）。

两条不变量：
1. 只有这里写盘。能力交出 effect，需求调 apply，落到 store 的写路由。
2. 只有这里驱动别的需求。能力交出 demand effect，同样由 apply 执行。

并发模型：后台会话任务提交到有界会话池（线程复用），阻塞的同步需求链在
池线程内跑；同一轮的多条工具协程由 react 经 gather 并发收口，写盘与消息
组装仍在主循环串行，避免并发落盘竞争。容量由 config.runtime.session_workers 显性声明。
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import sys
import threading

STORE_ROUTES = {
    "write": "store.write",
    "update": "store.update",
    "remove": "store.remove",
    "remove_dir": "store.remove_dir",
    "append_text": "store.append_text",
    "archive": "store.archive",
    "write_text": "store.write_text",
    "write_workspace_text": "store.write_workspace_text",
    "doc_revision": "store.doc_revision",
    "write_bytes": "store.write_bytes",
}

# 待派发 defer 事件队列上限：崩溃残留累积时淘汰最旧，避免队列无限滚雪球。
HOOK_QUEUE_LIMIT = 200


class Runtime:
    def __init__(self, ctx):
        self.ctx = ctx
        self._runs = {}      # key -> concurrent.futures.Future（后台会话任务）
        self._cancel = {}
        self._run_seq = 0          # 棒次序号：占坑身份，不依赖 future 何时赋值
        self._run_tokens = {}      # key -> 当前占坑序号
        self._orphan = set()       # stop 超时未收尾的钥匙：在途任务还在，可能把文件写回
        self._dispatch_guard = {}  # key -> True：占坑进行中，并发第二次直接回 busy
        self._stream = {}
        self._subs = {}   # 草稿槽订阅：key -> [threading.Event]，槽变化即唤醒等待方
        self._lock = threading.Lock()
        self._hook_queue = []   # 待派发 defer 事件：内存面 + 落盘持久化，重启后回填重放
        self._hook_seq = 0      # in-flight 标记序号：ack/nack 按它定位，不靠列表下标
        self._hook_poll_thread = None
        self._hook_poll_stop = threading.Event()
        self._hook_poll_errors = []
        self._hook_poll_last = []
        self._hook_poll_count = 0
        # 会话并发上限：`--workers` 显式给了就用它，否则读配置。一个进程内所有
        # 写盘与消息组装仍串行，worker 只决定同时驻留多少个长会话。
        self._session_pool = concurrent.futures.ThreadPoolExecutor(
            max_workers=self._workers("session_workers", 8),
            thread_name_prefix="session")
        self._restore_hooks()

    # ---- defer 事件队列（持久化）----
    def _workers(self, key, default):
        """显式 worker 数（启动参数 --workers）优先；非正整数一律忽略，退回配置。

        不吃环境变量：跨进程/子进程继承 env 会把测试桩与线上实例串味，值班看配置即可。
        """
        raw = getattr(self.ctx, "runtime_workers", None)
        if raw not in (None, ""):
            try:
                n = int(str(raw).strip())
            except (TypeError, ValueError):
                n = 0
            if n > 0:
                return n
        return max(1, self._cfg_int(key, default))

    def workers(self):
        """进程分工的可观测面：启动横幅与健康探针共用同一份口径。"""
        return {"session": self._session_pool._max_workers,
                "hook_poll_s": self._hook_poll_seconds()}

    def start_hook_poller(self):
        """常驻轮询 defer 队列：异步会话收尾晚于 HTTP 响应，收尾那一刻没人再 drain。

        请求线程的 drain 只能覆盖“响应写出前”入队的事件；后台会话在响应之后才
        emit finished，必须由独立轮询线程接住，否则闭环动作永远停在队列里。
        """
        if self._hook_poll_thread is not None and self._hook_poll_thread.is_alive():
            return False
        self._hook_poll_stop.clear()
        t = threading.Thread(target=self._hook_poll_loop, daemon=True,
                             name="hook-poll")
        self._hook_poll_thread = t
        t.start()
        return True

    def stop_hook_poller(self):
        """停轮询线程并等它退出；测试与进程收尾用，幂等。"""
        self._hook_poll_stop.set()
        t = self._hook_poll_thread
        if t is not None and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=2)
        self._hook_poll_thread = None

    def hooks_health(self):
        """钩子闭环可观测：轮询线程是否活着、积压多少、失败留痕。"""
        t = self._hook_poll_thread
        return {"alive": bool(t is not None and t.is_alive()),
                "pending": self.pending_hooks(),
                "errors": list(self._hook_poll_errors),
                "count": self._hook_poll_count,
                "last": list(self._hook_poll_last),
                "interval": self._hook_poll_seconds()}

    def _hook_poll_seconds(self):
        """轮询间隔：配置唯一来源，至少 1 秒，避免空转打满 CPU。"""
        return max(1, self._cfg_int("runtime.hook_poll", 2))

    def _hook_poll_loop(self):
        while not self._hook_poll_stop.wait(self._hook_poll_seconds()):
            self._poll_hooks_once()

    def _poll_hooks_once(self):
        """跑一批待派发事件；没有 hooks 或队列空就跳过，不把轮询变成写盘。

        必须走 drain_async：收尾链里有协程路由，同步 dispatch 会判成不可用。
        轮询线程把协程投给进程事件循环，等它跑完再进下一轮，避免同一批重入。
        """
        hooks = getattr(self.ctx, "hooks", None)
        if hooks is None or not hooks.pending():
            return False
        try:
            loop = self.ctx.api._ensure_loop()
            seen = len(getattr(hooks, "errors", None) or [])
            fut = asyncio.run_coroutine_threadsafe(hooks.drain_async(), loop)
            done = fut.result(timeout=self._cfg_int("runtime.future_timeout", 30))
            # 健康面只留判定字段：整条结果带会话与上游报文，直接挂出来会把
            # 一次健康查询变成几十 MB 的下载。
            rows = done if isinstance(done, list) else [done]
            self._hook_poll_last = [
                {k: r.get(k) for k in ("demand", "call", "ok", "skipped", "code", "error")
                 if r.get(k) is not None}
                for r in rows if isinstance(r, dict)]
            self._hook_poll_count += 1
            # drain_async 单条失败只记在 hooks.errors、不抛出；轮询要把它们带出来，
            # 否则队列已被认领摘除，失败事件静默消失，表现为"收尾了但流程没动"。
            errs = list(getattr(hooks, "errors", None) or [])[seen:]
            for item in errs:
                self._hook_poll_errors.append(str(item))
                print("hook poll error: %s" % (item,), file=sys.stderr)
            return True
        except Exception as exc:  # noqa: BLE001 —— 轮询线程不能因单次派发异常退出
            self._hook_poll_errors.append(str(exc))
            print("hook poll failed: %s" % (exc,), file=sys.stderr)
            return False

    def _queue_path(self):
        cfg = getattr(self.ctx, "cfg", None) or {}
        paths = (cfg.get("logs") or {}).get("paths") or {}
        return paths.get("hook_queue") or "hook-queue.yaml"

    def _restore_hooks(self):
        """启动期把盘上残留的待派发事件回填内存；读不到按空队列收口。"""
        try:
            row = self.ctx.api.call("store.read", {
                "module": "agent/logs", "path": self._queue_path()}, caller=None)
            items = (row.get("value") or {}).get("items") or []
            rows = [dict(i) for i in items if isinstance(i, dict)]
            for item in rows:
                # 崩溃前认领、没来得及 ack 的事件：重启后清掉 in-flight 标记重派一次
                item.pop("claimed", None)
            with self._lock:
                self._hook_queue = rows
        except Exception:  # noqa: BLE001 — 恢复失败不掀翻启动
            with self._lock:
                self._hook_queue = []

    def enqueue_hook(self, hook, envelope):
        """登记一条待派发 defer 事件：入内存并落盘，进程重启后不丢。

        队列有界：超上限淘汰最旧事件（FIFO），防止崩溃残留无限累积。
        """
        item = {"hook": hook,
                "level": (envelope or {}).get("level", "info"),
                "data": (envelope or {}).get("data") or {}}
        with self._lock:
            self._hook_queue.append(item)
            if len(self._hook_queue) > HOOK_QUEUE_LIMIT:
                del self._hook_queue[:len(self._hook_queue) - HOOK_QUEUE_LIMIT]
            self._persist_hooks_locked()
        return True

    def claim_hooks(self, limit=None):
        """认领一批待派发事件：只打 in-flight 标记，不摘除。

        旧写法是「先删再派发」：派发一抛异常，事件已经从盘上没了，收尾动作静默丢失，
        表现为"会话收尾了但流程没动"。现在认领只标 claimed+seq，派发成功由
        ack_hooks 摘除，失败由 nack_hooks 放回队尾重试。
        """
        if limit is None:
            limit = self._cfg_int("runtime.hook_batch", 10)
        with self._lock:
            batch = [i for i in self._hook_queue if not i.get("claimed")][:limit]
            for item in batch:
                self._hook_seq += 1
                item["seq"] = self._hook_seq
                item["claimed"] = True
            self._persist_hooks_locked()
            return [dict(i) for i in batch]

    def ack_hooks(self, seqs):
        """派发成功：按 seq 摘除。只摘自己认领过的，不误删新入队的同 hook 事件。"""
        seqs = {int(s) for s in (seqs or []) if s}
        with self._lock:
            self._hook_queue = [i for i in self._hook_queue
                               if not (i.get("claimed") and i.get("seq") in seqs)]
            self._persist_hooks_locked()
        return {"acked": len(seqs)}

    def nack_hooks(self, seqs, error=""):
        """派发失败：清 in-flight 放回队尾，attempts+1；到上限才丢弃并留痕。"""
        seqs = {int(s) for s in (seqs or []) if s}
        limit = max(1, self._cfg_int("runtime.hook_attempts", 5))
        dropped = 0
        with self._lock:
            keep = []
            for item in self._hook_queue:
                if item.get("claimed") and item.get("seq") in seqs:
                    item.pop("claimed", None)
                    item["attempts"] = int(item.get("attempts") or 0) + 1
                    if item["attempts"] >= limit:
                        dropped += 1
                        self._hook_poll_errors.append(
                            "defer 事件重试 %d 次仍失败已丢弃：%s %s"
                            % (item["attempts"], item.get("hook"), error))
                        continue
                keep.append(item)
            self._hook_queue = keep
            self._persist_hooks_locked()
        return {"requeued": len(seqs) - dropped, "dropped": dropped}

    def pending_hooks(self):
        with self._lock:
            return len(self._hook_queue)

    def clear_hooks(self):
        with self._lock:
            self._hook_queue = []
            self._persist_hooks_locked()

    def _persist_hooks_locked(self):
        try:
            self.ctx.api.call("store.write", {
                "module": "agent/logs", "path": self._queue_path(),
                "value": {"items": self._hook_queue}}, caller=None)
        except Exception:  # noqa: BLE001 — 队列落盘失败不掀翻派发链
            pass

    # ---- 配置（容量显性读入，不在代码里藏默认）----
    def _cfg_int(self, key, default):
        """运行期阈值一律先问配置：唯一来源在 config，缺配置才用构建默认兜底。

        key 既接受 "hook_batch" 也接受 "runtime.hook_batch"——后者是本模块历史写法，
        统一在入口剥掉命名空间，避免同一份配置出现两套寻址。
        """
        name = key.split(".")[-1]
        cfg = getattr(self.ctx, "cfg", None) or {}
        rt = cfg.get("runtime") or {}
        try:
            return int(rt.get(name) or default)
        except (TypeError, ValueError):
            return default

    # ---- 打断位 ----
    def cancelled(self, key, since):
        """同一把钥匙上，since 之后有没有人置过打断位。"""
        return (self._cancel.get(str(key or "")) or 0) > (since or 0)

    def stop(self, key):
        """置打断位并等同一把钥匙上的后台任务收尾；不在跑就直接返回。

        超时没等到的不当成"已收尾"：旧写法直接把它从运行表摘掉，在途任务随后照旧
        落盘，把已删除/已冻结的会话写回来（复活）。现在保留打断位与在途登记，标
        orphan 并回 settled=False，由调用方决定还要不要继续删。
        """
        key = str(key or "")
        if not key:
            return {"ok": False, "code": "no_key"}
        with self._lock:
            self._cancel[key] = self._now()
            fut = self._runs.get(key)
        settled = True
        if fut is not None and not fut.done():
            fut.cancel()
            settled = self._await_future(fut)
        with self._lock:
            if settled:
                self._runs.pop(key, None)
                self._cancel.pop(key, None)
                self._run_tokens.pop(key, None)
                self._orphan.discard(key)
            else:
                self._orphan.add(key)
        if not settled:
            self._hook_poll_errors.append(
                "stop(%s) 超时未收尾，已标 orphan：在途任务仍可能落盘" % key)
            return {"ok": True, "key": key, "settled": False, "orphan": True}
        return {"ok": True, "key": key, "settled": True}

    def orphan_keys(self):
        """还在途但已被判超时的钥匙；自愈与验收用它确认"没被当成收尾"。"""
        with self._lock:
            return set(self._orphan)

    def _await_future(self, fut):
        """等后台任务收尾；返回是否真的收尾（超时/异常都算未收尾，必须让调用方知道）。"""
        try:
            done = fut.result(timeout=self._cfg_int("runtime.future_timeout", 30))
            # 健康面只留判定字段：整条结果带会话与上游报文，直接挂出来会把
            # 一次健康查询变成几十 MB 的下载。
            rows = done if isinstance(done, list) else [done]
            self._hook_poll_last = [
                {k: r.get(k) for k in ("demand", "call", "ok", "skipped", "code", "error")
                 if r.get(k) is not None}
                for r in rows if isinstance(r, dict)]
            self._hook_poll_count += 1
            return True
        except concurrent.futures.TimeoutError:
            return False        # 界内没退出 = 还在跑，不能当成已收尾
        except Exception:  # noqa: BLE001 —— 任务自己失败，但它确实已经收尾
            return True

    def active_keys(self):
        """当前仍在跑的后台任务钥匙集合；供自愈扫描区分僵死记录与在途任务。"""
        with self._lock:
            return {k for k, f in self._runs.items() if not f.done()}

    # ---- 运行期草稿：内存面，不落盘。进程边跑边吐的正文先攒在这里，定稿后清掉 ----

    def stream_put(self, key, text):
        if not key or text is None:
            return
        with self._lock:
            slot = self._stream.setdefault(str(key), {"text": "", "at": self._now()})
            slot["text"] += str(text)
            # 游标必须严格递增：同一毫秒内两次更新若同 ts，按 at 比对会漏推（R-13）
            slot["at"] = max(self._now(), int(slot.get("at") or 0) + 1)
            subs = list(self._subs.get(str(key), ()))
        for ev in subs:
            ev.set()

    def stream_get(self, key):
        if not key:
            return {"text": "", "running": False, "at": 0}
        with self._lock:
            slot = self._stream.get(str(key))
            if not slot:
                return {"text": "", "running": False, "at": 0}
            return {"text": slot["text"], "running": True, "at": slot["at"]}

    def stream_clear(self, key):
        if not key:
            return
        with self._lock:
            self._stream.pop(str(key), None)
            subs = list(self._subs.get(str(key), ()))
        for ev in subs:
            ev.set()

    def stream_subscribe(self, key):
        """登记一个等待事件；返回 Event，槽变化时被唤醒等待方。"""
        if not key:
            return None
        ev = threading.Event()
        with self._lock:
            self._subs.setdefault(str(key), []).append(ev)
        return ev

    def stream_unsubscribe(self, key, ev):
        if not key or ev is None:
            return
        with self._lock:
            lst = self._subs.get(str(key))
            if lst and ev in lst:
                lst.remove(ev)

    def stream_events(self, key, cursor=None, timeout=None):
        """阻塞等待草稿槽变化：先对齐当前快照，无变化再阻塞等事件；醒后回最新快照。"""
        if timeout is None:
            timeout = self._cfg_int("runtime.stream_timeout", 15)
        key = str(key or "")
        ev = self.stream_subscribe(key)
        try:
            snap = self.stream_get(key)
            at = snap.get("at")
            if cursor is not None and at == cursor and ev is not None:
                ev.wait(timeout=timeout)
                snap = self.stream_get(key)
                at = snap.get("at")
            if cursor is None or at != cursor:
                return {"items": [snap], "cursor": at, "blocked": True}
            return {"items": [], "cursor": cursor, "blocked": True}
        finally:
            self.stream_unsubscribe(key, ev)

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

    def apply(self, payload):
        """照单执行：单个 effect、或一串 effect，空则什么都不做。"""
        raw = (payload or {}).get("effect")
        items = raw if isinstance(raw, list) else ([raw] if raw else [])
        applied = []
        atomic = bool((payload or {}).get("atomic"))
        for item in items:
            res = self._one(item or {})
            applied.append(res)
            if atomic and isinstance(res, dict) and res.get("ok") is False:
                # 原子串：前一条写失败就停，后面的（尤其是 settle）不得执行，
                # 否则台账记 done、正文没落盘，重放会被判 reused —— 消息永久丢失。
                break
        failed = [i for i, x in enumerate(applied)
                  if isinstance(x, dict) and x.get("ok") is False]
        ok = not failed
        if not items:
            ok = True
        echo = (payload or {}).get("echo")
        if isinstance(echo, dict):
            # effects 保留骨架（kind/path/动作参数），剔掉内联正文与二进制：
            # 整份索引/台账塞回模型会让回执膨胀到几十 KB 并被截断，模型误判写失败；
            # 但 dispatch 这类小 effect 是编排契约，必须完整回带。
            echo["effects"] = [
                {k: v for k, v in e.items() if k not in ("text", "hex", "content", "data", "bytes")}
                for e in items if isinstance(e, dict)]
            echo["applied"] = applied
            # 上游已判失败时不能被“没有落盘失败”洗成成功。
            echo["ok"] = ok and echo.get("ok") is not False
            if failed:
                echo["failed"] = failed
            return echo
        return {"ok": ok, "applied": applied, "count": len(applied),
                "skipped": not items, "failed": failed}

    def _one(self, effect):
        kind = effect.get("kind")
        try:
            if kind == "demand":
                return self.ctx.api.call("demand_engine.run", {
                    "id": effect.get("id"), "input": effect.get("input") or {}}, caller=None)
            if kind == "dispatch":
                return self.dispatch({"demand": effect.get("id"),
                                       "key": effect.get("key"),
                                       "queue": bool(effect.get("queue")),
                                       "input": effect.get("input") or {}})
            if kind == "settle":
                body = {k: v for k, v in effect.items() if k != "kind"}
                return self.ctx.api.call("store.settle", body, caller=None)
            route = STORE_ROUTES.get(kind)
            if not route:
                return {"ok": False, "code": "unknown_effect", "kind": kind}
            body = {k: v for k, v in effect.items() if k != "kind"}
            return self.ctx.api.call(route, body, caller=None)
        except Exception as exc:  # noqa: BLE001 —— 单条 effect 失败不掀翻整串，记成失败结果交上层兜底
            return {"ok": False, "code": "apply_error", "kind": kind, "error": str(exc)}

    def dispatch(self, payload):
        """后台跑一轮。已在跑就置打断位，等它自己收尾（已产出的会落盘），再开新一轮。"""
        demand = (payload or {}).get("demand") or ""
        if not demand:
            return {"ok": False, "code": "no_demand"}
        key = str((payload or {}).get("key") or demand)
        data = (payload or {}).get("input") or {}
        quiet = bool((payload or {}).get("queue"))
        with self._lock:
            if self._dispatch_guard.get(key):
                # 同一把钥匙正在占坑：直接告诉调用方忙，不排第三棒（旧写法会排进池里抢跑）
                return {"ok": False, "code": "busy", "key": key}
            self._dispatch_guard[key] = True
            prev = self._runs.get(key)
            self._run_seq += 1
            slot = {"token": self._run_seq}
            self._run_tokens[key] = slot["token"]
        interrupted = bool(prev and not prev.done())
        try:
            fut = self._session_pool.submit(self._work, key, slot, prev, demand, data, quiet)
        except Exception as error:  # noqa: BLE001 —— 池拒绝不留下幽灵占坑
            with self._lock:
                self._dispatch_guard.pop(key, None)
                self._run_tokens.pop(key, None)
            return {"ok": False, "code": "submit_failed", "key": key, "error": str(error)}
        slot["t"] = fut
        with self._lock:
            self._dispatch_guard.pop(key, None)
            self._runs[key] = fut
        return {"ok": True, "key": key, "status": "running", "interrupted": interrupted}

    def _work(self, key, slot, prev, demand, data, quiet=False):
        """池线程内跑一棒：先等上一棒真正收尾，再判接管作废，最后跑需求；收尾自清。

        quiet=True 是流程自续（收尾钩子派下一轮）：只排队等上一棒结束，不置打断位。
        置打断会让刚收尾的会话把“下一棒”也当成被取消，自己退出、什么都不落盘。
        """
        try:
            if prev and not prev.done():
                if not quiet:
                    self._cancel[key] = self._now()
                # 等待必须有界：quiet 用 timeout=None 会把池线程永久占死；
                # 非 quiet 超时后若照样往下跑，两棒同时落盘互相覆盖。
                bound = self._cfg_int("runtime.future_timeout", 30) * (3 if quiet else 1)
                try:
                    prev.result(timeout=bound)
                except concurrent.futures.TimeoutError as error:
                    # 只有"没等到"才放弃：上一棒自己报错说明它已收尾，本棒照常跑。
                    self._hook_poll_errors.append(
                        "上一棒 %s 在 %ss 内未收尾，本棒放弃并留痕：%s"
                        % (key, bound, error))
                    return
                except Exception:  # noqa: BLE001 —— 上一棒自身失败不掀翻本棒
                    pass
            with self._lock:
                # 按占坑序号判身份，不看 future 何时赋值：先 submit 再写表会让池线程
                # 在 slot 还没值时就误判"被接管"，白跑一棒。
                if self._run_tokens.get(key) is not slot.get("token"):
                    return      # 后面又有人占坑，这一棒作废，避免并发跑两轮
            self._run_demand(demand, data)
        finally:
            # 本棒收尾（跑完/报错/被接管作废）即自清；已被新任务接管则不动其条目。
            with self._lock:
                if self._run_tokens.get(key) is slot.get("token"):
                    self._run_tokens.pop(key, None)
                    self._runs.pop(key, None)
                    self._cancel.pop(key, None)
                    self._orphan.discard(key)

    def _run_demand(self, demand, data):
        return self.ctx.api.call("demand_engine.run",
                                 {"id": demand, "input": data}, caller=None)
