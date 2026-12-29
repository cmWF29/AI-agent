"""Provide cross-process project claims through plat and durable remote leases.

Local nodes guard a claim with the shared-filesystem OS lock (POSIX lockf or
Windows msvcrt). Nodes without a shared filesystem hold a short-lived lease file
on the storage node through RPC. Both paths share one ``.entry`` critical section
and check each other, so local workers and remote nodes see one admission truth.

capability() explicitly marks unsupported platforms with supported/verified=false.
"""
from __future__ import annotations

from hive_policy import module_text, policy, valid_lease_expiry

import json
import os
import tempfile
import time
import uuid
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar

from ai_new.modules.agent_common import plat

from . import _doclock

# Queue admission owns the entire wait budget. A queued OS lock is a single probe.
_NONBLOCKING = 0
_VERIFIED_ENTRIES = ContextVar("verified_storage_entries", default=())


def lock_file(path, timeout=None):
    """Open the lock file by path and return a cross-process lock context manager.

    Store must prepare the parent directory. This function creates no directories and writes no business data.
    """
    return plat.lock_file(path, timeout=timeout, transient=True)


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
            # Separate the queue epoch from the zero-byte sentinel. Its removal
            # is protected by that sentinel, including on Windows after close.
            name = str(path) + ".entry"
            remaining = max(0, deadline - time.monotonic())
            try:
                held.enter_context(lock_file(name + ".lock", timeout=remaining))
            except plat.LockError as exc:
                if exc.code != "lock_timeout":
                    raise
            else:
                if time.monotonic() < deadline:
                    try:
                        with open(name, "a+b") as entry:
                            yield entry
                    finally:
                        if os.path.isfile(name) and not os.stat(name).st_size:
                            os.unlink(name)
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
    entry.truncate(0 if queue is None else 1)
    if queue is not None:
        entry.write((queue["group"] + ":" + uuid.uuid4().hex).encode())
    entry.flush()


def _lease_file(path):
    return str(path) + ".lease"


def _load_lease(path):
    try:
        with open(_lease_file(path), "r", encoding="utf-8") as stream:
            row = json.load(stream)
        expires = row["expires"]
        if not valid_lease_expiry(expires) or not isinstance(row["token"], str) or not row["token"]:
            raise ValueError
    except FileNotFoundError:
        return None
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        raise ValueError(module_text("agent_common/store", "lease_corrupt")) from exc
    if expires <= time.time():
        os.unlink(_lease_file(path))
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
    timeout = _NONBLOCKING if queued else policy.storage.claim_wait_seconds
    lock = plat.ExclusiveLock(None, path=path, timeout=timeout, owns_handle=True, transient=True)
    try:
        lock.acquire()
    except plat.LockError as exc:
        if exc.code not in ("lock_timeout", "lock_reentrant"):
            raise
        return False
    else:
        lock.release()
        return True


@contextmanager
def admit_during(path, group):
    """Pin admission for a short write compatible with one claim group.

    Keep the entry locked through the write. A successor cannot change the
    group between inspection and commit, even if the current lease expires.
    """
    path = os.fspath(path)
    # Remote writes have already locked and verified every enclosing lease.
    # Inspect its actual group without reacquiring that same entry lock.
    for locked, entry in _VERIFIED_ENTRIES.get():
        if locked == path and not entry.closed:
            queue = dict(group=group)
            _same_queue(entry, queue)
            yield bool(queue.get("epoch"))
            return
    with _entry(path) as entry:
        if _load_lease(path) is None and _probe_free(path, queued=True):
            _mark_owner(entry, None)
            yield True
        else:
            queue = dict(group=group)
            _same_queue(entry, queue)
            yield bool(queue.get("epoch"))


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
                lock = plat.ExclusiveLock(None, path=path, timeout=timeout, owns_handle=True, transient=True)
                try:
                    lock.acquire()
                except plat.LockError as exc:
                    if exc.code not in ("lock_timeout", "lock_reentrant"):
                        raise
                else:
                    try:
                        _mark_owner(entry, queue)
                    except BaseException:
                        lock.release()
                        raise
                    available = True
                    held = lock
                    break
        if inspecting or queue is not None or time.time() >= deadline:
            break
        time.sleep(policy.storage.lock_poll)
    if not available:
        yield False
        return
    try:
        yield True
    finally:
        # POSIX closes all this process's record locks for the inode on close.
        # Exclude successor grants and probes until the old descriptor is gone.
        with _mutex(path):
            held.release()


@contextmanager
def lease_guard(path, token):
    """Check and apply a remote mutation before admitting any subsequent claim."""
    with _entry(path) as entry:
        row = _load_lease(path)
        if not token or not row or row["token"] != token:
            raise RuntimeError(module_text("agent_common/store", "expired_claim"))
        current = _VERIFIED_ENTRIES.set((*_VERIFIED_ENTRIES.get(), (os.fspath(path), entry)))
        try:
            yield
        finally:
            _VERIFIED_ENTRIES.reset(current)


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
