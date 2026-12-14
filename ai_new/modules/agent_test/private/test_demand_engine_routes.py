"""Test whole-page retrieval, batching, view fallback and the click state machine.

Drive each route branch with a fake ctx and no HTTP. Verify failure
semantics (bad_*, no_view, data_fail) and dependency boundaries.
"""
import asyncio
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common import demand_engine as de  # noqa: E402


class ApiError(Exception):
    def __init__(self, msg, code="", status=400):
        super().__init__(msg)
        self.code = code
        self.status = status


class StubEngine:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    async def arun_callable(self, name, payload):
        self.calls.append((name, payload))
        val = self.responses.get(name, {})
        if callable(val):
            return val(payload)
        if isinstance(val, Exception):
            raise val
        return val

    def view_index(self):
        return [{"view": {"key": "home", "default": True}},
                {"view": {"key": "projects", "sections": [{"name": "list"}]}}]

    def view_spec(self, key):
        return {"key": key, "data": [{"as": "projects", "demand": "projects-list"},
                                     {"as": "stats", "demand": "stats", "params": {"p": "{projects.0.id}"}}]}

    def retired_views(self):
        return [{"key": "code-doc", "id": "view-code-doc", "title": "源码文档视图",
                 "reason": "D11 退役", "migration": "改走知识库",
                 "alternative": "spec", "alternative_label": "需求契约"}]

    def console(self):
        return {"click_machine": {"transitions": {"a": ["b", "c"], "b": ["a"]}}}

    def screens(self):
        return {"screens": ["manage"]}

    def inventory(self):
        return {"instances": 2}

    def items(self):
        return []

    def manifest(self):
        return {}

    def chrome(self):
        return {}


class StubStorage:
    def __init__(self):
        self.store = {}

    def own(self, _):
        return self

    def list_dir(self, rel=""):
        return []

    def stat_size(self, rel):
        return 0

    def stat_mtime(self, rel):
        return 0.0

    def json_read(self, rel, default=None):
        return self.store.get(rel, default)

    def json_write(self, rel, obj):
        self.store[rel] = obj

    def yaml_read(self, name, default=None):
        return self.store.get(name, default)

    def yaml_write(self, name, obj):
        self.store[name] = obj


class Ctx:
    ApiError = ApiError

    def __init__(self, responses=None):
        self.demand_engine = StubEngine(responses or {})
        self.storage = StubStorage()


def run(coro):
    return asyncio.run(coro)


class RouteRunTest(unittest.TestCase):
    def test_run_accepts_valid_payload_and_defaults_input(self):
        ctx = Ctx({"probe": {"ok": True}})
        out = run(de._route_run(ctx, {"id": "probe"}))
        self.assertEqual(out, {"ok": True})
        self.assertEqual(ctx.demand_engine.calls[0], ("probe", {}))

    def test_run_rejects_blank_id(self):
        for payload in ({}, {"id": ""}, {"id": "  "}, {"id": 1}):
            with self.assertRaises(ApiError) as caught:
                run(de._route_run(ctx := Ctx(), payload))
            self.assertEqual(caught.exception.code, "bad_id")
            self.assertEqual(caught.exception.status, 400)

    def test_run_rejects_non_object_input(self):
        with self.assertRaises(ApiError) as caught:
            run(de._route_run(Ctx(), {"id": "probe", "input": []}))
        self.assertEqual(caught.exception.code, "bad_input")


class RouteBatchTest(unittest.TestCase):
    def test_batch_returns_each_item_and_isolates_failure(self):
        def boom(_):
            raise ApiError("坏了", code="bad_thing")

        ctx = Ctx({"good": {"n": 1}, "bad": boom})
        out = run(de._route_batch(ctx, {"calls": [
            {"id": "good", "input": {"x": 1}}, {"id": "bad"}]}))
        self.assertEqual(out["items"][0], {"ok": True, "result": {"n": 1}})
        self.assertFalse(out["items"][1]["ok"])
        self.assertEqual(out["items"][1]["code"], "bad_thing")
        self.assertEqual(out["items"][1]["error"], "坏了")

    def test_batch_rejects_non_list_and_tolerates_empty(self):
        with self.assertRaises(ApiError) as caught:
            run(de._route_batch(Ctx(), {"calls": {"id": "x"}}))
        self.assertEqual(caught.exception.code, "bad_calls")
        self.assertEqual(run(de._route_batch(Ctx(), {})), {"items": []})

    def test_batch_tolerates_non_dict_call_items(self):
        ctx = Ctx({"": {"ok": True}})
        out = run(de._route_batch(ctx, {"calls": [None, "x"]}))
        self.assertEqual(len(out["items"]), 2)


