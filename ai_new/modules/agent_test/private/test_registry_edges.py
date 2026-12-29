"""Exercise local registration, authorization and sync and async caller scopes."""
from __future__ import annotations

import asyncio
import threading
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common.api.private import _registry as r  # noqa: E402


from ai_new.modules.agent_common.api.private._errors import ApiError


class Md:
    def __init__(self, files):
        self.files = files

    def exists(self, name):
        return name in self.files

    def read_text(self, name):
        return self.files[name]


class Storage:
    def __init__(self, files):
        self.files = files

    def own(self, path):
        return Md(self.files.get(Path(path).name, {}))


class BoomMd:
    def exists(self, name):
        raise ValueError("read")


class BoomStorage:
    def __init__(self, own=False):
        self._own = own

    def own(self, path):
        if self._own:
            raise ValueError("own")
        return BoomMd()


class Codec:
    def __init__(self, value=None, fail=False):
        self.value = value or {}
        self.fail = fail

    def yaml_decode(self, text):
        if self.fail:
            raise ValueError("yaml")
        return {"value": self.value}


class Ctx:
    def __init__(self):
        self.cfg = {"runtime": {"api_workers": "bad"}, "api": {}}
        self.loaded = {}
        self.storage = Storage({})
        self.codec = Codec({"platform_callers": {"boot": {"reason": "Local test setup"}}})
        self.ApiError = ApiError


