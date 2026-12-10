"""健康模块：探针与聚合的纯计算；uptime 起点在装配期注入。"""
from __future__ import annotations

from .private import _pure

_MOUNT = {"started": 0.0, "modules": []}


def setup(ctx):
    """装配入口：只收数据（起点先占位，模块清单在 start 期补齐）。"""
    _MOUNT["started"] = 0.0
    _MOUNT["modules"] = []

    def _with_mount(fn, payload):
        started = (payload or {}).get("started")
        if started is not None and not isinstance(started, (int, float)):
            raise ctx.ApiError("health 的 started 必须是秒数，收到 %s"
                               % type(started).__name__, code="bad_input", status=400)
        data = dict(mount())
        data["now"] = ctx.clock.now()["ts"]
        if payload:
            data.update(payload)
        return fn(data)

    for name, fn in [("health.live", _pure.live), ("health.assemble", _pure.assemble)]:
        ctx.api.register(name, lambda c, p, fn=fn: _with_mount(fn, p), module="health")
    # 就绪是"能不能干活"，与存活（进程还在）分开：进程活着但存储不可写时，
    # 重启没有意义，先让探针看见 ready=false 与原因。
    ctx.api.register("health.ready", _route_ready,
                     "就绪探针：配置/需求引擎/存储/时钟逐项探测，全通过才算能对外服务",
                     module="health")
    return True


def _probe(name, fn):
    try:
        return {"name": name, "ok": True, "detail": str(fn())}
    except Exception as exc:  # noqa: BLE001 —— 探针失败本身就是结果，不外抛
        return {"name": name, "ok": False, "detail": "%s: %s" % (type(exc).__name__, exc)}


def _route_ready(ctx, payload):
    checks = [
        _probe("config", lambda: "sections=%d" % len(ctx.cfg or {})),
        _probe("demand_engine", lambda: "demands=%d" % len(ctx.demand_engine.items())),
        _probe("storage", lambda: "own=%s" % bool(ctx.storage.own(__file__))),
        _probe("clock", lambda: "now=%d" % int(ctx.clock.now()["ts"])),
    ]
    got = _pure.ready({"checks": checks})
    if not got["ok"]:
        # 探针不是业务失败，但它必须让编排器拿到非 2xx：否则"能接流量"的判断永远为真。
        got.update({"code": "not_ready", "status": 503,
                    "error": "未就绪：%s" % "、".join(got["failed"])})
    return got


def start(ctx):
    """上线入口：起点与模块清单都是数据，一次性注入。"""
    _MOUNT["started"] = ctx.clock.now()["ts"]
    _MOUNT["modules"] = sorted(ctx.loaded)
    return True


def mount():
    """装配数据：谁要算 uptime，就把这份数据当入参传进来。"""
    return dict(_MOUNT)
