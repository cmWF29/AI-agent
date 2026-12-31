"""Bootstrap read-only demand settings before any Hive module is assembled."""
import asyncio
from concurrent.futures import Future
from contextlib import asynccontextmanager, contextmanager
import threading
from contextvars import ContextVar
from functools import cache
from pathlib import Path
from string import Template
from types import MappingProxyType
import math
import hashlib
import json
import os
import re
import sys
import zlib

import yaml

_MODULES = Path(__file__).resolve().parent / "ai_new/modules"
DEFAULT_PASSWORD = "123456"


_listener_slots = {}
_listener_lock = threading.Lock()


@asynccontextmanager
async def listener_slot(endpoint, parallel, *, check=None):
    """Admit one transport at a time per physical slot, across ticket event loops."""
    if type(parallel) is not int or parallel < 1:
        raise ValueError(module_text("agent_common/runtime", "listener_parallel"))
    if check:
        check()
    waiter = None
    with _listener_lock:
        lane = _listener_slots.setdefault(endpoint, dict(active=0, waiters={}))
        waiters = lane["waiters"]
        if lane["active"] < parallel:
            lane["active"] += 1
        else:
            waiter = Future()
            waiters[waiter] = None
    try:
        if waiter is not None:
            # asyncio.wait never cancels the cross-thread future. Only the queue
            # transfers a permit, including during cancellation at handoff.
            granted = asyncio.wrap_future(waiter)
            while not granted.done():
                await asyncio.wait((granted,), timeout=policy.nodes.poll_seconds if check else None)
                if check:
                    check()
        yield
    finally:
        with _listener_lock:
            if waiter in waiters:
                del waiters[waiter]
            elif waiters:
                following = next(iter(waiters))
                del waiters[following]
                following.set_result(None)
            else:
                lane["active"] -= 1
                if not lane["active"]:
                    del _listener_slots[endpoint]


