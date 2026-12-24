"""Provide the single platform entry point for running external programs.

Accept argv, stdin, a time limit and an interrupt flag. Return the
exit code and output. Pass argv directly to avoid shell command
concatenation. Poll the interrupt flag and kill long-running processes
on request. All modules must start processes through this capability.
"""
from __future__ import annotations

from .private import _runner


async def _route_run(ctx, payload):
    """Use async subprocesses so the event loop can run other tasks while waiting without occupying a thread."""
    root = ctx.storage.checkpoint_root()
    if root:
        payload = dict(payload, cwd=payload.get("cwd") or root, sandbox=dict(engine="checkpoint", root=root))
    return await _runner._arun(ctx, payload)


def setup(ctx):
    ctx.api.register("exec.run", _route_run, "Run a process with argv and stdin and return its exit code and output.",
                     module="exec", internal=True)
    return True
