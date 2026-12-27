"""Locate unowned execution calls and writes to frame and completion evidence."""
import ast
from collections import defaultdict
from pathlib import Path


FRAMES = Path("ai_new/modules/agent/todos/private/_frames.py")
COMPLETION = FRAMES.with_name("_completion.py")

# One call site per owner. These are boundaries between implementations.
# State transitions and completion rules belong only to execution.yaml.
CALLERS = {
    "_checkpoint.open_session": {"_execute.run_serial", "_fork.restore"},
    "_journal.Session": {"_checkpoint.open_session"},
    "_checkpoint._ticket": {"_checkpoint.open_session"},
    "_checkpoint._conversation": {"_checkpoint.open_session"},
    "_checkpoint._waiting": {"_checkpoint.open_session"},
    "_completion.restore": {"_checkpoint.open_session"},
    "_runner.run": {"_execute.run_serial", "_fork.Branch.decision"},
    "_runner.model": {"_runner.run"},
    "_runner.tool": {"_runner.run"},
    "_execute.next_action": {"_runner.run"},
    "_execute.new_turn": {"_runner.model"},
    "_execute.prepare": {"_runner.model"},
    "todo-infer": {"_runner.model"},
    "_execute.interpret": {"_runner.model"},
    "_execute.dispatch_slot": {"_runner.tool"},
    "_execute.execute_slot": {"_runner.tool"},
    "_execute.invoke": {"_execute.execute_slot"},
    "_execute.receive_slot": {"_execute.execute_slot", "_execute.collect_checklist"},
}

# Independent generations never advance a ticket or interpret a Todo response.
INDEPENDENT_CHAT = {"_compare.sample", "_rerank.choose_batch", "_skill.preview", "_summary.request"}


def execution_issues(sources):
    """Check direct calls including aliased imports. The ticket trials verify data flow."""
    seen = defaultdict(list)
    issues = []
    definitions = {}
    for path, tree in sources.items():
        # Resolve imports relative to the Todo package without importing the application.
        symbols = {}
        parents = {}
        for node in ast.walk(tree):
            parents.update((child, node) for child in ast.iter_child_nodes(node))
            if isinstance(node, ast.Import):
                for item in node.names:
                    if item.asname:
                        symbols[item.asname] = item.name.split(".")[-1]
            elif isinstance(node, ast.ImportFrom):
                prefix = (node.module or "").split(".")[-1]
                for item in node.names:
                    symbols[item.asname or item.name] = (
                        f"{prefix}.{item.name}" if prefix.startswith("_") else item.name)

        def name(node):
            if isinstance(node, ast.Name):
                return symbols.get(node.id, f"{path.stem}.{node.id}")
            if isinstance(node, ast.Attribute):
                return f"{name(node.value)}.{node.attr}"
            return ""

        def scope(node):
            parts = []
            while node in parents:
                node = parents[node]
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    parts.append(node.name)
            return ".".join([path.stem, *reversed(parts)])

        for node, parent in parents.items():
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                definitions[f"{scope(node)}.{node.name}"] = f"{path.as_posix()}:{node.lineno}"
            if isinstance(node, ast.Constant) and node.value == "llm.chat" and scope(node) not in INDEPENDENT_CHAT:
                issues.append(f"{path.as_posix()}:{node.lineno} {scope(node)} bypasses todo-infer.")
            if not isinstance(node, (ast.Name, ast.Attribute)) or not isinstance(node.ctx, ast.Load):
                continue
            target = name(node)
            direct = isinstance(parent, ast.Call) and parent.func is node
            if (target == "_contract.run" and direct and parent.args
                    and isinstance(parent.args[0], ast.Constant) and parent.args[0].value == "todo-infer"):
                target = "todo-infer"
            if target not in CALLERS:
                continue
            caller = scope(node)
            location = f"{path.as_posix()}:{node.lineno}"
            if not direct or caller not in CALLERS[target]:
                issues.append(f"{location} {caller} accesses {target} outside its direct owner. "
                              f"Use {', '.join(sorted(CALLERS[target]))}.")
            else:
                seen[target, caller].append(location)
    for target, callers in CALLERS.items():
        for caller in sorted(callers):
            calls = seen[target, caller]
            if len(calls) != 1:
                issues.append(f"{definitions.get(caller, caller)} expected one {caller} -> {target} call. "
                              f"Observed {len(calls)} at {calls}. Check the shared ticket path.")
    return issues


