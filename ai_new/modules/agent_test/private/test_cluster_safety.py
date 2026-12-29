"""Check ownership transitions and storage transport without an external service."""
import hashlib
import http.client
import json
import os
import shutil
import ssl
import subprocess
import sys
import threading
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
from ai_new.modules.agent_common.store.private import _remote, _panel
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

    def test_late_acquisition_and_renewal_release_only_their_own_token(self):
        cas = nodes._cas_doc
        peer = cluster_context(self.ctx.data_root, "other", 9002).cluster
        self.assertTrue(peer.register())

        def delayed(ctx, path, before, value):
            result = cas(ctx, path, before, value)
            if result.get("ok") and value.get("state") == "held":
                if case == "drain":
                    self.node._sync_doc(dict(desired_state="draining"))
                else:
                    self.node._clock[0] += policy.nodes.lease_ttl_seconds
            return result

        for case in ("renew", "acquire", "drain"):
            owner = "owner" if case == "renew" else case
            with self.subTest(case=case), patch.object(nodes, "_cas_doc", side_effect=delayed):
                if case == "renew":
                    self.node.heartbeat_once()
                    self.ctx.runtime.stop.assert_called_once_with(owner)
                else:
                    self.assertFalse(self.node.acquire(owner)["ok"])
            record = nodes._read_doc(self.ctx, nodes._lease_path(owner))
            self.assertEqual(record["state"], "released")
            self.assertFalse(self.node.owns(owner, record["token"]))
            peer._clock[0] = record["renewed_at"]
            new = peer.acquire(owner)
            self.assertTrue(new["ok"])
            self.assertFalse(self.node.release(owner, record["token"])["released"])
            self.assertTrue(peer.owns(owner, new["token"]))

    def test_invalid_lease_cannot_be_replaced_renewed_or_used_to_commit(self):
        peer = cluster_context(self.ctx.data_root, "other", 9002).cluster
        self.assertTrue(peer.register())
        other = self.node.acquire("unaffected")
        path = nodes._lease_path("owner")
        original = nodes._read_doc(self.ctx, path)
        target = dict(module="agent/logs", path="sessions/owner.yaml", expected=None, value=dict(id="owner"))
        for changes in (dict(expires_at=True), dict(expires_at=str(original["expires_at"])),
                        dict(epoch=True), dict(state="unknown"), dict(token="")):
            invalid = dict(original, **changes)
            with self.subTest(changes=changes):
                self.assertTrue(nodes._cas_doc(self.ctx, path, original, invalid)["ok"])
                self.assertEqual(peer.acquire("owner").get("code"), "lease_corrupt",
                                 "An invalid lease allowed an execution takeover")
                self.assertEqual(peer.list_nodes()["code"], "lease_corrupt")
                self.assertEqual(peer.control(dict(action="remove", id=self.node.id))["code"], "lease_corrupt")
                with self.node.execution("owner", self.lease), self.assertRaises(RuntimeError):
                    _panel._route_cas(self.ctx, target)
                self.assertFalse(_panel._route_read(self.ctx, target)["exists"])
                self.assertEqual(self.node.release("owner", "different")["code"], "lease_corrupt")
                self.assertEqual(nodes._read_doc(self.ctx, path), invalid)
                self.assertTrue(nodes._cas_doc(self.ctx, path, invalid, original)["ok"])
        invalid = dict(original, expires_at="0")
        self.assertTrue(nodes._cas_doc(self.ctx, path, original, invalid)["ok"])
        with self.assertLogs(nodes.__name__, "WARNING"):
            self.node.heartbeat_once()
        self.ctx.runtime.stop.assert_called_once_with("owner")
        self.assertEqual(nodes._read_doc(self.ctx, path), invalid)
        self.assertTrue(self.node.owns("unaffected", other["token"]))

    def test_stale_membership_and_shutdown_protect_lease_handoff(self):
        peer = cluster_context(self.ctx.data_root, "peer", 9002).cluster
        peer.register()
        peer._clock[0] += policy.nodes.ttl_seconds + 1
        view = next(n for n in peer.list_nodes()["nodes"] if n["id"] == self.node.id)
        self.assertFalse(view["alive"])
        self.assertEqual(view["active_tickets"], 1)
        self.assertFalse(view["removable"])
        remove = dict(id=self.node.id, action="remove")
        self.assertFalse(peer.control(remove)["ok"])
        self.assertFalse(peer.acquire("owner")["ok"])
        self.node.shutdown()
        self.ctx.runtime.stop.assert_called_once_with("owner")
        self.assertFalse(self.node.admit())
        self.assertTrue(peer.control(remove)["ok"])
        self.assertTrue(peer.acquire("owner")["ok"])

    def test_other_process_handoff_fences_late_publication_and_record_updates(self):
        payload = dict(module="agent/logs", path="sessions/owner.yaml", expected=None, value=dict(id="owner"))
        with _journal.ownership(self.node, "owner", self.lease, None):
            self.assertTrue(_panel._route_cas(self.ctx, payload)["ok"])
            script = """
import sys
from ai_new.modules.agent_test.private.test_session_ownership import cluster_context
peer = cluster_context(sys.argv[1], 'new', 9002).cluster
peer._clock[0] = float(sys.argv[2])
peer.register()
if not peer.acquire('owner')['ok']:
    raise RuntimeError('missing takeover')
"""
            subprocess.run([sys.executable, "-B", "-c", script, str(self.ctx.data_root), str(self.lease["expires_at"])],
                           cwd=Path(__file__).resolve().parents[4], check=True, timeout=policy.acceptance.api_seconds)
            self.assertTrue(self.node.owns("owner", self.lease["token"]))
            log = Mock()
            with self.assertRaises(RuntimeError):
                self.ctx.storage.publish(payload["module"], payload["path"], log, {}, {}, [])
            log.publish.assert_not_called()
            with self.assertRaises(RuntimeError):
                _panel._route_cas(self.ctx, dict(payload, expected=payload["value"], value=dict(id="late")))
            self.assertEqual(_panel._route_read(self.ctx, payload)["value"], payload["value"])

    def test_remote_success_arriving_after_deadline_releases_and_cancels(self):
        storage = SimpleNamespace(claim_ttl=_remote._claim_ttl(), ctx=self.ctx)
        claim = _remote.RemoteClaim(storage, "agent/logs", "owner")
        now = [time.monotonic()]

        def reply(route, payload):
            if route.endswith(".renew"):
                if late:
                    now[0] = claim._deadline
                return dict(renewed=True)
            return dict(released=True)

        storage.rpc = Mock(side_effect=reply)
        claim._deadline = now[0] + policy.nodes.renew_min_seconds
        with patch.object(time, "monotonic", side_effect=lambda: now[0]):
            late = False
            claim.confirm()
            self.assertEqual(claim._deadline, now[0] + storage.claim_ttl)
            late = True
            with patch.object(claim._stop, "wait", return_value=False):
                claim._renew()
        self.assertTrue(claim._stop.is_set())
        self.assertEqual(storage.rpc.call_args.args, ("cluster.store.claim.release", claim.reference()))
        self.ctx.runtime.signal_stop.assert_called_once_with("owner")

    def test_failure_preserves_explicit_follow_up_and_shutdown_closes_admission(self):
        runtime = Runtime(self.ctx)
        self.addCleanup(runtime.shutdown)
        entered, release, finished = threading.Event(), threading.Event(), threading.Event()
        seen = []

        def run(demand, data):
            seen.append(data)
            if data == first:
                entered.set()
                release.wait(policy.acceptance.api_seconds)
                raise OSError("worker interrupted")
            finished.set()

        runtime._run_demand = run
        first = dict(id="first")
        follow = dict(id="follow")
        request = dict(demand="test", key="task", input=first, queue=True)
        with self.assertLogs(Runtime.__module__, "ERROR"):
            self.assertTrue(runtime.dispatch(request)["ok"])
            try:
                self.assertTrue(entered.wait(policy.acceptance.api_seconds))
                self.assertEqual(runtime.dispatch(dict(request, input=follow))["status"], "queued")
            finally:
                release.set()
            self.assertTrue(finished.wait(policy.acceptance.api_seconds))
        runtime.shutdown()
        self.assertEqual(seen, [first, follow])
        self.assertEqual(runtime.dispatch(request)["code"], "runtime_stopping")
        self.assertFalse(runtime.active_keys())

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
