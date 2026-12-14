"""Route HTTP requests through the API registry and handle static assets and authentication.

setup creates the server and binds the port. Only start accepts
requests. The composition root calls start after every
module finishes setup, so the lifecycle enforces the order.
"""
from __future__ import annotations

from .private import _server


def setup(ctx):
    """Create the server, bind the port and declare listen and failure hooks without accepting requests."""
    ctx.http = _server.setup(ctx)
    return ctx.http


def start(ctx):
    """Start accepting requests during the second assembly phase."""
    return _server.start(ctx, ctx.http)
