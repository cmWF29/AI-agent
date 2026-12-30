"""Copy release-owned data from the checkout into an existing Hive data root.

The bootstrap profile lists the assets shared by first installation and upgrades.
Runtime files can coexist with these assets in a working checkout.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import os
import re
import stat
import tempfile
from collections import defaultdict
from itertools import product
from pathlib import Path
from types import SimpleNamespace

import yaml

from ._graph import packages_in

CHECKOUT = Path(__file__).resolve().parents[5]
PROFILE = Path(__file__).resolve().parents[1] / "data/profiles.yaml"


def _check_path(path, checked):
    """Reject redirected files and ancestors, including Windows junctions."""
    if path in checked:
        return
    if path.parent != path:
        _check_path(path.parent, checked)
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if (stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or stat.S_ISREG(info.st_mode) and info.st_nlink > 1):
        raise ValueError(f"Release path contains a link: {path}")
    if not stat.S_ISDIR(info.st_mode) and not stat.S_ISREG(info.st_mode):
        raise ValueError(f"Unsupported release file: {path}")
    checked.add(path)


def checked_path(path, checked=None):
    """Check the caller's original path before resolving a link could hide it."""
    path = Path(path).absolute()
    _check_path(path, checked if checked is not None else set())
    return path


def source_path(checkout, relative):
    if not re.fullmatch(r"agent(?:_common)?/[a-z_]+/(?:[\w-]+/)*[\w-]+(?:\.[\w-]+)+", relative):
        raise ValueError(f"Invalid release path: {relative}")
    group, module, *tail = Path(relative).parts
    return Path(checkout).absolute().joinpath("ai_new", "modules", group, module, "data", *tail)


checked_path(PROFILE)
_release = yaml.safe_load(PROFILE.read_bytes())["release"]
CATALOG = _release["catalog"]
MUTABLE = frozenset(_release["mutable"])
SEEDS = _release["seeds"]
RELEASE_FILES = sorted([CATALOG, *_release["mutable"], *SEEDS, *_release["files"]])
if len({name.casefold() for name in RELEASE_FILES}) != len(RELEASE_FILES):
    raise ValueError(f"Duplicate release path in {PROFILE}")
STATE = ".hive-release.json"
PENDING_STATE = STATE + ".pending"
PENDING_FILES = STATE + ".files"
PENDING_CATALOG = Path(CATALOG).with_name(".hive-release.pending")


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value) -> bytes:
    return yaml.safe_dump(value, sort_keys=True, allow_unicode=False,
                          default_flow_style=True).encode("utf-8")


def release_files(checkout: Path = CHECKOUT):
    """Resolve only the named release assets. No Git or directory walk is needed."""
    checked = set()
    for relative in RELEASE_FILES:
        path = source_path(checkout, relative)
        _check_path(path, checked)
        if not path.is_file():
            continue
        yield path, relative


def release_bytes(path, relative):
    """Install the exact bytes that passed the release seed check."""
    data = path.read_bytes()
    if relative in SEEDS:
        normalized = data.replace(b"\r\n", b"\n") if path.suffix == ".yaml" else data
        if _digest(normalized) != SEEDS[relative]:
            raise ValueError(f"Unverified release seed {relative}. Check {PROFILE}.")
    return data