# A field writer is a specific operation in the owning module. This does not
# specify legal events, destinations or business outcomes.
WRITERS = {
    "state": (FRAMES, {"create", "transition", "rewind_request"}),
    "events": (FRAMES, {"create", "transition", "rewind_request", "take_events"}),
    "transitions": (FRAMES, {"take_events"}),
    "prepared_by": (FRAMES, {"transition"}),
    "waiting": (FRAMES, {"dispatch", "receive", "child", "collect"}),
    "successful": (COMPLETION, {"reset", "apply"}),
    "counts_for_completion": (COMPLETION, {"record_receipt"}),
    "lookup_errors": (COMPLETION, {"record_receipt"}),
}


class _Writes(ast.NodeVisitor):
    def __init__(self, path, states):
        self.path, self.states = path, states
        self.aliases, self.scope, self.issues = {}, [], []

    def visit_FunctionDef(self, node):
        outer, self.aliases = self.aliases, self.aliases.copy()
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()
        self.aliases = outer

    visit_AsyncFunctionDef = visit_ClassDef = visit_FunctionDef

    def resolve(self, node):
        if isinstance(node, ast.Name):
            return self.aliases.get(node.id, node)
        return node

    def literal(self, node):
        node = self.resolve(node)
        return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None

    def frame(self, node, seen=frozenset()):
        """Follow the copied mapping, not arbitrary fields read while building a view."""
        if node in seen:
            return False
        seen = seen | {node}
        if isinstance(node, ast.Name):
            if node.id in {"frame", "parent"} or node.id.endswith("_frame"):
                return True
            return node.id in self.aliases and self.frame(self.aliases[node.id], seen)
        if isinstance(node, ast.Subscript):
            return self.stack(node.value)
        if isinstance(node, ast.Call):
            func = self.resolve(node.func)
            if isinstance(func, ast.Attribute):
                if func.attr == "copy" and not node.args:
                    return self.frame(func.value, seen)
                if func.attr in {"create", "child", "checklist_batch"}:
                    return True
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
            if name in {"copy", "deepcopy"} and node.args:
                return self.frame(node.args[0], seen)
        if isinstance(node, ast.Dict):
            return any(k is None and self.frame(v, seen) for k, v in zip(node.keys, node.values))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "dict":
            return (any(self.frame(arg, seen) for arg in node.args)
                    or any(kw.arg is None and self.frame(kw.value, seen) for kw in node.keywords))
        return False

    def stack(self, node, seen=frozenset()):
        node = self.resolve(node)
        if node in seen:
            return False
        seen = seen | {node}
        if isinstance(node, ast.Subscript):
            return self.literal(node.slice) == "stack"
        if isinstance(node, ast.Attribute) and node.attr in {"active", "pending"}:
            return self.stack(node.value, seen)
        if isinstance(node, ast.BoolOp):
            return any(self.stack(value, seen) for value in node.values)
        if isinstance(node, ast.IfExp):
            return self.stack(node.body, seen) or self.stack(node.orelse, seen)
        return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in {"get", "setdefault", "__getitem__"}
                and node.args and self.literal(node.args[0]) == "stack")

    def slot_write(self, node):
        scope = ".".join(self.scope) or "<module>"
        self.issues.append(f"{self.path.as_posix()}:{node.lineno} {scope} replaces a stack slot. "
                           "Reduce the existing frame in place. Use append and pop for child lifetimes.")

    def write(self, node, receiver, field, value=None):
        if field not in WRITERS:
            return
        # Workspace, selector and node status records also contain state/events.
        if field in ("state", "events") and receiver is not None and not self.frame(receiver):
            if field == "events" or self.literal(value) not in self.states:
                return
        owner, functions = WRITERS[field]
        scope = ".".join(self.scope)
        if self.path != owner or scope not in functions:
            self.issues.append(f"{self.path.as_posix()}:{node.lineno} {scope or '<module>'} writes {field}. "
                               f"Use {owner.name} ({', '.join(sorted(functions))}).")

    def fields(self, node, seen=frozenset()):
        node = self.resolve(node)
        if node in seen:
            return
        seen = seen | {node}
        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                if key is None:
                    yield from self.fields(value, seen)
                else:
                    yield self.literal(key), value
        elif isinstance(node, (ast.List, ast.Tuple)):
            for pair in node.elts:
                pair = self.resolve(pair)
                if isinstance(pair, (ast.List, ast.Tuple)) and len(pair.elts) == 2:
                    yield self.literal(pair.elts[0]), pair.elts[1]
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            yield from self.fields(node.left, seen)
            yield from self.fields(node.right, seen)
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == "dict" and node.args:
                yield from self.fields(node.args[0], seen)
            for kw in node.keywords:
                if kw.arg is None:
                    yield from self.fields(kw.value, seen)
                else:
                    yield kw.arg, kw.value

    def container(self, node, receiver):
        """Follow aliases to a list, an element in it or a nested mapping."""
        current = self.resolve(receiver)
        seen = set()
        while isinstance(current, ast.Subscript) and current not in seen:
            seen.add(current)
            self.write(node, current.value, self.literal(current.slice))
            current = self.resolve(current.value)
        if (isinstance(current, ast.Call) and isinstance(current.func, ast.Attribute)
                and current.func.attr in {"get", "setdefault"} and current.args):
            self.write(node, current.func.value, self.literal(current.args[0]))

    def replacement(self, target, mapping):
        # Replacing a stack element also replaces its object identity.
        for field, value in self.fields(mapping):
            self.write(target, None, field, value)

    def assign(self, target, value):
        if isinstance(target, ast.Name):
            self.aliases[target.id] = self.resolve(value)
        elif isinstance(target, ast.Subscript):
            self.write(target, target.value, self.literal(target.slice), value)
            self.container(target, target.value)
            if self.stack(target.value):
                self.slot_write(target)
                self.replacement(target, value)
            elif self.stack(target):
                items = self.resolve(value)
                if isinstance(items, (ast.List, ast.Tuple)):
                    for item in items.elts:
                        self.replacement(target, item)
        else:
            self.visit(target)

    def visit_Assign(self, node):
        self.visit(node.value)
        for target in node.targets:
            self.assign(target, node.value)

    def visit_AnnAssign(self, node):
        if node.value is not None:
            self.visit(node.value)
            self.assign(node.target, node.value)

    def visit_Subscript(self, node):
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            if self.stack(node.value):
                self.slot_write(node)
            self.write(node, node.value, self.literal(node.slice))
            self.container(node, node.value)
        self.generic_visit(node)

    def visit_AugAssign(self, node):
        if isinstance(node.op, ast.BitOr):
            for key, value in self.fields(node.value):
                self.write(node, node.target, key, value)
        self.container(node, node.target)
        self.generic_visit(node)

    def visit_Call(self, node):
        func = self.resolve(node.func)
        method = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
        if (method in {"setitem", "delitem", "__setitem__", "__delitem__"}
                and node.args and self.stack(node.args[0])):
            self.slot_write(node)
        if isinstance(func, ast.Attribute):
            receiver = func.value
            if (method in {"__setitem__", "__delitem__", "__imul__", "clear", "insert", "remove", "reverse", "sort", "update"}
                    and self.stack(receiver)):
                self.slot_write(node)
            if method in {"append", "extend", "insert", "remove", "pop", "clear", "reverse", "sort",
                          "popitem", "setdefault", "__delitem__", "__setitem__", "update"}:
                self.container(node, receiver)
            if method in {"pop", "setdefault", "__delitem__", "__setitem__"} and node.args:
                self.write(node, receiver, self.literal(node.args[0]), node.args[-1])
            if method == "update":
                for source in [node, *node.args]:
                    for key, value in self.fields(source):
                        self.write(node, receiver, key, value)
        if isinstance(node.func, ast.Name) and node.func.id == "dict":
            self.constructor(node)
        self.generic_visit(node)

    def constructor(self, node):
        fields = dict(self.fields(node))
        if self.frame(node):
            self.replacement(node, node)
        elif "events" in fields and self.literal(fields.get("state")) in self.states:
            self.write(node, None, "state")
            self.write(node, None, "events")
        if "successful" in fields:
            self.write(node, None, "successful")

    def visit_Dict(self, node):
        self.constructor(node)
        self.generic_visit(node)


def state_issues(path, source, transitions):
    states = set(transitions) | {target for edges in transitions.values() for target in edges.values()}
    visitor = _Writes(path, states)
    visitor.visit(ast.parse(source, filename=str(path)))
    return sorted(set(visitor.issues))
