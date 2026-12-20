"""存储面板：挂在 ctx.storage 上的能力。



只提供两样东西，都不带业务含义：

1. `own(anchor)`：某个模块**自己的**数据目录。数据跟着模块走，语义由拥有它的模块定义

   （ops 的 data 是日志，library 的 data 是岗位库…），不存在全系统共用的 data 桶。

2. 文本读写、目录、safe_id；JSON 问 codec、时间问 clock（存储不懂格式、也不带表）。



部署时可以整体搬走：`AI_NEW_DATA` 指向新根，布局镜像 modules/（<根>/<组>/<模块>/）。

"数据在哪"因此是部署问题，不是每个模块各自拍脑袋的问题。

"""

from __future__ import annotations



import hashlib
import itertools

import os

from pathlib import Path



from . import _files
from . import _isolate
from . import _docpath
from . import _doclock
from . import _xlock
from . import _archive_read
from . import _revision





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



    部署覆盖时按"模块相对 modules 的路径"镜像，所以 agent_common/store、agent/knowledge、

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



    def dir(self, rel=""):

        path = self.root / rel if rel else self.root

        path.mkdir(parents=True, exist_ok=True)

        return path



    def path(self, rel):

        path = self.root / rel

        path.parent.mkdir(parents=True, exist_ok=True)

        return path



    def json_read(self, rel, default=None):

        """解析不是存储的事：读字节归我，认格式归 codec。"""

        text = self.read_text(rel)
        if text is None:

            return default

        out = self.ctx.codec.json_decode(text)

        return out["value"] if out.get("ok") else default



    def json_write(self, rel, obj):

        out = self.ctx.codec.json_encode(obj)

        if not out.get("ok"):

            raise ValueError("JSON 编码失败: %s" % out.get("error"))

        return _files.write_text_atomic(self.root / rel, out["text"] + "\n")


    def yaml_read(self, rel, default=None):

        """解析不是存储的事：读字节归我，认格式归 codec（YAML）。"""

        if not (self.root / rel).is_file():

            return default

        out = self.ctx.codec.yaml_decode(self.read_text(rel))

        return out["value"] if out.get("ok") else default


    def yaml_write(self, rel, obj):

        out = self.ctx.codec.yaml_encode(obj)

        if not out.get("ok"):

            raise ValueError("YAML 编码失败: %s" % out.get("error"))

        return _files.write_text_atomic(self.root / rel, out["text"] + "\n")



    def read_text(self, rel):

        return _archive_read.read_text_resolved(self.ctx, self.root / rel)



    def write_text(self, rel, text):

        return _files.write_text(self.root / rel, text)



    def list_dir(self, rel=""):

        path = self.root / rel if rel else self.root

        if not path.is_dir():

            return []

        return sorted(item.name for item in path.iterdir())



    # ---- 判定与形状（都只回答"是什么"，不改状态） ----

    def exists(self, rel):

        return (self.root / rel).exists()



    def is_dir(self, rel):

        return (self.root / rel).is_dir()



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



    def glob(self, pattern):

        """相对路径匹配（posix 写法），返回排序后的相对路径。"""

        base = self.root

        return sorted(path.relative_to(base).as_posix()

                      for path in base.glob(pattern) if path.is_file())



    def walk(self, rel="", pattern="*"):

        """递归列出文件（相对路径）；目录不存在时返回空。"""

        base = self.root / rel if rel else self.root

        if not base.is_dir():

            return []

        return sorted(path.relative_to(base).as_posix()

                      for path in base.rglob(pattern) if path.is_file())



    def dirs(self, rel=""):

        base = self.root / rel if rel else self.root

        if not base.is_dir():

            return []

        return sorted(item.name for item in base.iterdir() if item.is_dir())



    # ---- 二进制与追加 ----

    def read_bytes(self, rel):

        return _archive_read.read_bytes_resolved(self.ctx, self.root / rel)



    def write_bytes(self, rel, data):

        return _files.write_bytes(self.root / rel, data)



    @staticmethod
    def _meta_rel(rel):
        """文档侧车元数据路径：``<doc>.meta.yaml``。"""
        if rel.endswith(".md"):
            return rel[:-3] + ".meta.yaml"
        return rel + ".meta.yaml"

    def _lock_path(self, rel):
        lock_dir = self.root / ".locks"
        lock_dir.mkdir(parents=True, exist_ok=True)
        return lock_dir / (_files.safe_id(rel) + ".lock")

    def write_text_locked(self, rel, text):
        """覆盖写：跨进程锁 → 进程内锁 → 原子改名。"""
        real = (self.root / rel).resolve(strict=False)
        with _xlock.lock_file(str(self._lock_path(rel))):
            with _doclock.locked(real):
                return _files.write_text_atomic(real, text)

    def append_text_locked(self, rel, text):
        """追加写：跨进程锁 → 进程内锁 → 读全量 + 原子改名。"""
        real = (self.root / rel).resolve(strict=False)
        with _xlock.lock_file(str(self._lock_path(rel))):
            with _doclock.locked(real):
                return _files.append_text_atomic(real, text)

    def revision(self, rel, mode, text, author, token, now=None, force=False):
        """加锁临界区内做「读元数据 → 令牌校验 → 落正文 → 记修订历史」。

        语义：
        - 新建文档：令牌 None/0 放行；令牌 >0 视为冲突（服务端无该版本），不落盘。
        - 已存在文档：缺令牌 → 409 token_required；令牌不符 → 409 conflict；
          force=True 跳过比对，仍落盘并记修订，历史条目标 forced。
        冲突一律不落正文、不静默覆盖。
        """
        real = (self.root / rel).resolve(strict=False)
        meta_rel = self._meta_rel(rel)
        with _xlock.lock_file(str(self._lock_path(rel))):
            with _doclock.locked(real):
                old = self.yaml_read(meta_rel, default=None)
                is_new = old is None
                if is_new:
                    meta = _revision.init_meta(author, now, text)
                    if not force and _revision.token_int(token) > 0:
                        return {"ok": False, "code": "conflict", "status": 409,
                                "current_version": 0, "current_author": "",
                                "current_updated": "", "token": token}
                else:
                    meta = old
                    if force:
                        pass
                    elif token is None or token == "":
                        return {"ok": False, "code": "token_required", "status": 409,
                                "current_version": meta.get("version", 0),
                                "current_author": meta.get("author", ""),
                                "current_updated": meta.get("updated", ""),
                                "token": None}
                    else:
                        chk = _revision.check(meta, token)
                        if not chk["ok"]:
                            return {"ok": False, "code": "conflict", "status": 409,
                                    "current_version": chk["current_version"],
                                    "current_author": chk["current_author"],
                                    "current_updated": meta.get("updated", ""),
                                    "token": token}
                if mode == "append":
                    _files.append_text_atomic(real, text)
                else:
                    _files.write_text_atomic(real, text)
                new = meta if is_new else _revision.bump(meta, author, now, text, forced=force)
                self.yaml_write(meta_rel, new)
                return {"ok": True, "version": new["version"], "author": new["author"],
                        "updated": new["updated"], "chars": new["chars"],
                        "history": new["history"]}



    # ---- 删除 ----

    def remove(self, rel, recursive=False):

        path = self.root / rel

        if not path.exists():

            return False

        if path.is_dir():

            if not recursive:

                raise ValueError("目录删除必须显式 recursive: %s" % rel)

            _files.remove_tree(path)

        else:

            path.unlink()

        return True





