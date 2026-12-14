"""Read the demand DSL and compute demand-to-case mappings.

Extract call and send routes consistently with demand_engine.private._lang.
Generate mappings on demand without caches or manual tables.
"""
from __future__ import annotations

from pathlib import Path

import yaml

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

DEMANDS_REL = Path("ai_new/modules/agent_common/demand_engine/data/demands")
CHECKS_REL = Path("ai_new/modules/agent_test/data/checks.yaml")


def routes_of(node) -> list[str]:
    found: list[str] = []
    if isinstance(node, dict):
        if isinstance(node.get("call"), str):
            found.append(node["call"])
        if isinstance(node.get("send"), str):
            found.append(node["send"])
        for value in node.values():
            found.extend(routes_of(value))
    elif isinstance(node, list):
        for value in node:
            found.extend(routes_of(value))
    return found


def _load_yaml(path: Path) -> dict:
    if not path.is_file():
        return {}
    return _demand_flat(yaml.safe_load(path.read_text(encoding="utf-8")) or {})


def load_demands(root: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    demands_dir = root / DEMANDS_REL
    if not demands_dir.is_dir():
        return out
    for p in sorted(demands_dir.glob("*.yaml")):
        rec = _load_yaml(p)
        if rec.get("id"):
            out[str(rec["id"])] = rec
    return out


def demand_routes(demands: dict[str, dict]) -> set[str]:
    routes: set[str] = set()
    for rec in demands.values():
        routes.update(routes_of(rec.get("do")))
        exp = rec.get("expect") or {}
        for c in exp.get("calls") or []:
            routes.add(str(c))
    return routes


def load_checks(root: Path) -> list[dict]:
    doc = _load_yaml(root / CHECKS_REL)
    return [c for c in (doc.get("checks") or []) if c.get("enabled", True)]


def demand_test_map(demands: dict[str, dict], checks: list[dict]) -> dict[str, list[str]]:
    """List the check IDs bound to a demand."""
    claimed: dict[str, list[str]] = {}
    for c in checks:
        for d in c.get("demands") or []:
            claimed.setdefault(str(d), []).append(str(c.get("id")))
    return {d: claimed.get(d, []) for d in demands}
