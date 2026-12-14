"""Read the archive compression index and store paths as the authoritative manifest.

The expected read-only route signature is archive.index_query(ctx,
{category?, older_than?, limit?}) -> {rows: [{path, module, layer,
category, status, size_orig, size_comp, algorithm, checksum,
compressed_at}]}. Align this adapter once archive exposes the route.

Access the route only through ctx.api.call without importing or
reading archive internals. If unavailable, return an empty
manifest marked adapter_unwired and let synchronization continue.
"""
from __future__ import annotations

ROUTE = "archive.index_query"


def list_archived(ctx, category=None, limit=None):
    """Read the archive index through its read-only route and return {rows, seam}."""
    try:
        row = ctx.api.call(ROUTE, {"category": category, "limit": limit}, caller=None)
        rows = (row or {}).get("rows") or []
        return {"rows": rows, "seam": "wired"}
    except Exception as exc:  # noqa: BLE001 - Keep sync running if the route is absent or unregistered.
        return {"rows": [], "seam": "adapter_unwired",
                "reason": type(exc).__name__}
