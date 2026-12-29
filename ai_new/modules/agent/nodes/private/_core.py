"""Coordinate ticket leases through a shared storage owner or a shared filesystem."""
from __future__ import annotations

from hive_policy import (TicketRecords, execution_lease_path as _lease_path, module_text,
                         node_record_key, policy, valid_execution_lease)

import logging
import re
import threading

MODULE = "agent/nodes"
NODE_DIR = "nodes"
LEASE_DIR = "leases"
DESIRED_STATES = ("online", "draining", "offline")
CONTROL_ACTIONS = ("online", "drain", "offline", "remove")
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_LOG = logging.getLogger(__name__)


def _api(ctx, name, payload):
    return ctx.api.call(name, payload, caller=None) or {}


def _now(ctx):
    storage = getattr(ctx, "storage", None)
    if hasattr(type(storage), "server_time"):
        return storage.server_time()
    return _local_now(ctx)


def _local_now(ctx):
    return float(_api(ctx, "clock.now", {}).get("ts") or 0)


def _node_path(ident):
    return "%s/n-%s.yaml" % (NODE_DIR, node_record_key(ident))


def _invalid_lease():
    return dict(ok=False, code="lease_corrupt", error=module_text("agent_common/store", "lease_corrupt"))


def _read_doc(ctx, path):
    try:
        row = _api(ctx, "store.read", {"module": MODULE, "path": path})
    except Exception:  # noqa: BLE001 - damaged membership files stay isolated to their row
        return None
    value = row.get("value")
    return value if row.get("exists") and isinstance(value, dict) else None


def _cas_doc(ctx, path, before, value):
    try:
        return _api(ctx, "store.cas", {
            "module": MODULE, "path": path, "expected": before,
            "create": before is None, "value": value})
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "code": "store_error", "error": str(exc)}


def _glob_docs(ctx, pattern):
    try:
        row = _api(ctx, "store.glob", {"module": MODULE, "pattern": pattern})
    except Exception:  # noqa: BLE001
        return []
    return [str(item) for item in (row.get("items") or []) if str(item).endswith(".yaml")]


def _append_event(events, now, action, reason=""):
    rows = list(events or []) if isinstance(events, list) else []
    rows.append({"at": now, "action": str(action), "reason": str(reason or "")})
    return rows[-policy.nodes.event_limit:]


def local_config(ctx):
    """Resolve this process node identity without mutating shared configuration."""
    cfg = ctx.cfg if isinstance(getattr(ctx, "cfg", None), dict) else {}
    raw = cfg.get("nodes") if isinstance(cfg.get("nodes"), dict) else {}
    server = cfg.get("server") if isinstance(cfg.get("server"), dict) else {}
    port = server.get("port") if isinstance(server.get("port"), int) else 0
    ident = str(raw.get("id") or "").strip()
    if not ident or len(ident) > policy.nodes.id_chars or not _ID_RE.match(ident):
        ident = "node-%s" % port
    name = str(raw.get("name") or ident).strip() or ident
    host = str(server.get("host") or "127.0.0.1").strip()
    if host in ("0.0.0.0", "::", ""):
        host = "127.0.0.1"
    endpoint = str(raw.get("endpoint") or ("http://%s:%s" % (host, port))).strip()
    return {"id": ident, "name": name, "endpoint": endpoint, "port": port}


