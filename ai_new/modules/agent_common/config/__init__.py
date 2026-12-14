"""Read, merge and persist configuration independently of business logic."""
from __future__ import annotations

from .private import _loader

def setup(ctx):
    """Merge default and user configuration into ctx.cfg during setup."""
    _loader.setup(ctx)

def get(ctx, key: str, default=None):
    """Read configuration by dotted path."""
    return _loader.get(ctx, key, default)

def set_value(ctx, key: str, value):
    """Update configuration by dotted path and persist it to data/config.json."""
    return _loader.set_value(ctx, key, value)

def redacted(ctx):
    """Mask fields whose keys contain token, password or key in the configuration view."""
    return _loader.redacted(ctx)