def _atomic_write(path: Path, payload: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, staging = tempfile.mkstemp(prefix="." + path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(staging, path)
    except BaseException:
        try:
            os.unlink(staging)
        except OSError:
            pass
        raise


def update_seed(checkout, relative, payload):
    """Publish the selected offline Library build and its release checksum."""
    if relative not in SEEDS or not relative.endswith(".sqlite3"):
        raise ValueError("Embedding identity differs from the release seed.")
    target = source_path(checkout, relative)
    profile = source_path(checkout, "agent_common/boot/profiles.yaml")
    for path in (target, profile):
        checked_path(path)
        if not path.is_file():
            raise FileNotFoundError(path)
    text = profile.read_text(encoding="utf-8")
    previous = f"{relative}: {SEEDS[relative]}"
    if text.count(previous) != 1:
        raise ValueError(f"Check the release seed entry for {relative} in {profile}.")
    updated = text.replace(previous, f"{relative}: {_digest(payload)}")
    _atomic_write(target, payload)
    _atomic_write(profile, updated.encode("utf-8"))


def _load_state(root: Path):
    path = root / STATE
    # Only the catalog rename consumes its staging file. Finish an interrupted
    # manifest rename even if another node has since edited the installed catalog.
    if (root / PENDING_CATALOG).exists():
        (root / PENDING_STATE).unlink(missing_ok=True)
        (root / PENDING_CATALOG).unlink()
    elif (root / PENDING_STATE).exists():
        os.replace(root / PENDING_STATE, path)
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"files": {}, "entries": {}}
    if not isinstance(doc, dict):
        raise ValueError(f"Invalid release manifest at {path}")
    for field in ("files", "entries"):
        if not isinstance(doc.get(field), dict):
            raise ValueError(f"Invalid {field} in {path}")
    return doc


def _commit(root, state, catalog=None):
    manifest = json.dumps(state, sort_keys=True).encode("utf-8")
    if catalog is None:
        _atomic_write(root / STATE, manifest)
        return
    _atomic_write(root / PENDING_CATALOG, catalog)
    _atomic_write(root / PENDING_STATE, manifest)
    os.replace(root / PENDING_CATALOG, root / CATALOG)
    os.replace(root / PENDING_STATE, root / STATE)


def _matches_checklist_release(row, previous):
    """Library saves can materialize missing ticket metadata as null.

    Older manifests hash the entire entry, including its exact choice of
    omitted or null fields. Try only equivalent spellings of those fields.
    """
    if _digest(_canonical(row)) == previous:
        return True
    if not isinstance(row, dict):
        return False
    optional = [key for key in ("ticket", "updated_by") if row.get(key) is None]
    fixed = {key: value for key, value in row.items() if key not in optional}
    for present in product((False, True), repeat=len(optional)):
        variant = dict(fixed)
        variant.update({key: None for key, keep in zip(optional, present) if keep})
        if variant != row and _digest(_canonical(variant)) == previous:
            return True
    return False


def _source_attachment(row, previous):
    """Only a release that supplied no original can acquire a local attachment."""
    if not previous or not isinstance(row, dict) or not row.get("source_sha256"):
        return False
    without_source = {k: v for k, v in row.items() if k != "source_sha256"}
    return _matches_checklist_release(without_source, previous)


def _carry_attachment(local, upstream):
    before = local.get("provenance") or {}
    after = upstream.get("provenance") or {}
    if ("source_sha256" not in upstream and before.get("source")
            and before["source"] == after.get("source") and before.get("version") == after.get("version")):
        return dict(upstream, source_sha256=local["source_sha256"])
    return upstream


def _merge_checklists(root: Path, source: bytes, state) -> bytes | None:
    # The runtime policy is safe to load only after _publish stages the demand files.
    from hive_policy import checklist_sources

    path = root / CATALOG
    release = yaml.safe_load(source)
    repo = release["checklists"]
    digest = _digest(source)
    current = {key: _digest(_canonical(value)) for key, value in repo.items()}
    base = state["entries"].get(CATALOG, {})
    installed = path.is_file()
    local_doc = yaml.safe_load(path.read_bytes()) if installed else release
    if not isinstance(local_doc, dict) or not isinstance(local_doc.get("checklists"), dict):
        raise ValueError(f"Expected a Checklist mapping in {path}")
    local = local_doc["checklists"]
    merged = dict(local)
    for key, previous in base.items():
        if key not in local or (not installed and previous is None):
            # A null digest retains the deletion even across a release without this ID.
            current[key] = None
            merged.pop(key, None)
            continue
        installed_row = local[key]
        untouched = previous and _matches_checklist_release(installed_row, previous)
        attached = not untouched and _source_attachment(installed_row, previous)
        if untouched or attached:
            if key not in repo:
                del merged[key]
            elif current[key] != previous:
                merged[key] = _carry_attachment(installed_row, repo[key]) if attached else repo[key]
        elif key not in repo:
            # The owner can still remove this edited method while the seed is retired.
            current[key] = None
    for key, value in repo.items():
        if key not in local and key not in base:
            merged[key] = value
    state["entries"][CATALOG] = current
    state["files"][CATALOG] = digest
    originals = checklist_sources(merged, local_doc.get("originals", {}), release.get("originals", {}))
    if merged != local or originals != local_doc.get("originals", {}):
        result = dict(local_doc, checklists=merged)
        if originals:
            result["originals"] = originals
        else:
            result.pop("originals", None)
        return yaml.safe_dump(result, sort_keys=False,
                              allow_unicode=False).encode("utf-8")
    return None if installed else source


def sync_root(root: Path, checkout: Path = CHECKOUT):
    """Bring release-owned files in root up to the checkout release.

    Returns counts for written, merged and preserved files. Runtime data
    outside module data paths is never touched.
    """
    root = Path(root).absolute()
    assets = [(release_bytes(path, name), name) for path, name in release_files(checkout)]
    checked = set()
    for relative in (*RELEASE_FILES, STATE, PENDING_STATE, PENDING_FILES, PENDING_CATALOG,
                     STATE + ".cas.lock", CATALOG + ".cas.lock"):
        _check_path(root / relative, checked)
    root.mkdir(parents=True, exist_ok=True)
    # The runtime policy cannot load until the first deployment has published it.
    # Use the same OS lock and the checked-out storage settings during bootstrap.
    common = CHECKOUT / "ai_new/modules/agent_common"
    plat = importlib.import_module(packages_in(common)["plat"])
    settings = yaml.safe_load((common / "demand_engine/data/demands/platform-contract.yaml").read_bytes())
    for payload, relative in assets:
        if relative.startswith("agent_common/demand_engine/demands/") and relative.endswith(".yaml"):
            doc = yaml.safe_load(payload)
            if not isinstance(doc, dict) or doc.get("id") != Path(relative).stem:
                raise ValueError(f"Invalid release demand {relative}")
    with plat.ExclusiveLock.opened(str(root / STATE) + ".cas.lock", transient=True,
                                   storage=SimpleNamespace(**settings["settings"]["storage"])):
        return _publish(root, assets)


def _publish(root, assets):
    state = _load_state(root)
    # A new checkout can arrive after a mutable file was replaced but before
    # its baseline was saved. Accept only the bytes recorded for that write.
    marker = root / PENDING_FILES
    if marker.exists():
        changes = json.loads(marker.read_bytes())
        for relative in MUTABLE:
            target = root / relative
            if relative in changes and target.is_file() and _digest(target.read_bytes()) == changes[relative]:
                state["files"][relative] = changes[relative]
    counts = defaultdict(int)
    files = {}
    pending = []
    catalog = None
    for source, relative in assets:
        if relative == CATALOG:
            catalog = source
            continue
        if relative in MUTABLE or relative in SEEDS:
            pending.append((source, relative))
            continue
        target = root / relative
        if not target.is_file() or target.read_bytes() != source:
            _atomic_write(target, source)
            counts["written"] += 1
        files[relative] = _digest(source)

    store = importlib.import_module(packages_in(CHECKOUT / "ai_new/modules/agent_common")["store"])
    state["files"].update(files)
    _sync_runtime(root, pending, state, counts, store)
    if catalog is None:
        _commit(root, state)
    else:
        with store.cas_lock(root / CATALOG):
            payload = _merge_checklists(root, catalog, state)
            _commit(root, state, payload)
            counts["merged" if payload is not None else "preserved"] += 1
    marker.unlink(missing_ok=True)
    return dict(counts)


def _sync_runtime(root, pending, state, counts, store):
    for source, relative in pending:
        source_digest = _digest(source)
        target = root / relative
        if relative in SEEDS:
            if target.exists():
                if (target.suffix == ".sqlite3" and state["files"].get(relative) != source_digest
                        and store.merge_vector_seed(target, source)):
                    state["files"][relative] = source_digest
                    counts["merged"] += 1
                    continue
                counts["preserved"] += 1
                continue
            _atomic_write(target, source)
            state["files"][relative] = source_digest
            counts["written"] += 1
            continue
        local = target.read_bytes() if target.is_file() else None
        if local is not None and _digest(local) != source_digest:
            base = state["files"].get(relative)
            if base is None or _digest(local) != base:
                state["files"][relative] = source_digest
                counts["preserved"] += 1
                continue
        if local != source:
            marker = root / PENDING_FILES
            changes = json.loads(marker.read_bytes()) if marker.exists() else {}
            changes[relative] = source_digest
            _atomic_write(marker, json.dumps(changes, sort_keys=True).encode("utf-8"))
            _atomic_write(target, source)
            counts["written"] += 1
        state["files"][relative] = source_digest
