"""Read, merge and persist configuration independently of business logic."""
from __future__ import annotations

from .private import _loader

def setup(ctx):
    """Merge default and user configuration into ctx.cfg during setup."""
    _loader.setup(ctx)

def get(ctx, key: str, default=None):
    """Read configuration by dotted path."""
    return _loader.get(ctx, key, default)


def artifact_paths(ctx):
    """Inspect the effective publication paths without registering services."""
    from .private import _settings
    return _settings.startup(ctx, strict=True).cfg["artifacts"]["paths"]


def redacted(ctx):
    """Mask fields whose keys contain token, password or key in the configuration view."""
    return _loader.redacted(ctx)
