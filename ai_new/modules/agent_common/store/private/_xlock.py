"""Provide cross-process project claims through plat and durable remote leases.

Local nodes guard a claim with the shared-filesystem OS lock (POSIX lockf or
Windows msvcrt). Nodes without a shared filesystem hold a short-lived lease file
on the storage node through RPC. Both paths share one ``.entry`` critical section
and check each other, so local workers and remote nodes see one admission truth.

capability() explicitly marks unsupported platforms with supported/verified=false.
"""
from __future__ import annotations

from hive_policy import policy

import json
import os
import tempfile
import time
from contextlib import contextmanager

from ai_new.modules.agent_common import plat

from . import _doclock


def lock_file(path, timeout=None):
    """Open the lock file by path and return a cross-process lock context manager.

    Store must prepare the parent directory. This function creates no directories and writes no business data.
    """
    return plat.lock_file(path, timeout=timeout)


@contextmanager
def _entry(path):
    """Serialize claim admission across threads and processes sharing the data root."""
    real = os.path.normcase(os.path.abspath(str(path) + ".entry"))
    with _doclock.locked(real):
        with lock_file(str(path) + ".entry"):
            yield


def _lease_file(path):
    return str(path) + ".lease"


def _load_lease(path):
    try:
        with open(_lease_file(path), "r", encoding="utf-8") as stream:
            row = json.load(stream)
    except FileNotFoundError:
        return None
    if not isinstance(row, dict) or not isinstance(row.get("token"), str):
        raise ValueError("Cannot establish ownership from a malformed storage claim.")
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


def _probe_free(path):
    """Whether no local process holds the OS claim lock; caller holds ``_entry``."""
    if plat.lock_held(path):
        return False
    try:
        handle = open(path, "a+b")
    except OSError:
        return False
    lock = plat.ExclusiveLock(handle, path=path, timeout=policy.storage.claim_wait_seconds)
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
def claim(path, *, inspecting=False):
    """Serialize admission with short inspections, never with the lifetime of another worker."""
    path = os.fspath(path)
    timeout = float(policy.storage.claim_wait_seconds)
    deadline = time.time() + timeout
    available = False
    held = None
    while True:
        with _entry(path):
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
                    available = True
                    held = (handle, lock)
                    break
        if inspecting or time.time() >= deadline:
            break
        time.sleep(policy.storage.lock_poll)
    if not available:
        yield False
        return
    handle, lock = held
    try:
        yield True
    finally:
        lock.release()
        handle.close()


@contextmanager
def lease_guard(path, token):
    """Check and apply a remote mutation before admitting any subsequent claim."""
    with _entry(path):
        row = _load_lease(path)
        if not token or not row or row["token"] != token:
            raise RuntimeError("Storage claim expired or replaced. No write applied.")
        yield


def lease_acquire(path, token, ttl, *, inspecting=False):
    """Acquire, renew-check, or inspect a durable remote-node lease."""
    path = os.fspath(path)
    token = str(token or "")
    with _entry(path):
        lease = _load_lease(path)
        if inspecting:
            if lease is not None:
                return False
            return _probe_free(path)
        if lease is not None and lease.get("token") != token:
            return False
        if not _probe_free(path):
            return False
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
