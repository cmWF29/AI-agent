"""Remote storage RPC: shared state over HTTP for nodes without a shared filesystem."""
import json
import os
from concurrent.futures import Future, ThreadPoolExecutor
import tempfile
import threading
import time
import unittest
import uuid
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import yaml

from hive_policy import bind_messages, module_text, policy
from ai_new.modules.agent_common.api.private._registry import Registry
from ai_new.modules.agent_common.boot.private._boot import Context, _build
from ai_new.modules.agent_common.codec.private import _codec
from ai_new.modules.agent_common.http.private import _server
from ai_new.modules.agent_common.store.private import _panel, _remote, _xlock
from ai_new.modules.agent_test.private.test_ticket_path import TicketFixture, scripted_tools


class _ApiError(Exception):
    def __init__(self, message, code="bad", status=400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


def _server_ctx(root):
    defaults = Path(__file__).resolve().parents[2] / "agent_common/config/data/config.default.yaml"
    cfg = yaml.safe_load(defaults.read_text("utf-8"))
    cfg["server"].update(token="secret", port=0)
    ctx = SimpleNamespace(data_root=Path(root), codec=_codec, ApiError=_ApiError, cfg=cfg)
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

    def test_remote_catalog_is_pinned_inside_each_scope_and_isolated_on_fork(self):
        source = dict(module="agent_common/exec", path="messages.yaml")
        self.storage.rpc("store.write", dict(source, value={"stdin_error": "fork $error"}))
        work = self.storage.fork_workspace("test", sources=[(source["module"], source["path"])])
        self.addCleanup(work.close)
        self.storage.rpc("store.write", dict(source, value={"stdin_error": "live $error"}))

        def diagnostic():
            return module_text("agent_common/exec", "stdin_error", error="$error {}")

        with bind_messages(self.storage):
            count = _Handler.requests
            self.assertEqual(diagnostic(), "live $error {}")
            self.assertEqual(diagnostic(), "live $error {}")
            self.assertEqual(_Handler.requests, count + 1)
            with work.activate():
                self.assertEqual(diagnostic(), "fork $error {}")
            self.assertEqual(diagnostic(), "live $error {}")
            self.assertEqual(_Handler.requests, count + 1)
            (work.data / source["module"] / source["path"]).unlink()
            with work.activate(), self.assertRaisesRegex(ValueError, "messages.yaml"):
                diagnostic()
            self.assertEqual(_Handler.requests, count + 1)

    def test_store_routes_proxy_and_retry_transient_failure(self):
        self.storage.rpc("store.write", {"module": "agent/demo", "path": "a.yaml", "value": {"n": 1}})
        before = _Handler.requests
        projection = self.storage.rpc("store.read_heads", dict(module="agent/demo",
            requests=[dict(path="a.yaml"), dict(path="missing.yaml")], fields=["n"]))
        self.assertEqual(projection["items"], [dict(fields=dict(n=1), busy=False), dict(fields={}, busy=False)])
        self.assertEqual(_Handler.requests, before + 1)
        read = self.storage.rpc("store.read", {"module": "agent/demo", "path": "a.yaml"})
        self.assertEqual(read["value"], {"n": 1})
        self.assertTrue(read["exists"])
        self.storage.rpc("store.write", {"module": "agent/demo", "path": "b.yaml", "value": {"n": 2}})
        _Handler.fail_next = 1
        listed = self.storage.rpc("store.glob", {"module": "agent/demo", "pattern": "*.yaml"})
        self.assertEqual(sorted(listed["items"]), ["a.yaml", "b.yaml"])

    def test_cas_recreates_a_removed_idle_lock_before_checking_the_revision(self):
        source = dict(module="agent/demo", path="c.yaml")
        first = self.storage.rpc("store.cas", dict(source, expected=None, create=True, value={"v": 1}))
        self.assertTrue(first["ok"])
        lock = self.ctx.data_root / source["module"] / "c.yaml.cas.lock"
        lock.unlink()
        conflict = self.storage.rpc("store.cas", dict(source, expected=None, create=True, value={"v": 2}))
        self.assertTrue(conflict["conflict"])
        self.assertEqual(conflict["current"], {"v": 1})
        self.assertTrue(lock.is_file())
        changed = self.storage.rpc("store.cas", dict(source, expected={"v": 1}, value={"v": 2}))
        self.assertTrue(changed["ok"])
        self.assertEqual(self.storage.rpc("store.read", source)["value"], {"v": 2})

    def test_local_and_remote_claims_see_each_other(self):
        client = _remote.Client(self.ctx, f"http://127.0.0.1:{self.httpd.server_port}", "secret")
        self.addCleanup(client._drop)
        nodes = {"local": _panel.Storage(self.ctx), "remote": self.storage,
                 "other": _remote.RemoteStorage(self.ctx, client, _panel.Storage(self.ctx))}
        for owner, contender in (("remote", "other"), ("local", "remote"), ("remote", "local")):
            with self.subTest(owner=owner, contender=contender):
                key = "owner-1" if contender == "other" else "owner-shared"
                with nodes[owner].claim("agent/logs", key) as held:
                    self.assertTrue(held, "Initial acquisition failed")
                    for inspect in ((False, True) if contender == "other" else (True, False)):
                        with nodes[contender].claim("agent/logs", key, inspecting=inspect) as available:
                            self.assertFalse(available, "Inspection missed an active claim" if inspect
                                             else "Two clients acquired the same key")
                with nodes[contender].claim("agent/logs", key) as recovered:
                    self.assertTrue(recovered, "Contender could not acquire the released claim")
        path = str(self.ctx.data_root / "probe.lock")
        storage = SimpleNamespace(**dict(policy.storage.values(), claim_wait_seconds=3))
        for queue, expected in ((None, storage.claim_wait_seconds), (dict(group="ticket-create"), 0)):
            with self.subTest(queue=queue), patch.object(_xlock, "policy", SimpleNamespace(storage=storage)), \
                    patch.object(_xlock.plat, "ExclusiveLock", side_effect=_xlock.plat.ExclusiveLock) as lock:
                with _xlock._entry(path, queue=queue):
                    self.assertTrue(_xlock._probe_free(path, queued=queue is not None))
                with _xlock.claim(path, queue=queue) as held:
                    self.assertTrue(held)
                self.assertEqual([call.kwargs["timeout"] for call in lock.call_args_list
                                  if call.kwargs["path"] == path], [expected, expected])

    def test_vector_inventory_stays_with_the_bound_ticket(self):
        owner = ["demo", "first", "session"]
        identity = [owner, "private-host", "fixture", "digest", None, "journal"]
        with self.storage.vectors("agent/logs", "memory", identity, 2) as db:
            db.update({"private": [1, 0]})
        rows = self.storage.vector_inventory("agent/logs", ["memory"], owner)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["vectors"], 1)
        self.assertNotIn("private", str(rows))
        self.assertEqual(self.storage.vector_inventory("agent/logs", ["memory"], ["demo", "other", "session"]), [])
        self.assertEqual(self.storage.vector_inventory("agent/logs", ["memory"]), [])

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
        bad = _remote.Client(self.ctx, self.client.url, uuid.uuid4().hex)
        self.addCleanup(bad._drop)
        payload = {"module": "agent/demo", "path": "a.yaml"}
        statuses = []
        getresponse = HTTPConnection.getresponse

        def record_status(connection):
            response = getresponse(connection)
            statuses.append(response.status)
            return response

        with patch.object(HTTPConnection, "getresponse", record_status):
            with self.assertRaises(_remote.RpcError) as caught:
                bad.call("store.exists", payload)
            self.assertEqual(caught.exception.reason, "unauthorized")
            self.assertFalse(caught.exception.outcome_unknown)
            self.assertEqual(self.client.call("store.exists", payload), {"exists": False})
        self.assertEqual(statuses, [401, 200])


