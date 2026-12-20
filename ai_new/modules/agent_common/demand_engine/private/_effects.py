"""Validate the complete write and dispatch plan before applying its first effect."""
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
    if not isinstance(plan, dict) or not plan.get("modules"):
        return {"ok": False, "code": "effect_contract_missing",
                "error": "Declare the allowed write targets in effects.modules."}
    modules = plan.get("modules") or {}
    allowed_modules = {str(k): _kind_list(v) for k, v in modules.items() if k}
    allowed_demands = {str(x) for x in (plan.get("demands") or []) if x}
    items = effects if isinstance(effects, list) else ([effects] if effects else [])
    seen_modules = set()
    for item in items:
        if not isinstance(item, dict):
            return {"ok": False, "code": "effect_contract_invalid",
                    "error": "Supply an object for each effect.", "effect": item}
        kind = str(item.get("kind") or "")
        if kind in _NESTED:
            target = str(item.get("id") or "")
            if target not in allowed_demands:
                return {"ok": False, "code": "effect_contract_nested",
                        "error": "Undeclared %s target in effects.demands: %s" % (kind, target),
                        "effect": item}
            continue
        module = str(item.get("module") or "")
        if kind == "session_recover":
            if module != "agent/logs":
                return {"ok": False, "code": "effect_contract_module",
                        "error": "Session recovery can only write agent/logs.", "effect": item}
            if item.get("id") not in allowed_demands:
                return {"ok": False, "code": "effect_contract_nested",
                        "error": "Declare the recovery target in effects.demands before scheduling a ticket.", "effect": item}
        if module not in allowed_modules:
            return {"ok": False, "code": "effect_contract_module",
                    "error": "Check the target %s against effects.modules." % (module or "<missing>"),
                    "effect": item}
        kinds = allowed_modules[module]
        if kinds != "*" and kind not in kinds:
            return {"ok": False, "code": "effect_contract_kind",
                    "error": "Target %s does not allow %s. Inspect effects.modules." % (module, kind),
                    "effect": item}
        seen_modules.add(module)
    for module in (plan.get("require") or []):
        if str(module) not in seen_modules:
            return {"ok": False, "code": "effect_contract_required",
                    "error": "Required target %s has no effect. Review the write plan." % module,
                    "effect": {"module": str(module)}}
    return {"ok": True, "modules": sorted(seen_modules), "count": len(items)}