def periodic_suffix(sequence, minimum_copies):
    """Return the period and copy count of the longest exact repeated suffix."""
    suffix = sequence[::-1]
    prefix = [0] * len(suffix)
    found = None
    for pos in range(1, len(suffix)):
        n = prefix[pos - 1]
        while n and suffix[n] != suffix[pos]:
            n = prefix[n - 1]
        prefix[pos] = n + int(suffix[n] == suffix[pos])
        length = pos + 1
        period = length - prefix[pos]
        if length >= minimum_copies * period and length % period == 0:
            found = (period, length // period)
    return found


def ticket_owner(ticket_id):
    return "run-" + ticket_id


WORKSPACE_EXCERPTS = ".hive-results"


def workspace_excerpt_path(digest):
    """A stable relative name. Only the complete SHA-256 can verify a saved result."""
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        return None
    return f"{WORKSPACE_EXCERPTS}/{digest:.12}.txt"


def skill_sources(row):
    """All sources of one method, starting with its primary entry."""
    return (row, *row.get("additional_sources", ()))


def checklist_sources(rows, *archives):
    """Keep one original per live digest through owner edits, tool writes and release merges."""
    originals = {}
    for row in rows.values():
        for source in (*skill_sources(row), *(dict(source_sha256=v) for v in row.get("resources", {}).values())):
            if not (key := source.get("source_sha256")) or key in originals:
                continue
            for archive in archives:
                if key in archive:
                    originals[key] = archive[key]
                    break
            else:
                raise ValueError(module_text("agent_common/store", "missing_skill_original"))
    return originals


def checklist_index_revision(catalog):
    """Guard a cache write against catalog replacement without transporting source archives."""
    rows = {k: {name: v for name, v in row.items() if name not in ("source_sha256", "additional_sources")}
            for k, row in catalog["checklists"].items()}
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def node_record_key(value):
    text = re.sub(r"[^\w.-]", "-", str(value or "").strip())
    return text.strip(".-") or "node"


def execution_lease_path(owner):
    return f"leases/l-{node_record_key(owner)}.yaml"


def valid_lease_expiry(value):
    """Never turn an unverifiable lease into an expired claim by coercion."""
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def valid_execution_lease(row):
    return (isinstance(row, dict) and row.get("state") in ("held", "released")
            and all(isinstance(row.get(k), str) and row[k] for k in ("owner", "node", "token"))
            and type(row.get("epoch")) is int and row["epoch"] > 0
            and valid_lease_expiry(row.get("expires_at")))


def creation_digest(record):
    """Bind a pending ticket creation to its exact initial documents across RPC."""
    return hashlib.sha256(json.dumps(record, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def journal_bound(ticket, rec):
    """Check the ticket, project and execution owner together at each journal boundary."""
    identity = ticket.get("pm"), ticket.get("id"), ticket.get("project")
    return all(identity) and identity == (rec.get("id"), rec.get("ticket"), rec.get("project"))


class InvalidCheckpoint(ValueError):
    """A published record cannot supply the state required to continue."""


def checkpoint_error(key, revision):
    messages = {
        "checkpoint_mismatch": lambda: module_text("agent_common/store", "checkpoint_mismatch", revision=revision),
        "inputs_missing": lambda: module_text("agent_common/store", "inputs_missing", revision=revision),
        "human_mismatch": lambda: module_text("agent_common/store", "human_mismatch", revision=revision),
        "decision_missing": lambda: module_text("agent_common/store", "decision_missing", revision=revision),
        "decision_mismatch": lambda: module_text("agent_common/store", "decision_mismatch", revision=revision),
        "preparation_missing": lambda: module_text("agent_common/store", "preparation_missing", revision=revision),
        "ticket_snapshot_missing": lambda: module_text("agent_common/store", "ticket_snapshot_missing", revision=revision),
        "ticket_snapshot_mismatch": lambda: module_text("agent_common/store", "ticket_snapshot_mismatch", revision=revision),
        "inbox_missing": lambda: module_text("agent_common/store", "inbox_missing", revision=revision),
        "inbox_mismatch": lambda: module_text("agent_common/store", "inbox_mismatch", revision=revision),
    }
    return InvalidCheckpoint(messages[key]())


def check_decision(ref, number, prepared_revision, state):
    """One persisted input format for admission, execution and private comparisons."""
    revision = ref["revision"]
    if not isinstance(state, dict):
        raise checkpoint_error("decision_missing", revision)
    saved = state.get("journal")
    turn, meta = state.get("turn"), state.get("meta")
    if (type(number) is not int or number < 1
            or type(prepared_revision) is not int or not 0 < prepared_revision <= revision
            or not isinstance(saved, dict) or saved.get("id") != ref["id"]
            or type(saved.get("revision")) is not int or saved["revision"] != prepared_revision
            or type(saved.get("depth")) is not int or type(saved.get("last")) is bool
            or saved["depth"] < 1 or "last" not in saved or saved["last"] != (number - 1 or None)
            or not isinstance(turn, dict) or type(turn.get("prepared_revision")) is not int
            or turn["prepared_revision"] != prepared_revision or type(turn.get("practice_id")) is not int
            or turn["practice_id"] != number or not isinstance(meta, dict) or type(meta.get("practice_seq")) is not int
            or meta["practice_seq"] != number
            or meta.get("todo_owner") is not True or not isinstance(meta.get("llm_profile"), str)):
        raise checkpoint_error("decision_mismatch", revision)
    preparation = state.get("preparation")
    if (not isinstance(preparation, dict) or not isinstance(preparation.get("grants"), dict)
            or not isinstance(preparation["grants"].get("available"), dict)
            or any(type(value) is not int or value < 1 for value in preparation["grants"]["available"].values())
            or "search_seq" not in preparation or (preparation["search_seq"] is not None and
                (type(preparation["search_seq"]) is not int or preparation["search_seq"] < 1))):
        raise checkpoint_error("preparation_missing", prepared_revision)


def check_ticket_snapshot(rec, state, revision):
    if not isinstance(state, dict) or not isinstance(state.get("record"), dict):
        raise checkpoint_error("ticket_snapshot_missing", revision)
    ticket = state["record"]
    if (not journal_bound(ticket, rec) or ticket.get("status") != "running" or ticket.get("frozen")
            or type(state.get("count")) is not int or state["count"] < 1
            or not isinstance(ticket.get("meta"), dict)):
        raise checkpoint_error("ticket_snapshot_mismatch", revision)


def check_inbox(cursor, request, revision):
    if (not isinstance(cursor, dict) or type(cursor.get("count")) is not int or cursor["count"] < 0
            or type(cursor.get("human_count")) is not int or not 0 <= cursor["human_count"] <= cursor["count"]
            or not isinstance(cursor.get("queued"), list) or not isinstance(request, str)
            or any(type(i) is not int or not 0 <= i < cursor["count"] for i in cursor["queued"])):
        raise checkpoint_error("inbox_missing", revision)


def check_human_prefix(messages, consumed, revision):
    """Only the ordered assigned or superseded prefix may have crossed the inbox cursor."""
    if type(consumed) is not int or consumed < 0:
        raise checkpoint_error("human_mismatch", revision)
    seen = 0
    queued = []
    for index, message in enumerate(messages):
        if message.get("kind") != "human":
            continue
        assigned = "root_round" in message
        skipped = "superseded" in message
        if (not message.get("content") or assigned and skipped
                or assigned and (type(message["root_round"]) is not int or message["root_round"] < 1)
                or skipped and message["superseded"] is not True
                or (assigned or skipped) != (seen < consumed)):
            raise checkpoint_error("human_mismatch", revision)
        if seen >= consumed:
            queued.append(index)
        seen += 1
    if seen < consumed:
        raise checkpoint_error("human_mismatch", revision)
    return queued


def pending_messages(rec):
    """The owner cursor counts accepted human messages, excluding deliveries."""
    humans = [m for m in rec["messages"] if m.get("kind") == "human" and m.get("content")]
    return humans[rec["meta"].get("human_count", 0):]


def interrupt_allowed(rec, message):
    """A live, undispatched slot can stop. An uncertain outcome needs its own acknowledgement."""
    uncertain = rec.get("pending_tool") if rec["meta"].get("recovery") else None
    return bool(message.get("interrupt")) and (not uncertain or message.get("acknowledge") == uncertain)


FREEZE_REASON = "manual_freeze"


def resume_requested(rec):
    """An explicit retry belongs to one request and cannot release a tool."""
    meta = rec["meta"]
    request = meta.get("resume_request")
    return type(request) is int and request == meta.get("practice_seq") and not rec.get("pending_tool")


def journal_idle(rec, project=None):
    """Match a completed owner with no unfinished operation or pending input."""
    meta = rec.get("meta") or {}
    return ((project is None or rec.get("project") == project)
            and rec.get("kind") == "ticket" and rec.get("status") == "idle"
            and meta.get("todo_owner") is True and meta.get("role_state") == "completed"
            and not (rec.get("journal") or {}).get("depth") and not rec.get("stack")
            and not any(rec.get(key) for key in ("in_flight", "pending_tool", "next_input"))
            and not any(meta.get(key) for key in ("blocked", "recovery", "ticket_closed", "interrupting", "exceeded"))
            and not resume_requested(rec) and not pending_messages(rec))


def can_wake(rec, *, retried=False):
    """A queued follow-up cannot release an existing block."""
    meta = rec["meta"]
    block = meta.get("blocked") or {}
    if block.get("reason") == FREEZE_REASON:
        return False
    if not block and not meta.get("recovery"):
        return not journal_idle(rec)
    return retried or resume_requested(rec) or any(
        interrupt_allowed(rec, message) for message in pending_messages(rec))


def _relative_template(template):
    if (not isinstance(template, str) or any(c in template for c in "\\:*?[]%\x00")
            or any(part in ("", ".", "..") for part in template.split("/"))):
        raise ValueError(module_text("agent_common/store", "invalid_record_path"))
    return template


class NamedRecords:
    """Bind a filename template for both lookup and exact owner discovery."""

    def __init__(self, template):
        template = _relative_template(template)
        if (template.count("{") != 1 or template.count("}") != 1
                or "{id}" not in template.rsplit("/", 1)[-1]):
            raise ValueError(module_text("agent_common/store", "invalid_record_name"))
        self.prefix, self.suffix = template.split("{id}")

    def path(self, identifier):
        return self.prefix + identifier + self.suffix

    def identity(self, path):
        owner = path.removeprefix(self.prefix).removesuffix(self.suffix)
        if "/" in owner or "\\" in owner or self.path(owner) != path:
            raise ValueError(module_text("agent_common/store", "invalid_record_name"))
        return owner


def deletion_path(project):
    """One outstanding confirmed deletion per project under its exclusive claim."""
    return f"deletions/{project}.yaml"


def project_record_path(cfg, project):
    return NamedRecords(cfg["projects"]["paths"]["record"]).path(project)


def knowledge_path(project):
    if not isinstance(project, str) or not project or "/" in project:
        raise ValueError(module_text("agent_common/store", "invalid_record_path"))
    return _relative_template(f"knowledge/{project}.yaml")


def knowledge_revision(project, version, sources, width):
    record = dict(project=project, version=version, sources=sources, width=width)
    return hashlib.sha256(json.dumps(record, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def knowledge_transfer(route, args, *, node):
    """Identify the document transfers that can exceed the standard RPC envelope."""
    if not isinstance(args, dict):
        return False
    if not node:
        change = args.get("change")
        return (route == "library-control" and args.get("section") == "knowledge"
                and isinstance(change, dict) and change.get("action") == "save")
    if route == "store.cas":
        value = args.get("value")
        if args.get("module") == "agent/todos" and args.get("path") == "checklists.yaml":
            return all(isinstance(doc, dict) and not set(doc) - {"checklists", "originals"}
                       and isinstance(doc.get("checklists"), dict) and isinstance(doc.get("originals", {}), dict)
                       for doc in (args.get("expected"), value))
        return (args.get("module") == "agent/projects" and isinstance(value, dict)
                and isinstance(value.get("project"), str) and value["project"]
                and args.get("path") == knowledge_path(value["project"]))
    return (route in (
        "cluster.store.vector.known", "cluster.store.vector.lookup",
        "cluster.store.vector.update", "cluster.store.vector.scores") and args.get("collection") == "knowledge")


def scope_directory(paths, project, ticket=None):
    """Resolve a module's project or ticket directory without falling back to a wider scope."""
    key = "project" if ticket is None else "ticket"
    template = _relative_template(paths[key])
    if (not project or template.count("{project}") != 1
            or template.count("{") != template.count("}")
            or template.count("{") != (1 if ticket is None else 2)
            or (ticket is not None and (not ticket or template.count("{ticket}") != 1))):
        raise ValueError(module_text("agent_common/store", "invalid_scope_directory"))
    return template.format(project=project, ticket=ticket)


class TicketRecords:
    """Derive discovery, ownership and private directories from one ticket record template."""

    def __init__(self, cfg):
        self.template = _relative_template(cfg["tickets"]["paths"]["record"])
        parts = self.template.split("/")
        if (parts.count("{project}") != 1 or parts[-2:-1] != ["{id}"]
                or self.template.count("{") != 2 or self.template.count("}") != 2
                or "{project}" not in parts[1:-2]):
            raise ValueError(module_text("agent/tickets", "invalid_record_path"))
        self.project_index = parts.index("{project}")
        self.project_template = "/".join(parts[:self.project_index + 1])
        self.directory_template = "/".join(parts[:-2])

    def path(self, project, ticket):
        return self.template.format(project=project, id=ticket)

    def project_dir(self, project):
        return self.project_template.format(project=project)

    def directory(self, project, ticket):
        base = self.directory_template.format(project=project)
        return base + "/" + ticket if ticket else base

    def identity(self, path):
        parts = path.split("/")
        if len(parts) != len(self.template.split("/")):
            return None
        project, ticket = parts[self.project_index], parts[-2]
        if project and ticket and self.path(project, ticket) == path:
            return project, ticket
        return None


class Settings:
    __slots__ = ("_values",)

    def __init__(self, values):
        object.__setattr__(self, "_values", MappingProxyType({
            k: Settings(v) if isinstance(v, dict) else v for k, v in values.items()
        }))

    def __getattr__(self, key):
        try:
            return self._values[key]
        except KeyError:
            raise AttributeError(f"Missing demand setting {key}") from None

    def __setattr__(self, key, value):
        raise AttributeError("Change the owning demand YAML and restart Hive.")

    def values(self):
        return {k: v.values() if isinstance(v, Settings) else v for k, v in self._values.items()}


def pc_ports(ports):
    local = {"ollama", "relay", "native", "decoder", "reranker"}
    if set(ports) != local | {"forwarded"}:
        raise ValueError("Use the managed Ollama, relay, native, decoder and reranker ports defined by platform-contract.")
    if (any(type(port) is not int or not 1 <= port <= 65535 for port in ports.values())
            or len({ports[key] for key in local}) != len(local)):
        raise ValueError("Set valid TCP ports and keep all local inference listeners separate.")
    return ports


def provider_tools(tools, codec):
    """Some external templates display top-level fields without anyOf branches."""
    def annotate(tool):
        fn = tool.get("function", {})
        params = fn.get("parameters") or {}
        forms = params.get("anyOf")
        if not forms or not params.get("properties"):
            return tool
        calls = []
        for form in forms:
            if not isinstance(form, dict) or "properties" not in form:
                return tool
            required = set(params.get("required", ())) | set(form.get("required", ()))
            args = []
            for name, detail in form["properties"].items():
                label = name if name in required else name + "?"
                values = detail.get("enum") if isinstance(detail, dict) else None
                shared = params["properties"].get(name, {})
                if not values and isinstance(shared, dict) and shared.get("type") == "boolean":
                    values = shared.get("enum")
                if values:
                    label += "=" + "|".join(codec.dumps(v, ensure_ascii=False) for v in values)
                args.append(label)
            calls.append(fn["name"] + "(" + ", ".join(args) + ")")
        forms = module_text("agent_common/llm", "provider_forms", calls=" | ".join(calls))
        return dict(tool, function=dict(fn, description=" ".join(filter(None, (fn.get("description"), forms)))))

    return [annotate(tool) for tool in tools] if tools else tools


def native_model(cfg):
    """The resident launches the decoder only for the selected PC model."""
    config = cfg["llm"]
    installed = config.get("native_model")
    if cfg.get("pc_route") in ("local", "relay") and installed == config.get("profiles", {}).get("pc", {}).get("model"):
        return installed


DEEPSEEK_MESSAGES = "https://api.deepseek.com/anthropic"
DEEPSEEK_BETA = "https://api.deepseek.com/beta"
DEEPSEEK_ENDPOINTS = (DEEPSEEK_MESSAGES, DEEPSEEK_BETA)


def model_window(profile, settings, *, managed=False):
    """Match a physical decoder or a specific provider. A name alone cannot select a window."""
    if managed:
        windows = settings.model_windows.native
    elif (profile.get("base_url") or "").rstrip("/") in DEEPSEEK_ENDPOINTS:
        windows = settings.model_windows.deepseek
    else:
        return None
    return windows.values().get(profile.get("model"))


def resident_options(pc):
    """Map PC startup settings to the options verified by the resident."""
    return dict(num_ctx=pc["context_length"], num_batch=pc["num_batch"])


def embedding_window(todos, *, errors=None):
    """Resolve the document and service window independently of the chat model."""
    size = todos.get("embedding_context_length", policy.pc.resident.embedding_window)
    if type(size) is not int or size < 1:
        messages = data_text("agent/todos", "prompts.yaml")["vector_messages"] if errors is None else errors
        raise ValueError(messages["length"])
    return size


def embedding_request(todos, texts, *, errors=None):
    """Use identical Ollama load options for the resident and every embedding request."""
    size = embedding_window(todos, errors=errors)
    request = dict(model=todos["embedding_model"], input=texts, truncate=False,
                   options=dict(num_ctx=size, num_batch=policy.pc.resident.embedding_batch_tokens))
    if "embedding_keep_alive" in todos:
        request["keep_alive"] = todos["embedding_keep_alive"]
    layers = todos.get("embedding_gpu_layers")
    if layers is not None:
        if type(layers) is not int or layers < 0:
            messages = data_text("agent/todos", "prompts.yaml")["vector_messages"] if errors is None else errors
            raise ValueError(messages["layers"])
        request["options"]["num_gpu"] = layers
    return request


def resident_sampling(decoder, tools, think, temperature):
    """Bind effective sampling to the native wire while keeping explicit temperature separate."""
    values = (decoder.thinking.values() if tools and think is True
              else dict(temperature=decoder.temperature, top_k=decoder.top_k))
    if temperature is not None:
        values["temperature"] = temperature
    return dict(values, repeat_penalty=decoder.repeat_penalty)


def native_port(cfg, model):
    """Use the same local PC listener for inference and generation residency checks."""
    if cfg.get("pc_route") == "local" and model and model == native_model(cfg):
        return cfg["llm"]["native_port"]


def demand_directory():
    external = os.environ.get("AI_NEW_DATA")
    if external:
        return Path(external) / "agent_common/demand_engine/demands"
    return _MODULES / "agent_common/demand_engine/data/demands"


def native_batch():
    """Use the same call roles for sampling, dispatch and sibling dependencies."""
    return _batch_roles(demand_directory() / "todo-infer.yaml")


def image_contract():
    return _text_catalog(demand_directory() / "ticket-models.yaml")["installation"]["image"]


def renderer_argv(settings):
    """Provision and identify the same private executable binding on any host."""
    return [sys.executable, "-I", "-B", str(_MODULES.parents[1] / "scripts/local_image.py"),
            "render", str(settings)]


def renderer_binding(command):
    """Return an installed contract, an unavailable marker, or None for ordinary commands."""
    if command.get("project") != "*":
        return None
    image = image_contract()
    argv = command.get("argv")
    if command.get("name") != image["name"] or not argv:
        return None
    if argv != renderer_argv(argv[-1]):
        return None
    settings = Path(argv[-1])
    try:
        if (not settings.is_absolute() or settings.name != "service.yaml"
                or not Path(argv[0]).is_file() or not Path(argv[-3]).is_file()
                or not (settings.parent / "service.key").is_file()):
            return {}
        cfg = yaml.safe_load(settings.read_bytes())
        if not isinstance(cfg, dict) or not isinstance(cfg.get("render"), dict):
            return {}
        args = cfg["arguments"]
        paths = [cfg["server"], *(args[args.index(flag) + 1] for flag in image["weights"])]
        if not all((settings.parent / path).is_file() for path in paths):
            return {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, yaml.YAMLError):
        return {}
    return image


def valid_image_arguments(values):
    field = image_contract()["argv"]
    return (isinstance(values, list) and field["minItems"] <= len(values) <= field["maxItems"]
            and all(isinstance(v, str) and re.search(field["items"]["pattern"], v) for v in values))


@cache
def _batch_roles(path):
    roles = Settings(yaml.safe_load(path.read_bytes())["batch"])
    names = {roles.delegate, roles.exclusive, roles.final}
    fields = {roles.earlier_siblings, roles.handoff}
    if len(names) != 3 or len(fields) != 2 or not all(isinstance(k, str) and k for k in names | fields):
        raise ValueError(path)
    return roles


def data_text(module, filename):
    """Read a static module catalog from the same deployment as the demands."""
    group, owner = module.split("/")
    if (group not in {"agent", "agent_common"} or not owner.isidentifier()
            or not filename.endswith(".yaml") or not filename[:-5].isidentifier()):
        raise ValueError(f"Invalid text catalog {module}/{filename}")
    external = os.environ.get("AI_NEW_DATA")
    directory = (type(_MODULES)(external) / group / owner if external else _MODULES / group / owner / "data")
    return _text_catalog(directory / filename)


@cache
def _text_catalog(path):
    data = yaml.safe_load(path.read_bytes())
    if not isinstance(data, dict):
        raise ValueError(path)
    return data


_messages = ContextVar("module_messages", default=None)
_reading = ContextVar("reading_module_messages", default=False)


@contextmanager
def bind_messages(storage):
    """Pin each module's text on first use within the current ticket or fork."""
    reader = getattr(storage, "message_catalog", None)
    token = _messages.set((reader, {}) if reader else None)
    try:
        yield
    finally:
        _messages.reset(token)


def module_text(module, key, /, **fields):
    """Substitute runtime data once, without interpreting its contents as a template."""
    binding = _messages.get()
    if binding is None:
        catalog = data_text(module, "messages.yaml")
    else:
        reader, sources = binding
        if module not in sources:
            if _reading.get():
                raise RuntimeError(f"Nested message catalog request for {module}")
            token = _reading.set(True)
            try:
                data = reader(module)
                if not isinstance(data, dict):
                    raise ValueError(f"{module}/messages.yaml")
                sources[module] = data
            finally:
                _reading.reset(token)
        catalog = sources[module]
    return Template(catalog[key]).substitute(fields)


def _validate(values, prefix=""):
    if prefix == "pc.decoder.":
        thinking = values.get("thinking")
        if (not isinstance(thinking, dict) or set(thinking) != {"temperature", "top_p", "top_k", "min_p"}
                or any(isinstance(value, dict) for value in thinking.values())):
            raise ValueError("pc.decoder.thinking requires temperature, top_p, top_k and min_p")
    for name, value in values.items():
        key = prefix + name
        if isinstance(value, dict):
            _validate(value, key + ".")
        elif key == "defaults.llm.deepseek_protocol":
            if value not in ("strict", "messages"):
                raise ValueError("Choose strict or messages for the DeepSeek protocol.")
        elif key == "reranker.backend":
            if value not in ("reranker", "chat"):
                raise ValueError("Choose reranker or chat for reranker.backend.")
        elif key == "reranker.gpu_layers" and value == "all":
            continue
        elif key == "reranker.kv_cache":
            if value not in ("f16", "q8_0", "q4_0"):
                raise ValueError("Use f16, q8_0 or q4_0 for reranker.kv_cache.")
        elif key in {"reranker.threshold", "recall.memory_relevance_weight"}:
            if type(value) not in (int, float) or not 0 <= value <= 1:
                raise ValueError(f"{key} requires a score between zero and one")
        elif key in {"fork.until_return", "pc.decoder.cache_prompt", "reranker.flash_attention"}:
            if type(value) is not bool:
                raise ValueError(f"{key} requires a boolean")
        else:
            fractional = key in {"renderer.max_vram", "renderer.render.cfg_scale", "defaults.llm.temperature", "http.discard_seconds", "command.poll_seconds",
                                 "pc.decoder.temperature", "pc.decoder.repeat_penalty", "pc.resident.slot_prompt_similarity",
                                 "pc.decoder.thinking.temperature", "pc.decoder.thinking.top_p", "pc.decoder.thinking.min_p",
                                 "net.retry_initial", "net.retry_ceiling", "storage.lock_seconds", "storage.claim_wait_seconds",
                                 "storage.lock_poll", "storage.retry_initial", "storage.retry_ceiling",
                                 "acceptance.probe_interval"} or key.startswith("defaults.llm.pricing.")
            if type(value) not in ((int, float) if fractional else (int,)) or not math.isfinite(value):
                raise ValueError(f"Invalid numeric type for {key}")
            if (key.endswith("keep_alive") or key == "renderer.render.seed") and value >= -1:
                continue
            if key in {"defaults.llm.temperature", "pc.decoder.temperature", "net.retries", "storage.claim_wait_seconds",
                       "reranker.gpu_layers",
                       "pc.decoder.thinking.min_p",
                       "context.schema_padding_percent", "pc.todos.embedding_gpu_layers",
                       "pc.decoder.resolved_trigger_type"} and value == 0:
                continue
            if value <= 0:
                raise ValueError(f"{key} must be positive")
            if key in {"pc.decoder.thinking.top_p", "pc.decoder.thinking.min_p"} and value > 1:
                raise ValueError(f"{key} cannot exceed one")
            if key == "pc.resident.slot_prompt_similarity" and value >= 1:
                raise ValueError(f"{key} must be below one")
            if key == "storage.log_gzip_level" and value > zlib.Z_BEST_COMPRESSION:
                raise ValueError(f"{key} exceeds the maximum gzip compression level")


def settings_path(directory):
    if directory == _MODULES / "agent_common/demand_engine/data/demands":
        root = _MODULES / "agent_common/config/data"
    else:
        root = directory.parent.parent / "config"
    if root.resolve() != root.parent.resolve() / root.name or root.is_symlink():
        raise ValueError("Expected a regular configuration directory.")
    path = root / "console-overrides.yaml"
    if path.is_symlink() or path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError("Expected a regular settings file.")
    return path


def read_settings(directory):
    path = settings_path(directory)
    if not path.exists():
        return {}
    values = yaml.safe_load(path.read_bytes())
    if not isinstance(values, dict):
        raise ValueError("Expected an override mapping.")
    return values


def controls(directory):
    return yaml.safe_load((directory / "settings-control.yaml").read_bytes())["controls"]


@cache
def policy_minimum(field):
    """Read a runtime floor from the same range as its settings control."""
    spec = controls(_startup_directory)
    rule, = [group[field] for group in spec["policy"].values() if field in group]
    return spec["ranges"][rule][0]


def load_policy(directory, overrides=None):
    def read(name):
        path = directory / (name + ".yaml")
        doc = yaml.safe_load(path.read_bytes())
        if doc.get("id") != name or not isinstance(doc.get("settings"), dict):
            raise ValueError(f"Missing settings in {path}. Stage matching demand YAML before starting Hive.")
        return doc

    platform = read("platform-contract")
    groups = platform["settings"]
    groups["fork"] = read("ticket-fork")["settings"]
    for group, key in (("tickets", "title_chars"), ("tickets", "note_chars"), ("tickets", "history_note_chars"),
                       ("storage", "log_gzip_min_bytes"), ("storage", "log_gzip_level"),
                       ("console", "file_page_items"), ("recall", "candidates"), ("recall", "query_chars"),
                       ("reranker", "backend"), ("recall", "memory_relevance_weight"), ("recall", "embedding_dispatch_chars"),
                       ("context", "repeated_generation_tokens")):
        if key not in groups.get(group, {}):
            raise ValueError(f"Missing {group}.{key} in {directory}/platform-contract.yaml. "
                             "Stage matching demand YAML and console assets before starting Hive.")
    if overrides is None:
        overrides = read_settings(directory)
    if overrides:
        editable = {path for fields in controls(directory)["policy"].values() for path in fields}
        for key, value in overrides.items():
            if key.startswith("policy."):
                path = key.removeprefix("policy.")
                if path not in editable:
                    raise ValueError("Unknown policy setting.")
                parent = groups
                *parts, leaf = path.split(".")
                for part in parts:
                    parent = parent[part]
                if leaf not in parent or isinstance(value, dict):
                    raise ValueError("Unknown policy field.")
                parent[leaf] = value
    _validate(groups)
    for window in groups["model_windows"]["native"].values():
        size, original = window["context_length"], window["yarn_original_context"]
        if size > original and size % original:
            raise ValueError("An expanded window must be a multiple of the original YaRN context.")
    for window in groups["model_windows"]["deepseek"].values():
        if window["max_output_tokens"] > window["context_length"]:
            raise ValueError("The DeepSeek output ceiling cannot exceed the combined context.")
    groups["reranker_model"] = platform["reranker_model"]
    result = Settings(groups)
    rank = result.reranker
    if rank.gpu_layers and not rank.flash_attention and rank.kv_cache != "f16":
        raise ValueError("Quantized ranking value caches require flash attention.")
    if rank.template_tokens >= rank.context_tokens or rank.ubatch_tokens > rank.batch_tokens:
        raise ValueError("Reserve reranker context beyond its template and fit each microbatch in its batch.")
    if rank.request_pair_bytes < rank.context_tokens:
        raise ValueError("Set reranker.request_pair_bytes high enough for one complete ranking window.")
    if result.context.reserve_divisor <= 1 or result.context.repetition_count <= 1:
        raise ValueError("Reserve part of the window and require repeated output before interception.")
    if not result.session.nonce_floor <= result.fork.cursor_bytes <= result.session.nonce_ceiling:
        raise ValueError("Fork cursor size is outside the nonce contract.")
    if result.nodes.heartbeat_seconds >= result.nodes.ttl_seconds:
        raise ValueError("Node heartbeat_seconds must be shorter than ttl_seconds.")
    if result.nodes.lease_ttl_seconds < result.nodes.ttl_seconds:
        raise ValueError("Node lease_ttl_seconds must cover one heartbeat timeout.")
    nodes = result.nodes
    if (nodes.renew_min_seconds > nodes.renew_max_seconds or
            nodes.renew_max_seconds >= max(nodes.claim_ttl_floor_seconds,
                                            nodes.lease_ttl_seconds * nodes.lease_claim_factor)):
        raise ValueError("The claim renewal interval must fit inside its lifetime.")
    return result


def console_settings(settings):
    return dict(settings.console.values(), title_chars=settings.tickets.title_chars,
                note_chars=settings.tickets.note_chars, until_return=settings.fork.until_return,
                sample_decisions=settings.fork.sample_decisions, comparison_pairs=settings.fork.comparison_pairs,
                idle_minutes=settings.fork.idle_minutes, selector_backend=settings.reranker.backend)


_startup_directory = demand_directory()
_startup_settings = read_settings(_startup_directory)
policy = load_policy(_startup_directory, _startup_settings)


def startup_settings(directory):
    """Use the same boot revision in configuration and policy, including staged test roots."""
    return dict(_startup_settings) if directory == _startup_directory else read_settings(directory)


def tool_parameters(params, *, controls=None):
    """Resolve configuration and references to fields shared with a native control."""
    names = {"{recall.dialogue_page}": policy.recall.dialogue_page,
             "{recall.page_chars}": policy.recall.page_chars,
             "{tickets.history_note_chars}": policy.tickets.history_note_chars,
             "{command.timeout_seconds}": policy.command.timeout_seconds,
             "{command.name_chars}": policy.command.name_chars}

    def render(value):
        if isinstance(value, dict):
            if "from_control" in value:
                source = value["from_control"]
                catalog = controls if controls is not None else data_text("agent/todos", "prompts.yaml")["controls"]
                fields = [field for tool in catalog if tool["name"] == source for field in tool["params"]
                          if field["name"] == value["name"] and field.get("required")]
                if len(fields) != 1 or "from_control" in fields[0]:
                    raise ValueError(f"Invalid shared parameter {source}.{value['name']}")
                # The receiving action owns its usage guidance and requiredness.
                value = dict(fields[0], from_control=source, desc=value.get("desc", fields[0]["desc"]))
                value.pop("required")
            return {key: render(v) for key, v in value.items()}
        if isinstance(value, list):
            return [render(v) for v in value]
        if isinstance(value, str):
            for key, scalar in names.items():
                value = value.replace(key, str(scalar))
        return value

    return render(params)
