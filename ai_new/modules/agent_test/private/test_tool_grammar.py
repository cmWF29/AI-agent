"""Check the language accepted by the emitted native grammar without running a model."""
from copy import deepcopy
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import fastjsonschema
import yaml
from _prompt_fixture import DEMANDS, MODULES, bind_case, fixture, load
from ai_new.modules.agent.todos.private import _frames, _graph, _schema
from ai_new.modules.agent_common.llm.private import _tool_grammar
from hive_policy import tool_parameters


def _language(grammar):
    """Expand this acyclic GBNF subset independently for positive and negative samples."""
    rules = dict(row.split(" ::= ", 1) for row in grammar.splitlines())
    tokens = re.compile(r'"(?:[^"\\]|\\.)*"|\[(?:[^\]\\]|\\.)*\]|[a-z][a-z0-9-]*|\{\d+(?:,\d*)?\}|[ |()*+?]')

    def expand(name):
        parts = []
        body = rules[name]
        while body:
            match = tokens.match(body)
            if not match:
                raise AssertionError((name, body))
            token = match[0]
            if token.startswith('"'):
                parts.append(re.escape(json.loads(token)))
            elif token in rules:
                parts.append(expand(token))
            elif token != " ":
                parts.append("(?:" if token == "(" else token)
            body = body[match.end():]
        return "(?:" + "".join(parts) + ")"

    return re.compile(expand("root"))


def _call(name, /, **arguments):
    return dict(name=name, arguments=arguments)


def _todo(**options):
    return _call("todo", goal="g", context="c", constraints="x", expected_output="y", **options)


class NativeToolGrammarTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        profile = load(MODULES / "agent_common/config/data/pc-model.yaml")["llm"]["profiles"]["pc"]
        cls.start, cls.end = (profile["tool_delimiters"][key] for key in ("start", "end"))
        prompts = fixture()[0]
        cls.catalog = {tool["name"]: tool for tool in prompts["controls"] + [prompts["publication"]]}
        for module in ("agent/todos", "agent/tickets", "agent_common/tools"):
            for name, spec in load(MODULES / module / "data/builtins.yaml").items():
                cls.catalog[name] = dict(tool_parameters(spec), name=name)

    def setUp(self):
        bind_case(self)

    def grammar(self, *tools):
        menu = _schema.native_signatures(list(tools))
        return _language(_tool_grammar.compile_grammar(menu, self.start, self.end))

    def packet(self, *calls):
        return "\n".join(self.start + "\n" + json.dumps(call, ensure_ascii=False) + "\n" + self.end
                         for call in calls)

    def accepts(self, grammar, *calls):
        return grammar.fullmatch(self.packet(*calls)) is not None

    def test_failed_call_confirmation_is_optional_typed_and_preserves_existing_fields(self):
        key = fixture()[0]["retry_confirmation"]["name"]
        for spec, arguments in [(self.catalog["exec"], dict(argv=["cmd"])),
                                (self.catalog["publish"], dict(path="report.txt"))]:
            name = spec["name"]
            correction = self.grammar(dict(spec, confirm_retry=_frames.retry_field(spec)))
            normal = self.grammar(spec)
            self.assertTrue(self.accepts(correction, _call(name, **arguments)))
            for flag in (True, False):
                call = _call(name, **arguments, **{key: flag})
                self.assertTrue(self.accepts(correction, call))
                self.assertFalse(self.accepts(normal, call))
            for bad in (1, "true", None, {}, []):
                self.assertFalse(self.accepts(correction, _call(name, **arguments, **{key: bad})))
        custom = dict(name="custom", params=[dict(name=key, type="string", required=True)])
        field = _frames.retry_field(custom)
        self.assertNotEqual(field, key)
        grammar = self.grammar(dict(custom, confirm_retry=field))
        self.assertTrue(self.accepts(grammar, _call("custom", **{key: "original", field: True})))
        self.assertFalse(self.accepts(grammar, _call("custom", **{key: True})))

    def test_todo_grammar_excludes_the_retired_reassignment_argument(self):
        grammar = self.grammar(self.catalog["todo"])
        self.assertTrue(self.accepts(grammar, _todo()))
        self.assertTrue(self.accepts(grammar, _todo(), _todo(receive=[1])))
        for invalid in (True, False, "true", 1, {}, []):
            self.assertFalse(self.accepts(grammar, _todo(reassign=invalid)))

    def test_registry_calls_enforce_argument_values_and_batch_boundaries(self):
        grammar = self.grammar(*self.catalog.values())
        work = _call("exec", argv=["x"])
        for valid in (work, _call("exec", argv=["x", 'a"b', "\n"], timeout=1.5e-1),
                      _call("fetch_url", url="HTTPS://example.org/a?b=c"),
                      _call("publish", path="a.txt", lines=[""]), _call("means", query="x", collection="tools"),
                      _call("project_tool", action="show", name="a-Z_1"),
                      _call("memory", action="find", query="A", source="user", offset=0, limit=1),
                      _call("memory", action="read", number=10, view="input", part="user_input", keyword="A"),
                      _call("memory", action="search", query="A", source="assistant", before=2),
                      _call("memory", action="browse"),
                      _call("memory", action="conversation", turns=[1, 2]), _call("done", input="text", deliver=True)):
            self.assertTrue(self.accepts(grammar, valid), valid)
        self.assertTrue(self.accepts(grammar, work, _todo()))
        blank = _todo()
        blank["arguments"]["goal"] = " \t\n"
        for invalid in (*(_call("exec", argv=v) for v in ([], {}, [["x"]], [1], "x")),
                        _call("exec"), _call("todo", goal="g"), blank, _todo(receive=[0]),
                        _call("publish", path="a", text="b", lines=["c"]), _call("publish", path="a", lines=[]),
                        _call("means", query="x", collection="other"), _call("fetch_url", url="missing"),
                        _call("project_tool", action="show", name="a/b"),
                        _call("memory", query="old"), _call("archive", number=1), _call("session_recall"),
                        _call("memory", action="read", index=1), _call("memory", action="find"),
                        _call("memory", action="search", query="A", number=1),
                        _call("memory", action="conversation", turns=[0]), _call("done", input="text", deliver="true"),
                        _call("unlisted"), [work], {}, dict(name="exec", arguments=json.dumps(work["arguments"]))):
            self.assertFalse(self.accepts(grammar, invalid), invalid)
        self.assertFalse(self.accepts(grammar, work, _call("exec", argv=[])))
        self.assertFalse(self.accepts(grammar))
        duplicate = self.packet(work).replace('"argv":', '"argv": ["x"], "argv":')
        self.assertIsNone(grammar.fullmatch(duplicate))

    def test_registry_constraints_reach_both_the_grammar_and_the_native_schema(self):
        from ai_new.modules.agent_common.tools.private import _commands
        runner = self.catalog["exec"]
        skill = dict(name="sample_skill", params=_commands.parameters(runner))
        tools = [runner, skill, self.catalog["memory"], self.catalog["ticket_close"]]
        grammar = self.grammar(*tools)
        signatures = _schema.native_signatures(tools)
        validators = {row["function"]["name"]: fastjsonschema.compile(row["function"]["parameters"], use_default=False)
                      for row in signatures}
        examples = [
            (True, _call("exec", argv=["x"], timeout=0)),
            (True, _call("sample_skill", timeout=0.25)),
            (False, _call("sample_skill", timeout=-1)),
            (False, _call("exec", argv=["x"], max_out_chars=-1)),
            (True, _call("ticket_close", verdict="accepted")),
            (True, _call("ticket_close", verdict="rejected")),
            (False, _call("ticket_close", verdict="complete")),
        ]
        valid = ["2026-01-01T00:00Z", "2026-01-01T00:00:00Z", "2026-12-31T23:59:00.125-05:30",
                 "2026-01-01T08:00+08:00"]
        invalid = ["2026-01-01Z", "2026-01-01T00:00", "2026-13-01T00:00Z", "2026-01-01T24:00Z",
                   "2026-01-01T00:00+08:61", "2026-01-01T00:00Z applicable"]
        for key in ("since", "until"):
            for value in valid + invalid:
                examples.append((value in valid, _call("memory", action="find", query="x", **{key: value})))
        for allowed, call in examples:
            with self.subTest(call=call):
                self.assertEqual(self.accepts(grammar, call), allowed, "Check the emitted native grammar")
                validate = validators[call["name"]]
                if allowed:
                    validate(call["arguments"])
                else:
                    with self.assertRaises(fastjsonschema.JsonSchemaValueException):
                        validate(call["arguments"])

    def test_grammar_tracks_the_fitted_schema_and_rejects_unsupported_constraints(self):
        spec = deepcopy(self.catalog["exec"])
        grammar = self.grammar(spec)
        single = _call("exec", argv=["one"])
        pair = _call("exec", argv=["one", "two"])
        self.assertTrue(self.accepts(grammar, single))
        spec["params"][0]["minItems"] = 2
        narrowed = self.grammar(spec)
        self.assertFalse(self.accepts(narrowed, single))
        self.assertTrue(self.accepts(narrowed, pair))
        self.assertFalse(self.accepts(narrowed, pair, _call("done", input="x")))
        packet = self.packet(pair)
        compact = self.start + json.dumps(pair, separators=(",", ":")) + self.end
        self.assertIsNotNone(narrowed.fullmatch(compact + compact))
        for text in (packet.removeprefix(self.start), packet.removesuffix(self.end), packet + "extra",
                     self.start + json.dumps(pair) + "," + json.dumps(pair) + self.end,
                     self.start + json.dumps([pair]) + self.end):
            self.assertIsNone(narrowed.fullmatch(text))
        menu = _schema.native_signatures([spec])
        menu[0]["function"]["parameters"]["properties"]["argv"]["uniqueItems"] = True
        with self.assertRaisesRegex(ValueError, "uniqueItems"):
            _tool_grammar.compile_grammar(menu, self.start, self.end)
        field = dict(name="items", type="list", items=dict(type="string", maxLength=3),
                     maxItems=1, required=True)
        bounded = dict(name="bounded", params=[field])
        grammar = self.grammar(bounded)
        self.assertTrue(self.accepts(grammar, _call("bounded", items=["abc"])))
        self.assertFalse(self.accepts(grammar, _call("bounded", items=["abcd"])))
        self.assertFalse(self.accepts(grammar, _call("bounded", items=["a", "b"])))
        with self.assertRaisesRegex(ValueError, "maxItem"):
            self.grammar(dict(name="typo", params=[dict(field, maxItem=1)]))
        for branch in (False, True):
            signatures = _schema.native_signatures([self.catalog["memory"]])
            params = signatures[0]["function"]["parameters"]
            del (params["anyOf"][0] if branch else params)["additionalProperties"]
            with self.assertRaisesRegex(ValueError, "memory"):
                _schema.check_parameters(signatures)

    def test_native_batches_only_offer_prior_siblings_after_delegation(self):
        from hive_policy import provider_tools
        menu = _schema.native_signatures([self.catalog["todo"]])
        self.assertIn("handoff:true", _tool_grammar.menu(menu, json.dumps))
        provider = provider_tools(menu, json)[0]["function"]
        self.assertIn("expected_output, handoff=true)", provider["description"])
        self.assertEqual(provider["parameters"], menu[0]["function"]["parameters"])
        grammar = self.grammar(*(self.catalog[k] for k in ("exec", "todo", "done", "ticket_close")))
        work = _call("exec", argv=["x"])
        first, empty, next_call = _todo(), _todo(receive=[]), _todo(receive=[1])
        transfer = _todo(handoff=True)
        close, done = _call("ticket_close", verdict="accepted"), _call("done", input="ok")
        for batch in ([transfer], [work, empty], [first, next_call], [work, first, work, next_call, close],
                      [empty, empty, _todo(receive=[1, 2])], [close], [done], [work, close]):
            self.assertTrue(self.accepts(grammar, *batch), batch)
        for batch in ([next_call], [work, next_call], [work, work, next_call], [done, work], [work, done],
                      [transfer, work], [work, transfer], [first, transfer], [transfer, first], [transfer, close],
                      [_todo(handoff=False)], [_todo(handoff=1)], [_todo(handoff="true")], [_todo(handoff=None)],
                      [_todo(handoff=True, receive=[])], [_todo(receive=[], handoff=True)],
                      [first, done], [done, done], [close, first], [work, close, work], [first, close, next_call]):
            self.assertFalse(self.accepts(grammar, *batch), batch)
        todo = self.grammar(self.catalog["todo"])
        self.assertFalse(self.accepts(todo, next_call))
        self.assertTrue(self.accepts(todo, first, next_call))
        self.assertTrue(self.accepts(self.grammar(self.catalog["done"]), done))
        self.assertTrue(self.accepts(self.grammar(self.catalog["ticket_close"]), close))
        # References past the first delegate remain checked against actual prior positions by the scheduler.
        with self.assertRaises(_graph.Gap):
            _frames.validate([{}, {"receive": [2]}])

    def test_batch_roles_follow_the_same_demand_in_grammar_and_dispatch(self):
        roles = load(DEMANDS / "todo-infer.yaml")["batch"]
        names = [roles[role] for role in ("delegate", "exclusive", "final")]
        self.assertEqual(names, ["todo", "done", "ticket_close"])
        delegate, exclusive, final = _schema.native_signatures([self.catalog[name] for name in names])
        self.assertEqual([item["function"]["name"] for item in (delegate, exclusive, final)], names)
        fields = delegate["function"]["parameters"]
        refs = roles["earlier_siblings"]
        self.assertIn(refs, fields["properties"], "Align the batch sibling field with the fitted delegate schema.")
        self.assertNotIn(refs, fields["required"])
        self.assertEqual(fields["properties"][refs]["type"], "array")
        self.assertEqual(fields["properties"][refs]["items"], {"type": "integer", "minimum": 1})
        roles.update(earlier_siblings="from_slots", handoff="replace", final="commit", exclusive="return_only")
        source = deepcopy(self.catalog["todo"])
        for key, field in (("receive", roles["earlier_siblings"]), ("handoff", roles["handoff"])):
            next(p for p in source["params"] if p["name"] == key)["name"] = field
            for form in source["forms"]:
                for group in ("required", "optional"):
                    if key in form.get(group, ()):
                        form[group][form[group].index(key)] = field
        final = dict(self.catalog["ticket_close"], name=roles["final"])
        exclusive = dict(self.catalog["done"], name=roles["exclusive"])
        with TemporaryDirectory() as root, patch("hive_policy.demand_directory", return_value=Path(root)):
            (Path(root) / "todo-infer.yaml").write_text(yaml.safe_dump(dict(batch=roles)), encoding="utf8")
            grammar = self.grammar(source, final, exclusive)
            self.assertTrue(self.accepts(grammar, _todo(replace=True)))
            self.assertFalse(self.accepts(grammar, _todo(), _todo(replace=True)))
            self.assertFalse(self.accepts(grammar, _todo(from_slots=[1])))
            self.assertTrue(self.accepts(grammar, _todo(), _todo(from_slots=[1])))
            with self.assertRaises(_graph.Gap):
                _frames.validate([{"from_slots": [1]}])
            for call in (_call("commit", verdict="accepted"), _call("return_only", input="x")):
                name = call["name"]
                self.assertFalse(self.accepts(grammar, call, _todo()))
                with self.assertRaises(_graph.Gap):
                    _frames.schedule([dict(name=name, arguments={}), dict(name="todo", arguments={})])

    def test_disclosed_variants_use_only_their_own_parameters_and_enumerations(self):
        tool = _schema.disclose(self.catalog["checklist"], ["list", "open"], hits=[dict(id="a", revision="v")])
        grammar = self.grammar(tool)
        for call in (_call("checklist", action="list"), _call("checklist", action="list", offset=2),
                     _call("checklist", action="open", checklist_id="a")):
            self.assertTrue(self.accepts(grammar, call))
        for call in (_call("checklist", action="run"), _call("checklist", action="list", checklist_id="a"),
                     _call("checklist", action="open", offset=2), _call("checklist", action="list", offset=-1),
                     _call("checklist", action="open", checklist_id=" "),
                     _call("checklist", action="open", checklist_id="unseen")):
            self.assertFalse(self.accepts(grammar, call))
        indexed = _schema.disclose(self.catalog["checklist"], ["open", "run"], bindings=[dict(index=3)])
        grammar = self.grammar(indexed)
        base = dict(action="run", index=3)
        current = dict(base, assignment="current")
        custom = _todo()["arguments"]
        for args in (dict(action="open", index=3), dict(base, **custom)):
            self.assertTrue(self.accepts(grammar, _call("checklist", **args)), args)
        for args in (base, current, dict(base, index=1, **custom), dict(current, action="open"), dict(current, assignment="other"),
                     dict(action="run", checklist_id="unseen", **custom), dict(action="open", checklist_id="unseen"),
                     dict(current, **custom), dict(base, goal="partial"), dict(current, goal="extra")):
            self.assertFalse(self.accepts(grammar, _call("checklist", **args)), args)

    def test_enum_intersection_preserves_types_and_mcp_scalar_arrays(self):
        raw = dict(type="object", properties=dict(
            slot=dict(type="integer", minimum=1, enum=[True, 0, 1, "2", 3]),
            values=dict(type="array", items=dict(type=["string", "number", "boolean", "null"]))),
                   required=["slot", "values"], additionalProperties=False)
        grammar = self.grammar(dict(name="example", module="mcp", input_schema=raw))
        self.assertTrue(self.accepts(grammar, _call("example", slot=1, values=["a", 2, True, None])))
        self.assertTrue(self.accepts(grammar, _call("example", slot=3, values=[])))
        for value in (True, 0, "2", 2):
            self.assertFalse(self.accepts(grammar, _call("example", slot=value, values=[])))
        self.assertFalse(self.accepts(grammar, _call("example", slot=1, values=[{}])))

        raw["properties"] = dict(
            first=dict(type=["integer", "boolean"], enum=[True, 1], const=True),
            second=dict(type=["integer", "boolean"], enum=[False, 0], const=0))
        raw["required"] = ["first", "second"]
        with patch.object(fastjsonschema, "compile", wraps=fastjsonschema.compile) as compile_validator:
            grammar = self.grammar(dict(name="example", module="mcp", input_schema=raw))
            self.assertEqual(compile_validator.call_count, 1)
        self.assertTrue(self.accepts(grammar, _call("example", first=True, second=0)))
        for invalid in (_call("example", first=1, second=0), _call("example", first=True, second=False)):
            self.assertFalse(self.accepts(grammar, invalid))