class StorageNodeTest(unittest.TestCase):
    """Drive the registered store routes through Hive's production HTTP handler."""

    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.host = _server_ctx(root / "host")
        self.worker = _server_ctx(root / "worker")
        self.host.api = Registry(self.host)
        self.worker.api = Registry(self.worker)
        with patch.dict(os.environ, AI_NEW_STORE_URL=""):
            _panel.setup(self.host)
        self.host.api.call("store.write", dict(module="agent_common/demand_engine", path="console.yaml",
                                              value={"console": {}}))
        self.host.api.register("config.get", lambda payload: {"value": None}, module="config", internal=True)
        server = ThreadingHTTPServer(("127.0.0.1", 0), _server._make_handler(self.host))
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        with patch.dict(os.environ, AI_NEW_STORE_URL=f"http://127.0.0.1:{server.server_port}",
                        AI_NEW_STORE_TOKEN="secret", AI_NEW_STORE_TLS_SHA256=""):
            _panel.setup(self.worker)
        self.storage = self.worker.storage
        self.addCleanup(self.storage.client._drop)

    def test_ticket_sequence_has_one_route_and_one_persistent_counter(self):
        contract = Path(_panel.__file__).parents[1] / "data/api.yaml"
        routes = yaml.safe_load(contract.read_text(encoding="utf8"))["routes"]
        for node in (self.worker, self.host):
            self.assertEqual(set(routes), {name for name in node.api._routes if name.startswith("store.")})
        self.assertIsNone(self.worker.node_rpc)
        self.assertEqual(self.worker.api.call("store.id", dict(value="Test Ticket"))["id"], "test-ticket")

        def reserve(i):
            ctx = self.worker if i % 2 else self.host
            try:
                return ctx.api.call("store.next_seq", dict(bucket="day", baseline=3))["seq"]
            finally:
                self.storage.client._drop()

        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sorted(pool.map(reserve, range(12))), list(range(4, 16)))
        self.assertEqual(_panel.Storage(self.host).next_seq("day", 0), 16)
        self.assertEqual(self.storage.next_seq("day", 20), 21)

    def test_cold_vector_page_fits_the_http_request_limit(self):
        row = [0.123456789123456] * 1024
        with self.storage.vectors("agent/logs", "tools", ["cold"], len(row)) as db:
            vectors = {db.content_key(str(i)): row for i in range(policy.recall.index_page)}
            db.update(vectors)
            ids = db.known(vectors)
            self.assertEqual(set(ids), set(vectors))
            self.assertTrue(all(isinstance(value, int) for value in ids.values()))
            self.assertLess(len(json.dumps(ids).encode()), policy.defaults.server.max_body_bytes)

    def test_oversized_vector_update_reports_the_host_limit_and_writes_nothing(self):
        with self.storage.vectors("agent/logs", "memory", ["bounded"], 2) as db:
            with patch.dict(self.host.cfg["server"], max_body_bytes=64):
                with self.assertRaisesRegex(_remote.RpcError, r"vector.update rejected: Request body \d+ bytes "
                                            r"exceeds server.max_body_bytes=64. No operation executed."):
                    db.update({"private": [0, 1]}, expected=0, revision=1)
            self.assertEqual(db.cursor(), 0)
            self.assertEqual(db.known(["private"]), {})

    def test_invalid_vector_encoding_cannot_advance_the_index(self):
        with self.storage.vectors("agent/logs", "memory", ["encoding"], 2) as db:
            with self.assertRaises(_remote.RpcError):
                db._call("update", vectors={"invalid": [0, 1]}, expected=0, revision=1)
            self.assertEqual(db.cursor(), 0)
            self.assertEqual(db.known(["invalid"]), {})

    def test_journal_revision_and_changes_round_trip(self):
        journal = self.storage.journal("agent/logs")
        for storage in (self.host.storage, self.storage):
            for revision in (-1, 1.0, True, "1", None):
                with self.subTest(revision=revision, node=type(storage).__name__):
                    with self.assertRaises(ValueError):
                        storage.journal("agent/logs", dict(id=journal.uid, revision=revision))
                    with self.assertRaises(ValueError):
                        _remote.server_call(self.host, "cluster.store.journal.read", dict(
                            module="agent/logs", uid=journal.uid, revision=revision, bucket="practice"))
        head = {"id": "S", "journal": journal.reference()}
        record = {"input": "first", "output": "second"}
        result = self.storage.publish("agent/logs", "sessions/S.yaml", journal, None,
                                      head, [("practice", "1", record)])
        self.assertTrue(result["ok"])
        saved = self.worker.api.call("store.read", {"module": "agent/logs", "path": "sessions/S.yaml"})
        reopened = self.storage.journal("agent/logs", saved["value"]["journal"])
        self.assertEqual(reopened.read("practice", 1), {"1": record})
        self.assertEqual(reopened.changes("practice", 0), {"1": record})
        self.assertEqual(reopened.first_revision("practice", 1), 1)
        local = self.host.storage.journal("agent/logs", saved["value"]["journal"])
        self.assertIs(type(local).reference, type(reopened).reference)
        self.assertEqual(journal.reference(), local.reference())
        for storage, current in ((self.host.storage, local), (self.storage, reopened)):
            self.assertEqual(current.reference(), dict(id=journal.uid, revision=2))
            for after in (-1, 2, "0", False, None):
                with self.assertRaises(ValueError):
                    current.changes("practice", after)
            with self.assertRaises(ValueError):
                storage.publish("agent/logs", "sessions/S.yaml", current, head, head, [])
            self.assertEqual(current.revision, 1)
        next_head = dict(head, journal=local.reference())
        self.assertTrue(self.host.storage.publish("agent/logs", "sessions/S.yaml", local, head, next_head, [])["ok"])
        conflict = self.storage.publish("agent/logs", "sessions/S.yaml", reopened, head, next_head, [])
        self.assertTrue(conflict["conflict"])
        self.assertEqual(reopened.revision, 1)
        latest = self.storage.journal("agent/logs", conflict["current"]["journal"])
        self.assertEqual(latest.reference(), local.reference())

    def test_completion_reads_only_the_current_root_in_one_rpc(self):
        from ai_new.modules.agent.todos.private import _completion, _journal
        from ai_new.modules.agent_test.private._prompt_fixture import bind_case
        bind_case(self)
        local = self.host.storage.journal("agent/logs")

        def practice(number, accepted=False):
            row = dict(practice_id=number, status="waiting", messages=["Private provider exchange"])
            if accepted:
                row.update(dispatch=dict(slots=1), transitions=[dict(
                    state="waiting_model", event="accept", target="children", practice=number, count=1)])
            return ("practice", number, row)

        def publish(old, changes):
            new = dict(id="S", journal=local.reference())
            self.assertTrue(self.host.storage.publish(
                "agent/logs", "sessions/S.yaml", local, old, new, changes)["ok"])
            return new

        head = publish(None, [practice(1, True)])
        head = publish(head, [practice(n) for n in range(2, 12)])
        before = publish(head, [practice(1, True), practice(12, True)])
        after = publish(before, [practice(8, True)])
        for ref, expected in ((before, []), (after, ["todo"])):
            remote = self.storage.journal("agent/logs", ref["journal"])
            practices = _journal.Practices(remote, dict(last=11))
            rec = dict(practices=practices, meta=dict(before_done=["todo"], request_number=2))
            with patch.object(self.storage, "rpc", wraps=self.storage.rpc) as rpc:
                _completion.restore(rec)
                self.assertEqual(rec["meta"]["successful"], expected)
                rpc.assert_called_once()
                route, args = rpc.call_args.args
                self.assertEqual((route, args["first"], args["last"]), ("cluster.store.journal.read", 2, 11))
                self.assertNotIn("messages", args["fields"])
                rec["meta"]["before_done"] = []
                _completion.restore(rec)
                self.assertEqual(rec["meta"]["successful"], [])
                rec["meta"].update(before_done=["todo"], request_number=12)
                _completion.restore(rec)
                rpc.assert_called_once()
            projected = remote.numbered("practice", 2, 11, ["practice_id"])
            self.assertEqual(projected, {str(n): dict(practice_id=n) for n in range(2, 12)})

    def test_branch_seeds_shared_vectors_but_owns_all_mutations(self):
        def index(kind):
            return self.storage.vectors("agent/logs", kind, ["shared", "model"], 2)

        for kind in ("checklists", "tools"):
            with index(kind) as db:
                db.update({"a": [1, 0], "b": [0, 1]})
        with self.branch("T1"):
            for kind in ("checklists", "tools"):
                with index(kind).detached() as db:
                    self.assertEqual(set(db.known(["a", "b", "branch"])), {"a", "b"})
                    db.update({"branch": [-1, 0]})
                    ids = db.known(["a", "branch"])
                    self.assertEqual(db.scores([1, 0], ids.values())[ids["a"]], 1)
                    self.assertIn("alias", db.centroids({"alias": ["a", "b"]}))
                with patch.object(self.storage, "rpc", side_effect=AssertionError("seed requested twice")):
                    with index(kind) as db:
                        self.assertIn("a", db.known(["a"]))
            with self.storage.vectors("agent/logs", "memory", None, 2).detached() as db:
                db.update({"private": [0, 1]}, expected=0, revision=1, owners=[1],
                          passages=[("private", 1, "private", "input", 1, [], {"origin": "user_input"})])
                self.assertEqual(db.ranking([0, 1], "input", {}, revision=1)[1][0][0], "private")
        for kind in ("checklists", "tools"):
            with index(kind) as db:
                self.assertEqual(db.known(["branch"]), {})
        self.assertFalse((self.host.data_root / "agent/logs/vectors/memory").exists())

    def branch(self, ticket, **kwargs):
        space = self.storage.fork_workspace(ticket, **kwargs)
        self.addCleanup(space.close)
        return space.activate()

    def test_branch_never_mirrors_workspace_text_or_private_files(self):
        call = self.worker.api.call
        src = dict(module="agent/todos", path="label-tree.yaml")
        call("store.write", dict(src, value={"mode": "shared"}))
        archive = dict(module="agent/logs", path=f"context/{uuid.uuid4()}/ref.json")
        call("store.write_text", dict(archive, text="record"))
        key = dict(module="agent/artifacts", path="projects/p/tickets/T1/out.txt")
        with self.branch("T1", sources=[("agent/todos", "label-tree.yaml")]):
            self.assertEqual(call("store.read_text", archive)["value"], "record")
            self.assertEqual(call("store.read", src)["value"], {"mode": "shared"})
            with patch.object(self.storage, "rpc", side_effect=AssertionError("private write escaped")):
                call("store.write", dict(src, value={"mode": "private"}))
                call("store.write_workspace_text", dict(project="p", ticket="T1", path="out.txt", text="private"))
                self.assertEqual(call("store.read_text", key)["value"], "private")
                call("store.write_bytes", dict(key, hex="616263"))
                self.assertEqual(call("store.read_bytes", key)["hex"], "616263")
                self.assertEqual(call("store.next_seq", dict(bucket="day"))["seq"], 1)
        self.assertEqual(call("store.read", src)["value"], {"mode": "shared"})
        self.assertFalse(call("store.exists", key)["exists"])
        self.assertEqual(call("store.next_seq", dict(bucket="day"))["seq"], 1)

    def test_remote_summary_cleanup_preserves_other_journals_and_index_owners(self):
        uid, kept, orphan = [str(uuid.uuid4()) for _ in range(3)]
        head = dict(id="S", ticket="T", project="P", journal=dict(id=uid, revision=0))
        for name in (uid, kept, orphan):
            self.worker.api.call("store.cas", dict(module="agent/logs", path=f"summaries/{name}.yaml",
                                                  expected=None, value={"rows": {}}))
        rows = [head, dict(id="retained", ticket="other", project="P", journal=dict(id=kept, revision=0))]
        identity = [["P", "T", "S"], "endpoint", "model", "digest", None, uid]
        retained = [["P", "other", "retained"], "endpoint", "model", "digest", None, kept]
        root = self.host.data_root / "agent/logs"
        indexes = root / "vectors/memory"
        with self.storage.vectors("agent/logs", "memory", retained, 2) as db:
            db.update({"keep": [0, 1]})
        preserved = set(indexes.glob("*.sqlite3"))
        self.assertEqual(len(preserved), 1)
        with self.storage.vectors("agent/logs", "memory", identity, 2) as db:
            db.update({"original": [1, 0]})
        for owner in (uid, kept):
            self.worker.api.call("store.write_text", dict(module="agent/logs",
                                 path=f"context/{owner}/ref.json", text="shared text"))
        counts, plan = self.storage.history_inventory({row["id"]: row for row in rows}, rows, {})
        self.assertEqual(counts["memory_indexes"], 2)
        self.assertEqual(counts["orphan_memory"], 0)
        self.assertEqual(counts["unreadable_indexes"], 0)
        self.assertEqual(plan["summaries"], [orphan + ".yaml"])
        self.storage.remove_unowned_history(plan)
        self.storage.erase_session_indexes("P", "T", "S", head["journal"])
        self.assertFalse((root / "context" / uid).exists())
        self.assertEqual((root / "context" / kept / "ref.json").read_text("utf8"), "shared text")
        self.assertEqual(sorted(p.name for p in (root / "summaries").glob("*")), [kept + ".yaml", kept + ".yaml.cas.lock"])
        self.assertEqual(set(indexes.glob("*.sqlite3")), preserved)
        self.assertEqual(self.storage.vector_inventory("agent/logs", ["memory"], identity[0]), [])
        with self.storage.vectors("agent/logs", "memory", retained, 2) as db:
            known = db.known(["keep", "original"])
            self.assertEqual(set(known), {"keep"})
            self.assertEqual(db.scores([0, 1])[known["keep"]], 1)


