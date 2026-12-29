"""Conditional listings of atomically replaced records in one directory."""
import fnmatch
import os
import stat
import threading
import time
import uuid
import weakref

from hive_policy import policy

if os.name == "nt":
    import _winapi
    import ctypes
    from ctypes import wintypes

    _kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel.FindFirstChangeNotificationW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL, wintypes.DWORD]
    _kernel.FindFirstChangeNotificationW.restype = wintypes.HANDLE
    _kernel.FindNextChangeNotification.argtypes = [wintypes.HANDLE]
    _kernel.FindCloseChangeNotification.argtypes = [wintypes.HANDLE]
    _FILE_NOTIFY_CHANGE_FILE_NAME = 1


class _Directory:
    """Share one generation across readers. A peer cannot consume another peer's change."""

    def __init__(self, path, pattern, identity):
        self.path = path
        self.pattern = pattern
        self.identity = identity
        self.revision = uuid.uuid4().hex
        if os.name == "nt":
            # All record commits replace the filename. Detect even two replacements
            # in the same filesystem clock tick, without a watcher thread.
            self.handle = _kernel.FindFirstChangeNotificationW(str(path), False, _FILE_NOTIFY_CHANGE_FILE_NAME)
            if self.handle == _winapi.INVALID_HANDLE_VALUE:
                raise ctypes.WinError(ctypes.get_last_error())
            weakref.finalize(self, _kernel.FindCloseChangeNotification, self.handle)
        else:
            self.confirm = time.monotonic() + policy.nodes.poll_seconds

    def check(self, identity):
        changed = self.identity != identity
        if os.name == "nt":
            if _winapi.WaitForSingleObject(self.handle, 0) != _winapi.WAIT_TIMEOUT:
                if not _kernel.FindNextChangeNotification(self.handle):
                    raise ctypes.WinError(ctypes.get_last_error())
                changed = True
        elif changed:
            self.confirm = time.monotonic() + policy.nodes.poll_seconds
        elif self.confirm is not None and time.monotonic() >= self.confirm:
            # Confirm the listing once after a write burst. A second rename
            # during the scan can share the first one's filesystem timestamp.
            self.confirm = None
            changed = True
        if changed:
            self.identity = identity
            self.revision = uuid.uuid4().hex
        return self.revision


class Listings:
    def __init__(self):
        self.lock = threading.Lock()
        self.directories = {}

    def _revision(self, module, path, pattern):
        # Arm before listing. A commit during the scan invalidates this generation.
        with self.lock:
            try:
                info = path.stat()
                identity = ((info.st_dev, info.st_ino), info.st_mtime_ns,
                            None if os.name == "nt" else info.st_ctime_ns)
                current = self.directories.get(module)
                if (current is None or current.path != path or current.pattern != pattern
                        or current.identity[0] != identity[0]):
                    current = self.directories[module] = _Directory(path, pattern, identity)
                return current.check(identity)
            except FileNotFoundError:
                self.directories.pop(module, None)
                raise
            except OSError:
                # Unsupported notifications must not suppress a regular listing.
                self.directories.pop(module, None)
                return None

    def snapshot(self, module, base, pattern, previous):
        parent, _, name = pattern.rpartition("/")
        directory = base / parent
        try:
            revision = self._revision(module, directory, pattern)
        except FileNotFoundError:
            return dict(items=[])
        if revision and revision == previous:
            return dict(items=[], revision=revision, unchanged=True)
        versions = {}
        # Propagate incomplete enumerations so a transient error cannot become
        # a cached empty result. Use full file IDs even on Windows.
        with os.scandir(directory) as entries:
            for entry in entries:
                if not fnmatch.fnmatch(entry.name, name):
                    continue
                item = directory / entry.name
                try:
                    info = item.stat()
                except FileNotFoundError:
                    continue
                if stat.S_ISREG(info.st_mode):
                    versions[item.relative_to(base).as_posix()] = (
                        f"{info.st_dev}:{info.st_ino}:{info.st_mtime_ns}:{info.st_size}")
        return dict(items=sorted(versions), versions=versions, revision=revision)
