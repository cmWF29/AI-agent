"""需求与路由侧审计。"""
import ast
from pathlib import Path

import yaml

DEMAND_DIR = Path("ai_new/modules/agent_common/demand_engine/data/demands")


def demand_files(root: Path) -> list:
    return sorted((root / DEMAND_DIR).glob("*.yaml"))


def _walk_calls(node, out: list):
    """递归收集需求语句树里的 call/send 目标（when/foreach 块也算）。"""
    if isinstance(node, dict):
        if isinstance(node.get("call"), str):
            out.append(node["call"])
        if isinstance(node.get("send"), str):
            out.append(node["send"])
        for v in node.values():
            _walk_calls(v, out)
    elif isinstance(node, list):
        for v in node:
            _walk_calls(v, out)


def load_demands(root: Path) -> list:
    out = []
    for f in demand_files(root):
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        steps, calls = 0, []
        if isinstance(d.get("do"), list):
            steps = sum(1 for s in d["do"] if isinstance(s, dict) and ("call" in s or "send" in s))
        _walk_calls(d.get("do"), calls)
        ctrl = set()
        if isinstance(d.get("do"), list):
            for s in d["do"]:
                if isinstance(s, dict):
                    ctrl |= {k for k in ("when", "foreach") if k in s}
        out.append({"id": str(d.get("id") or f.stem), "file": f.name,
                    "steps": steps, "callable": bool(d.get("callable")),
                    "calls": calls, "control": sorted(ctrl), "tags": d.get("tags") or []})
    return out


def demands(root: Path, top=10, check=False, **_) -> dict:
    ds = load_demands(root)
    total_steps = sum(d["steps"] for d in ds)
    zero = [d["id"] for d in ds if d["steps"] == 0]
    one = [d["id"] for d in ds if d["steps"] == 1]
    heavy = sorted(ds, key=lambda d: -d["steps"])[:top]
    mean = (total_steps / len(ds)) if ds else 0.0
    bound = {c.split(".")[0] for d in ds for c in d["calls"]}
    lines = ["需求 %d 条；顶层步骤 %d；均值 %.2f；零步 %d；单步 %d" % (
        len(ds), total_steps, mean, len(zero), len(one)),
        "控制流：when %d 条、foreach %d 条" % (
            sum(1 for d in ds if "when" in d["control"]), sum(1 for d in ds if "foreach" in d["control"])),
        "重需求 top%d：" % top]
    for d in heavy:
        lines.append("  %-28s %d 步" % (d["id"], d["steps"]))
    return {"name": "demands", "lines": lines, "violations": [],
            "data": {"count": len(ds), "steps": total_steps, "mean": round(mean, 2),
                     "zero": zero, "one": one, "heavy": heavy,
                     "when": sum(1 for d in ds if "when" in d["control"]),
                     "foreach": sum(1 for d in ds if "foreach" in d["control"])}}


_ROUTES = {}


def registered_routes(root: Path) -> list:
    """静态扫 ctx.api.register("name", ...)：抓名字、internal 标记、模块（进程内缓存）。"""
    key = str(root.resolve())
    if key in _ROUTES:
        return _ROUTES[key]
    out = []
    from .code import walk_py
    for p in walk_py(root / "ai_new/modules"):
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            if not isinstance(n, ast.Call):
                continue
            fn = n.func
            if getattr(fn, "attr", "") != "register":
                continue
            if not n.args or not isinstance(n.args[0], ast.Constant) or not isinstance(n.args[0].value, str):
                continue
            kw = {k.arg: k.value for k in n.keywords if k.arg}
            internal = bool(getattr(kw.get("internal"), "value", False))
            mod = getattr(kw.get("module"), "value", "") if kw.get("module") else ""
            out.append({"name": n.args[0].value, "internal": internal, "module": mod,
                        "file": str(p.relative_to(root)), "line": n.lineno})
    return out


def routes(root: Path, top=10, check=False, **_) -> dict:
    ds = load_demands(root)
    bound = {c for d in ds for c in d["calls"]}
    reg = registered_routes(root)
    pub = [r for r in reg if not r["internal"]]
    internal = [r for r in reg if r["internal"]]
    unbound = [r for r in pub if r["name"] not in bound]
    lines = ["注册路由 %d（公开 %d / 内部 %d）" % (len(reg), len(pub), len(internal)),
             "需求直调覆盖 %d/%d（%.1f%%）" % (len(pub) - len(unbound), len(pub),
                                      100.0 * (len(pub) - len(unbound)) / max(len(pub), 1)),
             "公开但需求零直调 %d 条：" % len(unbound)]
    for r in unbound[:top]:
        lines.append("  %s (%s:%d)" % (r["name"], r["file"], r["line"]))
    return {"name": "routes", "lines": lines, "violations": [],
            "data": {"total": len(reg), "public": len(pub), "internal": len(internal),
                     "unbound": unbound}}