class Storage:

    def __init__(self, ctx):

        self.ctx = ctx
        self._counters = {}

    def vectors(self, module, collection, identity, dimensions):
        from ._vectors import VectorIndex
        _guard(self.ctx, module, "vectors")
        root = _dir_of(module, self.ctx.data_root) / "vectors"
        return VectorIndex(root, collection, identity, dimensions)

    def history_inventory(self, owners, rows, detached, tickets):
        import re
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
        legacy = {f.stem for f in (root / "context").glob("*.json")}
        counts = dict(memory_indexes=0, memory_passages=0, orphan_memory=0, unreadable_indexes=0,
                      orphan_journals=sum(path.stem not in journals for path in (root / "journals").glob("*.sqlite3")),
                      orphan_archives=sum(f.is_dir() and f.name not in journals for f in (root / "context").glob("*")),
                      orphan_wire=len(plan["wire"]), detached_archives=len(plan["sessions/archive"]),
                      legacy_sources=len(legacy))
        if legacy:
            legacy.difference_update(self._source_digests(retained + tickets, legacy_only=True))
            for row in retained:
                if row.get("unknown_history"):
                    legacy.difference_update(re.findall("[0-9a-f]{64}", row["unknown_history"]))
        plan["context"] = sorted(name + ".json" for name in legacy if re.fullmatch("[0-9a-f]{64}", name))
        counts["unused_legacy"] = len(plan["context"])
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

    def remove_unowned_history(self, plan):
        import shutil
        root = _dir_of("agent/logs", self.ctx.data_root).resolve(strict=True)
        targets = []
        for parent in ("wire", "sessions/archive", "context"):
            base = root / parent
            for name in plan[parent]:
                path = base / name
                if (not name or name in (".", "..") or path.name != name or path.parent != base
                        or not path.is_relative_to(root) or path.is_symlink() or path.is_junction()
                        or path.resolve(strict=True) != path or path.is_file() != (parent == "context")):
                    raise ValueError("History location changed. Review storage again.")
                targets.append(path)
        for path in targets:
            if path.is_file():
                path.unlink()
            else:
                shutil.rmtree(path)

    def _source_digests(self, heads, *, legacy_only=False):
        import json
        import re
        import sqlite3
        from contextlib import closing

        pattern = re.compile(r'"digest"\s*:\s*"([0-9a-f]{64})"')

        def references(body):
            if not legacy_only or '"archive_id"' not in body:
                yield from pattern.findall(body)
                return
            pending = [json.loads(body)]
            while pending:
                value = pending.pop()
                if isinstance(value, list):
                    pending.extend(value)
                elif isinstance(value, dict):
                    if not value.get("archive_id") and isinstance(value.get("digest"), str):
                        yield value["digest"]
                    pending.extend(value.values())

        for row in heads:
            yield from references(json.dumps(row, ensure_ascii=False))
            if row.get("journal"):
                path = self.journal("agent/logs", row["journal"]).path
                if not path.is_file():
                    raise ValueError("Missing journal. Cannot establish archive ownership.")
                with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
                    for (body,) in db.execute("SELECT body FROM rows WHERE instr(body, 'digest') > 0"):
                        yield from references(body)

    def unused_sources(self, removed, retained):
        root = _dir_of("agent/logs", self.ctx.data_root)
        if not any((root / "context").glob("*.json")):
            return set()
        candidates = set(self._source_digests(removed))
        candidates = {key for key in candidates if (root / "context" / (key + ".json")).is_file()}
        if candidates:
            candidates.difference_update(self._source_digests(retained))
        return candidates

    def erase_session_indexes(self, project, ticket, sid, ref):
        from ._vectors import remove_memory
        root = _dir_of("agent/logs", self.ctx.data_root)
        remove_memory(root / "vectors" / "memory", [project, ticket, sid])
        if ref:
            import shutil
            path = self.journal("agent/logs", ref).path
            directory = root / "context" / path.stem
            if directory.exists():
                shutil.rmtree(directory)
            for suffix in ("-shm", "-wal", "-journal", ""):
                path.with_name(path.name + suffix).unlink(missing_ok=True)

    def journal(self, module, ref=None):
        from ._journal import Journal
        _guard(self.ctx, module, "journals")
        return Journal(_dir_of(module, self.ctx.data_root) / "journals", ref)

    def publish(self, module, path, journal, expected, head, changes):
        _guard(self.ctx, module, path)
        target = _p(module, path, self.ctx.data_root)
        _files.ensure_dir(target.parent)
        return journal.publish(self.ctx, target, expected, head, changes)

    def claim(self, module, key, *, inspecting=False):
        """Scope ownership to the storage root shared by readers and writers."""
        _guard(self.ctx, module, "claims")
        directory = _dir_of(module, self.ctx.data_root) / ".locks" / "claims"
        directory.mkdir(parents=True, exist_ok=True)
        name = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return _xlock.claim(directory / name, inspecting=inspecting)


    def next_seq(self, bucket, baseline):
        """AtomicAdd 发号：按桶返回单调递增序号。

        首次建桶以磁盘最大号 baseline 为起点；之后由 itertools.count 原子自增，
        GIL 内单次 next() 完成，多线程不会取到重复值。计数器是进程内状态，
        基线从磁盘恢复，重启不重号。
        """
        counter = self._counters.get(bucket)
        if counter is None:
            candidate = itertools.count(start=int(baseline or 0) + 1)
            counter = self._counters.setdefault(bucket, candidate)
        return next(counter)



    def own(self, anchor):

        """某个模块自己的数据目录（调用方传自己的 __file__）。"""

        return ModuleData(module_data(anchor, self.ctx.data_root), self.ctx)


    def repo_text(self, rel):

        """读仓库内只读文本：只放行源码与 docs/code 镜像，拒绝越界路径。

        文件系统只归 store；其它模块不碰 pathlib，拿到的是文本或空串。
        """

        clean = str(rel or "").strip().replace("\\", "/")

        if not clean or clean.startswith("/") or ".." in clean.split("/"):
            return ""

        root = _files.modules_root().parent.parent

        target = (root / clean).resolve()

        if root.resolve() not in target.parents:

            return ""

        return _files.read_text(target) if target.is_file() else ""



    def path(self, key, default):

        """配置里的部署路径（TLS 证书这类），不是模块数据。"""

        raw = self.ctx.cfg.get(key, default)

        path = Path(str(raw))

        return path if path.is_absolute() else Path(self.ctx.root) / path



    def safe_id(self, text):

        return _files.safe_id(text)



    def now_iso(self):

        """现在几点了不是存储的事：时间归 clock。"""

        return self.ctx.clock.now()["iso"]





