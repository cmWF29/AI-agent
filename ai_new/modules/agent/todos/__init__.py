"""Compose, run and replay the serial Todo stack of a ticket."""
from .private import _compare, _fork, _context, _execute, _contract, _replay
from .private import _library, _recall, _skill


def setup(ctx):
    ctx.api.register("todos.library", _library.manage, module="todos", internal=True)
    ctx.api.register("todos.prerequisites", _execute.prerequisites, module="todos", internal=True)
    ctx.api.register("todos.compose", _contract.compose, module="todos", internal=True)
    ctx.forks = _fork.Forks()
    ctx.api.register("todos.fork", ctx.forks.run, module="todos", internal=True)
    ctx.api.register("todos.compare", _compare.sample, module="todos", internal=True)
    ctx.api.register("todos.replay", _replay.replay, module="todos", internal=True)
    ctx.api.register("todos.run_ticket", _execute.run_ticket, module="todos", internal=True)
    ctx.tools.install("agent/todos", context=_context.operate, checklist=_skill.operate)
    return True


def start(ctx):
    """Prune seed vectors for local edits or removals after the release merge."""
    import logging
    try:
        _recall.prune_checklists(ctx)
    except Exception as exc:
        logging.getLogger(__name__).warning("Checklist index cleanup pending (%s)", type(exc).__name__)
