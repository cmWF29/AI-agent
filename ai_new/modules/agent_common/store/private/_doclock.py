"""Serialize document access inside one process using locks keyed by realpath.

Owners and waiters retain their mutex until the last reference goes away.
Storage also takes the corresponding cross-process byte lock for mutations.
"""
from __future__ import annotations

import os
import threading
import weakref

from hive_policy import module_text, policy

_locks = weakref.WeakValueDictionary()
_guard = threading.Lock()


def lock_for(real):
    """Return the in-process mutex keyed by normalized realpath."""
    with _guard:
        return _locks.setdefault(os.path.normcase(str(real)), threading.Lock())


class locked:
    """Manage the critical section using ``with locked(real): ...``."""

    def __init__(self, real):
        self._path = real
        self._lock = lock_for(real)

    def __enter__(self):
        if not self._lock.acquire(timeout=policy.storage.lock_seconds):
            raise TimeoutError(module_text("agent_common/plat", "lock_timeout", path=self._path))
        return self

    def __exit__(self, *_exc):
        self._lock.release()
        return False


def lock_capability():
    """Report document locking capabilities using the same cross-process OS lock criteria as _xlock."""
    from . import _xlock
    return _xlock.capability()
