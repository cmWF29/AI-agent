"""需求语言与需求引擎：语法、求值、守卫、循环、插拔。

引擎不认识业务，只认语句树；所以这里用一个假 api 就能把语言全部测完。
"""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.demand_engine.private import _engine, _effects, _lang  # noqa: E402


class FakeApi:
    """记录被调用的服务，返回可预测的结果。"""

    def __init__(self):
        self.calls = []
        self.fail_on = set()
        self.results = {}

    def call(self, name, payload=None, caller=None):
        self.calls.append((name, payload, caller))
        if name in self.fail_on:
            raise RuntimeError("boom")
        if name in self.results:
            return dict(self.results[name])
        return {"called": name, "echo": (payload or {}).get("n")}

    async def acall(self, name, payload=None, caller=None):
        return self.call(name, payload, caller=caller)

    def notify(self, name, payload=None, caller=None):
        self.calls.append((name, payload, caller))
        return {"notified": name}


class FakeStorage:
    """假存储：需求引擎只通过"自己的数据目录"读需求，所以这里就是它的数据。"""

    def __init__(self, records):
        self.records = records      # {id: rec}

    def own(self, anchor):
        return self

    def list_dir(self, rel=""):
        return sorted(name + ".yaml" for name in self.records)

    def json_read(self, rel, default=None):
        key = rel.split("/")[-1][:-5]
        return self.records.get(key, default)

    def json_write(self, rel, obj):
        key = rel.split("/")[-1][:-5]
        self.records[key] = obj

    def yaml_read(self, rel, default=None):
        return self.json_read(rel, default)

    def yaml_write(self, rel, obj):
        self.json_write(rel, obj)

    def stat_size(self, rel):
        return len(str(self.records.get(rel.split("/")[-1][:-5], "")))

    def stat_mtime(self, rel):
        return 0.0


class FakeCtx:
    class ApiError(Exception):
        def __init__(self, msg, code="", status=400):
            super().__init__(msg)
            self.code = code
            self.status = status

    def __init__(self, records):
        self.storage = FakeStorage(records)
        self.api = FakeApi()


def _demand(**kw):
    rec = {"id": "probe", "title": "probe", "enabled": True, "on": ["x.happened"], "do": []}
    rec.update(kw)
    return rec


class AsyncLanguageTest(unittest.IsolatedAsyncioTestCase):
    async def test_async_when_foreach_append_send_and_nested(self):
        api = FakeApi()
        api.fail_on = {"bad.route"}
        async def arun_callable(did, payload):
            return {"ok": True, "id": did}
        ctx = SimpleNamespace(demand_engine=SimpleNamespace(arun_callable=arun_callable))
        stmts = [
            {"call": "a.b", "as": "one"},
            {"append": "out", "value": {"get": "one"}},
            {"when": {"get": "event.flag"}, "do": [
                {"send": "n.t", "with": {"x": {"get": "one"}}}]},
            {"foreach": {"get": "event.items"}, "as": "it", "do": [
                {"call": "a.b", "with": {"n": {"get": "it.n"}}}]},
            {"call": "demand_engine.run", "with": {"id": {"lit": "x"}}, "as": "nested"},
            {"call": "bad.route", "as": "boom", "optional": True},
            {"call": "runtime.apply", "as": "bad",
             "with": {"effect": [{"kind": "write"}]}},
        ]
        scope = {"event": {"flag": True, "items": [1, 2]}}
        results = await _lang.arun(stmts, scope, api, ctx)
        self.assertTrue(results[-1]["ok"] is False)
        self.assertTrue(scope["out"])
        # 可选失败后仍继续；runtime.apply 缺契约被拒但不外溢
        self.assertIn("bad.route", [r.get("call") for r in results])

    async def test_async_append_without_name_and_bad_effect_with_as(self):
        rows = await _lang.arun([{"append": ""}], {}, FakeApi(), None)
        self.assertFalse(rows[0]["ok"])
        self.assertIn("点名", rows[0]["error"])

    async def test_async_non_object_statement_records(self):
        with self.assertRaises(ValueError):
            await _lang._arun_one(1, {}, FakeApi(), SimpleNamespace(), "d", [])
        rows = []
        await _lang._arun_list([1], {}, FakeApi(), SimpleNamespace(), "d", rows, {"failed": False})
        self.assertFalse(rows[0]["ok"])


