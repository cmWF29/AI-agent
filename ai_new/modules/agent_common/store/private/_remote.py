"""Remote store adapter for cluster nodes that cannot share the data filesystem.

A remote node keeps code and static module definitions locally but forwards every
``store.*`` route, journal, vector index and claim operation to the storage node
over the authenticated node RPC endpoint. The server side runs the same store
implementation against its local shared data root, so there is one source of truth
and no network filesystem dependency.
"""
from __future__ import annotations

from contextlib import ExitStack
from contextvars import ContextVar
import base64
import hashlib
import hmac
import http.client
import ipaddress
import json
import logging
import math
import os
import sqlite3
import ssl
import struct
import threading
import time
import urllib.parse
import uuid

from hive_policy import knowledge_transfer, module_text, policy

from . import _branch, _vectors, _xlock
from ._journal import JournalCursor

_LOG = logging.getLogger(__name__)
_LOCAL = threading.local()
_CURRENT_CLAIMS = ContextVar("remote_store_claims", default=())

# Missing entries are intentionally treated as mutations.
_READS = frozenset({
    "store.exists", "store.read", "store.read_heads", "store.checkpoint_available", "store.glob", "store.walk", "store.walk_text",
    "store.read_text", "store.read_page", "store.read_bytes",
    "cluster.store.time", "cluster.store.journal.first_revision", "cluster.store.journal.read",
    "cluster.store.journal.changes", "cluster.store.journal.expand",
    "cluster.store.vector.cursor", "cluster.store.vector.known", "cluster.store.vector.scores",
    "cluster.store.vector.ranking", "cluster.store.vector.lookup", "cluster.store.vector_inventory",
    "cluster.store.sources", "cluster.store.history_inventory",
})


def enabled():
    return bool(os.environ.get("AI_NEW_STORE_URL"))


class RpcError(RuntimeError):
    def __init__(self, message, *, outcome_unknown=False, reason=None):
        super().__init__(message)
        self.outcome_unknown = outcome_unknown
        self.reason = reason


def _claim_ttl():
    return max(policy.nodes.claim_ttl_floor_seconds,
               float(policy.nodes.lease_ttl_seconds) * policy.nodes.lease_claim_factor)


class _PinnedConnection(http.client.HTTPSConnection):
    """Verify the explicitly trusted DER identity before sending HTTP headers on every socket."""

    def __init__(self, host, port, timeout, pin):
        self.pin = pin
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        super().__init__(host, port, timeout=timeout, context=context)

    def connect(self):
        super().connect()
        try:
            cert = self.sock.getpeercert(binary_form=True)
            if not cert or not hmac.compare_digest(hashlib.sha256(cert).digest(), self.pin):
                raise ssl.SSLCertVerificationError("Storage certificate pin mismatch.")
        except BaseException:
            self.close()
            raise


def _loopback(host):
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host == "localhost"


