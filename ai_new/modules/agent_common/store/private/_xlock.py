"""Provide cross-process project claims through plat and durable remote leases.

Local nodes guard a claim with the shared-filesystem OS lock (POSIX lockf or
Windows msvcrt). Nodes without a shared filesystem hold a short-lived lease file
on the storage node through RPC. Both paths share one ``.entry`` critical section
and check each other, so local workers and remote nodes see one admission truth.

capability() explicitly marks unsupported platforms with supported/verified=false.
"""
from __future__ import annotations

from hive_policy import module_text, policy

import json
import os
import tempfile
import time
import uuid
from contextlib import ExitStack, contextmanager

from ai_new.modules.agent_common import plat

from . import _doclock

# Queue admission owns the entire wait budget. A queued OS lock is a single probe.
_NONBLOCKING = 0


def lock_file(path, timeout=None):
    """Open the lock file by path and return a cross-process lock context manager.

    Store must prepare the parent directory. This function creates no directories and writes no business data.
    """
    return plat.lock_file(path, timeout=timeout)


def _mutex(path):
    return _doclock.lock_for(os.path.normcase(os.path.abspath(str(path) + ".entry")))


@contextmanager
def _entry(path, *, queue=None):
    """Spend one admission budget across the process mutex and OS lock."""
    limit = policy.storage.lock_seconds
    budget = min(limit, (queue or {}).get("timeout", limit))
    deadline = time.monotonic() + budget
    mutex = _mutex(path)
    with ExitStack() as held:
        if mutex.acquire(timeout=budget):
            held.callback(mutex.release)
            # One handle throughout. Closing any other descriptor drops POSIX record locks.
            name = str(path) + ".entry"
            entry = held.enter_context(open(name, "a+b"))
            remaining = max(0, deadline - time.monotonic())
            try:
                held.enter_context(plat.ExclusiveLock(entry, path=name, timeout=remaining))
            except plat.LockError as exc:
                if exc.code != "lock_timeout":
                    raise
            else:
                if time.monotonic() < deadline:
                    yield entry
                    return
        if queue is None:
            raise TimeoutError(module_text("agent_common/store", "claim_busy"))
        queue["epoch"] = None
        yield None


def valid_epoch(value):
    try:
        return isinstance(value, str) and uuid.UUID(hex=value).hex == value
    except ValueError:
        return False


def _same_queue(entry, queue):
    """Keep waiters in one uninterrupted series of matching claims across nodes."""
    if queue is None:
        return True
    entry.seek(1)  # The first byte is reserved for the OS lock.
    marker = entry.read()
    prefix = queue["group"].encode() + b":"
    prior = queue.get("epoch")
    epoch = marker.removeprefix(prefix).decode("ascii", "replace") if marker.startswith(prefix) else None
    if not valid_epoch(epoch):
        epoch = None
    if prior and prior != epoch:
        queue["epoch"] = None
        return False
    queue["epoch"] = epoch
    return True


def _mark_owner(entry, queue):
    """Only a granted claim can start or end a series. The marker alone never locks a project."""
    if queue is not None and queue.get("epoch"):
        return
    if queue is None and entry.seek(0, os.SEEK_END) <= 1:
        return
    entry.truncate(1)
    if queue is not None:
        entry.write((queue["group"] + ":" + uuid.uuid4().hex).encode())
    entry.flush()


def _lease_file(path):
    return str(path) + ".lease"


def _load_lease(path):
    try:
        with open(_lease_file(path), "r", encoding="utf-8") as stream:
            row = json.load(stream)
    except FileNotFoundError:
        return None
    if not isinstance(row, dict) or not isinstance(row.get("token"), str):
        raise ValueError(module_text("agent_common/store", "bad_claim"))
    expires = float(row["expires"])
    if expires <= time.time():
        return None
    return dict(row, expires=expires)