class LanguageTest(unittest.TestCase):
    def test_call_gets_payload_from_event(self):
        api = FakeApi()
        results = _lang.run([{"call": "ops.record"}], {"event": {"hook": "x.happened", "n": 7}}, api, None)
        self.assertTrue(results[0]["ok"])
        self.assertEqual(api.calls[0][0], "ops.record")
        self.assertEqual(api.calls[0][1]["hook"], "x.happened")

    def test_rejected_operators_raise(self):
        """判断/逻辑/集合/度量运算符已下沉模块纯函数，需求表达式求值必须拒绝。"""
        for op in ("==", "!=", "in", "and", "or", "not", "len", ">", "<", ">=", "<=", "+", "append"):
            with self.assertRaises(ValueError):
                _lang.eval_expr({"op": op, "a": {"lit": 1}, "b": {"lit": 2}}, {})

    def test_when_runs_block_only_when_truthy(self):
        api = FakeApi()
        stmt = [{"when": {"get": "event.x"}, "do": [{"call": "a.b"}]},
                {"call": "good.route"}]
        results = _lang.run(stmt, {"event": {}}, api, None)
        self.assertEqual([c[0] for c in api.calls], ["good.route"])
        self.assertTrue(all(r["ok"] for r in results))
        api = FakeApi()
        results = _lang.run(stmt, {"event": {"x": True}}, api, None)
        self.assertEqual([c[0] for c in api.calls], ["a.b", "good.route"])

    def test_foreach_runs_body_for_each_item(self):
        api = FakeApi()
        stmt = [{"foreach": {"get": "event.items"}, "as": "it",
                 "do": [{"call": "a.b", "with": {"n": {"get": "it.n"}}}]}]
        results = _lang.run(stmt, {"event": {"items": [{"n": 1}, {"n": 2}]}}, api, None)
        self.assertEqual([c[1]["n"] for c in api.calls], [1, 2])
        self.assertTrue(all(r["ok"] for r in results))

    def test_unknown_control_statement_stops_sequence(self):
        """未授权控制流（until）仍在语法外：记失败并终止后续语句。"""
        api = FakeApi()
        stmt = [{"until": {"get": "event.x"}, "do": [{"call": "a.b"}]},
                {"call": "good.route"}]
        results = _lang.run(stmt, {"event": {}}, api, None)
        self.assertEqual(len(results), 1)
        self.assertFalse(results[0]["ok"])
        self.assertEqual(api.calls, [])

    def test_failure_is_recorded_not_raised_and_stops_sequence(self):
        api = FakeApi()
        api.fail_on = {"bad.route"}
        results = _lang.run([{"call": "bad.route"}, {"call": "good.route"}], {"event": {}}, api, None)
        self.assertEqual(len(results), 1)
        self.assertFalse(results[0]["ok"])
        self.assertEqual([c[0] for c in api.calls], ["bad.route"])

    def test_append_collects_explicit_results(self):
        """foreach 里的 append 显式收集每轮结果，不靠模块内存聚合。"""
        api = FakeApi()
        stmt = [{"foreach": {"get": "event.items"}, "as": "it", "do": [
            {"call": "a.b", "with": {"n": {"get": "it.n"}}, "as": "one"},
            {"append": "results", "value": {"get": "one"}}]}]
        scope = {"event": {"items": [{"n": 1}, {"n": 2}]}}
        results = _lang.run(stmt, scope, api, None)
        self.assertEqual(len(results), 2)
        self.assertEqual([x["echo"] for x in scope["results"]], [1, 2])

    def test_optional_failure_is_recorded_and_allows_cleanup(self):
        """optional 步骤失败只记录并留给 as，后续收尾步照常执行。"""
        api = FakeApi()
        api.fail_on = {"bad.route"}
        results = _lang.run([{"call": "bad.route", "as": "resp", "optional": True},
                             {"call": "good.route"}], {"event": {}}, api, None)
        self.assertEqual(len(results), 2)
        self.assertFalse(results[0]["ok"])
        self.assertTrue(results[1]["ok"])
        self.assertEqual([c[0] for c in api.calls], ["bad.route", "good.route"])

    def test_sync_non_object_and_bad_effect_with_as(self):
        with self.assertRaises(ValueError):
            _lang._run_one(1, {}, FakeApi(), None, "d", [])
        rows = []
        scope = {}
        self.assertFalse(_lang._run_one(
            {"call": "runtime.apply", "as": "bad",
             "with": {"effect": [{"kind": "write"}]}},
            scope, FakeApi(), None, "d", rows))
        self.assertEqual(scope["bad"]["code"], "effect_contract_missing")

    def test_append_without_name_is_recorded(self):
        results = _lang.run([{"append": ""}], {"event": {}}, FakeApi(), None)
        self.assertFalse(results[0]["ok"])
        self.assertIn("点名", results[0]["error"])

    def test_effect_kind_list_shapes_and_non_object(self):
        self.assertEqual(_effects._kind_list("*"), "*")
        self.assertEqual(_effects._kind_list("write"), {"write"})
        self.assertEqual(_effects._kind_list(("write", "remove")), {"write", "remove"})
        self.assertEqual(_effects._kind_list(None), set())
        self.assertEqual(_effects.check({"modules": {"m": ["write"]}}, 123)["code"],
                         "effect_contract_invalid")

    def test_business_failure_stops_before_later_write(self):
        """能力返回 ok:false 是业务拒绝，后续写步骤绝不能继续执行。"""
        api = FakeApi()
        api.results = {"guard.reject": {"ok": False, "code": "denied", "status": 403},
                       "store.write": {"written": True}}
        results = _lang.run([{"call": "guard.reject", "required": True}, {"call": "store.write"}],
                            {"event": {}}, api, None)
        self.assertEqual(len(results), 1)
        self.assertFalse(results[0]["ok"])
        self.assertEqual(results[0]["code"], "denied")
        self.assertEqual([c[0] for c in api.calls], ["guard.reject"])

    def test_runtime_apply_runs_after_business_failure_to_persist_audit(self):
        """失败能力携带的审计 effects 必须由 runtime.apply 落盘，之后不再跑正常步骤。"""
        api = FakeApi()
        api.results = {
            "cloud.profile_save": {"ok": False, "code": "bad_scheme",
                                   "effects": [{"kind": "write", "module": "m", "path": "audit", "value": {}}]},
            "runtime.apply": {"ok": True, "applied": [{"written": True}]},
        }
        results = _lang.run([
            {"call": "cloud.profile_save", "as": "out", "required": True},
            {"call": "runtime.apply", "with": {"effect": {"get": "out.effects"}}},
            {"call": "store.write"}], {"event": {}}, api, None,
            contract={"modules": {"m": ["write"]}})
        self.assertEqual([c[0] for c in api.calls], ["cloud.profile_save", "runtime.apply"])
        self.assertFalse(results[0]["ok"])
        self.assertTrue(results[1]["ok"])

    def test_runtime_apply_rejects_uncontracted_effects(self):
        """需求没声明的模块/嵌套需求，runtime.apply 必须拒绝且不落盘。"""
        api = FakeApi()
        api.results = {"runtime.apply": {"ok": True, "applied": [{"written": True}]}}
        cases = [
            (None, {"kind": "write", "module": "agent/logs", "path": "x"}),
            ({"modules": {"agent/projects": ["write"]}},
             {"kind": "write", "module": "agent/logs", "path": "x"}),
            ({"modules": {"agent/projects": ["remove"]}},
             {"kind": "write", "module": "agent/projects", "path": "x"}),
            ({"modules": {"agent/projects": ["write"]}, "demands": []},
             {"kind": "demand", "id": "ticket-message"}),
        ]
        for contract, effect in cases:
            api.calls = []
            results = _lang.run([{"call": "runtime.apply", "with": {"effect": {"lit": effect}}}],
                                {"event": {}}, api, None, contract=contract)
            self.assertFalse(results[0]["ok"])
            self.assertEqual(results[0]["code"].startswith("effect_contract_"), True)
            self.assertEqual(api.calls, [])

    def test_runtime_apply_requires_declared_modules(self):
        """require 声明了必须落盘的模块：一个都没产生就拒绝，防止级联悄悄漏掉。"""
        api = FakeApi()
        contract = {"modules": {"agent/projects": ["remove"], "agent/tickets": ["remove_dir"]},
                    "require": ["agent/tickets"]}
        results = _lang.run([{"call": "runtime.apply", "with": {"effect": {"lit": [
            {"kind": "remove", "module": "agent/projects", "path": "p"}]}}}],
                            {"event": {}}, api, None, contract=contract)
        self.assertFalse(results[0]["ok"])
        self.assertEqual(results[0]["code"], "effect_contract_required")
        self.assertEqual(api.calls, [])

    def test_routes_of_lists_sequential_calls(self):
        stmt = [{"call": "a.b"}, {"call": "c.d"}]
        self.assertEqual(sorted(_lang.routes_of(stmt)), ["a.b", "c.d"])