class Client:
    def __init__(self, ctx, url, token):
        self.ctx = ctx
        self.url = url.rstrip("/")
        self.token = token
        self.timeout = policy.nodes.remote_timeout_seconds
        self.parsed = urllib.parse.urlsplit(self.url)
        if (self.parsed.scheme not in ("http", "https") or not self.parsed.hostname or
                self.parsed.username is not None or self.parsed.query or self.parsed.fragment):
            raise ValueError("Set AI_NEW_STORE_URL to the storage node origin.")
        if self.parsed.scheme == "http" and not _loopback(self.parsed.hostname):
            raise ValueError("Remote storage requires HTTPS outside loopback.")
        pin = os.environ.get("AI_NEW_STORE_TLS_SHA256", "").strip()
        self.pin = bytes.fromhex(pin.replace(":", "")) if pin else None
        if pin and (len(self.pin) != hashlib.sha256().digest_size or self.parsed.scheme != "https"):
            raise ValueError("AI_NEW_STORE_TLS_SHA256 requires HTTPS and a SHA-256 certificate fingerprint.")

    def _connection(self):
        parsed = self.parsed
        conn = getattr(_LOCAL, "conn", None)
        key = (parsed.scheme, parsed.netloc, self.token, self.pin, self.timeout)
        if conn is not None and getattr(_LOCAL, "key", None) == key:
            return conn
        self._drop()
        if self.pin:
            raw = _PinnedConnection(parsed.hostname, parsed.port, self.timeout, self.pin)
        elif parsed.scheme == "https":
            raw = http.client.HTTPSConnection(parsed.hostname, parsed.port, timeout=self.timeout,
                                               context=ssl.create_default_context())
        else:
            raw = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=self.timeout)
        _LOCAL.conn = raw
        _LOCAL.key = key
        return raw

    def _drop(self):
        conn = getattr(_LOCAL, "conn", None)
        if conn is not None:
            try:
                conn.close()
            except OSError:
                pass
        _LOCAL.conn = None
        _LOCAL.key = None

    @staticmethod
    def _timeout(conn, seconds):
        conn.timeout = seconds
        if conn.sock is not None:
            conn.sock.settimeout(seconds)

    def call(self, route, payload):
        lookup = route == "store.id" and payload.get("timeout") is not None
        read = route in _READS or lookup
        # Only ordinary reads may schedule another request after the initial send.
        retries = iter(range(1, policy.nodes.remote_attempts)) if read and not lookup else iter(())
        claims = [c for c in _CURRENT_CLAIMS.get() if c.storage.client is self]
        if claims and not route.startswith("cluster.store.claim."):
            for claim in claims:
                claim.check()
            if not read:
                payload = dict(payload, _claim=claims[-1].reference())
                if len(claims) > 1:
                    payload["_outer_claims"] = [c.reference() for c in claims[:-1]]
        if route in ("store.cas", "store.update", "cluster.store.publish"):
            from ._panel import _EXECUTION
            if binding := _EXECUTION.get():
                payload = dict(payload, _execution=binding)
        body = json.dumps({"route": route, "payload": payload}, ensure_ascii=False).encode("utf-8")
        path = (self.parsed.path.rstrip("/") or "") + "/api/node/rpc"
        admission = payload if lookup else None
        if route == "cluster.store.claim.acquire":
            admission = payload.get("queue")
        while True:
            conn = self._connection()
            try:
                if admission:
                    self._timeout(conn, min(self.timeout, admission.get("timeout", policy.storage.lock_seconds)))
                conn.request("POST", path, body=body, headers={
                    "Content-Type": "application/json; charset=utf-8",
                    "X-Auth-Token": self.token,
                    **({"X-Hive-Transfer": "knowledge"} if knowledge_transfer(route, payload, node=True) else {}),
                    "Connection": "keep-alive",
                })
                response = conn.getresponse()
                raw = response.read()
                if admission:
                    self._timeout(conn, self.timeout)
            except ssl.SSLCertVerificationError as exc:
                self._drop()
                raise RpcError("Storage TLS verification failed: %s" % exc) from exc
            except (OSError, http.client.HTTPException) as exc:
                self._drop()
                if next(retries, None) is not None:
                    continue
                detail = "read failed" if read else "write outcome unknown; no automatic retry"
                raise RpcError("Store RPC %s %s: %s" % (route, detail, exc), outcome_unknown=not read,
                               reason=getattr(exc, "strerror", None) or type(exc).__name__) from exc
            out = self.ctx.codec.yaml_decode(raw.decode("utf-8", "replace"))
            value = out.get("value") if isinstance(out.get("value"), dict) else {}
            if response.status != 200 or not out.get("ok") or not value.get("ok") or "result" not in value:
                message = value.get("error") or out.get("error") or raw.decode("utf-8", "replace")
                if response.status == 413 and value.get("code") == "payload_too_large":
                    self._drop()
                    raise RpcError(f"Store RPC {route} rejected: {message}")
                if response.status >= 500 and next(retries, None) is not None:
                    self._drop()
                    continue
                detail = "" if read else " Write outcome unknown. No automatic retry."
                raise RpcError(str(message)[:policy.nodes.remote_error_chars] + detail, outcome_unknown=not read,
                               reason=value.get("code") or http.client.responses.get(response.status))
            return value["result"]


