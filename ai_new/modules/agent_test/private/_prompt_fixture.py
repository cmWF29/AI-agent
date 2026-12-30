"""Run the checked-in decision demand through the real interpreter without a model."""
from copy import deepcopy
import re
from functools import lru_cache
import json
from pathlib import Path
from string import Template
from types import SimpleNamespace

import yaml
from ai_new.modules.agent_common.clock.private import _clock
from ai_new.modules.agent_common.codec.private import _codec

from ai_new.modules.agent.todos.private import _contract
from ai_new.modules.agent_common.demand_engine.private import _engine, _schema


MODULES = Path(__file__).resolve().parents[2]
DEMANDS = MODULES / "agent_common/demand_engine/data/demands"


def decoder_evidence(request, events):
    """Model an external decoder's settings echo on the managed native profile."""
    sampler = request.get("native") or {}
    if "grammar" in sampler:
        from ai_new.modules.agent_common.llm import native_prompt
        markers = dict(zip(("start", "end"), sampler["preserved_tokens"][-2:]))
        events[0]["decoder_request"] = dict(sampler, prompt=native_prompt(request, markers, json))
        start = sampler["grammar_triggers"][0]["value"]
        # The stand-in decoder uses its local token table. No live vocabulary ID is assumed.
        token = sampler["preserved_tokens"].index(start)
        from hive_policy import policy
        trigger = dict(value=start, type=policy.pc.decoder.resolved_trigger_type, token=token)
        settings = dict(grammar=sampler["grammar"], grammar_lazy=True,
                        grammar_triggers=[trigger], preserved_tokens=list(range(len(sampler["preserved_tokens"]))))
        if any(item.get("message", {}).get("tool_calls") for item in events):
            events[-1]["tool_start_token"] = token
        events[-1]["decoder_event"] = dict(stop=True, generation_settings=settings)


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


def fixture_store(case):
    """Provide the ordinary detached journal for per-request full-text lookups."""
    from tempfile import TemporaryDirectory
    from ai_new.modules.agent_common.store.private._panel import Storage
    from ai_new.modules.agent_common.api.private._errors import ApiError
    return Storage(SimpleNamespace(data_root=Path(case.enterContext(TemporaryDirectory())), ApiError=ApiError))


def bind_case(case):
    data, rows, execution = deepcopy(fixture())
    case.enterContext(_contract.bind(data, engine_for(rows, case), execution, _codec, _clock))


def prompt(path, /, **values):
    """Read expected wording from the source contract independently of request assembly."""
    value = fixture()[0]
    while path not in value:
        key, path = path.split(".", 1)
        value = value[key]
    value = value[path]
    return Template(value).substitute(values) if values else value


def ranker_query(kind, query, *, instruction=None):
    """Render the expected scoring request from the independent release YAML."""
    if instruction is None:
        instruction = Template(prompt("reranker_instructions." + kind)).substitute()
    return prompt("recall.reranker_query", instruction=instruction, query=query)


def ranker_response(rows, **fields):
    from hive_policy import policy
    result = dict(model=policy.reranker_model.derived_sha256, results=rows)
    result.update(fields)
    return dict(ok=True, status=200, text=json.dumps(result))


def memory_result(name, position, state):
    return prompt("recall.memory_result", name=name, position=position, status=prompt("memory_labels." + state))


def prompt_pattern(path, /, **values):
    """Match a rendered template when some values are generated during the test."""
    template = Template(prompt(path))
    slots = {k: values.get(k, "UNBOUND_FIELD") for k in template.get_identifiers()}
    return re.escape(template.substitute(slots)).replace("UNBOUND_FIELD", r"[\s\S]+?")


def user_input(text, owner="root"):
    return prompt("user.input", origin=prompt("user." + owner), text=text)


def note_indices(text):
    marker = "NOTE_INDEX"
    link = re.escape(prompt("recall.method_link", index=marker)).replace(marker, r"(\d+)")
    return [int(index) for index in re.findall(link, text)]


@lru_cache
def builtin(name, parameter=None):
    """Look up a declaration by stable name, independent of its catalog position."""
    controls = [*prompt("controls"), prompt("publication")]
    spec = next((row for row in controls if row["name"] == name), None)
    if spec is None:
        for owner in ("agent/todos", "agent_common/tools", "agent/tickets"):
            catalog = load(MODULES / owner / "data/builtins.yaml")
            if name in catalog:
                spec = catalog[name]
                break
        else:
            raise KeyError(name)
    if parameter is None:
        return spec
    return next(field for field in spec["params"] if field["name"] == parameter)


def selector_numbers(properties):
    item = properties["selected"]["items"]
    return item["properties"]["number"]["enum"] if item["type"] == "object" else item["enum"]


def selector_source(prompts, number, kind, text):
    recall = prompts["recall"]
    source = Template(recall["selector_source_id"]).substitute(number=number)
    return Template(recall["selector_source"]).substitute(
        source=source, origin=prompts["selector_source_types"][kind], text=text)


def selector_text(prompts, kind, limit, rows, query):
    """Check the wire against the YAML and fixture facts without calling the request builder."""
    template = prompts["recall"][{"tools": "selector", "notes": "selector_notes", "memory": "selector_memory"}[kind]]
    data = "\n".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in rows)
    collection = prompts["selector_collections"][kind]
    if kind == "tools" and any(row.get("operations") for row in rows):
        collection += "\n" + prompts["recall"]["selector_operations"]
    return Template(template).substitute(collection=collection, limit=limit, candidates=data, query=query)


def selector_choices(kind, positions):
    if kind == "notes":
        return [dict(number=n, source="S1") for n in positions]
    return positions


class SessionRecord(dict):
    log = SimpleNamespace(uid="00000000-0000-0000-0000-000000000001")


def guide(turn, choices):
    from ai_new.modules.agent.todos.private import _recall
    facts, values = _recall.tool_facts(turn, choices)
    return _contract.assemble(facts, values)["tools"]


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
    return prompt("user.brief", **assignment(goal))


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
            actions.append(dict(name="todo", arguments=dict(item)))
    return dict(content="", finish="tool_calls", tool_calls=[dict(function=op, type="function", id=str(n))
                for n, op in enumerate(actions, 1)])
