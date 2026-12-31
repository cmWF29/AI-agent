"""Deep-merge default dictionaries with user overrides.

Configuration files belong to the config module under
modules/agent_common/config/data/. Each module owns its own data.

Use only ctx.root. Calling the storage interface would
create a dependency cycle because store needs ctx first.
"""
from __future__ import annotations

from hive_policy import (DEFAULT_PASSWORD, DEEPSEEK_BETA, DEEPSEEK_ENDPOINTS, DEEPSEEK_MESSAGES,
                         model_window, native_model, pc_ports, policy)

import copy
from functools import cache
from hashlib import sha256
import tempfile
import stat
import yaml
import os
from pathlib import Path

# 环境覆写表：env 名 -> (配置段, 键, 类型)。部署/演示用环境变量覆盖实例配置，
# 不必改入库模板。llm.base_url 允许被本地桩地址覆写（演示桩模式）。
ENV_OVERRIDES = {
    "AI_NEW_PORT": ("server", "port", "int"),
    "AI_NEW_LLM_BASE_URL": ("llm", "base_url", "str"),
    "AI_NEW_NODE_ID": ("nodes", "id", "str"),
    "AI_NEW_NODE_NAME": ("nodes", "name", "str"),
    "AI_NEW_NODE_ENDPOINT": ("nodes", "endpoint", "str"),
}


def _data_dir():
    """config 自己的数据目录（装配期还没有 ctx.storage，所以纯路径推导）。"""
    import os
    module = Path(__file__).resolve().parents[1]
    external = os.environ.get("AI_NEW_DATA")
    if external:
        return Path(external) / module.parent.name / module.name
    return module / "data"


@cache
def _oss_encoding():
    """Use the preinstalled tiktoken vocabulary. Never bootstrap downloads during inference."""
    cache = os.environ.get("TIKTOKEN_CACHE_DIR", os.environ.get("DATA_GYM_CACHE_DIR",
                           str(Path(tempfile.gettempdir()) / "data-gym-cache")))
    if not cache:
        return None
    ranks = Path(cache) / "fb374d419588a4632f3f557e76b4b70aebbca790"
    try:
        if sha256(ranks.read_bytes()).hexdigest() != "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d":
            return None
        import tiktoken
        return tiktoken.get_encoding("o200k_base")
    except (OSError, ImportError, ValueError):
        return None


def resolve(base, overlay, profile, *, node_overlay=False, settings=policy):
    """Resolve a configuration without console model overrides."""
    cfg = deployment(base, overlay, profile, node_overlay=node_overlay, settings=settings)
    llm = cfg["llm"]
    for name, row in [("default", llm), *llm.get("profiles", {}).items()]:
        managed = name == "pc" or name == "default" and cfg.get("pc_route") == "local"
        if window := model_window(row, settings, managed=managed and bool(native_model(cfg))):
            row["context_length"] = window["context_length"]
    return cfg


