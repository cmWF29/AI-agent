"""Persistent exact cosine search with separate content and occurrence identities."""

from hive_policy import module_text, policy
from hashlib import sha256
import json
import logging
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


def index_identity(collection, identity, dimensions):
    # Memory uses sqlite-vec's scalar distance over directly addressable float32
    # rows. Keep the other collections on their existing partitioned vec0 format.
    schema = "memory-file-f32-source-progress" if collection == "memory" else 1
    return json.dumps([schema, collection, identity, dimensions], separators=(",", ":"))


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
        self.identity = index_identity(collection, identity, dimensions)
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
        self.disabled = False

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
        self.disabled = False
        in_memory = self.transient or self.private
        if not in_memory and not self.existing:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.collection == "memory" and not in_memory and not self.existing:
            identity = json.loads(self.identity)[2]
            if identity and isinstance(identity[0], list):
                token = sha256(json.dumps(identity[0]).encode()).hexdigest()
                with _memory_write(self.path.parent / token):
                    if not self.path.exists():
                        remove_memory(self.path.parent, identity[0], retire=True)
                    return self._connect(in_memory)
        return self._connect(in_memory)

    def _connect(self, in_memory):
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
            ready = self.db.execute("PRAGMA user_version").fetchone()[0]
            if ready and self.db.execute("SELECT identity FROM state").fetchone() != (self.identity,):
                raise ValueError(module_text("agent_common/store", "identity_mismatch"))
            if self.collection == "memory" and not in_memory:
                if not self._fit_file():
                    self.db.close()
                    _unlink_index(self.path)
                    self.disabled = True
                    return self._connect(True)
            if not ready:
                try:
                    self._create()
                except sqlite3.OperationalError as exc:
                    if in_memory or self.collection != "memory" or exc.sqlite_errorcode != sqlite3.SQLITE_FULL:
                        raise
                    self.db.close()
                    _unlink_index(self.path)
                    self.disabled = True
                    return self._connect(True)
            if not ready and self.db.execute("SELECT identity FROM state").fetchone() != (self.identity,):
                raise ValueError(module_text("agent_common/store", "identity_mismatch"))
            return self
        except BaseException:
            self.db.close()
            raise

    def __exit__(self, *exc):
        try:
            self.db.close()
            self.db = None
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
                self.db.execute("ALTER TABLE state ADD COLUMN range_failure TEXT")
                self.db.execute("ALTER TABLE state ADD COLUMN evicted INTEGER NOT NULL DEFAULT 0")
                self.db.execute("ALTER TABLE state ADD COLUMN staging TEXT")
            self.db.execute("CREATE TABLE content(id INTEGER PRIMARY KEY, digest TEXT UNIQUE NOT NULL)")
            if self.collection == "memory":
                self.db.execute("CREATE TABLE vectors(rowid INTEGER PRIMARY KEY, embedding BLOB NOT NULL)")
                self.db.execute("CREATE TABLE heat(touched INTEGER PRIMARY KEY, vector INTEGER NOT NULL UNIQUE)")
                self.db.execute("CREATE TRIGGER staged AFTER INSERT ON vectors BEGIN "
                                "INSERT INTO heat(vector) VALUES(new.rowid); END")
            else:
                self.db.execute(f"CREATE VIRTUAL TABLE vectors USING vec0(embedding float[{self.dimensions}] "
                                "distance_metric=cosine, shard INTEGER PARTITION KEY)")
            self.db.execute("CREATE TABLE passages(name TEXT PRIMARY KEY, owner INTEGER, vector INTEGER,"
                            " side TEXT, exchange_ok INTEGER, operations TEXT, origin TEXT)")
            self.db.execute("CREATE INDEX by_owner ON passages(owner)")
            if self.collection == "memory":
                self.db.execute("CREATE INDEX by_vector ON passages(vector)")
                self.db.execute("CREATE TRIGGER admitted AFTER INSERT ON passages BEGIN "
                                "INSERT OR REPLACE INTO heat(vector) VALUES(new.vector); END")
                self.db.execute("CREATE TRIGGER retired AFTER DELETE ON content BEGIN "
                                "DELETE FROM passages WHERE vector=old.id; "
                                "DELETE FROM vectors WHERE rowid=old.id; "
                                "DELETE FROM heat WHERE vector=old.id; END")
            self.db.execute("PRAGMA user_version=1")

    def _fit_file(self):
        """Shrink before lowering SQLite's per-connection page limit."""
        page_size = self.db.execute("PRAGMA page_size").fetchone()[0]
        pages = policy.storage.memory_hot_bytes // page_size
        if not pages:
            return False
        if not self.db.execute("PRAGMA user_version").fetchone()[0]:
            self.db.execute("PRAGMA auto_vacuum=FULL")
        while (used := self.db.execute("PRAGMA page_count").fetchone()[0]) > pages:
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                count = self.db.execute("SELECT COUNT(*) FROM heat").fetchone()[0]
                if not count:
                    return False
                self._evict(max(1, math.ceil(count * (used-pages)/used)))
        return self.db.execute(f"PRAGMA max_page_count={pages}").fetchone()[0] <= pages

    def _evict(self, count):
        self.db.execute("DELETE FROM content WHERE id IN (SELECT vector FROM heat ORDER BY touched LIMIT ?)",
                        (count,))
        self.db.execute("UPDATE state SET evicted=1")

    def cursor(self):
        return self.db.execute("SELECT cursor FROM state").fetchone()[0]

    @property
    def evicted(self):
        return bool(self.db.execute("SELECT evicted FROM state").fetchone()[0])

    def progress(self, *, include_failure=False, include_staging=False):
        """One snapshot for both the journal revision and its unfinished owners."""
        cursor = self.db.cursor()
        cursor.row_factory = sqlite3.Row
        row = dict(cursor.execute("SELECT * FROM state").fetchone())
        progress = row["cursor"], json.loads(row["pending"]) if row["pending"] else {}
        if include_failure:
            progress += (row.get("range_failure"),)
        if include_staging:
            progress += (json.loads(row["staging"]) if row.get("staging") else None,)
        return progress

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
            if self.collection == "memory":
                self.db.execute("INSERT INTO vectors(rowid,embedding) VALUES(?,?)", (idx, packed))
            else:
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
               expected_pending=None, pending=None, observe_progress=False, seen_failure=None, promote=False,
               staging=None, expected_staging=None):
        if ((expected is None) != (revision is None)
                or revision is not None and (type(expected) is not int or type(revision) is not int)):
            raise ValueError(module_text("agent_common/store", "cursor_pair"))
        if not vectors and revision is None and not staging:
            return
        if self.disabled:
            return
        # SQLITE_FULL rolls back the entire transaction. Retry from the same
        # cursor, evicting the least recently used entries in that transaction.
        # Even a single incoming batch can exceed the complete cache.
        victims, shortened = 0, False
        while True:
            try:
                return self._write(vectors, expected, revision, owners, passages, expected_pending, pending,
                                   observe_progress, seen_failure, victims, shortened, promote, staging, expected_staging)
            except sqlite3.OperationalError as exc:
                if self.collection != "memory" or exc.sqlite_errorcode != sqlite3.SQLITE_FULL:
                    raise
                count = self.db.execute("SELECT COUNT(*) FROM heat").fetchone()[0]
                if victims < count:
                    victims = min(count, max(victims + victims, 1, math.ceil(count / policy.storage.memory_release_divisor)))
                elif vectors or passages:
                    shortened = True
                    if len(vectors) >= len(passages):
                        keys = list(vectors)
                        vectors = {key: vectors[key] for key in keys[math.ceil(len(keys) / 2):]}
                    else:
                        passages = passages[math.ceil(len(passages) / 2):]
                else:
                    raise

    def _write(self, vectors, expected, revision, owners, passages, expected_pending, pending,
               observe_progress, seen_failure, victims, shortened, promote, staging, expected_staging):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if expected is not None and self.cursor() != expected:
                raise ValueError(module_text("agent_common/store", "cursor_race"))
            if observe_progress and expected_staging != self.progress(include_staging=True)[-1]:
                return dict(staging_changed=True)
            if expected_pending is not None and (current := self.progress()[1]) != expected_pending:
                def counts(rows):
                    return {k: v if isinstance(v, int) else v["count"] for k, v in rows.items()}
                actual, wanted = counts(current), counts(expected_pending)
                if (observe_progress and all(0 < n <= wanted.get(k, 0) for k, n in actual.items())
                        and sum(actual.values()) < sum(wanted.values())):
                    return dict(advanced=current)
                raise ValueError(module_text("agent_common/store", "cursor_race"))
            if victims or shortened:
                self._evict(victims)
            for digest, vector in vectors.items():
                self._insert(digest, self._pack(vector))
            if staging:
                # A single bounded checkpoint for the immutable, in-flight user input.
                # A stale worker can pass on vectors but cannot overwrite a newer frontier.
                cursor, _, saved = self.progress(include_staging=True)
                if (cursor == staging["cursor"] and (not saved or saved["owner"] < staging["owner"]
                        or saved["owner"] == staging["owner"] and (
                            saved["digest"] != staging["digest"] or saved["count"] < staging["count"]))):
                    self.db.execute("UPDATE state SET staging=?", (json.dumps(staging),))
            if revision is None:
                return
            if revision < expected:
                raise ValueError(module_text("agent_common/store", "cursor_backwards"))
            self.db.executemany("DELETE FROM passages WHERE owner=?", ((x,) for x in owners))
            ids = self.known({row[2] for row in passages})
            # Foreground or background publication can race LRU eviction of a
            # staged digest. Outside that path a missing binding is an error.
            if (self.collection == "memory" and (victims or shortened or promote
                    or (expected_pending is not None and self.evicted))):
                passages = [row for row in passages if row[2] in ids]
            insert = "INSERT OR REPLACE" if promote else "INSERT"
            self.db.executemany(insert + " INTO passages VALUES(?,?,?,?,?,?,?)",
                                ((name, owner, ids[digest], side, eligible, json.dumps(ops), json.dumps(origin))
                                 for name, owner, digest, side, eligible, ops, origin in passages))
            if promote:
                return len(passages)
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
        if self.collection == "memory":
            sql = "SELECT rowid,1-vec_distance_cosine(embedding,?) FROM vectors"
            args = [packed]
            if ids is not None:
                sql += " WHERE rowid IN (SELECT value FROM json_each(?))"
                args.append(json.dumps(list(ids)))
            scores = {i: max(-1., min(1., s)) for i, s in self.db.execute(sql, args)}
            if ids is not None and len(scores) != len(ids):
                raise ValueError(module_text("agent_common/store", "missing_vector"))
            return scores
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

    def warm(self, keys, revision=None):
        """Reheat the first result last. Never recreate a late caller's deleted index."""
        if self.collection != "memory" or not keys:
            return 0
        if getattr(self, "db", None) is None:
            if self.private or self.transient:
                return 0
            with self._reopen() as db:
                return db.warm(keys, revision)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if revision is not None and self.cursor() != revision:
                return 0
            return self.db.execute(
                "INSERT OR REPLACE INTO heat(vector) SELECT p.vector FROM json_each(?) k "
                "JOIN passages p ON p.name=k.value GROUP BY p.vector ORDER BY min(k.key) DESC",
                (json.dumps(list(keys)),)).rowcount

    def promote(self, vectors, passages, revision):
        """Admit a text hit at its journal revision without advancing progress."""
        if self.collection != "memory" or not passages or self.disabled:
            return 0
        if getattr(self, "db", None) is None:
            if self.private or self.transient:
                return 0
            with self._reopen() as db:
                return db.promote(vectors, passages, revision)
        return self.update(vectors, expected=revision, revision=revision, passages=passages, promote=True)

    def ranking(self, target, view, filters, exact="", revision=None):
        if getattr(self, "db", None) is None and not self.private and not self.transient:
            with self._reopen() as db:
                return db.ranking(target, view, filters, exact, revision)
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
        if self.collection == "memory":
            return self._memory_page(target, where, args, filters, exact)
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

    def _memory_page(self, target, where, args, filters, exact):
        # Evicted originals are available through the journal's full text index.
        tier = filters.get("_tier", "hot")
        source = filters.get("origin")
        take, skip = filters.get("_take"), filters.get("_skip", 0)
        if (tier != "hot" or source is not None and not isinstance(source, str)
                or take is not None and (type(take) is not int or take < 1)
                or type(skip) is not int or skip < 0):
            raise ValueError(module_text("agent_common/store", "memory_filter"))
        if source is not None:
            where.append("json_extract(origin,'$.origin')=?")
            args.append(source)
        for field, operator in (("since", ">="), ("until", "<")):
            if field in filters:
                if type(filters[field]) not in (int, float) or not math.isfinite(filters[field]):
                    raise ValueError(module_text("agent_common/store", "memory_filter"))
                where.append("json_extract(origin,'$.source_time')" + operator + "?")
                args.append(filters[field])
        rows = "FROM passages p "
        predicate = "WHERE " + " AND ".join(where)
        total = self.db.execute("SELECT COUNT(*) " + rows + predicate, args).fetchone()[0]
        if exact:
            hit = self.db.execute("SELECT name,origin " + rows + predicate + " AND name=?", [*args, exact]).fetchone()
            if hit:
                return total, [(exact, None, json.loads(hit[1]))]
        if skip >= total:
            return total, []
        # SQLite keeps the top page and resolves only its metadata in Python.
        sql = ("SELECT name, max(-1,min(1,1-vec_distance_cosine(v.embedding,?))) AS score, origin "
               + rows + "CROSS JOIN vectors v ON v.rowid=p.vector " + predicate
               + " ORDER BY score DESC,name LIMIT ? OFFSET ?")
        page = self.db.execute(sql, [self._pack(target), *args, take or total, skip])
        return total, [(name, score, json.loads(origin)) for name, score, origin in page]


