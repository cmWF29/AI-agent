"""Remote storage RPC: shared state over HTTP for nodes without a shared filesystem."""
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

from ai_new.modules.agent_common.codec.private import _codec
from ai_new.modules.agent_common.store.private import _panel, _remote


class _ApiError(Exception):
    def __init__(self, message, code="bad", status=400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


def _server_ctx(root):
    ctx = SimpleNamespace(data_root=Path(root), codec=_codec, ApiError=_ApiError,
                          cfg={"server": {"token": "secret", "host": "127.0.0.1", "port": 0}})
    ctx.storage = _panel.Storage(ctx)
    return ctx


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_ctx = None
    token = "secret"
    requests = 0
    fail_next = 0

    def log_message(self, *args):
        pass

    def do_POST(self):
        cls = type(self)
        cls.requests += 1
        if self.headers.get("X-Auth-Token") != cls.token:
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            return self._send(401, {"ok": False, "error": "unauthorized", "code": "unauthorized"})
        if cls.fail_next:
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            cls.fail_next -= 1
            return self._send(503, {"ok": False, "error": "temporary", "code": "node_rpc_failed"})
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        try:
            result = _remote.server_call(cls.server_ctx, body["route"], body.get("payload") or {})
            self._send(200, {"ok": True, "result": result})
        except Exception as exc:  # noqa: BLE001
            self._send(400, {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc),
                             "code": "bad_request"})

    def _send(self, status, payload):
        data = _codec.yaml_encode_flow(payload)["text"].encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/yaml; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class RemoteStoreTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        _Handler.server_ctx = _server_ctx(self.directory.name)
        _Handler.requests = 0
        _Handler.fail_next = 0
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.ctx = SimpleNamespace(data_root=Path(self.directory.name), codec=_codec)
        self.client = _remote.Client(self.ctx, "http://127.0.0.1:%s" % self.httpd.server_port, "secret")
        self.addCleanup(self.client._drop)
        self.storage = _remote.RemoteStorage(self.ctx, self.client, _panel.Storage(self.ctx))

    def test_store_routes_proxy_and_retry_transient_failure(self):
        self.storage.rpc("store.write", {"module": "agent/demo", "path": "a.yaml", "value": {"n": 1}})
        read = self.storage.rpc("store.read", {"module": "agent/demo", "path": "a.yaml"})
        self.assertEqual(read["value"], {"n": 1})
        self.assertTrue(read["exists"])
        _Handler.fail_next = 1
        self.storage.rpc("store.write", {"module": "agent/demo", "path": "b.yaml", "value": {"n": 2}})
        listed = self.storage.rpc("store.glob", {"module": "agent/demo", "pattern": "*.yaml"})
        self.assertEqual(sorted(listed["items"]), ["a.yaml", "b.yaml"])
        self.storage.rpc("store.cas", {"module": "agent/demo", "path": "c.yaml",
                                       "expected": None, "create": True, "value": {"v": 1}})
        conflict = self.storage.rpc("store.cas", {"module": "agent/demo", "path": "c.yaml",
                                                  "expected": None, "create": True, "value": {"v": 2}})
        self.assertTrue(conflict["conflict"])

    def test_claim_is_exclusive_across_nodes_and_released(self):
        other = _remote.RemoteStorage(self.ctx, _remote.Client(
            self.ctx, "http://127.0.0.1:%s" % self.httpd.server_port, "secret"), _panel.Storage(self.ctx))
        with self.storage.claim("agent/logs", "owner-1") as first:
            self.assertTrue(first)
            with other.claim("agent/logs", "owner-1") as second:
                self.assertFalse(second)
            with other.claim("agent/logs", "owner-1", inspecting=True) as available:
                self.assertFalse(available)
        with other.claim("agent/logs", "owner-1") as retry:
            self.assertTrue(retry)

    def test_local_and_remote_claims_see_each_other(self):
        remote = _remote.RemoteStorage(self.ctx, _remote.Client(
            self.ctx, "http://127.0.0.1:%s" % self.httpd.server_port, "secret"), _panel.Storage(self.ctx))
        local = _panel.Storage(self.ctx)
        with local.claim("agent/logs", "owner-shared") as held:
            self.assertTrue(held)
            with remote.claim("agent/logs", "owner-shared", inspecting=True) as available:
                self.assertFalse(available)
            with remote.claim("agent/logs", "owner-shared") as remote_claim:
                self.assertFalse(remote_claim)
        with remote.claim("agent/logs", "owner-shared") as held:
            self.assertTrue(held)
            with local.claim("agent/logs", "owner-shared", inspecting=True) as available:
                self.assertFalse(available)
            with local.claim("agent/logs", "owner-shared") as local_claim:
                self.assertFalse(local_claim)
        with local.claim("agent/logs", "owner-shared") as recovered:
            self.assertTrue(recovered)

    def test_vector_index_round_trip(self):
        index = self.storage.vectors("agent/logs", "memory", ["p", "t", "s"], 3)
        with index as db:
            self.assertEqual(db.cursor(), 0)
            vector = [1.0, 0.0, 0.0]
            digest = db.content_key("alpha")
            passages = [("alpha", "owner-1", digest, "user", 1, ["read"], {"origin": "user_input"})]
            db.update({digest: vector}, expected=0, revision=1, owners=["owner-1"], passages=passages)
            self.assertEqual(db.cursor(), 1)
            self.assertIn(digest, db.known([digest]))
            self.assertAlmostEqual(db.scores(vector)[db.known([digest])[digest]], 1.0, places=5)
            total, hits = db.ranking(vector, "user", {}, exact="alpha", revision=1)
            self.assertEqual(total, 1)
            self.assertEqual(hits[0][0], "alpha")

    def test_bad_token_is_rejected(self):
        bad = _remote.Client(self.ctx, "http://127.0.0.1:%s" % self.httpd.server_port, "wrong")
        with self.assertRaises(_remote.RpcError):
            bad.call("store.exists", {"module": "agent/demo", "path": "a.yaml"})


if __name__ == "__main__":
    unittest.main()