class RemoteJournal(JournalCursor):
    def lookup_text(self, identity, **request):
        return self._call("lookup_text", identity=identity, request=request)

    def __init__(self, storage, module, ref):
        super().__init__(ref)
        self.storage = storage
        self.module = module
        self.path = None

    def _call(self, op, **args):
        return self.storage.rpc("cluster.store.journal." + op, {
            "module": self.module, "uid": self.uid, "revision": self.revision, **args})

    def first_revision(self, bucket, key):
        if not self.revision:
            return None
        return self._call("first_revision", bucket=bucket, key=key)

    def read(self, bucket, key=None):
        if not self.revision:
            return {}
        return self._call("read", bucket=bucket, key=key)

    def changes(self, bucket, after, *, keys_only=False):
        if not self.has_changes(after):
            return {}
        return self._call("changes", bucket=bucket, after=after, keys_only=keys_only)

    def _numbered(self, bucket, first, last, fields):
        return self._call("read", bucket=bucket, first=first, last=last, fields=list(fields))

    def expand(self, records, bucket, reference):
        if not self.revision:
            return list(records)
        return self._call("expand", records=records, bucket=bucket, reference=reference)


class _PrivateIndex(_vectors.VectorIndex):
    """Keep private rows in RAM and import only content-addressed shared embeddings."""

    def __init__(self, remote):
        from pathlib import Path
        super().__init__(Path(), remote.collection, remote._ident, remote.dimensions)
        self.transient = True
        self.private = True
        self.remote = remote
        space = _branch.active.get()
        self.seeds = space.vector_cache.setdefault(self.identity, {}) if space else {}

    def known(self, digests):
        wanted = set(digests)
        present = super().known(wanted)
        missing = wanted - present.keys()
        if not missing or self.remote.collection == "memory" or self.remote.transient:
            return present
        fetch = missing - self.seeds.keys()
        if fetch:
            if self.remote.collection == "knowledge":
                try:
                    packed = self.remote._call("lookup", digests=sorted(fetch), existing=True)
                except (RpcError, ValueError, sqlite3.Error):
                    # A later live replacement must not invalidate this branch.
                    packed = {}
            else:
                packed = self.remote._call("lookup", digests=sorted(fetch))
            for key in fetch:
                self.seeds[key] = (struct.unpack(f"<{self.dimensions}f", base64.b64decode(packed[key]))
                                   if key in packed else None)
        vectors = {key: self.seeds[key] for key in missing if self.seeds[key] is not None}
        if vectors:
            self.update(vectors)
            present.update(super().known(vectors))
        return present


