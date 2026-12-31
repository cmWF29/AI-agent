"""Serve scoped files, ticket journals, vector indexes and atomic writes."""
from __future__ import annotations


from hive_policy import (NamedRecords, TicketRecords, checklist_index_revision, creation_digest, deletion_path, ticket_owner, knowledge_path, knowledge_revision,
                         data_text, module_text, policy, project_record_path, scope_directory, valid_execution_lease,
                         WORKSPACE_EXCERPTS, workspace_excerpt_path)

from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
import hashlib

import os
import stat

from pathlib import Path


from . import _changes, _files
from . import _isolate
from . import _docpath
from . import _doclock
from . import _xlock
from . import _archive_read, _branch, _log_codec


def module_dir(anchor):
    """文件所属模块的目录：往上走到最高的、仍带 __init__.py 的那层包。"""
    d = Path(anchor).resolve().parent
    while (d.parent / "__init__.py").is_file():
        d = d.parent
    return d


def modules_root(anchor):
    """仓库里的 modules 根（部署布局的相对基准）。"""
    for parent in Path(anchor).resolve().parents:
        if parent.name == "modules":
            return parent
    raise ValueError("找不到 modules 根: %s" % anchor)


def module_data(anchor, root=None):
    """模块自己的数据目录（纯路径推导，不需要 ctx）。

    部署覆盖时按"模块相对 modules 的路径"镜像，所以 agent_common/store、agent/tickets、
    agent_test 这几种深度都能对上，不需要额外规则。
    """
    module = module_dir(anchor)
    external = os.environ.get("AI_NEW_DATA")
    if external:
        return Path(external) / Path(*module.relative_to(modules_root(anchor)).parts)
    return module / "data"


class ModuleData:
    """一个模块自己的数据目录：只碰自己的，碰不到别人的。"""

    def __init__(self, root, ctx):
        self.root = Path(root)
        self.ctx = ctx
        self.root.mkdir(parents=True, exist_ok=True)

    def yaml_read(self, rel, default=None):
        """解析不是存储的事：读字节归我，认格式归 codec（YAML）。"""
        if not (self.root / rel).is_file():
            return default
        out = self.ctx.codec.yaml_decode(self.read_text(rel))
        return out["value"] if out.get("ok") else default

    def read_text(self, rel):
        return _archive_read.read_text_resolved(self.ctx, self.root / rel)

    def list_dir(self, rel=""):
        path = self.root / rel if rel else self.root
        if not path.is_dir():
            return []
        return sorted(item.name for item in path.iterdir())

    # ---- 判定与形状（都只回答"是什么"，不改状态） ----
    def exists(self, rel):
        return (self.root / rel).exists()

    def stat_size(self, rel):
        path = self.root / rel
        try:
            return path.stat().st_size
        except OSError:
            return 0

    def stat_mtime(self, rel):
        """最后修改时刻（秒）；文件不在就回 0。
        给"改了配置要不要重新装载"这类判断用：只回答时间，不读内容。
        """
        try:
            return (self.root / rel).stat().st_mtime
        except OSError:
            return 0.0

    # ---- 二进制与追加 ----

    def _lock_path(self, rel):
        lock_dir = self.root / ".locks"
        lock_dir.mkdir(parents=True, exist_ok=True)
        return lock_dir / (_files.safe_id(rel) + ".lock")
    def write_text_locked(self, rel, text, *, expected=..., archive=False):
        """Compare optional prior text under both locks before atomic replacement."""
        target = self.root / rel
        real = target.resolve(strict=False)
        if expected is not ... and (real.parent != self.root.resolve() or target.is_symlink()
                                    or (self.root / ".locks").resolve() != self.root.resolve() / ".locks"):
            raise ValueError("Use a regular file in the module root.")
        lock = self._lock_path(rel)
        if expected is not ... and (lock.is_symlink() or lock.exists() and lock.stat().st_nlink != 1):
            raise ValueError("Use a regular lock file.")
        with _xlock.lock_file(str(lock)):
            with _doclock.locked(real):
                if expected is not ...:
                    if real.is_symlink() or (_files.read_text(real) if real.exists() else None) != expected:
                        return False
                body = _log_codec.pack(text) if archive else text
                if isinstance(body, bytes):
                    _files.write_bytes_atomic(real, body)
                else:
                    _files.write_text_atomic(real, body)
                return True

    # ---- 删除 ----


_EXECUTION = ContextVar("storage_execution", default=None)


@contextmanager
def execution(binding):
    token = _EXECUTION.set(binding)
    try:
        yield
    finally:
        _EXECUTION.reset(token)


@contextmanager
def _commit(ctx):
    """Serialize execution writes against replacement and release of that exact lease."""
    active = _EXECUTION.get()
    if not active or _branch.active.get():
        yield
        return
    _guard(ctx, "agent/nodes", active["path"])
    path = _p("agent/nodes", active["path"], ctx.data_root)
    with cas_lock(path):
        row = ctx.codec.yaml_decode(_files.read_text(path)).get("value") if path.exists() else None
        now = ctx.api.call("clock.now", {}, caller=None)["ts"]
        if (not valid_execution_lease(row) or row["state"] != "held"
                or any(row.get(k) != active[k] for k in ("owner", "token", "node", "epoch"))
                or row["expires_at"] <= now):
            raise RuntimeError(module_text("agent_common/store", "stale_execution"))
        yield


