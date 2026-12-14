"""超限请求的响应时序与连接收尾。仅绑定临时回环端口。"""
import http.client
import json
import socket
import unittest
from unittest import mock

from ai_new.modules.agent_common.http.private import _server
from ai_new.modules.agent_test.private.test_http_server import _Ctx


class OversizeResponseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = _Ctx()
        cls.ctx.cfg["server"]["max_body_bytes"] = 8
        cls.server = _server.setup(cls.ctx)
        cls.addClassCleanup(cls.server.server_close)
        _server.start(cls.ctx, cls.server)
        cls.addClassCleanup(cls.server.shutdown)

    def test_reject_from_headers_before_body(self):
        with mock.patch.object(self.ctx.codec, "yaml_decode") as decode, \
                mock.patch.object(self.ctx.api, "call") as dispatch:
            for length, status, code in (("9", 413, "payload_too_large"),
                                         ("-1", 400, "bad_framing"),
                                         ("abc", 400, "bad_framing")):
                with self.subTest(length=length), socket.create_connection(
                        self.server.server_address, timeout=2) as sock:
                    sock.sendall(("POST /api/demo/echo HTTP/1.1\r\nHost: x\r\n"
                                  f"Content-Length: {length}\r\n\r\n").encode("ascii"))
                    with http.client.HTTPResponse(sock) as response:
                        response.begin()
                        self.assertEqual(response.status, status)
                        self.assertEqual(json.loads(response.read())["code"], code)
                        if status == 413:
                            self.assertEqual(response.getheader("Connection"), "close")
                    self.assertEqual(sock.recv(1), b"")
            decode.assert_not_called()
            dispatch.assert_not_called()

    def test_exact_limit_and_business_error_keep_alive(self):
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=2)
        self.addCleanup(conn.close)
        conn.connect()
        original = conn.sock

        def post(body, expected):
            conn.request("POST", "/api/demo/echo", body)
            with conn.getresponse() as response:
                response.read()
                self.assertEqual(response.status, expected)
                self.assertIs(conn.sock, original)

        post(b'{"n":12}', 200)
        error = self.ctx.ApiError("业务拒绝", code="payload_too_large", status=413)
        with mock.patch.object(self.ctx.api, "call", side_effect=[{"allow": True}, error]):
            post(b'{}', 413)
        post(b'{}', 200)
