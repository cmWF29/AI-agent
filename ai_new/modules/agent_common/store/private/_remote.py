"""Remote store adapter for cluster nodes that cannot share the data filesystem.

A remote node keeps code and static module definitions locally but forwards every
``store.*`` route, journal, vector index and claim operation to the storage node
over the authenticated node RPC endpoint. The server side runs the same store
implementation against its local shared data root, so there is one source of truth
and no network filesystem dependency.
"""
from __future__ import annotations

from contextlib import contextmanager
import base64
import hashlib
import http.client
import json
import logging
import os
import ssl
import threading
import time
import urllib.parse
import uuid

from hive_policy import policy

from . import _branch

_LOG = logging.getLogger(__name__)
_LOCAL = threading.local()
_CLAIMS = {}
_CLAIMS_LOCK = threading.Lock()


def enabled():
    return bool(os.environ.get("AI_NEW_STORE_URL"))


class RpcError(RuntimeError):
    pass


def _claim_ttl():
    return max(policy.nodes.claim_ttl_floor_seconds,
               float(policy.nodes.lease_ttl_seconds) * policy.nodes.lease_claim_factor)


class Client:
    def __init__(self, ctx, url, token):
        self.ctx = ctx
        self.url = url.rstrip("/")
        self.token = token
        self.timeout = policy.nodes.remote_timeout_seconds

    def _connection(self):
        parsed = urllib.parse.urlsplit(self.url)
        conn = getattr(_LOCAL, "conn", None)
        key = (parsed.scheme, parsed.netloc, self.token)
        if conn is not None and getattr(_LOCAL, "key", None) == key:
            return conn
        if parsed.scheme == "https":
            raw = http.client.HTTPSConnection(
                parsed.hostname, parsed.port or 443, timeout=self.timeout,
                context=ssl._create_unverified_context())
        else:
            raw = http.client.HTTPConnection(parsed.hostname, parsed.port or 80, timeout=self.timeout)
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

    def call(self, route, payload):
        body = json.dumps({"route": route, "payload": payload}, ensure_ascii=False).encode("utf-8")
        parsed = urllib.parse.urlsplit(self.url)
        path = (parsed.path.rstrip("/") or "") + "/api/node/rpc"
        for attempt in range(policy.nodes.remote_attempts):
            conn = self._connection()
            try:
                conn.request("POST", path, body=body, headers={
                    "Content-Type": "application/json; charset=utf-8",
                    "X-Auth-Token": self.token,
                    "Connection": "keep-alive",
                })
                response = conn.getresponse()
                raw = response.read()
            except (OSError, http.client.HTTPException) as exc:
                self._drop()
                if attempt == 0:
                    continue
                raise RpcError("Store RPC connection failed: %s" % exc) from exc
            out = self.ctx.codec.yaml_decode(raw.decode("utf-8"))
            if response.status != 200 or not out.get("ok"):
                message = out.get("error") or raw.decode("utf-8", "replace")[:policy.nodes.remote_error_chars]
                if attempt == 0 and response.status >= 500:
                    self._drop()
                    continue
                raise RpcError(str(message))
            value = out.get("value") if isinstance(out.get("value"), dict) else {}
            return value.get("result")
        raise RpcError("Store RPC failed")


class RemoteJournal:
    def __init__(self, storage, module, ref):
        self.storage = storage
        self.module = module
        self.uid = str(uuid.UUID(ref["id"])) if ref else str(uuid.uuid4())
        self.revision = int(ref["revision"]) if ref else 0
        self.digest = None
        self.path = None

    def reference(self):
        return dict(id=self.uid, revision=self.revision + 1)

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

    def changes(self, bucket, after):
        if not self.revision:
            if after == 0:
                return {}
            raise ValueError("Invalid journal cursor.")
        return self._call("changes", bucket=bucket, after=after)

    def expand(self, records, bucket, reference):
        if not self.revision:
            return list(records)
        return self._call("expand", records=records, bucket=bucket, reference=reference)