class ValueTest(unittest.TestCase):
    def test_dig_handles_dict_list_and_scalars(self):
        self.assertEqual(de._dig({"a": {"b": [1, 2]}}, "a.b.1"), 2)
        self.assertIsNone(de._dig({"a": {}}, "a.b"))
        self.assertEqual(de._dig({}, ""), {})
        self.assertIsNone(de._dig({"a": [1]}, "a.9"))
        self.assertIsNone(de._dig({"a": [1]}, "a.x"))
        self.assertIsNone(de._dig(7, "a"))
        self.assertIsNone(de._dig(None, "a"))

    def test_value_reads_route_data_cache_and_bare_sources(self):
        route = {"row": 9}
        data = {"projects": [{"id": "p1"}]}
        cache = {"stats": {"total": 3}}
        self.assertEqual(de._value("route.row", route, data, cache), 9)
        self.assertEqual(de._value("data.projects.0.id", route, data, cache), "p1")
        self.assertEqual(de._value("cache.stats.total", route, data, cache), 3)
        self.assertEqual(de._value("projects.0.id", route, data, cache), "p1")
        self.assertEqual(de._value("stats.total", route, data, cache), 3)
        self.assertIsNone(de._value("nope.x", route, data, cache))
        self.assertIsNone(de._value("route.nope", route, data, cache))

    def test_fill_handles_braces_bare_paths_containers_and_literals(self):
        route, data, cache = {"id": "p1"}, {"projects": [{"id": "p1"}]}, {}
        self.assertEqual(de._fill("{route.id}", route, data, cache), "p1")
        self.assertEqual(de._fill("{route.id|默认}", route, data, cache), "p1")
        self.assertEqual(de._fill("{route.nope}", route, data, cache), "")
        self.assertEqual(de._fill("data.projects.0.id", route, data, cache), "p1")
        self.assertEqual(de._fill("data.projects.9.id", route, data, cache), "")
        self.assertEqual(de._fill("literal text", route, data, cache), "literal text")
        self.assertEqual(de._fill(["a", "{route.id}"], route, data, cache), ["a", "p1"])
        self.assertEqual(de._fill({"k": "{route.id}"}, route, data, cache), {"k": "p1"})
        self.assertEqual(de._fill(5, route, data, cache), 5)
        self.assertIsNone(de._fill(None, route, data, cache))

    def test_refs_collects_dependencies_from_every_shape(self):
        self.assertEqual(de._refs("data.projects.0.id"), {"projects"})
        self.assertEqual(de._refs("cache.stats.total"), {"stats"})
        self.assertEqual(de._refs("{data.projects.0.id}"), {"projects"})
        self.assertEqual(de._refs("{route.id}"), set())
        self.assertEqual(de._refs("{data.a.x}{cache.b.y}"), {"a", "b"})
        self.assertEqual(de._refs("{data.}"), set())
        self.assertEqual(de._refs(["data.a.x", {"k": "cache.b.y"}]), {"a", "b"})
        self.assertEqual(de._refs(5), set())

    def test_unwrap_handles_nested_and_plain_shapes(self):
        self.assertEqual(de._unwrap({"demand": "x", "result": {"ok": True, "result": 7}}), 7)
        self.assertEqual(de._unwrap({"demand": "x", "result": {"ok": True}}), {"ok": True})
        self.assertEqual(de._unwrap({"result": 3}), {"result": 3})
        self.assertEqual(de._unwrap(5), 5)


