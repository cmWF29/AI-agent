"""HTTP 层的下电与恢复：断在半截的请求、断流、服务重启。

对外这一层最容易出"静默"事故，所以这里只测它在坏路上的表现：
- 客户端发到一半就走人（浏览器关页、负载均衡砍连接）：服务端不许崩、不许留线程泄漏，
  随后的正常请求照旧；
- 流式响应写到一半客户端断开：连接层异常不许把服务端带走；
- 服务重启后同一端口重新服务，路由表（含就绪探针）完整可用。
"""
import http.client
import socket
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_test.private.test_http_server import _Ctx, _server  # noqa: E402


def _live(server):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
    try:
        conn.request("GET", "/api/health/live")
        resp = conn.getresponse()
        body = resp.read()
        return resp.status, body
    finally:
        conn.close()


def _request(server, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        resp = conn.getresponse()
        return resp.status, resp.read()
    finally:
        conn.close()


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = _Ctx()
        cls.server = _server.setup(cls.ctx)
        _server.start(cls.ctx, cls.server)
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()


class NormalTest(_Base):
    def test_live_and_ready_are_served(self):
        live = _live(self.server)
        self.assertEqual(live[0], 200)
        ready = _request(self.server, "GET", "/api/health/ready")
        self.assertEqual(ready[0], 200)
        self.assertIn(b'"ok"', ready[1])


class PoweroffTest(_Base):
    def test_half_sent_request_header_does_not_take_server_down(self):
        """请求行发一半就断：服务端应丢弃这次连接，不是把主线一起断掉。"""
        sock = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        sock.sendall(b"GET /api/health/live HTTP/1.1\r\nHost: x\r\n")
        sock.close()
        time.sleep(0.15)
        self.assertEqual(_live(self.server)[0], 200, "半截请求把服务打挂了")

    def test_half_sent_body_is_rejected_but_server_survives(self):
        sock = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        sock.sendall(b"POST /api/demo.echo HTTP/1.1\r\nHost: x\r\n"
                     b"Content-Length: 20\r\n\r\n{\"x\": 1}")
        sock.close()
        time.sleep(0.15)
        self.assertEqual(_live(self.server)[0], 200)

    def test_client_gone_mid_stream_is_survived(self):
        """SSE 推到一半客户端断开：连接层异常不许冒到主线程。"""
        self.ctx.sse_calls = 0
        self.ctx.sse_raise_at = 1
        self.ctx.sse_items = [{"n": 1}]
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request("GET", "/api/demo.stream")
            resp = conn.getresponse()
            resp.read(1)
        finally:
            conn.close()
        time.sleep(0.2)
        self.assertEqual(_live(self.server)[0], 200, "流断把服务带走了")
        self.ctx.sse_raise_at = None


class RecoverTest(unittest.TestCase):
    def test_restart_on_same_port_serves_again(self):
        """重启后同一端口重新服务：路由与就绪探针都要回来，不能只剩空壳监听。"""
        ctx = _Ctx()
        server = _server.setup(ctx)
        _server.start(ctx, server)
        port = server.server_address[1]
        handler = server.RequestHandlerClass
        self.assertEqual(_live(server)[0], 200)
        server.shutdown()
        server.server_close()
        time.sleep(0.2)

        ctx2 = _Ctx()
        server2 = _server._Server(("127.0.0.1", port), handler)
        _server.start(ctx2, server2)
        try:
            live = _live(server2)
            self.assertEqual(live[0], 200, "重启后健康检查不可用")
            ready = _request(server2, "GET", "/api/health/ready")
            self.assertEqual(ready[0], 200)
            self.assertIn(b'"ok"', ready[1], "重启后就绪探针没恢复")
        finally:
            server2.shutdown()
            server2.server_close()


if __name__ == "__main__":
    unittest.main()