class RemoteVectorIndex:
    def __init__(self, storage, collection, identity, dimensions):
        self.storage = storage
        self.collection = collection
        self.identity = json.dumps([1, collection, identity, dimensions], separators=(",", ":"))
        self.dimensions = dimensions
        self.private = False
        self.transient = identity is None
        self._ident = identity

    def detached(self):
        self.private = True
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def _call(self, op, **args):
        if self.private:
            raise RuntimeError("Private vector snapshots are not available on a remote store node.")
        return self.storage.rpc("cluster.store.vector." + op, {
            "collection": self.collection, "identity": self._ident,
            "dimensions": self.dimensions, **args})

    def cursor(self):
        return self._call("cursor")

    @staticmethod
    def content_key(text):
        return hashlib.sha256(text.encode()).hexdigest()

    def known(self, digests):
        return self._call("known", digests=list(digests or []))

    def update(self, vectors, *, expected=None, revision=None, owners=(), passages=()):
        if not vectors and revision is None:
            return
        return self._call("update", vectors=vectors, expected=expected, revision=revision,
                          owners=list(owners), passages=[list(row) for row in passages])

    def centroids(self, groups):
        return self._call("centroids", groups=groups)

    def scores(self, target, ids=None):
        return self._call("scores", target=list(target), ids=None if ids is None else list(ids))

    def ranking(self, target, view, filters, exact="", revision=None):
        return self._call("ranking", target=list(target), view=view, filters=filters,
                          exact=exact, revision=revision)


class RemoteClaim:
    """Cross-node claim held by a timed lease with a lightweight renewal thread."""

    def __init__(self, storage, module, key, inspecting=False):
        self.storage = storage
        self.module = module
        self.key = str(key)
        self.inspecting = bool(inspecting)
        self.token = "%s:%s" % (os.getpid(), uuid.uuid4().hex)
        self.acquired = False
        self._stop = threading.Event()
        self._thread = None

    def __enter__(self):
        row = self.storage.rpc("cluster.store.claim.acquire", {
            "module": self.module, "key": self.key, "token": self.token,
            "inspecting": self.inspecting})
        self.acquired = bool(row.get("acquired"))
        if self.acquired and not self.inspecting:
            self._thread = threading.Thread(target=self._renew, daemon=True, name="remote-claim")
            self._thread.start()
        return self.acquired

    def _renew(self):
        delay = max(policy.nodes.renew_min_seconds,
                    min(policy.nodes.renew_max_seconds, self.storage.claim_ttl / policy.nodes.renew_divisor))
        while not self._stop.wait(delay):
            try:
                self.storage.rpc("cluster.store.claim.renew", {
                    "module": self.module, "key": self.key, "token": self.token})
            except Exception:  # noqa: BLE001 - next tick or server expiry handles loss
                continue

    def __exit__(self, *exc):
        self._stop.set()
        if self.acquired and not self.inspecting:
            try:
                self.storage.rpc("cluster.store.claim.release", {
                    "module": self.module, "key": self.key, "token": self.token})
            except Exception:  # noqa: BLE001 - lease expiry is the fallback
                pass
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

    # Static definitions and config paths remain on the node.
    def own(self, anchor):
        return self.local.own(anchor)

    def path(self, key, default):
        return self.local.path(key, default)

    def checkpoint_root(self):
        return self.local.checkpoint_root()

    def next_seq(self, bucket, baseline):
        return self.rpc("store.next_seq", {"bucket": bucket, "baseline": baseline})["seq"]

    def claim(self, module, key, *, inspecting=False):
        return RemoteClaim(self, module, key, inspecting=inspecting)

    def journal(self, module, ref=None):
        return RemoteJournal(self, module, ref)

    def vectors(self, module, collection, identity, dimensions):
        return RemoteVectorIndex(self, collection, identity, dimensions)

    def publish(self, module, path, journal, expected, head, changes):
        row = self.rpc("cluster.store.publish", {
            "module": module, "path": path, "uid": journal.uid,
            "revision": journal.revision, "expected": expected, "head": head,
            "changes": [list(item) for item in changes]})
        if row.get("ok"):
            journal.revision += 1
        return row

    def fork_workspace(self, ticket, inventory=None, *, sources=()):
        space = _branch.Workspace(ticket, inventory)
        material = list(sources)
        if material:
            rows = self.rpc("cluster.store.sources", {"sources": [list(item) for item in material]})
            for row in rows or []:
                module, rel = row["module"], row["path"]
                target = space.data / module / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(base64.b64decode(row["content"]))
        return space

    def history_inventory(self, owners, rows, detached, tickets):
        return self.rpc("cluster.store.history_inventory", {
            "owners": list(owners), "rows": rows, "detached": detached, "tickets": tickets})

    def erase_session_indexes(self, project, ticket, sid, ref):
        return self.rpc("cluster.store.erase_session_indexes", {
            "project": project, "ticket": ticket, "sid": sid, "ref": ref})

    def remove_unowned_history(self, plan):
        return self.rpc("cluster.store.remove_unowned_history", {"plan": plan})

    def unused_sources(self, removed, retained):
        rows = self.rpc("cluster.store.unused_sources", {
            "removed": list(removed), "retained": list(retained)})
        return set(rows or [])


