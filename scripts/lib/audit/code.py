"""代码侧审计：模块规模、调用边、函数规模。"""
import ast
import json
import re
from pathlib import Path

PKGS = ("agent_common", "agent")
SKIP_DIRS = {"private", "data", "__pycache__"}


def module_dirs(root: Path) -> dict:
    """按包列出模块目录（与装配装载口径一致：一跳子目录，去掉 private/data）。"""
    out = {}
    for pkg in PKGS:
        base = root / "ai_new" / "modules" / pkg
        out[pkg] = sorted(d.name for d in base.iterdir()
                          if d.is_dir() and not d.name.startswith("_") and d.name not in SKIP_DIRS)
        out[pkg] = [n for n in out[pkg] if n != "private"]
    return out


_TREES = {}


def parse(p: Path):
    """AST 缓存：同一进程内多次子命令不重复解析。"""
    key = str(p)
    if key not in _TREES:
        try:
            _TREES[key] = ast.parse(p.read_text(encoding="utf-8"))
        except SyntaxError:
            _TREES[key] = None
    return _TREES[key]


PRUNE = {"data", "__pycache__", "agent_test", ".git", "node_modules"}


def walk_py(base: Path):
    """遍历 .py，剪掉 data/缓存/测试包（rglob 会扫进几十万个数据文件）。"""
    import os
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in PRUNE]
        for f in files:
            if f.endswith(".py"):
                yield Path(root) / f


def product_py(root: Path):
    """产品代码 .py（排除测试包与运行期数据）。"""
    for pkg in PKGS:
        for p in walk_py(root / "ai_new" / "modules" / pkg):
            yield p


def import_edges(root: Path) -> list:
    """跨模块导入边：只统计 ai_new.modules.* 的 ImportFrom。"""
    edges = []
    for p in product_py(root):
        tree = parse(p)
        if tree is None:
            continue
        src = _module_of(p)
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("ai_new.modules."):
                parts = n.module.split(".")
                if len(parts) >= 3:
                    dst_pkg, dst_mod = parts[2], (parts[3] if len(parts) > 3 else "")
                    if dst_mod and dst_mod != src and src and src != dst_mod:
                        edges.append({"src": src, "dst": dst_mod, "file": str(p.relative_to(root))})
    return edges


def _module_of(p: Path) -> str:
    parts = p.parts
    for i, seg in enumerate(parts):
        if seg in PKGS and i + 1 < len(parts):
            return parts[i + 1]
    return ""


CALL_RE = re.compile(r"ctx\.api\.call\(\s*['\"]([A-Za-z0-9_.]+)")


def call_edges(root: Path) -> list:
    """ctx.api.call 字面量边（跨模块才算，自身调用不算）。"""
    out = []
    for p in product_py(root):
        text = p.read_text(encoding="utf-8", errors="ignore")
        caller = _module_of(p)
        for m in CALL_RE.finditer(text):
            name = m.group(1)
            target = name.split(".")[0]
            if caller and target != caller:
                line = text[:m.start()].count("\n") + 1
                out.append({"caller": caller, "target": name, "file": str(p.relative_to(root)), "line": line})
    return out


def registered_calls(root: Path) -> dict:
    """读跨模块直调台账：caller -> 已登记目标前缀集合。"""
    p = root / "ai_new/modules/agent_common/api/data/internal-calls.yaml"
    if not p.exists():
        return {}
    try:
        import yaml
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}
    out = {}
    for row in data.get("calls") or []:
        out[str(row.get("caller"))] = set(str(t) for t in (row.get("targets") or []))
    return out