class ViewRoutesTest(unittest.TestCase):
    def test_index_and_spec_routes_delegate(self):
        ctx = Ctx()
        self.assertEqual(run(de._route_views_index(ctx, {})),
                         [{"view": {"key": "home", "default": True}},
                          {"view": {"key": "projects", "sections": [{"name": "list"}]}}])
        self.assertEqual(run(de._route_view_spec(ctx, {"key": "projects"})),
                         StubEngine({}).view_spec("projects"))

    def test_resolve_known_view_runs_dependencies_in_layers(self):
        ctx = Ctx({"views-index": [{"view": {"key": "projects", "default": True}}],
                   "view-spec": {"key": "projects", "data": [
                       {"as": "projects", "demand": "projects-list"},
                       {"as": "stats", "demand": "stats", "params": {"p": "{projects.0.id}"}}]},
                   "projects-list": [{"id": "p1"}],
                   "stats": {"total": 2}})
        out = run(de._route_resolve(ctx, {"view": "projects"}))
        self.assertEqual(out["view"], "projects")
        self.assertEqual(out["data"]["projects"], [{"id": "p1"}])
        self.assertEqual(out["data"]["stats"], {"total": 2})
        self.assertEqual([c[0] for c in ctx.demand_engine.calls],
                         ["views-index", "view-spec", "projects-list", "stats"])

    def test_resolve_retired_notice_carries_shell_when_asked(self):
        # 首屏一定要外壳：退役/未知的说明卡也要在带导航的壳里渲染，不能留一张白页。
        ctx = Ctx({"views-index": [{"view": {"key": "home", "default": True}},
                                  {"view": {"key": "projects"}}],
                   "view-spec": {"key": "home", "data": []}})
        out = run(de._route_resolve(ctx, {"view": "code-doc", "shell": True}))
        self.assertEqual(out["retired"]["alternative"], "spec")
        self.assertIsInstance(out.get("shell"), dict)
        self.assertEqual(len(out.get("views") or []), 2)

    def test_resolve_reports_unknown_view_instead_of_silent_fallback(self):
        # 写错的视图不再是"悄悄换一页"：回的是同一份 notice，前端原地渲染"未知视图"。
        ctx = Ctx({"views-index": [{"view": {"key": "home", "default": True}},
                                  {"view": {"key": "projects"}}, {}],
                   "view-spec": {"key": "home", "data": []}, "home": {"ok": True}})
        out = run(de._route_resolve(ctx, {"view": "old-bookmark"}))
        self.assertEqual(out["view"], "old-bookmark")
        self.assertTrue(out.get("unknown"))
        self.assertNotIn("fallback_from", out)
        self.assertEqual(out["data"], {})

    def test_resolve_reports_retired_view_with_alternative(self):
        ctx = Ctx({"views-index": [{"view": {"key": "home", "default": True}}],
                   "view-spec": {"key": "home", "data": []}})
        out = run(de._route_resolve(ctx, {"view": "code-doc"}))
        self.assertEqual(out["view"], "code-doc")
        self.assertFalse(out.get("unknown"))
        retired = out["retired"]
        self.assertEqual(retired["alternative"], "spec")
        self.assertEqual(retired["alternative_label"], "需求契约")
        # 退役不是错误：HTTP 仍 200，URL 保留，数据区为空
        self.assertEqual(out["data"], {})

    def test_resolve_raises_when_no_view_can_be_resolved(self):
        ctx = Ctx({"views-index": [], "view-spec": {}})
        with self.assertRaises(ApiError) as caught:
            run(de._route_resolve(ctx, {"view": "x"}))
        self.assertEqual(caught.exception.code, "no_view")
        self.assertEqual(caught.exception.status, 404)

    def test_resolve_returns_empty_state_for_missing_required_params(self):
        ctx = Ctx({"views-index": [{"view": {"key": "projects"}}],
                   "view-spec": {"key": "projects", "require": ["project"], "data": []}})
        out = run(de._route_resolve(ctx, {"view": "projects"}))
        self.assertEqual(out["missing"], ["project"])
        self.assertEqual(out["data"], {})

    def test_resolve_rejects_non_object_params(self):
        with self.assertRaises(ApiError) as caught:
            run(de._route_resolve(Ctx(), {"view": "x", "params": [1]}))
        self.assertEqual(caught.exception.code, "bad_params")

    def test_resolve_only_filter_keeps_requested_sources(self):
        ctx = Ctx({"views-index": [{"view": {"key": "projects"}}],
                   "view-spec": {"key": "projects", "data": [
                       {"as": "a", "demand": "a"}, {"as": "b", "demand": "b"},
                       {"as": "c", "demand": "c", "cache": "cached"}]},
                   "a": {"v": 1}, "b": {"v": 2}, "c": {"v": 3}})
        out = run(de._route_resolve(ctx, {"view": "projects", "only": ["b", "c"]}))
        self.assertEqual(out["data"], {"b": {"v": 2}, "c": {"v": 3}})
        self.assertEqual(out["cache"], {"cached": {"v": 3}})

    def test_resolve_wraps_shell_and_views_when_requested(self):
        ctx = Ctx({"views-index": [{"view": {"key": "projects"}}],
                   "console-shell": {"brand": "Hive"},
                   "view-spec": {"key": "projects", "data": []}})
        out = run(de._route_resolve(ctx, {"view": "projects", "shell": True}))
        self.assertEqual(out["shell"], {"brand": "Hive"})
        self.assertEqual(len(out["views"]), 1)

    def test_resolve_breaks_dependency_cycle_by_declaration_order(self):
        ctx = Ctx({"views-index": [{"view": {"key": "projects"}}],
                   "view-spec": {"key": "projects", "data": [
                       {"as": "a", "demand": "a", "params": {"x": "{data.b.0.id}"}},
                       {"as": "b", "demand": "b", "params": {"x": "{data.a.0.id}"}}]},
                   "a": [{"id": "a1"}], "b": [{"id": "b1"}]})
        out = run(de._route_resolve(ctx, {"view": "projects"}))
        self.assertIn("a", out["data"])
        self.assertIn("b", out["data"])

    def test_resolve_raises_data_fail_with_source_name(self):
        ctx = Ctx({"views-index": [{"view": {"key": "projects"}}],
                   "view-spec": {"key": "projects", "data": [{"as": "bad", "demand": "bad"}]},
                   "bad": RuntimeError("down")})
        with self.assertRaises(ApiError) as caught:
            run(de._route_resolve(ctx, {"view": "projects"}))
        self.assertEqual(caught.exception.code, "data_fail")
        self.assertEqual(caught.exception.status, 502)
        self.assertIn("bad", str(caught.exception))

    def test_resolve_unknown_view_without_any_default_uses_first(self):
        ctx = Ctx({"views-index": [{"view": {"key": "projects"}}],
                   "view-spec": {"key": "projects", "data": []}})
        out = run(de._route_resolve(ctx, {}))
        self.assertEqual(out["view"], "projects")


