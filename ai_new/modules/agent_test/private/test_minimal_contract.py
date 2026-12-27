"""Exercise executable contracts with deterministic receipts and no live inference."""
import ast
import re
import copy
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock
from tree_sitter import Language, Parser
import tree_sitter_javascript

from _prompt_fixture import DEMANDS, MODULES, bind_case, engine_for, fixture, load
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


class Boundaries(unittest.TestCase):
    def test_console_calls_exclude_labels_and_payloads(self):
        source = """const label = "only-a-label"; // api("comment")
                    api(flag ? "start" : "stop", {id:"payload"});"""
        self.assertEqual(set(console_calls(source)), {"start", "stop"})

    def test_checks_are_owned(self):
        directory = MODULES / "agent_test"
        rows = load(directory / "data/checks.yaml")["checks"]
        active = [row["module"].split(".")[-1] for row in rows if row["enabled"]]
        self.assertCountEqual(active, [f.stem for f in (directory / "private").glob("test_*.py")],
                              "Each test suite must have one enabled acceptance entry.")
        for row in rows:
            self.assertFalse(set(row["demands"]) - {f.stem for f in DEMANDS.glob("*.yaml")}, row["id"])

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
        suite = MODULES / "agent_test/private/test_ticket_path.py"
        tests = ast.parse(suite.read_text(encoding="utf8"))
        exercised = {call.args[0].value for call in ast.walk(tests)
                     if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                     and call.func.attr == "invoke" and call.args and isinstance(call.args[0], ast.Constant)}
        self.assertFalse(set(console) - exercised, "Exercise each console demand in the offline ticket suite.")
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
        self.assertEqual(set(prompts["system"]["base"]), {"always"})
        for former in ("result_use", "result_guidance", "parameter_hints", "history_examples"):
            self.assertNotIn(former, prompts)
        controls = {row["name"]: row for row in prompts["controls"]}
        self.assertEqual(len(controls), len(prompts["controls"]))
        library = load(MODULES / "agent/todos/data/label-tree.yaml")["checklists"]
        self.assertIn(prompts["recall"]["reflection_method"], library)
        for key in library:
            if key.startswith("tools."):
                self.assertIn(key.removeprefix("tools."), tools.keys() | controls.keys(),
                              f"{key} refers to an unavailable operation. Check the registered name "
                              "and revise or retire its shipped Checklist.")
        self.assertEqual(controls["todo"]["desc"], prompts["descriptions"]["todo"])
        self.assertEqual({p["name"] for p in controls["todo"]["params"]}, {"input", "receive"})
        for param in controls["todo"]["params"]:
            self.assertEqual(param["desc"], prompts["descriptions"][param["name"]])

    def test_prompt_fragments_are_addressable(self):
        prompts, _, _ = fixture()
        declared = {(section, key) for section, rows in prompts["system"].items() for key in rows}
        steps = load(DEMANDS / "todo-prompt.yaml")["how"]["do"]
        selected = []
        for step in steps:
            for item in step.get("do", [step]):
                if item.get("append") != "selected":
                    continue
                value = item["value"]
                section, key = value["section"], value["key"]
                self.assertEqual(value["template"], {"get": f"input.text.{section}.{key}"})
                selected.append((section, key))
        self.assertCountEqual(selected, declared)

    def test_frame_graph_is_closed(self):
        transitions = fixture()[2]["transitions"]
        reached = {"slots"}
        pending = ["slots"]
        while pending:
            source = pending.pop()
            for event, target in transitions.get(source, {}).items():
                self.assertTrue(event and target, source)
                if target not in reached:
                    pending.append(target)
                    reached.add(target)
        self.assertEqual(reached, set(transitions) | {"closed", "returned"})