class Storage:

    def __init__(self, ctx):

        self.ctx = ctx
        self.listings = _changes.Listings()

    def message_catalog(self, module):
        return _route_read(self.ctx, dict(module=module, path="messages.yaml"))["value"]

    def vector_inventory(self, module, collections, owner=None):
        from ._vectors import inventory
        _guard(self.ctx, module, "vectors")
        return inventory(_source_dir(module, self.ctx.data_root) / "vectors", collections, owner)

    def vectors(self, module, collection, identity, dimensions):
        from ._vectors import VectorIndex
        _guard(self.ctx, module, "vectors")
        root = _source_dir(module, self.ctx.data_root) / "vectors"
        index = VectorIndex(root, collection, identity, dimensions)
        return index.detached() if _branch.active.get() else index

    @contextmanager
    def _checklist_guard(self, expected):
        """Fence both pruning and late embedding batches with the catalog's CAS lock."""
        record = dict(module="agent/todos", path="checklists.yaml")
        _guard(self.ctx, "agent/logs", "vectors")
        _guard(self.ctx, record["module"], record["path"])
        with cas_lock(_p(**record, root=self.ctx.data_root)):
            row = _route_read(self.ctx, record)
            yield not row.get("bad") and row["exists"] and checklist_index_revision(row["value"]) == expected

    def prune_checklists(self, expected, keep):
        from ._vectors import prune_checklists
        if _branch.active.get():
            return None
        with self._checklist_guard(expected) as current:
            if current:
                root = _source_dir("agent/logs", self.ctx.data_root) / "vectors"
                return prune_checklists(root, set(keep))

    def publish_checklists(self, expected, db, vectors):
        if _branch.active.get() or db.collection != "checklists" or db.private or db.transient:
            return False
        with self._checklist_guard(expected) as current:
            if current:
                db.update(vectors)
            return current

    def prune_knowledge(self, project, keep_revision=None):
        if _branch.active.get():
            return
        from ._vectors import prune_knowledge
        _guard(self.ctx, "agent/logs", "vectors")
        root = _source_dir("agent/logs", self.ctx.data_root) / "vectors"
        record = dict(module="agent/projects", path=knowledge_path(project))
        _guard(self.ctx, record["module"], record["path"])
        with cas_lock(_p(**record, root=self.ctx.data_root)):
            row = _route_read(self.ctx, record)
            value = row.get("value")
            current = value["revision"] if value and value["sources"] else None
            if row.get("bad") or current != keep_revision:
                raise ValueError(module_text("agent_common/store", "knowledge_identity"))
            prune_knowledge(root, project, keep_revision)

    def history_inventory(self, owners, rows, detached):
        import json
        import sqlite3
        from contextlib import closing

        root = _dir_of("agent/logs", self.ctx.data_root)
        journals = {r["journal"]["id"] for r in rows if r.get("journal")}
        retained = [r for r in rows if r["id"] not in detached]
        sessions = {r["id"] for r in retained} | set(owners)
        plan = {}
        for parent in ("wire", "sessions/archive"):
            plan[parent] = sorted(f.name for f in (root / parent).glob("*")
                                  if f.is_dir() and f.name not in sessions)
        counts = dict(memory_indexes=0, memory_passages=0, orphan_memory=0, unreadable_indexes=0,
                      orphan_journals=sum(path.stem not in journals for path in (root / "journals").glob("*.sqlite3")),
                      orphan_archives=sum(f.is_dir() and f.name not in journals for f in (root / "context").glob("*")),
                      orphan_wire=len(plan["wire"]), detached_archives=len(plan["sessions/archive"]))
        for path in (root / "vectors" / "memory").glob("*.sqlite3"):
            counts["memory_indexes"] += 1
            try:
                with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
                    _, kind, identity, _ = json.loads(db.execute("SELECT identity FROM state").fetchone()[0])
                    counts["memory_passages"] += db.execute("SELECT COUNT(*) FROM passages").fetchone()[0]
                    project, ticket, sid = identity[0]
                    owner = owners.get(sid) or {}
                    if (kind != "memory" or owner.get("project") != project or owner.get("ticket") != ticket
                            or (owner.get("journal") or {}).get("id") != identity[5]):
                        counts["orphan_memory"] += 1
            except (ValueError, TypeError, IndexError, sqlite3.Error):
                counts["unreadable_indexes"] += 1
        return counts, plan

    def _protected_history(self):
        """Recompute protected names on the storage host before applying a cleanup plan."""
        cfg = self.ctx.cfg
        layout = NamedRecords(cfg["logs"]["paths"]["session"])
        sessions = set()
        for module, pattern in (("agent/tickets", TicketRecords(cfg).path("*", "*")),
                                ("agent/logs", layout.path("*"))):
            base = _dir_of(module, self.ctx.data_root)
            for item in base.glob(pattern):
                if not _listed(module, base, item):
                    raise ValueError("History inventory changed. Review storage again.")
                decoded = self.ctx.codec.yaml_decode(_files.read_text(item))
                row = decoded.get("value")
                if not decoded.get("ok") or not isinstance(row, dict):
                    raise ValueError("History ownership is unknown. Review storage again.")
                if module == "agent/logs":
                    sessions.add(layout.identity(item.relative_to(base).as_posix()))
                    sessions.add(row.get("id"))
                else:
                    sessions.add(row.get("pm"))
                    sessions.update(role.get("session") for role in row.get("roles") or [])
        return sessions

    def remove_unowned_history(self, plan):
        import shutil
        root = _dir_of("agent/logs", self.ctx.data_root).resolve(strict=True)
        sessions = self._protected_history()
        targets = set()
        for parent in ("wire", "sessions/archive"):
            base = root / parent
            for name in plan.get(parent, ()):
                path = base / name
                if not path.exists() and not path.is_symlink():
                    continue
                if name in sessions:
                    raise ValueError("Session ownership changed. Review storage again.")
                if (not name or name in (".", "..") or path.name != name or path.parent != base
                        or not path.is_relative_to(root) or path.is_symlink() or path.is_junction()
                        or path.resolve(strict=True) != path or not path.is_dir()):
                    raise ValueError("History location changed. Review storage again.")
                targets.add(path)
        for path in targets:
            try:
                shutil.rmtree(path)
            except FileNotFoundError:
                if path.exists():
                    raise

    def _retire_archive_locks(self, root, relative):
        # Older writers left one empty lock per file. Derive each name from
        # an existing owned file. A flattened prefix is not proof of ownership.
        base = root / relative
        if not base.is_dir():
            return
        for path in base.iterdir():
            name = path.relative_to(root).as_posix()
            if not _log_codec.archive("agent/logs", name) or not _listed("agent/logs", root, path):
                continue
            marker = root / ".locks" / (_files.safe_id(name) + ".lock")
            if marker.is_file() and marker.resolve() == marker and marker.stat().st_nlink == 1:
                with _xlock.lock_file(marker, timeout=policy.storage.claim_wait_seconds):
                    pass

    def erase_session_indexes(self, project, ticket, sid, ref):
        from ._vectors import remove_memory
        root = _dir_of("agent/logs", self.ctx.data_root)
        if not sid or Path(sid).name != sid or sid in (".", ".."):
            raise ValueError(module_text("agent_common/store", "invalid_record_name"))
        self._retire_archive_locks(root, "wire/" + sid)
        if ref:
            self._retire_archive_locks(root, "context/" + self.journal("agent/logs", ref).path.stem)
        remove_memory(root / "vectors" / "memory", [project, ticket, sid])
        if ref:
            import shutil
            path = self.journal("agent/logs", ref).path
            # Delete any private cache left by older versions with its owning journal.
            summary = root / "summaries" / (path.stem + ".yaml")
            if summary.exists() or Path(str(summary) + ".cas.lock").exists():
                with cas_lock(summary):
                    summary.unlink(missing_ok=True)
            directory = root / "context" / path.stem
            if directory.exists():
                shutil.rmtree(directory)
            for suffix in ("-shm", "-wal", "-journal", ""):
                path.with_name(path.name + suffix).unlink(missing_ok=True)

    def journal(self, module, ref=None):
        from ._journal import Journal
        _guard(self.ctx, module, "journals")
        return Journal(_dir_of(module, self.ctx.data_root) / "journals", ref)

    def checkpoint_root(self):
        space = _branch.active.get()
        return str(space.root) if space else None

    def fork_workspace(self, ticket, inventory=None, *, sources=()):
        space = _branch.Workspace(ticket, inventory, storage=self)
        try:
            for module, relative, raw in source_files(self.ctx, sources):
                copy = space.data / module / relative
                copy.parent.mkdir(parents=True, exist_ok=True)
                copy.write_bytes(raw)
            return space
        except BaseException:
            space.close()
            raise

    execution = staticmethod(execution)

    def publish(self, module, path, journal, expected, head, changes):
        _guard(self.ctx, module, path)
        target = _p(module, path, self.ctx.data_root)
        _files.ensure_dir(target.parent)
        with _commit(self.ctx):
            return journal.publish(self.ctx, target, expected, head, changes)

    def check_claims(self):
        """Local claims remain valid while their OS handles are held."""

    def claim(self, module, key, *, inspecting=False, queue=None):
        """Scope ownership to the storage root shared by readers and writers."""
        return _xlock.claim(_claim_path(self.ctx, module, key), inspecting=inspecting, queue=queue)


    def next_seq(self, bucket, baseline):
        """Reserve once across threads, hosts and restarts, even before a ticket is visible."""
        root = _dir_of("agent/tickets", self.ctx.data_root) / ".locks" / "sequences"
        root.mkdir(parents=True, exist_ok=True)
        path = root / hashlib.sha256(bucket.encode("utf-8")).hexdigest()
        with _doclock.locked(path.resolve()), _xlock.lock_file(str(path) + ".lock"):
            previous = int(_files.read_text(path)) if path.exists() else 0
            number = max(previous, int(baseline or 0)) + 1
            _files.write_text_atomic(path, str(number))
        return number


    def own(self, anchor):

        """某个模块自己的数据目录（调用方传自己的 __file__）。"""

        return ModuleData(module_data(anchor, self.ctx.data_root), self.ctx)


    def path(self, key, default):

        """配置里的部署路径（TLS 证书这类），不是模块数据。"""

        raw = self.ctx.cfg.get(key, default)

        path = Path(str(raw))

        return path if path.is_absolute() else Path(self.ctx.root) / path


