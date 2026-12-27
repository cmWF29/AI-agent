"""Model text provenance at the Python to YAML boundary.

Discover handlers from tool registrations and demand routes. Trace the values of
message fields back to their definitions, including helper return expressions.
This is a source check, never a classifier for runtime user or tool data.
"""
import ast
from collections import defaultdict
from pathlib import Path
import re
from string import Template

import yaml


FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)
SEQUENCE = (ast.List, ast.Tuple)
TEXT = re.compile(r"(?:^|_)(?:content|prompt|system|instruction|instructions|description|desc|"
                  r"guidance|notice|hint|overview|summary|reply|question|messages|body|title|"
                  r"advice|preface|opening|heading|rubric|explanation|tip|"
                  r"diagnostic|header|caption|label|text|feedback|reminder|excerpt|"
                  r"assignment|input|output|receipt|response|expected_output|goal)$")


def sources(root):
    for path in root.rglob("*.py"):
        rel = path.relative_to(root)
        if (rel.parts[:3] == ("ai_new", "modules", "agent_test") or rel == Path("test_start.py")
                or any(part.startswith(".") or part == "__pycache__" for part in rel.parts)):
            continue
        yield rel, path.read_text(encoding="utf-8-sig")


def literal(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def field(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Subscript):
        return literal(node.slice)
    return literal(node)


def items(node):
    if isinstance(node, ast.Dict):
        yield from zip(map(literal, node.keys), node.values)
    elif isinstance(node, ast.Call):
        yield from ((kw.arg, kw.value) for kw in node.keywords)
    elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
        for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
            yield field(target), node.value


def entries(value):
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from entries(item)
    elif isinstance(value, list):
        for item in value:
            yield from entries(item)


def surfaces(base):
    """Follow tool declarations and callable demand steps independent of file order."""
    routes, pending, visited = set(), set(), set()
    for path in base.rglob("builtins.yaml"):
        for spec in yaml.safe_load(path.read_bytes()).values():
            demand = spec.get("demand")
            if demand:
                pending.update(demand.values() if isinstance(demand, dict) else [demand])
    demands = {}
    for path in base.rglob("demands/*.yaml"):
        data = yaml.safe_load(path.read_bytes())
        name = data.get("id", path.stem)
        demands[name] = data
        inputs = data.get("input", {})
        if "ToolSession" in inputs.values() or data.get("callable") and {"path", "ticket"} <= inputs.keys():
            pending.add(name)
    while pending:
        name = pending.pop()
        if name in visited:
            continue
        visited.add(name)
        for entry in entries(demands.get(name, {}).get("how", {}).get("do", [])):
            route = entry.get("call")
            if not isinstance(route, str):
                continue
            routes.add(route)
            if route == "demand_engine.run":
                target = entry.get("with", {}).get("id")
                if isinstance(target, dict):
                    target = target.get("lit")
                if isinstance(target, str):
                    pending.add(target)
    return routes


def wording(text, *, strict=False):
    """Identifiers, operation codes, separators, formatting atoms and paths are protocol."""
    token = text.strip()
    if re.fullmatch(r"(?:%[.\d]*[sdfrg][:, ]*)+", token):
        return False
    if not re.search(r"[^\W\d_]", token):
        return False
    if re.fullmatch(r"(?:[%#][.\d]*[sdfgr])+|\[?\w+=|/[\w/-]+/|[.\w/-]+(?:\.yaml|\.py)|[\w-]+(?:[./][\w-]+)+", token):
        return False
    if re.fullmatch(r"[a-zA-Z0-9_-]+", token):
        return (strict and token.isalpha()) or text != token
    if text != token and re.search(r"[A-Za-z]", token):
        return True
    if not strict and not re.search(r"\s|[^\x00-\x7f]|[!?:]$", token):
        return False
    return True


def is_text(name):
    return bool(name and TEXT.search(name))


class SourceGraph:
    def __init__(self, files, routes=()):
        self.routes = set(routes)
        self.where = {}
        self.scope = {}
        self.values = defaultdict(list)
        self.writes = defaultdict(list)
        self.returns = defaultdict(list)
        self.imports = {}
        self.calls = defaultdict(set)
        self.handlers = set()
        self.commands = set()
        self.tool_routes = {}
        self.routes_called = defaultdict(set)
        self.corrections = set()
        self.nodes = []
        self.parameters = defaultdict(list)
        self.definitions = {}
        self.functions = {}
        self.roots = {}
        self.instances = {}
        self.iterables = {}
        self.active_loops = set()
        self.unpacked = defaultdict(list)
        pending_unpack = []
        for path, source in files:
            module = ".".join(path.with_suffix("").parts)
            pkg = module.rpartition(".")[0]
            if module.endswith(".__init__"):
                module = pkg
            tree = ast.parse(source, filename=str(path))
            self.definitions[module] = tree
            for parent in ast.walk(tree):
                self.nodes.append(parent)
                self.where[parent] = path
                self.scope[parent] = self.scope.get(parent, tree)
                self.roots[parent] = module
                for child in ast.iter_child_nodes(parent):
                    self.scope[child] = parent if isinstance(parent, FUNCTION) else self.scope[parent]
                if isinstance(parent, FUNCTION):
                    self.functions[module, parent.name] = parent
                elif isinstance(parent, ast.ImportFrom):
                    prefix = (pkg.split(".")[:len(pkg.split(".")) + 1 - parent.level] if parent.level else [])
                    base = ".".join([*prefix, *([parent.module] if parent.module else [])])
                    for alias in parent.names:
                        self.imports[module, alias.asname or alias.name] = (base, alias.name)
                elif isinstance(parent, ast.Import):
                    for alias in parent.names:
                        self.imports[module, alias.asname or alias.name] = ("", alias.name)
        for node in self.nodes:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                ctor = node.value.func
                if isinstance(ctor, ast.Attribute) and isinstance(ctor.value, ast.Name):
                    module = self.roots[node]
                    package = self.imports.get((module, ctor.value.id))
                    if package:
                        for target in node.targets:
                            self.instances[module, ast.unparse(target)] = ".".join(filter(None, package))
        for node in self.nodes:
            owner = self.scope[node]
            if literal(node) and node.value.endswith(".py"):
                self.commands.add(Path(node.value).name)
            if isinstance(node, ast.Compare) and "provider_error" in ast.unparse(node.left):
                self.corrections.update(literal(sub) for candidate in node.comparators for sub in ast.walk(candidate) if literal(sub))
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)) and node.value:
                for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                    if isinstance(target, SEQUENCE):
                        pending_unpack.append((node, target))
                    else:
                        self.bind(owner, target, node.value)
            if isinstance(node, (ast.GeneratorExp, ast.ListComp, ast.SetComp, ast.DictComp)):
                result = node.value if isinstance(node, ast.DictComp) else node.elt
                for i, clause in enumerate(node.generators):
                    self.link_loop(clause, [result, *node.generators[i + 1:]])
            if isinstance(node, (ast.For, ast.AsyncFor)):
                self.link_loop(node, node.body)
            if isinstance(node, FUNCTION):
                params = [*node.args.posonlyargs, *node.args.args]
                for param, value in zip(reversed(params), reversed(node.args.defaults)):
                    self.values[node, param.arg].append(value)
                for param, value in zip(node.args.kwonlyargs, node.args.kw_defaults):
                    if value:
                        self.values[node, param.arg].append(value)
            if isinstance(node, (ast.Return, ast.Yield, ast.YieldFrom)) and node.value:
                self.returns[owner].append(node.value)
            if isinstance(node, ast.Call):
                fn = self.resolve(node.func)
                if fn and field(node.func) not in ("module_text", "text", "annotated", "template", "data_text"):
                    self.calls[owner].add(fn)
                    args = [*fn.args.posonlyargs, *fn.args.args]
                    if args and args[0].arg in ("self", "cls"):
                        args = args[1:]
                    for param, arg in zip(args, node.args):
                        self.parameters[fn, param.arg].append(arg)
                    for kw in node.keywords:
                        self.parameters[fn, kw.arg].append(kw.value)
                if isinstance(node.func, ast.Attribute):
                    if node.func.attr in ("append", "extend", "insert"):
                        parent = field(node.func.value)
                        if parent and node.args:
                            added = node.args[-1]
                            if node.func.attr != "extend":
                                added = ast.copy_location(ast.List(elts=[added], ctx=ast.Load()), added)
                            self.values[owner, parent].append(added)
                    if node.func.attr == "update" and isinstance(node.func.value, ast.Name):
                        for arg in node.args:
                            self.writes[owner, node.func.value.id].append((None, arg))
                        for kw in node.keywords:
                            self.writes[owner, node.func.value.id].append((kw.arg, kw.value))
                    if node.func.attr == "setdefault" and len(node.args) == 2 and isinstance(node.func.value, ast.Name):
                        self.writes[owner, node.func.value.id].append(tuple(node.args))
                    if node.func.attr == "install":
                        for kw in node.keywords:
                            self.handlers.add(self.resolve(kw.value))
                    if node.func.attr == "register" and len(node.args) >= 2 and literal(node.args[0]):
                        self.tool_routes[literal(node.args[0])] = {self.resolve(v) for v in ast.walk(node.args[1])}
                    if node.func.attr in {"call", "acall"} and node.args:
                        self.routes_called[owner].add(literal(node.args[0]))
                    if node.func.attr == "run" and node.args and literal(node.args[0]):
                        self.routes_called[owner].add(literal(node.args[0]))
            if isinstance(node, ast.Tuple) and len(node.elts) >= 2:
                tag, fn = node.elts[:2]
                if literal(tag) and "." in tag.value and self.resolve(fn):
                    self.tool_routes[tag.value] = {self.resolve(fn)}
            if isinstance(node, ast.Dict):
                for name, val in items(node):
                    if name and "." in name and self.resolve(val):
                        self.tool_routes[name] = {self.resolve(val)}
        for owner, routes_used in self.routes_called.items():
            for route in routes_used:
                self.calls[owner].update(self.tool_routes.get(route, set()) - {None})
        for route in self.routes:
            self.handlers.update(self.tool_routes.get(route, ()))
        self.handlers.discard(None)
        pending = list(self.handlers)
        while pending:
            for fn in self.calls[pending.pop()] - self.handlers:
                self.handlers.add(fn)
                pending.append(fn)

        # Resolve helper returns and aliases only after collecting their definitions.
        for node, target in pending_unpack:
            for dest, value in self.unpack(target, node.value):
                self.bind(self.scope[node], dest, value)
                self.unpacked[node].append((dest, value))

    def bind(self, owner, target, value):
        if isinstance(target, ast.Name):
            self.values[owner, target.id].append(value)
        elif isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name):
            self.writes[owner, target.value.id].append((target.slice, value))

    def alternatives(self, expr):
        """Preserve every branch, including those without a known constructor."""
        pending, seen = [expr], set()
        while pending:
            value = pending.pop()
            if value in seen:
                continue
            seen.add(value)
            if isinstance(value, ast.Name) and (bindings := self.bindings(value)):
                pending.extend(bindings)
            elif isinstance(value, ast.Call) and (results := self.returns.get(self.resolve(value.func))):
                pending.extend(results)
            elif isinstance(value, ast.IfExp):
                pending.extend((value.body, value.orelse))
            elif isinstance(value, ast.BoolOp):
                pending.extend(value.values)
            else:
                yield value

    def rows(self, expr):
        """Trace each row separately so an opaque row cannot hide a later one."""
        pending, seen = [expr], set()
        while pending:
            for source in self.alternatives(pending.pop()):
                if source in seen:
                    continue
                seen.add(source)
                if isinstance(source, SEQUENCE):
                    for row in source.elts:
                        if isinstance(row, ast.Starred):
                            pending.append(row.value)
                        else:
                            yield row
                elif isinstance(source, (ast.ListComp, ast.GeneratorExp, ast.SetComp)):
                    yield source.elt
                elif isinstance(source, ast.BinOp) and isinstance(source.op, ast.Add):
                    pending.extend((source.left, source.right))
                elif isinstance(source, ast.Call) and field(source.func) in ("list", "tuple", "iter"):
                    pending.extend(source.args)
                elif isinstance(source, ast.Call) and field(source.func) == "zip":
                    columns = [list(self.alternatives(arg)) for arg in source.args]
                    if all(len(col) == 1 and isinstance(col[0], SEQUENCE) and
                           not any(isinstance(x, ast.Starred) for x in col[0].elts) for col in columns):
                        for row in zip(*(col[0].elts for col in columns)):
                            yield ast.copy_location(ast.Tuple(elts=list(row), ctx=ast.Load()), source)
                    else:
                        # With unknown lengths only the column, not the index, is known.
                        yield ast.copy_location(ast.Tuple(elts=source.args, ctx=ast.Load()), source)
                else:
                    yield source

    def unpack(self, target, expr):
        if not isinstance(target, SEQUENCE):
            yield target, expr
            return
        targets = target.elts
        star = next((i for i, dest in enumerate(targets) if isinstance(dest, ast.Starred)), None)
        for seq in self.alternatives(expr):
            if not isinstance(seq, SEQUENCE):
                for dest in targets:
                    yield from self.unpack(dest.value if isinstance(dest, ast.Starred) else dest, seq)
                continue
            values = seq.elts
            if star is None and len(values) == len(targets):
                pairs = zip(targets, values)
            elif star is not None and len(values) >= len(targets) - 1:
                end = star + len(values) - len(targets) + 1
                pairs = [*zip(targets[:star], values[:star]), *zip(targets[star+1:], values[end:])]
                rest = ast.copy_location(ast.List(elts=values[star:end], ctx=ast.Load()), seq)
                yield from self.unpack(targets[star].value, rest)
            else:
                continue
            for dest, value in pairs:
                yield from self.unpack(dest, value)

    def mapping_pairs(self, expr):
        for row in self.rows(expr):
            for pair in self.alternatives(row):
                if isinstance(pair, SEQUENCE) and len(pair.elts) == 2:
                    yield tuple(pair.elts)

    def link_loop(self, loop, expressions):
        names = {n.id for n in ast.walk(loop.target) if isinstance(n, ast.Name)}
        for expr in expressions:
            for part in ast.walk(expr):
                if isinstance(part, ast.Name) and isinstance(part.ctx, ast.Load) and part.id in names:
                    self.iterables[part] = loop

    def loop_values(self, loop, name):
        source, target = loop.iter, loop.target
        if isinstance(target, SEQUENCE):
            if (isinstance(source, ast.Call) and isinstance(source.func, ast.Attribute)
                    and source.func.attr == "items" and len(target.elts) == 2):
                for i, dest in enumerate(target.elts):
                    if field(dest) == name:
                        return list(self.mapping_column(source.func.value, i))
            return [value for row in self.rows(source) for dest, value in self.unpack(target, row)
                    if field(dest) == name]
        return [source]

    def mapping_column(self, expr, column):
        pending, seen = [expr], set()
        while pending:
            obj = pending.pop()
            if obj in seen:
                continue
            seen.add(obj)
            if isinstance(obj, ast.Name):
                pending.extend(self.bindings(obj))
                for key, value in self.writes.get((self.scope[obj], obj.id), ()):
                    if key is None:
                        pending.append(value)
                    elif column:
                        yield value
                    elif isinstance(key, ast.expr):
                        yield key
            elif isinstance(obj, ast.Dict):
                for key, value in zip(obj.keys, obj.values):
                    if key is None:
                        pending.append(value)
                    else:
                        yield value if column else key
            elif isinstance(obj, ast.DictComp):
                yield obj.value if column else obj.key
            elif isinstance(obj, ast.Call) and field(obj.func) == "dict":
                pending.extend(obj.args)
                for kw in obj.keywords:
                    if kw.arg is None:
                        pending.append(kw.value)
                    elif column:
                        yield kw.value
            elif isinstance(obj, ast.BinOp) and isinstance(obj.op, (ast.BitOr, ast.Add)):
                pending.extend((obj.left, obj.right))
            elif isinstance(obj, (ast.IfExp, ast.BoolOp)):
                pending.extend(self.references(obj))
            elif isinstance(obj, ast.Call) and (results := self.returns.get(self.resolve(obj.func))):
                pending.extend(results)
            else:
                for row in self.rows(obj):
                    for pair in self.alternatives(row):
                        if isinstance(pair, SEQUENCE) and len(pair.elts) == 2:
                            yield pair.elts[column]
                        else:
                            yield pair

    def resolve(self, name):
        module = self.roots[name]
        if isinstance(name, ast.Name):
            return self.functions.get(self.imports.get((module, name.id), (module, name.id)))
        if isinstance(name, ast.Attribute):
            instance = self.instances.get((module, ast.unparse(name.value)))
            if instance:
                return self.functions.get((instance, name.attr))
        if isinstance(name, ast.Attribute) and isinstance(name.value, ast.Name):
            owner = name.value.id
            if owner == "self":
                return self.functions.get((module, name.attr))
            if (module, owner) in self.imports:
                pkg, leaf = self.imports[module, owner]
                return self.functions.get(((pkg + "." if pkg else "") + leaf, name.attr))

    def bindings(self, node):
        if node in self.iterables:
            key = self.iterables[node], node.id
            if key in self.active_loops:
                return ()
            self.active_loops.add(key)
            try:
                return self.loop_values(*key)
            finally:
                self.active_loops.remove(key)
        owner = self.scope[node]
        while True:
            values = self.values.get((owner, node.id), []) + self.parameters.get((owner, node.id), [])
            if values:
                if owner in self.handlers and (owner, node.id) not in self.values:
                    return [value for value in values if self.scope[value] in self.handlers]
                return values
            if self.scope[owner] == owner:
                imported = self.imports.get((self.roots[node], node.id))
                if imported:
                    module, name = imported
                    return self.values.get((self.definitions.get(module), name), ())
                return ()
            owner = self.scope[owner]

    def keys(self, expr):
        pending, seen, keys = [expr], set(), set()
        while pending:
            key = pending.pop()
            if key in seen:
                continue
            seen.add(key)
            if isinstance(key, ast.Name):
                pending.extend(self.bindings(key))
            else:
                keys.update(static_keys(key))
        return keys

    def fields(self, node):
        if isinstance(node, ast.Dict):
            for key, expr in zip(node.keys, node.values):
                for tag in self.keys(key):
                    yield tag, expr
        elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            simple = [(target, node.value) for target in targets if not isinstance(target, SEQUENCE)]
            for target, value in simple + self.unpacked.get(node, []):
                if isinstance(target, ast.Subscript):
                    for tag in self.keys(target.slice):
                        yield tag, value
                else:
                    yield field(target), value
        elif isinstance(node, ast.Call):
            yield from items(node)
            if isinstance(node.func, ast.Attribute) and node.func.attr == "setdefault" and len(node.args) == 2:
                for tag in self.keys(node.args[0]):
                    yield tag, node.args[1]
            if field(node.func) in ("dict", "update") and node.args:
                for key, value in self.mapping_pairs(node.args[0]):
                    for tag in self.keys(key):
                        yield tag, value
        else:
            yield from items(node)

    def indexed_values(self, node, key, position=None):
        pending = [node]
        seen = set()
        while pending:
            obj = pending.pop()
            if obj in seen:
                continue
            seen.add(obj)
            if isinstance(obj, ast.Name):
                pending.extend(self.bindings(obj))
                for index, expr in self.writes.get((self.scope[obj], obj.id), ()):
                    if index is None:
                        pending.append(expr)
                        for name, value in self.mapping_pairs(expr):
                            if key.intersection(self.keys(name)):
                                yield value
                    elif index in key or key.intersection(self.keys(index)):
                        yield expr
            elif isinstance(obj, (ast.Dict, ast.Call)):
                for tag, expr in self.fields(obj):
                    if tag in key:
                        yield expr
                if isinstance(obj, ast.Dict):
                    pending.extend(expr for tag, expr in zip(obj.keys, obj.values) if tag is None)
                else:
                    pending.extend(kw.value for kw in obj.keywords if kw.arg is None)
                    if field(obj.func) == "dict":
                        pending.extend(obj.args)
                    elif self.resolve(obj.func):
                        pending.extend(self.returns[self.resolve(obj.func)])
            elif isinstance(obj, (ast.Tuple, ast.List)):
                if type(position) is int:
                    if -len(obj.elts) <= position < len(obj.elts):
                        yield obj.elts[position]
                elif key:
                    pending.extend(obj.elts)
                else:
                    yield from obj.elts
            elif isinstance(obj, (ast.ListComp, ast.GeneratorExp, ast.SetComp)):
                pending.append(obj.elt)

    def references(self, node):
        if isinstance(node, ast.Name):
            yield from self.bindings(node)
            for _, value in self.writes.get((self.scope[node], node.id), ()):
                yield value
        elif isinstance(node, ast.Attribute):
            yield from self.indexed_values(node.value, {node.attr})
        elif isinstance(node, ast.Dict):
            yield from node.values
        elif isinstance(node, ast.DictComp):
            yield node.value
        elif isinstance(node, ast.Subscript):
            if isinstance(node.slice, ast.Slice):
                yield node.value
            else:
                position = node.slice.value if isinstance(node.slice, ast.Constant) else None
                yield from self.indexed_values(node.value, self.keys(node.slice), position)
        elif isinstance(node, ast.Call):
            fn = self.resolve(node.func)
            if fn and field(node.func) not in ("module_text", "text", "annotated", "template"):
                yield from self.returns[fn]
                return
            name = field(node.func)
            if name in {"text", "annotated", "module_text", "template", "section"}:
                return
            if isinstance(node.func, ast.Attribute):
                if name in {"get", "setdefault", "pop"} and node.args:
                    yield from self.indexed_values(node.func.value, self.keys(node.args[0]))
                    yield from node.args[1:]
                    return
                yield node.func.value
                if name not in ("join", "format", "format_map", "substitute"):
                    yield from (arg for arg in node.args if literal(arg) and wording(arg.value))
                    return
            yield from node.args
            if name != "format":
                yield from (kw.value for kw in node.keywords)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return
        elif isinstance(node, (ast.JoinedStr, ast.BoolOp, ast.BinOp,
                               ast.List, ast.Tuple, ast.Set, ast.Await, ast.Starred)):
            yield from ast.iter_child_nodes(node)
        elif isinstance(node, ast.FormattedValue):
            yield node.value
        elif isinstance(node, ast.IfExp):
            yield node.body
            yield node.orelse
        elif isinstance(node, (ast.GeneratorExp, ast.ListComp, ast.SetComp)):
            yield node.elt
        elif isinstance(node, ast.Lambda):
            yield node.body

    def literals(self, expression, strict):
        stack = [(expression, strict)]
        while stack:
            value, mode = stack.pop()
            if not value or (value, mode) in self.seen:
                continue
            self.seen.add((value, mode))
            if literal(value) and wording(value.value, strict=mode):
                yield value
            if isinstance(value, ast.Dict) or isinstance(value, ast.Call) and field(value.func) in ("dict", "update"):
                mode = False
            stack.extend((ref, mode) for ref in self.references(value))

    def display_values(self, expression):
        pending = [expression]
        seen = set()
        while pending:
            value = pending.pop()
            if value in seen:
                continue
            seen.add(value)
            if literal(value) and value.value.isalpha():
                yield value
            elif isinstance(value, ast.Name):
                pending.extend(bound for bound in self.values.get((self.scope[value], value.id), ())
                               if bound.lineno <= value.lineno)
            elif isinstance(value, (ast.IfExp, ast.BoolOp)):
                pending.extend(self.references(value))
            elif isinstance(value, ast.Call):
                name = field(value.func)
                if name == "get":
                    pending.extend(value.args[1:])
                elif name not in {"text", "module_text", "annotated", "template"}:
                    fn = self.resolve(value.func)
                    if fn:
                        pending.extend(self.returns[fn])

    def check(self):
        self.seen = set()
        found = {}
        for node in self.nodes:
            owner = self.scope[node]
            path = self.where[node]
            exported = owner in self.handlers or path.name in self.commands and "scripts" in path.parts
            fields = list(self.fields(node))
            if isinstance(node, ast.Call) and field(node.func) in ("module_text", "text", "annotated"):
                fields = []
            corrective = any(k == "code" and self.corrections.intersection(literal(s) for s in ast.walk(v))
                             for k, v in fields if v)
            for key, expr in fields:
                if is_text(key) or ((exported or corrective) and key in ("error", "out", "err", "message", "note")):
                    direct = isinstance(node, (ast.Dict, ast.Call)) and key not in ("messages", "output", "reply", "label", "response")
                    for value in self.literals(expr, direct or key in ("content", "desc", "prompt", "guidance", "label", "description", "instruction")):
                        found[value] = key
            if isinstance(node, (ast.Return, ast.Yield, ast.YieldFrom)) and (exported or isinstance(node.value, (ast.BinOp, ast.JoinedStr))
                                                 or isinstance(node.value, ast.Call) and field(node.value.func) == "join"):
                for value in self.literals(node.value, False):
                    found[value] = "return"
            if exported and isinstance(node, ast.Raise):
                for value in self.literals(node.exc, True):
                    found[value] = "tool failure"
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute) and node.func.attr in ("append", "extend", "insert") and node.args:
                    key = field(node.func.value)
                    if exported or is_text(key) or key in {"lines", "parts", "chunks", "fragments"}:
                        for value in self.literals(node.args[-1], is_text(key) and key != "messages"):
                            found[value] = "assembled text"
                if field(node.func) == "format" or field(node.func) in ("text", "annotated", "module_text") and len(node.args) >= 2:
                    for kw in node.keywords:
                        if field(node.func) != "format" and kw.arg not in {"code", "field", "event", "name", "channel"}:
                            for value in self.display_values(kw.value):
                                found[value] = "display value"
                        for value in self.literals(kw.value, False):
                            found[value] = "template argument"
                if exported and field(node.func) in ("exit", "print"):
                    for arg in node.args:
                        for value in self.literals(arg, True):
                            found[value] = "command output"
        for value, reason in found.items():
            yield f"{self.where[value]}:{value.lineno}: {reason} {value.value!r}"