class Cluster:
    def __init__(self, ctx, config):
        self.ctx = ctx
        self.id = config["id"]
        self.name = config["name"]
        self.endpoint = config["endpoint"]
        self.port = config["port"]
        self._lock = threading.Lock()
        self._leases = {}
        self._admit = False
        self._stopping = threading.Event()
        self._heartbeat_lock = threading.Lock()
        self._thread = None
        self._scheduler = None
        self._started = False
        self._stop_local_spawned = False

    # ---- local admission -------------------------------------------------
    def admit(self):
        with self._lock:
            return bool(self._admit) and not self._stopping.is_set()

    def _sync_doc(self, doc):
        desired = doc.get("desired_state") if doc.get("desired_state") in DESIRED_STATES else "online"
        with self._lock:
            self._admit = desired == "online"
            if self._admit:
                self._stop_local_spawned = False

    def load(self):
        runtime = getattr(self.ctx, "runtime", None)
        active = set()
        if runtime is not None and hasattr(runtime, "active_keys"):
            try:
                active = set(runtime.active_keys())
            except Exception:  # noqa: BLE001
                active = set()
        out = {"active_sessions": len(active)}
        if runtime is not None and hasattr(runtime, "model_activity"):
            try:
                stats = runtime.model_activity(active)
                out.update(queued=stats.get("queued_runs") or 0,
                           inference=stats.get("inference") or 0,
                           embeddings=stats.get("embeddings") or 0)
            except Exception:  # noqa: BLE001
                pass
        return out

    # ---- membership ------------------------------------------------------
    def _node_doc(self, existing, now, event=None):
        prev = existing if isinstance(existing, dict) else {}
        desired = prev.get("desired_state") if prev.get("desired_state") in DESIRED_STATES else "online"
        events = prev.get("events") if isinstance(prev.get("events"), list) else []
        if event:
            events = _append_event(events, now, event)
        doc = {
            "id": self.id,
            "name": self.name,
            "endpoint": self.endpoint,
            "port": self.port,
            "desired_state": desired,
            "started_at": now if event == "registered" else (prev.get("started_at") or now),
            "last_seen": now,
            "heartbeat": int(prev.get("heartbeat") or 0) + 1,
            "load": self.load(),
            "events": events,
        }
        return doc

    def register(self):
        now = _now(self.ctx)
        path = _node_path(self.id)
        for _attempt in range(policy.nodes.cas_retries):
            existing = _read_doc(self.ctx, path)
            doc = self._node_doc(existing, now, "registered")
            res = _cas_doc(self.ctx, path, existing, doc)
            if res.get("ok"):
                self._sync_doc(doc)
                return doc
            if not res.get("conflict"):
                _LOG.warning("Node registration failed: %s", res.get("code") or res.get("error"))
                return None
        return None

    def heartbeat_once(self):
        try:
            with self._heartbeat_lock:
                if not self._stopping.is_set():
                    return self._heartbeat()
        except Exception:
            self._disconnected()
            raise

    def _disconnected(self):
        with self._lock:
            self._admit = False
            lost = list(self._leases)
            self._leases.clear()
        for owner in lost:
            self._cancel_owner(owner)

    def _heartbeat(self):
        now = _now(self.ctx)
        path = _node_path(self.id)
        doc = None
        for _attempt in range(policy.nodes.cas_retries):
            existing = _read_doc(self.ctx, path)
            doc = self._node_doc(existing, now)
            res = _cas_doc(self.ctx, path, existing, doc)
            if res.get("ok"):
                break
            doc = None
            if not res.get("conflict"):
                _LOG.warning("Node heartbeat failed: %s", res.get("code") or res.get("error"))
                break
        if doc is None:
            self._disconnected()
            return None
        self._sync_doc(doc)
        if doc.get("desired_state") == "offline":
            self._yield_leases(now)
            self._spawn_stop_local()
        else:
            self._renew_leases(now)
        return doc

    def _node_alive(self, doc, now):
        if not isinstance(doc, dict):
            return False
        last = doc.get("last_seen")
        if not isinstance(last, (int, float)) or not last:
            return False
        return (now - float(last)) <= policy.nodes.ttl_seconds

    def _holder_offline(self, holder):
        doc = _read_doc(self.ctx, _node_path(holder))
        return bool(doc and doc.get("desired_state") == "offline")

    # ---- execution leases ------------------------------------------------
    def execution(self, owner, lease):
        return self.ctx.storage.execution(dict(path=_lease_path(owner), owner=owner,
                                               node=self.id, token=lease["token"], epoch=lease["epoch"]))

    def owns(self, owner, token):
        now = _local_now(self.ctx)
        with self._lock:
            held = self._leases.get(owner)
            return bool(held and held[0] == token and now < held[1])

    def expired(self, owner):
        """Check the local deadline even if a heartbeat is waiting on storage."""
        with self._lock:
            held = self._leases.get(owner)
        return bool(held and _local_now(self.ctx) >= held[1])

    def acquire(self, owner, ticket=None, project=None):
        if not self.admit():
            return {"ok": False, "code": "node_not_accepting"}
        path = _lease_path(owner)
        for _attempt in range(policy.nodes.cas_retries):
            started = _local_now(self.ctx)
            now = _now(self.ctx)
            snapshot = _api(self.ctx, "store.read", dict(module=MODULE, path=path))
            old = snapshot.get("value")
            if snapshot.get("bad") or snapshot.get("exists") and (
                    not valid_execution_lease(old) or old["owner"] != owner):
                return _invalid_lease()
            if old and old["state"] == "held":
                holder = old.get("node")
                expires = old["expires_at"]
                if self.owns(owner, old.get("token")):
                    return {"ok": False, "code": "lease_held", "node": holder}
                if expires > now and not self._holder_offline(holder):
                    return {"ok": False, "code": "lease_held", "node": holder,
                            "expires_at": expires}
            epoch = int((old or {}).get("epoch") or 0) + 1
            token = "%s:%s:%s" % (self.id, epoch, _api(self.ctx, "codec.nonce", {})["token"])
            doc = {
                "owner": owner, "ticket": ticket, "project": project,
                "node": self.id, "token": token, "epoch": epoch, "state": "held",
                "acquired_at": now, "renewed_at": now,
                "expires_at": now + policy.nodes.lease_ttl_seconds,
                "ttl": policy.nodes.lease_ttl_seconds,
            }
            res = _cas_doc(self.ctx, path, old, doc)
            if res.get("ok"):
                deadline = started + policy.nodes.lease_ttl_seconds
                arrived = _local_now(self.ctx)
                with self._lock:
                    accepted = self._admit and not self._stopping.is_set() and arrived < deadline
                    if accepted:
                        self._leases[owner] = (token, deadline)
                if not accepted:
                    self._retire(owner, token)
                    return {"ok": False, "code": "lease_expired"}
                return {"ok": True, "token": token, "epoch": epoch,
                        "node": self.id, "expires_at": doc["expires_at"]}
            if not res.get("conflict"):
                return {"ok": False, "code": res.get("code") or "lease_store_error"}
        return {"ok": False, "code": "lease_conflict"}

    def release(self, owner, token):
        with self._lock:
            held = self._leases.get(owner)
            if held and held[0] == token:
                self._leases.pop(owner, None)
        path = _lease_path(owner)
        now = _now(self.ctx)
        for _attempt in range(policy.nodes.cas_retries):
            old = _read_doc(self.ctx, path)
            if not isinstance(old, dict):
                return {"ok": True, "released": False}
            if not valid_execution_lease(old) or old["owner"] != owner:
                return _invalid_lease()
            if old.get("token") != token or old.get("state") != "held":
                return {"ok": True, "released": False}
            doc = dict(old, state="released", released_at=now, renewed_at=now)
            res = _cas_doc(self.ctx, path, old, doc)
            if res.get("ok"):
                return {"ok": True, "released": True}
            if not res.get("conflict"):
                return {"ok": False, "code": res.get("code") or "lease_store_error"}
        return {"ok": False, "code": "lease_conflict"}

    def _retire(self, owner, token):
        try:
            if self.release(owner, token).get("ok"):
                return
        except Exception:
            pass
        _LOG.warning("Lease release unconfirmed for %s. Storage expiry remains in force.", owner)

    def _runnable(self, lease):
        if not lease.get("ticket") or not lease.get("project") or "tickets" not in self.ctx.cfg:
            return True
        path = TicketRecords(self.ctx.cfg).path(lease["project"], lease["ticket"])
        rec = _api(self.ctx, "store.read", dict(module="agent/tickets", path=path)).get("value")
        return (isinstance(rec, dict) and rec.get("pm") == lease["owner"]
                and rec.get("id") == lease["ticket"] and rec.get("project") == lease["project"]
                and rec.get("status") != "closed" and not rec.get("frozen"))

    def _renew_leases(self, now):
        with self._lock:
            items = list(self._leases.items())
        for owner, (token, deadline) in items:
            path = _lease_path(owner)
            renewed = False
            for _attempt in range(policy.nodes.cas_retries):
                if _local_now(self.ctx) >= deadline:
                    break
                old = _read_doc(self.ctx, path)
                started = _local_now(self.ctx)
                now = _now(self.ctx)
                if (not valid_execution_lease(old) or old["state"] != "held" or old["owner"] != owner
                        or old.get("token") != token or old.get("node") != self.id
                        or started >= deadline or now >= old["expires_at"]
                        or not self._runnable(old)):
                    break
                doc = dict(old, renewed_at=now,
                           expires_at=now + policy.nodes.lease_ttl_seconds)
                res = _cas_doc(self.ctx, path, old, doc)
                if res.get("ok"):
                    renewed = _local_now(self.ctx) < deadline and not self._stopping.is_set()
                    break
                if not res.get("conflict"):
                    break
            with self._lock:
                if self._leases.get(owner) != (token, deadline):
                    continue
                if renewed:
                    self._leases[owner] = (token, started + policy.nodes.lease_ttl_seconds)
                    continue
                self._leases.pop(owner, None)
            self._cancel_owner(owner)
            self._retire(owner, token)

    def _yield_leases(self, now):
        """An offline node stops owning work immediately instead of renewing blocked leases."""
        with self._lock:
            items = list(self._leases.items())
        for owner, (token, _) in items:
            self._cancel_owner(owner)
            self._retire(owner, token)

    def _cancel_owner(self, owner):
        runtime = getattr(self.ctx, "runtime", None)
        if runtime is not None and hasattr(runtime, "stop"):
            try:
                signal = getattr(type(runtime), "signal_stop", None)
                if signal is not None:
                    runtime.signal_stop(owner)
                else:
                    runtime.stop(owner)
            except Exception:  # noqa: BLE001
                _LOG.exception("Could not stop ticket after losing its lease: %s", owner)

    def _spawn_stop_local(self):
        runtime = getattr(self.ctx, "runtime", None)
        if runtime is None or not hasattr(runtime, "active_keys"):
            return
        with self._lock:
            if self._stop_local_spawned:
                return
        try:
            active = list(runtime.active_keys())
        except Exception:  # noqa: BLE001
            return
        if not active:
            return
        with self._lock:
            if self._stop_local_spawned:
                return
            self._stop_local_spawned = True
        threading.Thread(target=self._stop_local_runs, args=(active,),
                         daemon=True, name="nodes-stop-local").start()

    def _stop_local_runs(self, active=None):
        runtime = getattr(self.ctx, "runtime", None)
        if runtime is None or not hasattr(runtime, "stop"):
            return
        keys = active if active is not None else list(getattr(runtime, "active_keys", lambda: [])())
        for key in keys:
            try:
                runtime.stop(key)
            except Exception:  # noqa: BLE001
                _LOG.exception("Could not stop local ticket while leaving the cluster: %s", key)

    def wait_for_stop(self, seconds):
        return self._stopping.wait(seconds)

    def shutdown(self):
        self._stopping.set()
        runtime = getattr(self.ctx, "runtime", None)
        if hasattr(type(runtime), "shutdown"):
            runtime.shutdown()
        with self._heartbeat_lock:
            self._yield_leases(None)
            self._mark_stopped()

    def _mark_stopped(self):
        path = _node_path(self.id)
        now = _now(self.ctx)
        for _attempt in range(policy.nodes.cas_retries):
            old = _read_doc(self.ctx, path)
            if not isinstance(old, dict) or old.get("id") != self.id:
                return
            doc = dict(old, last_seen=0, stopped_at=now,
                       events=_append_event(old.get("events") or [], now, "stopped"))
            res = _cas_doc(self.ctx, path, old, doc)
            if res.get("ok"):
                return
            if not res.get("conflict"):
                return

    # ---- inspection and administration ----------------------------------
    def _leases_for(self, now):
        grouped = {}
        paths = _api(self.ctx, "store.glob", dict(module=MODULE, pattern=LEASE_DIR + "/*.yaml"))
        for rel in paths["items"]:
            row = _api(self.ctx, "store.read", dict(module=MODULE, path=rel))
            lease = row.get("value")
            if row.get("bad") or row.get("exists") and not valid_execution_lease(lease):
                return None
            if not lease or lease["state"] != "held":
                continue
            owner = lease["owner"]
            holder = lease["node"]
            expires = lease["expires_at"]
            if expires <= now:
                continue
            grouped.setdefault(holder, []).append({
                "owner": str(owner), "node": holder,
                "ticket": lease.get("ticket"), "project": lease.get("project"),
                "epoch": int(lease.get("epoch") or 0),
                "acquired_at": lease.get("acquired_at"),
                "renewed_at": lease.get("renewed_at"),
                "expires_at": expires,
                "remaining_s": expires - now,
            })
        return grouped

    def _view(self, doc, now, active_leases):
        ident = str(doc.get("id") or "")
        last_seen = doc.get("last_seen") if isinstance(doc.get("last_seen"), (int, float)) else 0
        age = max(0, now - float(last_seen))
        alive = self._node_alive(doc, now)
        desired = doc.get("desired_state") if doc.get("desired_state") in DESIRED_STATES else "online"
        if not alive or desired == "offline":
            state = "offline"
        elif desired == "draining":
            state = "draining"
        else:
            state = "online"
        if not alive:
            reason = "process_stopped" if doc.get("stopped_at") and not last_seen else "heartbeat_timeout"
        elif desired == "offline":
            reason = "administrator_offline"
        elif desired == "draining":
            reason = "administrator_draining"
        else:
            reason = "active"
        events = doc.get("events") if isinstance(doc.get("events"), list) else []
        return {
            "id": ident,
            "name": str(doc.get("name") or ident),
            "endpoint": str(doc.get("endpoint") or ""),
            "port": doc.get("port"),
            "state": state,
            "desired_state": desired,
            "alive": bool(alive),
            "reason": reason,
            "is_self": ident == self.id,
            "started_at": doc.get("started_at"),
            "last_seen": last_seen,
            "heartbeat_age_s": age,
            "heartbeat": int(doc.get("heartbeat") or 0),
            "load": doc.get("load") if isinstance(doc.get("load"), dict) else {},
            "leases": active_leases,
            "active_tickets": len(active_leases),
            "removable": (not alive) and not active_leases,
            "last_event": events[-1] if events else None,
        }

    def list_nodes(self, payload=None):
        now = _now(self.ctx)
        docs = {}
        for rel in _glob_docs(self.ctx, NODE_DIR + "/*.yaml"):
            doc = _read_doc(self.ctx, rel)
            ident = str((doc or {}).get("id") or "")
            if ident:
                docs[ident] = doc
        leases = self._leases_for(now)
        if leases is None:
            return dict(_invalid_lease(), nodes=[])
        rows = [self._view(doc, now, leases.get(ident, [])) for ident, doc in docs.items()]
        rows.sort(key=lambda row: row["id"])
        return {"ok": True, "self": self.id, "ttl_seconds": policy.nodes.ttl_seconds,
                "now": now, "nodes": rows}

    def control(self, payload):
        payload = payload or {}
        ident = str(payload.get("id") or "").strip()
        action = str(payload.get("action") or "").strip().lower()
        reason = str(payload.get("reason") or "").strip()
        if not ident or action not in CONTROL_ACTIONS:
            return {"ok": False, "code": "bad_control",
                    "error": "Supply a node id and one of: online, drain, offline, remove."}
        path = _node_path(ident)
        now = _now(self.ctx)
        for _attempt in range(policy.nodes.cas_retries):
            old = _read_doc(self.ctx, path)
            if not isinstance(old, dict) or old.get("id") != ident:
                return {"ok": False, "code": "node_not_found", "error": "Node not found."}
            if action == "remove":
                leases = self._leases_for(now)
                if leases is None:
                    return _invalid_lease()
                if self._node_alive(old, now) or leases.get(ident):
                    return {"ok": False, "code": "node_active",
                            "error": "Only a stopped node can be removed."}
                res = _api(self.ctx, "store.remove", {"module": MODULE, "path": path, "expected": old})
                if res.get("conflict"):
                    continue
                if not res.get("removed"):
                    return {"ok": False, "code": "remove_failed", "error": "Could not remove the node record."}
                return {"ok": True, "action": "remove", "id": ident,
                        "node": {"id": ident, "state": "removed"}}
            target = {"online": "online", "drain": "draining", "offline": "offline"}[action]
            doc = dict(old, desired_state=target,
                       events=_append_event(old.get("events") or [], now, action, reason))
            res = _cas_doc(self.ctx, path, old, doc)
            if res.get("ok"):
                if ident == self.id:
                    self._sync_doc(doc)
                    if action == "offline":
                        self._yield_leases(now)
                        self._spawn_stop_local()
                return {"ok": True, "action": action, "id": ident, "node": doc}
            if not res.get("conflict"):
                return {"ok": False, "code": res.get("code") or "node_store_error",
                        "error": "Could not update the node record."}
        return {"ok": False, "code": "node_conflict", "error": "Node changed concurrently. Retry."}


