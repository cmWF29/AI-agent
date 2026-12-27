"""Bootstrap read-only demand settings before any Hive module is assembled."""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import cache
from pathlib import Path
from string import Template
from types import MappingProxyType
import math
import os

import yaml

_MODULES = Path(__file__).resolve().parent / "ai_new/modules"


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
            or meta["practice_seq"] != number or type(meta.get("note_responses")) is not bool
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
            or not isinstance(ticket.get("meta"), dict) or type(ticket["meta"].get("note_responses")) is not bool):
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


def project_record_path(cfg, project):
    return NamedRecords(cfg["projects"]["paths"]["record"]).path(project)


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
    if set(ports) != {"ollama", "relay", "forwarded"}:
        raise ValueError("Use one Ollama port for chat and embeddings. Remove separate chat and embedding ports.")
    if (any(type(port) is not int or not 1 <= port <= 65535 for port in ports.values())
            or ports["ollama"] == ports["relay"]):
        raise ValueError("Set valid TCP ports and keep the local relay separate from Ollama.")
    return ports


def demand_directory():
    external = os.environ.get("AI_NEW_DATA")
    if external:
        return Path(external) / "agent_common/demand_engine/demands"
    return _MODULES / "agent_common/demand_engine/data/demands"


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
        raise ValueError(f"Expected a text catalog in {path}")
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
    for name, value in values.items():
        key = prefix + name
        if isinstance(value, dict):
            _validate(value, key + ".")
        elif key in {"fork.until_return", "tickets.note_responses"}:
            if type(value) is not bool:
                raise ValueError(f"{key} requires a boolean")
        else:
            fractional = key in {"renderer.max_vram", "renderer.render.cfg_scale", "defaults.llm.temperature", "http.discard_seconds", "command.poll_seconds",
                                 "net.retry_initial", "net.retry_ceiling", "storage.lock_seconds", "storage.claim_wait_seconds",
                                 "storage.lock_poll", "storage.retry_initial", "storage.retry_ceiling",
                                 "acceptance.probe_interval"} or key.startswith("defaults.llm.pricing.")
            if type(value) not in ((int, float) if fractional else (int,)) or not math.isfinite(value):
                raise ValueError(f"Invalid numeric type for {key}")
            if (key.endswith("keep_alive") or key == "renderer.render.seed") and value >= -1:
                continue
            if key in {"defaults.llm.temperature", "net.retries", "storage.claim_wait_seconds",
                       "context.schema_padding_percent", "pc.todos.embedding_gpu_layers"} and value == 0:
                continue
            if value <= 0:
                raise ValueError(f"{key} must be positive")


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


def load_policy(directory, overrides=None):
    def read(name):
        path = directory / (name + ".yaml")
        doc = yaml.safe_load(path.read_bytes())
        if doc.get("id") != name or not isinstance(doc.get("settings"), dict):
            raise ValueError(f"Missing settings in {path}. Stage matching demand YAML before starting Hive.")
        return doc["settings"]

    groups = read("platform-contract")
    groups["fork"] = read("ticket-fork")
    for group, key in (("tickets", "note_responses"), ("console", "file_page_items"), ("recall", "candidates")):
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
    result = Settings(groups)
    recall = result.recall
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
                note_responses=settings.tickets.note_responses,
                note_chars=settings.tickets.note_chars, until_return=settings.fork.until_return,
                sample_decisions=settings.fork.sample_decisions, comparison_pairs=settings.fork.comparison_pairs,
                idle_minutes=settings.fork.idle_minutes)


_startup_directory = demand_directory()
_startup_settings = read_settings(_startup_directory)
policy = load_policy(_startup_directory, _startup_settings)


def startup_settings(directory):
    """Use the same boot revision in configuration and policy, including staged test roots."""
    return dict(_startup_settings) if directory == _startup_directory else read_settings(directory)


def tool_parameters(params):
    """Resolve only configuration references in shipped parameter help."""
    names = {"{recall.dialogue_page}": policy.recall.dialogue_page,
             "{recall.page_chars}": policy.recall.page_chars,
             "{command.timeout_seconds}": policy.command.timeout_seconds,
             "{command.name_chars}": policy.command.name_chars}

    def render(value):
        if isinstance(value, dict):
            return {key: render(v) for key, v in value.items()}
        if isinstance(value, list):
            return [render(v) for v in value]
        if isinstance(value, str):
            for key, scalar in names.items():
                value = value.replace(key, str(scalar))
        return value

    return render(params)