# ---------------------------------------------------------------- 按模块定位的数据路由
def _claim_path(ctx, module, key):
    _guard(ctx, module, "claims")
    directory = _dir_of(module, ctx.data_root) / ".locks" / "claims"
    directory.mkdir(parents=True, exist_ok=True)
    return directory / hashlib.sha256(key.encode("utf-8")).hexdigest()


def _dir_of(module, root=None):
    space = _branch.active.get()
    return _source_dir(module, space.data if space else root)


def _source_dir(module, root=None):
    """`agent/tickets` 这种模块名 → 它的数据目录（部署搬根时跟着走）。

    源码树里数据在 `<module>/data/`；外部镜像根（AI_NEW_DATA）按
    `<root>/<group>/<module>/...` 平铺，不再多一层 data。
    """
    parts = _docpath.module_parts(module)
    external = str(root) if root is not None else os.environ.get("AI_NEW_DATA")
    rel = Path(*parts)
    if external:
        return Path(external) / rel
    return _files.modules_root() / rel / "data"


def _p(module, path, root=None):
    return _dir_of(module, root) / str(path or "")


def _guard(ctx, module, rel):
    """路径边界闸：越界/注入片段直接抛结构化 ApiError，不放行进文件 IO。"""
    g = _docpath.guard(module, rel, ctx.data_root)
    if not g["ok"]:
        raise ctx.ApiError(g["error"], code=g["code"], status=400)
    if module == "agent/artifacts" and _archive_read.private_path(Path(str(rel or "").replace("\\", "/"))):
        raise ctx.ApiError(module_text("agent_common/store", "invalid_attachment"),
                           code="invalid_attachment", status=400)
    return g


def _listed(module, root, item):
    if module == "agent/artifacts" and _archive_read.private_path(item.relative_to(root)):
        return False
    return item.is_file() and item.resolve() == root.resolve() / item.relative_to(root)


def source_files(ctx, sources):
    remaining = policy.storage.whole_file_bytes
    for module, pattern in sources:
        _guard(ctx, module, "")
        base = _dir_of(module, ctx.data_root)
        for path in base.glob(_guard_pattern(ctx, pattern)):
            if _listed(module, base, path):
                rel = path.relative_to(base).as_posix()
                remaining -= len(rel.encode()) + len(module.encode())
                if remaining < 0:
                    raise ValueError(module_text("agent_common/store", "whole_file_limit"))
                raw = _archive_read.bounded_bytes(path, remaining)
                remaining -= len(raw)
                yield module, rel, raw


def _guard_pattern(ctx, pattern):
    """通配模式边界闸：pattern 越界/注入直接 400，不放行给 rglob/glob。"""
    g = _docpath.guard_pattern(pattern)
    if not g["ok"]:
        raise ctx.ApiError(g["error"], code=g["code"], status=400)
    return g["pattern"]


def _route_id(ctx, payload):
    return {"id": _files.safe_id(str(payload.get("value") or ""))}


def _route_checkpoint_available(ctx, payload):
    """Inspect the published revision here, including when the caller uses RPC."""
    try:
        journal = ctx.storage.journal(payload["module"], payload["ref"])
    except ValueError:
        return dict(available=False)
    from hive_policy import InvalidCheckpoint
    try:
        return dict(available=journal.available(payload))
    except InvalidCheckpoint as exc:
        return dict(available=False, issue=str(exc))


def _route_next_seq(ctx, payload):
    return {"seq": ctx.storage.next_seq(payload.get("bucket"), payload.get("baseline"))}


def _route_exists(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("path"))
    return {"exists": _p(payload.get("module"), payload.get("path"), ctx.data_root).exists()}


def _record_error(ctx, module, relative, value):
    """Check ownership before exposing a record or applying a mutation under its document lock."""
    if module == "agent/projects":
        path = Path(relative).as_posix()
        if path.startswith("knowledge/"):
            if isinstance(value, dict):
                project, version = value.get("project"), value.get("version")
                sources, width = value.get("sources"), value.get("width")
                if (isinstance(project, str) and project and _files.safe_id(project) == project
                        and path == knowledge_path(project) and isinstance(sources, list)
                        and type(version) is int and type(width) is int and version > 0 and width > 0
                        and value.get("revision") == knowledge_revision(project, version, sources, width)):
                    return None
            return dict(ok=False, code="knowledge_identity", status=409,
                        error=module_text("agent_common/store", "knowledge_identity"))
        project = value.get("id") if isinstance(value, dict) else None
        # The default project filename pattern also matches the released module catalogs.
        if f"{module}/{path}" in data_text("agent_common/boot", "profiles.yaml")["release"]["files"]:
            if isinstance(value, dict) and "id" not in value:
                return None
        elif isinstance(project, str) and project and project_record_path(ctx.cfg, project) == path:
            return None
        return dict(ok=False, code="project_identity_missing", status=409,
                    error=module_text("agent_common/store", "project_identity_missing"))
    elif module == "agent/tickets":
        identity = TicketRecords(ctx.cfg).identity(Path(relative).as_posix())
        if not identity or isinstance(value, dict) and (value.get("project"), value.get("id")) == identity:
            return None
        return dict(ok=False, code="ticket_identity_missing", status=409,
                    error=module_text("agent_common/store", "ticket_identity_missing"))


def _document_text(ctx, module, relative, *, source=False):
    root = _source_dir if source else _dir_of
    path = root(module, ctx.data_root) / relative
    if _log_codec.archive(module, relative):
        raw = _archive_read.read_bytes_resolved(ctx, path, bounded=True)
        return None if raw is None else _log_codec.unpack(raw)
    return _archive_read.read_text_resolved(ctx, path)


def _route_read(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("path"))
    fallback = payload.get("fallback")
    text = _document_text(ctx, payload["module"], payload["path"])
    if text is None:
        if payload.get("required"):
            return dict(ok=False, exists=False, code="missing_data",
                        error=module_text("agent_common/store", "missing_data", module=payload["module"], path=payload["path"]))
        return {"value": fallback, "exists": False}
    # Keep the last verified manifest with its storage owner. A full text
    # comparison detects replacements even with equal sizes and timestamps.
    cache = None
    if payload["module"] == "agent/projects" and payload["path"].startswith("knowledge/"):
        cache = _branch.active.get() or ctx.storage
        saved = getattr(cache, "_verified_knowledge", None)
        if saved and saved[0] == payload["path"] and saved[1] == text:
            return {"value": deepcopy(saved[2]), "exists": True}
    out = ctx.codec.yaml_decode(text)
    if not out.get("ok") or (payload.get("required") and out.get("value") is None):
        if payload.get("required"):
            return dict(ok=False, exists=True, bad=True, code="invalid_data",
                        error=module_text("agent_common/store", "invalid_data", module=payload["module"], path=payload["path"]))
        return {"value": fallback, "exists": True, "bad": True}
    if error := _record_error(ctx, payload["module"], payload["path"], out["value"]):
        return dict(error, value=None, exists=True, bad=True)
    if cache is not None:
        cache._verified_knowledge = (payload["path"], text, deepcopy(out["value"]))
    return {"value": out["value"], "exists": True}


