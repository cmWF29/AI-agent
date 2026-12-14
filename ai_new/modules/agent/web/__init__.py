"""Serve a console driven by the registry and demand list, independent of business terms. Store reads pages."""
from __future__ import annotations

from .private import _panel


def setup(ctx):
    return _panel.setup(ctx)
