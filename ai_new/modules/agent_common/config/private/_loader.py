"""Deep-merge default dictionaries with user overrides.

Configuration files belong to the config module under
modules/agent_common/config/data/. Each module owns its own data.

Use only ctx.root. Calling the storage interface would
create a dependency cycle because store needs ctx first.
"""
from __future__ import annotations

from hive_policy import policy

import copy
from functools import cache
from hashlib import sha256
import tempfile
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


def resolve(base, overlay, profile, *, node_overlay=False):
    """Bind the node role to a shared deployment profile before any module starts."""
    cfg = _deep_merge(_deep_merge(policy.defaults.values(), base), overlay)
    if profile:
        profile = _deep_merge(policy.pc.values(), profile)
    route = cfg.get("pc_route")
    if not profile and route is None:
        return cfg
    if route not in (None, "local", "relay"):
        raise ValueError("Set pc_route to local or relay, or omit it.")
    if not profile:
        raise ValueError("A PC route requires a readable config/pc-model.yaml.")
    ports = profile["ports"]
    local = [ports[k] for k in ("chat", "embedding", "relay")]
    if (len(set(local)) != len(local) or
            any(type(p) is not int or not 1 <= p <= 65535 for p in local + [ports["forwarded"]])):
        raise ValueError("Use distinct local service ports and valid TCP port numbers in pc-model.yaml.")
    llm = cfg.setdefault("llm", {})
    llm["ollama_ports"] = sorted({ports[k] for k in ("chat", "embedding", "forwarded")})
    todos = cfg.setdefault("todos", {})
    if route is None:
        todos.setdefault("embedding_url", f"http://127.0.0.1:{ports['embedding']}/api/embed")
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
    chat_port = ports["forwarded"] if remote else ports["chat"]
    embedding_port = ports["forwarded"] if remote else ports["embedding"]
    if route == "local" and cfg.get("pc_single_server") is True:
        chat_port = embedding_port
    pc["base_url"] = f"http://127.0.0.1:{chat_port}/v1"
    vectors = dict(profile["todos"], embedding_url=f"http://127.0.0.1:{embedding_port}/api/embed")
    shortlist = vectors.get("note_rerank")
    if shortlist is not None:
        if (not isinstance(shortlist, dict) or type(shortlist.get("enabled")) is not bool
                or type(shortlist.get("think")) is not bool or shortlist.get("profile") != "pc"
                or shortlist.get("candidates") != policy.pc.todos.note_rerank.candidates
                or type(shortlist.get("candidates")) is not int or "selected" in shortlist):
            raise ValueError("Set note_rerank.enabled, think and profile pc in pc-model.yaml. "
                             "Candidate and selection limits belong to platform-contract.yaml.")
        vectors["note_rerank"] = dict(shortlist, selected=policy.recall.checklists)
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


def setup(ctx):
    ctx.oss_encoding = _oss_encoding
    base = _read(ctx, "config.default.yaml")
    local = _node_overlay()
    overlay = _deep_merge(_read(ctx, "config.yaml"), local)
    ctx.cfg = resolve(base, overlay, _read(ctx, "pc-model.yaml"), node_overlay=bool(local))
    if "server" not in ctx.cfg:
        ctx.cfg["server"] = {}
    _apply_env(ctx.cfg)
    # 指名读取回的是真值（编排要拿它调能力），因此 HTTP 面必须收口：
    # 否则任意控制台会话都能读出 auth.password_hash / server.token。
    # 不传 key 的脱敏视图由 config.explain / 控制台参数页承担。
    ctx.api.register("config.get", _route_get, "读取脱敏配置", module="config", internal=True)
    # 写配置能改鉴权开关与口令摘要：只给需求树在进程内调用，不走 HTTP。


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
        host = "https://api.deepseek.com/anthropic"
        token = ""
        if cfg.get("use_deepseek_env") is True and (cfg.get("base_url") or "").rstrip("/") == host:
            token = os.environ.get("DEEPSEEK_API_KEY", "")
            if not token and os.environ.get("ANTHROPIC_BASE_URL", "").rstrip("/") == host:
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


def _read(ctx, name):
    path = _config_path(ctx, name)
    if not path.is_file():
        return {}
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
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