def template_errors(where, text, fields=None, exact=False):
    if not isinstance(text, str) or not text.strip() or not Template(text).is_valid():
        yield f"{where} missing, empty or invalid template"
        return
    if fields is not None:
        names = set(Template(text).get_identifiers())
        if names - fields or exact and fields - names:
            yield f"{where} expects {sorted(names)} but received {sorted(fields)}"


def static_keys(node):
    if isinstance(node, ast.IfExp):
        return static_keys(node.body) | static_keys(node.orelse)
    return {literal(node)} - {None}


def bindings(graph, modules):
    def read(path):
        return yaml.safe_load((modules / path).read_bytes())

    prompts = read("agent/todos/data/prompts.yaml")
    fields = set(read("agent_common/api/data/structures.yaml")["structures"]["PromptValues"])
    for section, rows in prompts["system"].items():
        for key, text in rows.items():
            yield from template_errors(f"prompts.yaml system.{section}.{key}", text, fields)
    catalogs = {}
    substitutions = {}
    for node in graph.nodes:
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "substitute" and node.args:
            receiver, args = node.func.value, node.args[0]
            for target in graph.bindings(receiver) if isinstance(receiver, ast.Name) else [receiver]:
                for value in graph.bindings(args) if isinstance(args, ast.Name) else [args]:
                    if isinstance(value, (ast.Dict, ast.Call)):
                        substitutions[target] = {name for name, _ in graph.fields(value)}
    for node in graph.nodes:
        if not isinstance(node, ast.Call) or len(node.args) < 2:
            continue
        fn = field(node.func)
        if fn not in ("text", "annotated", "template", "module_text"):
            continue
        section, key = node.args[:2]
        group = literal(section)
        where = f"{graph.where[node]}:{node.lineno}"
        if fn == "module_text":
            if not group or not literal(key):
                yield f"{where} module_text requires literal catalog and message keys"
                continue
            if group not in catalogs:
                catalogs[group] = read(Path(group) / "data/messages.yaml")
            data = catalogs[group]
        elif group is None and fn == "template" and isinstance(node.func, ast.Name):
            continue
        else:
            data = prompts.get(group)
        if not isinstance(data, dict):
            yield f"{where} unknown template section {group!r}"
            continue
        values = substitutions.get(node) if fn == "template" else {kw.arg for kw in node.keywords}
        if values and None in values:
            values = None
        keys = static_keys(key)
        if not keys:
            keys = set(graph.keys(key)) - {None}
        for tag in keys or (name for name in data if isinstance(data[name], str)):
            yield from template_errors(f"{where} {group}.{tag}", data.get(tag),
                                       values if keys else None, bool(literal(key)))
