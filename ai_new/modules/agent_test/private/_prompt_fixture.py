"""Run the checked-in decision demand through the real interpreter without a model."""
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import yaml
from ai_new.modules.agent_common.clock.private import _clock
from ai_new.modules.agent_common.codec.private import _codec

from ai_new.modules.agent.todos.private import _contract
from ai_new.modules.agent_common.demand_engine.private import _engine, _schema


MODULES = Path(__file__).resolve().parents[2]
DEMANDS = MODULES / "agent_common/demand_engine/data/demands"


def read_archive(ctx, rec, args):
    from ai_new.modules.agent.todos.private import _recall
    origin, raw = _recall.archive_source(ctx, rec, args)
    return _recall.archive_result(origin, raw, args)


def load(file):
    return yaml.safe_load(file.read_text(encoding="utf-8"))


def engine_for(demand, api=None):
    def call(name, payload, caller=None):
        if name != "todos.compose":
            raise AssertionError(name)
        return _contract.compose(None, payload)

    async def acall(name, payload, caller=None):
        return await api.acall(name, payload, caller=caller)

    engine = _engine.Engine(SimpleNamespace(api=SimpleNamespace(call=call, acall=acall)))
    engine._load = lambda: [_schema.flatten(row) for row in demand]
    return engine


@lru_cache
def fixture():
    data = load(MODULES / "agent/todos/data/prompts.yaml")
    return data, [load(f) for f in DEMANDS.glob("todo-*.yaml")], load(MODULES / "agent/todos/data/execution.yaml")


def bind_case(case):
    data, rows, execution = fixture()
    case.enterContext(_contract.bind(data, engine_for(rows, case), execution, _codec, _clock))


def selector_numbers(properties):
    item = properties["selected"]["items"]
    return item["properties"]["number"]["enum"] if item["type"] == "object" else item["enum"]


def selector_choices(kind, positions):
    if kind == "notes":
        return [dict(number=n, source="S1") for n in positions]
    return positions


class SessionRecord(dict):
    log = SimpleNamespace(uid="00000000-0000-0000-0000-000000000001")


def guide(turn, choices, trace):
    from ai_new.modules.agent.todos.private import _recall
    facts, values = _recall.tool_facts(turn, choices, [t["name"] for t in choices], trace)
    return _contract.assemble(facts, dict(values, number=1, started_at=_clock.iso(0)))["tools"]


def registered_tools(owner, handlers):
    """Use the production installer against source data without a live store."""
    from ai_new.modules.agent_common.tools.private._registry import ToolRegistry

    def call(name, payload, caller=None):
        if name != "store.read" or payload["module"] != owner:
            raise AssertionError((name, payload))
        return {"value": load(MODULES / owner / "data" / payload["path"])}

    registry = ToolRegistry(SimpleNamespace(api=SimpleNamespace(call=call)))
    registry.install(owner, **handlers)
    return registry._tools.values()


def assignment(goal):
    return dict(goal=goal, context="Use the supplied receipts.", constraints="No additional limits.",
                expected_output="Return the observation.")


def assigned(goal):
    return f"[goal]\n{goal}\n[context]\nUse the supplied receipts.\n[constraints]\nNo additional limits.\n[expected_output]\nReturn the observation."


def native_reply(plan):
    if isinstance(plan, str):
        return dict(content=plan, finish="stop")
    if "done" in plan:
        actions = [dict(name="done", arguments=plan["done"])]
    elif "here" in plan:
        actions = plan["here"]
    else:
        actions = []
        for item in [*plan["todos"], *plan.get("following", [])]:
            args = dict(item)
            if args.pop("tools", []):
                raise AssertionError("Delegate first. The child emits its own tool calls.")
            if isinstance(args.get("input"), str):
                args["input"] = assignment(args["input"])
            actions.append(dict(name="todo", arguments=args))
    return dict(content="", finish="tool_calls", tool_calls=[dict(function=op, type="function", id=str(n))
                for n, op in enumerate(actions, 1)])