def _route_read_heads(ctx, payload):
    """Project scalar fields beside storage, keeping request order even on a missing row."""
    module = payload["module"]
    items = []
    for request in payload["requests"]:
        record = _route_read(ctx, dict(module=module, path=request["path"]))["value"]
        fields, invalid = {}, []
        for key in payload["fields"]:
            value = record
            for part in key.split("."):
                value = value.get(part) if isinstance(value, dict) else None
            if isinstance(value, (str, bool, int, float)):
                fields[key] = value
            elif value is not None:
                invalid.append(key)
        busy = False
        if request.get("claim"):
            with ctx.storage.claim(module, request["claim"], inspecting=True) as available:
                busy = not available
        items.append(dict(fields=fields, busy=busy))
        if invalid:
            items[-1]["invalid"] = invalid
    return dict(items=items)


@contextmanager
def cas_lock(path):
    """Serialize bootstrap merges and runtime CAS writes on the same document."""
    _files.ensure_dir(path.parent)
    with _doclock.locked(path.resolve()), _xlock.lock_file(str(path) + ".cas.lock"):
        yield


def _route_cas(ctx, payload):
    """Require a prior value or explicit null for a first creation."""
    if "expected" not in payload:
        raise ctx.ApiError(module_text("agent_common/store", "cas_expected"), code="cas_expected", status=400)
    _guard(ctx, payload.get("module"), payload.get("path"))
    path = _p(payload.get("module"), payload.get("path"), ctx.data_root)
    expected = payload.get("expected")
    if error := _record_error(ctx, payload["module"], payload["path"], payload.get("value")):
        return error
    with _commit(ctx), cas_lock(path):
        old_text = _files.read_text(path) if path.exists() else None
        if old_text is None:
            old = None
        else:
            dec = ctx.codec.yaml_decode(old_text)
            if not dec.get("ok"):
                return {"ok": False, "code": "decode_error",
                        "conflict": False, "current": None}
            old = dec.get("value")
            if error := _record_error(ctx, payload["module"], payload["path"], old):
                return error
        if old != expected:
            return {"ok": False, "code": "conflict", "conflict": True,
                    "current": old}
        enc = ctx.codec.yaml_encode(payload.get("value"))
        if not enc.get("ok"):
            raise ValueError(module_text("agent_common/store", "encode_failed", error=enc.get("error")))
        _files.write_text_atomic(path, enc["text"])
    return {"ok": True, "written": True, "conflict": False,
            "path": str(path), "current": payload.get("value")}


def _merge_lists(old, new, fields):
    """把旧档里只增不减的列表并进新值：旧项在前，按值去重。

    快照回写是读改写竞态的常见来源：调用方先读到旧档、算完再整份覆盖，
    期间别人追加的条目就会被抹掉。调用方显式点名哪些字段是追加语义，
    存储层在锁内把它们并回来；没点名的字段仍按新值覆盖。
    """
    merged = dict(new or {})
    base = old if isinstance(old, dict) else {}
    for field in fields:
        items = []
        for source in (base.get(field) or [], merged.get(field) or []):
            for item in source if isinstance(source, list) else []:
                if item not in items:
                    items.append(item)
        merged[field] = items
    return merged


def _reserved_write(ctx, payload):
    """A previous creation plan can only fill its original missing ticket or journal."""
    reservation = payload["reservation"]
    marker = dict(module="agent/tickets", path=reservation["path"])
    _guard(ctx, marker["module"], marker["path"])
    index = _p(**marker, root=ctx.data_root)
    conflict = dict(ok=False, status=409, code="request_conflict",
                    error=module_text("agent/tickets", "request_conflict"))
    with cas_lock(index):
        current = _route_read(ctx, marker).get("value")
        if not current or current != reservation["expected"] or not current.get("pending"):
            return conflict
        pending, tid = current["pending"], current["ticket"]
        ticket = dict(module="agent/tickets", path=TicketRecords(ctx.cfg).path(current["project"], tid))
        journal = dict(module="agent/logs", path=NamedRecords(ctx.cfg["logs"]["paths"]["session"]).path(ticket_owner(tid)))
        address = dict(module=payload["module"], path=payload["path"])
        if address not in (ticket, journal):
            return conflict
        finish = address == journal
        if (creation_digest(payload["value"]) != pending["journal" if finish else "ticket"]
                or finish and creation_digest(_route_read(ctx, ticket).get("value")) != pending["ticket"]):
            return conflict
        target = _p(**address, root=ctx.data_root)
        with cas_lock(target):
            if target.exists():
                return conflict
            result = _write_document(ctx, payload)
            if finish and result.get("written"):
                committed = {k: v for k, v in current.items() if k != "pending"}
                encoded = ctx.codec.yaml_encode(committed)
                if not encoded.get("ok"):
                    raise ValueError(module_text("agent_common/store", "encode_failed", error=encoded.get("error")))
                _files.write_text_atomic(index, encoded["text"])
            return result


def _route_write(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("path"))
    if payload.get("reservation"):
        return _reserved_write(ctx, payload)
    return _write_document(ctx, payload)


def _write_document(ctx, payload):
    path = _p(payload.get("module"), payload.get("path"), ctx.data_root)
    fields = [str(x) for x in (payload.get("merge_lists") or []) if x]
    value = payload.get("value")
    if error := _record_error(ctx, payload["module"], payload["path"], value):
        return error
    if fields or payload["module"] == "agent/projects":
        # 锁内读旧档再合并：锁外读会留出“读完到写回”的窗口，合并照样丢数据。
        _files.ensure_dir(path.parent)
        with cas_lock(path):
            old_text = _files.read_text(path) if path.exists() else None
            old = None
            if old_text is not None:
                dec = ctx.codec.yaml_decode(old_text)
                if not dec.get("ok"):
                    return {"ok": False, "code": "decode_error"}
                old = dec.get("value")
                if error := _record_error(ctx, payload["module"], payload["path"], old):
                    return error
            if fields:
                value = _merge_lists(old, value, fields)
            out = ctx.codec.yaml_encode(value)
            if not out.get("ok"):
                raise ValueError(module_text("agent_common/store", "encode_failed", error=out.get("error")))
            _files.write_text_atomic(path, out["text"])
        return {"written": True, "path": str(path), "merge_lists": fields}

    out = ctx.codec.yaml_encode(value)
    if not out.get("ok"):
        raise ValueError(module_text("agent_common/store", "encode_failed", error=out.get("error")))
    _files.write_text_atomic(path, out["text"])
    return {"written": True, "path": str(path)}


def _write_indexed(ctx, payload, index, encoded):
    """Commit a file and its index under the same writer lock, including on remote nodes."""
    module, rel = payload["module"], payload["module_path"]
    _guard(ctx, module, rel)
    path = _p(module, rel, ctx.data_root)
    if path.resolve() == index.resolve() or (payload.get("hex") is None) == (payload.get("text") is None):
        raise ValueError(module_text("agent_common/store", "invalid_pair"))
    raw = bytes.fromhex(payload["hex"]) if payload.get("hex") is not None else payload["text"].encode("utf-8")
    space = _branch.active.get()
    revision = created = None
    if module == "agent/artifacts":
        root = _dir_of(module, ctx.data_root)
        _archive_read.public_path(root, path)
        if payload.get("retain") and not space:
            revision, saved = _archive_read.retained_copy(root, path, rel, raw)
            if not saved.exists():
                created = saved
    if space and module == "agent/artifacts":
        space.check_capture(raw)
    old = path.read_bytes() if path.is_file() else None
    try:
        if created is not None:
            _files.write_bytes_atomic(created, raw)
        _files.write_bytes_atomic(path, raw)
        try:
            _files.write_text_atomic(index, encoded)
        except Exception:
            if old is None:
                path.unlink(missing_ok=True)
            else:
                _files.write_bytes_atomic(path, old)
            raise
    except Exception:
        if created is not None:
            created.unlink(missing_ok=True)
        raise
    if space and module == "agent/artifacts":
        space.capture(rel, raw)
    return revision


