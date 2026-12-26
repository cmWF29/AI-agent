"""Execute console and internal demands through one registered entry."""
from __future__ import annotations

from hive_policy import module_text

from .private import _engine


async def _route_run(ctx, payload):
    demand_id = payload.get("id")
    if not isinstance(demand_id, str) or not demand_id.strip():
        raise ctx.ApiError(module_text("agent_common/demand_engine", "invalid_id"), code="bad_id", status=400)
    inputs = payload.get("input")
    if inputs is None:
        inputs = {}
    if not isinstance(inputs, dict):
        raise ctx.ApiError(module_text("agent_common/demand_engine", "invalid_input"), code="bad_input", status=400)
    return await ctx.demand_engine.arun_callable(demand_id, inputs)


def setup(ctx):
    """装配入口：装填 ctx.demand_engine（需求装载 + 解释执行）。"""
    ctx.demand_engine = _engine.Engine(ctx)
    ctx.api.register("demand_engine.run", _route_run, "按名跑一段编排需求", module="demand_engine")
    return ctx.demand_engine
