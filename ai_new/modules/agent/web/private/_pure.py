"""Validate console paths, infer MIME types and shape manifests. Store handles disk reads."""
from __future__ import annotations

_TYPES = {"html": "text/html; charset=utf-8", "css": "text/css; charset=utf-8",
          "js": "application/javascript; charset=utf-8", "json": "application/json", "yaml": "application/yaml; charset=utf-8",
          "svg": "image/svg+xml", "png": "image/png", "jpg": "image/jpeg",
          "ico": "image/x-icon", "woff2": "font/woff2"}
# Only shell assets with no data allow anonymous access. Treat JSON, YAML and Markdown like pages.
_PUBLIC_EXT = {"css", "js", "svg", "png", "jpg", "jpeg", "ico", "woff", "woff2", "ttf"}


def rel(p):
    path = (p.get("path") or "manage.html").strip("/")
    return {"path": path}


def mime(p):
    name = (p.get("path") or "").rsplit(".", 1)
    ext = name[1].lower() if len(name) == 2 else ""
    return {"type": _TYPES.get(ext, "application/octet-stream")}


def gate(p):
    """Require login for pages and data files. Allow the login page and data-free shell assets.

    JavaScript, CSS, icons and fonts carry no business data. JSON, YAML and Markdown may contain content or configuration.
    Granting anonymous access to all non-HTML files would expose newly added data files.
    """
    path = (p.get("path") or "manage.html").strip("/")
    name = path.rsplit("/", 1)[-1]
    ext = name.rsplit(".", 1)[1].lower() if "." in name else ""
    if name == "login.html":
        return {"public": True, "to": "login.html"}
    if ext in _PUBLIC_EXT:
        return {"public": True, "to": ""}
    return {"public": False, "to": "login.html"}


def info(p):
    return {"name": "ai_new", "console": p.get("console") or {},
            "routes": p.get("routes") or [], "demands": p.get("demands") or []}


def console_path(p):
    """Fill parameters in the relative console asset path template supplied by the demand configuration."""
    paths = p.get("paths") or {}
    t = paths.get("console") or ""
    rel = (p.get("path") or "").strip("/")
    return {"path": t.format(rel=rel) if t else rel}
