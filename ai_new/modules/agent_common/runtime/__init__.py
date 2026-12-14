"""Run demands in the background and apply effects declared by capabilities.

This platform layer accepts only demand IDs and effect descriptors. Capabilities
return proposed writes and follow-up calls as effects for the runtime to execute.
"""
from __future__ import annotations

import sys

from .private import _core


def setup(ctx):
    ctx.runtime = _core.Runtime(ctx)
    # 效果清单能写任意数据根：只给进程内（HTTP 登录补录例外走 direct 直调）。
    ctx.api.register("runtime.apply", ctx.runtime.apply,
                     "执行能力交出的效果清单（写盘/删除/追加/打包/驱动需求）",
                     module="runtime", internal=True)
    ctx.api.register("runtime.dispatch", ctx.runtime.dispatch,
                     "后台跑一条需求：同一把钥匙已在跑，就先置打断、等它退出、再以新输入重跑",
                     module="runtime")
    ctx.api.register("runtime.stream", _route_stream,
                     "读运行期草稿（内存面，不落盘）：视图轮询看模型逐行吐出的正文",
                     module="runtime")
    ctx.api.register("runtime.hooks_health", _route_hooks_health,
                     "钩子轮询健康：线程存活/积压/失败留痕", module="runtime")
    ctx.api.register("runtime.stream_events", _route_stream_events,
                     "SSE 长流：阻塞等待草稿槽变化，事件驱动推草稿快照（内存面，不落盘）",
                     module="runtime", stream=True)
    return True


def start(ctx):
    """全部 setup 完成后拉起常驻钩子轮询：接住后台会话收尾晚到的事件。"""
    ok = ctx.runtime.start_hook_poller()
    health = ctx.api.call("runtime.hooks_health", {}, caller=None)
    print("runtime hook poller started: %s health: %s" % (ok, health), file=sys.stderr)
    return ok


def _route_hooks_health(ctx, payload):
    return ctx.runtime.hooks_health()


def _route_stream(ctx, payload):
    snap = ctx.runtime.stream_get((payload or {}).get("key"))
    if isinstance(snap, dict):
        snap = dict(snap)
        snap["at"] = _iso_stream_at(ctx, snap.get("at"))
    return snap


def _iso_stream_at(ctx, value):
    # 空槽位/缺槽位的 0 是游标占位，不是 1970 时间；对外统一成空值。
    if value is None or value == "" or value == 0:
        return None
    return ctx.clock.iso_value(value)


def _route_stream_events(ctx, payload):
    p = payload or {}
    return ctx.runtime.stream_events(p.get("key"), p.get("cursor"))
