# -*- coding: utf-8 -*-
"""Identify the function bodies relevant to a requirement.

Reviewing all of __init__.py and private/*.py attributed adjacent routes to the same
requirement. For example, half the findings could concern unrelated code, including
_route_code_docs_read lines 325/333 for code-docs and screens()/inventory() for
click-machine. Follow each do route to its registered handler and local callees.

Usage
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

# All callable requirements use these framework services. Record them once at
# platform level to avoid reporting duplicate drift on each business requirement.
PLATFORM = [
    ("trace.open / trace.close", "The executor instruments one span subtree per call"),
    ("_PARSE_CACHE", "Cache parsed YAML/JSON for repeated reads without writes"),
    ("arun_callable 返回包装", "The executor wraps results in ok/demand/result/calls/failed"),
    ("通用错误码", "The executor emits disabled / not_callable / no_demand / call_error / empty"),
]

USAGE = """usage: code_scope.py [--root PATH] [--demand ID] [--selftest]

Use as a library without arguments. --demand reads repository YAML and prints function scopes as JSON."""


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
                    continue        # Handle lambda method references below.
                self.regs.setdefault(m.group(1), ("func", m.group(2)))
            for m in re.finditer(r'register\(\s*"([^"]+)"\s*,\s*lambda[^:]*:\s*'
                                 r'ctx\.demand_engine\.([A-Za-z_]\w*)\(', src):
                self.regs.setdefault(m.group(1), ("method", m.group(2)))
            # For pairs = [("route", _handler), ...] and for name, fn in pairs:
            # ctx.api.register(name, fn, ...), match loop variables through the AST.
            self._index_table_registrations(tree)

    def _index_table_registrations(self, tree):
        """Match tables such as pairs = [("route", _handler), ...] with
        for name, fn in pairs: ctx.api.register(name, fn, ...).

        The literal pattern register("route", target) misses loop variables.
        Pair each table of (route, handler) tuples with the loop call to
        register(route_var, fn_var) using the AST to index routes by handler.
        Require both positional arguments to match the unpacked variables exactly.
        This excludes tool specifications like tools.register(name, tpl.get(...), params, ...)
        where the second argument is a call instead of a handler variable.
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

        Accept Name (_route_x) and Attribute (_pure.live or _engine.index_query).
        Use the final attribute as a candidate in the module definitions.
        Skip entries without a string route and resolvable handler, including tool quadruples.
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
        # Infer an unregistered internal call from the final route segment.
        tail = route.rsplit(".", 1)[-1]
        if tail in self.defs:
            return [tail]
        return []

    def _resolve_target(self, target):
        """Resolve the registration target to a bare function name in this module.

        - Match bare names such as _route_audit_list directly.
        - Look up the last segment of ctx.runtime.apply or _pure.live in this
          module (__init__.py and private/*.py). Return an empty result for
          unknown names so the caller can skip them.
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
    """Follow do routes to registered handlers and their transitive calls within the module."""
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
    return selftest_ok("code_scope", "route to handler to local callees")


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
