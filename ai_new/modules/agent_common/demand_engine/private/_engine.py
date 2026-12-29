"""Load and execute the declared demand tree. Pin private steps for each active ticket."""
from __future__ import annotations

from hive_policy import module_text, policy

import asyncio
import copy
from contextlib import ExitStack
from contextvars import ContextVar, copy_context

from . import _lang
from . import _schema


_PARSE_CACHE = {}


class _Admission:
    """One caller may retry a declined claim, never its execution."""

    def __init__(self, engine, rec, scope):
        self.engine, self.rec, self.scope = engine, rec, scope
        self.ctx = engine.ctx
        self.key = None
        self.held = None
        self.queue = None
        if rec["exclusive"].get("wait_for_same"):
            self.queue = dict(group=rec["id"])
            self.deadline = self.ctx.clock.monotonic()["ts"] + policy.storage.lock_seconds

    def delay(self):
        remaining = self.deadline - self.ctx.clock.monotonic()["ts"]
        return min(policy.storage.lock_poll, max(0, remaining))

    def cancelled(self):
        if self.queue is None:
            return False
        connected = self.engine.client_connected.get()
        return self.ctx.clock.monotonic()["ts"] >= self.deadline or (connected is not None and not connected())

    def acquire(self):
        """Return None only for a confirmed conflict with a matching creator."""
        exclusive = self.rec["exclusive"]
        if self.cancelled():
            return False
        if self.key is None:
            raw = self.scope["input"][exclusive["field"]]
            lookup = dict(value=raw)
            if self.queue is not None:
                lookup["timeout"] = self.deadline - self.ctx.clock.monotonic()["ts"]
                if lookup["timeout"] <= 0:
                    return False
            self.key = self.ctx.api.call("store.id", lookup, caller=None)["id"]
        if self.queue is not None:
            remaining = self.deadline - self.ctx.clock.monotonic()["ts"]
            if remaining <= 0:
                return False
            self.queue["timeout"] = remaining
        with ExitStack() as attempt:
            claim = self.ctx.storage.claim(exclusive["module"], self.key, queue=self.queue)
            granted = attempt.enter_context(claim)
            if self.cancelled():
                return False
            if granted is True:
                self.held = attempt.pop_all()
                return True
            if granted is False and self.queue and self.queue.get("epoch"):
                return None
            return False


async def _settled(task):
    """Finish an in-flight grant, execution or release before unwinding its claim."""
    cancelled = None
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError as exc:
            cancelled = exc
    if cancelled is not None:
        raise cancelled
    return task.result()


def _store_base(md):
    """数据根的可比较标识：真实模块用 root，测试桩用 _real('demands')。"""
    try:
        return str(md.root)
    except AttributeError:
        pass
    try:
        return str(md._real("demands"))
    except Exception:
        return ""


