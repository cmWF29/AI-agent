"""Locate static assets for the web console.

The panel reads content only via store.read_text. Web validates paths and infers
MIME types without inspecting page contents or accessing the filesystem directly.
"""
from __future__ import annotations

from hive_policy import console_settings, policy

from . import _pure


class WebPanel:
    def __init__(self, ctx):
        self.ctx = ctx

    def asset(self, ctx, path):
        rel = _pure.rel({"path": path})["path"]
        parts = [seg for seg in rel.split("/") if seg not in ("", ".")]
        if any(seg == ".." for seg in parts):
            raise ctx.ApiError("路径越界: %s" % rel, code="path_escape", status=403)
        t = _cfg_paths(ctx).get("console") or ""
        target = t.format(rel="/".join(parts)) if t else "/".join(parts)
        # Reject symlinks whose real paths escape this module's data directory.
        # Check the actual read path because console templates may place resources in subdirectories.
        root_real = ctx.storage.own(__file__).root.resolve(strict=False)
        real = (root_real / target).resolve(strict=False)
        try:
            real.relative_to(root_real)
        except ValueError:
            raise ctx.ApiError("路径越界(链接): %s" % rel, code="path_escape", status=403)
        for b in (ctx.api.call("config.get", {"key": "web.bundle"},
                               caller=None).get("value") or []):
            if rel == str(b.get("out") or ""):
                chunks = []
                for part in (b.get("parts") or []):
                    got = ctx.api.call("store.read_text",
                                       {"module": "agent/web", "path": _join(ctx, part), "fallback": ""})
                    chunks.append(got.get("value") or "")
                return {"content": "\n;\n".join(chunks),
                        "content_type": "application/javascript; charset=utf-8",
                        "no_cache": True}
        out = ctx.api.call("store.read_text",
                           {"module": "agent/web", "path": target, "fallback": ""})
        if not out.get("exists"):
            raise ctx.ApiError("资源不存在: %s" % rel, code="no_asset", status=404)
        ctype = _pure.mime({"path": rel})["type"]
        content = out.get("value") or ""
        if rel in ("practice.css", "settings.css", "library.css"):
            values = policy.console.values()
            values.update(desktop_min_px=policy.console.mobile_px + 1, wide_min_px=policy.console.medium_px + 1)
            for key, value in values.items():
                content = content.replace("{{" + key + "}}", str(value))
            return dict(content=content, content_type=ctype, no_cache=True)
        if rel in ("manage.html", "login.html"):
            public = ctx.codec.json_encode(console_settings(policy))["text"]
            content = content.replace("{{composer_rows}}", str(policy.console.composer_rows))
            content = content.replace("{{console_settings}}", public.replace("'", "&#39;"))
            return dict(content=content, content_type=ctype, no_cache=True)
        return {"content": content, "content_type": ctype, "no_cache": rel.endswith(".js") and "/" not in rel}


def _join(ctx, part):
    t = _cfg_paths(ctx).get("console") or ""
    return t.format(rel=str(part))


def _cfg_paths(ctx):
    row = ctx.api.call("config.get", {"key": "web.paths"}, caller=None)
    return row.get("value") or {}


def _as_handler(fn):
    def handler(ctx, payload):
        payload = dict(payload or {})
        if "paths" not in payload:
            payload["paths"] = _cfg_paths(ctx)
        return fn(payload)
    return handler


def setup(ctx):
    ctx.web = WebPanel(ctx)
    ctx.api.register("web.gate", _as_handler(_pure.gate), module="web")
    return True
