"""Deep-merge default dictionaries with user overrides.

Configuration files belong to the config module under
modules/agent_common/config/data/. Each module owns its own data.

Use only ctx.root. Calling the storage interface would
create a dependency cycle because store needs ctx first.
"""
from __future__ import annotations

import copy
import yaml
import os
from pathlib import Path

# 环境覆写表：env 名 -> (配置段, 键, 类型)。部署/演示用环境变量覆盖实例配置，
# 不必改入库模板。llm.base_url 允许被本地桩地址覆写（演示桩模式）。
ENV_OVERRIDES = {
    "AI_NEW_PORT": ("server", "port", "int"),
    "AI_NEW_LLM_BASE_URL": ("llm", "base_url", "str"),
}


def _data_dir():
    """config 自己的数据目录（装配期还没有 ctx.storage，所以纯路径推导）。"""
    import os
    module = Path(__file__).resolve().parents[1]
    external = os.environ.get("AI_NEW_DATA")
    if external:
        return Path(external) / module.parent.name / module.name
    return module / "data"


def setup(ctx):
    base = _read(ctx, "config.default.yaml")
    overlay = _read(ctx, "config.yaml")
    ctx.cfg = _deep_merge(base, overlay)
    if "server" not in ctx.cfg:
        ctx.cfg["server"] = {}
    _apply_env(ctx.cfg)
    # 指名读取回的是真值（编排要拿它调能力），因此 HTTP 面必须收口：
    # 否则任意控制台会话都能读出 auth.password_hash / server.token。
    # 不传 key 的脱敏视图由 config.explain / 控制台参数页承担。
    ctx.api.register("config.get", _route_get, "读取脱敏配置", module="config", internal=True)
    # 写配置能改鉴权开关与口令摘要：只给需求树在进程内调用，不走 HTTP。
    ctx.api.register("config.set_value", _route_set_value, "按点号路径写配置并落盘",
                     module="config", internal=True)
    ctx.api.register("config.explain", _route_explain, "运行时参数解释：按登记表逐条取值并给出人话说明", module="config")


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


def set_value(ctx, key, value):
    _nested_set(ctx.cfg, key, value)
    _write(ctx, "config.yaml", ctx.cfg)
    return get(ctx, key)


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


def _route_explain(ctx, payload):
    """把"藏起来的运行时参数"摊开：说明与分组来自 params.yaml，值现读当前配置。

    用途是让人一眼看出重试几次、并发多少、超时多少，而不是去翻配置文件猜。
    """
    spec = _read(ctx, "params.yaml").get("params") or []
    rows = [{"group": p.get("group") or "", "key": p.get("key") or "",
             "label": p.get("label") or p.get("key") or "",
             "note": p.get("note") or "", "value": _nested_get(ctx.cfg, p.get("key") or "")}
            for p in spec if isinstance(p, dict)]
    groups = []
    for r in rows:
        if r["group"] not in groups:
            groups.append(r["group"])
    return {"rows": rows, "count": len(rows), "groups": groups}


def _route_set_value(ctx, payload):
    key = str((payload or {}).get("key") or "")
    if not key:
        return {"ok": False, "code": "missing_key", "status": 400,
                "error": "配置路径不能为空"}
    value = set_value(ctx, key, (payload or {}).get("value"))
    return {"key": key, "written": True, "value": value}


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


def _write(ctx, name, obj):
    path = _config_path(ctx, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(obj, allow_unicode=True, sort_keys=False, default_flow_style=False), encoding="utf-8")
    return path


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


def _nested_set(cfg, key, value):
    parts = key.split(".")
    node = cfg
    for part in parts[:-1]:
        node = node.setdefault(part, {})
    node[parts[-1]] = value
