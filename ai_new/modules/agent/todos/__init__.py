"""Compose, run and replay the serial Todo stack of a ticket."""
from .private import _context, _execute, _label_tree, _contract, _replay, _tool_labels


def setup(ctx):
    ctx.api.register("todos.compose", _contract.compose, module="todos", internal=True)
    ctx.api.register("todos.replay", _replay.replay, module="todos", internal=True)
    ctx.api.register("todos.run_ticket", _execute.run_ticket, module="todos", internal=True)
    ctx.tools.install("agent/todos", context=_context.operate, tool_labels=_tool_labels.operate,
                      checklist=_label_tree.operate)
    return True
