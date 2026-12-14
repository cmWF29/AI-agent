# -*- coding: utf-8 -*-
"""Derive clickable DOM signatures from the view block of view demands and the full text of other sources.

Demand YAML answers supply semantics without changing rendering. Hashing those answers would
invalidate the DOM inventory after every answer change and force an unnecessary browser scan.
"""

import glob
import hashlib
import io
import json
import os

import yaml


def inventory_snapshot(root):
    """Use the same relative paths for generation and gating. Compute the total and file digests in one read."""
    data = os.path.join(root, "ai_new/modules/agent_common/demand_engine/data")
    web = os.path.join(root, "ai_new/modules/agent/web/data/console")
    files = [os.path.join(data, "console.yaml")]
    files.extend(glob.glob(os.path.join(data, "demands/view-*.yaml")))
    files.extend(os.path.join(web, name) for name in (
        "manage.html", "navigation.js", "assets/lit.js", "app.js", "spec.js",
        "render.js", "recorder.js", "actions.js", "boot.js", "graph.js", "ops-insight.js",
    ))
    sources = {}
    digest = hashlib.sha256()
    for path in sorted(files):
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        content = signed_bytes(path, root)
        digest.update(rel.encode("utf-8"))
        digest.update(content)
        sources[rel] = hashlib.sha256(content).hexdigest()[:16]
    return {"sha": digest.hexdigest()[:16], "files": len(sources)}, sources

def _demand_flat(rec):
    """Flatten what and how in demand YAML for every read entry point."""
    if not isinstance(rec, dict) or not ("what" in rec or "how" in rec):
        return rec
    cached = globals().get("_DEMAND_SCHEMA_MOD")
    if cached is None:
        import importlib.util as _ilu
        import os as _os
        _d = _os.path.dirname(_os.path.abspath(__file__))
        while _d and not _os.path.isdir(_os.path.join(_d, "ai_new")):
            _n = _os.path.dirname(_d)
            if _n == _d:
                break
            _d = _n
        _p = _os.path.join(_d, "ai_new", "modules", "agent_common",
                           "demand_engine", "private", "_schema.py")
        _spec = _ilu.spec_from_file_location("_demand_schema_flat", _p)
        cached = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(cached)
        globals()["_DEMAND_SCHEMA_MOD"] = cached
    return cached.flatten(rec)


def view_only(path):
    with io.open(path, encoding="utf-8") as f:
        d = _demand_flat(yaml.safe_load(f) or {})
    view = d.get("view")
    if view is None:
        return b""
    return json.dumps(view, sort_keys=True, ensure_ascii=False).encode("utf-8")


def signed_bytes(path, root):
    """Hash the view block for view-*.yaml and full text for other sources, normalizing line endings."""
    rel = os.path.relpath(path, root).replace(os.sep, "/")
    if rel.startswith("ai_new/modules/agent_common/demand_engine/data/demands/view-"):
        return view_only(path)
    with io.open(path, "rb") as f:
        return f.read().replace(b"\r\n", b"\n")
