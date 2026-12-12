# -*- coding: utf-8 -*-
"""把「某条需求该核哪些代码」收窄到函数体。

旧口径按模块目录把整个 ``__init__.py`` + ``private/*.py`` 丢给核对 Agent，结果同一文件里
相邻路由的代码被当成本需求的实现记成 drift（code-docs 记到 _route_code_docs_read
的 325/333 行、click-machine 记到 screens()/inventory()），一条需求一半问题是别人
的代码。这里按 do 树里的 route 找到注册的 handler，再沿同文件调用闭包收窄。

用法：
    python tools/demand/code_scope.py --help
    python tools/demand/code_scope.py --selftest
    python tools/demand/code_scope.py --root <repo-root> --demand click-machine
    from code_scope import scopes, PLATFORM
    scopes(rec) -> [{"route","file","func","start","end","via"}]
"""
import ast
import json
import os
import re
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _demand_common import default_root, prepare, selftest_ok  # noqa: E402

ROOT = str(default_root())
MODS = os.path.join(ROOT, "ai_new", "modules")

# 平台级公共机制：由框架统一提供，任何 callable 需求都会经过，不构成某条需求的
# 越权实现；集中登记在平台级需求上，不在每条业务需求上重复记 drift。
PLATFORM = [
    ("trace.open / trace.close", "一次调用一棵 span 子树，执行器统一埋点"),
    ("_PARSE_CACHE", "yaml/json 解析结果缓存，读多写零"),
    ("arun_callable 返回包装", "ok/demand/result/calls/failed 是执行器统一外壳"),
    ("通用错误码", "disabled / not_callable / no_demand / call_error / empty 由执行器统一抛"),
]

USAGE = """usage: code_scope.py [--root PATH] [--demand ID] [--selftest]

不带参数时仅作为库使用；--demand 会读取仓库内需求 yaml 并打印函数级作用域 JSON。"""


def _module_dirs(cap, root=ROOT):
    head = (cap or "").split(".")[0].strip()
    if not head:
        return []
    mods = os.path.join(str(root), "ai_new", "modules")
    out = []
    for sub in ("agent", "agent_common"):
        cand = os.path.join(mods, sub, head)
        if os.path.isdir(cand):
            out.append(cand)
    if not out:
        for sub in os.listdir(mods):
            cand = os.path.join(mods, sub, head)
            if os.path.isdir(cand):
                out.append(cand)
    return out


def _py_files(d):
    out = [os.path.join(d, "__init__.py")] if os.path.isfile(os.path.join(d, "__init__.py")) else []
    priv = os.path.join(d, "private")
    if os.path.isdir(priv):
        for name in sorted(os.listdir(priv)):
            if name.endswith(".py"):
                out.append(os.path.join(priv, name))
    return [p for p in out if os.path.isfile(p)]