def deployment(base, overlay, profile, *, node_overlay=False, settings=policy):
    """Bind the node role to a shared deployment profile before any module starts."""
    cfg = _deep_merge(_deep_merge(settings.defaults.values(), base), overlay)
    llm = cfg["llm"]
    for row in (llm, *llm.get("profiles", {}).values()):
        if (row.get("base_url") or "").rstrip("/") == DEEPSEEK_MESSAGES:
            protocol = row.get("deepseek_protocol", llm["deepseek_protocol"])
            if protocol == "strict":
                row["base_url"] = DEEPSEEK_BETA
            elif protocol != "messages":
                raise ValueError("Choose strict or messages for the DeepSeek protocol.")
    if profile:
        profile = _deep_merge(settings.pc.values(), profile)
    route = cfg.get("pc_route")
    if not profile and route is None:
        return cfg
    if route not in (None, "local", "relay"):
        raise ValueError("Set pc_route to local or relay, or omit it.")
    if not profile:
        raise ValueError("A PC route requires a readable config/pc-model.yaml.")
    ports = pc_ports(profile["ports"])
    if cfg.get("pc_single_server", True) is not True:
        raise ValueError("Split Ollama services are unsupported. Remove pc_single_server from config.yaml.")
    llm = cfg.setdefault("llm", {})
    llm["ollama_ports"] = sorted({ports["ollama"], ports["forwarded"]})
    llm["native_port"] = ports["native"]
    llm["decoder_port"] = ports["decoder"]
    llm["native_model"] = profile["resident"]["native_model"]
    todos = cfg.setdefault("todos", {})
    if route is None:
        todos.setdefault("embedding_url", f"http://127.0.0.1:{ports['ollama']}/api/embed")
        return cfg
    pc = dict(profile["llm"]["profiles"]["pc"])
    markers = pc.get("tool_delimiters")
    if markers is not None and (not isinstance(markers, dict)
            or not all(isinstance(markers.get(k), str) and markers[k].strip() for k in ("start", "end", "error"))
            or markers["start"] == markers["end"]):
        raise ValueError("Set distinct start and end tokens and an error in pc-model.yaml tool_delimiters.")
    if "pc_timeout" in cfg:
        pc["timeout"] = cfg["pc_timeout"]
    thinking = pc.pop("think")
    remote = route == "relay"
    port = ports["forwarded"] if remote else ports["ollama"]
    pc["base_url"] = f"http://127.0.0.1:{port}/v1"
    managed = profile.get("todos")
    allowed = {"embedding_model", "embedding_keep_alive", "embedding_gpu_layers", "embedding_context_length",
               "embedding_timeout", "recall_selector"}
    selector = managed.get("recall_selector") if isinstance(managed, dict) else None
    if (not isinstance(selector, dict) or set(managed) - allowed or set(selector) != {"enabled", "think", "profile"}
            or type(selector["enabled"]) is not bool or type(selector["think"]) is not bool
            or selector["profile"] != "pc"):
        raise ValueError("Set todos.recall_selector.enabled, think and profile pc in pc-model.yaml. "
                         "Remove unknown todos settings. Set the shared candidate count in platform-contract.yaml.")
    vectors = dict(managed, embedding_url=f"http://127.0.0.1:{port}/api/embed",
                   recall_selector=dict(selector, backend=settings.reranker.backend))
    if not remote:
        vectors["reranker_url"] = f"http://127.0.0.1:{ports['reranker']}{settings.reranker_model.path}"
    profiles = llm.setdefault("profiles", {})
    efforts = llm.setdefault("ollama_reasoning_effort", {})
    if (not node_overlay and ("pc" in profiles or pc["model"] in efforts or
            set(vectors).intersection(overlay.get("todos", {})) or
            (not remote and (set(pc).intersection(overlay.get("llm", {})) or llm.get("api_key"))))):
        raise ValueError("Keep managed PC settings in pc-model.yaml. Remove duplicate values from config.yaml.")
    profiles["pc"] = pc
    efforts[pc["model"]] = thinking
    if remote:
        cfg.setdefault("net", {})["relay_port"] = ports["forwarded"]
    else:
        llm.update(pc)
    todos.update(vectors)
    return cfg


def _node_overlay():
    """Read an optional host-local YAML overlay; it never lives in the shared root."""
    import os
    raw = os.environ.get("AI_NEW_NODE_CONFIG")
    if not raw:
        return {}
    path = Path(raw)
    if not path.is_file():
        raise ValueError("AI_NEW_NODE_CONFIG points to a missing file: %s" % path)
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError("AI_NEW_NODE_CONFIG must contain a YAML mapping.")
    return value


