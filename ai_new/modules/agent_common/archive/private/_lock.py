"""Lock source files exclusively across processes during compression to prevent duplicate work.

The plat adapter provides POSIX fcntl.flock and Windows msvcrt.locking. An
additional mutex serializes concurrent compression inside each process.

Each OS uses only its available locking mechanism. The Windows path
is unverified and capability explicitly reports verified=false.
"""
from __future__ import annotations

import hashlib
import os
import tempfile
import threading
from pathlib import Path

from ai_new.modules.agent_common.plat.private import _lock as plat_lock

_inproc: dict = {}
_guard = threading.Lock()


class source_lock:
    """对源文件持排他锁的上下文管理器。"""

    def __init__(self, path):
        self._path = str(path)
        self._fd = None
        self._oslock = None
        self._in = None

    def __enter__(self):
        with _guard:
            self._in = _inproc.setdefault(self._path, threading.Lock())
        self._in.acquire()
        # 锁挂在旁路锁文件上，不打开源文件本身：Windows 下对源文件再开读句柄会被
        # 排他句柄挡成 PermissionError，压缩逻辑还没开始就失败。
        key = hashlib.sha256(self._path.encode("utf-8")).hexdigest()[:32]
        lock_dir = Path(tempfile.gettempdir()) / "hive-archive-locks"
        lock_dir.mkdir(parents=True, exist_ok=True)
        lock_path = lock_dir / (key + ".lock")
        self._fd = os.open(lock_path, os.O_RDWR | os.O_CREAT | (os.O_BINARY if os.name == "nt" else 0))
        try:
            self._oslock = plat_lock.ExclusiveLock(self._fd, path=str(lock_path))
            self._oslock.acquire()
        except OSError:
            os.close(self._fd)
            self._fd = None
            self._in.release()
            raise
        return self

    def __exit__(self, *_exc):
        try:
            if self._oslock is not None:
                self._oslock.release()
        finally:
            if self._fd is not None:
                os.close(self._fd)
                self._fd = None
            self._oslock = None
            self._in.release()
        return False


def lock_capability():
    """锁档位上报：进程内锁具备；跨进程 OS 锁按 OS 分支接入，均未在对端验证。"""
    base = plat_lock.lock_capability()
    cross = dict(base["cross_process"])
    # 归档锁未在跨进程场景单独实测：覆盖 verified 与说明，不冒充已验证。
    cross["verified"] = False
    if plat_lock.PLATFORM == "nt":
        cross["mechanism"] = "msvcrt.locking 排他句柄锁"
        cross["note"] = "Windows 跨进程锁分支未在 Windows 实测验证。"
    else:
        cross["mechanism"] = "fcntl.flock 排他锁"
        cross["note"] = "posix flock 已接入压缩路径；未在跨进程场景实测。"
    return {"in_process": dict(base["in_process"]), "cross_process": cross}
