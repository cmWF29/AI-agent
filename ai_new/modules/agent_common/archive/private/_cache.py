"""Bound decompressed data in memory by byte and entry limits with LRU eviction.

Each (module, rel) key maps to raw decompressed bytes. The cache excludes
compressed streams and evicts the least recently accessed entry first.
"""
from __future__ import annotations

import threading
from collections import OrderedDict


class LRUCache:
    def __init__(self, max_bytes=4 * 1024 * 1024, max_entries=64):
        self._max_bytes = int(max_bytes or 0)
        self._max_entries = int(max_entries or 0)
        self._data: "OrderedDict[tuple, dict]" = OrderedDict()
        self._bytes = 0
        self._lock = threading.Lock()
        self._stats = {"hits": 0, "misses": 0, "evictions": 0,
                       "bytes": 0, "entries": 0}

    def get(self, key, mtime=None, size=None):
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                self._stats["misses"] += 1
                return None
            # An mtime change invalidates the entry and counts as a miss. Size serves only for accounting.
            if mtime is not None and entry["mtime"] != mtime:
                self._data.pop(key)
                self._bytes -= entry["size"]
                self._stats["misses"] += 1
                self._stats["evictions"] += 1
                return None
            self._data.move_to_end(key)
            self._stats["hits"] += 1
            return entry["data"]

    def put(self, key, data: bytes, mtime=None, size=None):
        data = bytes(data)
        with self._lock:
            if key in self._data:
                self._bytes -= self._data[key]["size"]
                self._data.pop(key)
            self._data[key] = {"mtime": mtime, "size": len(data), "data": data}
            self._bytes += len(data)
            self._evict()
            self._refresh_stats()

    def _evict(self):
        """Evict least recently used entries until both limits hold. The caller holds the lock."""
        while self._data and self._over_capacity():
            _, old = self._data.popitem(last=False)
            self._bytes -= old["size"]
            self._stats["evictions"] += 1

    def _over_capacity(self) -> bool:
        if self._max_entries and len(self._data) > self._max_entries:
            return True
        if self._max_bytes and self._bytes > self._max_bytes:
            return True
        return False

    def _refresh_stats(self):
        self._stats["bytes"] = self._bytes
        self._stats["entries"] = len(self._data)

    def stats(self):
        with self._lock:
            return dict(self._stats)

    def capacity(self):
        """Expose entry and byte limits for the monitoring view's hit-rate denominators."""
        with self._lock:
            return {"max_entries": self._max_entries, "max_bytes": self._max_bytes}

    def configure(self, max_bytes=None, max_entries=None):
        with self._lock:
            if max_bytes is not None:
                self._max_bytes = int(max_bytes)
            if max_entries is not None:
                self._max_entries = int(max_entries)
            self._evict()
            self._refresh_stats()