# ---------------------------------------------------------------- 按模块定位的数据路由
def _dir_of(module, root=None):
    """`agent/knowledge` 这种模块名 → 它的数据目录（部署搬根时跟着走）。

    源码树里数据在 `<module>/data/`；外部镜像根（AI_NEW_DATA）按
    `<root>/<group>/<module>/...` 平铺，不再多一层 data。
    """
    module = (module or "").strip("/").replace("\\", "/")
    external = str(root) if root is not None else os.environ.get("AI_NEW_DATA")
    rel = Path(*module.split("/")) if module else Path()
    if external:
        return Path(external) / rel
    return _files.modules_root() / rel / "data"


def _p(module, path, root=None):
    return _dir_of(module, root) / str(path or "")


def _guard(ctx, module, rel):
    """路径边界闸：越界/注入片段直接抛结构化 ApiError，不放行进文件 IO。"""
    g = _docpath.guard(module, rel)
    if not g["ok"]:
        raise ctx.ApiError(g["error"], code=g["code"], status=400)
    return g


def _guard_pattern(ctx, pattern):
    """通配模式边界闸：pattern 越界/注入直接 400，不放行给 rglob/glob。"""
    g = _docpath.guard_pattern(pattern)
    if not g["ok"]:
        raise ctx.ApiError(g["error"], code=g["code"], status=400)
    return g["pattern"]


