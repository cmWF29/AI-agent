"""Provide directories, atomic JSON reads and writes, and safe_id independently of business logic.

Each module obtains its own data directory via
ctx.storage.own(__file__). Store needs no module names.
"""
from __future__ import annotations

from .private import _files, _panel

cas_lock = _panel.cas_lock


def setup(ctx):
    """Attach the storage panel to ctx.storage and install four idempotency ledger primitives."""
    ok = _panel.setup(ctx)
    return ok


def ensure_dir(path):
    return _files.ensure_dir(path)


def write_text_atomic(path, text):
    return _files.write_text_atomic(path, text)


def read_text(path):
    return _files.read_text(path)


def write_text(path, text):
    return _files.write_text(path, text)


def safe_id(text):
    return _files.safe_id(text)