def calls(root: Path, check=False, **_) -> dict:
    """跨模块直调核对。

    口径与台账一致：平台件（agent_common 的模块）走 platform:* 身份，不进台账；
    只有「业务模块(agent) → 业务模块」的直调才必须登记。
    """
    from .demands import registered_routes

    edges = call_edges(root)
    reg = registered_calls(root)
    route_mod = {r["name"]: r["module"] for r in registered_routes(root)}
    dirs = module_dirs(root)
    biz = set(dirs["agent"])
    plat = set(dirs["agent_common"])

    def owner(name):
        mod = route_mod.get(name)
        if mod:
            return mod
        return name.split(".")[0]

    must = []
    unknown = []
    for e in edges:
        o = owner(e["target"])
        if e["caller"] not in biz or o == e["caller"] or o in plat:
            continue
        if o not in biz:
            unknown.append(e)
            continue
        if o not in reg.get(e["caller"], set()):
            must.append(e)

    violations = ["%s -> %s (%s:%d)" % (e["caller"], e["target"], e["file"], e["line"]) for e in must]
    violations += ["未注册目标 %s -> %s (%s:%d)" % (e["caller"], e["target"], e["file"], e["line"])
                   for e in unknown]
    lines = ["字面量调用边 %d 条，覆盖 %d 个路由，涉及 %d 个模块" % (
        len(edges), len({e["target"] for e in edges}), len({e["caller"] for e in edges})),
        "未登记业务→业务直调 %d 条；台账登记 caller %d 个；未登记 %d 条；未知目标 %d 条" % (
            len(must) + len(unknown), len(reg), len(must), len(unknown))
    ]
    for v in violations:
        lines.append("  UNREGISTERED " + v)
    return {"name": "calls", "lines": lines, "violations": violations,
            "data": {"edges": len(edges), "routes": len({e["target"] for e in edges}),
                     "must_register": must, "unknown": unknown, "unregistered": must}}


def _size(n):
    end = max([getattr(c, "lineno", n.lineno) for c in ast.walk(n)] or [n.lineno])
    br = sum(1 for c in ast.walk(n) if isinstance(c, (ast.If, ast.For, ast.While, ast.Try, ast.IfExp)))
    cl = sum(1 for c in ast.walk(n) if isinstance(c, ast.Call))
    return end - n.lineno + 1, br, cl


def func_stats(root: Path) -> list:
    out = []
    for p in product_py(root):
        tree = parse(p)
        if tree is None:
            continue
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                ln, br, cl = _size(n)
                out.append({"name": n.name, "file": str(p.relative_to(root)), "line": n.lineno,
                            "lines": ln, "branches": br, "calls": cl})
    return out


def thresholds(root: Path) -> dict:
    p = root / "scripts" / "audit-thresholds.json"
    return json.loads(p.read_text(encoding="utf-8"))


def funcs(root: Path, top=10, check=False, **_) -> dict:
    lim = thresholds(root)["limits"]
    stats = func_stats(root)
    viol = [f for f in stats if f["lines"] > lim["lines"] or f["branches"] > lim["branches"]
            or f["calls"] > lim["calls"]]
    stats_sorted = sorted(stats, key=lambda f: -f["lines"])
    lines = ["函数 %d 个；阈值 行>%d / 分支>%d / 调用>%d" % (
        len(stats), lim["lines"], lim["branches"], lim["calls"]), "超阈值 %d 个：" % len(viol)]
    for f in sorted(viol, key=lambda x: -x["lines"]):
        lines.append("  %s.%s %d 行/%d 分支/%d 调用 (%s:%d)" % (
            f["file"].split("/")[-2], f["name"], f["lines"], f["branches"], f["calls"], f["file"], f["line"]))
    lines.append("最大 %d 个：" % top)
    for f in stats_sorted[:top]:
        lines.append("  %s %d 行/%d 分支 (%s:%d)" % (f["name"], f["lines"], f["branches"], f["file"], f["line"]))
    return {"name": "funcs", "lines": lines,
            "violations": ["%s(%s)" % (f["name"], f["file"]) for f in viol],
            "data": {"count": len(stats), "violations": viol, "top": stats_sorted[:top]}}


def modules(root: Path, top=10, check=False, **_) -> dict:
    dirs = module_dirs(root)
    edges = import_edges(root)
    lines = ["模块数：agent_common %d / agent %d" % (len(dirs["agent_common"]), len(dirs["agent"]))]
    lines.append("agent_common: " + ", ".join(dirs["agent_common"]))
    lines.append("agent: " + ", ".join(dirs["agent"]))
    lines.append("跨模块导入边 %d 条" % len(edges))
    return {"name": "modules", "lines": lines, "violations": [],
            "data": {"modules": dirs, "import_edges": edges}}
