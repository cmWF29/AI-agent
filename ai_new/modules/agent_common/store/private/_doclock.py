"""Serialize document access inside one process using locks keyed by realpath.

These critical sections protect reads and writes within the process. Cross-process and
cross-host OS locks such as POSIX record locks and exclusive Windows handles remain pending.
"""
from __future__ import annotations

import threading

_locks = {}
_guard = threading.Lock()


def lock_for(real):
    """Return the in-process mutex keyed by normalized realpath."""
    with _guard:
        return _locks.setdefault(str(real), threading.Lock())


class locked:
    """Manage the critical section using ``with locked(real): ...``."""

    def __init__(self, real):
        self._lock = lock_for(real)

    def __enter__(self):
        self._lock.acquire()
        return self

    def __exit__(self, *_exc):
        self._lock.release()
        return False


def lock_capability():
    """Report document locking capabilities using the same cross-process OS lock criteria as _xlock."""
    from . import _xlock
    return _xlock.capability()
