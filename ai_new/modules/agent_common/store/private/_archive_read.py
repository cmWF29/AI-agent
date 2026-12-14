"""Read original files when present and use the archive index to find compressed streams otherwise.

Store routes all reads through this resolver so logs, trace,
channel and artifacts can keep their existing read paths.

An internal archive route resolves compressed data. Archive owns the algorithms and index format.
"""
from __future__ import annotations

from pathlib import Path


def read_bytes_resolved(ctx, path):
    """Read bytes from the original file or compressed stream. Return None if both are missing."""
    p = Path(path)
    if p.is_file():
        return p.read_bytes()
    # Store and archive collaborate internally. Invoke the resolver as store
    # so nested reads cannot inherit a business identity and trigger a false cross-module rejection.
    res = ctx.api.call("archive.resolve_abs", {"abs": str(p)},
                       caller="platform:store")
    if not res.get("exists"):
        return None
    return res["raw"]


def read_text_resolved(ctx, path):
    """Decompress and decode UTF-8 with replacement for invalid bytes. Return None if missing."""
    raw = read_bytes_resolved(ctx, path)
    if raw is None:
        return None
    return raw.decode("utf-8", errors="replace")
