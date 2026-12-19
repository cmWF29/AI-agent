"""Manage the tool registry and output policy."""
from __future__ import annotations

import asyncio


class ToolRegistry:
    def __init__(self, ctx):
        self.ctx = ctx
        self._tools = {}

    def register_demand(self, name, desc, params, demand, module=None, kinds=None, deps=None, builtin=True,
                        result_reader=None):
        """工具就是一个需求 id：执行=跑那条需求，工具本身不再持有实现。"""
        return self.register(name, desc, params, None, module=module,
                             kinds=kinds, demand=demand, deps=deps, builtin=builtin, result_reader=result_reader)

    def register(self, name, desc, params, fn, module=None, kinds=None, demand=None, deps=None, builtin=True,
                 result_reader=None, available=None):
        if name in self._tools:
            raise ValueError("tool already registered: " + name)
        if result_reader is not None and (not isinstance(result_reader, str) or not result_reader.strip()):
            raise ValueError("Expected a tool name for result_reader.")
        self._tools[name] = {
            "name": name, "desc": desc, "params": params or [],
            "fn": fn, "available": available, "module": module or "", "kinds": kinds, "demand": demand,
            "deps": deps or {}, "builtin": builtin, "result_reader": result_reader,
        }
        return name

    def has(self, name):
        return name in self._tools

    def external_demand(self, name):
        entry = self._tools.get(name)
        if entry and not entry["builtin"]:
            return entry["demand"]

    def list_tools(self, session=None):
        return [
            {"name": t["name"], "desc": t["desc"], "module": t["module"],
             "params": t["params"], "kinds": t["kinds"], "deps": t["deps"],
             "builtin": t["builtin"], **({"result_reader": t["result_reader"]} if t["result_reader"] else {})}
            for t in sorted(self._tools.values(), key=lambda x: x["name"])
            if t["builtin"] and (session is None or not t["available"] or t["available"](session))
        ]

    def tools_for(self, kind):
        # 工具可用性不做会话类型收口：kind 只留作视图元数据，不再过滤。
        return list(self._tools.values())

    def pick(self, allow, kind):
        """工具名单全量放行：岗位名单/会话类型都不裁剪，项目禁用由路由层收口。"""
        return [{"name": t["name"], "desc": t["desc"],
                 "params": t["params"], "module": t["module"],
                 **({"result_reader": t["result_reader"]} if t["result_reader"] else {})}
                for t in self._tools.values()]

    def _tpl(self):
        row = self.ctx.api.call("store.read", {
            "module": "agent_common/tools", "path": "messages.yaml"}, caller=None)
        return row.get("value") or {}

    async def execute(self, name, args, session=None, defer=False):
        tpl = self._tpl()
        if name not in self._tools:
            t = tpl.get("tool_missing") or ""
            raise self.ctx.ApiError(t.format(name=name) if t else "",
                                    code="no_tool", status=404)
        t = self._tools[name]
        args = dict(args or {})
        if isinstance(session, dict):
            binding = (session.get("tool_bindings") or {}).get(name)
            if binding:
                if args.keys() & binding.keys():
                    return dict(ok=False, code="bound_arguments", error="Omit fields supplied by the current session.")
                args.update(binding)
            if (args.get("layer") == "project" and session.get("project") and
                    any(p.get("name") == "project" and p.get("format") == "scope-id" for p in t["params"])):
                args.setdefault("project", session["project"])
            # 会话上下文是工具参数的缺省落点：模型显式给的优先，其余由会话记录补
            for key, src in (("id", "ticket"), ("ticket", "ticket"),
                             ("role", "role"), ("session", "id")):
                if key == "id" and t["module"] != "tickets":
                    continue
                if not args.get(key) and session.get(src):
                    args[key] = session[src]
        # 范围参数只在工具边界归一一次：project/ticket 允许纯 id 或层路径，
        # 模块拿到的永远是 canonical id，不再各自写 strip。
        args = self.ctx.api.call("scope.args", {"args": args}, caller=None).get("args") or args
        if t.get("demand"):
            if defer:
                # 组合一律写成需求：注册表只声明"该跑哪个需求"，伸手的是需求身份
                args.setdefault("tool", t["name"])
                return {"ok": True, "deferred": True, "demand": t["demand"],
                        "input": args}
            args.setdefault("tool", t["name"])
            result = await self.ctx.runtime.acall(t["demand"], args)
        else:
            fn = t["fn"]
            if asyncio.iscoroutinefunction(fn):
                result = await fn(self.ctx, args or {}, session=session)
            else:
                result = fn(self.ctx, args or {}, session=session)
        # 落盘是有副作用的业务动作：工具注册表不隐式写盘；
        # 大输出要不要留存、存到哪、怎么存，由需求显式调 store 能力决定。
        return result
