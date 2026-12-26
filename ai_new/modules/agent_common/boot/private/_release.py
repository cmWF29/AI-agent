"""Copy release-owned data from the checkout into an existing Hive data root.

File payloads under module data directories are part of the code release. A
fresh deployment provisions them once; an upgrade must apply the new release
without overwriting runtime state or user-edited shared knowledge.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections import defaultdict
from pathlib import Path

import yaml

STATE = ".hive-release.json"
CHECKOUT = Path(__file__).resolve().parents[5]

# Whole-file runtime state. A local edit is preserved; an unmodified copy
# follows the release version recorded in STATE.
MUTABLE = {
    "agent/todos/prompts.yaml",
    "agent/todos/tool-labels.yaml",
    "agent_common/config/pc-model.yaml",
    "agent_common/tools/mcp-catalog.yaml",
    "agent_common/tools/project-commands.yaml",
}
# Shared knowledge adds runtime entries and accepts new release entries.
MERGED = {"agent/todos/label-tree.yaml"}
# Existing vector stores contain runtime embeddings; seed files are for a new
# machine or for restoring a missing index.
VECTOR_PREFIX = "agent/logs/vectors/"


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value) -> bytes:
    return yaml.safe_dump(value, sort_keys=True, allow_unicode=False,
                          default_flow_style=True).encode("utf-8")


def release_files(checkout: Path = CHECKOUT):
    """Yield (source path, path relative to the data root) in stable order."""
    modules = Path(checkout) / "ai_new/modules"
    for group in ("agent", "agent_common"):
        base = modules / group
        if not base.is_dir():
            continue
        for module in sorted(base.iterdir()):
            data = module / "data"
            if not data.is_dir():
                continue
            for path in sorted(data.rglob("*")):
                if not path.is_file() or path.name == "config.yaml" or path.name.startswith("."):
                    continue
                relative = Path(group) / module.name / path.relative_to(data)
                yield path, relative.as_posix()


def _atomic_write(path: Path, payload: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, staging = tempfile.mkstemp(prefix="." + path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
        os.replace(staging, path)
    except BaseException:
        try:
            os.unlink(staging)
        except OSError:
            pass
        raise


def _load_state(root: Path):
    path = root / STATE
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"files": {}, "entries": {}}
    if not isinstance(doc, dict):
        return {"files": {}, "entries": {}}
    return {"files": dict(doc.get("files") or {}),
            "entries": dict(doc.get("entries") or {})}


def _merge_label_tree(root: Path, relative: str, source: bytes, state) -> bool:
    path = root / relative
    repo = yaml.safe_load(source)["checklists"]
    if not path.is_file():
        _atomic_write(path, source)
        state["entries"][relative] = {
            key: _digest(_canonical(value)) for key, value in repo.items()}
        state["files"][relative] = _digest(source)
        return True
    local_doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    local = local_doc.get("checklists") or {}
    base = state["entries"].get(relative) or {}
    merged = dict(local)
    changed = False
    for key, value in repo.items():
        repo_digest = _digest(_canonical(value))
        if key not in merged:
            merged[key] = value
            changed = True
            continue
        local_digest = _digest(_canonical(merged[key]))
        if local_digest == repo_digest or not base.get(key):
            continue
        if local_digest == base.get(key) and repo_digest != base.get(key):
            merged[key] = value
            changed = True
    if changed:
        payload = yaml.safe_dump({"checklists": merged}, sort_keys=False,
                                 allow_unicode=False).encode("utf-8")
        _atomic_write(path, payload)
    state["entries"][relative] = {
        key: _digest(_canonical(value)) for key, value in repo.items()}
    state["files"][relative] = _digest(source)
    return changed


def sync_root(root: Path, checkout: Path = CHECKOUT):
    """Bring release-owned files in root up to the checkout release.

    Returns counts for written, merged and preserved files. Runtime data
    outside module data paths is never touched.
    """
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    state = _load_state(root)
    counts = defaultdict(int)
    for source_path, relative in release_files(checkout):
        source = source_path.read_bytes()
        source_digest = _digest(source)
        target = root / relative
        if relative.startswith(VECTOR_PREFIX):
            if target.exists():
                counts["preserved"] += 1
                continue
            _atomic_write(target, source)
            state["files"][relative] = source_digest
            counts["written"] += 1
            continue
        if relative in MERGED:
            if _merge_label_tree(root, relative, source, state):
                counts["merged"] += 1
            else:
                counts["preserved"] += 1
            continue
        local = target.read_bytes() if target.is_file() else None
        if relative in MUTABLE and local is not None and _digest(local) != source_digest:
            base = state["files"].get(relative)
            if base is None or _digest(local) != base:
                state["files"][relative] = source_digest
                counts["preserved"] += 1
                continue
        if local != source:
            _atomic_write(target, source)
            counts["written"] += 1
        state["files"][relative] = source_digest
    _atomic_write(root / STATE, json.dumps(state, sort_keys=True).encode("utf-8"))
    return dict(counts)