class ClickMachineRouteTest(unittest.TestCase):
    def test_click_machine_counts_edges_from_transitions(self):
        out = run(de._route_click_machine(Ctx(), {}))
        self.assertEqual(out["click_machine"]["edges"], 3)
        self.assertEqual(out["screen_machine"], {"screens": ["manage"]})
        self.assertEqual(out["inventory"], {"instances": 2})

    def test_click_machine_rejects_non_object_input(self):
        """需求 errors 第 1 条：input 不是对象必须是可区分的 bad_input/400。"""
        for bad in ("x", 1, [1, 2]):
            with self.assertRaises(ApiError) as caught:
                run(de._route_click_machine(Ctx(), bad))
            self.assertEqual(caught.exception.code, "bad_input")
            self.assertEqual(caught.exception.status, 400)
        # 空 payload 与 None 都是合法调用
        self.assertEqual(run(de._route_click_machine(Ctx(), None))["click_machine"]["edges"], 3)

    def test_click_machine_concurrent_readers_share_one_spec(self):
        """项目规则：并发场景 —— 多个调用方同时读规格，结果必须一致且规格不被写坏。"""
        ctx = Ctx()

        async def read_all():
            return await asyncio.gather(*[de._route_click_machine(ctx, {}) for _ in range(8)])

        specs = run(read_all())
        self.assertEqual(len(specs), 8)
        for spec in specs:
            self.assertEqual(spec["click_machine"]["edges"], 3)
            self.assertEqual(spec["click_machine"]["transitions"],
                             {"a": ["b", "c"], "b": ["a"]})
        # 原规格未被就地追加 edges：派生值只落在返回副本上
        self.assertNotIn("edges", ctx.demand_engine.console()["click_machine"])

    def test_click_machine_missing_or_illegal_control_gate(self):
        """项目规则：异常场景 —— 门禁声明缺失/非法时不伪造规格，边数按可解析部分计。"""
        ctx = Ctx()
        ctx.demand_engine.console = lambda: {}
        self.assertEqual(run(de._route_click_machine(ctx, {}))["click_machine"], {"edges": 0})
        ctx.demand_engine.console = lambda: {"click_machine": {"transitions": {"a": None, "b": ["c"]}}}
        self.assertEqual(run(de._route_click_machine(ctx, {}))["click_machine"]["edges"], 1)

    def test_click_machine_gate_kinds_are_not_silently_patched(self):
        """项目规则：异常场景 —— 控件门禁 allow/enter/exit 缺失、非法、不满足时原样暴露，不补默认。

        门禁的满足性由前端按规格判定：路由若替调用方补 allow/enter/exit，或者把非法状态改成合法，
        前端就再也看不到"门禁没声明"这件事，等于绕过了承诺的「先声明门禁再接入」。
        """
        ctx = Ctx()
        ctx.demand_engine.console = lambda: {"click_machine": {
            "states": [{"key": "idle"}, {"key": "busy"}],
            "transitions": {"idle": ["busy"], "busy": ["idle"]},
            "kinds": [
                {"key": "nav", "allow": ["idle"], "enter": "busy", "exit": "idle"},
                {"key": "row_act"},                              # 门禁字段整体缺失
                {"key": "filter", "allow": [], "enter": "", "exit": ""},   # 空 allow：任何态都不满足
                {"key": "tree_doc", "allow": ["idle"], "enter": "ghost", "exit": "idle"},  # enter 不是已声明状态
            ],
        }}
        kinds = run(de._route_click_machine(ctx, {}))["click_machine"]["kinds"]
        self.assertEqual(kinds[0], {"key": "nav", "allow": ["idle"], "enter": "busy", "exit": "idle"})
        # 缺失即缺失：不得替它补 allow/enter/exit
        self.assertEqual(kinds[1], {"key": "row_act"})
        # 空 allow 与指向未声明状态的 enter 都原样保留，交给前端门禁判为不满足
        self.assertEqual(kinds[2]["allow"], [])
        self.assertEqual(kinds[3]["enter"], "ghost")

    def test_click_machine_execution_failure_uses_unified_envelope(self):
        """需求 errors 第 2 条：需求执行失败被统一封装，返回 {ok:false, code:"demand_fail"}。"""
        ctx = Ctx()
        ctx.demand_engine.console = lambda: (_ for _ in ()).throw(RuntimeError("console 崩了"))
        out = run(de._route_click_machine(ctx, {}))
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "demand_fail")
        self.assertIn("console 崩了", out["error"])
        self.assertNotIn("click_machine", out)

    def test_click_machine_keeps_platform_error_visible(self):
        """平台既有约定：内层抛 ApiError 时必须原样冒泡，不得被失败封装吞成 demand_fail。

        否则调用方分不清"该报 4xx 的请求错"和"执行崩了"，错误码语义就没了。
        """
        ctx = Ctx()

        def boom():
            raise ApiError("规格文件损坏", code="spec_broken", status=409)

        ctx.demand_engine.console = boom
        with self.assertRaises(ApiError) as caught:
            run(de._route_click_machine(ctx, {}))
        self.assertEqual(caught.exception.code, "spec_broken")
        self.assertEqual(caught.exception.status, 409)

    def test_click_machine_reenters_after_failure(self):
        """项目规则：服务中断与恢复后重入 —— 失败后重新调用必须能拿到完整规格。"""
        ctx = Ctx()
        state = {"broken": True}
        real = ctx.demand_engine.console

        def flaky():
            if state["broken"]:
                raise RuntimeError("冷启动未就绪")
            return real()

        ctx.demand_engine.console = flaky
        first = run(de._route_click_machine(ctx, {}))
        self.assertEqual(first["code"], "demand_fail")
        state["broken"] = False
        second = run(de._route_click_machine(ctx, {}))
        self.assertEqual(second["click_machine"]["edges"], 3)
        self.assertEqual(second["screen_machine"], {"screens": ["manage"]})

    def test_click_machine_spec_is_identical_across_nodes(self):
        """项目规则：弹性/多节点部署 —— 各节点独立取规格，结果必须逐字段相同。"""
        node_a, node_b = Ctx(), Ctx()
        out_a = run(de._route_click_machine(node_a, {}))
        out_b = run(de._route_click_machine(node_b, {}))
        self.assertEqual(out_a, out_b)
        self.assertEqual(sorted(out_a), ["click_machine", "inventory", "screen_machine"])

    def test_noop_returns_none(self):
        self.assertIsNone(run(de._noop()))