def _route_id(payload):
    return {"id": _files.safe_id(str(payload.get("value") or ""))}


def _route_next_seq(ctx, payload):
    return {"seq": ctx.storage.next_seq(payload.get("bucket"), payload.get("baseline"))}


def _route_exists(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("path"))
    return {"exists": _p(payload.get("module"), payload.get("path"), ctx.data_root).exists()}


def _route_read(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("path"))
    path = _p(payload.get("module"), payload.get("path"), ctx.data_root)
    fallback = payload.get("fallback")
    text = _archive_read.read_text_resolved(ctx, path)
    if text is None:
        return {"value": fallback, "exists": False}
    out = ctx.codec.yaml_decode(text)
    if not out.get("ok"):
        return {"value": fallback, "exists": True, "bad": True}
    return {"value": out["value"], "exists": True}


def _route_cas(ctx, payload):
    """比较并交换 JSON/YAML 记录：跨进程锁内比对当前值，只有仍等于 expected 才落盘。

    ``expected`` 缺省表示无条件写；传 ``None`` 表示"期望文件不存在"。冲突返回
    ``conflict=True`` 与当前值，调用方重读后重算，不静默覆盖。这是协调状态
    （节点注册表/租约）的原子提交原语，不承载业务字段。
    """
    _guard(ctx, payload.get("module"), payload.get("path"))
    path = _p(payload.get("module"), payload.get("path"), ctx.data_root)
    _files.ensure_dir(path.parent)
    expected_provided = "expected" in payload
    expected = payload.get("expected")
    with _xlock.lock_file(str(path) + ".cas.lock"):
        old_text = _files.read_text(path) if path.exists() else None
        if old_text is None:
            old = None
        else:
            dec = ctx.codec.yaml_decode(old_text)
            if not dec.get("ok"):
                return {"ok": False, "code": "decode_error",
                        "conflict": False, "current": None}
            old = dec.get("value")
        if (expected_provided and old != expected
                and not (old is None and payload.get("create"))):
            return {"ok": False, "code": "conflict", "conflict": True,
                    "current": old}
        enc = ctx.codec.yaml_encode(payload.get("value"))
        if not enc.get("ok"):
            raise ValueError("YAML 编码失败: %s" % enc.get("error"))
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