_UPDATES = {
    "agent/projects": {"projects.create_record"},
    "agent/logs": {"tickets.append", "tickets.apply_freeze"},
    "agent/tickets": {"tickets.record_event", "tickets.edit_record", "tickets.apply_freeze"},
    "agent/artifacts": {"artifacts.index_change"},
}


def _ticket_update(ctx, payload):
    """Pin project admission before any ticket, owner or document lock."""
    args = payload["args"]
    pid = args["project"]
    project = dict(module="agent/projects", path=project_record_path(ctx.cfg, pid))
    _guard(ctx, project["module"], project["path"])
    claim = _claim_path(ctx, "agent/projects", _files.safe_id(pid))
    with _xlock.admit_during(claim, "ticket-due") as available:
        if not available:
            return dict(ok=False, code="scope_busy", status=409,
                        error=module_text("agent_common/store", "claim_busy"))
        with cas_lock(_p(**project, root=ctx.data_root)):
            current = _route_read(ctx, project).get("value")
            if not isinstance(current, dict) or current.get("id") != pid or current.get("archived"):
                return dict(ok=False, code="project_archived", status=409,
                            error=module_text("agent/tickets", "project_archived"))
            if payload["fn"] == "tickets.append":
                return _append_message(ctx, payload)
            return _claimed_update(ctx, payload)


def _append_message(ctx, payload):
    """Both scheduled and manual input must still match an open ticket."""
    args = payload["args"]
    pid, tid = args["project"], args["ticket"]
    ticket = dict(module="agent/tickets", path=TicketRecords(ctx.cfg).path(pid, tid))
    _guard(ctx, ticket["module"], ticket["path"])
    target = _p(**ticket, root=ctx.data_root)
    if not target.is_file():
        return dict(ok=False, code="journal_changed", status=409,
                    error=module_text("agent/tickets", "ownership_changed"))
    with cas_lock(target):
        row = _route_read(ctx, ticket).get("value")
        if (not isinstance(row, dict) or row.get("project") != pid or row.get("id") != tid
                or row.get("pm") != args["owner"]):
            return dict(ok=False, code="journal_changed", status=409,
                        error=module_text("agent/tickets", "ownership_changed"))
        if row.get("status") == "closed":
            return dict(ok=False, code="ticket_closed", status=409,
                        error=module_text("agent/tickets", "ticket_closed"))
        if row.get("frozen"):
            return dict(ok=False, code="ticket_frozen", status=409,
                        error=module_text("agent/tickets", "message_paused"))
        return _claimed_update(ctx, payload)


def _route_update(ctx, payload):
    if payload.get("fn") in _UPDATES.get(payload["module"], ()) and payload["module"] in ("agent/tickets", "agent/logs"):
        return _ticket_update(ctx, payload)
    return _claimed_update(ctx, payload)


def _claimed_update(ctx, payload):
    """Acquire any short ownership claim at the writer before the document lock."""
    if payload.get("claim"):
        with ctx.storage.claim(payload["module"], payload["claim"], inspecting=True) as available:
            if not available:
                return dict(ok=False, code="scope_busy", status=409,
                            error=module_text("agent_common/store", "claim_busy"))
            return _update_document(ctx, payload)
    return _update_document(ctx, payload)


def _update_document(ctx, payload):
    """锁内读改写的原子提交：按当前盘上记录调纯函数，算完立即落盘。

    读与写在同一个锁里，中间不会插进别人的整档覆盖；调用方给的是变更意图，
    不是自己手里的旧快照。纯函数不得读盘或再取锁，避免锁内嵌套。
    """
    _guard(ctx, payload.get("module"), payload.get("path"))
    fn = str(payload.get("fn") or "")
    if fn not in _UPDATES.get(payload["module"], ()):
        raise ctx.ApiError(module_text("agent_common/store", "unsupported_update"),
                           code="unsupported_update", status=400)
    path = _p(payload.get("module"), payload.get("path"), ctx.data_root)
    revision = None
    with _commit(ctx), cas_lock(path):
        old_text = _files.read_text(path) if path.exists() else None
        if old_text is None and not payload.get("create"):
            return {"ok": False, "code": "not_found"}
        dec = ctx.codec.yaml_decode(old_text) if old_text is not None else {"ok": True, "value": None}
        if not dec.get("ok"):
            return {"ok": False, "code": "decode_error"}
        args = dict(payload.get("args") or {})
        args["rec"] = dec.get("value")
        if old_text is not None and (error := _record_error(ctx, payload["module"], payload["path"], args["rec"])):
            return error
        result = ctx.api.call(fn, args, caller=None)
        if isinstance(result, dict) and result.get("ok") is False:
            return result
        if error := _record_error(ctx, payload["module"], payload["path"], result):
            return error
        if fn == "projects.create_record":
            # A purge can lose its last write after removing the old project.
            # Keep this name unavailable until recovery consumes that intent.
            pending = dict(module="agent/tickets", path=deletion_path(result["id"]))
            if _route_exists(ctx, pending)["exists"]:
                return dict(ok=False, code="scope_busy", status=409,
                            error=module_text("agent_common/store", "claim_busy"))
        out = ctx.codec.yaml_encode(result)
        if not out.get("ok"):
            raise ValueError(module_text("agent_common/store", "encode_failed", error=out.get("error")))
        if payload.get("module_path") is not None:
            revision = _write_indexed(ctx, payload, path, out["text"])
        else:
            _files.write_text_atomic(path, out["text"])
    receipt = dict(ok=True, written=True, path=str(path))
    if revision is not None:
        receipt["revision"] = revision
    if payload.get("return_value", True):
        receipt["value"] = result
    return receipt

def _remove_project_knowledge(ctx, project):
    """Remove the manifest before retiring its indexes. Deletion can resume after either step."""
    record = dict(module="agent/projects", path=knowledge_path(project))
    row = _route_read(ctx, record)
    if row.get("exists"):
        if row.get("bad") or not _route_remove(ctx, dict(record, expected=row["value"])).get("removed"):
            raise ValueError(module_text("agent_common/store", "knowledge_identity"))
    ctx.storage.prune_knowledge(project)


def _route_remove(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("path"))
    path = _p(payload.get("module"), payload.get("path"), ctx.data_root)
    if "expected" in payload or payload["module"] == "agent/projects":
        with cas_lock(path):
            if not path.is_file():
                return dict(removed=False, conflict=True)
            current = ctx.codec.yaml_decode(_files.read_text(path))
            if not current.get("ok") or ("expected" in payload and current.get("value") != payload["expected"]):
                return dict(removed=False, conflict=True)
            if error := _record_error(ctx, payload["module"], payload["path"], current.get("value")):
                return error
            if (payload["module"] == "agent/projects" and (project := (current.get("value") or {}).get("id"))
                    and project_record_path(ctx.cfg, project) == payload["path"]):
                _remove_project_knowledge(ctx, project)
            path.unlink()
            if payload["module"] == "agent/projects" and payload["path"].startswith("knowledge/"):
                cache = _branch.active.get() or ctx.storage
                cache._verified_knowledge = None
            return dict(removed=True, conflict=False)
    if path.is_file():
        with cas_lock(path):
            path.unlink(missing_ok=True)
        return {"removed": True}
    return {"removed": False}


