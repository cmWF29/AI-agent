"""Bind local handlers, enforce API schemas and check the identity of nested callers."""
from __future__ import annotations

from hive_policy import policy

import asyncio
import concurrent.futures
import contextvars
import inspect
import threading

from ._structures import Structures


# 调用方身份：handler 执行期间由注册表写入，供模块内部欠声明 caller 的调用自动补齐。
# 这样"模块直调他人能力"从"不传 caller 就放行"变成"身份可判定、必须登记"。
_SCOPE = contextvars.ContextVar("api_caller_scope", default="")

# 公共能力件：任何模块都可用（配置、时钟、编解码、存储、路由表、主机读数…）。
# 台账只管"业务模块之间"的直调，平台件不该让台账变成一锅粥。
PLATFORM_UTILS = frozenset((
    "config", "clock", "codec", "store", "api", "net", "exec",
    "llm", "runtime", "demand_engine", "tools"))


class Registry:
    settle_worker = contextvars.ContextVar("settle_worker", default=None)

    def __init__(self, ctx):
        self.ctx = ctx
        self._routes = {}
        self._contracts = None
        self._contracts_seen = -1   # 缓存对应的已装模块数
        self.structures = None
        self._calls = None          # 跨模块直调台账（internal-calls.yaml）
        self._calls_seen = -1
        self._platform = None       # 平台入口准入表（platform-routes.yaml 的 routes 段）
        self._platform_seen = -1
        self._platform_caller_table = None  # 平台组件身份台账缓存（platform-routes.yaml 的 platform_callers 段）
        self._platform_caller_table_seen = -1
        self._violations = []       # 未登记的直调证据（warn 模式收集）
        self._loop = None
        self._loop_lock = threading.Lock()
        self._sync_pool = None

    def _cfg_int(self, key, default):
        cfg = getattr(self.ctx, "cfg", None) or {}
        rt = cfg.get("runtime") or {}
        try:
            return int(rt.get(key) or default)
        except (TypeError, ValueError):
            return default

    def _cfg_str(self, section, key, default):
        cfg = getattr(self.ctx, "cfg", None) or {}
        sec = cfg.get(section) or {}
        value = sec.get(key)
        return str(value) if value not in (None, "") else default

    def _executor(self):
        if self._sync_pool is None:
            with self._loop_lock:
                if self._sync_pool is None:
                    self._sync_pool = concurrent.futures.ThreadPoolExecutor(
                        max_workers=self._cfg_int("api_workers", policy.defaults.runtime.api_workers), thread_name_prefix="api")
        return self._sync_pool

    def shutdown(self):
        with self._loop_lock:
            if self._loop is not None and not self._loop.is_closed():
                self._loop.call_soon_threadsafe(self._loop.stop)
            if self._sync_pool is not None:
                self._sync_pool.shutdown(wait=False, cancel_futures=True)

    def _ensure_loop(self):
        """进程级事件循环：惰性建在专属守护线程上，供同步壳桥接异步路由。

        桥接同步路由的执行器用有界池，容量由 config.runtime.api_workers 显性声明；
        避免默认池线程被并发建单占满、嵌套协程回投 loop 时无人跑同步子能力形成循环等待。
        """
        if self._loop is None:
            pool = self._executor()
            with self._loop_lock:
                if self._loop is None:
                    loop = asyncio.new_event_loop()
                    loop.set_default_executor(pool)
                    def serve():
                        try:
                            loop.run_forever()
                        finally:
                            loop.close()

                    t = threading.Thread(target=serve, daemon=True,
                                         name="api-loop")
                    t.start()
                    self._loop = loop
        return self._loop

    def _adapt(self, fn):
        """传输层统一以 handler(ctx, payload) 调用；单参新签名在这里包成两参。"""
        import inspect
        params = [p for p in inspect.signature(fn).parameters.values()
                  if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD, p.VAR_POSITIONAL)]
        required = [p for p in params if p.default is inspect.Parameter.empty]
        if len(required) >= 2:
            return fn
        return lambda ctx, payload: fn(payload)

    def register(self, name, fn, doc="", module=None, internal=False):
        if self.structures is not None:
            raise ValueError("Cannot add routes after binding structures")
        if name in self._routes:
            raise ValueError("route already registered: " + name)
        self._routes[name] = {"fn": self._adapt(fn),
                              "owner": module or name.split(".")[0],
                              "is_async": asyncio.iscoroutinefunction(fn),
                              "doc": doc, "module": module or name.split(".")[0],
                              "internal": bool(internal)}
        return name

    def substitute(self, name, fn):
        """替换同一条路由的实现（契约不变）：通信方式可换，调用方无感。"""
        if name not in self._routes:
            raise ValueError("route not registered: " + name)
        self._routes[name]["fn"] = self._adapt(fn)
        self._routes[name]["is_async"] = asyncio.iscoroutinefunction(fn)
        return name

    def routes(self):
        contracts = self._load_contracts()
        items = []
        for name, r in sorted(self._routes.items()):
            if r.get("internal"):
                continue
            spec = contracts.get(name) or {}
            items.append({"name": name, "doc": r["doc"], "module": r["module"],
                          "in": sorted((spec.get("in") or {}).keys()),
                          "out": sorted(self.structures.names(self.structures.outputs[name])
                                        if self.structures else spec.get("out") or {})})
        return items

    def route(self, name):
        """按名取一条路由（不存在返回 None）。"""
        return self._routes.get(name)

    def _load_contracts(self):
        """逐模块读 `data/api.yaml`：谁提供能力，谁声明它收发什么。"""
        loaded = getattr(self.ctx, "loaded", None) or {}
        # 装配是逐步进行的：早期调用只能看到已装好的一部分模块，缓存会残缺。
        # 所以缓存的"有效期"绑在已装模块数上，装配完成后再读一次就补齐。
        if self._contracts is not None and self._contracts_seen == len(loaded):
            return self._contracts
        found = {}
        for name, mod in sorted(loaded.items()):
            try:
                md = self.ctx.storage.own(mod.__file__)
            except Exception:  # noqa: BLE001 —— 装配早期 storage 可能还没装填
                continue
            try:
                if not md.exists("api.yaml"):
                    continue
                raw = md.read_text("api.yaml")
            except Exception:  # noqa: BLE001
                continue
            rec = self.ctx.codec.yaml_decode(raw or "{}")["value"] or {}
            for route, spec in (rec.get("routes") or {}).items():
                if route in found or not route.startswith(name + "."):
                    raise ValueError(f"Duplicate or misplaced route {name}/{route}")
                found[route] = spec or {}
        # 装配早期 storage/codec 可能还没装填，读不到就当没读，不缓存空表
        if found or not loaded:
            self._contracts = found
            self._contracts_seen = len(loaded)
        return self._contracts or {}

    def contract(self, name):
        return self._load_contracts().get(name) or {}

    def bind_contracts(self):
        contracts = self._load_contracts()
        mismatch = contracts.keys() ^ self._routes.keys()
        if mismatch:
            raise ValueError(f"Routes and data/api.yaml disagree: {sorted(mismatch)}")
        raw = self.ctx.storage.own(__file__).read_text("structures.yaml")
        self.structures = Structures(self.ctx.codec.yaml_decode(raw)["value"], contracts)

    def _input(self, name, payload):
        data = {} if payload is None else payload
        return self.structures.request(name, data) if self.structures else data

    def _output(self, name, payload, result):
        return self.structures.response(name, payload, result) if self.structures else result

    def _group_of(self, owner):
        """模块属于哪个组：agent_common 是平台件，其余组是业务件。"""
        mod = (getattr(self.ctx, "loaded", None) or {}).get(owner)
        segs = str(getattr(mod, "__file__", "") or "").replace("\\", "/").split("/")
        if "modules" in segs:
            i = segs.index("modules")
            if len(segs) > i + 2:
                return segs[i + 1]
        return ""

    def _implicit_caller(self):
        """没显式传 caller 时：按当前 handler 的所属模块判定。

        平台件（agent_common）归 platform:*，业务件归 module:*，装配期归 platform:boot。
        """
        owner = _SCOPE.get()
        if not owner:
            return "platform:boot"
        return ("platform:" + owner) if self._group_of(owner) == "agent_common" else ("module:" + owner)

    def _internal_calls(self):
        """Read the exact allowed routes for each business module."""
        loaded = len(getattr(self.ctx, "loaded", None) or {})
        if self._calls is not None and self._calls_seen == loaded:
            return self._calls
        found = {}
        try:
            md = self.ctx.storage.own(__file__)
            raw = md.read_text("internal-calls.yaml") if md.exists("internal-calls.yaml") else ""
            rec = self.ctx.codec.yaml_decode(raw or "{}")["value"] or {}
            for row in rec.get("calls") or []:
                found[row.get("caller") or ""] = tuple(row.get("targets") or ())
        except Exception:  # noqa: BLE001 —— 装配早期读不到台账，按空表收口
            found = {}
        if found or not loaded:
            self._calls = found
            self._calls_seen = loaded
        return self._calls or {}

    def violations(self):
        """warn 模式下收集到的未登记直调证据（caller 模块 + 目标路由）。"""
        return list(self._violations)

    def _platform_routes(self):
        """平台入口准入表：路由名 -> 调用方档位（http-gate/http-frontend/view/internal…）。

        HTTP 边界用这张表判「这个路由能不能被外部直接点名」，而不是把整个平台身份一律放行。
        """
        loaded = len(getattr(self.ctx, "loaded", None) or {})
        if self._platform is not None and self._platform_seen == loaded:
            return self._platform
        found = {}
        try:
            md = self.ctx.storage.own(__file__)
            raw = md.read_text("platform-routes.yaml") if md.exists("platform-routes.yaml") else ""
            rec = self.ctx.codec.yaml_decode(raw or "{}")["value"] or {}
            for name, row in (rec.get("routes") or {}).items():
                found[name] = str((row or {}).get("caller") or "")
        except Exception:  # noqa: BLE001 —— 装配早期读不到准入表，按空表收口（空表=全拒，不安全方向相反）
            found = {}
        if found or not loaded:
            self._platform = found
            self._platform_seen = loaded
        return found

    def _platform_callers(self):
        """平台组件身份台账：platform-routes.yaml 的 platform_callers 段（组件名 -> 登记原因）。

        与 routes 段分工：routes 管"某条路由能否被外部点名"（caller 档位 http-*/view/…），
        platform_callers 管"某个 platform:<组件> 身份是否存在、是否允许发起调用"。
        前缀 platform: 本身不再是信任凭证：组件名必须在此显式登记具体组件与原因。
        """
        loaded = len(getattr(self.ctx, "loaded", None) or {})
        if self._platform_caller_table is not None and self._platform_caller_table_seen == loaded:
            return self._platform_caller_table
        found = {}
        try:
            md = self.ctx.storage.own(__file__)
            raw = md.read_text("platform-routes.yaml") if md.exists("platform-routes.yaml") else ""
            rec = self.ctx.codec.yaml_decode(raw or "{}")["value"] or {}
            for component, row in (rec.get("platform_callers") or {}).items():
                found[str(component)] = str((row or {}).get("reason") or "")
        except Exception:  # noqa: BLE001 —— 装配早期读不到台账，按空表收口（与 _platform_routes 同策略）
            found = {}
        if found or not loaded:
            self._platform_caller_table = found
            self._platform_caller_table_seen = loaded
        return found

    def _authorize(self, name, caller):
        """身份规则：需求引擎与平台件放行；模块只能调自己或在台账里登记的目标。"""
        caller = caller or self._implicit_caller()
        if caller in ("demand_engine", "boot"):
            return
        if caller == "platform:http":
            # 外部请求落到 HTTP 边界：只放行准入表里声明为"给人/给页面看"的出口。
            # 业务能力必须经需求编排才产生 effect，直调会跳过 effect，返回成功回执但实体没落盘。
            entries = self._platform_routes()
            tier = entries.get(name, "")
            if tier.startswith("http-") or tier == "view" or tier.startswith("view/"):
                return
            raise self.ctx.ApiError(
                "业务能力不对外直调，请走需求编排（POST /api/rpc/demand_engine/run）：%s" % name,
                code="no_effect_context", status=400)
        if caller.startswith("platform:"):
            # 平台身份不再靠 "platform:" 前缀无条件放行：组件名必须在
            # platform-routes.yaml 的 platform_callers 段登记（具体组件 + 原因）。
            # platform:http 的路由级准入已在上方分支处理；这里收口其余平台组件
            # （本机 IPC 服务端 api-server、装配/无 scope 兜底 boot、各平台能力件等）。
            registered = self._platform_callers()
            component = caller.split(":", 1)[1]
            if component in registered:
                return
            raise self.ctx.ApiError(
                "平台调用方未登记: %s（platform:* 必须在 platform-routes.yaml 的 "
                "platform_callers 登记具体组件名与原因；前缀不再等于放行）" % caller,
                code="platform_caller_unregistered", status=403)
        if caller.startswith("module:"):
            owner = caller.split(":", 1)[1]
            if owner == "agent_test":
                return
            target = name.split(".", 1)[0]
            if owner == target:
                return
            if target in PLATFORM_UTILS:
                return
            if name in self._internal_calls().get(owner, ()):
                return
            if self._cfg_str("api", "internal_call_mode", "warn") == "enforce":
                raise self.ctx.ApiError(
                    "Undeclared call from %s to %s. Check the owning demand and internal-calls.yaml. "
                    "Do not grant access to an entire module."
                    % (owner, name), code="internal_call_unregistered", status=403)
            if len(self._violations) < policy.engine.violations:
                self._violations.append({"caller": owner, "route": name})
            return
        raise self.ctx.ApiError(
            "能力只能由需求调用: %s -> %s" % (caller, name),
            code="module_call_forbidden", status=403)

    def _route(self, name, caller):
        if name not in self._routes:
            raise self.ctx.ApiError("API 不存在: %s" % name, code="no_route", status=404)
        self._authorize(name, caller)
        return self._routes[name]

    # ---- 作用域包装：handler 执行期间把"谁在调"写进 contextvar ----

    def _scoped(self, route, ctx, payload):
        token = _SCOPE.set(route["owner"])
        try:
            return route["fn"](ctx, payload)
        finally:
            _SCOPE.reset(token)

    async def _ascoped(self, route, ctx, payload):
        token = _SCOPE.set(route["owner"])
        try:
            result = route["fn"](ctx, payload)
            return await result if inspect.isawaitable(result) else result
        finally:
            _SCOPE.reset(token)

    def call(self, name, payload=None, caller=None, direct=False):
        route = self._route(name, caller)
        record = self._input(name, payload)
        if route["is_async"]:
            job = self._ascoped(route, self.ctx, record)
            result = asyncio.run_coroutine_threadsafe(job, self._ensure_loop()).result()
        else:
            result = self._scoped(route, self.ctx, record)
        return self._output(name, record, result)

    async def acall(self, name, payload=None, caller=None, direct=False):
        route = self._route(name, caller)
        record = self._input(name, payload)
        if route["is_async"]:
            result = await self._ascoped(route, self.ctx, record)
        elif direct:
            result = self._scoped(route, self.ctx, record)
        else:
            job = asyncio.get_running_loop().run_in_executor(
                self._executor(), contextvars.copy_context().run, self._scoped, route, self.ctx, record)
            # An exclusive caller must retain its claim until a running mutation finishes.
            settle = self.settle_worker.get()
            result = await settle(job) if settle else await job
        return self._output(name, record, result)