class EngineTest(unittest.TestCase):
    def test_dispatch_only_runs_matching_demands(self):
        ctx = FakeCtx({"probe": _demand(do=[{"call": "ops.record"}])})
        engine = _engine.Engine(ctx)
        self.assertEqual(len(engine.dispatch("x.happened", {"hook": "x.happened"})), 1)
        self.assertEqual(engine.dispatch("y.happened", {"hook": "y.happened"}), [])

    def test_on_accepts_single_string(self):
        ctx = FakeCtx({"probe": _demand(on="x.happened", do=[{"call": "ops.record"}])})
        engine = _engine.Engine(ctx)
        self.assertEqual(engine.items()[0]["on"], ["x.happened"])
        self.assertEqual(len(engine.dispatch("x.happened", {"hook": "x.happened"})), 1)

    def test_items_do_not_carry_a_demand_level_guard(self):
        ctx = FakeCtx({"probe": _demand(do=[{"call": "ops.record"}])})
        item = _engine.Engine(ctx).items()[0]
        self.assertNotIn("when", item, "需求级 when 已随控制流一起移除")

    def test_disable_takes_effect_immediately(self):
        ctx = FakeCtx({"probe": _demand(do=[{"call": "ops.record"}])})
        engine = _engine.Engine(ctx)
        engine.set_enabled("probe", False)
        self.assertEqual(engine.dispatch("x.happened", {"hook": "x.happened"}), [])
        engine.set_enabled("probe", True)
        self.assertEqual(len(engine.dispatch("x.happened", {"hook": "x.happened"})), 1)

    def test_items_expose_routes_for_static_reading(self):
        ctx = FakeCtx({"probe": _demand(do=[{"call": "a.b"}])})
        item = _engine.Engine(ctx).items()[0]
        self.assertEqual(item["do"], ["a.b"])

    def test_view_index_ships_forms_of_keyless_pages(self):
        """表单是跨页能力：没有 key 的表单页也必须随目录下发，否则弹窗拿不到规格。"""
        ctx = FakeCtx({
            "projects": _demand(id="projects", view={"key": "projects", "sections": []}),
            "forms": _demand(id="forms", view={"forms": [{"id": "project.new"}]}),
        })
        index = _engine.Engine(ctx).view_index()
        form_ids = [f.get("id") for item in index
                    for f in ((item.get("view") or {}).get("forms") or [])]
        self.assertEqual(form_ids, ["project.new"])


    def test_manifest_counts_steps_views_callable_and_drift(self):
        """清单要把视图/可调/步骤数、非结构语句与 expect 漂移都摊平。"""
        ctx = FakeCtx({
            "v": _demand(id="v", title="视图", tags=["view"], view={"key": "v1"},
                         do=[{"call": "a.b", "as": "x", "with": {"k": 1}}, "raw-step"],
                         expect={"calls": ["a.b", "a.c"], "promise": "做一件事"}),
            "c": _demand(id="c", title="可调", tags=["write"], callable=True,
                         do=[{"call": "a.b"}]),
        })
        out = _engine.Engine(ctx).manifest()
        self.assertEqual(out["count"], 2)
        self.assertEqual(out["views"], 1)
        self.assertEqual(out["callable"], 1)
        self.assertGreaterEqual(out["steps"], 3)
        item = next(x for x in out["items"] if x["id"] == "v")
        self.assertEqual(item["view"], "v1")
        self.assertEqual(item["routes"], ["a.b"])
        self.assertEqual(item["drift"], ["a.c"])
        self.assertEqual(item["promise"], "做一件事")
        node_v = next(n for n in out["nodes"] if n["label"] == "v")
        leaf = next(x for x in node_v["children"] if x["path"] == "非结构语句")
        self.assertIn("raw-step", leaf["name"])
        self.assertTrue(out["groups"])

    def test_view_spec_and_missing_view(self):
        ctx = FakeCtx({"v": _demand(id="v", view={"key": "v1", "heading": "页"})})
        spec = _engine.Engine(ctx).view_spec("v1")
        self.assertEqual(spec["heading"], "页")
        with self.assertRaises(ctx.ApiError) as caught:
            _engine.Engine(ctx).view_spec("nope")
        self.assertEqual(caught.exception.code, "no_view")

    def test_console_menus_group_order_and_short_name(self):
        """菜单从视图声明汇总，不另存一份；组序/短名/底栏序都必须保留。"""
        ctx = FakeCtx({
            "v1": _demand(id="v1", view={"key": "v1", "nav": "v1",
                                         "menu": {"key": "m1", "label": "一",
                                                  "short": "1", "order": 2,
                                                  "group": {"name": "G", "order": 1},
                                                  "tab": {"order": 3}} }),
            "v2": _demand(id="v2", view={"key": "v2", "nav": "v2",
                                         "menu": {"label": "二", "order": 1}}),
            "console": {"brand": {"name": "Hive"}, "login": {"title": "登录"}},
        })
        shell = _engine.Engine(ctx).console()
        menus = shell["menus"]
        self.assertEqual([m["key"] for m in menus], ["m1", "v2"])
        self.assertEqual(menus[0]["short"], "1")
        self.assertEqual(menus[0]["group"], "G")
        self.assertEqual(menus[0]["tab_order"], 3)
        self.assertEqual(_engine.Engine(ctx).chrome()["brand"]["name"], "Hive")

    def test_screens_builds_pages_routes_controls_and_overlays(self):
        """页面地图/控件清单从视图自动推导：跳页、弹窗、父级返回都要有边。"""
        ctx = FakeCtx({
            "root": _demand(id="root", view={
                "key": "root", "screen_label": "首页", "menu": {"label": "首页", "order": 1},
                "actions": [{"label": "去详情", "view": "detail"},
                            {"label": "打开表单", "modal": "project.new"},
                            {"label": "刷新", "demand": "projects-list"}]}),
            "detail": _demand(id="detail", view={
                "key": "detail", "screen_label": "详情", "parent": {"view": "root"},
                "actions": [{"label": "返回", "view": "root"}]}),
            "console": {"screen_machine": {"entry": "view:root",
                                           "overlays": [{"key": "sidebar", "label": "侧栏"}]}},
        })
        out = _engine.Engine(ctx).screens()
        self.assertGreaterEqual(out["stats"]["pages"], 2)
        self.assertGreaterEqual(out["stats"]["edges"], 4)
        self.assertGreaterEqual(out["stats"]["controls"], 4)
        keys = {s["id"] for s in out["states"]}
        self.assertIn("overlay:form:project.new", keys)
        self.assertIn("overlay:sidebar", keys)
        page = next(p for p in out["pages"] if p["key"] == "view:root")
        self.assertTrue(page["entry"])
        self.assertIn("详情", [x["label"] for x in page["to"]])

    def test_callable_run_error_paths(self):
        """按名调用：不存在/未可调/已下线/无调用都要明确 code，不吞成 None。"""
        ctx = FakeCtx({
            "ok": _demand(id="ok", callable=True, do=[{"call": "a.b"}]),
            "view": _demand(id="view", callable=False, do=[{"call": "a.b"}]),
            "off": _demand(id="off", enabled=False, callable=True, do=[{"call": "a.b"}]),
            "empty": _demand(id="empty", callable=True, do=[]),
        })
        engine = _engine.Engine(ctx)
        out = engine.run_callable("ok")
        self.assertTrue(out["ok"])
        self.assertEqual(out["calls"], ["a.b"])
        self.assertEqual(engine.run_callable("off")["code"], "disabled")
        with self.assertRaises(ctx.ApiError) as caught:
            engine.run_callable("view")
        self.assertEqual(caught.exception.code, "not_callable")
        self.assertEqual(engine.run_callable("empty")["code"], "empty")
        with self.assertRaises(ctx.ApiError) as caught:
            engine.run_callable("nope")
        self.assertEqual(caught.exception.code, "no_demand")


if __name__ == "__main__":
    unittest.main()
