"""Centralize OS differences in locks, local transports and process signals.

Business modules use these primitives in place of platform-specific fcntl, msvcrt,
socket and fork calls. Probe features and report unsupported tiers as structured
unsupported_platform results without failing on import or claiming unverified support.
"""
from __future__ import annotations

from .private import _lock, _net, _proc


def capability():
    """Summarize lock, transport and process signal capabilities."""
    return {
        "platform": _lock.PLATFORM,
        "lock": _lock.lock_capability(),
        "transport": _net.transport_capability(),
        "proc": _proc.proc_capability(),
    }


class _Plat:
    """Expose the three private adapters and their combined capabilities on ctx.plat."""

    def __init__(self):
        self.lock = _lock
        self.net = _net
        self.proc = _proc
        self.capability = capability


def setup(ctx):
    ctx.plat = _Plat()
    ctx.api.register(
        "plat.capability",
        lambda c, p: capability(),
        "平台适配层能力上报（锁/传输/进程信号，按 OS 显式降级）",
        module="plat")
    return True
