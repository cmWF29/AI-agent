"""Bind the local module registry. Model providers use the network adapter."""
from .private import _registry
from .private._errors import ApiError


def setup(ctx):
    ctx.ApiError = ApiError
    ctx.api = _registry.Registry(ctx)
    return ctx.api