def web_relay_port(cfg):
    """Require the local console deployment before binding or forwarding its port."""
    server = cfg["server"]
    auth = server.get("auth") or {}
    port = server.get("port")
    if (not os.getenv("AI_NEW_DATA") or os.getenv("AI_NEW_STORE_URL") or server.get("token")
            or server.get("host") != "127.0.0.1" or (server.get("tls") or {}).get("enabled")
            or type(port) is not int or not 1 <= port <= 65535):
        raise ValueError("Web relay requires local storage, loopback HTTP and no server token.")
    digest = auth.get("password_hash")
    prefix = str(auth.get("salt") or "") + ":"
    empty = sha256(prefix.encode()).hexdigest()
    if (auth.get("enabled") is not True or not str(auth.get("username") or "").strip()
            or not isinstance(digest, str) or len(digest) != len(empty) or digest == empty
            or any(char not in "0123456789abcdef" for char in digest)):
        raise ValueError("Web relay requires console login and a configured password.")
    if digest == sha256((prefix + DEFAULT_PASSWORD).encode()).hexdigest():
        raise ValueError("Change the default console password before forwarding.")
    return port


def setup(ctx):
    from . import _settings
    ctx.oss_encoding = _oss_encoding
    guarded = bool(os.getenv("AI_NEW_WEB_RELAY"))
    active = _settings.startup(ctx, strict=guarded)
    if guarded:
        web_relay_port(active.cfg)
    ctx.cfg = active.cfg
    ctx.api.register("config.settings", active.handle, module="config", internal=True)
    ctx.api.register("config.get", _route_get, "读取脱敏配置", module="config", internal=True)


def _apply_env(cfg):
    for name, (section, key, kind) in ENV_OVERRIDES.items():
        value = os.environ.get(name)
        if not value:
            continue
        if kind == "int":
            value = int(value)
        cfg.setdefault(section, {})[key] = value


def get(ctx, key, default=None):
    value = _nested_get(ctx.cfg, key)
    return default if value is None else value


def redacted(ctx):
    def _walk(node):
        if isinstance(node, dict):
            out = {}
            for k, v in node.items():
                if any(s in k.lower() for s in ("token", "password", "secret", "api_key", "salt")):
                    out[k] = "<redacted>"
                else:
                    out[k] = _walk(v)
            return out
        return copy.deepcopy(node)

    return _walk(ctx.cfg)


def _route_get(ctx, payload):
    key = (payload or {}).get("key") or ""
    if key == "llm.deepseek_api_key":
        cfg = ctx.cfg.get("llm") or {}
        profile = payload.get("profile", "default")
        if profile != "default":
            cfg = cfg.get("profiles", {}).get(profile) or {}
        token = ""
        if cfg.get("use_deepseek_env") is True and (cfg.get("base_url") or "").rstrip("/") in DEEPSEEK_ENDPOINTS:
            token = os.environ.get("DEEPSEEK_API_KEY", "")
            if not token and os.environ.get("ANTHROPIC_BASE_URL", "").rstrip("/") == DEEPSEEK_MESSAGES:
                token = os.environ.get("ANTHROPIC_AUTH_TOKEN", "")
        return {"key": key, "value": token}
    if key == "nodes.node_token" and os.environ.get("AI_NEW_NODE_TOKEN"):
        return {"key": key, "value": os.environ["AI_NEW_NODE_TOKEN"]}
    if key:
        # 指名读取给的是真值：编排（需求）要拿它去调能力，脱敏版干不了活
        value = _nested_get(ctx.cfg, key) if "." in key else ctx.cfg.get(key)
        return {"key": key, "value": value}
    return redacted(ctx)


# ---------------------------------------------------------------- 文件读写

def _config_path(ctx, name):
    return _data_dir() / name


def _read(ctx, name, *, strict=False):
    path = _config_path(ctx, name)
    if strict:
        # A preflight must never inspect default paths after a failed override read.
        try:
            if not stat.S_ISREG(path.stat().st_mode):
                raise ValueError(name)
        except FileNotFoundError:
            if name == "config.default.yaml" or path.is_symlink():
                raise
            return {}
    elif not path.is_file():
        return {}
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
        if strict and value is not None and not isinstance(value, dict):
            raise ValueError(name)
        return value
    except (OSError, yaml.YAMLError):
        if strict:
            raise
        return {}


def _deep_merge(base, overlay):
    out = copy.deepcopy(base)
    for key, value in (overlay or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def _nested_get(cfg, key):
    node = cfg
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node
