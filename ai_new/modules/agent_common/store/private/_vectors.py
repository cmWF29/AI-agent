"""Persistent exact cosine search with separate content and occurrence identities."""

from hive_policy import module_text, policy
from hashlib import sha256
import json
import math
import re
import sqlite3
import struct
import uuid
from copy import copy
from contextlib import closing, contextmanager, ExitStack

from . import _doclock, _xlock


# vec0 limits a single KNN query to 4096 neighbors. Search every partition
# to preserve historical full rankings, including ties across partitions.
PARTITION = policy.storage.vector_partition
CENTROID = "centroid:"


def _load_vectors(db):
    import sqlite_vec
    db.enable_load_extension(True)
    try:
        sqlite_vec.load(db)
    finally:
        db.enable_load_extension(False)


def merge_seed(path, payload):
    """Update the managed subset on release, under the caller's release lock."""
    if path.parent.name not in ("tools", "checklists"):
        return False
    header = b"SQLite format 3\0"
    with path.open("rb") as existing:
        if existing.read(len(header)) != header:
            return False
    with closing(sqlite3.connect(":memory:")) as source:
        source.deserialize(payload)
        _load_vectors(source)
        raw, = source.execute("SELECT identity FROM state").fetchone()
        _, collection, identity, dimensions = json.loads(raw)
        index = VectorIndex(path.parent.parent, collection, identity, dimensions)
        if (not identity or identity[0] != collection or path != index.path or raw != index.identity):
            raise ValueError(f"Release vector identity differs from {path.name}")
        managed = dict(source.execute("SELECT c.digest,v.embedding FROM content c LEFT JOIN vectors v ON v.rowid=c.id"))
        if not managed or any(not data for data in managed.values()):
            raise ValueError(f"Incomplete release vector seed {path.name}")
    with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)) as db:
        if (not db.execute("PRAGMA user_version").fetchone()[0]
                or not db.execute("SELECT 1 FROM pragma_table_info('state') WHERE name='identity'").fetchone()
                or db.execute("SELECT identity FROM state").fetchall() != [(index.identity,)]):
            return False
    index.existing = True
    with index, index.db:
        index.db.execute("BEGIN IMMEDIATE")
        index.merge_managed(managed)
    return True


@contextmanager
def _memory_write(path):
    """Serialize a late page with deletion across local workers and storage RPCs."""
    with _doclock.locked(path.resolve()), _xlock.lock_file(str(path) + ".lock"):
        yield


def _knowledge_dir(root, project):
    if not isinstance(project, str) or not project:
        raise ValueError(module_text("agent_common/store", "knowledge_identity"))
    relative = "knowledge/" + sha256(project.encode()).hexdigest()
    path = root / relative
    if path.resolve() != root.resolve() / relative:
        raise ValueError(module_text("agent_common/store", "knowledge_identity"))
    return path


def _knowledge_revision(value):
    if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{64}", value):
        raise ValueError(module_text("agent_common/store", "knowledge_identity"))
    return value


def prune_knowledge(root, project, keep_revision):
    """Retire only this project's index files while the caller owns its claim."""
    directory = _knowledge_dir(root, project)
    if keep_revision is not None:
        _knowledge_revision(keep_revision)
    if not directory.parent.exists():
        return
    with _memory_write(directory):
        if directory.exists():
            _retire_knowledge_revisions(directory, keep_revision)


def _retire_knowledge_revisions(directory, keep_revision):
    for path in directory.iterdir():
        match = re.fullmatch(r"([a-f0-9]{64})\.sqlite3(?:-shm|-wal|-journal)?", path.name)
        if not match or not path.is_file() or path.is_symlink():
            raise ValueError(module_text("agent_common/store", "knowledge_identity"))
        if match[1] != keep_revision:
            path.unlink()
    if not any(directory.iterdir()):
        directory.rmdir()


