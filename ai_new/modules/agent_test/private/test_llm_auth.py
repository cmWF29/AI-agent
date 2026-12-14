"""Test LLM routes, the authentication gate, login and throttling."""
import asyncio
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from unittest import mock

from ai_new.modules.agent_common import llm
from ai_new.modules.agent_common.llm.private import _client
from ai_new.modules.agent import auth


class ApiError(Exception):
    def __init__(self, msg, code="bad", status=400):
        super().__init__(msg)
        self.message = msg
        self.code = code
        self.status = status


class Ctx:
    ApiError = ApiError

    def __init__(self):
        self.cfg = {"llm": {"base_url": "http://x", "api_key": "k", "model": "m"},
                    "server": {"auth": {"enabled": False}}}
        self.clock = mock.Mock()
        self.clock.now.return_value = {"ts": 10}
        self.api = mock.Mock()
        self.api.call = self._call
        self.api.acall = self._acall
        self.api.register = mock.Mock()
        self.routes = {}
        self.throttle = {}
        self.cas_seq = []
        self.store_exc = False
        self.runtime = mock.Mock()
        self.runtime.active_keys.return_value = []

    def _call(self, name, payload=None, caller=None):
        p = payload or {}
        fn = self.routes.get(name)
        if fn:
            return fn(p)
        if name == "config.get":
            if p.get("key") == "server.auth":
                return {"value": self.cfg["server"].get("auth") or {}}
            if p.get("key") == "auth.paths":
                return {"value": {"session": "auth/{token}.yaml"}}
            if p.get("key") == "logs.paths":
                return {"value": {"tool": "projects/{project}/logs/{fid}.txt"}}
            if p.get("key") == "sessions.context.tool_output_chars":
                return {"value": 10}
            if p.get("key") == "sessions.react_cap":
                return {"value": 0}
            return {"value": None}
        if name == "codec.digest":
            return {"hex": "d"}
        if name == "llm.encode":
            return llm._route_encode(self, p)
        if name == "clock.now":
            return {"ts": 10}
        if name == "auth.session_valid":
            return {"valid": True, "username": "u"}
        if name == "auth.session_path":
            return {"path": "auth/t.yaml"}
        if name == "auth.login":
            return {}
        if name == "llm.decode_sse":
            return {"ok": True, "content": "", "tool_calls": None}
        if name == "codec.json_encode":
            return {"ok": True, "text": json.dumps(p.get("value"))}
        if name == "codec.json_decode":
            try:
                return {"ok": True, "value": json.loads(p.get("text") or "null")}
            except ValueError:
                return {"ok": False}
        if name == "codec.nonce":
            return {"token": "tok"}
        if name == "store.read":
            if self.store_exc:
                raise RuntimeError("x")
            if p.get("path") == "login-throttle.json":
                return {"value": self.throttle}
            return {"exists": True, "value": {"token": "t", "username": "u",
                                              "issued": 0, "expires": 100}}
        if name == "store.cas":
            if self.cas_seq:
                return self.cas_seq.pop(0)
            return {"ok": True}
        if name in ("auth.build_session", "auth.session_view"):
            return {"token": "t", "username": "u", "ttl": 1}
        if name == "auth.credentials_ok":
            return {"ok": False}
        raise AssertionError(name)

    async def _acall(self, name, payload=None, caller=None):
        p = payload or {}
        if name == "net.request_stream":
            return self.routes.get("net", lambda x: {"ok": True, "items": []})(p)
        if name == "net.request":
            return self.routes.get("net", lambda x: {"ok": True, "text": ""})(p)
        raise AssertionError(name)


