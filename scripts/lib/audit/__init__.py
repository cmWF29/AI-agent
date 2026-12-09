"""审计子命令注册表（纯函数，输入仓库根，输出结构化结果）。

每个子命令统一返回：
    {"name": str, "lines": [人类可读], "data": {...}, "violations": [str]}
--check 时由 scripts/audit.py 依据 violations 决定退出码。
"""
from . import code, demands, gates

SUBS = {
    "modules": code.modules,
    "calls": code.calls,
    "funcs": code.funcs,
    "demands": demands.demands,
    "routes": demands.routes,
    "gates": gates.gates,
    "scenarios": gates.scenarios,
}

__all__ = ["SUBS", "code", "demands", "gates"]