def prune_checklists(root, keep):
    """Retire unused texts from every recognized model cache, including inactive models."""
    profiles = []
    for path in (root / "checklists").glob("*.sqlite3"):
        if path.resolve() != root.resolve() / "checklists" / path.name or path.is_symlink():
            continue
        try:
            with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                raw, = db.execute("SELECT identity FROM state").fetchone()
                _, kind, identity, dimensions = json.loads(raw)
                if kind != "checklists" or not identity or identity[0] != kind:
                    continue
                index = VectorIndex(root, kind, identity, dimensions)
                if index.path != path or index.identity != raw:
                    continue
            index.existing = True
            with index, index.db:
                index.db.execute("BEGIN IMMEDIATE")
                stale = [(i,) for i, digest in index.db.execute("SELECT id,digest FROM content") if digest not in keep]
                index.db.executemany("DELETE FROM vectors WHERE rowid=?", stale)
                index.db.executemany("DELETE FROM content WHERE id=?", stale)
            profiles.append((identity, dimensions))
        except (sqlite3.Error, TypeError, ValueError, IndexError, KeyError, OSError) as exc:
            logging.getLogger(__name__).warning("Checklist cleanup skipped %s (%s)", path.name, type(exc).__name__)
    return profiles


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


def _unlink_index(path):
    for suffix in ("-shm", "-wal", "-journal", ""):
        path.with_name(path.name + suffix).unlink(missing_ok=True)


def remove_memory(root, owner, *, retire=False):
    for path in root.glob("*.sqlite3"):
        with _memory_write(path):
            if not path.is_file() or path.is_symlink():
                continue
            try:
                with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)) as db:
                    db.execute("PRAGMA trusted_schema=OFF")
                    raw, = db.execute("SELECT identity FROM state").fetchone()
                _, kind, identity, _ = json.loads(raw)
            except (sqlite3.Error, ValueError, TypeError):
                if retire:
                    continue
                raise
            if kind != "memory" or not isinstance(identity, list) or not identity or identity[0] != owner:
                continue
            if retire and sha256(raw.encode()).hexdigest() != path.stem:
                continue
            _unlink_index(path)
