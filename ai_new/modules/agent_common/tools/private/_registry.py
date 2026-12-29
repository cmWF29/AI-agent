"""Manage the tool registry and output policy."""
from __future__ import annotations

from hive_policy import module_text

from hive_policy import tool_parameters

import asyncio


class ToolRegistry:
    def __init__(self, ctx):
        self.ctx = ctx
        self._tools = {}

    def install(self, owner, **handlers):
        """Bind one owner's declarative tools to its handlers or callable demands."""
        path = "builtins.yaml"
        response = self.ctx.api.call("store.read", {"module": owner, "path": path}, caller=None)
        definitions = response.get("value")
        if not isinstance(definitions, dict) or not definitions:
            raise ValueError(f"Missing tool definitions in {owner}/{path}")
        pending = []
        for name, record in definitions.items():
            fn = handlers.pop(name, None)
            if callable(fn) == bool(record.get("demand")):
                raise ValueError(f"{owner}/{path} {name} needs exactly one handler or demand")
            params = tool_parameters(record["params"])
            record = dict(record, params=params)
            fields = [param["name"] for param in params]
            if not record["desc"].strip() or len(fields) != len(set(fields)):
                raise ValueError(f"Check description and duplicate parameters for {owner}/{path} {name}")
            pending.append((name, record, fn))
        if handlers:
            raise ValueError(f"Missing {sorted(handlers)} in {owner}/{path}")
        for name, record, fn in pending:
            self.register(name, fn=fn, module=owner.split("/")[-1], **record)

    def parameter(self, tool, key):
        return next(p for p in self._tools[tool]["params"] if p["name"] == key)

    def variants(self, tool, key):
        return self.parameter(tool, key)["variants"]

    def register(self, name, desc, params, fn, module=None, kinds=None, demand=None, deps=None, builtin=True,
                 result_reader=None, available=None, returns=None, process=False):
        if type(process) is not bool or (process and (demand or not callable(fn))):
            raise ValueError("Only a process handler can declare process=True: " + name)
        if isinstance(demand, dict):
            actions = next((p.get("variants") for p in params if p["name"] == "action" and p.get("required")), None)
            if not actions or demand.keys() != actions.keys() or not all(isinstance(v, str) and v for v in demand.values()):
                raise ValueError("Each action needs one declared demand for " + name)
        if name in self._tools:
            raise ValueError("tool already registered: " + name)
        if result_reader is not None and (not isinstance(result_reader, str) or not result_reader.strip()):
            raise ValueError("Expected a tool name for result_reader.")
        if returns is not None and (not isinstance(returns, dict) or not returns.get("summary")
                                    or not all(isinstance(v, str) and v.strip() for v in returns.values())):
            raise ValueError("Invalid tool receipt definition: " + name)
        self._tools[name] = {
            "returns": returns or {}, "process": process,
            "name": name, "desc": desc, "params": params or [],
            "fn": fn, "available": available, "module": module or "", "kinds": kinds, "demand": demand,
            "deps": deps or {}, "builtin": builtin, "result_reader": result_reader,
        }
        return name

    def has(self, name):
        return name in self._tools

    def list_tools(self, session=None):
        return [
            {"name": t["name"], "desc": t["desc"], "module": t["module"],
             "params": t["params"],
             "returns": t["returns"], "kinds": t["kinds"], "deps": t["deps"],
             "builtin": t["builtin"], **({"process": True} if t["process"] else {}),
             **({"result_reader": t["result_reader"]} if t["result_reader"] else {})}
            for t in sorted(self._tools.values(), key=lambda x: x["name"])
            if t["builtin"] and (session is None or not t["available"] or t["available"](session))
        ]

    def label_references(self, project, *, include_mcp):
        """Inspect registrations in this project for label validation, never for dispatch."""
        from . import _commands, _mcp

        items = self.list_tools()
        if project:
            _commands.expose(self.ctx, project, items, _commands.RESERVED)
            if include_mcp:
                _mcp.expose(self.ctx, project, items, _commands.RESERVED)
        return items

    async def execute(self, name, args, session=None, defer=False):
        if name not in self._tools:
            raise self.ctx.ApiError(module_text("agent_common/tools", "tool_missing", name=name),
                                    code="no_tool", status=404)
        t = self._tools[name]
        args = dict(args or {})
        demand = t.get("demand")
        if isinstance(demand, dict):
            action = args.pop("action", None)
            if not isinstance(action, str) or action not in demand:
                return dict(ok=False, code="bad_request", error=module_text("agent_common/tools", "invalid_action", actions=", ".join(demand)))
            variant = self.variants(name, "action")[action]
            required = set(variant.get("required", ()))
            allowed = required.union(variant.get("optional", ()))
            if args.keys() - allowed or required - args.keys():
                return dict(ok=False, code="bad_request", error=module_text("agent_common/tools", "invalid_fields", name=name, action=action, required=sorted(required), allowed=sorted(allowed)))
            demand = demand[action]
        if isinstance(session, dict):
            binding = (session.get("tool_bindings") or {}).get(name)
            if binding:
                if args.keys() & binding.keys():
                    return dict(ok=False, code="bound_arguments", error=module_text("agent_common/tools", "bound_fields"))
                args.update(binding)
            if demand:
                fields = self.ctx.demand_engine.input_fields(demand)
                for key, src in (("id", "ticket"), ("ticket", "ticket"), ("session", "id")):
                    if key in fields and key not in args and session.get(src):
                        args[key] = session[src]
        # 范围参数只在工具边界归一一次：project/ticket 允许纯 id 或层路径，
        # 模块拿到的永远是 canonical id，不再各自写 strip。
        args = self.ctx.api.call("scope.args", {"args": args}, caller=None).get("args") or args
        if demand:
            if defer:
                # 组合一律写成需求：注册表只声明"该跑哪个需求"，伸手的是需求身份
                return {"ok": True, "deferred": True, "demand": demand,
                        "input": args}
            return await self.ctx.runtime.acall(demand, args)
        fn = t["fn"]
        if asyncio.iscoroutinefunction(fn):
            result = await fn(self.ctx, args or {}, session=session)
        else:
            result = fn(self.ctx, args or {}, session=session)
        if isinstance(result, dict) and result.get("deferred"):
            return dict(result, ok=False, deferred=False, code="unexpected_deferred",
                        error=result.get("error") or module_text("agent_common/tools", "unexpected_deferred"))
        if t["process"]:
            if not isinstance(result, dict):
                return dict(ok=False, code="missing_exit", error=module_text("agent_common/tools", "missing_exit"))
            if result.get("ok") is False:
                return result
            if type(result.get("code")) is not int:
                return dict(result, ok=False, code=result.get("code") or "missing_exit",
                            error=result.get("error") or module_text("agent_common/tools", "missing_exit"))
            if result.get("killed") or result["code"] != 0:
                return dict(result, ok=False)
        return result