class _Index:
    def __init__(self, files):
        self.files = files
        self.defs = {}      # name -> (path, node)
        self.regs = {}      # route -> (kind, target)
        self.trees = {}
        for path in files:
            try:
                tree = ast.parse(open(path, encoding="utf-8").read())
            except SyntaxError:
                continue
            self.trees[path] = tree
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.defs.setdefault(node.name, (path, node))
            src = open(path, encoding="utf-8").read()
            for m in re.finditer(r'register\(\s*"([^"]+)"\s*,\s*([A-Za-z_][\w.]*)', src):
                if m.group(2) == "lambda":
                    continue        # 交给下面的 lambda → 方法名规则
                self.regs.setdefault(m.group(1), ("func", m.group(2)))
            for m in re.finditer(r'register\(\s*"([^"]+)"\s*,\s*lambda[^:]*:\s*'
                                 r'ctx\.demand_engine\.([A-Za-z_]\w*)\(', src):
                self.regs.setdefault(m.group(1), ("method", m.group(2)))
            # 表驱动注册：pairs = [("route", _handler), ...] + for name, fn in pairs:
            # ctx.api.register(name, fn, ...)；正则抓不到循环变量，交给 AST 配对补登。
            self._index_table_registrations(tree)

    def _index_table_registrations(self, tree):
        """表驱动注册：``pairs = [("route", _handler), ...]`` 配
        ``for name, fn in pairs: ctx.api.register(name, fn, ...)``。

        旧正则只认 ``register("route", target)`` 字面量，抓不到循环变量注册；
        这里用 AST 把「(route, handler) 元组列表表」与「循环体内
        register(route_var, fn_var)」配对，补登 route → handler。
        仅当 register 前两个位置参严格等于循环解包变量时才生效，避免把
        ``tools.register(name, tpl.get(...), params, ...)`` 这类工具规格循环
        （第二参是调用表达式而非 handler 变量）误判成路由注册。
        """
        tables = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and isinstance(node.value, (ast.List, ast.Tuple)):
                entries = self._tuple_table(node.value)
                if entries:
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            tables.setdefault(target.id, entries)
            elif (isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
                    and isinstance(node.value, (ast.List, ast.Tuple))):
                entries = self._tuple_table(node.value)
                if entries:
                    tables.setdefault(node.target.id, entries)
        for node in ast.walk(tree):
            if not isinstance(node, ast.For):
                continue
            targets = self._target_names(node.target)
            if len(targets) < 2:
                continue
            route_var, fn_var = targets[0], targets[1]
            table = None
            if isinstance(node.iter, ast.Name):
                table = tables.get(node.iter.id)
            elif isinstance(node.iter, (ast.List, ast.Tuple)):
                table = self._tuple_table(node.iter)
            if not table:
                continue
            for call in ast.walk(node):
                if not isinstance(call, ast.Call) or not self._is_register_call(call):
                    continue
                if len(call.args) < 2:
                    continue
                a0, a1 = call.args[0], call.args[1]
                if not (isinstance(a0, ast.Name) and a0.id == route_var
                        and isinstance(a1, ast.Name) and a1.id == fn_var):
                    continue
                for route, handler in table:
                    if route and handler:
                        self.regs.setdefault(route, ("func", handler))

    @staticmethod
    def _tuple_table(value):
        """``[("route", handler), ...]`` → ``[(route, handler_name)]``。

        handler 支持裸 Name（``_route_x``）与 Attribute（``_pure.live`` /
        ``_engine.index_query``），后者取末段作为本模块 defs 的候选名。
        非「字符串 route + 可解析 handler」的元素（如工具规格四元组）跳过。
        """
        entries = []
        for elt in value.elts:
            if not isinstance(elt, (ast.Tuple, ast.List)) or len(elt.elts) < 2:
                continue
            route_node, handler_node = elt.elts[0], elt.elts[1]
            if not (isinstance(route_node, ast.Constant) and isinstance(route_node.value, str)):
                continue
            if isinstance(handler_node, ast.Name):
                handler = handler_node.id
            elif isinstance(handler_node, ast.Attribute):
                handler = handler_node.attr
            else:
                continue
            entries.append((route_node.value, handler))
        return entries or None

    @staticmethod
    def _target_names(target):
        if isinstance(target, ast.Name):
            return [target.id]
        if isinstance(target, (ast.Tuple, ast.List)):
            return [e.id for e in target.elts if isinstance(e, ast.Name)]
        return []

    @staticmethod
    def _is_register_call(call):
        func = call.func
        if isinstance(func, ast.Name) and func.id == "register":
            return True
        if isinstance(func, ast.Attribute) and func.attr == "register":
            return True
        return False

    def resolve(self, route):
        hit = self.regs.get(route)
        if hit:
            resolved = self._resolve_target(hit[1])
            if resolved:
                return resolved
        # 未注册（如 do 里 call 的是内部函数名）：按路由尾段猜函数名
        tail = route.rsplit(".", 1)[-1]
        if tail in self.defs:
            return [tail]
        return []

    def _resolve_target(self, target):
        """注册目标 → 本模块 defs 里的裸函数名。

        - 裸函数名：``_route_audit_list`` 直接命中；
        - 点号目标：``ctx.runtime.apply`` / ``_pure.live`` 取末段，在本模块
          （``__init__.py`` + ``private/*.py``）的 defs 中定位；定位不到则
          返回空，不臆造函数体（交由上层跳过）。
        """
        if target in self.defs:
            return [target]
        if "." in target:
            last = target.rsplit(".", 1)[-1]
            if last in self.defs:
                return [last]
        return []

    def calls_of(self, name):
        path, node = self.defs[name]
        out = []
        for n in ast.walk(node):
            if isinstance(n, ast.Call):
                f = n.func
                target = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else "")
                if target and target in self.defs and target != name:
                    out.append(target)
        return out


def collect_caps(node, out, key="call"):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in ("call", "send") and isinstance(v, str):
                out.append(v)
            collect_caps(v, out)
    elif isinstance(node, list):
        for x in node:
            collect_caps(x, out)


def scopes(rec, root=ROOT):
    """按 do 树 route → 注册 handler → 同模块调用闭包，返回函数级作用域。"""
    caps = []
    collect_caps(rec.get("do") or [], caps)
    out, seen = [], set()
    for cap in caps:
        for d in _module_dirs(cap, root):
            idx = _Index(_py_files(d))
            queue = [(n, cap) for n in idx.resolve(cap)]
            while queue:
                name, via = queue.pop(0)
                if name in seen or name not in idx.defs:
                    continue
                seen.add(name)
                path, node = idx.defs[name]
                out.append({
                    "route": cap,
                    "file": os.path.relpath(path, root).replace("\\", "/"),
                    "func": name,
                    "start": node.lineno,
                    "end": getattr(node, "end_lineno", node.lineno),
                    "via": via if via != name else "",
                })
                queue.extend((c, name) for c in idx.calls_of(name))
    return out


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix="d10-code-scope-") as td:
        tmp = Path(td)
        mod = tmp / "ai_new" / "modules" / "agent" / "demo"
        mod.mkdir(parents=True)
        (mod / "__init__.py").write_text(
            "def _helper():\n    return 1\n\ndef _handler():\n    return _helper()\n\n"
            "register(\"demo.ping\", _handler)\n", encoding="utf-8", newline="\n")
        rec = {"do": [{"call": "demo.ping"}]}
        got = scopes(rec, tmp)
        assert len(got) == 2, got
        assert {x["func"] for x in got} == {"_handler", "_helper"}, got
        assert all(x["file"].startswith("ai_new/") for x in got), got
    return selftest_ok("code_scope", "route→handler→同文件闭包")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    rest, root, _ai_root = prepare(argv, USAGE, selftest)
    if not rest:
        print(USAGE)
        return 2
    if rest[0] == "--demand":
        if len(rest) < 2:
            print("usage: code_scope.py --demand ID [--root PATH]")
            return 2
        did = rest[1]
        path = root / "ai_new/modules/agent_common/demand_engine/data/demands" / (did + ".yaml")
        rec = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        print(json.dumps(scopes(rec, root), ensure_ascii=False, indent=1))
        return 0
    print(USAGE)
    return 2


if __name__ == "__main__":
    sys.exit(main())
