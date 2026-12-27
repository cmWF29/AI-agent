"""Inspect publication access without syncing a release or starting any service."""
import importlib
import os
from pathlib import Path
import stat
import sys

import yaml

from ._graph import packages_in
from ._release import checked_path


def _identity():
    if os.name == "nt":
        return os.getlogin(), False
    import pwd
    uid = os.geteuid()
    try:
        name = pwd.getpwuid(uid).pw_name
    except KeyError:
        name = "unnamed"
    return f"{name} (uid={uid})", uid == 0


def _access(path, mode):
    if os.access in os.supports_effective_ids:
        return os.access(path, mode, effective_ids=True)
    return os.access(path, mode)


def _error(code, detail):
    print(f"[{code}] {detail}", file=sys.stderr)
    return 1


def _locations(store, paths):
    index = store.deployment_path("agent/artifacts", paths["index"])
    directories = {index.parent}
    for layer in ("public", "project", "ticket"):
        template = paths[layer]
        directory = store.deployment_path("agent/artifacts", template)
        # Stop before the first variable component. Do not invent or visit a ticket.
        relative = Path(template)
        while "{" in str(relative):
            relative, directory = relative.parent, directory.parent
        directories.add(directory)
    return index, sorted(directories)


def _directory(path):
    current = checked_path(path)
    while True:
        try:
            info = current.stat()
            break
        except FileNotFoundError:
            if current == current.parent:
                raise
            current = current.parent
    if not stat.S_ISDIR(info.st_mode) or not _access(current, os.W_OK | os.X_OK):
        return _error("directory_access", f"Check write and traversal access for {current} to publish under {path}.")
    if current != path:
        print(f"[first_use] Missing directory {path}. Checked creation access at {current}.")
    else:
        print(f"[directory] {path}")
    return 0


def _file(path, role):
    checked_path(path)
    try:
        info = path.stat()
    except FileNotFoundError:
        print(f"[first_use] Missing {role} {path}. Check its parent for creation access.")
        return 0
    if not stat.S_ISREG(info.st_mode) or not _access(path, os.R_OK | os.W_OK):
        return _error(f"{role}_access", f"Check ownership and read/write access for the regular {role} file {path}.")
    if role == "index":
        try:
            value = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (UnicodeError, yaml.YAMLError, RecursionError):
            value = None
        if not isinstance(value, dict) or not isinstance(value.get("entries"), list):
            return _error("index_invalid", f"Review the UTF-8 YAML index and its entries list at {path}.")
    print(f"[{role}] {path}")
    return 0


def run(ctx, common):
    try:
        name, privileged = _identity()
    except OSError:
        return _error("identity_unknown", "Run from the storage service account with its normal environment.")
    print(f"[identity] {name}")
    if os.environ.get("AI_NEW_STORE_URL"):
        return _error("remote_storage", "Run this check on the storage host as its service account.")
    if privileged:
        return _error("privileged_identity", "Root access can conceal permission failures. Rerun as the service account.")
    if os.name == "nt":
        print("[windows] File attributes and index reads are checked. Verify Windows ACLs independently.")
    try:
        packages = packages_in(common)
        config = importlib.import_module(packages["config"])
        store = importlib.import_module(packages["store"])
        paths = config.artifact_paths(ctx)
        index, directories = _locations(store, paths)
    except (OSError, ValueError, TypeError, AttributeError, KeyError, yaml.YAMLError, RecursionError):
        return _error("configuration_unavailable", "Check AI_NEW_DATA, the staged release, readable configuration, "
                      "AI_NEW_NODE_CONFIG and relative artifacts.paths values.")
    issues = []
    for role, path in [("index", index), ("lock", index.with_name(index.name + ".cas.lock")),
                       *(("directory", directory) for directory in directories)]:
        try:
            issues.append(_directory(path) if role == "directory" else _file(path, role))
        except (OSError, ValueError):
            issues.append(_error(f"{role}_access", f"Check permissions, parent traversal and links at {path}."))
    if any(issues):
        return _error("artifact_access_failed", "Review the reported paths with the storage administrator and rerun "
                      "as the service account. No changes were made.")
    print("[checked] Local access checks passed. No publication, replacement or lock acquisition was attempted.")
    return 0
