"""Load and execute the declared demand tree. Pin private steps for each active ticket."""
from __future__ import annotations

from hive_policy import module_text, policy

import copy
from contextlib import nullcontext

from . import _lang
from . import _schema


_PARSE_CACHE = {}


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
    def __init__(self, ctx):
        self.ctx = ctx
        self._cache = None
        self._sig = None
        self._bound = None

    # ---- 装载 ----
    def bind_internal(self):
        """Pin enabled private demands during one run. Do not rescan the tree on each model call."""
        bound = Engine(self.ctx)
        bound._bound = tuple(row for row in self._load() if row.get("internal"))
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
                hit = md.yaml_read(rel, {}) or {}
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
        return {"input": data, "caller": "demand_engine"}

    def _admission(self, rec, scope):
        """Keep the declared storage claim across planning and all deferred effects."""
        exclusive = rec.get("exclusive") if rec else None
        if not exclusive:
            return nullcontext(True)
        raw = scope["input"][exclusive["field"]]
        key = self.ctx.api.call("store.id", dict(value=raw), caller=None)["id"]
        return self.ctx.storage.claim(exclusive["module"], key)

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
                        calls=[row["call"] for row in rows])
        outputs, effects = self._assemble_outputs(rows)
        if outputs:
            response["outputs"] = outputs
        if effects:
            response["effects"] = effects
        if not last["ok"]:
            response["failed"] = {key: last.get(key) for key in ("call", "result", "error", "code")}
        return response

    def run_callable(self, demand_id, inputs=None):
        rec = self._lookup(demand_id)
        scope = self._scope(rec, inputs)
        with self._admission(rec, scope) as available:
            if not available:
                return self._busy(demand_id)
            rows = _lang.run(rec["do"], scope, self.ctx.api, self.ctx, demand_id,
                             contract=rec.get("effects")) if rec else None
        return self._response(demand_id, rows)

    async def arun_callable(self, demand_id, inputs=None):
        rec = self._lookup(demand_id)
        scope = self._scope(rec, inputs)
        with self._admission(rec, scope) as available:
            if not available:
                return self._busy(demand_id)
            rows = await _lang.arun(rec["do"], scope, self.ctx.api, self.ctx, demand_id,
                                    contract=rec.get("effects")) if rec else None
        return self._response(demand_id, rows)


def _md(ctx):
    """本模块自己的数据目录：数据跟着模块走，不是全系统一个筐。"""
    return ctx.storage.own(__file__)