def _route_glob(ctx, payload):
    base = _p(payload.get("module"), payload.get("root"), ctx.data_root)
    pattern = _guard_pattern(ctx, payload.get("pattern") or "*")
    if payload.get("if_revision") is not None and not _branch.active.get():
        parent = pattern.rpartition("/")[0]
        if (payload["module"] in ("agent/logs", "agent/tickets") and not payload.get("root")
                and not any(char in parent for char in "*?[\\") and "**" not in pattern):
            _guard(ctx, payload["module"], parent)
            return ctx.storage.listings.snapshot(payload["module"], base, pattern, payload["if_revision"])
    _guard(ctx, payload.get("module"), payload.get("root"))
    if not base.is_dir():
        return {"items": []}
    # pathlib 的 `**` 只跨目录段、不返回叶子文件；以 `**` 结尾的递归模式补一层文件通配，
    # 否则 `projects/**` 这类断言/清理会漏掉目录下的文件。
    if pattern == "**" or pattern.endswith("/**"):
        pattern = pattern + "/*"
    rows = sorted((i.relative_to(base).as_posix(), i.stat().st_size)
                  for i in base.glob(pattern) if _listed(payload["module"], _dir_of(payload["module"], ctx.data_root), i))
    items = [r[0] for r in rows]
    # 契约同时声明 items/paths/sizes：老消费方读 items，知识列表读 paths 与 sizes。
    return {"items": items, "paths": items, "sizes": dict(rows)}


def _route_walk(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("root"))
    base = _p(payload.get("module"), payload.get("root"), ctx.data_root)
    if not base.is_dir():
        return {"rows": []}
    rows = []
    root = _dir_of(payload["module"], ctx.data_root)
    pattern = _guard_pattern(ctx, payload.get("pattern") or "*/**/*")
    walk = base.glob if payload.get("recursive") is False else base.rglob
    for item in sorted(walk(pattern)):
        if not _listed(payload["module"], root, item):
            continue
        text = (_log_codec.unpack(_archive_read.bounded_bytes(item)) if _log_codec.archive(payload["module"], item.relative_to(root))
                else item.read_text(encoding="utf-8"))
        out = ctx.codec.yaml_decode(text)
        if out.get("ok") and not _record_error(ctx, payload["module"], item.relative_to(root), out["value"]):
            rows.append(out["value"])
    return {"rows": rows}

def _route_walk_text(ctx, payload):
    """整树取文本：返回 [{path, text}]，给知识检索/注入这类按原文匹配的场景。

    与 walk（把文件当 YAML 记录解析）分开：文本类知识不做 YAML 反序列化。
    """
    _guard(ctx, payload.get("module"), payload.get("root"))
    base = _p(payload.get("module"), payload.get("root"), ctx.data_root)
    pattern = _guard_pattern(ctx, payload.get("pattern") or "**/*.md")
    root = _dir_of(payload["module"], ctx.data_root)
    rows = []
    for item in sorted(base.rglob(pattern)):
        if not _listed(payload["module"], root, item):
            continue
        if payload.get("metadata_only"):
            if item.resolve().is_relative_to(base.resolve()) and not item.is_symlink():
                rows.append({"path": item.relative_to(base).as_posix(), "size": item.stat().st_size})
            continue
        text = (_log_codec.unpack(_archive_read.bounded_bytes(item)) if _log_codec.archive(payload["module"], item.relative_to(root))
                else item.read_text(encoding="utf-8", errors="replace"))
        rows.append({"path": item.relative_to(base).as_posix(), "text": text})
    space = _branch.active.get()
    if space and payload.get("metadata_only") and payload["module"] == "agent/artifacts":
        rows = space.listing(rows)
    return {"rows": rows}


def _route_read_text(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("path"))
    text = _document_text(ctx, payload["module"], payload["path"])
    if (text is None and _branch.active.get() and payload["module"] == "agent/logs"
            and not hasattr(ctx.storage, "rpc")):
        text = _document_text(ctx, payload["module"], payload["path"], source=True)
    if text is None:
        return {"value": payload.get("fallback") or "", "exists": False}
    return {"value": text, "exists": True}


def _route_write_text(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("path"))
    md = ModuleData(_dir_of(payload.get("module"), ctx.data_root), ctx)
    md.write_text_locked(payload["path"], str(payload.get("text") or ""),
                         archive=_log_codec.archive(payload["module"], payload["path"]))
    return {"written": True, "path": str(_p(payload.get("module"), payload.get("path"), ctx.data_root))}


def _route_write_workspace_text(ctx, payload):
    """Mirror scoped text to its workspace location and to the file store."""
    if payload.get("module", "agent/artifacts") != "agent/artifacts":
        return dict(ok=False, code="missing_scope")
    pid = str(payload.get("project") or "").strip()
    tid = str(payload.get("ticket") or "").strip()
    rel = str(payload.get("path") or "").replace("\\", "/").lstrip("/")
    text = str(payload.get("text") or "")
    if not pid or not rel:
        return {"ok": False, "code": "missing_scope"}
    mp = payload.get("module_path") or scope_directory(ctx.cfg["artifacts"]["paths"], pid, tid or None) + "/" + rel
    mirror = {"module": "agent/artifacts", "path": mp, "text": text}
    # An indexed publication has already committed the module file. A delayed
    # workspace copy must never overwrite a later publication at that path.
    indexed = bool(payload.get("module_path"))
    if _branch.active.get():
        return dict(written=True, path=mp) if indexed else _route_write_text(ctx, mirror)
    ws = ctx.api.call("projects.workspace", {"id": pid, "ticket": tid}, caller=None)
    if not ws.get("ok"):
        return {"ok": False, "code": ws.get("code") or "workspace_unavailable",
                "error": ws.get("error") or ""}
    if ws.get("mode") != "root":
        # The artifacts module owns the default workspace copy.
        return dict(written=True, path=mp) if indexed else ctx.api.call("store.write_text", mirror, caller=None)
    if ".." in rel.split("/"):
        return {"ok": False, "code": "path_escape"}
    base = Path(ws["dirs"]["tickets"] if tid else ws["dirs"]["artifacts"])
    target = (base / rel).resolve(strict=False)
    root = Path(ws["root"]).resolve(strict=False)
    try:
        target.relative_to(root)
    except ValueError:
        return {"ok": False, "code": "escape"}
    _files.ensure_dir(target.parent)
    with cas_lock(target):
        if indexed:
            current = ctx.api.call("store.read_text", dict(module="agent/artifacts", path=mp), caller=None)
            if not current.get("exists") or current.get("value") != text:
                return dict(ok=True, written=False, superseded=True, path=str(target))
        _files.write_text_atomic(target, text)
        if not indexed:
            ctx.api.call("store.write_text", mirror, caller=None)
    return {"ok": True, "written": True, "path": str(target)}


def _route_remove_dir(ctx, payload):
    import shutil
    _guard(ctx, payload.get("module"), payload.get("path"))
    path = _p(payload.get("module"), payload.get("path"), ctx.data_root)
    if path.is_dir():
        shutil.rmtree(path)
        return {"removed": True}
    return {"removed": False}