def module(name, file):
    return types.SimpleNamespace(__name__=name, __file__=file)


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.ctx = Ctx()
        self.reg = r.Registry(self.ctx)

    def tearDown(self):
        if loop := self.reg._loop:
            async def owner():
                return threading.current_thread()

            worker = asyncio.run_coroutine_threadsafe(owner(), loop).result()
            loop.call_soon_threadsafe(loop.stop)
            worker.join()
            loop.close()
        if self.reg._sync_pool:
            self.reg._sync_pool.shutdown()

    def test_cfg_and_loop_and_adapt(self):
        self.assertEqual(self.reg._cfg_int("api_workers", 1), 1)
        self.assertEqual(self.reg._cfg_str("api", "x", "d"), "d")
        self.ctx.cfg["api"]["x"] = "v"
        self.assertEqual(self.reg._cfg_str("api", "x", "d"), "v")
        loop = self.reg._ensure_loop()
        self.assertIs(loop, self.reg._ensure_loop())

        class Locker:
            def __enter__(self):
                self.reg._loop = "raced"
                return self

            def __exit__(self, *a):
                return False

        fake = Locker()
        fake.reg = self.reg
        with mock.patch.object(self.reg, "_loop", None), mock.patch.object(self.reg, "_loop_lock", fake):
            self.assertEqual(self.reg._ensure_loop(), "raced")
        one = self.reg._adapt(lambda p: p)
        two = self.reg._adapt(lambda c, p: p)
        self.assertEqual(one(None, {"a": 1}), {"a": 1})
        self.assertEqual(two(None, {"a": 1}), {"a": 1})

    def test_register_and_substitute(self):
        self.reg.register("a.b", lambda c, p: p, module="a")
        with self.assertRaises(ValueError):
            self.reg.register("a.b", lambda c, p: p)
        with self.assertRaises(ValueError):
            self.reg.substitute("x", lambda c, p: p)
        self.reg.substitute("a.b", lambda c, p: 1)
        self.assertEqual(self.reg.route("a.b")["fn"](None, {}), 1)
        self.assertIsNone(self.reg.route("none"))

    def test_routes_and_contracts(self):
        self.reg.register("a.b", lambda c, p: p, internal=True)
        self.reg.register("a.c", lambda c, p: p)
        self.ctx.storage = Storage({"api.py": {"api.yaml": "routes: {}"}})
        self.ctx.loaded = {"a": module("a", "/x/modules/a/api.py")}
        with mock.patch.object(self.ctx, "codec", Codec({"routes": {"a.c": {"in": {"x": {}}}}})):
            rows = self.reg.routes()
        self.assertEqual(rows[0]["in"], ["x"])
        self.assertEqual(len(rows), 1)
        self.reg._contracts = None
        with mock.patch.object(self.ctx, "storage", BoomStorage(own=True)):
            self.assertEqual(self.reg._load_contracts(), {})
        with mock.patch.object(self.ctx, "storage", BoomStorage()):
            self.assertEqual(self.reg._load_contracts(), {})
        self.reg._contracts = None
        self.ctx.loaded = {"a": module("a", "/x/modules/a/api.py")}
        self.ctx.storage = Storage({"api.py": {}})
        self.assertEqual(self.reg._load_contracts(), {})
        self.ctx.storage = Storage({"api.py": {"api.yaml": "routes: {a.c: {}}"}})
        with mock.patch.object(self.ctx, "codec", Codec({"routes": {"a.c": {}}})):
            self.assertEqual(self.reg._load_contracts(), {"a.c": {}})
        self.reg._contracts = None
        self.ctx.loaded = {}
        self.assertEqual(self.reg._load_contracts(), {})

    def test_structure_boundaries(self):
        from ai_new.modules.agent_common.api.private._structures import Structures
        self.reg.register("a.sync", lambda p: {"id": p.id})
        self.reg.register("a.async", self._async_fn)
        spec = {"in": {"id": "int", "text": "str?"}, "out": {"id": "int"}}
        self.reg.structures = Structures({"structures": {}}, {k: spec for k in self.reg._routes})
        self.assertEqual(self.reg.call("a.sync", {"id": 5}), {"id": 5})
        for bad in ({}, {"id": True}, {"id": 5, "typo": 1}, {"id": "private-value"}):
            with self.assertRaisesRegex(ApiError, "a.sync.in") as caught:
                self.reg.call("a.sync", bad)
            self.assertNotIn("private-value", str(caught.exception))
        with self.assertRaisesRegex(ApiError, "a.async.out"):
            asyncio.run(self.reg.acall("a.async", {"id": 1, "text": "extra"}))
        self.reg.substitute("a.sync", lambda p: {"id": p.get("typo")})
        with self.assertRaisesRegex(ApiError, "typo"):
            self.reg.call("a.sync", {"id": 1})
        self.reg.substitute("a.sync", lambda p: {"id": "wrong"})
        with self.assertRaisesRegex(ApiError, "a.sync.out.id"):
            self.reg.call("a.sync", {"id": 1})

    def test_ticket_and_journal_routes_reject_undeclared_fields(self):
        import yaml
        from ai_new.modules.agent_common.api.private._structures import Structures

        modules = Path(__file__).resolve().parents[2]
        routes = yaml.safe_load((modules / "agent/tickets/data/api.yaml").read_bytes())["routes"]
        schema = Structures(yaml.safe_load((modules / "agent_common/api/data/structures.yaml").read_bytes()), routes)
        ticket = dict(id="T", project="P", pm="S", status="running", title="Work",
                      created=1, updated=1, history=[], meta={})
        journal = dict(id="S", ticket="T", project="P", kind="ticket", status="queued", messages=[],
                       meta=dict(todo_owner=True, request="Work", llm_profile="default"))
        for record in (ticket, journal):
            route = "tickets.apply_freeze"
            request = dict(project=ticket["project"], ticket=ticket["id"], rec=record, frozen=True, now="now")
            if record is journal:
                request["session"] = journal["id"]
            with self.assertRaisesRegex(ApiError, "tickets.apply_freeze.in.project"):
                schema.request(route, {k: v for k, v in request.items() if k != "project"})
            self.assertEqual(schema.request(route, request)["rec"], record)
            self.assertEqual(schema.response(route, request, record), record)
            for bad in (dict(record, unexpected="secret"), dict(record, meta=dict(record["meta"], unexpected="secret")),
                        dict(record, meta=dict(record["meta"], llm_profile=1)), dict(record, meta={"before_done": 1})):
                with self.subTest(owner=record["id"], field=list(bad["meta"])):
                    with self.assertRaisesRegex(ApiError, "tickets.apply_freeze.in.rec") as caught:
                        schema.request(route, dict(request, rec=bad))
                    self.assertNotIn("secret", str(caught.exception))
                    with self.assertRaisesRegex(ApiError, "tickets.apply_freeze.out"):
                        schema.response(route, request, bad)

    def test_group_implicit_and_internal_calls(self):
        self.ctx.loaded = {"a": module("a", "/x/modules/agent/a.py"),
                           "z": module("z", "/x/modules/z"),
                           "p": module("p", "/x/modules/agent_common/p.py")}
        self.assertEqual(self.reg._group_of("a"), "agent")
        self.assertEqual(self.reg._group_of("p"), "agent_common")
        self.assertEqual(self.reg._group_of("none"), "")
        self.ctx.loaded["z"] = module("z", "/x/modules/z")
        self.assertEqual(self.reg._group_of("z"), "")
        token = r._SCOPE.set("a")
        self.assertEqual(self.reg._implicit_caller(), "module:a")
        r._SCOPE.set("p")
        self.assertEqual(self.reg._implicit_caller(), "platform:p")
        r._SCOPE.reset(token)
        self.assertEqual(self.reg._implicit_caller(), "platform:boot")

        self.ctx.storage = Storage({"api.py": {"internal-calls.yaml":
                                               "calls:\n- caller: a\n  targets: [b.c]"}})
        self.ctx.codec = Codec({"calls": [{"caller": "a", "targets": ["b.c"]}]})
        self.assertEqual(self.reg._internal_calls(), {"a": ("b.c",)})
        with mock.patch.object(self.ctx, "storage", BoomStorage(own=True)):
            self.assertEqual(self.reg._internal_calls(), {"a": ("b.c",)})
        self.reg._calls = None
        with mock.patch.object(self.ctx, "storage", BoomStorage(own=True)):
            self.assertEqual(self.reg._internal_calls(), {})
        self.reg._calls = None
        self.ctx.loaded = {}
        self.assertEqual(self.reg._internal_calls(), {"a": ("b.c",)})

    def test_authorize(self):
        for caller in ("demand_engine", "boot", "platform:boot"):
            self.reg._authorize("a.b", caller)
        self.reg._authorize("a.b", "module:a")
        self.reg._authorize("a.b", "module:agent_test")
        self.reg._authorize("config.x", "module:a")
        self.reg._internal_calls = lambda: {"a": ("b.c",)}
        self.reg._authorize("b.c", "module:a")
        self.ctx.cfg["api"]["internal_call_mode"] = "enforce"
        with self.assertRaises(ApiError):
            self.reg._authorize("c.d", "module:a")
        self.ctx.cfg["api"]["internal_call_mode"] = "warn"
        self.reg._authorize("c.d", "module:a")
        self.assertEqual(self.reg.violations()[-1]["route"], "c.d")
        self.reg._violations = [{"i": 0}] * r.policy.engine.violations
        self.reg._authorize("c.d", "module:a")
        self.assertEqual(len(self.reg.violations()), r.policy.engine.violations)
        with self.assertRaises(ApiError):
            self.reg._authorize("a.b", "weird")

    def test_http_and_platform_require_explicit_authorization_even_when_tables_are_unavailable(self):
        self.ctx.codec = Codec({"routes": {"a.b": {"caller": "http-frontend"}},
                                "platform_callers": {"registered": {"reason": "Test"}}})
        for caller in ("platform:http", "platform:registered"):
            self.reg._authorize("a.b", caller)
        with self.assertRaises(ApiError):
            self.reg._authorize("a.b", "platform:unregistered")
        self.ctx.loaded["extra"] = module("extra", "/x/modules/extra/api.py")
        self.ctx.storage = BoomStorage()
        for caller in ("platform:http", "platform:registered"):
            with self.assertRaises(ApiError):
                self.reg._authorize("a.b", caller)

    def test_sync_scope_is_reset_on_failure(self):
        before = self.reg._implicit_caller()

        def fail(ctx, payload):
            self.assertNotEqual(self.reg._implicit_caller(), before)
            raise ValueError("failed")

        with self.assertRaises(ValueError):
            self.reg._scoped({"owner": "a", "fn": fail}, None, {})
        self.assertEqual(self.reg._implicit_caller(), before)

    def test_async_scoped(self):
        async def ok(c, p):
            self.assertEqual(self.reg._implicit_caller(), "module:a")
            return p

        async def bad(c, p):
            self.assertEqual(self.reg._implicit_caller(), "module:a")
            raise ValueError("x")

        async def exercise():
            before = self.reg._implicit_caller()
            for handler in (ok, lambda c, p: p):
                result = await self.reg._ascoped({"owner": "a", "fn": handler}, None, {"x": 1})
                self.assertEqual(result, {"x": 1})
                self.assertEqual(self.reg._implicit_caller(), before)
            with self.assertRaisesRegex(ValueError, "x"):
                await self.reg._ascoped({"owner": "a", "fn": bad}, None, {})
            self.assertEqual(self.reg._implicit_caller(), before)

        asyncio.run(exercise())

    def test_call_paths(self):
        self.reg.register("a.sync", lambda c, p: p, module="a")
        self.reg.register("a.async", self._async_fn, module="a")
        self.assertEqual(self.reg.call("a.sync", {"x": 1}, direct=True), {"x": 1})
        self.assertEqual(self.reg.call("a.sync", {"x": 1}), {"x": 1})
        self.assertEqual(self.reg.call("a.async", {"x": 2}), {"x": 2})
        self.assertEqual(self.reg.call("a.async", {"x": 1}), {"x": 1})
        with self.assertRaises(ApiError):
            self.reg.call("none", {})

    def test_acall(self):
        self.reg.register("a.sync", lambda c, p: (threading.current_thread(), p), module="a")
        self.reg.register("a.async", self._async_fn, module="a")
        direct, first = asyncio.run(self.reg.acall("a.sync", {"x": 1}, direct=True))
        worker, second = asyncio.run(self.reg.acall("a.sync", {"x": 2}))
        self.assertIs(direct, threading.current_thread())
        self.assertIsNot(worker, direct)
        self.assertEqual((first, second), ({"x": 1}, {"x": 2}))
        self.assertEqual(asyncio.run(self.reg.acall("a.async", {"x": 1})), {"x": 1})

    async def _async_fn(self, c, p):
        return p


if __name__ == "__main__":
    unittest.main()