def _route_write(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("path"))
    path = _p(payload.get("module"), payload.get("path"), ctx.data_root)
    fields = [str(x) for x in (payload.get("merge_lists") or []) if x]
    value = payload.get("value")
    # 记录档的身份字段是整档的最低不变量：局部记录被误写进台账文件后，
    # 所有下游都会把它当合法记录，最后表现为一张全 null 的空白卡。
    if path.name == "ticket.yaml" and "tickets" in path.parts:
        if not isinstance(value, dict) or not value.get("id"):
            return {"ok": False, "code": "ticket_identity_missing"}
    if fields:
        # 锁内读旧档再合并：锁外读会留出“读完到写回”的窗口，合并照样丢数据。
        _files.ensure_dir(path.parent)
        with _xlock.lock_file(str(path) + ".cas.lock"):
            old_text = _files.read_text(path) if path.exists() else None
            old = None
            if old_text is not None:
                dec = ctx.codec.yaml_decode(old_text)
                if not dec.get("ok"):
                    return {"ok": False, "code": "decode_error"}
                old = dec.get("value")
            value = _merge_lists(old, value, fields)
            out = ctx.codec.yaml_encode(value)
            if not out.get("ok"):
                raise ValueError("YAML 编码失败: %s" % out.get("error"))
            _files.write_text_atomic(path, out["text"])
        return {"written": True, "path": str(path), "merge_lists": fields}

    out = ctx.codec.yaml_encode(value)
    if not out.get("ok"):
        raise ValueError("YAML 编码失败: %s" % out.get("error"))
    _files.write_text_atomic(path, out["text"])
    return {"written": True, "path": str(path)}


def _route_update(ctx, payload):
    """锁内读改写的原子提交：按当前盘上记录调纯函数，算完立即落盘。

    读与写在同一个锁里，中间不会插进别人的整档覆盖；调用方给的是变更意图，
    不是自己手里的旧快照。纯函数不得读盘或再取锁，避免锁内嵌套。
    """
    _guard(ctx, payload.get("module"), payload.get("path"))
    fn = str(payload.get("fn") or "")
    if not fn:
        return {"ok": False, "code": "missing_fn"}
    path = _p(payload.get("module"), payload.get("path"), ctx.data_root)
    _files.ensure_dir(path.parent)
    with _xlock.lock_file(str(path) + ".cas.lock"):
        old_text = _files.read_text(path) if path.exists() else None
        if old_text is None and not payload.get("create"):
            return {"ok": False, "code": "not_found"}
        dec = ctx.codec.yaml_decode(old_text) if old_text is not None else {"ok": True, "value": None}
        if not dec.get("ok"):
            return {"ok": False, "code": "decode_error"}
        args = dict(payload.get("args") or {})
        args["rec"] = dec.get("value")
        result = ctx.api.call(fn, args, caller=None)
        if isinstance(result, dict) and result.get("ok") is False:
            return result
        out = ctx.codec.yaml_encode(result)
        if not out.get("ok"):
            raise ValueError("YAML 编码失败: %s" % out.get("error"))
        _files.write_text_atomic(path, out["text"])
    return {"ok": True, "written": True, "path": str(path), "value": result}

def _route_remove(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("path"))
    path = _p(payload.get("module"), payload.get("path"), ctx.data_root)
    if path.is_file():
        path.unlink()
        return {"removed": True}
    return {"removed": False}


def _route_glob(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("root"))
    base = _p(payload.get("module"), payload.get("root"), ctx.data_root)
    if not base.is_dir():
        return {"items": []}
    pattern = _guard_pattern(ctx, payload.get("pattern") or "*")
    # pathlib 的 `**` 只跨目录段、不返回叶子文件；以 `**` 结尾的递归模式补一层文件通配，
    # 否则 `projects/**` 这类断言/清理会漏掉目录下的文件。
    if pattern == "**" or pattern.endswith("/**"):
        pattern = pattern + "/*"
    rows = sorted((i.relative_to(base).as_posix(), i.stat().st_size)
                  for i in base.glob(pattern) if i.is_file())
    items = [r[0] for r in rows]
    # 契约同时声明 items/paths/sizes：老消费方读 items，知识列表读 paths 与 sizes。
    return {"items": items, "paths": items, "sizes": dict(rows)}