def _write_lease(path, token, ttl):
    target = _lease_file(path)
    directory = os.path.dirname(target) or "."
    os.makedirs(directory, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".lease.", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump({"token": token, "expires": time.time() + ttl}, stream)
        os.replace(temp, target)
    except BaseException:
        try:
            os.unlink(temp)
        except OSError:
            pass
        raise


def _probe_free(path, *, queued=False):
    """Whether no local process holds the OS claim lock; caller holds ``_entry``."""
    if plat.lock_held(path):
        return False
    try:
        handle = open(path, "a+b")
    except OSError:
        if queued:
            raise
        return False
    timeout = _NONBLOCKING if queued else policy.storage.claim_wait_seconds
    lock = plat.ExclusiveLock(handle, path=path, timeout=timeout)
    try:
        lock.acquire()
    except plat.LockError as exc:
        if exc.code not in ("lock_timeout", "lock_reentrant"):
            raise
        return False
    else:
        lock.release()
        return True
    finally:
        handle.close()


@contextmanager
def claim(path, *, inspecting=False, queue=None):
    """Serialize admission with short inspections, never with the lifetime of another worker."""
    path = os.fspath(path)
    timeout = float(policy.storage.claim_wait_seconds) if queue is None else _NONBLOCKING
    deadline = time.time() + timeout
    available = False
    held = None
    while True:
        with _entry(path, queue=queue) as entry:
            if entry is None or not _same_queue(entry, queue):
                break
            lease = _load_lease(path)
            if lease is None and not plat.lock_held(path):
                handle = open(path, "a+b")
                lock = plat.ExclusiveLock(handle, path=path, timeout=timeout)
                try:
                    lock.acquire()
                except plat.LockError as exc:
                    handle.close()
                    if exc.code not in ("lock_timeout", "lock_reentrant"):
                        raise
                else:
                    try:
                        _mark_owner(entry, queue)
                    except BaseException:
                        lock.release()
                        handle.close()
                        raise
                    available = True
                    held = (handle, lock)
                    break
        if inspecting or queue is not None or time.time() >= deadline:
            break
        time.sleep(policy.storage.lock_poll)
    if not available:
        yield False
        return
    handle, lock = held
    try:
        yield True
    finally:
        # POSIX closes all this process's record locks for the inode on close.
        # Exclude successor grants and probes until the old descriptor is gone.
        with _mutex(path):
            try:
                lock.release()
            finally:
                handle.close()


@contextmanager
def lease_guard(path, token):
    """Check and apply a remote mutation before admitting any subsequent claim."""
    with _entry(path):
        row = _load_lease(path)
        if not token or not row or row["token"] != token:
            raise RuntimeError(module_text("agent_common/store", "expired_claim"))
        yield


def lease_acquire(path, token, ttl, *, inspecting=False, queue=None):
    """Acquire, renew-check, or inspect a durable remote-node lease."""
    path = os.fspath(path)
    token = str(token or "")
    with _entry(path, queue=queue) as entry:
        if entry is None:
            return False
        lease = _load_lease(path)
        if inspecting:
            if lease is not None:
                return False
            return _probe_free(path)
        if not _same_queue(entry, queue):
            return False
        if lease is not None and lease.get("token") != token:
            return False
        if not _probe_free(path, queued=queue is not None):
            return False
        _mark_owner(entry, queue)
        _write_lease(path, token, ttl)
        return True


def lease_renew(path, token, ttl):
    path = os.fspath(path)
    token = str(token or "")
    with _entry(path):
        lease = _load_lease(path)
        if lease is None or lease.get("token") != token:
            return False
        _write_lease(path, token, ttl)
        return True


def lease_release(path, token):
    path = os.fspath(path)
    token = str(token or "")
    with _entry(path):
        lease = _load_lease(path)
        if lease is None or lease.get("token") != token:
            return False
        try:
            os.unlink(_lease_file(path))
        except FileNotFoundError:
            pass
        return True


def capability():
    """Report the cross-process lock mechanism and local verification status."""
    return plat.lock_capability()