class LlmTest(unittest.TestCase):
    def ctx(self):
        return Ctx()

    def test_encode(self):
        ctx = self.ctx()
        self.assertTrue(llm.setup(ctx))
        out = llm._route_encode(ctx, {"base_url": "http://x", "stream": True,
                                      "messages": [{"role": "user", "content": "a"}],
                                      "tools": [], "temperature": 0.2})
        self.assertTrue(out["ok"])
        self.assertTrue(out["payload"]["stream"])
        with mock.patch.object(llm._client, "encode", side_effect=ApiError("bad")):
            self.assertEqual(llm._route_encode(ctx, {})["code"], "bad")
        self.assertEqual(llm._route_decode_sse(ctx, {})["tool_calls"], None)
        self.assertEqual(llm.encode(ctx, base_url="http://x")["ok"], True)
        self.assertTrue(llm.decode(ctx, {})["ok"] is False)
        self.assertTrue(llm.decode_sse(ctx, [])["ok"])

    def test_encode_call_fail_wire(self):
        ctx = self.ctx()
        enc = llm._encode_call(ctx, {"base_url": "http://y", "tools": [],
                                     "tool_choice": "auto", "temperature": 1}, False)
        self.assertEqual(enc["url"], "http://y/chat/completions")
        self.assertFalse(enc["payload"]["stream"])
        ctx.cfg["llm"] = {}
        enc = llm._encode_call(ctx, {}, True)
        self.assertEqual(enc["code"], "llm_not_configured")
        self.assertEqual(llm._fail(ctx, {"error": "{\"error\":{\"code\":\"up\"}}",
                                         "code": "n"})["code"], "up")
        self.assertEqual(llm._fail(ctx, {"error": "[1]", "code": "n"})["code"], "n")
        self.assertEqual(llm._fail(ctx, {"error": "x"})["code"], "net_error")
        self.assertEqual(llm._fail(ctx, {})["error"], None)
        wire = llm._wire(ctx, {"url": "u", "headers": {"Authorization": "x"},
                               "payload": {"model": "m"}},
                         {"error": "e"}, {"text": "b"}, True)
        self.assertEqual(wire["headers"]["Authorization"], "***")
        self.assertEqual(wire["response"], "e")

    def test_chat(self):
        ctx = self.ctx()
        ctx.routes["llm.encode"] = lambda p: {"ok": False, "code": "x"}
        self.assertEqual(asyncio.run(llm._route_chat(ctx, {}))["code"], "x")
        ctx.routes["llm.encode"] = lambda p: {"ok": True, "url": "u", "headers": {},
                                               "payload": {}}
        ctx.routes["net"] = lambda p: {"ok": False, "code": "net", "error": "e"}
        out = asyncio.run(llm._route_chat(ctx, {"cancel": {"id": "c"}}))
        self.assertEqual(out["code"], "net")
        self.assertIn("wire", out)
        ctx.routes["net"] = lambda p: {"ok": True, "items": [{"a": 1}]}
        ctx.routes["llm.decode_sse"] = lambda p: {"ok": True}
        out = asyncio.run(llm._route_chat(ctx, {}))
        self.assertTrue(out["ok"])
        self.assertIn("wire", out)
        ctx.routes["llm.decode_sse"] = lambda p: "x"
        self.assertEqual(asyncio.run(llm._route_chat(ctx, {})), "x")

    def test_timeout_from_config_and_payload_wins(self):
        """Caller timeout takes precedence, then llm.timeout, then the default."""
        ctx = self.ctx()
        ctx.routes["llm.encode"] = lambda p: {"ok": True, "url": "u", "headers": {},
                                               "payload": {}}
        seen = {}

        def net(p):
            seen["timeout"] = p.get("timeout")
            return {"ok": True, "items": []}
        ctx.routes["net"] = net
        ctx.cfg["llm"]["timeout"] = 7
        asyncio.run(llm._route_chat(ctx, {}))
        self.assertEqual(seen["timeout"], 7)
        asyncio.run(llm._route_chat(ctx, {"timeout": 2}))
        self.assertEqual(seen["timeout"], 2)
        asyncio.run(llm._route_chat(ctx, {"timeout": ""}))
        self.assertEqual(seen["timeout"], 7)
        ctx.cfg["llm"].pop("timeout")
        asyncio.run(llm._route_chat(ctx, {"timeout": ""}))
        self.assertIsNone(seen["timeout"])
        ctx.cfg["llm"]["timeout"] = 5
        ctx.routes["codec.sse_decode"] = lambda p: {"ok": True, "items": []}
        asyncio.run(llm._route_chat_stream(ctx, {}))
        self.assertEqual(seen["timeout"], 5)
        self.assertEqual(llm._limit(ctx, {"timeout": 3}), 3)

    def test_chat_stream(self):
        ctx = self.ctx()
        ctx.routes["llm.encode"] = lambda p: {"ok": False, "code": "enc"}
        self.assertEqual(asyncio.run(llm._route_chat_stream(ctx, {}))["code"], "enc")
        ctx.routes["llm.encode"] = lambda p: {"ok": True, "url": "u", "headers": {},
                                               "payload": {}}
        ctx.routes["net"] = lambda p: {"ok": False, "error": "e"}
        out = asyncio.run(llm._route_chat_stream(ctx, {}))
        self.assertEqual(out["code"], "net_error")
        self.assertEqual(out["wire"]["response"], "e")
        ctx.routes["net"] = lambda p: {"ok": True, "text": "data: {}"}
        ctx.routes["codec.sse_decode"] = lambda p: {"ok": False, "code": "s"}
        self.assertEqual(asyncio.run(llm._route_chat_stream(ctx, {}))["code"], "s")
        ctx.routes["codec.sse_decode"] = lambda p: {"ok": True, "items": []}
        ctx.routes["llm.decode_sse"] = lambda p: "x"
        self.assertEqual(asyncio.run(llm._route_chat_stream(ctx, {})), "x")
        ctx.routes["llm.decode_sse"] = lambda p: {"ok": True}
        self.assertIn("wire", asyncio.run(llm._route_chat_stream(ctx, {})))


