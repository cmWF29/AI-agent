"""Check the shape and references of every enabled demand. Behavioral checks run separately."""
from collections import Counter
import yaml
import functools
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

import _fixtures  # noqa: E402
# 需求语言合法语句集合的唯一来源：测试白名单从引擎常量派生，不另写一份。
from ai_new.modules.agent_common.demand_engine.private import _lang as _demand_lang  # noqa: E402

DEMANDS = _fixtures.module_data("agent_common", "demand_engine") / "demands"
CHECKS = _fixtures.module_data("agent_test", "agent_test") / "checks.yaml"


def demand_files():
    return sorted(DEMANDS.glob("*.yaml"))


def _schema():
    """Read what and how using the same flattener as the interpreter."""
    path = ROOT / "ai_new/modules/agent_common/demand_engine/private/_schema.py"
    spec = importlib.util.spec_from_file_location("_demand_schema_for_tests", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_SCHEMA = _schema()


@functools.lru_cache(maxsize=1)
def load_all():
    out = []
    for p in demand_files():
        rec = _SCHEMA.flatten(yaml.safe_load(p.read_text(encoding="utf-8")))
        # enabled:false 的退役需求不参与活动契约（无 expect/view/do 也合法）。
        if rec.get("enabled", True) is not False:
            out.append(rec)
    return out


def _collect_ops(node, acc):
    """递归收集语句树里出现的全部运算符（含嵌套 with 表达式）。"""
    if isinstance(node, dict):
        if "op" in node:
            acc.append(node["op"])
        for value in node.values():
            _collect_ops(value, acc)
    elif isinstance(node, list):
        for value in node:
            _collect_ops(value, acc)


def claimed():
    """Keep suite tags distinct from the explicit case links checked by discovery."""
    record = yaml.safe_load(CHECKS.read_text(encoding="utf-8"))
    suites, references = set(), set()
    for check in record["checks"]:
        if not check.get("enabled"):
            continue
        tags = check.get("demands") or []
        references.update(tags)
        if check["kind"] != "static":
            suites.update(tags)
        for case in check.get("cases") or []:
            references.update(case.get("demands") or [])
    return suites, references


class DemandContractTest(unittest.TestCase):
    def test_every_demand_declares_expect(self):
        for rec in load_all():
            name = rec["id"]
            expected = rec["expect"]
            self.assertIsInstance(expected["given"]["input"], dict, name)
            self.assertIsInstance(expected["calls"], list, name)
            self.assertTrue(rec["description"].strip() and expected["promise"].strip(), name)
            self.assertNotIn("on", rec, f"{name} must be reachable through a named entry")
            self.assertEqual(bool(rec["do"]), rec["callable"], name)
            if rec["callable"]:
                self.assertIn("platform-contract", rec["inherit"], name)
            routes = _demand_lang.routes_of(rec["do"])
            self.assertEqual([r for r in routes if r in expected["calls"]], expected["calls"], name)
            for step in rec["do"]:
                if "call" in step:
                    self.assertIn(step["call"], expected["calls"], name)

    def test_demand_trees_are_sequential_only(self):
        keys = {"call": {"call", "with", "as"}, "when": {"when", "do"}, "append": {"append", "value"}}

        def walk(steps, location):
            self.assertIsInstance(steps, list, location)
            for i, step in enumerate(steps):
                path = f"{location}[{i}]"
                self.assertIsInstance(step, dict, path)
                kinds = set(step) & _demand_lang.LEGAL_STATEMENTS
                self.assertEqual(len(kinds), 1, f"{path} needs exactly one action")
                kind = kinds.pop()
                self.assertFalse(set(step) - keys[kind], f"{path} has unsupported fields in {step}")
                if kind == "when":
                    walk(step["do"], path + ".do")

        for record in load_all():
            walk(record["do"], record["id"] + ".how.do")

    def test_engine_understands_only_explicit_control_flow(self):
        """引擎合法语句集合以 _lang 常量为唯一来源；until/wait/retry 仍不收。"""
        self.assertEqual(
            set(_demand_lang.LEGAL_STATEMENTS),
            {"call", "when", "append"},
        )
        self.assertEqual(
            set(_demand_lang.FORBIDDEN_STATEMENTS),
            {"until", "wait", "retry", "parallel", "compensate", "branch"},
        )
        scope = {}
        call = {"call": "service.read"}
        block = [{"when": True, "do": [{"append": "items", "value": "item"}, call]},
                 {"when": False, "do": [{"call": "service.write"}]}]
        self.assertEqual(list(_demand_lang._calls(block, scope)), [call])
        self.assertEqual(scope, {"items": ["item"]})
        for kind in _demand_lang.FORBIDDEN_STATEMENTS:
            with self.subTest(kind=kind):
                step = {kind: True}
                self.assertIsNone(_demand_lang.statement_kind(step))
                with self.assertRaisesRegex(ValueError, kind):
                    list(_demand_lang._calls([step], {}))

    def test_demand_expressions_use_only_data_assembly(self):
        """表达式只允许取值/字面量：比较、逻辑、集合、度量、拼装都是业务装配，下沉模块纯函数。"""
        allowed = set()
        problems = []
        for rec in load_all():
            ops = []
            _collect_ops(rec.get("do"), ops)
            stray = sorted(set(ops) - allowed)
            if stray:
                problems.append("%s 出现应下沉的运算符 %s" % (rec.get("id"), stray))
        self.assertEqual(problems, [], "需求树仍有业务判断运算符: %s" % problems)

    def test_steps_feed_required_contract_inputs(self):
        from ai_new.modules.agent_common.api.private._structures import Structures
        routes = {}
        for path in ROOT.glob("ai_new/modules/**/data/api.yaml"):
            doc = yaml.safe_load(path.read_text(encoding="utf-8"))
            routes.update(doc["routes"])
        definitions = ROOT / "ai_new/modules/agent_common/api/data/structures.yaml"
        structs = Structures(yaml.safe_load(definitions.read_text(encoding="utf-8")), routes)
        problems = []

        def walk(node):
            if isinstance(node, list):
                for item in node:
                    walk(item)
            elif isinstance(node, dict):
                target = node.get("call")
                if isinstance(target, str):
                    fields = routes[target]["in"]
                    given = set(node.get("with") or {})
                    required = {k for k, v in fields.items() if not v.endswith("?")}
                    for key in (required - given) | (given - fields.keys()):
                        problems.append(f"{did}: check {target}.in.{key}")
                    if "as" in node:
                        aliases[node["as"]] = target
                source = node.get("get")
                if isinstance(source, str):
                    first, _, rest = source.partition(".")
                    key = rest.partition(".")[0]
                    if first in aliases and key:
                        name = aliases[first]
                        if key not in structs.names(structs.outputs[name]):
                            problems.append(f"{did}: check {name}.out.{key}")
                for item in node.values():
                    walk(item)

        def input_keys(node):
            if isinstance(node, dict):
                path = node.get("get")
                if isinstance(path, str) and path.startswith("input."):
                    return {path.split(".")[1]}
                return set().union(*(input_keys(child) for child in node.values()))
            if isinstance(node, list):
                return set().union(*(input_keys(child) for child in node))
            return set()

        for rec in load_all():
            did, aliases = rec["id"], {}
            fields = rec.get("input")
            if rec.get("callable"):
                self.assertIsInstance(fields, dict, did)
                for key, kind in fields.items():
                    structs._verify(f"{did}.input.{key}", kind)
                self.assertEqual(set(fields), input_keys(rec["do"]), did)
            walk(rec.get("do"))
        self.assertFalse(problems, problems)

    def test_suite_tags_cover_callable_demands_and_references_resolve(self):
        active = load_all()
        ids = [rec["id"] for rec in active]
        self.assertEqual(len(set(ids)), len(ids), "A duplicate id shadows another demand")
        required = {rec["id"] for rec in active if rec.get("callable")}
        suites, references = claimed()
        self.assertFalse(required - suites, f"Missing non-static suite tags for {required - suites}")
        ghosts = references - set(ids)
        self.assertFalse(ghosts, f"Checks name unknown demands: {sorted(ghosts)}")

    def test_tags_are_registered(self):
        registry = ROOT / "ai_new/modules/agent_common/demand_engine/data/tags.yaml"
        counts = Counter(t["id"] for t in yaml.safe_load(registry.read_bytes())["tags"])
        duplicates = [name for name, count in counts.items() if count > 1]
        self.assertEqual(duplicates, [], "Duplicate IDs in tags.yaml")
        for record in load_all():
            with self.subTest(demand=record["id"]):
                tags = record.get("tags")
                self.assertIsInstance(tags, list)
                self.assertTrue(tags, "At least one tag is required")
                self.assertEqual(set(tags) - counts.keys(), set(), "Unknown tag IDs")


if __name__ == "__main__":
    unittest.main(verbosity=2)
