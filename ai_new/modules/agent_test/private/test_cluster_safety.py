"""Check ownership transitions and storage transport without an external service."""
import hashlib
import http.client
import json
import os
import shutil
import ssl
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import yaml

from hive_policy import demand_directory, load_policy, policy
from ai_new.modules.agent.nodes.private import _core as nodes
from ai_new.modules.agent.todos.private import _journal
from ai_new.modules.agent_common.runtime.private._core import Runtime
from ai_new.modules.agent_common.store.private import _remote
from ai_new.modules.agent_test.private.test_remote_store import _server_ctx
from ai_new.modules.agent_test.private.test_session_ownership import cluster_context


def adjusted_policy(directory, **settings):
    target = Path(directory)
    source = demand_directory()
    shutil.copyfile(source / "ticket-fork.yaml", target / "ticket-fork.yaml")
    path = target / "platform-contract.yaml"
    data = yaml.safe_load((source / path.name).read_bytes())
    data["settings"]["nodes"].update(settings)
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return load_policy(target)


class Transport(unittest.TestCase):
    def setUp(self):
        self.directory = self.enterContext(tempfile.TemporaryDirectory())
        self.ctx = _server_ctx(self.directory)
        self.enterContext(patch.dict(os.environ, AI_NEW_STORE_TLS_SHA256=""))
        self.client = _remote.Client(self.ctx, "https://storage.example", "dummy")
        self.addCleanup(self.client._drop)

    def test_secure_defaults_and_pin_identity_on_every_socket(self):
        conn = self.client._connection()
        self.assertTrue(conn._context.check_hostname)
        self.assertEqual(conn._context.verify_mode, ssl.CERT_REQUIRED)
        with self.assertRaises(ValueError):
            _remote.Client(self.ctx, "http://storage.example", "dummy")
        with self.assertRaises(ValueError):
            _remote.Client(self.ctx, "http://192.0.2.1", "dummy")
        cert = b"first identity"
        os.environ["AI_NEW_STORE_TLS_SHA256"] = hashlib.sha256(cert).hexdigest()
        peer = _remote.Client(self.ctx, self.client.url, "dummy")
        pinned = peer._connection()
        self.assertIsNot(conn, pinned)
        with patch.object(http.client.HTTPSConnection, "connect"):
            pinned.sock = Mock()
            pinned.sock.getpeercert.return_value = cert
            pinned.connect()
            pinned.close()
            wrong = pinned.sock = Mock()
            wrong.getpeercert.return_value = b"changed identity"
            with self.assertRaises(ssl.SSLCertVerificationError):
                pinned.connect()
            wrong.sendall.assert_not_called()
            self.assertIsNone(pinned.sock)
        os.environ["AI_NEW_STORE_TLS_SHA256"] = "invalid"
        with self.assertRaises(ValueError):
            _remote.Client(self.ctx, self.client.url, "dummy")

    def test_write_that_committed_before_disconnect_is_not_repeated(self):
        conn = Mock()
        assigned = []

        def accept(method, path, *, body, headers):
            data = json.loads(body)
            assigned.append(_remote.server_call(self.ctx, data["route"], data["payload"]))

        conn.request.side_effect = accept
        conn.getresponse.side_effect = http.client.RemoteDisconnected()
        with patch.object(self.client, "_connection", return_value=conn):
            with self.assertRaisesRegex(_remote.RpcError, "outcome unknown") as raised:
                self.client.call("store.next_seq", {"bucket": "ticket:example", "baseline": 0})
            self.assertTrue(raised.exception.outcome_unknown)
            self.assertEqual(raised.exception.reason, "RemoteDisconnected")
        self.assertEqual(assigned, [{"seq": 1}])
        self.assertEqual(_remote.server_call(self.ctx, "store.next_seq",
                                             {"bucket": "ticket:example", "baseline": 0}), {"seq": 2})

    def test_read_attempts_follow_yaml_and_failed_mutations_stop(self):
        changed = adjusted_policy(self.directory, remote_attempts=4, remote_timeout_seconds=9)
        with patch.object(_remote, "policy", changed):
            client = _remote.Client(self.ctx, self.client.url, "dummy")
            self.assertEqual(client.timeout, changed.nodes.remote_timeout_seconds)
            conn = Mock()
            conn.getresponse.return_value.status = 503
            conn.getresponse.return_value.read.return_value = b'{"ok":false,"error":"down"}'
            with patch.object(client, "_connection", return_value=conn):
                for failure in (None, http.client.RemoteDisconnected()):
                    conn.getresponse.side_effect = failure
                    for route, payload, count, unknown in (
                        ("store.read", {}, changed.nodes.remote_attempts, False),
                        ("store.id", {"timeout": 3}, 1, False),
                        ("store.write", {}, 1, True), ("cluster.store.publish", {}, 1, True),
                    ):
                        with self.subTest(route=route, failure=failure):
                            conn.request.reset_mock()
                            with self.assertRaises(_remote.RpcError) as raised:
                                client.call(route, payload)
                            self.assertEqual(raised.exception.outcome_unknown, unknown)
                            self.assertEqual(conn.request.call_count, count)
        with self.assertRaisesRegex(ValueError, "renewal interval"):
            adjusted_policy(self.directory, renew_min_seconds=policy.nodes.renew_max_seconds + 1)

    def test_expired_claim_cannot_publish_over_new_owner(self):
        first = dict(module="agent/logs", key="owner", token="first")
        second = dict(first, token="second")
        op = "cluster.store.claim."
        target = dict(module="agent/logs", path="state.yaml")
        self.assertTrue(_remote.server_call(self.ctx, op + "acquire", first)["acquired"])
        now = time.time() + _remote._claim_ttl() + 1
        with patch("time.time", return_value=now):
            self.assertTrue(_remote.server_call(self.ctx, op + "acquire", second)["acquired"])
            self.assertFalse(_remote.server_call(self.ctx, op + "renew", first)["renewed"])
            self.assertFalse(_remote.server_call(self.ctx, op + "release", first)["released"])
            _remote.server_call(self.ctx, "store.write", dict(target, value="current", _claim=second))
            with self.assertRaisesRegex(RuntimeError, "expired or replaced"):
                _remote.server_call(self.ctx, "store.write", dict(target, value="late", _claim=first))
            self.assertEqual(_remote.server_call(self.ctx, "store.read", target)["value"], "current")

    def test_negative_renewal_stops_worker_and_blocks_subsequent_requests(self):
        storage = SimpleNamespace(claim_ttl=_remote._claim_ttl(), client=self.client,
                                  rpc=Mock(return_value={"renewed": False}), ctx=SimpleNamespace(runtime=Mock()))
        claim = _remote.RemoteClaim(storage, "agent/logs", "ticket")
        claim._deadline = time.monotonic() + storage.claim_ttl
        with patch.object(claim._stop, "wait", return_value=False):
            claim._renew()
        storage.ctx.runtime.signal_stop.assert_called_once_with("ticket")
        with self.assertRaisesRegex(_remote.RpcError, "ownership lost"):
            claim.check()