def _route_walk(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("root"))
    base = _p(payload.get("module"), payload.get("root"), ctx.data_root)
    if not base.is_dir():
        return {"rows": []}
    rows = []
    pattern = _guard_pattern(ctx, payload.get("pattern") or "*/**/*")
    for item in sorted(base.rglob(pattern)):
        if not item.is_file():
            continue
        out = ctx.codec.yaml_decode(item.read_text(encoding="utf-8"))
        if out.get("ok"):
            rows.append(out["value"])
    return {"rows": rows}

def _route_walk_text(ctx, payload):
    """整树取文本：返回 [{path, text}]，给知识检索/注入这类按原文匹配的场景。

    与 walk（把文件当 YAML 记录解析）分开：文本类知识不做 YAML 反序列化。
    """
    _guard(ctx, payload.get("module"), payload.get("root"))
    base = _p(payload.get("module"), payload.get("root"), ctx.data_root)
    if not base.is_dir():
        return {"rows": []}
    pattern = _guard_pattern(ctx, payload.get("pattern") or "**/*.md")
    rows = []
    for item in sorted(base.rglob(pattern)):
        if not item.is_file():
            continue
        if payload.get("metadata_only"):
            if item.resolve().is_relative_to(base.resolve()) and not item.is_symlink():
                rows.append((item.relative_to(base).as_posix(), item.stat().st_size))
            continue
        rows.append({"path": item.relative_to(base).as_posix(),
                     "text": item.read_text(encoding="utf-8", errors="replace")})
    return {"rows": rows}

def _route_read_text(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("path"))
    path = _p(payload.get("module"), payload.get("path"), ctx.data_root)
    text = _archive_read.read_text_resolved(ctx, path)
    if text is None:
        return {"value": payload.get("fallback") or "", "exists": False}
    return {"value": text, "exists": True}


def _route_write_text(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("path"))
    md = ModuleData(_dir_of(payload.get("module"), ctx.data_root), ctx)
    md.write_text_locked(payload.get("path"), str(payload.get("text") or ""))
    return {"written": True, "path": str(_p(payload.get("module"), payload.get("path"), ctx.data_root))}


def _route_write_workspace_text(ctx, payload):
    """写项目工作区文本：ticket 会话落 <root>/tickets/<id>/<path>，并镜像到 artifacts 模块。

    artifacts 模块的读写仍是既有入口；root 项目额外把同一份内容镜像过去，保证
    artifact_read 与 shell 看到的是同一份证据，而不是一个空壳。
    """
    pid = str(payload.get("project") or "").strip()
    tid = str(payload.get("ticket") or "").strip()
    rel = str(payload.get("path") or "").replace("\\", "/").lstrip("/")
    text = str(payload.get("text") or "")
    if not pid or not rel:
        return {"ok": False, "code": "missing_scope"}
    ws = ctx.api.call("projects.workspace", {"id": pid, "ticket": tid}, caller=None)
    if not ws.get("ok"):
        return {"ok": False, "code": ws.get("code") or "workspace_unavailable",
                "error": ws.get("error") or ""}
    if ws.get("mode") != "root":
        # 旧项目没有 root：证据仍落 artifacts 模块，保持既有读法。
        mp = payload.get("module_path") or ("projects/%s/tickets/%s/%s" % (pid, tid, rel))
        return _route_write_text(ctx, {"module": "agent/artifacts", "path": mp, "text": text})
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
    _files.write_text_atomic(target, text)
    # 镜像到 artifacts 模块：artifacts-read 仍按模块根读，不镜像就是空正文。
    mp = payload.get("module_path") or ("projects/%s/tickets/%s/%s" % (pid, tid, rel))
    _route_write_text(ctx, {"module": "agent/artifacts", "path": mp, "text": text})
    return {"ok": True, "written": True, "path": str(target)}