class Engine:
    client_connected = ContextVar("client_connected", default=None)

    def __init__(self, ctx):
        self.ctx = ctx
        self._cache = None
        self._sig = None
        self._bound = None

    # ---- 装载 ----
    def bind_internal(self):
        """Pin enabled private demands during one run. Do not rescan the tree on each model call."""
        bound = Engine(self.ctx)
        bound._bound = tuple(row for row in self._load() if row.get("internal") or row.get("load_error"))
        return bound

    def _load(self):
        # 需求是磁盘上的数据，改了就该生效：按文件名+大小+修改时刻判要不要重新装载。
        # 这样改一条需求（含视图菜单、标签）不用重启服务，页面刷新即是新样子。
        if self._bound is not None:
            return self._bound
        sig = self._signature()
        if self._cache is None or (sig is not None and self._sig != sig):
            self._cache = self._read_all()
            self._sig = sig
        return self._cache

    def _signature(self):
        """需求目录的指纹（文件名+大小+修改时刻）；无存储上下文时回 None，退化成不比对。"""
        try:
            md = _md(self.ctx)
        except AttributeError:
            return None
        sig = []
        for name in md.list_dir("demands"):
            if not name.endswith(".yaml"):
                continue
            rel = "demands/%s" % name
            sig.append((name, md.stat_size(rel), md.stat_mtime(rel)))
        return tuple(sig)

    def _read_all(self):
        """按文件名+大小+修改时刻做单文件解析缓存：只重解被改过的那一条。

        热加载的指纹是整目录的；但改一条需求（启停、菜单、标签）不该把另外几百条
        重新 parse 一遍——那会让"逐条启停"的用例与线上热加载都退化成 O(n²)。
        """
        md = _md(self.ctx)
        names = md.list_dir("demands")
        base = _store_base(md)
        items = []
        for name in names:
            if not name.endswith(".yaml"):
                continue
            rel = "demands/%s" % name
            key = (base, name, md.stat_size(rel), md.stat_mtime(rel))
            hit = _PARSE_CACHE.get(key)
            if hit is None:
                hit = md.yaml_read(rel, None)
                if not isinstance(hit, dict) or not hit:
                    items.append(dict(id=name[:-5], enabled=False, do=[], load_error=rel))
                    continue
                if len(_PARSE_CACHE) >= policy.engine.parse_cache:
                    _PARSE_CACHE.clear()
                _PARSE_CACHE[key] = hit
            rec = _schema.flatten(copy.deepcopy(hit))
            rec.setdefault("id", name[:-5])
            rec.setdefault("enabled", True)
            rec.setdefault("do", [])
            items.append(rec)
        return items

    def reload(self):
        self._cache = None
        self._sig = None

    @staticmethod
    def _assemble_outputs(results):
        """Collect named receipts and ordered effects."""
        outputs, effects = {}, []
        for row in results:
            as_name = row.get("as")
            if as_name:
                outputs[as_name] = row.get("result")
            step_result = row.get("result")
            if isinstance(step_result, dict) and isinstance(step_result.get("effects"), list):
                effects.extend(e for e in step_result["effects"] if isinstance(e, dict))
        return outputs, effects

    def _lookup(self, name):
        for rec in self._load():
            if rec["id"] != name:
                continue
            if rec.get("load_error"):
                raise self.ctx.ApiError(module_text("agent_common/demand_engine", "invalid_file", path=rec["load_error"]),
                                        code="invalid_demand_file", status=503)
            if not rec.get("enabled", True):
                return None
            if rec.get("internal") and self._bound is None:
                raise self.ctx.ApiError(module_text("agent_common/demand_engine", "private_demand"), code="internal_demand", status=403)
            if not rec.get("callable"):
                raise self.ctx.ApiError(module_text("agent_common/demand_engine", "not_callable", name=name), code="not_callable", status=400)
            return rec
        raise self.ctx.ApiError(module_text("agent_common/demand_engine", "unknown_demand", name=name), code="no_demand", status=404)

    def input_fields(self, name):
        return self._lookup(name)["input"]

    def _scope(self, rec, inputs):
        data = {} if inputs is None else inputs
        if rec and getattr(self.ctx.api, "structures", None):
            self.ctx.api.structures.demand(rec["id"], rec.get("input"), data)
        if rec and rec.get("exclusive"):
            # Resolve the key and run every step against the same submitted input.
            data = copy.deepcopy(data)
        return {"input": data, "caller": "demand_engine"}

    @staticmethod
    def _busy(name):
        reason = dict(ok=False, code="scope_busy", status=409,
                      error=module_text("agent_common/demand_engine", "scope_busy"))
        return dict(ok=False, demand=name, result=reason, calls=[], failed=reason)

    def _response(self, name, rows):
        if not rows:
            code = "disabled" if rows is None else "empty"
            return dict(ok=False, demand=name, code=code, error=module_text("agent_common/demand_engine", "invalid_demand", name=name, code=code))
        last = rows[-1]
        response = dict(ok=last["ok"], demand=name, result=last.get("result"),
                        calls=[row["call"] for row in rows if row["call"]])
        outputs, effects = self._assemble_outputs(rows)
        if outputs:
            response["outputs"] = outputs
        if effects:
            response["effects"] = effects
        if not last["ok"]:
            response["failed"] = {key: last.get(key) for key in ("call", "result", "error", "code")}
        return response

    def _execute(self, rec, scope):
        rows = _lang.run(rec["do"], scope, self.ctx.api, self.ctx, rec["id"], contract=rec.get("effects"))
        return self._response(rec["id"], rows)

    def run_callable(self, demand_id, inputs=None):
        rec = self._lookup(demand_id)
        scope = self._scope(rec, inputs)
        if not rec:
            return self._response(demand_id, None)
        if not rec.get("exclusive"):
            return self._execute(rec, scope)
        admission = _Admission(self, rec, scope)
        while (granted := admission.acquire()) is None:
            self.ctx.clock.sleep(admission.delay())
        if not granted:
            return self._busy(demand_id)
        with admission.held:
            return self._execute(rec, scope)

    async def _aexecute(self, demand_id, rec, scope):
        rows = await _lang.arun(rec["do"], scope, self.ctx.api, self.ctx, demand_id,
                                contract=rec.get("effects")) if rec else None
        return self._response(demand_id, rows)

    async def arun_callable(self, demand_id, inputs=None):
        rec = self._lookup(demand_id)
        scope = self._scope(rec, inputs)
        if not rec or not rec.get("exclusive"):
            return await self._aexecute(demand_id, rec, scope)
        admission = _Admission(self, rec, scope)
        loop = asyncio.get_running_loop()
        while True:
            # The remote lease binding must follow async steps and reset in the same
            # context. Only the blocking acquisition and release use worker threads.
            context = copy_context()
            try:
                # Loop shutdown cancels tasks including to_thread wrappers. Keep
                # the executor future itself until the worker has really finished.
                granted = await _settled(loop.run_in_executor(None, context.run, admission.acquire))
                if granted and not admission.cancelled():
                    context.run(self.ctx.api.settle_worker.set, _settled)
                    execute = self._aexecute(demand_id, rec, scope)
                    return await _settled(asyncio.create_task(execute, context=context))
                if granted is not None:
                    return self._busy(demand_id)
            finally:
                if admission.held is not None:
                    await _settled(loop.run_in_executor(None, context.run, admission.held.close))
            await asyncio.sleep(admission.delay())


def _md(ctx):
    """本模块自己的数据目录：数据跟着模块走，不是全系统一个筐。"""
    return ctx.storage.own(__file__)
