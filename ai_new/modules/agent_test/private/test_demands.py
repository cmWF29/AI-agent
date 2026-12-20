"""Check the shape and references of every enabled demand. Behavioral checks run separately."""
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
    """Inventory coverage is structural. Behavioral checks declare specific demands."""
    record = yaml.safe_load(CHECKS.read_text(encoding="utf-8"))
    out = set()
    checks = [row for row in record["checks"] if row.get("enabled") and row["kind"] != "static"]
    for check in checks:
        out.update(check.get("demands") or [])
        for case in check.get("cases") or []:
            out.update(case.get("demands") or [])
    return out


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
        src = (ROOT / "ai_new/modules/agent_common/demand_engine/private/_lang.py").read_text(
            encoding="utf-8")
        # 分发必须经 statement_kind 从常量派生，而不是在解释器里再硬编码一份语句名。
        self.assertIn("statement_kind(stmt)", src)
        self.assertIn('kind == "when"', src)
        self.assertIn('kind == "append"', src)
        for token in ('if "until" in stmt', 'if "wait" in stmt', 'if "retry" in stmt'):
            self.assertNotIn(token, src, "引擎仍保留未授权控制流: %s" % token)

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

    def test_every_ticket_contract_has_a_behavioral_check(self):
        active = load_all()
        ids = [rec["id"] for rec in active]
        self.assertEqual(len(set(ids)), len(ids), "A duplicate id shadows another demand")
        required = {rec["id"] for rec in active if rec.get("callable")}
        self.assertFalse(required - claimed(), f"Missing behavioral checks for {required - claimed()}")

    def test_every_demand_declares_tags(self):
        """标签是管理手段：每条需求至少一个标签，否则清单里它就无处归类。"""
        bare = [rec.get("id") for rec in load_all()
                if not isinstance(rec.get("tags"), list) or not rec.get("tags")]
        self.assertEqual(bare, [], "这些需求没有标签: %s" % bare)

    def test_tags_are_registered(self):
        """标签只能从清单取：清单外的标签名会让管理视图出现孤儿分类。"""
        registry = ROOT / "ai_new/modules/agent_common/demand_engine/data/tags.yaml"
        known = {t.get("id") for t in (yaml.safe_load(registry.read_text(encoding="utf-8"))
                                       or {}).get("tags", [])}
        stray = sorted({t for rec in load_all() for t in (rec.get("tags") or [])} - known)
        self.assertEqual(stray, [], "这些标签没有在 tags.yaml 登记: %s" % stray)
        dup = [t for t in known if list(known).count(t) > 1]
        self.assertEqual(len(known), len(set(known)), "tags.yaml 里标签 id 重复: %s" % dup)

    def test_checks_claim_only_existing_demands(self):
        """反过来：清单不许点名不存在的需求（需求下线后清单必须跟着改）。"""
        ids = {rec.get("id") for rec in load_all()}
        ghosts = sorted(claimed() - ids)
        self.assertEqual(ghosts, [], "验收清单点名了不存在的需求: %s" % ghosts)


if __name__ == "__main__":
    unittest.main(verbosity=2)