def list_route(ctx, payload):
    cluster = getattr(ctx, "cluster", None)
    if cluster is None:
        return {"ok": False, "code": "cluster_unavailable", "error": "Cluster service is unavailable."}
    return cluster.list_nodes(payload or {})


def control_route(ctx, payload):
    cluster = getattr(ctx, "cluster", None)
    if cluster is None:
        return {"ok": False, "code": "cluster_unavailable", "error": "Cluster service is unavailable."}
    return cluster.control(payload or {})


def _heartbeat_loop(cluster):
    while not cluster._stopping.is_set():
        try:
            cluster.heartbeat_once()
        except Exception:  # noqa: BLE001
            _LOG.exception("Node heartbeat failed. The next heartbeat remains scheduled.")
        cluster._stopping.wait(policy.nodes.heartbeat_seconds)


def _scheduler_loop(cluster):
    cluster._stopping.wait(policy.nodes.poll_seconds)
    while not cluster._stopping.is_set():
        try:
            if (cluster.admit() and cluster.ctx.cfg["sessions"]["context"]["resume_on_boot"]
                    and cluster.ctx.ticket_polls["ticket-recover"].ready(cluster.ctx)):
                reply = cluster.ctx.demand_engine.run_callable("ticket-recover", dict(poll=True))
                if not reply.get("ok"):
                    _LOG.warning("Cluster recovery poll failed: %s", reply.get("code"))
        except Exception:  # noqa: BLE001
            _LOG.exception("Cluster recovery poll failed. The next poll remains scheduled.")
        try:
            if cluster.admit() and cluster.ctx.ticket_polls["ticket-due"].ready(cluster.ctx):
                reply = cluster.ctx.demand_engine.run_callable("ticket-due", dict(poll=True))
                if not reply.get("ok"):
                    _LOG.warning("Scheduled messages could not be checked.")
                elif (reply.get("result") or {}).get("issues"):
                    _LOG.warning("Scheduled messages skipped: %d issue(s).", len(reply["result"]["issues"]))
        except Exception:
            _LOG.warning("Scheduled messages could not be checked. The next poll remains scheduled.")
        cluster._stopping.wait(policy.nodes.poll_seconds)


def start(ctx):
    cluster = getattr(ctx, "cluster", None)
    if cluster is None or cluster._started:
        return
    cluster._started = True
    cluster.register()
    cluster._thread = threading.Thread(target=_heartbeat_loop, args=(cluster,),
                                       daemon=True, name="nodes-heartbeat")
    cluster._thread.start()
    cluster._scheduler = threading.Thread(target=_scheduler_loop, args=(cluster,),
                                          daemon=True, name="nodes-scheduler")
    cluster._scheduler.start()
