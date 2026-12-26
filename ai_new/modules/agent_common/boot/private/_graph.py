"""Derive setup order from provider assignments, setup reads and registered calls."""
from __future__ import annotations

import ast
import heapq
from collections import defaultdict
from pathlib import Path

# Context 自己就带的属性，不算任何模块的提供物，也不许被模块改写
BASELINE = frozenset({"root", "loaded"})

# 嵌套函数/类/λ 的体在 setup 期不执行，扫描时整段跳过
_SKIP = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)


def packages_in(base):
    """Discover public module packages for bootstrap and full assembly."""
    return {entry.name: "ai_new.modules.%s.%s" % (base.name, entry.name)
            for entry in sorted(base.iterdir())
            if entry.is_dir() and not entry.name.startswith("_") and (entry / "__init__.py").is_file()}


def plan(module_dirs, data_dir=None):
    """扫描并返回装配计划。

    `module_dirs` 是一个或多个**模块组**目录（`modules/agent_common`、`modules/agent` …）：
    组只是目录，不是层级特权 —— 同一个扫描器、同一套规则，换一组目录就换一套装配。

    返回 dict：
        roots       组合根模块（没有 setup 的那个，不参与装配）
        order       装配顺序（不含组合根）
        edges       {模块: [它依赖的模块]}（= 必须比它先装配）
        reasons     {"a -> b": ["ctx.api", "api.call(x.y)"]}
        providers   {ctx 属性: 赋值它的模块}
        packages    {模块: 真实包路径}（组合根按它动态加载，不猜路径）
        warnings    未知 ctx 面 / 未知路由 / 改写 Context 自带属性 / 需求接线问题
        stash       模块私有的 ctx 状态（如 ctx._session_sem）
        cycle       如果成环，环路径；否则 None
        stats       每个模块 setup 可达面（读写/路由/私有状态）
    """
    bases = [Path(module_dirs)] if isinstance(module_dirs, (str, Path)) else [Path(p) for p in module_dirs]
    for base in bases:
        if not base.is_dir():
            raise RuntimeError("模块组目录不存在: %s" % base)

    funcs_by_module = {}
    packages = {}
    for base in bases:
        for name, package in packages_in(base).items():
            entry = base / name
            funcs_by_module[name] = (_load_module(entry), entry)
            packages[name] = package
    if not funcs_by_module:
        raise RuntimeError("模块组里没有发现任何模块: %s" % ", ".join(str(b) for b in bases))

    roots = sorted(name for name, (funcs, _) in funcs_by_module.items()
                   if ("__init__", "setup") not in funcs)
    if len(roots) > 1:
        raise RuntimeError("只能有一个组合根（没有 setup 的模块），发现: %s" % roots)
    meta = {name: {"funcs": funcs, "dir": path}
            for name, (funcs, path) in funcs_by_module.items() if name not in roots}

    # 第一遍：每模块在 setup 期读什么、写什么、注册什么
    for name, item in meta.items():
        reach = _reachable(item["funcs"])
        surface = _surface(item["funcs"], reach)
        item["reach"] = reach
        item.update(surface)

    # 提供关系：谁在 setup 期写了 ctx.X，谁就是 X 的提供方
    providers = {}
    warnings = []
    for name, item in meta.items():
        for attr in sorted(item["writes"]):
            if attr in BASELINE:
                warnings.append("%s 在 setup 里改写了 Context 自带的 ctx.%s" % (name, attr))
                continue
            if attr in providers:
                raise RuntimeError("ctx.%s 被两个模块同时装填: %s / %s"
                                   % (attr, providers[attr], name))
            providers[attr] = name

    edges = {name: set() for name in meta}
    reasons = defaultdict(list)
    stash = []

    for name, item in meta.items():
        for attr in sorted(item["reads"]):
            if attr in BASELINE:
                continue
            owner = providers.get(attr)
            if owner is None:
                warnings.append("%s 在 setup 里读了 ctx.%s，但没有模块装填它" % (name, attr))
                continue
            # 读集合已减去本模块写集合，owner == name 不会出现
            edges[name].add(owner)
            reasons["%s -> %s" % (name, owner)].append("ctx." + attr)

        for route in sorted(item["routes"]):
            owner = route.split(".")[0]
            if owner == name:
                continue
            if owner in meta:
                edges[name].add(owner)
                reasons["%s -> %s" % (name, owner)].append("api.call(%s)" % route)
            else:
                warnings.append("%s 在 setup 里调用了没有对应模块的路由 %s" % (name, route))

        for attr in sorted(item["stash"]):
            stash.append("%s 把私有状态挂在 ctx.%s" % (name, attr))

        item["stats"] = {"setup_reach": len(item["reach"]),
                         "reads": sorted(item["reads"]), "writes": sorted(item["writes"]),
                         "routes": sorted(item["routes"])}

    order, leftover = _toposort(meta, edges)
    cycle = _find_cycle(edges, leftover) if leftover else None


    return {
        "roots": roots,
        "order": order,
        "edges": {name: sorted(deps) for name, deps in edges.items()},
        "reasons": dict(reasons),
        "providers": providers,
        "warnings": warnings,
        "stash": stash,
        "cycle": cycle,
        "packages": dict(sorted(packages.items())),
        "stats": {name: item["stats"] for name, item in meta.items()},
    }


