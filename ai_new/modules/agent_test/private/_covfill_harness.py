"""coverage-fill 补测共用的轻量公共 API 装配器。

与既有约定一致：假 ctx（api/storage/clock/tools 桩）+ 真实模块 ``setup(ctx)`` 完成
路由注册；测试只通过 ``ctx.api.call("<route>", payload)`` 调注册后的 handler，
不导入、不直接调用模块的下划线私有函数。

- ``RegistryApi``：``register`` 收集 handler，``call`` 优先分发到已注册路由，
  其余下游能力（store/config/clock 之外的跨模块调用）走 ``stubs`` / ``fallback``。
- ``StubCtx``：挂真实 ``_clock``（路由层时间成形依赖它）与 ``ToolsStub``。
- 异步 handler（如 demand_engine.resolve）在同步测试里用 asyncio.run 驱动。
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402


class ApiError(Exception):
    """与生产 ctx.ApiError 同形：code/status 供路由层抛出。"""

    def __init__(self, message="", code="bad_request", status=400):
        super().__init__(message)
        self.code = code
        self.status = status


class RegistryApi:
    """注册式 api 桩：register 存 handler，call 先命中注册路由，再查下游桩。"""

    def __init__(self, ctx):
        self.ctx = ctx
        self.handlers = {}
        self.stubs = {}
        self.fallback = None
        self.calls = []

    def register(self, name, fn, desc=None, module=None, internal=False, **kwargs):
        self.handlers[name] = fn

    def substitute(self, route, fn):
        self.stubs[route] = fn

    def call(self, route, payload=None, caller=None):
        payload = dict(payload or {})
        self.calls.append((route, payload))
        handler = self.handlers.get(route)
        if handler is not None:
            out = handler(self.ctx, payload)
            if asyncio.iscoroutine(out):
                out = asyncio.run(out)
            return out
        stub = self.stubs.get(route)
        if stub is not None:
            return stub(self.ctx, payload) if callable(stub) else stub
        if self.fallback is not None:
            return self.fallback(route, payload, caller)
        raise AssertionError("未装配的下游路由: %s" % route)


class ToolsStub:
    """ctx.tools 桩：记录注册的工具/需求，可模拟 has 命中（跳过重复注册）。"""

    def __init__(self, has_names=()):
        self._has = set(has_names)
        self.registered = []
        self.demands = []

    def has(self, name):
        return name in self._has

    def register(self, name, desc, params, fn, module=None, kinds=None,
                 builtin=False, **kwargs):
        self.registered.append((name, fn, kwargs))

    def register_demand(self, name, desc, params, demand=None, module=None,
                        kinds=None, **kwargs):
        self.demands.append((name, demand, kwargs))


class HooksStub:
    """ctx.hooks 桩：setup 阶段只登记延迟钩子点，测试不触发真实事件总线。"""

    def __init__(self):
        self.points = []

    def point(self, name, fields=(), defer=False, **kwargs):
        self.points.append((name, tuple(fields), defer))

    def on(self, *args, **kwargs):
        return None

    def emit(self, *args, **kwargs):
        return None

    def fire(self, *args, **kwargs):
        return None


class StubCtx:
    """最小 ctx：api 注册分发 + 真实 clock + tools/hooks 桩；其余属性按需注入。"""

    ApiError = ApiError

    def __init__(self, **kwargs):
        self.api = RegistryApi(self)
        self.clock = _clock
        self.tools = ToolsStub()
        self.hooks = HooksStub()
        self.demand_engine = None
        for key, value in kwargs.items():
            setattr(self, key, value)


def boot(module_path, tools=None, stubs=None, fallback=None, **ctx_kwargs):
    """导入模块、建 ctx、装桩、跑 setup，返回 (module, ctx)。

    module_path 形如 ``ai_new.modules.agent_common.ops``。stubs/fallback 必须在
    setup 之前就位：部分模块在 setup 注册工具时就会读 messages.yaml/config。
    """
    import importlib

    module = importlib.import_module(module_path)
    ctx = StubCtx(**ctx_kwargs)
    if tools is not None:
        ctx.tools = tools
    if stubs:
        ctx.api.stubs.update(stubs)
    if fallback is not None:
        ctx.api.fallback = fallback
    module.setup(ctx)
    return module, ctx


def json_decode_stub(text):
    import json

    try:
        return {"ok": True, "value": json.loads(text)}
    except (ValueError, TypeError):
        return {"ok": False, "value": None}