class SetupTest(unittest.TestCase):
    def test_dispatch_delegates_to_engine(self):
        class Engine:
            def __init__(self):
                self.calls = []

            def dispatch(self, hook, envelope):
                self.calls.append((hook, envelope))
                return ["ran"]

        ctx = type("Ctx", (), {})()
        ctx.demand_engine = Engine()
        self.assertEqual(de.dispatch(ctx, "x.happened", {"n": 1}), ["ran"])
        self.assertEqual(ctx.demand_engine.calls, [("x.happened", {"n": 1})])

    def test_setup_registers_every_demand_engine_route(self):
        class Api:
            def __init__(self):
                self.routes = {}

            def register(self, name, fn, desc, module=""):
                self.routes[name] = fn

        class Ctx2(Ctx):
            def __init__(self):
                super().__init__()
                self.api = Api()

        ctx = Ctx2()
        engine = de.setup(ctx)
        self.assertEqual(set(ctx.api.routes), {
            "demand_engine.run", "demand_engine.batch", "demand_engine.resolve",
            "demand_engine.views_index", "demand_engine.view_spec", "demand_engine.list",
            "demand_engine.manifest", "demand_engine.console",
            "demand_engine.click_machine", "demand_engine.chrome"})
        self.assertEqual(engine.items(), [])


if __name__ == "__main__":
    unittest.main()

