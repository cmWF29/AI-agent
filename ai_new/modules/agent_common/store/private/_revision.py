"""Compute document revision metadata without disk access, clock reads or service calls.

Return a version token on reads and validate it on writes. Report both versions and authors on conflict
to prevent silent overwrites. Retain the most recent keep entries for bounded revision history.
"""
from __future__ import annotations


def token_int(token):
    """Convert tokens to integers, treating empty and nonnumeric values as zero."""
    try:
        return int(token)
    except (TypeError, ValueError):
        return 0


def init_meta(author, now, content):
    """Initialize document metadata at version 1 with the initial version as the first history entry."""
    chars = len(content or "")
    entry = {"version": 1, "author": author or "", "updated": now or "",
             "chars": chars, "forced": False}
    return {"version": 1, "author": author or "", "updated": now or "",
            "chars": chars, "history": [entry]}


def check(meta, token):
    """Require the client token to match the current version before writing.

    Return {ok, current_version, current_author, token}. On mismatch, let the caller
    report a 409 conflict without overwriting the document.
    """
    current = (meta or {}).get("version") or 0
    client = token_int(token)
    ok = client == current
    return {"ok": ok, "current_version": current,
            "current_author": (meta or {}).get("author", ""), "token": token}


def bump(meta, author, now, content, keep=20, forced=False):
    """Increment the version and retain the latest keep history entries. forced records explicit overwrites."""
    m = dict(meta or {})
    m["version"] = (m.get("version") or 0) + 1
    m["author"] = author or ""
    m["updated"] = now or ""
    m["chars"] = len(content or "")
    hist = list(m.get("history") or [])
    hist.append({"version": m["version"], "author": m["author"],
                 "updated": m["updated"], "chars": m["chars"], "forced": bool(forced)})
    m["history"] = hist[-keep:]
    return m
