"""Cluster membership, node heartbeats and per-ticket execution leases."""
from __future__ import annotations

from .private import _core


def setup(ctx):
    """Bind the local cluster service and register node management routes."""
    ctx.cluster = _core.Cluster(ctx, _core.local_config(ctx))
    ctx.api.register("nodes.list", _core.list_route, "List cluster nodes", module="nodes")
    ctx.api.register("nodes.control", _core.control_route, "Change node membership state", module="nodes")


def start(ctx):
    """Register this process as a node and start heartbeat and recovery polling."""
    _core.start(ctx)