class Ownership(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.ctx = cluster_context(root, "first", 9001)
        self.node = self.ctx.cluster
        self.node.register()
        self.lease = self.node.acquire("owner")
        self.assertTrue(self.lease["ok"])

    async def test_expiry_fences_worker_and_already_scheduled_journal_writes(self):
        effect = Mock()
        runtime = Runtime.__new__(Runtime)
        runtime.ctx, runtime._cancel = self.ctx, {}
        with _journal.ownership(self.node, "owner", self.lease, None):
            async with _journal.Writer() as writer:
                self.assertFalse(runtime.cancelled("owner", None))
                writer.submit(effect, "before")
                await writer.drain()
                self.node._clock[0] += policy.nodes.lease_ttl_seconds
                self.assertTrue(runtime.cancelled("owner", None))
                self.assertFalse(runtime.cancelled("unrelated", None))
                writer.submit(effect, "stale")
                with self.assertRaises(_journal.WriteError):
                    await writer.drain()
            self.node.heartbeat_once()
            with self.assertRaises(_journal.WriteError):
                _journal.require_owner()
        effect.assert_called_once_with("before")
        self.ctx.runtime.stop.assert_called_once_with("owner")

    async def test_queued_write_carries_claim_to_storage_after_remote_replacement(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        server = _server_ctx(root)
        self.enterContext(patch.dict(os.environ, AI_NEW_STORE_TLS_SHA256=""))
        client = _remote.Client(server, "http://127.0.0.1", "unused")
        store = _remote.RemoteStorage(server, client, None)
        writes = []
        conn = Mock()

        def accept(method, path, *, body, headers):
            data = json.loads(body)
            if data["route"] == "store.write":
                writes.append(data["payload"].get("_claim"))
            result = _remote.server_call(server, data["route"], data["payload"])
            reply = server.codec.yaml_encode_flow({"ok": True, "result": result})
            conn.getresponse.return_value.status = 200
            conn.getresponse.return_value.read.return_value = reply["text"].encode()

        conn.request.side_effect = accept
        claim = store.claim("agent/logs", "owner")
        with patch.object(client, "_connection", return_value=conn), claim as acquired:
            self.assertTrue(acquired)
            payload = dict(module="agent/logs", path="test.yaml")
            async with _journal.Writer() as writer:
                writer.submit(store.rpc, "store.write", dict(payload, value="first"))
                await writer.drain()
                _remote.server_call(server, "cluster.store.claim.release", claim.reference())
                _remote.server_call(server, "cluster.store.claim.acquire", dict(claim.reference(), token="second"))
                writer.submit(store.rpc, "store.write", dict(payload, value="late"))
                with self.assertRaises(_journal.WriteError):
                    await writer.drain()
        self.assertEqual(writes, [claim.reference(), claim.reference()])
        self.assertEqual(_remote.server_call(server, "store.read", payload)["value"], "first")

    def test_unconfirmed_heartbeat_revokes_owner_and_stops_admission(self):
        with patch.object(nodes, "_cas_doc", return_value={"ok": False, "code": "disconnected"}):
            with self.assertLogs(nodes.__name__, "WARNING"):
                self.assertIsNone(self.node.heartbeat_once())
        self.assertFalse(self.node.admit())
        self.assertFalse(self.node.owns("owner", self.lease["token"]))
        self.ctx.runtime.stop.assert_called_once_with("owner")
        self.node.heartbeat_once()
        self.assertTrue(self.node.admit())
        self.assertFalse(self.node.owns("owner", self.lease["token"]))

    def test_unconfirmed_lease_renewal_drops_only_the_affected_owner(self):
        other = self.node.acquire("other")
        cas = nodes._cas_doc

        def send(ctx, path, before, value):
            if path == nodes._lease_path("owner"):
                return {"ok": False, "code": "network"}
            return cas(ctx, path, before, value)

        with patch.object(nodes, "_cas_doc", side_effect=send):
            self.node.heartbeat_once()
        self.assertFalse(self.node.owns("owner", self.lease["token"]))
        self.assertTrue(self.node.owns("other", other["token"]))
        self.ctx.runtime.stop.assert_called_once_with("owner")