def _local_route(name, ctx, payload):
    from . import _panel
    handlers = {
        "store.id": _panel._route_id,
        "store.exists": _panel._route_exists,
        "store.read": _panel._route_read,
        "store.write": _panel._route_write,
        "store.update": _panel._route_update,
        "store.cas": _panel._route_cas,
        "store.remove": _panel._route_remove,
        "store.glob": _panel._route_glob,
        "store.walk": _panel._route_walk,
        "store.walk_text": _panel._route_walk_text,
        "store.read_text": _panel._route_read_text,
        "store.write_text": _panel._route_write_text,
        "store.remove_dir": _panel._route_remove_dir,
        "store.read_page": _panel._route_read_page,
        "store.read_bytes": _panel._route_read_bytes,
        "store.write_bytes": _panel._route_write_bytes,
        "store.workspace": _panel._route_workspace,
        "store.ticket_output": _panel._route_ticket_output,
        "store.write_workspace_text": _panel._route_write_workspace_text,
    }
    fn = handlers[name]
    return fn(payload) if name == "store.id" else fn(ctx, payload)


def _write_workspace_text(storage, ctx, payload):
    """Write to this node's ticket workspace, then mirror the artifact to shared storage."""
    from pathlib import Path
    from . import _files
    pid = str(payload.get("project") or "").strip()
    tid = str(payload.get("ticket") or "").strip()
    rel = str(payload.get("path") or "").replace("\\", "/").lstrip("/")
    text = str(payload.get("text") or "")
    if not pid or not rel:
        return {"ok": False, "code": "missing_scope"}
    ws = ctx.api.call("projects.workspace", {"id": pid, "ticket": tid}, caller=None)
    if not ws.get("ok"):
        return {"ok": False, "code": ws.get("code") or "workspace_unavailable",
                "error": ws.get("error") or ""}
    if ws.get("mode") != "root":
        mp = payload.get("module_path") or ("projects/%s/tickets/%s/%s" % (pid, tid, rel))
        return storage.rpc("store.write_text", {"module": "agent/artifacts", "path": mp, "text": text})
    if ".." in rel.split("/"):
        return {"ok": False, "code": "path_escape"}
    base = Path(ws["dirs"]["tickets"] if tid else ws["dirs"]["artifacts"])
    target = (base / rel).resolve(strict=False)
    root = Path(ws["root"]).resolve(strict=False)
    try:
        target.relative_to(root)
    except ValueError:
        return {"ok": False, "code": "escape"}
    _files.ensure_dir(target.parent)
    _files.write_text_atomic(target, text)
    mp = payload.get("module_path") or ("projects/%s/tickets/%s/%s" % (pid, tid, rel))
    storage.rpc("store.write_text", {"module": "agent/artifacts", "path": mp, "text": text})
    return {"ok": True, "written": True, "path": str(target)}


def proxy_route(name, storage, ctx, payload):
    """Keep checkpoint snapshots and node-local workspaces on the executing node."""
    if name == "store.write_workspace_text":
        return _write_workspace_text(storage, ctx, payload)
    if _branch.active.get() or name in ("store.workspace", "store.ticket_output"):
        return _local_route(name, ctx, payload)
    return storage.rpc(name, payload)


# ---------------------------------------------------------------- server side
def _journal(ctx, module, uid, revision):
    from ._journal import Journal
    from ._panel import _dir_of
    return Journal(_dir_of(module, ctx.data_root) / "journals", {"id": uid, "revision": int(revision or 0)})


def _vector(ctx, payload):
    from ._vectors import VectorIndex
    from ._panel import _source_dir
    root = _source_dir("agent/logs", ctx.data_root) / "vectors"
    return VectorIndex(root, payload["collection"], payload["identity"], int(payload["dimensions"]))


def _claim_prune(now):
    expired = [key for key, row in _CLAIMS.items() if row["expires"] <= now]
    for key in expired:
        _CLAIMS.pop(key, None)