def _load_module(path):
    """聚合模块的公开文件与 private/ 下所有 .py 的函数定义，键是 (文件主名, 函数名)。"""
    funcs = {}
    sources = sorted(path.glob("*.py")) + sorted((path / "private").glob("*.py"))
    for source in sources:
        stem = source.stem
        if stem.startswith("__"):
            stem = "__init__"
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                funcs[(stem, node.name)] = node
    return funcs


def _exec_nodes(node):
    """setup 期会真正执行的节点（不进嵌套 def/class/λ 的体）。"""
    stack = list(ast.iter_child_nodes(node))
    while stack:
        current = stack.pop()
        yield current
        if not isinstance(current, _SKIP):
            stack.extend(ast.iter_child_nodes(current))


def _reachable(funcs):
    """从 __init__.setup 出发，沿模块内部调用（_file.fn / _fn）做可达分析。"""
    seen = set()
    stack = [("__init__", "setup")]
    while stack:
        key = stack.pop()
        if key in seen:
            continue
        node = funcs.get(key)
        if node is None:
            continue
        seen.add(key)
        stem = key[0]
        for child in _exec_nodes(node):
            target = _local_target(child, stem, funcs)
            if target:
                stack.append(target)
    return seen


def _local_target(node, stem, funcs):
    if not isinstance(node, ast.Call):
        return None
    func = node.func
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        if func.value.id == "ctx":
            return None
        key = (func.value.id, func.attr)
        return key if key in funcs else None
    if isinstance(func, ast.Name):
        key = (stem, func.id)
        return key if key in funcs else None
    return None


def _surface(funcs, reach):
    """setup 期摸到的 ctx 面：读了什么、写了什么、调了哪些路由、挂了哪些私有状态。"""
    reads, writes, routes, stash = set(), set(), set(), set()
    for key in reach:
        for node in _exec_nodes(funcs[key]):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                if node.value.id == "ctx":
                    if node.attr.startswith("_"):
                        stash.add(node.attr)
                    else:
                        reads.add(node.attr)
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                for target in _assign_targets(node):
                    if (isinstance(target, ast.Attribute)
                            and isinstance(target.value, ast.Name)
                            and target.value.id == "ctx"):
                        writes.add(target.attr)
            if isinstance(node, ast.Call):
                route = _api_call_route(node)
                if route:
                    routes.add(route)
    return {"reads": reads - writes, "writes": writes, "routes": routes, "stash": stash}


def _assign_targets(node):
    if isinstance(node, ast.Assign):
        return list(node.targets)
    if isinstance(node, ast.AnnAssign) and node.target is not None:
        return [node.target]
    return []


def _api_call_route(call):
    func = call.func
    if not isinstance(func, ast.Attribute) or func.attr != "call":
        return None
    owner = func.value
    if not (isinstance(owner, ast.Attribute) and owner.attr == "api"):
        return None
    if not (isinstance(owner.value, ast.Name) and owner.value.id == "ctx"):
        return None
    if not call.args:
        return None
    first = call.args[0]
    if isinstance(first, ast.Constant) and isinstance(first.value, str) and "." in first.value:
        return first.value
    return None


# ---------------------------------------------------------------- 排序实现

def _toposort(meta, edges):
    indegree = {name: len(deps) for name, deps in edges.items()}
    dependents = defaultdict(set)
    for name, deps in edges.items():
        for dep in deps:
            dependents[dep].add(name)
    ready = list(indegree)  # 并列时按名字定序，保证可复现
    ready = [name for name in ready if indegree[name] == 0]
    heapq.heapify(ready)
    order = []
    while ready:
        name = heapq.heappop(ready)
        order.append(name)
        for dependent in sorted(dependents[name]):
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                heapq.heappush(ready, dependent)
    leftover = sorted(name for name in meta if indegree[name] > 0)
    return order, leftover


def _find_cycle(edges, candidates):
    """在成环的节点里找一条具体环路径，用于报错。"""
    white, grey, black = 0, 1, 2
    color = {}
    path = []

    def visit(node):
        color[node] = grey
        path.append(node)
        for dep in sorted(edges.get(node, ())):
            state = color.get(dep, white)
            if state == grey:
                return path[path.index(dep):] + [dep]
            if state == white:
                found = visit(dep)
                if found:
                    return found
        path.pop()
        color[node] = black
        return None

    for start in candidates:
        if color.get(start, white) == white:
            found = visit(start)
            if found:
                return found
    return list(candidates)
