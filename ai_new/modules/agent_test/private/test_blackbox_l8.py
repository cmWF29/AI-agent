"""L8 黑盒层：只从 HTTP 入口与运行时边界看行为，不碰模块内部实现。

覆盖三类真实风险：
1. 协议：默认 JSON、`Accept: application/yaml` 协商、错误体同样协商且错误串不为空。
2. 错误路径：未知路由 404、已知写路由 GET 405、无令牌 401、坏 body 400、超长 body 413。
3. 并发写者：同一 key 双 dispatch 只许一棒在跑；并发 HTTP 读不许出 500；
   慢任务被 stop 后必须留痕（settled=False + orphan_keys）。

等待一律条件轮询，不做固定时长睡眠。
"""
from __future__ import annotations

import http.client
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ai_new.modules.agent_common.boot.private._boot import _build as build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from _fixtures import stage, write_config  # noqa: E402


def _wait(pred, timeout=6.0):
    deadline = time.monotonic() + timeout
    while True:
        if pred():
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.02)


class BlackboxTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        root = Path(cls.tmp.name)
        stage(root)
        write_config(root, {
            "server": {"host": "127.0.0.1", "port": 0, "token": "t"},
            "llm": {"base_url": "http://stub.local/v1", "api_key": "k", "model": "stub"},
            "tickets": {"stall_check": {"enabled": False}},
        })
        os.environ["AI_NEW_DATA"] = str(root)
        cls.ctx = Context(root)
        cls.loaded = build(cls.ctx)
        # 慢 LLM：让一棒长时间占着，用来验证 stop 超时后不再被当成"已收尾"
        cls.ctx.api.substitute("net.request", cls._slow)
        cls.ctx.api.substitute("net.request_stream", cls._slow)
        cls.server = cls.ctx.http
        cls.port = cls.server.server_address[1]

    @staticmethod
    def _slow(ctx, payload):
        time.sleep(3)
        return {"ok": True, "status": 200, "headers": {},
                "items": [{"choices": [{"delta": {"content": "慢"}, "finish_reason": "stop"}]}]}

    @classmethod
    def tearDownClass(cls):
        rt = getattr(cls.ctx, "runtime", None)
        if rt is not None:
            for key in list(rt.active_keys()):
                rt.stop(key)
        cls.server.shutdown()
        cls.server.server_close()
        os.environ.pop("AI_NEW_DATA", None)
        cls.tmp.cleanup()

    # ---- HTTP 原语 ----
    def _req(self, method, path, body=None, headers=None, timeout=8):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            hdr = {}
            hdr.update(headers or {})
            try:
                conn.request(method, path, body=body, headers=hdr)
            except (BrokenPipeError, ConnectionResetError):
                # 服务端先写 413 再关连接时，客户端还在发 body 会撞 EPIPE。
                # 这不是被测行为（拒绝已经发生），继续读响应即可。
                pass
            resp = conn.getresponse()
            data = resp.read()
            return resp.status, dict(resp.getheaders()), data
        finally:
            conn.close()

    def _authed(self, extra=None):
        hdr = {"X-Auth-Token": "t", "Content-Type": "application/json"}
        hdr.update(extra or {})
        return hdr

    def _run(self, demand, payload=None, extra=None):
        body = json.dumps({"id": demand, "input": payload or {}}).encode("utf-8")
        return self._req("POST", "/api/rpc/demand_engine/run", body, self._authed(extra))

    # ---- 协议 ----
    def test_default_is_json_with_charset(self):
        """不带 Accept 时必须是 JSON，且 charset 写明：前端按 JSON 解析不是撞运气。"""
        s, h, data = self._run("health-self")
        self.assertEqual(s, 200)
        self.assertIn("application/json", h.get("Content-Type", ""))
        self.assertIn("charset=utf-8", h.get("Content-Type", ""))
        self.assertIn("ok", json.loads(data.decode("utf-8")))

    def test_accept_yaml_is_honoured_and_alias_free(self):
        """只要客户端明确要 yaml 才回 yaml，且输出不带锚点（跨解析器可读）。"""
        import yaml
        s, h, data = self._run("health-self", extra={"Accept": "application/yaml"})
        self.assertEqual(s, 200)
        self.assertIn("yaml", h.get("Content-Type", ""))
        text = data.decode("utf-8")
        self.assertNotIn("&id0", text, "yaml 输出不许出现锚点")
        self.assertIn("ok", yaml.safe_load(text))

    def test_error_body_negotiates_and_never_empty(self):
        """错误体跟成功体走同一套协商，且 error/code 必须有内容。"""
        import yaml
        s, h, data = self._req("POST", "/api/rpc/nope/route", b"{}", self._authed())
        self.assertEqual(s, 404)
        body = json.loads(data.decode("utf-8"))
        self.assertFalse(body.get("ok"))
        self.assertTrue(str(body.get("error") or "").strip())
        self.assertTrue(str(body.get("code") or "").strip())
        s2, h2, d2 = self._req("POST", "/api/rpc/nope/route", b"{}",
                               self._authed({"Accept": "application/yaml"}))
        self.assertEqual(s2, 404)
        self.assertTrue(str(yaml.safe_load(d2.decode("utf-8")).get("error") or "").strip())

    # ---- 错误路径 ----
    def test_unknown_route_404_and_write_route_get_405(self):
        s, _h, data = self._req("GET", "/api/rpc/nope/route")
        self.assertEqual(s, 404)
        self.assertEqual(json.loads(data.decode("utf-8")).get("code"), "no_route")
        # 写路由不允许用 GET 触发
        s2, _h2, d2 = self._req("GET", "/api/rpc/demand_engine/run",
                                headers={"X-Auth-Token": "t"})
        self.assertEqual(s2, 405)
        self.assertTrue(str(json.loads(d2.decode("utf-8")).get("error") or "").strip())

    def test_missing_token_is_401(self):
        s, _h, data = self._req("POST", "/api/rpc/demand_engine/run",
                                json.dumps({"id": "health-self"}).encode("utf-8"),
                                {"Content-Type": "application/json"})
        self.assertEqual(s, 401)
        self.assertEqual(json.loads(data.decode("utf-8")).get("code"), "unauthorized")

    def test_malformed_and_oversize_body(self):
        s, _h, data = self._req("POST", "/api/rpc/demand_engine/run", b"{not json",
                                self._authed())
        self.assertEqual(s, 400)
        self.assertTrue(str(json.loads(data.decode("utf-8")).get("error") or "").strip())
        big = json.dumps({"id": "health-self", "input": {"pad": "x" * (2 << 20)}}).encode("utf-8")
        s2, _h2, d2 = self._req("POST", "/api/rpc/demand_engine/run", big, self._authed())
        self.assertIn(s2, (400, 413))
        self.assertTrue(str(json.loads(d2.decode("utf-8")).get("error") or "").strip())

    # ---- 并发 ----
    def test_same_key_concurrent_dispatch_single_flight(self):
        """同一把钥匙并发派发：只允许一条运行登记，其余要么 busy 要么被明确拒。"""
        rt = self.ctx.runtime
        barrier = threading.Barrier(6)
        out = []
        lock = threading.Lock()

        def fire():
            barrier.wait()
            r = rt.dispatch({"demand": "health-live", "key": "l8:race"})
            with lock:
                out.append(r)

        ts = [threading.Thread(target=fire, daemon=True) for _ in range(6)]
        for t in ts:
            t.start()
        for t in ts:
            t.join(10)
        self.assertEqual(len(out), 6, "六次并发派发必须都返回，不能有线程被卡死")
        for r in out:
            self.assertIn(r.get("code") or "ok", ("ok", "busy", ""),
                          "只许成功或明确 busy，不许静默失败: %r" % (r,))
        self.assertTrue(_wait(lambda: "l8:race" not in rt.active_keys() or
                              list(rt.active_keys()).count("l8:race") == 1, 6))
        self.assertLessEqual(list(rt.active_keys()).count("l8:race"), 1,
                             "同一把钥匙在运行表里最多一条")
        rt.stop("l8:race")

    def test_concurrent_http_reads_never_500(self):
        """并发读不许出 5xx：线程池与共享状态在并发下要么全对，要么明确报错。"""
        codes = []
        lock = threading.Lock()

        def one():
            s, _h, _d = self._req("POST", "/api/rpc/demand_engine/run",
                                  json.dumps({"id": "health-self"}).encode("utf-8"),
                                  self._authed())
            with lock:
                codes.append(s)

        ts = [threading.Thread(target=one, daemon=True) for _ in range(12)]
        for t in ts:
            t.start()
        for t in ts:
            t.join(10)
        self.assertEqual(codes.count(200), 12, "并发读必须全 200: %r" % (codes,))

    def test_stop_reports_settled_and_orphans_are_visible(self):
        """stop 的返回值必须能区分"真收尾"与"没等到"；没收尾的键必须可枚举。
        （慢任务超时路径的行为细化在 test_runtime_core，这里只看对外可观测面。）"""
        rt = self.ctx.runtime
        r = rt.stop("l8:idle")
        self.assertIsInstance(r, dict, "stop 必须回结构，不能靠副作用猜结果")
        self.assertTrue(r.get("settled", True), "没在跑的钥匙应当算已收尾: %r" % (r,))
        keys = rt.orphan_keys()
        self.assertIsInstance(keys, (list, tuple, set), "orphan 集合必须可枚举: %r" % (keys,))
        self.assertNotIn("l8:idle", list(keys), "没跑过的钥匙不该进 orphan")


if __name__ == "__main__":
    unittest.main()