class DispatchOwnershipTest(TicketFixture):
    def remote_worker(self):
        self.ctx.cfg["server"]["token"] = "fixture"
        _server.start(self.ctx, self.ctx.http)
        self.addCleanup(self.ctx.http.shutdown)
        origin = "http://127.0.0.1:%s" % self.ctx.http.server_port
        with patch.dict(os.environ, AI_NEW_STORE_URL=origin, AI_NEW_STORE_TOKEN="fixture",
                        AI_NEW_STORE_TLS_SHA256="", AI_NEW_NODE_ID="dispatch-worker"):
            worker = Context(Path.cwd())
            _build(worker, start_phase=False)
        self.addCleanup(worker.http.server_close)
        self.assertEqual(worker.cluster.register()["id"], "dispatch-worker")
        self.assertIsInstance(worker.storage, _remote.RemoteStorage)
        return worker

    @scripted_tools("ticket_note", "ticket_close")
    def test_remote_fork_keeps_ticket_updates_and_claims_on_the_worker(self):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", title="Recorded title")
        tid = ticket["id"]
        self.steps = iter(["Original answer", dict(here=[
            dict(name="ticket_note", arguments=dict(text="Worker note")),
            dict(name="ticket_close", arguments=dict(verdict="accepted"))])])
        self.run_ticket(ticket["pm"])
        self.invoke("ticket-note", id=tid, text="Later source note")
        before = self.invoke("ticket-get", id=tid)
        worker = self.remote_worker()
        worker.cfg["llm"]["profiles"]["pc"] = dict(model="fixture", context_length=16384)
        worker.api.substitute("llm.chat", self.fake_chat)
        with patch.object(worker.storage, "rpc", wraps=worker.storage.rpc) as rpc:
            result = worker.demand_engine.run_callable("ticket-fork", dict(id=tid, number=1, exchange=0))
        self.assertTrue(result["ok"], str(result)[:800])
        step = result["result"]
        self.assertEqual(step["state"], "returned")
        note, verdict = step["receipts"]
        self.assertTrue(note["ok"], note)
        self.assertTrue(verdict["ok"], verdict)
        self.assertEqual(json.loads(note["text"])["history_count"], 2)
        closed = json.loads(verdict["text"])
        self.assertEqual(closed["status"], "closed")
        self.assertEqual([h["text"] for h in closed["history"][:-1]], ["Recorded title", "Worker note"])
        routes = {c.args[0] for c in rpc.call_args_list}
        self.assertIn("cluster.store.journal.read", routes)
        self.assertFalse(routes.intersection({"store.write", "store.update", "store.remove", "cluster.store.publish",
                                              "cluster.store.claim.acquire"}), routes)
        self.assertEqual(self.invoke("ticket-get", id=tid), before)

    def test_dispatch_requires_confirmed_ownership_after_journal_commit(self):
        worker = self.remote_worker()
        server_call, rpc = self.ctx.node_rpc, worker.storage.rpc
        handler = self.ctx.http.RequestHandlerClass
        send = handler._json_ok
        renew = "cluster.store.claim.renew"
        release = "cluster.store.claim.release"

        def commit(route, payload):
            reply = server_call(route, payload)
            if route == "store.write":
                writes.append(payload["module"])
                if payload["module"] == "agent/logs" and case == "replaced":
                    old = payload["_claim"]
                    replacement = dict(old, token="replacement")
                    self.assertTrue(server_call(release, old)["released"])
                    self.assertTrue(server_call("cluster.store.claim.acquire", replacement)["acquired"])
                    replacements.append(replacement)
            if route == renew:
                confirmations.append((writes.copy(), reply["renewed"]))
            return reply

        def acknowledge(connection, body):
            if case == "lost" and "renewed" in body["result"]:
                connection.close_connection = True
                return
            send(connection, body)

        def delayed(route, payload):
            result = rpc(route, payload)
            if (case == "expired" and route == "store.write" and payload["module"] == "agent/logs"
                    or case == "late" and route == renew):
                claim, = _remote._CURRENT_CLAIMS.get()
                claim._deadline = time.monotonic()
            return result

        for case in ("valid", "expired", "replaced", "lost", "late"):
            with self.subTest(case=case):
                self.invoke("projects-create", name=case)
                args = dict(project=case, goal="Verify dispatch", request_id="once")
                writes, confirmations, replacements = [], [], []
                with patch.object(self.ctx, "node_rpc", commit), patch.object(handler, "_json_ok", acknowledge), \
                        patch.object(worker.storage, "rpc", delayed), \
                        patch.object(worker.runtime._session_pool, "submit", return_value=Future()) as submit:
                    response = worker.api.call("demand_engine.run", dict(id="ticket-create", input=args))
                self.assertEqual(writes, ["agent/tickets", "agent/logs"], response)
                result = response["result"]
                self.assertEqual((response["ok"], submit.call_count), (case == "valid", int(case == "valid")),
                                 result.get("applied"))
                self.assertEqual(confirmations, [] if case == "expired" else [(writes, case != "replaced")])
                first, second, dispatch = result["applied"]
                self.assertTrue(first["written"] and second["written"])
                self.assertEqual(dispatch["ok"], case == "valid")
                if case != "valid":
                    self.assertEqual(result["failed"], [2])
                    self.assertEqual((dispatch["kind"], result["code"]), ("dispatch", "dispatch_unverified"))
                    self.assertIn("The run was not queued", result["error"])
                    self.assertEqual(bool(result.get("outcome_unknown")), case == "lost")
                ticket, = self.invoke("ticket-list", project=case)["items"]
                journal = self.ctx.api.call("tickets.journal", dict(id=ticket["pm"]))["value"]
                self.assertEqual((journal["project"], journal["ticket"]), (case, ticket["id"]))
                if case == "valid":
                    self.assertEqual((dispatch["key"], dispatch["status"]), (journal["id"], "queued"))
                if case == "replaced":
                    newer, = replacements
                    self.assertTrue(server_call(release, newer)["released"])
                replay = self.invoke("ticket-create", **args)
                self.assertEqual((replay["reused"], replay["id"]), (True, ticket["id"]))
                self.ctx.runtime.dispatch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
