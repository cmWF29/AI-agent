"""Test demand loading caches, view maps, idempotent dispatch and failure handling at the language boundary."""
import asyncio
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))



from ai_new.modules.agent_common.demand_engine.private import _engine  # noqa: E402
from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402
class ApiError(Exception):
    def __init__(self, msg, code="", status=400):
        super().__init__(msg)
        self.code = code
        self.status = status


class Api:
    def __init__(self):
        self.routes = {}
        self.calls = []

    def call(self, route, payload, caller=None):
        self.calls.append(("call", route, payload))
        fn = self.routes.get(route)
        if isinstance(fn, Exception):
            raise fn
        if callable(fn):
            return fn(payload)
        if fn is not None:
            return fn
        if route == "trace.open":
            return {"span": "s1"}
        if route == "store.claim":
            return {"claimed": True, "status": "claimed"}
        if route == "codec.digest":
            return {"hex": "abc"}
        return {"ok": True}

    async def acall(self, route, payload, caller=None):
        fn = self.routes.get(route)
        if callable(fn) and asyncio.iscoroutinefunction(fn):
            return await fn(payload)
        return self.call(route, payload, caller)

    def notify(self, route, payload, caller=None):
        self.calls.append(("notify", route, payload))
        fn = self.routes.get(route)
        if isinstance(fn, Exception):
            raise fn
        return fn if fn is not None else {"ok": True}


class Codec:
    def __init__(self, fail=False):
        self.fail = fail

    def json_encode(self, payload):
        if self.fail:
            raise ValueError("坏")
        return {"text": '{"seq":1}'}


class Clock:
    # 时间口径替身要跟真 clock 同步：路由层按 ctx.clock.iso_fields/iso_value 成形时间点。
    iso_value = staticmethod(_clock.iso_value)
    iso_fields = staticmethod(_clock.iso_fields)
    def __init__(self, ts=100.0):
        self.ts = ts

    def now(self):
        return {"ts": self.ts}


class Runtime:
    def __init__(self, fail=False):
        self.fail = fail
        self.put = []

    def stream_clear(self, key):
        if self.fail:
            raise OSError("no")

    def stream_put(self, key, text):
        if self.fail:
            raise OSError("no")
        self.put.append((key, text))


class Storage:
    def __init__(self, docs=None, own_raise=False, real_raise=False, junk=False):
        self.docs = docs or {}
        self.own_raise = own_raise
        self.real_raise = real_raise
        self.junk = junk
        self.root = "root-%d" % id(self)
        self.writes = []

    def own(self, _):
        if self.own_raise:
            raise AttributeError("no storage")
        return self

    def _real(self, _):
        if self.real_raise:
            raise KeyError("no base")
        return "base-" + str(id(self))

    def list_dir(self, rel=""):
        names = [k.split("/")[-1] for k in self.docs if k.startswith("demands/")]
        if self.junk:
            names.append("readme.txt")
        return sorted(names)

    def stat_size(self, rel):
        return len(str(self.docs.get(rel) or {}))

    def stat_mtime(self, rel):
        return 1.0

    def yaml_read(self, rel, default=None):
        return self.docs.get(rel, default)

    def yaml_write(self, rel, obj):
        self.docs[rel] = obj
        self.writes.append((rel, obj))


class Ctx:
    ApiError = ApiError

    def __init__(self, docs=None, **kw):
        self.storage = Storage(docs, **kw)
        self.api = Api()
        self.codec = Codec()
        self.clock = Clock()
        self.runtime = Runtime()
        self.demand_engine = None


def rec(**kw):
    base = {"enabled": True, "on": ["hook.x"], "do": []}
    base.update(kw)
    return base


def docs(*records):
    return {("demands/%s.yaml" % rid): r for rid, r in records}


