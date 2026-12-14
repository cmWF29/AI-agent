"""Open and close spans and query traces.

Only setup is public. The implementation lives under private/.
"""
from __future__ import annotations

from .private import _trace


def setup(ctx):
    return _trace.setup(ctx)
