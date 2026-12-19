"""需求落盘契约：一条需求必须显式声明它拥有哪些落盘副作用。

模块可以算路径、算内容，但**不能替需求决定跨模块业务边界**。运行时对照本契约
校验 `runtime.apply` 的 effect 串：模块声明外的模块、未申报的 kind、未申报的
嵌套 demand/dispatch，一律拒绝，不落盘。

契约形状（需求 YAML 顶层）：

    effects:
      modules:
        agent/projects: [write, remove]
        agent/tickets: [remove_dir]
      demands: [ticket-message]
      require: [agent/tickets, agent/logs]

`modules` 是「这条需求允许写哪些模块、允许哪些效果类型」；`demands` 是允许
触发的嵌套需求；`require` 是必须出现的模块（防止级联被悄悄漏掉）。
"""
from __future__ import annotations

_NESTED = {"demand", "dispatch"}


def _kind_list(value):
    if value == "*":
        return "*"
    if isinstance(value, str):
        return {value}
    if isinstance(value, (list, tuple, set)):
        return {str(x) for x in value if x}
    return set()


def check(plan, effects):
    """校验 effect 串是否完全落在需求声明的所有权内。

    返回 {"ok": True} 或 {"ok": False, "code", "error", "effect"}；纯函数，不读盘。
    """
    if not isinstance(plan, dict) or not plan.get("modules"):
        return {"ok": False, "code": "effect_contract_missing",
                "error": "需求没有声明 effects.modules：模块不能替需求决定落盘边界"}
    modules = plan.get("modules") or {}
    allowed_modules = {str(k): _kind_list(v) for k, v in modules.items() if k}
    allowed_demands = {str(x) for x in (plan.get("demands") or []) if x}
    items = effects if isinstance(effects, list) else ([effects] if effects else [])
    seen_modules = set()
    for item in items:
        if not isinstance(item, dict):
            return {"ok": False, "code": "effect_contract_invalid",
                    "error": "effect 必须是对象", "effect": item}
        kind = str(item.get("kind") or "")
        if kind in _NESTED:
            target = str(item.get("id") or "")
            if target not in allowed_demands:
                return {"ok": False, "code": "effect_contract_nested",
                        "error": "嵌套 %s 未在需求 effects.demands 声明: %s" % (kind, target),
                        "effect": item}
            continue
        module = str(item.get("module") or "")
        if kind == "session_recover":
            if module != "agent/logs":
                return {"ok": False, "code": "effect_contract_module",
                        "error": "Session recovery can only write agent/logs.", "effect": item}
            if item.get("resume") and "session-run" not in allowed_demands:
                return {"ok": False, "code": "effect_contract_nested",
                        "error": "Resuming a session requires session-run in effects.demands.", "effect": item}
        if module not in allowed_modules:
            return {"ok": False, "code": "effect_contract_module",
                    "error": "模块 %s 不在需求 effects.modules 内" % (module or "（空）"),
                    "effect": item}
        kinds = allowed_modules[module]
        if kinds != "*" and kind not in kinds:
            return {"ok": False, "code": "effect_contract_kind",
                    "error": "模块 %s 的 %s 效果未在需求 effects.modules 声明" % (module, kind),
                    "effect": item}
        seen_modules.add(module)
    for module in (plan.get("require") or []):
        if str(module) not in seen_modules:
            return {"ok": False, "code": "effect_contract_required",
                    "error": "需求声明必须落盘的模块 %s 没有产生任何 effect" % module,
                    "effect": {"module": str(module)}}
    return {"ok": True, "modules": sorted(seen_modules), "count": len(items)}
