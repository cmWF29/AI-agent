"""Read original files when present; missing files return None (archive module removed).

Store routes all reads through this resolver so logs and artifacts keep their read paths.
"""
from __future__ import annotations

from pathlib import Path


def read_bytes_resolved(ctx, path):
    """Read bytes from the original file or compressed stream. Return None if both are missing."""
    p = Path(path)
    if p.is_file():
        return p.read_bytes()
    return None


def read_text_resolved(ctx, path):
    """Decompress and decode UTF-8 with replacement for invalid bytes. Return None if missing."""
    raw = read_bytes_resolved(ctx, path)
    if raw is None:
        return None
    return raw.decode("utf-8", errors="replace")
