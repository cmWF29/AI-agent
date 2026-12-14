"""Compute health probes and aggregates. Setup supplies the uptime origin."""
from __future__ import annotations

from .private import _pure

_MOUNT = {"started": 0.0, "modules": []}


def setup(ctx):
    """Initialize data with a placeholder start time. Supply the module list during start."""
    _MOUNT["started"] = 0.0
    _MOUNT["modules"] = []

    def _with_mount(fn, payload):
        data = dict(mount())
        data["now"] = ctx.clock.now()["ts"]
        if payload:
            data.update(payload)
        return fn(data)

    for name, fn in [("health.live", _pure.live), ("health.assemble", _pure.assemble)]:
        ctx.api.register(name, lambda c, p, fn=fn: _with_mount(fn, p), module="health")
    return True


def start(ctx):
    """Supply the start time and module list together at startup."""
    _MOUNT["started"] = ctx.clock.now()["ts"]
    _MOUNT["modules"] = sorted(ctx.loaded)
    return True


def mount():
    """Pass these setup values to callers computing uptime."""
    return dict(_MOUNT)