class VectorIndex:
    def __init__(self, root, collection, identity, dimensions):
        if collection not in ("memory", "tools", "checklists", "knowledge"):
            raise ValueError(module_text("agent_common/store", "unknown_collection"))
        if type(dimensions) is not int or dimensions < 1:
            raise ValueError(module_text("agent_common/store", "vector_dimension"))
        self.dimensions = dimensions
        self.collection = collection
        self.identity = json.dumps([1, collection, identity, dimensions], separators=(",", ":"))
        self.path = root / collection / (sha256(self.identity.encode()).hexdigest() + ".sqlite3")
        if collection == "knowledge" and identity is not None:
            if (not isinstance(identity, (list, tuple)) or not identity or identity[0] != collection
                    or not isinstance(identity[-1], (list, tuple)) or len(identity[-1]) != 2):
                raise ValueError(module_text("agent_common/store", "knowledge_identity"))
            project, revision = identity[-1]
            # One published model per revision. Retain the full provider identity
            # in SQLite while keeping the filename inside Windows SQLite limits.
            directory = _knowledge_dir(root, project)
            self.path = directory / (_knowledge_revision(revision) + ".sqlite3")
            if self.path.resolve() != directory.resolve() / self.path.name:
                raise ValueError(module_text("agent_common/store", "knowledge_identity"))
        self.transient = identity is None
        self.private = False
        self.existing = False

    def detached(self):
        self.private = True
        return self

    def __enter__(self):
        self._locks = ExitStack()
        try:
            if self.collection == "knowledge" and not self.transient and not self.private:
                group = self.path.parent
                if not self.existing:
                    group.parent.mkdir(parents=True, exist_ok=True)
                self._locks.enter_context(_memory_write(group))
            return self._open()
        except BaseException:
            self._locks.close()
            raise

    def _open(self):
        in_memory = self.transient or self.private
        if not in_memory and not self.existing:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        path = self.path.absolute().as_uri() + "?mode=rw" if self.existing else self.path
        self.db = sqlite3.connect(":memory:" if in_memory else path, timeout=policy.storage.sqlite_seconds,
                                  uri=self.existing)
        try:
            _load_vectors(self.db)
            if self.private and not self.transient and self.path.is_file():
                uri = self.path.absolute().as_uri() + "?mode=ro"
                try:
                    with closing(sqlite3.connect(uri, uri=True)) as source:
                        if (self.collection != "knowledge" or
                                source.execute("SELECT identity FROM state").fetchone() == (self.identity,)):
                            source.backup(self.db)
                except sqlite3.Error:
                    if self.collection != "knowledge":
                        raise
                    # The snapshot may outlive the revision's on-disk index.
                    self.db.close()
                    self.db = sqlite3.connect(":memory:", timeout=policy.storage.sqlite_seconds)
                    _load_vectors(self.db)
            self.db.execute(f"PRAGMA mmap_size={policy.storage.mmap_bytes}")
            if not self.db.execute("PRAGMA user_version").fetchone()[0]:
                self._create()
            if self.db.execute("SELECT identity FROM state").fetchone() != (self.identity,):
                raise ValueError(module_text("agent_common/store", "identity_mismatch"))
            return self
        except BaseException:
            self.db.close()
            raise

    def __exit__(self, *exc):
        try:
            self.db.close()
        finally:
            self._locks.close()

    def _create(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.db.execute("PRAGMA user_version").fetchone()[0]:
                return
            self.db.execute("CREATE TABLE state(identity TEXT PRIMARY KEY, cursor INTEGER NOT NULL)")
            self.db.execute("INSERT INTO state VALUES(?,0)", (self.identity,))
            if self.collection == "memory":
                self.db.execute("ALTER TABLE state ADD COLUMN pending TEXT")
            self.db.execute("CREATE TABLE content(id INTEGER PRIMARY KEY, digest TEXT UNIQUE NOT NULL)")
            self.db.execute(f"CREATE VIRTUAL TABLE vectors USING vec0(embedding float[{self.dimensions}] "
                            "distance_metric=cosine, shard INTEGER PARTITION KEY)")
            self.db.execute("CREATE TABLE passages(name TEXT PRIMARY KEY, owner INTEGER, vector INTEGER,"
                            " side TEXT, exchange_ok INTEGER, operations TEXT, origin TEXT)")
            self.db.execute("CREATE INDEX by_owner ON passages(owner)")
            self.db.execute("PRAGMA user_version=1")

    def cursor(self):
        return self.db.execute("SELECT cursor FROM state").fetchone()[0]

    def progress(self, *, include_failure=False):
        """One snapshot for both the journal revision and its unfinished owners."""
        cursor = self.db.cursor()
        cursor.row_factory = sqlite3.Row
        row = dict(cursor.execute("SELECT * FROM state").fetchone())
        progress = row["cursor"], json.loads(row["pending"]) if row["pending"] else {}
        return (*progress, row.get("range_failure")) if include_failure else progress

    @contextmanager
    def _reopen(self):
        """Workers may use an existing index but never recreate a deleted ticket."""
        index = copy(self)
        index.existing = True
        with _memory_write(index.path), index as db:
            yield db

    def existing_known(self, digests):
        with self._reopen() as db:
            return db.known(digests)

    def range_failed(self):
        """Persist the incident in this index only. Older databases acquire the column on first use."""
        with self._reopen() as db, db.db:
            db.db.execute("BEGIN IMMEDIATE")
            if not any(col[1] == "range_failure" for col in db.db.execute("PRAGMA table_info(state)")):
                db.db.execute("ALTER TABLE state ADD COLUMN range_failure TEXT")
            db.db.execute("UPDATE state SET range_failure=?", (uuid.uuid4().hex,))

    def resume(self, vectors, **options):
        with self._reopen() as db:
            db.update(vectors, **options)

    @staticmethod
    def content_key(text):
        return sha256(text.encode()).hexdigest()

    def known(self, digests):
        if not digests:
            return {}
        return dict(self.db.execute("SELECT digest,id FROM content WHERE digest IN "
                                    "(SELECT value FROM json_each(?))", (json.dumps(list(digests)),)))

    def _pack(self, vector):
        return struct.pack(f"<{self.dimensions}f", *vector)

    def embeddings(self, digests):
        return {key: self.db.execute("SELECT embedding FROM vectors WHERE rowid=?", (rowid,)).fetchone()[0]
                for key, rowid in self.known(digests).items()}

    def _insert(self, digest, packed):
        row = self.db.execute("INSERT OR IGNORE INTO content(digest) VALUES(?)", (digest,))
        if row.rowcount:
            idx = row.lastrowid
            self.db.execute("INSERT INTO vectors(rowid,embedding,shard) VALUES(?,?,?)",
                            (idx, packed, (idx - 1) // PARTITION))

    def merge_managed(self, managed):
        known = self.known(managed)
        previous = self.embeddings(known)
        changed = False
        for digest, data in managed.items():
            if digest not in known:
                self._insert(digest, data)
            elif previous[digest] != data:
                self.db.execute("UPDATE vectors SET embedding=? WHERE rowid=?", (data, known[digest]))
                if not digest.startswith(CENTROID):
                    changed = True
        # Derived group keys encode member digests, not their vector bytes.
        # Custom groups are recomputed on demand from the retained label rows.
        if changed and self.collection == "tools":
            groups = self.db.execute("SELECT id,digest FROM content WHERE digest LIKE ?", (CENTROID + "%",))
            stale = [(i,) for i, digest in groups if digest not in managed]
            self.db.executemany("DELETE FROM vectors WHERE rowid=?", stale)
            self.db.executemany("DELETE FROM content WHERE id=?", stale)

    def update(self, vectors, *, expected=None, revision=None, owners=(), passages=(),
               expected_pending=None, pending=None, observe_progress=False, seen_failure=None):
        if ((expected is None) != (revision is None)
                or revision is not None and (type(expected) is not int or type(revision) is not int)):
            raise ValueError(module_text("agent_common/store", "cursor_pair"))
        if not vectors and revision is None:
            return
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if expected is not None and self.cursor() != expected:
                raise ValueError(module_text("agent_common/store", "cursor_race"))
            if expected_pending is not None and (current := self.progress()[1]) != expected_pending:
                if (observe_progress and all(0 < n <= expected_pending.get(k, 0) for k, n in current.items())
                        and sum(current.values()) < sum(expected_pending.values())):
                    return dict(advanced=current)
                raise ValueError(module_text("agent_common/store", "cursor_race"))
            for digest, vector in vectors.items():
                self._insert(digest, self._pack(vector))
            if revision is None:
                return
            if revision < expected:
                raise ValueError(module_text("agent_common/store", "cursor_backwards"))
            self.db.executemany("DELETE FROM passages WHERE owner=?", ((x,) for x in owners))
            ids = self.known({row[2] for row in passages})
            self.db.executemany("INSERT INTO passages VALUES(?,?,?,?,?,?,?)",
                                ((name, owner, ids[digest], side, eligible, json.dumps(ops), json.dumps(origin))
                                 for name, owner, digest, side, eligible, ops, origin in passages))
            self.db.execute("UPDATE state SET cursor=?", (revision,))
            if seen_failure:
                self.db.execute("UPDATE state SET range_failure=NULL WHERE range_failure=?", (seen_failure,))
            if pending is not None:
                self.db.execute("UPDATE state SET pending=?", (json.dumps(pending) if pending else None,))

    def centroids(self, groups):
        members = {}
        keys = {}
        for name, digests in groups.items():
            parts = sorted(set(digests))
            if len(parts) < 2:
                continue
            key = CENTROID + self.content_key(json.dumps(parts))
            members[key] = parts
            keys[name] = key
        missing = members.keys() - self.known(members).keys()
        if missing:
            ids = self.known({part for k in missing for part in members[k]})
            new = {}
            for k in missing:
                if any(d not in ids for d in members[k]):
                    raise ValueError(module_text("agent_common/store", "cursor_race"))
                rows = [self.db.execute("SELECT embedding FROM vectors WHERE rowid=?", (ids[d],)).fetchone()
                        for d in members[k]]
                if any(row is None for row in rows):
                    raise ValueError(module_text("agent_common/store", "cursor_race"))
                vectors = [struct.unpack(f"<{self.dimensions}f", row[0]) for row in rows]
                total = list(map(sum, zip(*vectors)))
                norm = math.hypot(*total)
                if norm:
                    new[k] = [x / norm for x in total]
            self.update(new)
            keys = {name: k for name, k in keys.items() if k not in missing or k in new}
        return keys

    def scores(self, target, ids=None):
        packed = self._pack(target)
        scores = {}
        if ids is None:
            size = self.db.execute("SELECT COALESCE(MAX(id),0) FROM content").fetchone()[0]
            shards = range((size + PARTITION - 1) // PARTITION)
        else:
            shards = {(idx - 1) // PARTITION for idx in ids}
        for shard in shards:
            sql = "SELECT rowid,distance FROM vectors WHERE embedding MATCH ? AND shard=? "
            params = [packed, shard]
            if ids is not None:
                sql += "AND rowid IN (SELECT value FROM json_each(?)) "
                params.append(json.dumps([idx for idx in ids if (idx-1) // PARTITION == shard]))
            rows = self.db.execute(sql + "AND k=? ORDER BY distance", [*params, PARTITION])
            for idx, distance in rows:
                if ids is None or idx in ids:
                    scores[idx] = max(-1.0, min(1.0, 1.0 - distance))
        if ids is not None and len(scores) != len(ids):
            raise ValueError(module_text("agent_common/store", "missing_vector"))
        return scores

    def ranking(self, target, view, filters, exact="", revision=None):
        with self.db:
            self.db.execute("BEGIN")
            if revision is not None and self.cursor() != revision:
                raise ValueError(module_text("agent_common/store", "index_advanced"))
            return self._rank_snapshot(target, view, filters, exact)

    def _rank_snapshot(self, target, view, filters, exact):
        where, args = [], []
        if view != "exchange":
            where.append("side=?")
            args.append(view)
        if view == "exchange":
            where.append("exchange_ok=1")
        if "exclude_assignment" in filters:
            where.append("(owner<>? OR side<>'input' OR json_extract(origin,'$.origin') "
                         "NOT IN ('user_input','todo_assignment','input'))")
            args.append(filters["exclude_assignment"])
        if "before" in filters:
            where.append("owner<?")
            args.append(filters["before"])
        if "tool" in filters:
            where.append("? IN (SELECT value FROM json_each(operations))")
            args.append(filters["tool"])
        sql = "SELECT name,vector,origin FROM passages WHERE " + " AND ".join(where)
        if exact:
            hit = self.db.execute(sql + " AND name=?", [*args, exact]).fetchone()
            if hit:
                total = self.db.execute("SELECT COUNT(*) FROM passages WHERE " +
                                        " AND ".join(where), args).fetchone()[0]
                return total, [(exact, None, json.loads(hit[2]))]
        distances = self.scores(target)
        ranked = sorted((-distances[idx], name, origin) for name, idx, origin in self.db.execute(sql, args))
        return len(ranked), [(name, -score, json.loads(origin)) for score, name, origin in ranked]


def inventory(root, collections, owner):
    """Read counters without loading extensions, exposing paths or returning another ticket's rows."""
    rows = []
    for collection in ("tools", "checklists", "memory"):
        if collection not in collections or (collection == "memory" and not owner):
            continue
        for path in sorted((root / collection).glob("*.sqlite3")):
            if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
                continue
            try:
                with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)) as db:
                    db.execute("PRAGMA trusted_schema=OFF")
                    db.execute("BEGIN")
                    raw, cursor = db.execute("SELECT identity, cursor FROM state").fetchone()
                    _, kind, identity, dimensions = json.loads(raw)
                    if (kind != collection or not identity or identity[0] != (owner or collection)
                            or VectorIndex(root, kind, identity, dimensions).path != path):
                        continue
                    rows.append(dict(collection=collection, dimensions=dimensions, model=identity[2],
                                     cursor=cursor, vectors=db.execute("SELECT COUNT(*) FROM content").fetchone()[0],
                                     passages=db.execute("SELECT COUNT(*) FROM passages").fetchone()[0]))
            except (sqlite3.Error, ValueError, IndexError, TypeError, KeyError):
                # Identity could not be established. Do not expose an unowned index.
                continue
    return rows


def remove_memory(root, owner):
    from contextlib import closing
    for path in root.glob("*.sqlite3"):
        with _memory_write(path):
            if not path.is_file():
                continue
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
                row = db.execute("SELECT identity FROM state").fetchone()
            if row:
                _, kind, identity, _ = json.loads(row[0])
                if kind == "memory" and identity and identity[0] == owner:
                    for suffix in ("-shm", "-wal", "-journal", ""):
                        path.with_name(path.name + suffix).unlink(missing_ok=True)