def _route_ticket_output(ctx, payload):
    if payload.get("text") is not None:
        import base64
        rel = payload["path"]
        issue = _publication_path_error(rel, rel.split("/"), payload["ticket"], workspace=False)
        if issue:
            return dict(ok=False, scope="ticket", code=issue[0], path=rel, error=issue[1])
        return dict(content=base64.b64encode(payload["text"].encode("utf-8")).decode("ascii"))
    ws = ctx.api.call("projects.workspace", dict(id=payload["project"], ticket=payload["ticket"]), caller=None)
    if not ws.get("ok") or not payload["ticket"]:
        return dict(ok=False, scope="workspace", code="workspace_unavailable", path=payload["path"],
                    error=module_text("agent_common/store", "missing_workspace"))
    sandbox = ws.get("sandbox") or {}
    visible = sandbox.get("cwd") or ws["cwd"]
    return _workspace_bytes(Path(ws["cwd"]), payload["ticket"], payload["path"], visible)


def _publication_path_error(rel, parts, ticket, *, workspace):
    if not rel:
        return "empty_path", module_text("agent_common/store", "empty_path")
    if rel.startswith(("/", "\\")) or rel[1:2] == ":":
        return "absolute_path", (module_text("agent_common/store", "absolute_path") if workspace
                                 else module_text("agent_common/store", "ticket_absolute_path"))
    if "\\" in rel:
        return "separator", module_text("agent_common/store", "path_separator")
    if ".." in parts:
        return "traversal", module_text("agent_common/store", "traversal")
    if "." in parts or "" in parts:
        return "component", module_text("agent_common/store", "component")
    if any(part.startswith(".") for part in parts):
        return "hidden_path", module_text("agent_common/store", "hidden_path")
    if (any(part.endswith((".", " ")) for part in parts) or ":" in rel or "\x00" in rel
            or (os.name == "nt" and os.path.isreserved(rel))):
        return "reserved_path", module_text("agent_common/store", "invalid_name")
    if parts[0].casefold() == "tickets" and parts[1:2] != [ticket]:
        return "other_ticket", module_text("agent_common/store", "ticket_scope")


def _regular_file(path, info):
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and path.resolve(strict=True) == path


def _same_file(source, info):
    opened = os.fstat(source.fileno())
    return (os.path.samestat(info, opened) and opened.st_nlink == 1
            and opened.st_size == info.st_size and opened.st_mtime_ns == info.st_mtime_ns)


def _workspace_bytes(root, ticket, rel, visible=None):
    import base64

    def failure(code, error):
        return dict(ok=False, scope="workspace", code=code, path=rel, workspace=str(visible or root), error=error)

    parts = rel.split("/")
    issue = _publication_path_error(rel, parts, ticket, workspace=True)
    if issue:
        return failure(*issue)
    target = root.joinpath(*parts)
    try:
        if any(p.is_symlink() or p.is_junction() for p in target.parents if p.is_relative_to(root)):
            return failure("linked_path", module_text("agent_common/store", "link_directory"))
        checked = target.stat(follow_symlinks=False)
        if stat.S_ISDIR(checked.st_mode):
            return failure("directory", module_text("agent_common/store", "is_directory"))
        if not _regular_file(target, checked):
            return failure("unsafe_file", module_text("agent_common/store", "not_file"))
        with target.open("rb") as source:
            if not _same_file(source, checked):
                return failure("source_changed", module_text("agent_common/store", "file_changed"))
            content = source.read()
            if not _same_file(source, checked):
                return failure("source_changed", module_text("agent_common/store", "file_changed"))
    except FileNotFoundError:
        return failure("missing_file", module_text("agent_common/store", "file_not_found"))
    except NotADirectoryError:
        return failure("not_directory", module_text("agent_common/store", "not_directory"))
    except PermissionError:
        return failure("permission_denied", module_text("agent_common/store", "permission_denied"))
    except OSError:
        return failure("read_failed", module_text("agent_common/store", "read_error"))
    return dict(content=base64.b64encode(content).decode("ascii"))


def _read_location(ctx, payload):
    _guard(ctx, payload["module"], payload["path"])
    path = _p(payload["module"], payload["path"], ctx.data_root)
    revision = payload.get("revision")
    try:
        if payload["module"] == "agent/artifacts":
            root = _dir_of(payload["module"], ctx.data_root)
            _archive_read.public_path(root, path)
            if revision is not None and not _branch.active.get():
                return _archive_read.attachment_path(root, path, revision)
        if revision is not None:
            raise ValueError(module_text("agent_common/store", "invalid_attachment"))
    except (ValueError, OSError) as exc:
        raise ctx.ApiError(module_text("agent_common/store", "invalid_attachment"),
                           code="invalid_attachment", status=400) from exc
    return path


def _route_read_page(ctx, payload):
    path = _read_location(ctx, payload)
    space = _branch.active.get()
    if space and payload["module"] == "agent/artifacts" and not path.exists() and any(
            path.as_posix().endswith("/" + item["path"]) for item in space.inventory or []):
        raise ctx.ApiError(module_text("agent_common/store", "missing_checkpoint_file"),
                           code="missing_snapshot_bytes", status=409)
    try:
        return _archive_read.read_page(path, payload.get("offset") or 0, payload.get("limit"),
                                       payload["max_bytes"], payload.get("keyword"),
                                       origin=payload["path"], revision=payload.get("revision"),
                                       archive=_log_codec.archive(payload["module"], payload["path"]))
    except ValueError as exc:
        raise ctx.ApiError(str(exc), code="invalid_page", status=400) from exc
    except OSError as exc:
        raise ctx.ApiError(exc.strerror or str(exc), code="file_read", status=409) from exc


def _route_read_bytes(ctx, payload):
    import base64
    path = _read_location(ctx, payload)
    raw = _archive_read.read_bytes_resolved(ctx, path, origin=payload["path"], revision=payload.get("revision"),
                                            bounded=True)
    if raw is not None and _log_codec.archive(payload["module"], payload["path"]):
        raw = _log_codec.unpack(raw).encode()
    if raw is None:
        return {"value": "", "hex": "", "size": 0, "exists": False}
    return {"value": base64.b64encode(raw).decode(), "hex": raw.hex(),
            "size": len(raw), "exists": True}


def _route_write_bytes(ctx, payload):
    """二进制写入：给 hex 就按 hex，给 value 就按 base64。"""
    import base64
    _guard(ctx, payload.get("module"), payload.get("path"))
    path = _p(payload.get("module"), payload.get("path"), ctx.data_root)
    if payload.get("hex") is not None:
        raw = bytes.fromhex(str(payload.get("hex") or ""))
    else:
        raw = base64.b64decode(str(payload.get("value") or ""))
    space = _branch.active.get()
    if space and payload["module"] == "agent/artifacts":
        space.check_capture(raw)
    _files.write_bytes_atomic(path, raw)
    if space and payload["module"] == "agent/artifacts":
        space.capture(payload["path"], raw)
    return {"written": True, "path": str(path), "bytes": len(raw)}


def _private_workspace_root(ctx, ws):
    """Only a private ticket or branch may supply an execution directory."""
    ticket = ws.get("ticket")
    if (ws.get("mode") not in ("default", "checkpoint") or not ticket or not ws.get("cwd_allowed")
            or not ws.get("cwd") or Path(ticket).name != ticket):
        return None
    if ws["mode"] == "checkpoint":
        root = Path(ws["root"])
    else:
        base = Path(ws["dirs"]["tickets"]).absolute()
        project = ws["project"]
        private = TicketRecords(ctx.cfg).directory(project["id"] if isinstance(project, dict) else project, ticket)
        if base.name != ticket or base != _p("agent/tickets", private, ctx.data_root).absolute():
            return None
        root = base / "workspace"
    if Path(ws["cwd"]) != root or not root.is_absolute():
        return None
    if root.is_symlink() or root.is_junction() or root.resolve() != root:
        return None
    return root


_RESULTS_CWD = "hive://results"