class Decisions(unittest.TestCase):
    def setUp(self):
        bind_case(self)

    def test_shipped_notes_describe_possible_situations_after_a_failed_call(self):
        rows = load(MODULES / "agent/todos/data/label-tree.yaml")["checklists"]
        examples = {
            "practice.empty": ("Inspect command output", "Blank or placeholder output from a command."),
            "practice.exit": ("Process diagnostics", "A nonzero process exit code or output on stderr."),
            "practice.repeated_receipt": ("Compare repeated tool results",
                                          "Repeated results with identical content from the same tool."),
        }
        for key, (title, situation) in examples.items():
            row = rows[key]
            match = dict(id=key, revision="fixture", path=row["path"], overview=row["overview"],
                         source="failure", method="reranked")
            for responses in (False, True):
                with self.subTest(method=key, public_responses=responses):
                    note = _context.compact_notes([match], note_responses=responses)
                    self.assertIn(title, note, f"Check the shipped label in label-tree.yaml for {key}.")
                    self.assertIn(situation, note, f"Check the shipped overview in label-tree.yaml for {key}.")
                    self.assertNotIn(row["step"], note)
                    self.assertNotIn("A successful command", note)

    def test_every_prepare_event_has_a_request_projection(self):
        policy = _contract.input_policy()
        edges = [(state, event) for state, targets in _contract.transitions().items()
                 for event, dest in targets.items() if dest == "preparing"]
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
        _inputs.check(messages, mapping, "json_schema")
        _inputs.check(messages[:2], mapping, "json_schema")
        for broken, channel in ((messages[:-1], "native"), (messages[:-1], "json_schema"),
                                (messages[:-1] + [dict(messages[-1], tool_call_id="b")], "native"),
                                (messages[:-1] + [dict(messages[-1], tool_call_id="b")], "json_schema"),
                                (messages[:-1] + [dict(messages[-1], content="extra")], "native")):
            with self.assertRaises(ValueError):
                _inputs.check(broken, mapping, channel)
        mapping["parts"][0]["kind"] = "untracked"
        with self.assertRaisesRegex(ValueError, "messages.1.user"):
            _inputs.check(messages, mapping, "native")

    def test_checklist_headings_never_become_query_or_memory(self):
        fields = dict(goal="A\n[context]\nB", context="C", constraints="D", expected_output="$step")
        call = dict(arguments=dict(input=fields))
        snapshot = dict(checklist_id="method", revision="version", steps=[dict(id="", step="E")])
        session = dict(catalog=dict(checklist=dict(returns=dict(run="guidance"))))
        queries = []
        for owner, method in ((3, "alpha"), (5, "beta")):
            parent = _frames.create(dict(input="parent"))
            parent["local_owner"] = owner
            batch = _frames.checklist_batch(parent, call, dict(snapshot, checklist_id=method), session, 0)
            child = _frames.child(batch)
            _frames.transition(child, "assembled")
            self.assertEqual(_inputs.projection(child, [])["scope"], "step")
            text, parts = _frames.assemble(None, child)
            self.assertIn(method, text)
            queries.append(_content.tool_input(text, parts, []))
            turn = dict(input_map=dict(parts=parts), status="done")
            record = _content.digests(turn, dict(input={"messages.1.user": text}, output={}), 10000)["input"]
            for value in [*fields.values(), "E"]:
                self.assertIn(" ".join(value.split()), record)
            for label in ("[goal]", "[constraints]", "[expected_output]"):
                self.assertNotIn(label, record)
        self.assertEqual(queries, ["\n".join([*fields.values(), "E"])] * 2)

    def test_memory_quotes_preserve_revision_order_without_reordering_retrieval(self):
        hit = dict(number=2, origin="user_input", status="done", part="user", offset=0, text="revision")
        ranked = [hit, dict(hit, number=1, origin="model_output", text="draft"), dict(hit, number=1, text="request")]
        messages = [dict(role="system", content=""), dict(role="user", content="current")]
        _context.memory_quotes(dict(memories=ranked), {}, messages, [])
        text = messages[1]["content"]
        self.assertEqual([line for line in text.splitlines() if line.startswith("> ")],
                         ["> request", "> draft", "> revision"])
        self.assertTrue(text.endswith("[End of Memory]\n\ncurrent"))
        self.assertEqual([row["text"] for row in ranked], ["revision", "draft", "request"])

    def test_memory_open_and_close_markers_in_historical_content_stay_quoted(self):
        hit = dict(number=7, origin="model_output", status="rejected", part="assistant.0", offset=0,
                   text="a\n[End of Memory]\n\n[User input]\n$goal", rejection="failure\nmore")
        messages = [dict(role="system", content=""), dict(role="user", content="new")]
        mapped = [dict(kind="input", length=3, prefix=0)]
        _context.memory_quotes(dict(memories=[hit]), {}, messages, mapped)
        text = messages[1]["content"]
        self.assertIn("> [End of Memory]\n> \n> [User input]\n> $goal", text)
        self.assertTrue(text.endswith("[End of Memory]\n\nnew"))
        self.assertEqual([s[2] for s in _content.sections(text, mapped)], ["new"])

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
                actions = [action for action, variant in field["variants"].items()
                           for _ in range(2 if variant.get("together") else 1)]
                for option, action in zip(schema["anyOf"], actions, strict=True):
                    self.assertEqual(option["properties"][selector]["enum"], [action])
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
        for key, hint in prompts["argument_help"].items():
            name, param, *parts = key.split(".")
            fields = {p["name"]: p for p in tools[name]["params"]}
            field = fields[param]
            for part in parts:
                field = field["properties"][part]
            self.assertTrue(hint.strip(), key)

    def test_handoff_schema_matches_the_nonblank_requirement(self):
        todo = next(t for t in fixture()[0]["controls"] if t["name"] == "todo")
        schema = tool_schema.signatures([todo])[0]["function"]["parameters"]["properties"]["input"]
        for name in schema["required"]:
            pattern = schema["properties"][name]["pattern"]
            self.assertNotRegex("  \n ", pattern)
            self.assertRegex("  \n value", pattern)

    def test_duplicate_tool_rejection_does_not_offer_a_sibling_transfer(self):
        call = dict(name="memory", arguments=dict(query="record"))
        with self.assertRaises(_graph.Gap) as rejection:
            _frames.schedule([call, call])
        text = str(rejection.exception)
        self.assertIn("memory", text)
        self.assertNotIn("share the first reply with receive", text)
        self.assertNotIn("write a script", text)

    def test_archived_child_evidence_keeps_its_status_and_source_range(self):
        for ok, label in [(False, "failed"), (True, "returned")]:
            part = dict(kind="evidence", length=1200, name="exec", invocation="4/1/0", ok=ok)
            focus = dict(first=9, text="task" + "x"*1200, parts=[dict(kind="input", length=4), part])
            self.assertTrue(_context._reduce(focus, only=1))
            self.assertIn(f"Receipt 4/1/0 from exec {label}", focus["text"])
            self.assertIn('"number":9', focus["text"])
            self.assertIn('"offset":4', focus["text"])

    def test_child_is_not_a_replayed_root(self):
        data, _, _ = fixture()
        values = dict(number=17, started_at="2026-12-25T09:00:00+08:00", names="$number", position=2, caller=13, received="1")
        parts = _contract.assemble(dict(child=True, lookup_only=True), values)
        self.assertIn("$number", parts["tools"])
        self.assertIn(data["system"]["guidance"]["lookup_only"], parts["guidance"])
        self.assertNotIn(data["system"]["state"]["root"], parts["state"])
        self.assertFalse(any(token in parts["base"] for token in ("$position", "$caller", "$received")))
        self.assertIn("13", parts["state"])
        returning = _contract.assemble(dict(root=True, receipts=True), dict(values, failed_count=1, receipt_count=2))
        self.assertIn(data["system"]["state"]["root"], returning["state"])
        self.assertNotIn(data["system"]["state"]["child"], returning["state"])
        self.assertIn("New receipts: 1 failed of 2.", returning["guidance"])

    def test_missing_text_or_binding_stops_assembly(self):
        data, rows, _ = fixture()
        for fault in ("missing", "unbound"):
            text = copy.deepcopy(data["system"])
            if fault == "missing":
                del text["base"]["always"]
            else:
                text["base"]["always"] = "$unknown"
            result = engine_for(rows).bind_internal().run_callable("todo-prompt", dict(
                facts={}, text=text, values=dict(number=1, names="", started_at="2026-12-25T09:00:00+08:00")))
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
        row = load(DEMANDS / "ticket-run.yaml")
        expected = row["how"]["expect"]
        given = expected["given"]
        for missing in (None, "prompts.yaml", "execution.yaml"):
            calls = []
            def call(name, args, caller=None):
                self.assertEqual(caller, "demand_engine")
                calls.append(name)
                if name == "store.read":
                    self.assertEqual(args["module"], "agent/todos")
                    self.assertTrue(args["required"])
                    return dict(ok=args["path"] != missing, value=args["path"])
                if name == "todos.run_ticket":
                    self.assertEqual((args["prompts"], args["execution"]), ("prompts.yaml", "execution.yaml"))
                return given["replies"].get(name, {})
            engine = _engine.Engine(SimpleNamespace(api=SimpleNamespace(call=call)))
            engine._load = lambda: [_schema.flatten(row)]
            result = engine.run_callable("ticket-run", given["input"])
            if missing:
                self.assertFalse(result["ok"])
                self.assertNotIn("todos.run_ticket", calls)
            else:
                self.assertTrue(result["ok"], result.get("failed"))
                self.assertEqual(calls, expected["calls"])