def _route_append_text(ctx, payload):
    _guard(ctx, payload.get("module"), payload.get("path"))
    md = ModuleData(_dir_of(payload.get("module"), ctx.data_root), ctx)
    md.append_text_locked(payload.get("path"), str(payload.get("text") or ""))
    return {"appended": True}


def _route_doc_revision(ctx, payload):
    """文档修订闭环：加锁校验令牌 → 落正文 → 记历史；冲突回 409，不覆盖。"""
    _guard(ctx, payload.get("module"), payload.get("path"))
    md = ModuleData(_dir_of(payload.get("module"), ctx.data_root), ctx)
    now = ctx.api.call("clock.now", {}, caller=None).get("iso")
    return md.revision(
        payload.get("path"), payload.get("mode") or "overwrite",
        str(payload.get("text") or ""), str(payload.get("author") or ""),
        payload.get("version"), now, force=bool(payload.get("force")))


def _route_remove_dir(ctx, payload):
    import shutil
    _guard(ctx, payload.get("module"), payload.get("path"))
    path = _p(payload.get("module"), payload.get("path"), ctx.data_root)
    if path.is_dir():
        shutil.rmtree(path)
        return {"removed": True}
    return {"removed": False}


def _route_ticket_output(ctx, payload):
    import base64
    ws = ctx.api.call("projects.workspace", dict(id=payload["project"], ticket=payload["ticket"]), caller=None)
    if not ws.get("ok") or not payload["ticket"]:
        return dict(ok=False, error="No ticket workspace is available.")
    base = Path(ws["dirs"]["tickets"])
    folder = base / "outbox"
    if base.is_symlink() or folder.is_symlink() or folder.resolve() != base.resolve() / "outbox":
        return dict(ok=False, error="The output directory cannot be a link.")
    if "path" not in payload:
        return dict(directory=("tickets/" + payload["ticket"] + "/outbox") if ws.get("mode") == "root" else str(folder))
    rel = payload["path"]
    if (not isinstance(rel, str) or any(not x or x.startswith(".") for x in rel.split("/"))
            or any(c in rel for c in ("\\", ":", "\x00"))):
        return dict(ok=False, error="Use a non-hidden path relative to the ticket outbox, with forward slashes.")
    target = folder / rel
    if target.resolve() != folder.resolve() / rel or not target.is_file() or target.stat().st_nlink != 1:
        return dict(ok=False, error="No regular output file here. Create the directory and file first. Links are excluded.")
    return dict(content=base64.b64encode(target.read_bytes()).decode("ascii"))


def _route_read_bytes(ctx, payload):
    import base64
    _guard(ctx, payload.get("module"), payload.get("path"))
    path = _p(payload.get("module"), payload.get("path"), ctx.data_root)
    raw = _archive_read.read_bytes_resolved(ctx, path)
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
    _files.write_bytes_atomic(path, raw)
    return {"written": True, "path": str(path), "bytes": len(raw)}


def _route_workspace(ctx, payload):
    """只读：解析项目工作区（含 ticket 子目录）各层绝对目录并做越界校验；不写盘。"""
    return _isolate.resolve_workspace(payload)


def _route_resolve_doc(ctx, payload):
    """只读：校验文档相对路径落在模块数据根之内，返回 realpath；不写盘。"""
    return _docpath.resolve(payload.get("module"), payload.get("path"))


def _route_doc_lock_capability(ctx, payload):
    """文档锁档位上报：进程内锁具备，跨进程 OS 锁未落地，不冒充已支持。"""
    return _doclock.lock_capability()


def _route_archive(ctx, payload):
    """把给定模块的数据目录打成 zip，落在该模块自己的 exports 下。

    scripts 非空时按装配清单只打包列出的相对文件（ops-export：清单由装配给，
    不无条件全量打包模块目录）；缺省全量打包。清单路径越界/缺失显式结构化报错。
    """
    _guard(ctx, payload.get("module"), payload.get("name"))
    source = _dir_of(payload.get("module"), ctx.data_root)
    dest = _p(payload.get("module"), payload.get("name"), ctx.data_root)
    only = _archive_scripts(ctx, payload.get("scripts"), source)
    _files.pack(dest, [(source, str(payload.get("module") or ""))], only=only)
    if only is None:
        files = [p for p in source.rglob("*") if p.is_file()] if source.is_dir() else []
    else:
        files = [source / rel for rel in sorted(only) if (source / rel).is_file()]
    return {"archive": str(dest), "files": len(files)}