class AuthTest(unittest.TestCase):
    def ctx(self, **cfg):
        c = Ctx()
        c.cfg["server"] = cfg.get("server") or cfg or {"auth": {"enabled": False}}
        return c

    def handlers(self, ctx):
        auth.setup(ctx)
        return {call.args[0]: call.args[1] for call in ctx.api.register.call_args_list}

    def test_setup_status_verify(self):
        ctx = self.ctx(server={"auth": {"enabled": False}, "token": ""})
        with mock.patch.object(auth, "_default_warning", side_effect=RuntimeError("x")):
            self.handlers(ctx)
        hs = self.handlers(ctx)
        self.assertTrue(hs["auth.verify"](ctx, {}).get("allow"))
        self.assertEqual(hs["auth.status"](ctx, {})["warning"], "")
        ctx.cfg["server"] = {"token": "legacy"}
        self.assertEqual(hs["auth.verify"](ctx, {"token": "legacy"})["mode"], "legacy")
        self.assertEqual(hs["auth.verify"](ctx, {"token": "x"})["reason"], "unauthorized")
        ctx.cfg["server"] = {"auth": {"enabled": True}}
        self.assertEqual(hs["auth.verify"](ctx, {"token": "../x"})["reason"], "unauthorized")
        ctx.cfg["auth_paths"] = {"session": ""}
        ctx.routes["config.get"] = lambda p: ({"value": ""} if p.get("key") == "auth.paths"
                                               else {"value": ctx.cfg["server"].get("auth")})
        self.assertEqual(hs["auth.verify"](ctx, {"token": "ok"})["reason"], "unauthorized")
        ctx.routes["config.get"] = lambda p: ({"value": {"session": "auth/{token}.yaml"}}
                                               if p.get("key") == "auth.paths"
                                               else {"value": ctx.cfg["server"].get("auth")})
        ctx.store_exc = True
        self.assertEqual(hs["auth.verify"](ctx, {"token": "ok"})["reason"], "unauthorized")
        ctx.store_exc = False
        hs2 = self.handlers(ctx)
        self.assertEqual(hs2["auth.verify"](ctx, {"token": "ok"})["allow"], True)
        ctx.routes["store.read"] = lambda p: {"exists": True, "value": {"token": "t"}}
        hs3 = self.handlers(ctx)
        self.assertEqual(hs3["auth.verify"](ctx, {"token": "ok"})["allow"], False)
        ctx.routes["auth.build_session"] = lambda p: {"token": "t"}
        ctx.routes["auth.session_view"] = lambda p: {"token": "t"}
        hs4 = self.handlers(ctx)
        ctx.cfg["server"] = {"auth": {"enabled": True, "username": "u"}}
        self.assertTrue(hs4["auth.status"](ctx, {})["enabled"])
        ctx.cfg["server"] = {"auth": {"enabled": True}}
        with mock.patch.object(auth, "_default_warning", side_effect=RuntimeError("x")):
            self.assertFalse(hs4["auth.status"](ctx, {})["default_password"])
        with mock.patch.object(auth, "_default_warning",
                               return_value={"default": True, "reason": "empty"}):
            self.assertTrue(hs4["auth.status"](ctx, {})["default_password"])
        self.assertEqual(hs4["auth.session_path"](ctx, {"token": "t"})["path"],
                         "auth/t.yaml")
        self.assertEqual(hs4["auth.session_path"](
            ctx, {"token": "t", "paths": {"session": "x/{token}.yaml"}})["path"],
            "x/t.yaml")
        ctx.routes["store.read"] = lambda p: {"exists": False, "value": None}
        self.assertEqual(hs4["auth.verify"](ctx, {"token": "ok"})["reason"], "unauthorized")

    def test_throttle(self):
        ctx = self.ctx(server={"auth": {"login_guard": {"enabled": True}}})
        ctx.throttle = {"a": {"failures": 0, "last": 0}}
        self.assertEqual(auth._throttle_mutate(ctx, [], True)["entries"], ctx.throttle)
        out = auth._throttle_mutate(ctx, ["k"], False)
        self.assertTrue(out["entries"])
        ctx.throttle = {"k": {"failures": 5, "last": 10}}
        ctx.cas_seq = [{"ok": False, "conflict": True}, {"ok": True}]
        self.assertNotIn("error", auth._throttle_mutate(ctx, ["k"], False))
        ctx.cas_seq = [{"ok": False, "code": "bad"}]
        self.assertEqual(auth._throttle_mutate(ctx, ["k"], False)["error"], "bad")
        ctx.cas_seq = [{"ok": False, "conflict": True}] * 8
        self.assertEqual(auth._throttle_mutate(ctx, ["k"], False)["error"],
                         "guard_conflict_exhausted")
        ctx.throttle = []
        self.assertEqual(auth._throttle_read(ctx), {})
        self.assertFalse(auth._guard_cfg(ctx)["enabled"] is False)

    def test_login_change(self):
        ctx = self.ctx(server={"auth": {"enabled": True,
                                             "login_guard": {"enabled": False},
                                             "salt": "s", "username": "u",
                                             "password_hash": "h", "ttl": "x"}})
        hs = self.handlers(ctx)
        ctx.cfg["server"]["auth"]["login_guard"] = {"enabled": True}
        with mock.patch.object(auth._pure, "throttle_check",
                               return_value={"blocked": True, "retry_after": 1}):
            self.assertEqual(auth._route_login(ctx, {})["code"], "too_many_attempts")
        ctx.cfg["server"]["auth"]["login_guard"] = {"enabled": False}
        ctx.routes["auth.credentials_ok"] = lambda p: {"ok": False}
        self.assertEqual(auth._route_login(ctx, {})["code"], "bad_credentials")
        ctx.cfg["server"]["auth"]["login_guard"] = {"enabled": True}
        with mock.patch.object(auth, "_throttle_mutate",
                               return_value={"error": "e"}):
            self.assertEqual(auth._route_login(ctx, {})["code"], "login_guard_unavailable")
        with mock.patch.object(auth, "_throttle_mutate",
                               return_value={"blocked": True, "retry_after": 2}):
            self.assertEqual(auth._route_login(ctx, {})["retry_after"], 2)
        ctx.cfg["server"]["auth"]["login_guard"] = {"enabled": False}
        ctx.routes["auth.credentials_ok"] = lambda p: {"ok": True}
        out = auth._route_login(ctx, {})
        self.assertEqual(out["token"], "t")
        ctx.cfg["server"]["auth"]["ttl"] = 100
        self.assertEqual(auth._route_login(ctx, {})["token"], "t")
        ctx.cfg["server"]["auth"]["ttl"] = "x"
        self.assertEqual(out["effects"][0]["path"], "auth/t.yaml")
        ctx.cfg["server"]["auth"]["login_guard"] = {"enabled": True}
        with mock.patch.object(auth, "_throttle_mutate", return_value={"error": "e"}):
            self.assertEqual(auth._route_login(ctx, {})["code"],
                             "login_guard_unavailable")
        ctx.cfg["server"]["auth"]["login_guard"] = {"enabled": False}
        ctx.routes["config.set_value"] = lambda p: {"value": 1}
        ctx.routes["auth.password_check"] = lambda p: {"ok": False, "code": "c",
                                                        "error": "e"}
        self.assertEqual(auth._route_change_password(ctx, {})["code"], "c")
        ctx.routes["auth.password_check"] = lambda p: {"ok": True}
        self.assertEqual(auth._route_change_password(ctx, {})["username"], "u")
        self.assertEqual(auth._too_many(1)["message"], "登录失败次数过多，请 1 分钟后再试")


if __name__ == "__main__":
    unittest.main()
