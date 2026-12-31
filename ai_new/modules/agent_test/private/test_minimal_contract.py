"""Exercise executable contracts with deterministic receipts and no live inference."""
import ast
from functools import cache
import inspect
import sys
import re
import copy
from pathlib import Path
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch
from tree_sitter import Language, Parser
import tree_sitter_javascript

from _prompt_fixture import DEMANDS, MODULES, bind_case, engine_for, fixture, load, prompt
from _state_gate import FRAMES, execution_issues, state_issues
from ai_new.modules.agent_test import HERE, bind_cases, checks, iter_tests
from ai_new.modules.agent.todos.private import _content, _context, _contract, _frames, _graph, _inputs, _schema as tool_schema
from ai_new.modules.agent_common.demand_engine.private import _engine, _schema


def boundary_errors(tree, depth, owner, permissions):
    families = {
        "stdlib_io": "os pathlib shutil sqlite3 sqlite_vec subprocess tempfile urllib socket requests httpx ssl",
        "clock_codec": "datetime time json yaml base64 uuid secrets random hashlib",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level > depth:
                yield node.lineno, "relative import outside module"
            names = [node.module or ""] if not node.level else []
        elif isinstance(node, ast.Import):
            names = [item.name for item in node.names]
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "open":
            names = ["os"]
        else:
            continue
        for name in names:
            first = name.split(".")[0]
            if first == "ai_new" and not (
                    owner in {"exec", "store"} and isinstance(node, ast.ImportFrom)
                    and name == "ai_new.modules.agent_common" and [n.name for n in node.names] == ["plat"]):
                yield node.lineno, name
            for family, imports in families.items():
                if first in imports.split() and owner not in permissions[family]["modules"]:
                    yield node.lineno, name


def tool_targets(tool):
    target = tool.get("demand")
    if isinstance(target, dict):
        return tuple(target.values())
    return (target,) if target else ()


def console_calls(source):
    parser = Parser(Language(tree_sitter_javascript.language()))
    tree = parser.parse(source.encode())
    if tree.root_node.has_error:
        raise AssertionError("Check console JavaScript syntax")

    def targets(node):
        if node.type == "ternary_expression":
            for field in ("consequence", "alternative"):
                yield from targets(node.child_by_field_name(field))
        elif node.type == "string":
            yield node.text.decode()[1:-1]
        else:
            raise AssertionError("Use explicit console demand names in api() calls")

    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.type == "call_expression" and node.child_by_field_name("function").text == b"api":
            yield from targets(node.child_by_field_name("arguments").named_children[0])
        stack.extend(node.named_children)


def console_case_calls(owner, method, definitions):
    """Follow calls from one bound method to the demand engine, including inherited helpers."""
    seen = set()

    def calls(node):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            return
        if isinstance(node, ast.If) and isinstance(node.test, ast.Constant):
            yield from calls(ast.Module(body=node.body if node.test.value else node.orelse, type_ignores=[]))
            return
        if isinstance(node, ast.Call):
            yield node
        for child in ast.iter_child_nodes(node):
            yield from calls(child)
            if isinstance(child, (ast.Return, ast.Raise)):
                break

    def follow(body, arguments):
        key = body, tuple(sorted(arguments.items()))
        if key in seen:
            return
        seen.add(key)
        local = {f.name: f for f in body.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for call in calls(ast.Module(body=body.body, type_ignores=[])):
            target = call.func
            values = [arg.value if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
                      else arguments.get(arg.id) if isinstance(arg, ast.Name) else None for arg in call.args]
            if isinstance(target, ast.Name) and target.id in local:
                helper = local[target.id]
            elif isinstance(target, ast.Attribute):
                if (target.attr in ("run_callable", "arun_callable") and isinstance(target.value, ast.Attribute)
                        and target.value.attr == "demand_engine" and values and values[0]):
                    yield values[0]
                    continue
                if not isinstance(target.value, ast.Name) or target.value.id != "self":
                    continue
                fn = getattr(owner, target.attr, None)
                if not inspect.isfunction(fn) or not Path(fn.__code__.co_filename).is_relative_to(HERE):
                    continue
                helper = definitions(fn)
                values.insert(0, None)
            else:
                continue
            if helper:
                params = [*helper.args.posonlyargs, *helper.args.args]
                yield from follow(helper, {p.arg: v for p, v in zip(params, values) if v})

    if root := definitions(method):
        yield from follow(root, {})


def exercised_console_demands(console, rows):
    @cache
    def functions(path):
        return {(node.name, (node.decorator_list or [node])[0].lineno): node
                for node in ast.walk(ast.parse(Path(path).read_bytes(), filename=path))
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}

    def definition(fn):
        code = fn.__code__
        return functions(code.co_filename).get((code.co_name, code.co_firstlineno))

    exercised = set()
    for row in rows:
        if not row.get("enabled", True) or not console.intersection(row["demands"]):
            continue
        tests = list(iter_tests(unittest.TestLoader().loadTestsFromName(row["module"])))
        bound = bind_cases(row, [test.id() for test in tests])
        for test in tests:
            need = console.intersection(bound[test.id()]["demands"]) - exercised
            if need:
                method = getattr(type(test), test._testMethodName)
                exercised.update(need.intersection(console_case_calls(type(test), method, definition)))
    return exercised


class Boundaries(unittest.TestCase):
    def ticket_sources(self):
        root = MODULES.parents[1]
        return {path.relative_to(root): ast.parse(path.read_bytes(), filename=str(path))
                for path in sorted((MODULES / "agent/todos").rglob("*.py"))}

    def test_ticket_entry_points_share_checkpoint_and_action_owners(self):
        issues = execution_issues(self.ticket_sources())
        self.assertFalse(issues, "\n".join(issues))

    def test_execution_owner_mutations(self):
        sources = self.ticket_sources()
        folder = FRAMES.parent
        # Mutate the actual caller, leaving both the callee and its other callers intact.
        for file, target in (("_fork", "run"), ("_execute", "open_session"),
                             ("_checkpoint", "_ticket"), ("_checkpoint", "_waiting"),
                             ("_runner", "interpret"), ("_runner", "execute_slot")):
            with self.subTest(module=file, call=target):
                path = folder / (file + ".py")
                changed = copy.deepcopy(sources[path])
                calls = [node for node in ast.walk(changed) if isinstance(node, ast.Call)
                         and ast.unparse(node.func).split(".")[-1] == target]
                self.assertTrue(calls, target)
                for call in calls:
                    call.func = ast.Name(id="substitute", ctx=ast.Load())
                errors = execution_issues({**sources, path: changed})
                self.assertTrue(any(path.name in e and target in e and "Observed 0" in e for e in errors), errors)

        path = folder / "_other_driver.py"
        for extra, violation in (
                ("from . import _execute as e\ne.interpret(*args)", "_execute.interpret"),
                ("import ai_new.modules.agent.todos.private._execute as e\ne.prepare(*args)", "_execute.prepare"),
                ("from ._runner import run as drive\ndrive(*args)", "_runner.run"),
                ("from . import _execute as e\napply = e.execute_slot\napply(*args)", "_execute.execute_slot"),
                ("ctx.api.acall('llm.chat', request)", "bypasses todo-infer")):
            with self.subTest(extra=extra):
                issues = execution_issues({**sources, path: ast.parse(extra)})
                self.assertTrue(any(path.name in e and violation in e for e in issues), issues)

        path = folder / "_runner.py"
        changed = copy.deepcopy(sources[path])
        model, = [n for n in changed.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "model"]
        model.body.extend(copy.deepcopy(model.body))
        errors = execution_issues({**sources, path: changed})
        self.assertTrue(any("todo-infer" in e and "Observed 2" in e for e in errors), errors)

    def test_console_calls_exclude_labels_and_payloads(self):
        source = """const label = "only-a-label"; // api("comment")
                    api(flag ? "start" : "stop", {id:"payload"});"""
        self.assertEqual(set(console_calls(source)), {"start", "stop"})

    def test_console_case_calls_require_a_bound_path_to_dispatch(self):
        class Shared:
            def invoke(self, name):
                return self.ctx.demand_engine.run_callable(name, {})

        class Probe(Shared, unittest.TestCase):
            def helper(self):
                self.ctx.demand_engine.run_callable("direct", {})

            def unused(self):
                self.invoke("unreachable")

            def runTest(self):
                def nested():
                    self.invoke("unreachable")

                self.helper()
                self.invoke("inherited")
                if False:
                    self.unused()

        demands = {"direct", "inherited", "unreachable", "declared"}
        row = dict(module="_console_probe", demands=sorted(demands),
                   cases=[dict(test="runTest", demands=sorted(demands), asserts="Dispatch to the engine.")])
        module = ModuleType(row["module"])
        module.Probe = Probe
        with patch.dict(sys.modules, {row["module"]: module}):
            self.assertEqual(exercised_console_demands(demands, [row]), {"direct", "inherited"})
            self.assertEqual(exercised_console_demands(demands, [dict(row, enabled=False)]), set())
            with patch.object(Probe, "helper", lambda self: None):
                self.assertEqual(exercised_console_demands(demands, [row]), {"inherited"})
            with patch.object(Probe, "invoke", lambda self, name: None):
                self.assertEqual(exercised_console_demands(demands, [row]), {"direct"})
            row["cases"][0]["demands"] = ["declared"]
            self.assertEqual(exercised_console_demands(demands, [row]), set())

    def test_state_writes_belong_to_the_reducers(self):
        root = MODULES.parents[1]
        graph = fixture()[2]["transitions"]
        paths = [*root.glob("*.py"), *(root / "scripts").rglob("*.py"),
                 *(MODULES / "agent").rglob("*.py"), *(MODULES / "agent_common").rglob("*.py")]
        issues = [issue for path in sorted(paths)
                  for issue in state_issues(path.relative_to(root), path.read_text(encoding="utf-8"), graph)]
        self.assertFalse(issues, "\n".join(issues))

    def test_state_write_mutations(self):
        graph = fixture()[2]["transitions"]
        new = Path("ai_new/modules/agent/new/private/_frames.py")
        for source, field in (
            ("frame['state'] = 'preparing'", "state"),
            ("alias = frame\nalias.update(state=other)", "state"),
            ("frame.update([('state', 'returned')])", "state"),
            ("pairs: tuple = (('state', choose()),)\nframe.update(pairs)", "state"),
            ("rec['stack'][-1] = dict(frame, state='returned')", "state"),
            ("rec['stack'][-1] = {**frame, 'state': 'returned'}", "state"),
            ("frames = rec['stack']\nframes[-1] = dict(other, state=choose())", "state"),
            ("rec['stack'] = [{**other, 'state': choose()}]", "state"),
            ("copy = {**frame, 'state': choose()}", "state"),
            ("rec['stack'][-1] |= {'prepared_by': 'assembled'}", "prepared_by"),
            ("del frame['waiting']", "waiting"),
            ("alias = frame['events']\nalias.pop()", "events"),
            ("frame.get('events')[-1]['target'] = 'returned'", "events"),
            ("frame['events'].append({})", "events"),
            ("frame.update({'events': []})", "events"),
            ("meta.update(successful=[])", "successful"),
            ("key = 'successful'\nrec['meta'][key].append('todo')", "successful"),
            ("saved = meta.get('successful')\nsaved.clear()", "successful"),
            ("saved: list = meta['successful']\nsaved.append('publish')", "successful"),
            ("turn['transitions'] = []", "transitions"),
            ("obs.setdefault('counts_for_completion', True)", "counts_for_completion"),
            ("obs['lookup_errors'] = []", "lookup_errors"),
        ):
            with self.subTest(source=source):
                issues = state_issues(new, source, graph)
                self.assertTrue(any(f"writes {field}." in issue and new.as_posix() in issue for issue in issues),
                                (source, issues))
        self.assertTrue(state_issues(FRAMES, "def bypass(frame): frame['state'] = 'slots'", graph))
        self.assertTrue(state_issues(new, "def transition(frame): frame['state'] = 'slots'", graph))
        copied = "temp = rec['stack'][-1].copy()\ntemp['state'] = result\n"
        self.assertTrue(any("writes state." in issue for issue in state_issues(new, copied, graph)))
        for source in (
            copied + "rec['stack'][-1] = temp\n_frames.block(rec)",
            "rec['stack'][slot] = replacement",
            "self.rec['stack'][-1:] = [replacement]",
            "items: list = rec.get('stack') or []\nalias = items\nalias[:] = replacements",
            "items = rec['stack']\nitems[-1], items[0] = items[0], items[-1]",
            "del rec['stack'][-1]",
            "rec['stack'].__setitem__(-1, replacement)",
            "setter = self.rec['stack'].__setitem__\nsetter(slice(-1, None), replacements)",
            "list.__setitem__(rec['stack'], -1, replacement)",
            "operator.setitem(rec['stack'], -1, replacement)",
            "rec['stack'].active[slot] = replacement",
            "rec['stack'].pending.update(changes)",
        ):
            with self.subTest(source=source):
                issues = state_issues(new, source, graph)
                self.assertTrue(any("replaces a stack slot" in issue for issue in issues), (source, issues))
        read = """
slots = rec['stack']
current = slots[-1]
snapshot = current.copy()
snapshot['input'] = shorter
slots.append(frames.child(current))
slots.pop()
view = self.rec['stack'][:]
view[-1] = projection
queue = unrelated.copy()
queue[-1] = result
event = frame['events'][-1]
result: list = meta['successful']
observed = result[0]
snapshot = {**frame}
view = dict(frame, results=[])
report = dict(path=frame['path'])
reply = dict(report, state='returned')
audit.update([('state', 'failed')])
"""
        self.assertEqual(state_issues(new, read, graph), [])

    def test_owners(self):
        ledger = load(MODULES / "agent_common/api/data/capability-routes.yaml")
        permissions = ledger["capability_modules"]
        modules = [p.parent for p in MODULES.glob("agent*/*/__init__.py")
                   if p.parent.parent.name in ("agent", "agent_common")]
        names = [path.name for path in modules]
        self.assertEqual(len(names), len(set(names)))
        for group in permissions.values():
            self.assertFalse(set(group["modules"]) - set(names))
            self.assertFalse(set(group["modules"]) & {p.name for p in modules if p.parent.name == "agent"})
        errors = []
        for module in modules:
            for path in module.rglob("*.py"):
                tree = ast.parse(path.read_text(encoding="utf8"))
                depth = len(path.relative_to(module).parts)
                for line, item in boundary_errors(tree, depth, module.name, permissions):
                    errors.append(f"{path}:{line} {item} must go through the capability owner")
        self.assertEqual(errors, [])
        for source in ("import yaml", "import ai_new.modules.agent.sessions", "from ...other import x", "open(path)"):
            self.assertTrue(list(boundary_errors(ast.parse(source), 2, "todos", permissions)), source)

    def test_business_edges_match_declared_routes(self):
        from ai_new.modules.agent_common.api.private._registry import PLATFORM_UTILS
        api = MODULES / "agent_common/api/data"
        rows = load(api / "internal-calls.yaml")["calls"]
        baseline = load(api / "internal-calls-baseline.yaml")
        declared = {(row["caller"], route) for row in rows for route in row["targets"]}
        self.assertEqual(len(declared), sum(len(row["targets"]) for row in rows))
        self.assertTrue(all(row["reason"].strip() for row in rows))
        self.assertLessEqual(len(rows), baseline["callers"])
        self.assertLessEqual(len(declared), baseline["edges"])
        routes = {key for path in MODULES.glob("agent*/*/data/api.yaml") for key in load(path)["routes"]}
        actual = set()
        for path in (MODULES / "agent").rglob("*.py"):
            owner = path.relative_to(MODULES / "agent").parts[0]
            for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
                if isinstance(node, ast.Call):
                    if ast.unparse(node.func).split(".")[-1] not in {"call", "acall"}:
                        continue
                    args = node.args
                    if args and isinstance(args[0], ast.Name) and args[0].id == "ctx":
                        args = args[1:]
                    candidates = args[:1]
                elif isinstance(node, ast.For) and isinstance(node.iter, (ast.Tuple, ast.List)):
                    candidates = [part for part in ast.walk(node.iter) if isinstance(part, ast.Constant)]
                else:
                    continue
                for arg in candidates:
                    if not isinstance(arg, ast.Constant) or arg.value not in routes:
                        continue
                    target = arg.value.split(".")[0]
                    if target != owner and target not in PLATFORM_UTILS:
                        actual.add((owner, arg.value))
        self.assertEqual(actual, declared, "Move new business calls into demand steps. Remove retired routes.")

    def test_declared_routes_are_reachable(self):
        api = MODULES / "agent_common/api/data"
        edges = load(api / "capability-routes.yaml")["capabilities"]
        routes = {key for f in MODULES.glob("agent*/*/data/api.yaml") for key in load(f)["routes"]}
        console = load(DEMANDS.parent / "console.yaml")["console"]
        defaults = load(MODULES / "agent_common/boot/data/profiles.yaml")
        files = {f.stem: load(f) for f in DEMANDS.glob("*.yaml")}
        referenced = {name for f in (MODULES / "agent/web/data/console").glob("*.js")
                      for name in console_calls(f.read_text(encoding="utf8"))}
        self.assertEqual(set(console), referenced, "Trace console operations to the web client")
        self.assertEqual(len(set(console)), len(console))
        missing = set(console) - exercised_console_demands(set(console), checks())
        self.assertFalse(missing, f"Missing console demand calls from bound tests: {sorted(missing)}. "
                         "Trace the declaring case through its helpers to demand_engine.run_callable.")
        self.assertEqual(set(load(api / "platform-routes.yaml")["routes"]), {"demand_engine.run"})
        pending = set(console) | set(defaults["start_demands"])
        used = set()
        roots = {"demand_engine.run", "web.gate", "auth.verify"}

        def collect(node):
            if isinstance(node, list):
                for step in node:
                    collect(step)
            elif isinstance(node, dict):
                for key in ("call",):
                    if isinstance(node.get(key), str):
                        roots.add(node[key])
                if node.get("call") == "demand_engine.run":
                    target = node["with"]["id"]
                    if isinstance(target, str):
                        pending.add(target)
                    elif "lit" in target:
                        pending.add(target["lit"])
                    elif "get" in target:
                        self.assertEqual(target, {"get": "receipt.demand"})
                    else:
                        self.fail(f"Unknown demand target: {target!r}")
                if node.get("call") == "store.update":
                    roots.add(node["with"]["fn"]["lit"])
                for value in node.values():
                    collect(value)

        todo_seen = False
        while pending:
            name = pending.pop()
            if name in used:
                continue
            self.assertIn(name, files, f"Restore the demand invoked as {name} or remove its caller")
            row = files[name]
            self.assertTrue(row.get("enabled"), name)
            self.assertEqual(name, row["id"])
            used.add(name)
            pending.update(row.get("inherit", []))
            pending.update(row.get("effects", {}).get("demands", []))
            collect(row["how"]["do"])
            if not todo_seen and "todos.run_ticket" in roots:
                todo_seen = True
                for file in (MODULES / "agent/todos/private").glob("*.py"):
                    for call in ast.walk(ast.parse(file.read_text(encoding="utf8"))):
                        if not isinstance(call, ast.Call):
                            continue
                        if ast.unparse(call.func).split(".")[-1] in {"run_callable", "run", "demand"}:
                            for arg in call.args[:2]:
                                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                                    pending.add(arg.value)
                for file in MODULES.glob("agent*/*/data/builtins.yaml"):
                    pending.update(target for tool in load(file).values() for target in tool_targets(tool))
        self.assertEqual(used, set(files), "Unreachable demand. Trace its owner to console, startup or a Todo.")
        queue = list(roots)
        while queue:
            for dep in edges.get(queue.pop(), {}).get("calls", []):
                if dep not in roots:
                    queue.append(dep)
                    roots.add(dep)
        self.assertEqual(routes, roots, "Check demand steps and cross-module calls before registering a route")
        self.assertFalse(set(edges) - roots, "Remove unreferenced capability declarations")

    def test_tool_ownership_and_targets(self):
        tools = {}
        demands = {row["id"]: row for row in map(load, DEMANDS.glob("*.yaml"))}
        for path in MODULES.glob("agent*/*/data/builtins.yaml"):
            for name, item in load(path).items():
                self.assertNotIn(name, tools, path)
                tools[name] = item
                if isinstance(item.get("demand"), dict):
                    variants = next(p["variants"] for p in item["params"] if p["name"] == "action")
                    self.assertEqual(variants.keys(), item["demand"].keys(), name)
                    for action, target in item["demand"].items():
                        fields = variants[action]
                        supplied = set(fields.get("required", [])) | set(fields.get("optional", []))
                        contract = demands[target]
                        console = set(contract.get("console_only", []))
                        self.assertFalse(console & supplied, (name, action, console))
                        for key in console:
                            self.assertTrue(contract["input"][key].endswith("?"), (name, action, key))
                        self.assertEqual(supplied | console, set(contract["input"]) - {"id"}, (name, action))
                for target in tool_targets(item):
                    demand = demands[target]
                    self.assertTrue(demand.get("enabled", True) and demand.get("callable"), name)
                    self.assertFalse(demand.get("internal"), name)
        for item in tools.values():
            if item.get("result_reader"):
                self.assertIn(item["result_reader"], tools)
        prompts, _, _ = fixture()
        for name, spec in tools.items():
            self.assertTrue(spec["returns"]["summary"].strip(), name)
        self.assertEqual(set(prompts["system"]["base"]), {"always", "window_note"})
        for former in ("result_use", "result_guidance", "parameter_hints", "history_examples"):
            self.assertNotIn(former, prompts)
        controls = {row["name"]: row for row in prompts["controls"]}
        self.assertEqual(len(controls), len(prompts["controls"]))
        library = load(MODULES / "agent/todos/data/checklists.yaml")["checklists"]
        self.assertIn(prompts["recall"]["reflection_method"], library)
        for key in library:
            if key.startswith("tools."):
                self.assertIn(key.removeprefix("tools."), tools.keys() | controls.keys(),
                              f"{key} refers to an unavailable operation. Check the registered name "
                              "and revise or retire its shipped Checklist.")
        self.assertEqual(controls["todo"]["desc"], prompts["descriptions"]["todo"])
        fields = {p["name"]: p for p in controls["todo"]["params"]}
        self.assertEqual(set(fields), {"goal", "context", "constraints", "expected_output", "receive", "handoff"})
        self.assertEqual(fields["receive"]["desc"], prompts["descriptions"]["receive"])
        self.assertEqual(fields["handoff"]["desc"], prompts["descriptions"]["handoff"])
        self.assertTrue(all(p["desc"].strip() for p in fields.values()))

    def test_prompt_fragments_are_addressable(self):
        def selected_fragments(node):
            if isinstance(node, dict):
                if node.get("append") == "selected":
                    yield node["value"]
                for value in node.values():
                    yield from selected_fragments(value)
            elif isinstance(node, list):
                for item in node:
                    yield from selected_fragments(item)

        prompts, _, _ = fixture()
        declared = {(section, key) for section, rows in prompts["system"].items() for key in rows}
        steps = load(DEMANDS / "todo-prompt.yaml")["how"]["do"]
        selected = []
        for value in selected_fragments(steps):
            section, key = value["section"], value["key"]
            self.assertEqual(value["template"], {"get": f"input.text.{section}.{key}"})
            selected.append((section, key))
        self.assertCountEqual(selected, declared)

    def test_frame_graph_is_closed(self):
        transitions = fixture()[2]["transitions"]
        initial = _frames.create(dict(input="assignment"))["state"]
        reached = {initial}
        pending = [initial]
        while pending:
            source = pending.pop()
            for event, target in transitions.get(source, {}).items():
                self.assertTrue(event and target, source)
                if target not in reached:
                    pending.append(target)
                    reached.add(target)
        self.assertEqual(reached - set(transitions), {"closed", "returned"})
        self.assertFalse(set(transitions) - reached)


class Decisions(unittest.TestCase):
    def setUp(self):
        bind_case(self)

    def test_block_records_only_the_current_frames_wait(self):
        graph = fixture()[2]["transitions"]
        for source, edges in graph.items():
            with self.subTest(source=source):
                parent = _frames.create(dict(input="caller"))
                frame = _frames.create(dict(input="assignment"))
                frame.update(state=source, waiting="invocation")
                _frames.block(dict(stack=[parent, frame]))
                self.assertEqual(parent["events"], [])
                self.assertEqual(frame["state"], edges.get("block", source))
                expected = []
                if "block" in edges:
                    expected.append(dict(state=source, event="block", target=edges["block"], invocation="invocation"))
                self.assertEqual(frame["events"], expected)

    def test_transition_matrix_and_mutated_bindings(self):
        data, rows, execution = fixture()
        graph = execution["transitions"]
        states = graph.keys() | {target for edges in graph.values() for target in edges.values()}
        events = {event for edges in graph.values() for event in edges}

        def attempt(source, event, expected, policy=execution):
            frame = _frames.create(dict(input="assignment"))
            frame["state"] = source
            before = copy.deepcopy(frame)
            if expected is None:
                with self.assertRaises(_graph.Gap):
                    _frames.transition(frame, event, practice=7)
                self.assertEqual(frame, before)
                return
            self.assertEqual(_frames.transition(frame, event, practice=7), expected)
            before["state"] = expected
            before["events"].append(dict(state=source, event=event, target=expected, practice=7))
            if expected == "preparing":
                before["prepared_by"] = event
                self.assertEqual(_inputs.projection(frame, [])["phase"], policy["model_input"]["preparing"][event])
            self.assertEqual(frame, before)

        for source in sorted(states):
            for event in sorted(events):
                expected = graph.get(source, {}).get(event)
                with self.subTest(source=source, event=event, target=expected):
                    attempt(source, event, expected)
                    if expected is None:
                        continue
                    changed = copy.deepcopy(execution)
                    edges = changed["transitions"][source]
                    del edges[event]
                    with _contract.bind(data, engine_for(rows), changed, _contract.codec(), SimpleNamespace()):
                        attempt(source, event, None)
                        edges[event] = "mutated"
                        attempt(source, event, "mutated")
                        if expected == "preparing":
                            edges[event] = expected
                            changed["model_input"]["preparing"][event] = "changed_phase"
                            attempt(source, event, expected, changed)

    def test_shipped_notes_describe_possible_situations_after_a_failed_call(self):
        from ai_new.modules.agent.todos.private import _checklists
        rows = load(MODULES / "agent/todos/data/checklists.yaml")["checklists"]
        examples = ("practice.empty", "practice.exit", "practice.repeated_receipt")
        for source in ("failure", "repeat"):
            heading = prompt("recall.ranked")
            matches = [dict(id=key, revision="fixture", path=rows[key]["path"], overview=rows[key]["overview"],
                            **_checklists.focus_fields(rows[key]),
                            source=source, method="reranked", cosine=.5) for key in examples]
            hits = matches + [dict(m) for m in matches]
            note = _context.compact_notes(hits)
            expected = [prompt("recall.notes")]
            for index, key in enumerate(examples, 1):
                path = " / ".join(rows[key]["path"])
                title, situation = rows[key]["path"][-1], rows[key]["overview"]
                self.assertTrue(title.strip() and situation.strip(), key)
                expected.append(prompt("recall.note", link=prompt("recall.method_link", index=index),
                                       headings=heading, title=path, overview=situation))
                points = [step["focus"] for step, _ in _checklists.steps(rows[key])]
                expected.extend(prompt("recall.focus", items=point) for point in points)
                self.assertEqual(note.count(situation), 1)
                self.assertIn(title, note)
                self.assertNotIn(key, note)
                self.assertNotIn(rows[key]["step"], note)
            self.assertEqual(note, "\n".join(expected))
            self.assertEqual([b["id"] for b in _context.note_bindings(hits)], list(examples))

    def test_every_prepare_event_has_a_request_projection(self):
        policy = _contract.input_policy()
        edges = [(state, event) for state, targets in _contract.transitions().items()
                 for event, dest in targets.items() if dest == "preparing"]
        self.assertTrue(edges)
        self.assertEqual({event for _, event in edges}, set(policy["preparing"]))
        self.assertEqual(set(policy["scopes"]), {"initial", "followup", "interrupt", "child", "step", "reflection"})
        for scope, origin in policy["scopes"].items():
            for previous, event in edges:
                frame = _frames.create(dict(input="same text"))
                frame.update(state=previous)
                if scope in ("initial", "followup", "interrupt"):
                    frame["entry"] = scope
                elif scope == "reflection":
                    frame["reflection"] = True
                else:
                    frame["caller"] = 9
                    if scope == "step":
                        frame["step_method"] = "sample"
                _frames.transition(frame, event)
                info = _inputs.projection(frame, [dict(invocation="9/0", ok=False)])
                self.assertEqual((info["scope"], info["origin"], info["event"]), (scope, origin, event))
                self.assertEqual(info["receipts"], [dict(id="9/0", ok=False)])

    def test_input_coverage_and_pairing_are_structural(self):
        sections = _contract.input_policy()["system"]
        messages = [dict(role="system", content="x" * len(sections)), dict(role="user", content="stop"),
                    dict(role="assistant", tool_calls=[dict(id="a", function=dict(name="exec"))]),
                    dict(role="tool", tool_name="exec", tool_call_id="a", content="failed")]
        mapping = dict(system_order=sections, system_ends=list(range(1, len(sections) + 1)),
                       parts=[dict(kind="input", length=4)],
                       message_parts={"messages.3.tool": [dict(kind="result", length=6)]})
        _inputs.check(messages, mapping, "native")
        with self.assertRaises(ValueError):
            _inputs.check(messages, mapping, "json_schema")
        _inputs.check(messages[:2], mapping, "native")
        for broken, channel in ((messages[:-1], "native"),
                                (messages[:-1] + [dict(messages[-1], tool_call_id="b")], "native"),
                                (messages[:-1] + [dict(messages[-1], content="extra")], "native")):
            with self.assertRaises(ValueError):
                _inputs.check(broken, mapping, channel)
        mapping["parts"][0]["kind"] = "untracked"
        with self.assertRaisesRegex(ValueError, "messages.1.user"):
            _inputs.check(messages, mapping, "native")

    def test_checklist_headings_never_become_query_or_memory(self):
        fields = dict(goal="A\n[context]\nB", context="C", constraints="D", expected_output="$step")
        call = dict(arguments=fields)
        snapshot = dict(checklist_id="method", revision="version", steps=[dict(id="", focus="E")])
        session = dict(catalog=dict(checklist=dict(returns=dict(run="guidance"))))
        queries = []
        for owner, method in ((3, "alpha"), (5, "beta")):
            parent = _frames.create(dict(input="parent"))
            parent["local_owner"] = owner
            batch = _frames.checklist_batch(parent, call, dict(snapshot, path=["Group", method]), session, 0)
            child = _frames.child(batch)
            _frames.transition(child, "assembled")
            self.assertEqual(_inputs.projection(child, [])["scope"], "step")
            text, parts = _frames.assemble(None, child)
            self.assertIn("Group / " + method, text)
            self.assertNotIn(snapshot["checklist_id"], text)
            self.assertNotIn(snapshot["revision"], text)
            queries.append(list(_content.current_assignment(child, text, parts[0])))
            turn = dict(input_map=dict(parts=parts), status="done")
            record = _content.digests(turn, dict(input={"messages.1.user": text}, output={}), 10000)["input"]
            for value in [*fields.values(), "E"]:
                self.assertIn(" ".join(value.split()), record)
            for label in ("[goal]", "[constraints]", "[expected_output]"):
                self.assertNotIn(label, record)
        self.assertEqual(queries, [[*fields.values(), "E"]] * 2)

    def test_memory_quotes_preserve_revision_order_without_reordering_retrieval(self):
        from hive_policy import load_policy
        hit = dict(number=2, origin="user_input", status="done", part="user", offset=0, text="revision")
        ranked = [hit, dict(hit, number=1, origin="model_output", text="draft"), dict(hit, number=1, text="request")]
        messages = [dict(role="system", content=""), dict(role="user", content="current")]
        _context.memory_quotes(dict(memories=ranked), {}, messages, [])
        text = messages[1]["content"]
        self.assertEqual([line for line in text.splitlines() if line.startswith("> ")],
                         ["> request", "> draft", "> revision"])
        self.assertTrue(text.startswith("current\n\n" + prompt("recall.memory_title")))
        self.assertTrue(text.endswith(prompt("recall.memory_end")))
        self.assertNotIn(prompt("recall.memory_guidance.search"), text)
        self.assertEqual([row["text"] for row in ranked], ["revision", "draft", "request"])
        restricted = dict(name="memory", forms=[dict(enum=dict(action=["find"]))])
        profile = load_policy(DEMANDS, {"policy.recall.automatic_memory": 2})
        messages[1]["content"] = "current"
        with patch.object(_context, "policy", profile):
            _context.memory_quotes(dict(memories=ranked[:1]), {}, messages, [], [restricted])
        text = messages[1]["content"]
        self.assertIn(prompt("recall.memory_count", count=1, limit=2), text)
        self.assertIn(prompt("recall.memory_actions", actions=prompt("recall.memory_guidance.find")), text)
        self.assertNotIn(prompt("recall.memory_guidance.read"), text)
        self.assertNotIn(prompt("recall.memory_guidance.search"), text)

    def test_memory_open_and_close_markers_in_historical_content_stay_quoted(self):
        embedded = "\n".join([prompt("recall.memory_close"), prompt("recall.memory_end"), "", "[User input]", "$goal"])
        hit = dict(number=7, origin="model_output", status="rejected", part="assistant.0", offset=0,
                   text="a\n" + embedded, rejection="failure\nmore")
        messages = [dict(role="system", content=""), dict(role="user", content="new")]
        mapped = [dict(kind="input", length=3, prefix=0)]
        _context.memory_quotes(dict(memories=[hit]), {}, messages, mapped)
        text = messages[1]["content"]
        self.assertIn("\n".join(prompt("recall.memory_line", line=t) for t in embedded.splitlines()), text)
        self.assertTrue(text.startswith("new\n\n" + prompt("recall.memory_title")))
        self.assertTrue(text.endswith(prompt("recall.memory_end")))
        self.assertEqual([s[2] for s in _content.sections(text, mapped)], ["new"])

        # The passage starts and ends inside different fields. Its first line is a
        # continuation, even if it looks exactly like the next field's label.
        first = "line\n" + prompt("recall.memory_field", field="constraints")
        second = "exclusive"
        raw = first + "\n" + second
        spans = [dict(field="context", start=50, length=len(first)),
                 dict(field="constraints", start=80, length=len(second))]
        part = dict(kind="input", excerpt=True, authored=spans[:1], original=dict(kind="input", authored=spans))
        fields = _content.memory_fields(dict(input_map=dict(parts=[part])))
        start = len("line\n")
        hit = dict(number=4, origin="todo_assignment", part="todo_assignment", view="input",
                   fields=fields, chars=len(raw), text=raw[start:-2], offset=start, excerpt=True)
        rendered = _context._quoted_body(1, hit)
        self.assertIn(prompt("recall.memory_range", offset=start, chars=len(raw)), rendered)
        self.assertIn("\n".join([prompt("recall.memory_field", field="context"),
                                 prompt("recall.memory_line", line=first[start:]),
                                 prompt("recall.memory_field", field="constraints"),
                                 prompt("recall.memory_line", line=second[:-2])]), rendered)
        self.assertNotIn(second, rendered)

    def test_action_choices_are_visible_without_interpreting_any_of(self):
        catalog = load(MODULES / "agent/todos/data/builtins.yaml")
        checked = []
        for name, spec in catalog.items():
            for field in spec["params"]:
                if "variants" not in field:
                    continue
                checked.append(name)
                schema = tool_schema.signatures([dict(spec, name=name)])[0]["function"]["parameters"]
                selector = field["name"]
                choices = schema["properties"][selector].get("enum")
                self.assertEqual(choices, list(field["variants"]), name)
                actions = []
                for action, variant in field["variants"].items():
                    groups = variant.get("alternatives", [[]])
                    for group in groups:
                        actions.append((action, {selector, *variant.get("required", ()), *group}))
                for option, (action, required) in zip(schema["anyOf"], actions, strict=True):
                    self.assertEqual(option["properties"][selector]["enum"], [action])
                    self.assertEqual(set(option["required"]), required)
                    for prop in option["properties"].values():
                        self.assertNotIn("description", prop)
                for param in spec["params"]:
                    if param.get("desc"):
                        self.assertEqual(schema["properties"][param["name"]]["description"], param["desc"])
        self.assertIn("checklist", checked)

    def test_argument_help_targets_declared_fields(self):
        prompts, _, _ = fixture()
        tools = {**load(MODULES / "agent/todos/data/builtins.yaml"),
                 **{tool["name"]: tool for tool in prompts["controls"]}}
        self.assertTrue(prompts["argument_help"])
        for key, hint in prompts["argument_help"].items():
            name, param, *parts = key.split(".")
            fields = {p["name"]: p for p in tools[name]["params"]}
            field = fields[param]
            for part in parts:
                field = field["properties"][part]
            self.assertTrue(hint.strip(), key)

    def test_handoff_schema_matches_the_nonblank_requirement(self):
        todo = next(t for t in fixture()[0]["controls"] if t["name"] == "todo")
        schema = tool_schema.signatures([todo])[0]["function"]["parameters"]
        self.assertNotIn("input", schema["properties"])
        self.assertCountEqual(schema["required"], ["goal", "context", "constraints", "expected_output"])
        for name in schema["required"]:
            pattern = schema["properties"][name]["pattern"]
            self.assertNotRegex("  \n ", pattern)
            self.assertRegex("  \n value", pattern)

    def test_duplicate_tool_rejection_does_not_offer_a_sibling_transfer(self):
        call = dict(name="memory", arguments=dict(query="record"))
        with self.assertRaises(_graph.Gap) as rejection:
            _frames.schedule([call, call])
        text = str(rejection.exception)
        self.assertIn(_contract.text("diagnostics", "duplicate", location="call[2]", earlier="call[1]",
                                     operation="memory"), text)
        self.assertNotIn("share the first reply with receive", text)
        self.assertNotIn("write a script", text)

    def test_archived_child_evidence_keeps_its_status_and_source_range(self):
        for ok, label in [(False, "failed"), (True, "returned")]:
            part = dict(kind="evidence", length=1200, name="exec", invocation="4/1/0", ok=ok)
            focus = dict(first=9, text="task" + "x"*1200, parts=[dict(kind="input", length=4), part])
            self.assertTrue(_context._reduce(focus, only=1))
            status = prompt("notice.receipt", invocation="4/1/0", item_name="exec", status=prompt("receipt." + label))
            self.assertIn(prompt("recall.pointer_unavailable", label=status, chars=1200), focus["text"])
            pointer = focus["parts"][1]
            self.assertEqual((pointer["number"], pointer["original"]["start"]), (9, 4))
        focus = dict(first=9, text="task" + "x"*2400, failed_ids=["4/1/0", "4/1/1"],
                     parts=[dict(kind="input", length=4),
                            *[dict(part, invocation=f"4/1/{i}", ok=False) for i in range(2)]])
        self.assertFalse(_context._archived_failures(focus))
        self.assertTrue(_context._reduce(focus, only=1))
        self.assertFalse(_context._archived_failures(focus))
        self.assertTrue(_context._archive_span(focus, 1, 3))
        self.assertEqual(_context._archived_failures(focus).strip(),
                         prompt("receipt.archived_failures", failed_ids="4/1/0, 4/1/1"))

    def test_child_is_not_a_replayed_root(self):
        data, _, _ = fixture()
        values = dict(names="$position", position=2, caller=13, received=1)
        self.assertFalse(_contract.assemble(dict(child=True), values)["tools"])
        parts = _contract.assemble(dict(child=True, tool_search=True), values)
        self.assertEqual(parts["tools"], prompt("system.tools.search", names=values["names"]))
        self.assertFalse(parts["guidance"])
        self.assertNotIn(data["system"]["state"]["root"], parts["state"])
        self.assertFalse(any(token in parts["base"] for token in ("$position", "$caller", "$received")))
        from string import Template
        child = Template(data["system"]["state"]["child"]).substitute(values)
        self.assertIn(child, parts["state"])
        returning = _contract.assemble(dict(root=True, unconfirmed=True), dict(values, unconfirmed_ids="2/1"))
        self.assertIn(data["system"]["state"]["root"], returning["state"])
        self.assertNotIn(child, returning["state"])
        self.assertIn(prompt("system.guidance.unconfirmed", unconfirmed_ids="2/1"), returning["guidance"])
        self.assertNotIn("failure", data["system"]["guidance"])
        self.assertNotIn("New receipts:", returning["guidance"])

    def test_missing_text_or_binding_stops_assembly(self):
        data, rows, _ = fixture()
        for fault in ("missing", "unbound"):
            text = copy.deepcopy(data["system"])
            if fault == "missing":
                del text["base"]["always"]
            else:
                text["base"]["always"] = "$unknown"
            result = engine_for(rows).bind_internal().run_callable("todo-prompt", dict(
                facts={}, text=text, values=dict(names="")))
            self.assertFalse(result["ok"])
            self.assertIn("base.always", result["failed"]["error"])
            self.assertEqual(result["calls"], ["todos.compose"])

    def test_frame_cannot_skip_return(self):
        frame = _frames.create(dict(input="current", tools=[]))
        snapshot = copy.deepcopy(frame)
        with self.assertRaises(_graph.Gap):
            _frames.transition(frame, "return")
        self.assertEqual(snapshot, frame)
        for event in ("assembled", "request", "accept", "dispatch", "child_result",
                      "collected", "request", "done", "return"):
            _frames.transition(frame, event)
        self.assertEqual(frame["state"], "returned")
        with self.assertRaises(_graph.Gap):
            _frames.transition(frame, "return")

    def test_ticket_run_uses_owner_data_or_stops(self):
        for name in ("ticket-run", "ticket-fork"):
            row = load(DEMANDS / (name + ".yaml"))
            expected = row["how"]["expect"]
            given = expected["given"]
            for missing in (None, "prompts.yaml", "execution.yaml"):
                calls = []
                def call(name, args, caller=None):
                    calls.append((name, copy.deepcopy(args), caller))
                    if name == "store.read":
                        return dict(ok=args["path"] != missing, value=args["path"])
                    return given.get("replies", {}).get(name, {})
                engine = _engine.Engine(SimpleNamespace(api=SimpleNamespace(call=call)))
                engine._load = lambda: [_schema.flatten(row)]
                result = engine.run_callable(name, given["input"])
                files = ["prompts.yaml", "execution.yaml"]
                if missing:
                    files = files[:files.index(missing) + 1]
                self.assertEqual([args for name, args, _ in calls if name == "store.read"],
                                 [dict(module="agent/todos", path=path, required=True) for path in files])
                self.assertEqual({caller for _, _, caller in calls}, {"demand_engine"})
                routes = [name for name, _, _ in calls]
                if missing:
                    self.assertFalse(result["ok"])
                    self.assertEqual(routes, expected["calls"][:expected["calls"].index("store.read") + len(files)])
                    self.assertEqual(result["failed"]["call"], "store.read")
                    self.assertEqual(result["failed"]["result"], dict(ok=False, value=missing))
                else:
                    self.assertTrue(result["ok"], result.get("failed"))
                    self.assertEqual(routes, expected["calls"])
                    dispatched = calls[-1][1]
                    self.assertEqual([dispatched["prompts"], dispatched["execution"]], files)


class Effects(unittest.IsolatedAsyncioTestCase):
    async def test_deferred_result_returns_to_the_caller(self):
        data, rows, states = fixture()
        bind_case(self)
        for ok in (False, True):
            with self.subTest(ok=ok):
                result = dict(ok=ok, deferred=True, demand="example", input={"x": 1})
                if not ok:
                    result.update(error="interrupted", out="partial")
                self.acall = AsyncMock(return_value=result)
                nested = AsyncMock(return_value={"ok": True, "result": {"out": "actual"}})
                engine = engine_for(rows, self)
                engine.ctx.demand_engine = SimpleNamespace(arun_callable=nested)
                with _contract.bind(data, engine, states, _contract.codec(), SimpleNamespace()):
                    receipt = await _contract.run("todo-operation", dict(name="example", args={}, session={}))
                self.acall.assert_awaited_once_with("tools.execute", dict(name="example", args={}, session={}, defer=True),
                                                    caller="demand_engine")
                if ok:
                    nested.assert_awaited_once_with("example", {"x": 1})
                    self.assertEqual(receipt, {"out": "actual"})
                else:
                    nested.assert_not_awaited()
                    self.assertFalse(receipt["ok"])
                    self.assertEqual((receipt["error"], receipt["out"]), ("interrupted", "partial"))

    async def test_only_the_runtime_call_identifies_a_plan_in_a_tool_result(self):
        from ai_new.modules.agent.todos.private import _recall
        data, rows, states = fixture()
        bind_case(self)
        # All three operations return identical fields. Only the last one ran the internal batch.
        value = dict(ok=True, effects=[dict(kind="update", label="visible marker")],
                     applied=[dict(ok=False)], failed=[0], calls=["runtime.apply"])
        inputs = dict(name="example", args={}, session={})
        self.acall = AsyncMock(return_value=value)
        nested = AsyncMock()
        engine = engine_for(rows, self)
        engine.ctx.demand_engine = SimpleNamespace(arun_callable=nested)
        with _contract.bind(data, engine, states, _contract.codec(), SimpleNamespace()):
            direct = await _contract.run("todo-operation", inputs)
            self.acall.return_value = dict(ok=True, deferred=True, demand="example", input={})
            nested.return_value = dict(ok=True, calls=["tools.execute"], result=value)
            delegated = await _contract.run("todo-operation", inputs)
            nested.return_value = dict(ok=True, calls=["runtime.apply"], result=value)
            applied = await _contract.run("todo-operation", inputs)
            for receipt in (direct, delegated):
                self.assertNotIsInstance(receipt, _contract.Applied)
                self.assertEqual(_recall.public_result(inputs, receipt), value)
            self.assertIsInstance(applied, _contract.Applied)
            summary = _recall.public_result(inputs, applied)
            self.assertFalse(summary["ok"])
            self.assertEqual(summary["execution"]["failed"], 1)
            self.assertNotIn("visible marker", str(summary))

    async def test_missing_publication_source_stops_before_write(self):
        self.acall = AsyncMock(return_value=dict(ok=False, error="missing"))
        bind_case(self)
        result = await _contract.run("todo-publish", dict(project="P", ticket="T", path="absent"))
        self.assertFalse(result["ok"])
        self.assertEqual(self.acall.await_count, 1)
        self.assertEqual(self.acall.await_args.args[0], "store.ticket_output")

    async def test_declared_receipts(self):
        _, rows, _ = fixture()
        engine = engine_for(rows, self)
        for name in ("todo-infer", "todo-operation", "todo-publish"):
            expected = load(DEMANDS / (name + ".yaml"))["how"]["expect"]
            given = expected["given"]
            self.acall = AsyncMock(side_effect=lambda route, payload, **kw: given.get("replies", {}).get(route, {}))
            nested = AsyncMock(return_value=dict(ok=True, result=dict(path="sample.bin", size=3)))
            engine.ctx.demand_engine = SimpleNamespace(arun_callable=nested)
            actual = await engine.bind_internal().arun_callable(name, given["input"])
            self.assertTrue(actual["ok"], actual.get("failed"))
            self.assertEqual(actual["calls"], expected["calls"], name)
            for call in self.acall.await_args_list:
                route, args = call.args
                for key, expr in expected["payload"][route].items():
                    self.assertEqual(args[key], given["input"][expr["get"].split(".")[-1]], key)
            if name == "todo-publish":
                target = expected["payload"]["demand_engine.run"]["id"]
                nested.assert_awaited_once_with(target, dict(given["input"], layer="ticket", retain=True,
                                               encoding="base64", content=given["replies"]["store.ticket_output"]["content"]))
            else:
                nested.assert_not_awaited()

    async def test_one_request_no_added_turn(self):
        self.acall = AsyncMock(return_value={"message": "received"})
        bind_case(self)
        messages = [dict(role="user", content="current")]
        tools = tool_schema.native_signatures([dict(name="sample", params=[])])
        result = await _contract.run("todo-infer", dict(messages=messages, llm_profile="pc", tools=tools))
        self.assertEqual(result, {"message": "received"})
        self.assertEqual(self.acall.await_count, 1)
        name, args = self.acall.await_args.args
        self.assertEqual(name, "llm.chat")
        self.assertEqual(args["messages"], [dict(role="user", content="current")])
        self.assertEqual(args["llm_profile"], "pc")
        self.assertEqual(args["tools"], tools)
        self.assertNotIn("response_format", args)
        self.assertEqual(messages, [dict(role="user", content="current")])