class RemoteVectorIndex:
    def __init__(self, storage, collection, identity, dimensions):
        self.storage = storage
        self.collection = collection
        self.identity = _vectors.index_identity(collection, identity, dimensions)
        self.dimensions = dimensions
        self.private = False
        self.existing = False
        self.transient = identity is None
        self._ident = identity

    def detached(self):
        return _PrivateIndex(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def _call(self, op, **args):
        if self.existing:
            args["existing"] = True
        return self.storage.rpc("cluster.store.vector." + op, {
            "collection": self.collection, "identity": self._ident,
            "dimensions": self.dimensions, **args})

    def cursor(self):
        return self._call("cursor")

    @property
    def disabled(self):
        return self._call("cursor", disabled=True)

    @property
    def evicted(self):
        return self._call("cursor", evicted=True)

    def progress(self, *, include_failure=False, include_staging=False):
        return self._call("cursor", progress=True, include_failure=include_failure, include_staging=include_staging)

    def range_failed(self):
        return self._call("range_failed")

    def resume(self, vectors, **options):
        return self.update(vectors, existing=True, **options)

    def existing_known(self, digests):
        return self._call("known", digests=list(digests), existing=True)

    @staticmethod
    def content_key(text):
        return hashlib.sha256(text.encode()).hexdigest()

    def known(self, digests):
        return self._call("known", digests=list(digests or []))

    def embeddings(self, digests):
        return {key: base64.b64decode(value, validate=True) for key, value in
                self._call("lookup", digests=list(digests)).items()}

    def update(self, vectors, *, expected=None, revision=None, owners=(), passages=(),
               expected_pending=None, pending=None, existing=False, observe_progress=False, seen_failure=None,
               promote=False, staging=None, expected_staging=None, checklist_catalog=None):
        if not vectors and revision is None and not staging:
            return
        packed = {key: base64.b64encode(struct.pack(f"<{self.dimensions}f", *vec)).decode("ascii")
                  for key, vec in vectors.items()}
        return self._call("update", vectors=packed, expected=expected, revision=revision, checklist_catalog=checklist_catalog,
                          expected_pending=expected_pending, pending=pending, existing=existing,
                          observe_progress=observe_progress, seen_failure=seen_failure, promote=promote,
                          staging=staging, expected_staging=expected_staging,
                          owners=list(owners), passages=[list(row) for row in passages])

    def scores(self, target, ids=None):
        scores = self._call("scores", target=list(target), ids=None if ids is None else list(ids))
        return {int(key): score for key, score in scores.items()}

    def ranking(self, target, view, filters, exact="", revision=None):
        return self._call("ranking", target=list(target), view=view, filters=filters,
                          exact=exact, revision=revision)

    def warm(self, keys, revision=None):
        return self._call("warm", keys=list(keys), revision=revision)

    def promote(self, vectors, passages, revision):
        return self.update(vectors, revision=revision, expected=revision, passages=passages,
                           existing=True, promote=True)


class RemoteClaim:
    """Cross-node claim held by a timed lease with a lightweight renewal thread."""

    def __init__(self, storage, module, key, inspecting=False, queue=None):
        self.storage = storage
        self.module = module
        self.key = str(key)
        self.inspecting = bool(inspecting)
        self.queue = queue
        self.token = "%s:%s" % (os.getpid(), uuid.uuid4().hex)
        self.acquired = False
        self._stop = threading.Event()
        self._thread = None
        self._deadline = None
        self._binding = None

    def reference(self):
        return {"module": self.module, "key": self.key, "token": self.token}

    def check(self):
        if self._stop.is_set() or self._deadline is None or time.monotonic() >= self._deadline:
            raise RpcError(module_text("agent_common/store", "lost_claim"))

    def __enter__(self):
        started = time.monotonic()
        request = dict(self.reference(), inspecting=self.inspecting)
        if self.queue is not None:
            request["queue"] = self.queue
        row = self.storage.rpc("cluster.store.claim.acquire", request)
        if not isinstance(row, dict) or type(row.get("acquired")) is not bool:
            raise RpcError(module_text("agent_common/store", "bad_claim"), outcome_unknown=True)
        self.acquired = row["acquired"]
        if self.queue is not None:
            epoch = row.get("epoch")
            self.queue["epoch"] = epoch if _xlock.valid_epoch(epoch) else None
        if self.acquired and not self.inspecting:
            try:
                self._deadline = started + self.storage.claim_ttl
                self.check()
                self._binding = _CURRENT_CLAIMS.set((*_CURRENT_CLAIMS.get(), self))
                self._thread = threading.Thread(target=self._renew, daemon=True, name="remote-claim")
                self._thread.start()
            except BaseException:
                self.__exit__()
                raise
        return self.acquired

    def _lost(self):
        if not self._stop.is_set():
            self._stop.set()
            runtime = getattr(self.storage.ctx, "runtime", None)
            if self.module == "agent/logs" and runtime and hasattr(runtime, "signal_stop"):
                runtime.signal_stop(self.key)

    def confirm(self):
        if self._deadline is not None and time.monotonic() >= self._deadline:
            self._lost()
            self._release()
        self.check()
        started = time.monotonic()
        result = self.storage.rpc("cluster.store.claim.renew", self.reference())
        if not isinstance(result, dict) or type(result.get("renewed")) is not bool:
            raise RpcError(module_text("agent_common/store", "bad_claim"), outcome_unknown=True)
        if not result["renewed"] or time.monotonic() >= self._deadline:
            self._lost()
            if result["renewed"]:
                self._release()
            self.check()
        self._deadline = max(self._deadline, started + self.storage.claim_ttl)
        self.check()

    def _renew(self):
        delay = max(policy.nodes.renew_min_seconds,
                    min(policy.nodes.renew_max_seconds, self.storage.claim_ttl / policy.nodes.renew_divisor))
        while not self._stop.wait(delay):
            try:
                self.confirm()
            except Exception:
                if self._stop.is_set():
                    return
                _LOG.warning("Claim renewal failed for %s.", self.key, exc_info=True)
                remaining = self._deadline - time.monotonic()
                if remaining <= policy.nodes.renew_min_seconds:
                    self._lost()
                    return
                delay = policy.nodes.renew_min_seconds

    def _release(self):
        try:
            self.storage.rpc("cluster.store.claim.release", self.reference())
        except Exception:
            _LOG.warning("Claim release failed for %s. Waiting for expiry.", self.key, exc_info=True)

    def __exit__(self, *exc):
        self._stop.set()
        if self.acquired and not self.inspecting:
            if self._binding is not None:
                _CURRENT_CLAIMS.reset(self._binding)
            self._release()
        return False


class RemoteStorage:
    """Storage facade that keeps static module data local and runtime state remote."""

    def __init__(self, ctx, client, local_storage):
        self.ctx = ctx
        self.client = client
        self.local = local_storage
        self.claim_ttl = _claim_ttl()

    def rpc(self, route, payload):
        return self.client.call(route, payload)

    def server_time(self):
        return float(self.rpc("cluster.store.time", {})["ts"])

    def execution(self, binding):
        from ._panel import execution
        return execution(binding)

    def message_catalog(self, module):
        if _branch.active.get():
            return self.local.message_catalog(module)
        return self.rpc("store.read", dict(module=module, path="messages.yaml"))["value"]

    # Static definitions and config paths remain on the node.
    def own(self, anchor):
        return self.local.own(anchor)

    def path(self, key, default):
        return self.local.path(key, default)

    def checkpoint_root(self):
        return self.local.checkpoint_root()

    def next_seq(self, bucket, baseline):
        if _branch.active.get():
            return self.local.next_seq(bucket, baseline)
        return self.rpc("store.next_seq", {"bucket": bucket, "baseline": baseline})["seq"]

    def check_claims(self):
        """Verify every current token with its storage node before dispatch."""
        for claim in _CURRENT_CLAIMS.get():
            if claim.storage is self:
                claim.confirm()

    def claim(self, module, key, *, inspecting=False, queue=None):
        if _branch.active.get():
            return self.local.claim(module, key, inspecting=inspecting, queue=queue)
        return RemoteClaim(self, module, key, inspecting=inspecting, queue=queue)

    def journal(self, module, ref=None):
        if _branch.active.get():
            return self.local.journal(module, ref)
        return RemoteJournal(self, module, ref)

    def vector_inventory(self, module, collections, owner=None):
        if module != "agent/logs":
            raise ValueError(module_text("agent_common/store", "vector_owner"))
        return self.rpc("cluster.store.vector_inventory", dict(collections=collections, owner=owner))

    def vectors(self, module, collection, identity, dimensions):
        if module != "agent/logs":
            raise ValueError(module_text("agent_common/store", "vector_owner"))
        index = RemoteVectorIndex(self, collection, identity, dimensions)
        return index.detached() if _branch.active.get() or index.transient else index

    def prune_checklists(self, expected, keep):
        if not _branch.active.get():
            return self.rpc("cluster.store.prune_checklists", dict(expected=expected, keep=list(keep)))

    def publish_checklists(self, expected, db, vectors):
        if not _branch.active.get():
            return db.update(vectors, checklist_catalog=expected)

    def prune_knowledge(self, project, keep_revision=None):
        if not _branch.active.get():
            return self.rpc("cluster.store.prune_knowledge", dict(project=project, keep_revision=keep_revision))

    def publish(self, module, path, journal, expected, head, changes):
        if _branch.active.get():
            if isinstance(journal, RemoteJournal):
                raise ValueError(module_text("agent_common/store", "live_journal"))
            return self.local.publish(module, path, journal, expected, head, changes)
        revision = journal.next_revision(head)
        row = self.rpc("cluster.store.publish", {
            "module": module, "path": path, "uid": journal.uid,
            "revision": journal.revision, "expected": expected, "head": head,
            "changes": [list(item) for item in changes]})
        if row.get("ok"):
            journal.revision = revision
        return row

    def fork_workspace(self, ticket, inventory=None, *, sources=()):
        space = _branch.Workspace(ticket, inventory, storage=self)
        material = list(sources)
        try:
            rows = self.rpc("cluster.store.sources", {"sources": [list(item) for item in material]}) if material else []
            for row in rows or []:
                module, rel = row["module"], row["path"]
                target = space.data / module / rel
                if not target.resolve().is_relative_to(space.data.resolve()):
                    raise ValueError(module_text("agent_common/store", "bad_checkpoint_source"))
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(base64.b64decode(row["content"]))
            return space
        except BaseException:
            space.close()
            raise

    def history_inventory(self, owners, rows, detached):
        if _branch.active.get():
            return self.local.history_inventory(owners, rows, detached)
        return self.rpc("cluster.store.history_inventory", {
            "owners": owners, "rows": rows, "detached": list(detached)})

    def erase_session_indexes(self, project, ticket, sid, ref):
        if _branch.active.get():
            return self.local.erase_session_indexes(project, ticket, sid, ref)
        return self.rpc("cluster.store.erase_session_indexes", {
            "project": project, "ticket": ticket, "sid": sid, "ref": ref})

    def remove_unowned_history(self, plan):
        if _branch.active.get():
            return self.local.remove_unowned_history(plan)
        return self.rpc("cluster.store.remove_unowned_history", {"plan": plan})


def _local_route(name, ctx, payload):
    from ._panel import ROUTES
    return ROUTES[name](ctx, payload)


def proxy_route(name, storage, ctx, payload):
    """Apply branch isolation before consulting the executing node's workspace."""
    if name == "store.read_text" and payload.get("module") == "agent/web":
        return _local_route(name, ctx, payload)
    if _branch.active.get() or name in ("store.workspace", "store.workspace_excerpt",
                                        "store.ticket_output", "store.write_workspace_text"):
        result = _local_route(name, ctx, payload)
        if (name == "store.read_text" and not result.get("exists")
                and payload.get("module") == "agent/logs" and _branch.active.get()):
            return storage.rpc(name, payload)
        return result
    return storage.rpc(name, payload)


# ---------------------------------------------------------------- server side
def _journal(ctx, module, uid, revision):
    from ._journal import Journal
    from ._panel import _dir_of
    return Journal(_dir_of(module, ctx.data_root) / "journals", {"id": uid, "revision": revision})


def _vector(ctx, payload):
    from ._vectors import VectorIndex
    from ._panel import _source_dir
    root = _source_dir("agent/logs", ctx.data_root) / "vectors"
    return VectorIndex(root, payload["collection"], payload["identity"], int(payload["dimensions"]))


def _claim_path(ctx, claim):
    from ._panel import _claim_path as path
    return path(ctx, claim["module"], str(claim["key"]))


def server_call(ctx, route, payload):
    """Reject a late write at the same lock that admits a replacement owner."""
    payload = dict(payload or {})
    claim = payload.pop("_claim", None)
    if claim is not None:
        # A project purge also holds each selected journal. A newer project
        # owner fences the purge even if every nested journal lease is valid.
        claims = [*payload.pop("_outer_claims", ()), claim]
        with ExitStack() as held:
            for item in sorted(claims, key=lambda c: (c["module"], c["key"])):
                held.enter_context(_xlock.lease_guard(_claim_path(ctx, item), item["token"]))
            return _serve(ctx, route, payload)
    return _serve(ctx, route, payload)


def _serve(ctx, route, payload):
    if binding := payload.pop("_execution", None):
        from ._panel import execution
        with execution(binding):
            return _serve(ctx, route, payload)
    if route == "cluster.store.time":
        return ctx.api.call("clock.now", {}, caller=None)
    if route.startswith("store."):
        return _local_route(route, ctx, payload)
    if route == "cluster.store.journal.first_revision":
        log = _journal(ctx, payload["module"], payload["uid"], payload["revision"])
        return log.first_revision(payload["bucket"], payload["key"])
    if route == "cluster.store.journal.read":
        log = _journal(ctx, payload["module"], payload["uid"], payload["revision"])
        if "first" in payload:
            return log.numbered(payload["bucket"], payload["first"], payload["last"], payload["fields"])
        return log.read(payload["bucket"], payload.get("key"))
    if route == "cluster.store.journal.changes":
        log = _journal(ctx, payload["module"], payload["uid"], payload["revision"])
        return log.changes(payload["bucket"], payload["after"], keys_only=payload.get("keys_only", False))
    if route == "cluster.store.journal.lookup_text":
        log = _journal(ctx, payload["module"], payload["uid"], payload["revision"])
        return log.lookup_text(payload["identity"], **payload["request"])
    if route == "cluster.store.journal.expand":
        log = _journal(ctx, payload["module"], payload["uid"], payload["revision"])
        return log.expand(payload["records"], payload["bucket"], payload["reference"])
    if route == "cluster.store.publish":
        log = _journal(ctx, payload["module"], payload["uid"], payload["revision"])
        return ctx.storage.publish(payload["module"], payload["path"], log,
                                   payload["expected"], payload["head"], payload["changes"])
    if route == "cluster.store.vector_inventory":
        return ctx.storage.vector_inventory("agent/logs", payload["collections"], payload.get("owner"))
    if route == "cluster.store.prune_checklists":
        return ctx.storage.prune_checklists(payload["expected"], payload["keep"])
    if route == "cluster.store.prune_knowledge":
        return ctx.storage.prune_knowledge(payload["project"], payload["keep_revision"])
    if route.startswith("cluster.store.vector."):
        op = route.rsplit(".", 1)[1]
        index = _vector(ctx, payload)
        if op == "lookup":
            if payload["collection"] == "knowledge" and payload.get("existing"):
                index.existing = True
            elif payload["collection"] in ("tools", "checklists"):
                index = index.detached()
            else:
                raise ValueError(module_text("agent_common/store", "bad_seed"))
            with index as db:
                return {key: base64.b64encode(raw).decode("ascii")
                        for key, raw in db.embeddings(payload["digests"]).items()}
        if payload["collection"] == "knowledge":
            index.existing = bool(payload.get("existing"))
        elif op == "known" and payload.get("existing"):
            return index.existing_known(payload["digests"])
        if op == "range_failed" and payload["collection"] == "memory":
            return index.range_failed()
        if op == "warm" and payload["collection"] == "memory":
            return index.warm(payload["keys"], payload.get("revision"))
        if op == "update":
            vectors = {key: struct.unpack(f"<{index.dimensions}f", base64.b64decode(value, validate=True))
                       for key, value in (payload.get("vectors") or {}).items()}
            options = dict(expected=payload.get("expected"), revision=payload.get("revision"),
                           expected_pending=payload.get("expected_pending"), pending=payload.get("pending"),
                           observe_progress=payload.get("observe_progress") is True,
                           seen_failure=payload.get("seen_failure"),
                           staging=payload.get("staging"), expected_staging=payload.get("expected_staging"),
                           owners=tuple(payload.get("owners") or ()),
                           passages=tuple(tuple(row) for row in payload.get("passages") or ()))
            if payload.get("promote"):
                return index.promote(vectors, options["passages"], options["revision"])
            if payload.get("existing"):
                return index.resume(vectors, **options)
            with index as db:
                if payload.get("checklist_catalog") is not None:
                    return ctx.storage.publish_checklists(payload["checklist_catalog"], db, vectors)
                return db.update(vectors, **options)
        # Pagination and diagnostics may arrive after the foreground lookup
        # exited. Read the same persisted snapshot without creating an empty one.
        existing = payload["collection"] == "memory" and (
            op == "ranking" or payload.get("evicted") or payload.get("existing"))
        with (index._reopen() if existing else index) as db:
            if op == "cursor":
                if payload.get("disabled"):
                    return db.disabled
                if payload.get("evicted"):
                    return db.evicted
                return db.progress(include_failure=payload.get("include_failure") is True,
                                   include_staging=payload.get("include_staging") is True) if payload.get("progress") else db.cursor()
            if op == "known":
                return db.known(set(payload.get("digests") or []))
            if op == "scores":
                ids = payload.get("ids")
                return db.scores(payload["target"], None if ids is None else set(map(int, ids)))
            if op == "ranking":
                return db.ranking(payload["target"], payload["view"], payload.get("filters") or {},
                                  payload.get("exact") or "", payload.get("revision"))
        raise ValueError(module_text("agent_common/store", "vector_operation"))
    if route.startswith("cluster.store.claim."):
        op = route.rsplit(".", 1)[1]
        path = _claim_path(ctx, payload)
        token = str(payload.get("token") or "")
        if not token:
            raise ValueError(module_text("agent_common/store", "owner_token"))
        if op == "acquire":
            queue = payload.get("queue")
            if queue is not None and (not isinstance(queue, dict) or set(queue) - {"group", "epoch", "timeout"}
                                      or not isinstance(queue.get("group"), str) or not queue["group"]
                                      or "epoch" in queue and not _xlock.valid_epoch(queue["epoch"])
                                      or "timeout" in queue and (type(queue["timeout"]) not in (int, float)
                                                                  or not math.isfinite(queue["timeout"])
                                                                  or queue["timeout"] <= 0)
                                      or payload.get("inspecting")):
                raise ValueError(module_text("agent_common/store", "bad_claim"))
            granted = _xlock.lease_acquire(path, token, _claim_ttl(),
                                            inspecting=bool(payload.get("inspecting")), queue=queue)
            return dict(acquired=granted, epoch=queue["epoch"]) if queue is not None else dict(acquired=granted)
        if op == "renew":
            return {"renewed": _xlock.lease_renew(path, token, _claim_ttl())}
        if op == "release":
            return {"released": _xlock.lease_release(path, token)}
        raise ValueError(module_text("agent_common/store", "claim_operation"))
    if route == "cluster.store.sources":
        from ._panel import source_files
        return [dict(module=module, path=rel, content=base64.b64encode(raw).decode("ascii"))
                for module, rel, raw in source_files(ctx, payload.get("sources") or ())]
    if route == "cluster.store.history_inventory":
        return ctx.storage.history_inventory(payload["owners"], payload["rows"], payload["detached"])
    if route == "cluster.store.erase_session_indexes":
        return ctx.storage.erase_session_indexes(payload.get("project"), payload.get("ticket"),
                                                 payload.get("sid"), payload.get("ref"))
    if route == "cluster.store.remove_unowned_history":
        return ctx.storage.remove_unowned_history(payload["plan"])
    raise ValueError(module_text("agent_common/store", "store_operation", route=route))
