"""Compute node profiles and tool readiness without disk access, clock reads or service calls.

The host probe supplies current OS details, CLI availability, importable packages,
selected environment variables and interpreter path. This layer assembles
and evaluates those facts. Profiles exclude unrelated business conventions.
"""
from __future__ import annotations


def build_profile(probes, node=""):
    """Assemble probe results into a node profile.

    probes: {os, shell, executable, cli:{name:found}, pkgs:{name:importable},
             env:{name:value}}。
    """
    return {
        "node": str(node or ""),
        "os": str(probes.get("os") or ""),
        "shell": str(probes.get("shell") or ""),
        "executable": str(probes.get("executable") or ""),
        "cli": dict(probes.get("cli") or {}),
        "pkgs": dict(probes.get("pkgs") or {}),
        "env": dict(probes.get("env") or {}),
    }


def readiness(tool, profile):
    """Compare declared tool dependencies against the node profile.

    If any dependency is absent, return missing_deps with a list of missing items
    and mark the tool unavailable to prevent execution.
    """
    deps = (tool or {}).get("deps") or {}
    missing = {"cli": [], "pip": [], "env": []}
    cli = (profile or {}).get("cli") or {}
    pkgs = (profile or {}).get("pkgs") or {}
    env = (profile or {}).get("env") or {}
    for cmd in deps.get("cli") or []:
        if not cli.get(cmd):
            missing["cli"].append(cmd)
    for pkg in deps.get("pip") or []:
        if not pkgs.get(pkg):
            missing["pip"].append(pkg)
    for var in deps.get("env") or []:
        if env.get(var) in (None, ""):
            missing["env"].append(var)
    ready = not (missing["cli"] or missing["pip"] or missing["env"])
    return {"ready": ready,
            "status": "ready" if ready else "missing_deps",
            "missing": missing}


