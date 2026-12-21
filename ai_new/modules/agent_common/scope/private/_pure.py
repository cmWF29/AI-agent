"""Reduce project and ticket paths to bare identifiers without disk access.

Models and the UI can pass a complete projects/<pid>/tickets/<tid> path
as an identifier. Different stripping rules across modules would normalize
the same input inconsistently and produce unexpected paths such as
projects/projects-*. Define scope semantics here once for all callers.
"""
from __future__ import annotations


def _text(raw):
    return str(raw or "").strip().replace("\\", "/").strip("/")


def clean(p):
    """Strip only project and ticket prefixes. Leave case normalization to store.id."""
    kind = str((p or {}).get("kind") or "project")
    text = _text((p or {}).get("raw"))
    if kind == "project":
        if text.startswith("projects/"):
            text = text[len("projects/"):]
        text = text.split("/tickets/", 1)[0]
    elif kind == "ticket":
        if text.startswith("tickets/"):
            text = text[len("tickets/"):]
        if "/tickets/" in text:
            text = text.rsplit("/tickets/", 1)[1]
    else:
        return {"ok": False, "code": "bad_scope_kind", "kind": kind}
    return {"ok": True, "kind": kind, "value": text}
