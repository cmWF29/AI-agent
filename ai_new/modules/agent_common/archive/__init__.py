"""Compress cold data for archival and decompress it on demand.

Only an explicit demand call to archive.compress may write archives.
No implicit background compression runs here. Archive read routes
and store use the same resolver for transparent reads. Archive owns
the data directory for its index, cache and monitoring records.
"""
from __future__ import annotations

from .private import _engine


def _resolve_abs(ctx, payload):
    """Adapt the internal platform RPC signature (ctx, payload) to the engine's absolute path resolver."""
    return _engine.resolve_abs(ctx, payload or {})


def setup(ctx):
    # Only the store read path calls resolve_abs. Keep this callback off HTTP.
    ctx.api.register("archive.resolve_abs", _resolve_abs,
                     module="archive", internal=True)
    for name, fn in [
        ("archive.scan", _route_scan),
        ("archive.compress", _route_compress),
        ("archive.read_text", _engine.read_text),
        ("archive.read_bytes", _engine.read_bytes),
        ("archive.read_lines", _engine.read_lines),
        ("archive.stats", _route_stats),
        ("archive.metrics", _route_metrics),
        ("archive.index_query", _engine.index_query),
        ("archive.rebuild_index", _route_rebuild_index),
    ]:
        ctx.api.register(name, fn, module="archive")
    return True


def _route_scan(ctx, payload):
    return _engine.scan(ctx, payload or {})


def _route_compress(ctx, payload):
    return _engine.compress(ctx, payload or {})


def _route_stats(ctx, payload):
    return _engine.stats(ctx, payload or {})


def _route_metrics(ctx, payload):
    return _engine.metrics(ctx, payload or {})


def _route_rebuild_index(ctx, payload):
    return _engine.rebuild_index(ctx, payload or {})