class ViewsTest(unittest.TestCase):
    def setUp(self):
        self.ctx = Ctx(docs(
            ("a", rec(title="甲", tags=["ui"], callable=True, touch=["b"],
                      view={"key": "home", "screen_label": "首页", "subheading": "看板",
                            "parent": {"view": "projects"},
                            "menu": {"key": "nav-home", "label": "首页", "short": "家",
                                     "group": {"name": "基础", "order": 1},
                                     "tab": {"order": 2}, "mobile": False},
                            "actions": [
                                {"modal": "f1", "label": "新建"},
                                {"view": "projects"},
                                {"view": {"key": "detail"}, "label": "详情"},
                                {"demand": "projects-archive"},
                                {"demand": "run-me", "label": "运行"},
                                {"confirm": "yes", "label": "确认"},
                                {"flash": "ok", "label": "提示"},
                                {"label": "不计"},
                            ],
                            "sections": [
                                {"actions": [{"demand": "x", "label": "动作"}],
                                 "submit": {"modal": "f2", "label": "提交"},
                                 "on_click": {"modal": "f3"}},
                            ],
                            "data": [{"demand": "b", "as": "rows"}]},
                      do=[{"call": "cap.one", "with": {"x": {"lit": 1}}},
                          {"send": "cap.two"}],
                      expect={"calls": ["cap.one", "cap.other"], "promise": "p",
                              "payload": {"x": 1}})),
            ("b", rec(title="乙", tags=[], view={
                "key": "projects", "menu": "项目",
                "actions": [{"view": "home"}, {"view": {"view": "detail"}}]},
                expect={"calls": ["x"]})),
            ("c", rec(view={"key": "detail", "heading": "{x}", "crumb": ["{bad}", "静态"]})),
            ("d", rec(view={"forms": [{"name": "f"}]})),
            ("e", rec(title="戊", view={"key": "empty", "menu": {"label": "空"}}, tags=["core"])),
        ))
        self.eng = _engine.Engine(self.ctx)

    def test_items(self):
        got = self.eng.items()
        self.assertEqual(got[0]["on"], ["hook.x"])
        self.assertEqual(got[0]["do"], ["cap.one", "cap.two"])
        self.assertEqual(got[1]["tags"], [])

    def test_view_index_forms_and_slim(self):
        idx = self.eng.view_index()
        keys = [x["view"].get("key") for x in idx]
        self.assertIn("home", keys)
        self.assertIn("projects", keys)
        self.assertTrue(any("forms" in x["view"] for x in idx))
        home = next(x["view"] for x in idx if x["view"].get("key") == "home")
        self.assertEqual(home["parent"], {"view": "projects"})
        self.assertEqual(home["menu"]["label"], "首页")
        self.assertNotIn("heading", home)

    def test_view_spec_and_missing(self):
        self.assertEqual(self.eng.view_spec("home")["screen_label"], "首页")
        self.assertEqual(self.eng.view_spec(None), {"forms": [{"name": "f"}]})
        with self.assertRaises(ApiError) as caught:
            self.eng.view_spec("nope")
        self.assertEqual(caught.exception.code, "no_view")

    def test_manifest(self):
        got = self.eng.manifest()
        self.assertEqual(got["count"], 5)
        self.assertGreaterEqual(got["steps"], 2)
        a = next(x for x in got["items"] if x["id"] == "a")
        self.assertTrue(a["callable"])
        self.assertEqual(a["drift"], ["cap.other", "cap.two"])
        self.assertEqual(a["expect_calls"], ["cap.one", "cap.other"])
        b = next(x for x in got["items"] if x["id"] == "b")
        self.assertFalse(b["callable"])
        self.assertEqual(b["drift"], ["x"])
        d_steps = [n for n in got["nodes"] if n["label"] == "d"][0]["children"]
        self.assertEqual(d_steps, [])
        self.assertIn("ui", [g["sub"] for g in got["groups"]])
        self.assertEqual(got["nodes"][0]["badge"], "可调")

    def test_console(self):
        shell = self.eng.console()
        menu = shell["menus"][0]
        self.assertEqual(menu["key"], "nav-home")
        self.assertEqual(menu["short"], "家")
        self.assertEqual(menu["group"], "基础")
        self.assertEqual(menu["tab_order"], 2)
        self.assertFalse(menu["mobile"])
        self.assertEqual(menu["demand"], "a")

    def test_screens_map(self):
        got = self.eng.screens()
        keys = {p["key"] for p in got["pages"]}
        self.assertIn("view:home", keys)
        self.assertIn("view:projects", keys)
        self.assertIn("view:detail", keys)
        self.assertIn("overlay:form:f1", [s["id"] for s in got["states"]])
        self.assertIn("overlay:sidebar", [s["id"] for s in got["states"]])
        self.assertTrue(any(c["effect"] == "只改本页显示" for c in got["controls"]))
        self.assertTrue(any(c["effect"].startswith("跳到") for c in got["controls"]))
        self.assertTrue(got["routes"])
        labels = {p["key"]: p["label"] for p in got["pages"]}
        self.assertEqual(labels["view:home"], "首页")
        self.assertEqual(labels["view:projects"], "项目")
        self.assertEqual(labels["view:detail"], "静态")
        self.assertFalse(next(p for p in got["pages"] if p["key"] == "view:home")["main"].startswith("{"))

    def test_screens_duplicate_and_parents(self):
        got = self.eng.screens()
        sigs = [(r["from_key"], r["to_key"], r["by"]) for r in got["routes"]]
        self.assertEqual(len(sigs), len(set(sigs)))
        self.assertTrue(any(r["to_key"] == "view:projects" for r in got["routes"]))

    def test_inventory_and_chrome(self):
        self.ctx.storage.docs["ui-inventory.json"] = {"x": 1}
        self.ctx.storage.docs["console.yaml"] = {"brand": {"name": "b"}, "login": {"title": "t"}}
        self.assertEqual(self.eng.inventory(), {"x": 1})
        self.assertEqual(self.eng.chrome(), {"brand": {"name": "b"}, "login": {"title": "t"}})