def _route_workspace_excerpt(ctx, payload):
    """Validate or create a private UTF-8 copy. Never write to the publication store."""
    unavailable = dict(state="unavailable")
    ticket, project, digest = payload["ticket"], payload["project"], payload["digest"]
    try:
        rel = workspace_excerpt_path(digest)
        if not rel:
            return unavailable
        ws = ctx.api.call("projects.workspace", dict(id=project, ticket=ticket, cwd=_RESULTS_CWD), caller=None)
        if not ws.get("ok") or ws.get("ticket") != ticket or ws["project"]["id"] != project:
            return unavailable
        root = _private_workspace_root(ctx, ws)
        if root is None:
            return unavailable
        path = root / rel
        folder = path.parent
        if folder.is_symlink() or folder.is_junction() or folder.resolve() != folder:
            return unavailable
        try:
            info = path.stat(follow_symlinks=False)
        except FileNotFoundError:
            if payload.get("text") is None:
                return dict(state="missing")
            data = payload["text"].encode("utf-8")
            if hashlib.sha256(data).hexdigest() != digest:
                return unavailable
            folder.mkdir(parents=True, exist_ok=True)
            if folder.is_junction() or folder.resolve(strict=True) != folder:
                return unavailable
            try:
                _files.create_bytes_atomic(path, data)
            except FileExistsError:
                pass
            info = path.stat(follow_symlinks=False)
        if not _regular_file(path, info):
            return unavailable
        with path.open("rb") as source:
            if (_same_file(source, info) and hashlib.file_digest(source, "sha256").hexdigest() == digest
                    and _same_file(source, info)):
                return dict(state="ready", path=rel)
    except (OSError, ValueError):
        return unavailable
    return unavailable


def _workspace_snapshot(ctx, ws):
    """A bounded observation at return time, independent of published revisions."""
    scope = {"checkpoint": "checkpoint", "default": "private", "root": "project"}.get(ws.get("mode"), "unknown")
    report = dict(scope=scope, state="unavailable", files=[])
    try:
        root = _private_workspace_root(ctx, ws)
        if root is None:
            return report
        if not root.exists():
            return dict(report, state="absent")
        if not root.is_dir():
            return report
    except OSError:
        return report
    remaining = policy.storage.workspace_snapshot_entries
    budget = policy.storage.workspace_snapshot_digest_bytes
    report["state"] = "complete"
    stack = [root]
    while stack:
        folder = stack.pop()
        try:
            if folder.resolve(strict=True) != folder or folder.is_junction():
                report["state"] = "partial"
                continue
            with os.scandir(folder) as entries:
                for entry in entries:
                    if (folder == root and Path(entry.path) == root / WORKSPACE_EXCERPTS
                            and entry.is_dir(follow_symlinks=False)):
                        continue
                    if not remaining:
                        return dict(report, state="partial")
                    remaining -= 1
                    path = Path(entry.path)
                    if not os.fsencode(entry.name).decode(errors="replace") == entry.name:
                        report["state"] = "partial"
                        continue
                    if entry.is_symlink() or path.is_junction():
                        continue
                    # Windows DirEntry omits the link count needed for identity checks.
                    info = path.stat(follow_symlinks=False)
                    if stat.S_ISDIR(info.st_mode):
                        stack.append(path)
                    elif _regular_file(path, info):
                        row = dict(path=path.relative_to(root).as_posix(), size=info.st_size)
                        report["files"].append(row)
                        if info.st_size <= budget:
                            budget -= info.st_size
                            with path.open("rb") as source:
                                if _same_file(source, info):
                                    data = source.read(info.st_size)
                                    if len(data) == info.st_size and _same_file(source, info):
                                        row["sha256"] = hashlib.sha256(data).hexdigest()
                                        continue
                            report["state"] = "partial"
        except OSError:
            report["state"] = "partial"
    report["files"].sort(key=lambda row: row["path"])
    return report


def _route_workspace(ctx, payload):
    """只读：解析项目工作区（含 ticket 子目录）各层绝对目录并做越界校验；不写盘。"""
    space = _branch.active.get()
    results = payload.get("cwd") == _RESULTS_CWD
    project_root = payload.get("root")
    if results:
        ticket = payload.get("ticket")
        if not ticket or _isolate._seg(ticket) != ticket or Path(ticket).name != ticket:
            return dict(ok=False, code="invalid_ticket", error=module_text("agent_common/store", "results_ticket"))
        payload = dict(payload, root="", cwd="")
    workspace = (space.resolve(payload) if space else
                 _isolate.resolve_workspace(payload, lambda module: _dir_of(module, ctx.data_root), cfg=ctx.cfg))
    if results and workspace.get("ok"):
        private = _private_workspace_root(ctx, workspace)
        if private is None:
            return dict(ok=False, code="escape", error=module_text("agent_common/store", "workspace_link"))
        if project_root and not space:
            shared = Path(project_root).resolve()
            if private.is_relative_to(shared) or shared.is_relative_to(private):
                return dict(ok=False, code="escape", error=module_text("agent_common/store", "results_overlap"))
            # Keep the project's process isolation, mounting only this ticket's workspace.
            workspace["sandbox"] = _isolate._sandbox_info(private, {}, "", private)
    if payload.get("snapshot") and workspace.get("ok"):
        workspace["snapshot"] = _workspace_snapshot(ctx, workspace)
    return workspace


ROUTES = {
    "store.checkpoint_available": _route_checkpoint_available,
    "store.id": _route_id, "store.next_seq": _route_next_seq, "store.exists": _route_exists,
    "store.read_heads": _route_read_heads,
    "store.read": _route_read, "store.write": _route_write, "store.update": _route_update,
    "store.cas": _route_cas, "store.remove": _route_remove, "store.glob": _route_glob,
    "store.walk": _route_walk, "store.walk_text": _route_walk_text,
    "store.read_text": _route_read_text, "store.write_text": _route_write_text,
    "store.write_workspace_text": _route_write_workspace_text,
    "store.remove_dir": _route_remove_dir, "store.read_page": _route_read_page,
    "store.read_bytes": _route_read_bytes, "store.ticket_output": _route_ticket_output,
    "store.write_bytes": _route_write_bytes, "store.workspace": _route_workspace,
    "store.workspace_excerpt": _route_workspace_excerpt,
}


def setup(ctx):
    # 数据根在装配时定死：同一进程里可能同时装多份（测试/迁移），或旧实例的后台线程
    # 还在写，若每次现读环境变量，后起的根会把前面的写入劫持走。
    if getattr(ctx, "data_root", None) is None:
        # 只认显式外部数据根（部署/测试暂存）；没有就用自己的 data/ 目录，
        # 不能拿项目根当数据根（那样 agent/web 之类会指到不存在的位置）。
        root = os.environ.get("AI_NEW_DATA")
        ctx.data_root = Path(root) if root else None
    from . import _remote
    remote = _remote.enabled()
    if remote:
        token = (os.environ.get("AI_NEW_STORE_TOKEN")
                 or (ctx.cfg.get("server") or {}).get("token") or "")
        client = _remote.Client(ctx, os.environ["AI_NEW_STORE_URL"], token)
        ctx.storage = _remote.RemoteStorage(ctx, client, Storage(ctx))
        ctx.node_rpc = None
    else:
        ctx.storage = Storage(ctx)
        ctx.node_rpc = lambda route, payload: _remote.server_call(ctx, route, payload)
    for name, handler in ROUTES.items():
        if remote:
            handler = lambda payload, _name=name: _remote.proxy_route(_name, ctx.storage, ctx, payload)
        ctx.api.register(name, handler, module="store", internal=True)
    return True
