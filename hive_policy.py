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
