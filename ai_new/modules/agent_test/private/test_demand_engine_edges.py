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
        self.demand_engine = None


def rec(**kw):
    base = {"enabled": True, "on": ["hook.x"], "do": []}
    base.update(kw)
    return base


def docs(*records):
    return {("demands/%s.yaml" % rid): r for rid, r in records}


class RunTest(unittest.TestCase):
    def setUp(self):
        self.ctx = Ctx(docs(
            ("a", rec(callable=True, do=[{"call": "cap.ok"}])),
            ("b", rec(callable=True, do=[])),
            ("c", rec(callable=False)),
            ("d", rec(enabled=False, callable=True)),
            ("e", rec(callable=True, tags=["write"], touch=["b"],
                      do=[{"call": "cap.bad"}, {"call": "cap.ok"}])),
            ("g", rec(callable=True, do=[{"call": "cap.list"}])),
            ("h", rec(callable=True, do=[{"call": "demand_engine.run",
                                         "with": {"id": {"lit": "a"}, "input": {"lit": {"x": 1}}}}])),
        ))
        self.ctx.api.routes.update({
            "cap.ok": {"ok": True, "v": 1},
            "cap.bad": {"ok": False, "code": "bad_thing", "error": "坏", "status": 409},
            "cap.list": [1, 2],
        })
        self.eng = _engine.Engine(self.ctx)
        self.ctx.demand_engine = self.eng
        # b 需要一页供失效反查
        self.ctx.storage.docs["demands/b.yaml"]["view"] = {"key": "v",
                                                          "data": [{"demand": "b", "as": "x"}]}
        self.eng.reload()

    def test_callable_shapes(self):
        plain = self.eng.run_callable("a")
        self.assertEqual(plain["result"], {"ok": True, "v": 1})
        self.assertNotIn("outputs", plain)
        self.assertNotIn("effects", plain)
        listing = self.eng.run_callable("g")
        self.assertEqual(listing["result"], [1, 2])
        self.assertTrue(listing["ok"])
        self.assertEqual(self.eng.run_callable("b")["code"], "empty")
        self.assertEqual(self.eng.run_callable("d")["code"], "disabled")
        self.assertEqual(self.eng.run_callable("h")["result"]["result"], {"ok": True, "v": 1})

    def test_callable_not_callable_and_missing(self):
        for name, code, status in (("c", "not_callable", 400), ("zzz", "no_demand", 404)):
            for asynchronous in (False, True):
                with self.subTest(name=name, asynchronous=asynchronous):
                    with self.assertRaises(ApiError) as caught:
                        if asynchronous:
                            asyncio.run(self.eng.arun_callable(name))
                        else:
                            self.eng.run_callable(name)
                    self.assertEqual((caught.exception.code, caught.exception.status), (code, status))
                    self.assertFalse(self.ctx.api.calls)

    def test_callable_bad_step_reports_failure(self):
        got = self.eng.run_callable("e")
        self.assertFalse(got["ok"])
        self.assertEqual(got["calls"], ["cap.bad"])
        self.assertEqual(got["failed"]["call"], "cap.bad")
        self.assertEqual(got["failed"]["code"], "bad_thing")
        self.assertEqual(got["demand"], "e")

    def test_invalid_statements_keep_prior_receipts_and_stop_without_dispatch(self):
        for index, bad in enumerate((dict(when={"op": "invalid"}), dict(append=""), dict(unknown=True))):
            name = f"broken{index}"
            self.ctx.storage.docs[f"demands/{name}.yaml"] = rec(callable=True, do=[
                {"call": "cap.ok", "as": "before"}, bad, {"call": "cap.list"}])
            for got in (self.eng.run_callable(name), asyncio.run(self.eng.arun_callable(name))):
                self.assertEqual(got["calls"], ["cap.ok"])
                self.assertEqual(got["outputs"]["before"], {"ok": True, "v": 1})
                self.assertFalse(got["ok"])
                self.assertEqual(got["failed"]["code"], "call_error")
                self.assertNotIn("outcome_unknown", got["result"])

    def test_malformed_demand_reports_the_source_and_recovers_after_reload(self):
        self.ctx.storage.docs["demands/invalid.yaml"] = None
        for owner in (self.eng, self.eng.bind_internal()):
            with self.assertRaises(ApiError) as failure:
                owner.run_callable("invalid")
            self.assertEqual(failure.exception.code, "invalid_demand_file")
            self.assertIn("demands/invalid.yaml", str(failure.exception))
        self.assertEqual(self.ctx.api.calls, [])
        self.assertTrue(self.eng.run_callable("a")["ok"])
        self.ctx.storage.docs["demands/invalid.yaml"] = rec(callable=True, do=[{"call": "cap.ok"}])
        self.assertTrue(asyncio.run(self.eng.arun_callable("invalid"))["ok"])

    def test_callable_route_exception_is_recorded(self):
        self.ctx.api.routes["cap.ok"] = ValueError("boom")
        got = self.eng.run_callable("a")
        self.assertFalse(got["ok"])
        self.assertEqual(got["calls"], ["cap.ok"])
        self.assertTrue(got["failed"]["error"].startswith("ValueError"))

    def test_typed_api_errors_reach_both_callers_without_losing_status(self):
        typed = ApiError("Binding mismatch", code="different_owner", status=409)
        ordinary = ValueError("System fault")
        ordinary.code, ordinary.status = typed.code, typed.status
        for exc in (typed, ordinary):
            self.ctx.api.routes["cap.bad"] = exc
            for got in (self.eng.run_callable("e"), asyncio.run(self.eng.arun_callable("e"))):
                self.assertFalse(got["ok"])
                self.assertEqual(got["calls"], ["cap.bad"])
                self.assertEqual(got["failed"]["result"], got["result"])
                if exc is typed:
                    self.assertEqual(got["result"], dict(ok=False, code=typed.code, status=409, error=str(typed)))
                else:
                    self.assertEqual(got["result"]["code"], "call_error")
                    self.assertTrue(got["result"]["outcome_unknown"])
                    self.assertNotIn("status", got["result"])

    def test_async_callable_and_dispatch(self):
        async def go():
            self.assertEqual((await self.eng.arun_callable("a"))["ok"], True)
            self.assertEqual((await self.eng.arun_callable("b"))["code"], "empty")
            self.assertEqual((await self.eng.arun_callable("d"))["code"], "disabled")
            self.assertEqual((await self.eng.arun_callable("e"))["failed"]["code"], "bad_thing")
            nested = await self.eng.arun_callable("h")
            self.assertEqual(nested["result"]["result"], {"ok": True, "v": 1})
        asyncio.run(go())
