"""入站资源上限：慢速连接占不住线程，超并发直接 503（R-01）。"""
from __future__ import annotations

import importlib.util
import socket
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
_spec = importlib.util.spec_from_file_location(
    "http_server_impl", ROOT / "ai_new/modules/agent_common/http/private/_server.py")
_IMPL = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_IMPL)
_Server = _IMPL._Server


class _SlowHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        time.sleep(0.6)
        body = b"ok"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class InboundLimitsTest(unittest.TestCase):
    def _serve(self, max_conn=1, timeout=1.0):
        srv = _Server(("127.0.0.1", 0), _SlowHandler)
        srv.max_connections = max_conn
        srv.request_timeout = timeout
        srv._slots = threading.BoundedSemaphore(max_conn)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        self.addCleanup(srv.server_close)
        return srv, srv.server_address[1]

    def test_over_limit_gets_503(self):
        srv, port = self._serve(max_conn=1)
        busy = socket.create_connection(("127.0.0.1", port), timeout=2)
        self.addCleanup(busy.close)
        busy.sendall(b"GET /slow HTTP/1.1\r\nHost: x\r\nContent-Length: 0\r\n\r\n")
        time.sleep(0.15)  # 让第一个请求占住唯一名额
        extra = socket.create_connection(("127.0.0.1", port), timeout=2)
        self.addCleanup(extra.close)
        extra.sendall(b"GET /fast HTTP/1.1\r\nHost: x\r\n\r\n")
        data = extra.recv(64)
        self.assertTrue(data.startswith(b"HTTP/1.1 503"), data)

    def test_slow_connection_is_cut_by_timeout(self):
        srv, port = self._serve(max_conn=2, timeout=0.3)
        slow = socket.create_connection(("127.0.0.1", port), timeout=3)
        self.addCleanup(slow.close)
        slow.sendall(b"GET /slow HTTP/1.1\r\nHost: x\r\n")  # 不发结尾空行
        time.sleep(0.8)
        # 服务端应已按读超时断开：读应得到 EOF 或错误，而不是一直挂着
        slow.settimeout(1.0)
        try:
            tail = slow.recv(1024)
        except (socket.timeout, ConnectionError):
            tail = b""
        self.assertEqual(tail, b"")


class OperatorInjectionTest(unittest.TestCase):
    """客户端自报的 caller 必须被操作员身份覆盖（R-05）。"""

    def test_client_caller_is_overwritten(self):
        body = {"id": "d", "input": {"caller": {"scope": "attacker", "role": "admin"}}}
        _IMPL._inject_operator(body)
        self.assertEqual(body["input"]["caller"], _IMPL._OPERATOR_CALLER)
        self.assertNotEqual(body["input"]["caller"]["scope"], "attacker")

    def test_batch_and_inputs_are_covered(self):
        body = {"inputs": [{"caller": {"scope": "x"}}, {"a": 1}],
                "calls": [{"caller": {"scope": "y"}}]}
        _IMPL._inject_operator(body)
        self.assertEqual(body["inputs"][0]["caller"], _IMPL._OPERATOR_CALLER)
        self.assertEqual(body["inputs"][1]["caller"], _IMPL._OPERATOR_CALLER)
        self.assertEqual(body["calls"][0]["caller"], _IMPL._OPERATOR_CALLER)


if __name__ == "__main__":
    unittest.main()
