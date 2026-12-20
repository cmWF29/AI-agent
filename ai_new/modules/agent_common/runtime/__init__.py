"""Schedule one worker per active ticket and apply declared effects."""
from .private import _core


def setup(ctx):
    ctx.runtime = _core.Runtime(ctx)
    ctx.api.register("runtime.apply", ctx.runtime.apply, module="runtime", internal=True)
    return True
