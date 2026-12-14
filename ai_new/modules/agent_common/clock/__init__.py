"""Read the time, sleep and convert timestamps to and from text.

The clock advances independently of modules. Health used to measure uptime, channel to
timestamp messages, tickets to detect stalls and sessions to wait for timeouts with separate
time or datetime imports. Clock readings now originate here and callers use clock.*.
"""
from __future__ import annotations

from .private import _clock


def setup(ctx):
    ctx.clock = _clock
    return _clock.setup(ctx)