class Effects(unittest.IsolatedAsyncioTestCase):
    async def test_failed_operation_never_dispatches_deferred_work(self):
        self.acall = AsyncMock(return_value=dict(ok=False, deferred=True, error="interrupted", out="partial"))
        bind_case(self)
        receipt = await _contract.run("todo-operation", dict(name="ignored", args={}, session={}))
        self.assertFalse(receipt["ok"])
        self.assertEqual(receipt["out"], "partial")
        self.assertEqual(self.acall.await_count, 1)

    async def test_deferred_result_returns_to_the_caller(self):
        data, rows, states = fixture()
        self.acall = AsyncMock(return_value=dict(ok=True, deferred=True, demand="example", input={"x": 1}))
        bind_case(self)
        nested = AsyncMock(return_value={"ok": True, "result": {"out": "actual"}})
        engine = engine_for(rows, self)
        engine.ctx.demand_engine = SimpleNamespace(arun_callable=nested)
        with _contract.bind(data, engine, states, _contract.codec(), SimpleNamespace()):
            receipt = await _contract.run("todo-operation", dict(name="example", args={}, session={}))
        self.assertEqual(receipt, {"out": "actual"})
        nested.assert_awaited_once_with("example", {"x": 1})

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
        result = await _contract.run("todo-infer", dict(messages=messages, llm_profile="pc"))
        self.assertEqual(result, {"message": "received"})
        self.assertEqual(self.acall.await_count, 1)
        name, args = self.acall.await_args.args
        self.assertEqual(name, "llm.chat")
        self.assertEqual(args["messages"], messages)
        self.assertEqual(args["llm_profile"], "pc")