class NotifyTest(unittest.TestCase):
    def _ctx(self):
        ctx = Ctx(docs(
            ("a", rec(tags=["write"], touch=["b", "nope"], view={"key": "v"})),
            ("b", rec(view={"key": "other", "data": [{"demand": "a", "as": "rows"}]})),
            ("c", rec(view={"key": "third", "data": [{"demand": "a"}]})),
            ("d", rec(view={"key": "d", "data": [{"demand": "b", "as": "x"}]})),
        ))
        return ctx


class RunTest(unittest.TestCase):
    def setUp(self):
        self.ctx = Ctx(docs(
            ("a", rec(callable=True, do=[{"call": "cap.ok"}])),
            ("b", rec(callable=True, do=[])),
            ("c", rec(callable=False)),
            ("d", rec(enabled=False, callable=True)),
            ("e", rec(callable=True, tags=["write"], touch=["b"],
                      do=[{"call": "cap.bad"}, {"call": "cap.ok"}])),
            ("f", rec(callable=True, do=[{"send": "cap.send"}])),
            ("g", rec(callable=True, do=[{"call": "cap.list"}])),
            ("h", rec(callable=True, do=[{"call": "demand_engine.run",
                                         "with": {"id": {"lit": "a"}, "input": {"lit": {"x": 1}}}}])),
        ))
        self.ctx.api.routes.update({
            "cap.ok": {"ok": True, "v": 1},
            "cap.bad": {"ok": False, "code": "bad_thing", "error": "坏", "status": 409},
            "cap.list": [1, 2],
            "cap.send": {"ok": True},
        })
        self.eng = _engine.Engine(self.ctx)
        self.ctx.demand_engine = self.eng
        # b 需要一页供失效反查
        self.ctx.storage.docs["demands/b.yaml"]["view"] = {"key": "v",
                                                          "data": [{"demand": "b", "as": "x"}]}
        self.eng.reload()

    def test_callable_shapes(self):
        self.assertEqual(self.eng.run_callable("a")["result"], {"ok": True, "v": 1})
        self.assertEqual(self.eng.run_callable("g")["result"], [1, 2])
        self.assertTrue(self.eng.run_callable("g")["ok"])
        self.assertEqual(self.eng.run_callable("b")["code"], "empty")
        self.assertEqual(self.eng.run_callable("d")["code"], "disabled")
        self.assertEqual(self.eng.run_callable("h")["result"]["result"], {"ok": True, "v": 1})

    def test_callable_not_callable_and_missing(self):
        with self.assertRaises(ApiError) as caught:
            self.eng.run_callable("c")
        self.assertEqual(caught.exception.code, "not_callable")
        with self.assertRaises(ApiError) as caught:
            self.eng.run_callable("zzz")
        self.assertEqual(caught.exception.code, "no_demand")

    def test_callable_bad_step_reports_failure_and_notifies(self):
        got = self.eng.run_callable("e")
        self.assertFalse(got["ok"])
        self.assertEqual(got["failed"]["call"], "cap.bad")
        self.assertEqual(got["failed"]["code"], "bad_thing")
        self.assertEqual(self.eng._badge_items[-1]["demand"], "e")

    def test_callable_route_exception_is_recorded(self):
        self.ctx.api.routes["cap.ok"] = ValueError("boom")
        got = self.eng.run_callable("a")
        self.assertFalse(got["ok"])
        self.assertEqual(got["calls"], ["cap.ok"])
        self.assertTrue(got["failed"]["error"].startswith("ValueError"))

    def test_send_only_counts_as_no_call(self):
        got = self.eng.run_callable("f")
        self.assertEqual(got["calls"], ["cap.send"])
        self.assertEqual(got["result"], {"ok": True})

    def test_run_callable_exception_closure(self):
        with self.assertRaises(ApiError) as caught:
            self.eng.run_callable("c")
        self.assertEqual(caught.exception.code, "not_callable")
        self.assertIn("trace.close", [c[1] for c in self.ctx.api.calls])
        close = [c for c in self.ctx.api.calls if c[1] == "trace.close"][-1]
        self.assertEqual(close[2]["status"], "error")
        self.assertEqual(close[2]["code"], "not_callable")

    def test_span_failures_degrade(self):
        self.ctx.api.routes["trace.open"] = RuntimeError("trace down")
        self.ctx.api.routes["trace.close"] = RuntimeError("trace down")
        self.assertEqual(self.eng.run_callable("a")["ok"], True)
        self.assertEqual(self.eng.dispatch("hook.x", {})[0]["demand"], "a")

    def test_dispatch(self):
        got = self.eng.dispatch("hook.x", {"v": 1})
        self.assertEqual(got[0]["demand"], "a")
        self.assertEqual([c for c in self.ctx.api.calls if c[1] == "store.settle"][0][2]["status"], "done")

    def test_dispatch_skip_and_failure(self):
        self.ctx.api.routes["store.claim"] = {"claimed": False, "status": "running", "reused": True}
        got = self.eng.dispatch("hook.x", {"v": 1})
        self.assertTrue(got[0]["skipped"])
        self.assertTrue(got[0]["reused"])
        self.ctx.api.routes["store.claim"] = {"claimed": True}
        self.ctx.api.routes["store.settle"] = RuntimeError("ledger")
        self.ctx.api.routes["cap.ok"] = {"ok": False, "code": "bad"}
        got = self.eng.dispatch("hook.x", None)
        self.assertFalse(got[0]["ok"])
        self.assertEqual(got[0]["code"], "bad")

    def test_dispatch_degraded_and_digest_fallback(self):
        self.ctx.api.routes["store.claim"] = RuntimeError("ledger")
        self.ctx.api.routes["codec.digest"] = RuntimeError("no codec")
        got = self.eng.dispatch("hook.x", {})
        self.assertEqual(got[0]["demand"], "a")

    def test_dispatch_ignores_other_hooks(self):
        got = self.eng.dispatch("hook.other", {})
        self.assertEqual(got, [])

    def test_async_callable_and_dispatch(self):
        async def go():
            self.assertEqual((await self.eng.arun_callable("a"))["ok"], True)
            self.assertEqual((await self.eng.arun_callable("b"))["code"], "empty")
            self.assertEqual((await self.eng.arun_callable("d"))["code"], "disabled")
            got = await self.eng.adispatch("hook.x", {"v": 1})
            self.assertEqual(got[0]["demand"], "a")
            self.assertEqual((await self.eng.arun_callable("e"))["failed"]["code"], "bad_thing")
            await self.eng.arun_callable("f")
            await self.eng.arun_callable("h")
        self.ctx.api.routes["store.claim"] = {"claimed": True}
        asyncio.run(go())

    def test_async_not_callable_missing(self):
        async def go():
            with self.assertRaises(ApiError):
                await self.eng.arun_callable("c")
            with self.assertRaises(ApiError):
                await self.eng.arun_callable("zzz")
        asyncio.run(go())

    def test_async_skip_and_settle_error(self):
        async def go():
            self.ctx.api.routes["store.claim"] = {"claimed": False, "status": "running"}
            got = await self.eng.adispatch("hook.x", {})
            self.assertTrue(got[0]["skipped"])
            self.ctx.api.routes["store.claim"] = {"claimed": True}
            self.ctx.api.routes["store.settle"] = RuntimeError("ledger")
            self.ctx.api.routes["cap.ok"] = {"ok": False, "code": "bad"}
            got = await self.eng.adispatch("hook.x", {})
            self.assertFalse(got[0]["ok"])
        asyncio.run(go())

    def test_async_dispatch_span_error(self):
        self.ctx.api.routes["trace.open"] = RuntimeError("trace down")

        async def boom(_payload=None):
            raise ValueError("x")

        self.ctx.api.routes["store.claim"] = boom
        async def go():
            with self.assertRaises(ValueError):
                await self.eng.adispatch("hook.x", {})
        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()


class TargetedRemainderTest(unittest.TestCase):

    def test_trace_close_failure_is_swallowed(self):
        ctx = Ctx(docs(("a", rec(callable=True))))
        eng = _engine.Engine(ctx)
        ctx.api.routes["trace.open"] = {"span": "s"}
        ctx.api.routes["trace.close"] = RuntimeError("down")
        eng.run_callable("a")
        self.assertEqual([c[1] for c in ctx.api.calls].count("trace.close"), 1)

    def test_dispatch_wrapper_marks_span_error(self):
        ctx = Ctx(docs(("a", rec())))
        eng = _engine.Engine(ctx)
        ctx.api.routes["trace.open"] = {"span": "s"}
        eng._load = lambda: (_ for _ in ()).throw(RuntimeError("load down"))
        with self.assertRaises(RuntimeError):
            eng.dispatch("hook.x", {})
        close = [c for c in ctx.api.calls if c[1] == "trace.close"][-1]
        self.assertEqual(close[2]["status"], "error")
        self.assertEqual(close[2]["code"], "RuntimeError")
