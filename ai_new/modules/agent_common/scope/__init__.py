"""Normalize project and ticket scope prefixes in one place."""
from __future__ import annotations

from .private import _pure


def _route_resolve(ctx, payload):
    cleaned = _pure.clean(payload)
    if not cleaned.get("ok"):
        return cleaned
    rid = ctx.api.call("store.id", {"value": cleaned.get("value")}, caller=None)
    return {"ok": True, "kind": cleaned.get("kind"), "id": rid.get("id") or ""}


def _route_args(ctx, payload):
    """工具参数边界：project/ticket 是范围，不是字符串；统一在这里归一。

    模型会把整段层路径塞进 project/ticket；如果每个工具各写一套 strip，暗路径
    就会遍地长。工具注册表只调本能力一次，模块拿到的一律是纯标识。
    """
    args = dict((payload or {}).get("args") or {})
    for key, kind in (("project", "project"), ("project_id", "project"),
                      ("ticket", "ticket"), ("ticket_id", "ticket")):
        if not args.get(key):
            continue
        # 只剥层前缀，不在这里小写：工单档案目录按原始大写 `T-...` 落盘，
        # 落盘键则各自走 store.id；边界擅自改大小写会让档案反查失配。
        args[key] = _pure.clean({"raw": args.get(key), "kind": kind}).get("value") or ""
    return {"ok": True, "args": args}


def setup(ctx):
    ctx.api.register("scope.clean", _pure.clean, "项目/工单标识剥层前缀", module="scope")
    ctx.api.register("scope.rel", _pure.rel, "相对路径剥重复层根", module="scope")
    ctx.api.register("scope.resolve", _route_resolve,
                     "项目/工单标识归一后取 canonical id", module="scope")
    ctx.api.register("scope.args", _route_args,
                     "工具参数边界：project/ticket 统一剥层前缀", module="scope")
    return True