def _archive_scripts(ctx, scripts, source):
    """把 scripts 入参归一为相对 source 的 posix 路径集合；None 表示全量打包。

    支持字符串列表或 {path|name: ...} 字典列表；空列表视为未给清单（全量）。
    越界/空路径/清单文件缺失抛 ctx.ApiError，不放行给 zip 打包。
    """
    if not isinstance(scripts, list) or not scripts:
        return None
    source_resolved = source.resolve()
    only = set()
    for raw in scripts:
        if isinstance(raw, dict):
            rel = raw.get("path") or raw.get("name") or ""
        else:
            rel = raw
        rel = str(rel or "").replace("\\", "/").lstrip("/")
        if not rel:
            raise ctx.ApiError("非法 scripts 清单路径: %r" % (raw,),
                               code="invalid_script", status=400)
        if ".." in rel.split("/"):
            raise ctx.ApiError("scripts 路径越界: %s" % rel,
                               code="path_escape", status=400)
        target = (source / rel).resolve()
        try:
            target.relative_to(source_resolved)
        except ValueError:
            raise ctx.ApiError("scripts 路径越界: %s" % rel,
                               code="path_escape", status=400)
        if not target.is_file():
            raise ctx.ApiError("scripts 清单文件不存在: %s" % rel,
                               code="script_not_found", status=404)
        only.add(rel)
    return only

# store 是进程内原语，HTTP 一律不开放。
# 曾经的"HTTP 只读"是错的：store.read 能读任意数据根文件，把 config.get 用 internal
# 挡住的东西（server.token / llm.api_key / password_hash+salt）原样泄给匿名请求；
# store.walk_text 还能按 pattern 越出数据根读源码。控制台需要的数据一律经需求编排，
# 前端没有任何一处直调 /api/rpc/store/*。
_HTTP_INTERNAL = {
    "store.id", "store.next_seq", "store.exists",
    "store.read", "store.write", "store.update", "store.cas", "store.remove",
    "store.glob", "store.walk", "store.walk_text", "store.read_text",
    "store.write_text", "store.write_workspace_text", "store.append_text",
    "store.doc_revision", "store.remove_dir", "store.read_bytes",
    "store.write_bytes", "store.archive", "store.workspace", "store.ticket_output",
    "store.resolve_doc", "store.doc_lock_capability",
}


def setup(ctx):
    # 数据根在装配时定死：同一进程里可能同时装多份（测试/迁移），或旧实例的后台线程
    # 还在写，若每次现读环境变量，后起的根会把前面的写入劫持走。
    if getattr(ctx, "data_root", None) is None:
        # 只认显式外部数据根（部署/测试暂存）；没有就用自己的 data/ 目录，
        # 不能拿项目根当数据根（那样 agent/web 之类会指到不存在的位置）。
        root = os.environ.get("AI_NEW_DATA")
        ctx.data_root = Path(root) if root else None
    ctx.storage = Storage(ctx)
    for name, fn in [
        ("store.id", _route_id),
        ("store.next_seq", _route_next_seq),
        ("store.exists", _route_exists),
        ("store.read", _route_read),
        ("store.write", _route_write),
        ("store.update", _route_update),
        ("store.cas", _route_cas),
        ("store.remove", _route_remove),
        ("store.glob", _route_glob),
        ("store.walk", _route_walk),
        ("store.walk_text", _route_walk_text),
        ("store.read_text", _route_read_text),
        ("store.write_text", _route_write_text),
        ("store.write_workspace_text", _route_write_workspace_text),
        ("store.append_text", _route_append_text),
        ("store.doc_revision", _route_doc_revision),
        ("store.remove_dir", _route_remove_dir),
        ("store.read_bytes", _route_read_bytes),
        ("store.ticket_output", _route_ticket_output),
        ("store.write_bytes", _route_write_bytes),
        ("store.archive", _route_archive),
        ("store.workspace", _route_workspace),
        ("store.resolve_doc", _route_resolve_doc),
        ("store.doc_lock_capability", _route_doc_lock_capability),
    ]:
        # store 是进程内原语，HTTP 一律不开放（见 _HTTP_INTERNAL 注释）：
        # 读、写、遍历全部只给进程内调用，控制台的读写一律经需求编排。
        ctx.api.register(name, fn, module="store",
                         internal=name in _HTTP_INTERNAL)
    return True
