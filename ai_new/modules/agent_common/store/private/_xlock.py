"""Provide cross-process project locks through plat using POSIX flock or Windows msvcrt.

_doclock handles in-process critical sections. This module adds OS locks held by the
executing process. The OS releases handles on exit so locks cannot outlive the process.

capability() explicitly marks unsupported platforms with supported/verified=false.
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager

from ai_new.modules.agent_common.plat.private import _lock as plat_lock


def lock_file(path, timeout=None):
    """Open the lock file by path and return a cross-process lock context manager.

    Store must prepare the parent directory. This function creates no directories and writes no business data.
    """
    return plat_lock.lock_file(path, timeout=timeout)


@contextmanager
def claim(path, *, inspecting=False):
    """Serialize admission with short inspections, never with the lifetime of another worker."""
    with ExitStack() as worker:
        with lock_file(str(path) + ".entry"), ExitStack() as inspection:
            lifetime = inspection if inspecting else worker
            handle = lifetime.enter_context(open(path, "a+b"))
            lock = plat_lock.ExclusiveLock(handle, path=path, timeout=0)
            try:
                lock.acquire()
            except plat_lock.LockError as exc:
                if exc.code not in ("lock_timeout", "lock_reentrant"):
                    raise
                acquired = False
            else:
                lifetime.callback(lock.release)
                acquired = True
            if inspecting:
                yield acquired
                return
        yield acquired


def capability():
    """Report the cross-process lock mechanism and local verification status."""
    return plat_lock.lock_capability()