def server_call(ctx, route, payload):
    """Execute one storage RPC against the server's real shared data root."""
    payload = payload or {}
    if route.startswith("store."):
        return _local_route(route, ctx, payload)
    if route == "cluster.store.journal.first_revision":
        log = _journal(ctx, payload["module"], payload["uid"], payload["revision"])
        return log.first_revision(payload["bucket"], payload["key"])
    if route == "cluster.store.journal.read":
        log = _journal(ctx, payload["module"], payload["uid"], payload["revision"])
        return log.read(payload["bucket"], payload.get("key"))
    if route == "cluster.store.journal.changes":
        log = _journal(ctx, payload["module"], payload["uid"], payload["revision"])
        return log.changes(payload["bucket"], int(payload["after"]))
    if route == "cluster.store.journal.expand":
        log = _journal(ctx, payload["module"], payload["uid"], payload["revision"])
        return log.expand(payload["records"], payload["bucket"], payload["reference"])
    if route == "cluster.store.publish":
        log = _journal(ctx, payload["module"], payload["uid"], payload["revision"])
        return ctx.storage.publish(payload["module"], payload["path"], log,
                                   payload["expected"], payload["head"], payload["changes"])
    if route.startswith("cluster.store.vector."):
        op = route.rsplit(".", 1)[1]
        index = _vector(ctx, payload)
        with index as db:
            if op == "cursor":
                return db.cursor()
            if op == "known":
                return db.known(set(payload.get("digests") or []))
            if op == "update":
                return db.update(payload.get("vectors") or {}, expected=payload.get("expected"),
                                 revision=payload.get("revision"),
                                 owners=tuple(payload.get("owners") or ()),
                                 passages=tuple(tuple(row) for row in payload.get("passages") or ()))
            if op == "centroids":
                return db.centroids(payload["groups"])
            if op == "scores":
                ids = payload.get("ids")
                return db.scores(payload["target"], None if ids is None else set(map(int, ids)))
            if op == "ranking":
                return db.ranking(payload["target"], payload["view"], payload.get("filters") or {},
                                  payload.get("exact") or "", payload.get("revision"))
        raise ValueError("Unknown vector operation.")
    if route.startswith("cluster.store.claim."):
        op = route.rsplit(".", 1)[1]
        key = "%s:%s" % (payload.get("module"), payload.get("key"))
        now = time.time()
        with _CLAIMS_LOCK:
            _claim_prune(now)
            row = _CLAIMS.get(key)
            if op == "acquire":
                inspecting = bool(payload.get("inspecting"))
                if inspecting:
                    return {"acquired": row is None}
                if row is not None and row["token"] != payload.get("token"):
                    return {"acquired": False}
                ttl = _claim_ttl()
                _CLAIMS[key] = {"token": payload.get("token"), "expires": now + ttl}
                return {"acquired": True}
            if op == "renew":
                if row is not None and row["token"] == payload.get("token"):
                    row["expires"] = now + _claim_ttl()
                    return {"renewed": True}
                return {"renewed": False}
            if op == "release":
                if row is not None and row["token"] == payload.get("token"):
                    _CLAIMS.pop(key, None)
                    return {"released": True}
                return {"released": False}
        raise ValueError("Unknown claim operation.")
    if route == "cluster.store.sources":
        from ._panel import _dir_of
        out = []
        for module, pattern in payload.get("sources") or []:
            base = _dir_of(module, ctx.data_root)
            for path in base.glob(pattern):
                if path.is_file():
                    out.append({"module": module, "path": path.relative_to(base).as_posix(),
                                "content": base64.b64encode(path.read_bytes()).decode("ascii")})
        return out
    if route == "cluster.store.history_inventory":
        return ctx.storage.history_inventory(payload["owners"], payload["rows"],
                                             payload["detached"], payload["tickets"])
    if route == "cluster.store.erase_session_indexes":
        return ctx.storage.erase_session_indexes(payload.get("project"), payload.get("ticket"),
                                                 payload.get("sid"), payload.get("ref"))
    if route == "cluster.store.remove_unowned_history":
        return ctx.storage.remove_unowned_history(payload["plan"])
    if route == "cluster.store.unused_sources":
        return sorted(ctx.storage.unused_sources(payload["removed"], payload["retained"]))
    raise ValueError("Unknown remote store operation: %s" % route)