"""Report local isolation capabilities, select a tier and plan execution.

private/_pure.py computes policies and plans. Host routes probe PATH for binaries
and store routes check path isolation and lock support. This module neither
starts processes nor writes files. Demands invoke exec for strong isolation.
"""
from __future__ import annotations

from .private import _pure

_PROBE_BINARIES = ("unshare", "bwrap", "chroot", "systemd-run")


def _host_which(ctx, name):
    row = ctx.api.call("host.which", {"name": name}, caller=None)
    return bool((row or {}).get("found"))


def setup(ctx):
    routes = [
        ("sandbox.capability", _route_capability),
        ("sandbox.pick_tier", _route_pick_tier),
        ("sandbox.plan", _route_plan),
        ("sandbox.guard_path", _route_guard_path),
    ]
    for name, fn in routes:
        ctx.api.register(name, fn, module="sandbox")
    return True


def _route_capability(ctx, payload):
    """Combine tier descriptions, binary probes, locking and path isolation in a local capability view."""
    binaries = {name: _host_which(ctx, name) for name in _PROBE_BINARIES}
    lock = ctx.api.call("store.doc_lock_capability", {}, caller=None)
    workspace = ctx.api.call("store.workspace",
                             {"project": "capability-probe"}, caller=None)
    isolate_cap = (workspace or {}).get("capability") or {}
    tiers = dict(_pure.describe())
    weak = dict(tiers.get("weak") or {})
    strong = dict(tiers.get("strong") or {})
    weak["verified"] = bool(lock.get("cross_process") and isolate_cap.get("project_dirs"))
    strong["verified"] = bool(binaries.get("unshare") or binaries.get("bwrap"))
    tiers["weak"] = weak
    tiers["strong"] = strong
    return {
        "ok": True,
        "tiers": tiers,
        "mechanism_diff": _pure.mechanism_diff(),
        "binaries": binaries,
        "lock": lock,
        "path_isolation": isolate_cap,
    }


def _route_pick_tier(ctx, payload):
    return {"ok": True, **_pure.pick_tier(payload or {})}


def _route_plan(ctx, payload):
    payload = payload or {}
    return _pure.plan(payload.get("project"), payload.get("tier"),
                       payload.get("workspace") or {})


def _route_guard_path(ctx, payload):
    payload = payload or {}
    platform = payload.get("platform")
    if not platform or platform == "auto":
        # Store reports actual OS facts (capability.os: posix/nt). Pure functions never probe os.
        workspace = ctx.api.call("store.workspace",
                                 {"project": "guard-probe"}, caller=None)
        isolate_cap = (workspace or {}).get("capability") or {}
        platform = "windows" if isolate_cap.get("os") == "nt" else "posix"
    return _pure.guard_path(payload.get("root"), payload.get("target"), platform)
