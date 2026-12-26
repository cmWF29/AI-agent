"""Persistent exact cosine search with separate content and occurrence identities."""

from hive_policy import module_text, policy
from hashlib import sha256
import json
import math
import sqlite3
import struct


# vec0 limits a single KNN query to 4096 neighbors. Search every partition
# to preserve historical full rankings, including ties across partitions.
PARTITION = policy.storage.vector_partition


class VectorIndex:
    def __init__(self, root, collection, identity, dimensions):
        if collection not in ("memory", "tools", "checklists"):
            raise ValueError(module_text("agent_common/store", "unknown_collection"))
        if type(dimensions) is not int or dimensions < 1:
            raise ValueError(module_text("agent_common/store", "vector_dimension"))
        self.dimensions = dimensions
        self.identity = json.dumps([1, collection, identity, dimensions], separators=(",", ":"))
        self.path = root / collection / (sha256(self.identity.encode()).hexdigest() + ".sqlite3")
        self.transient = identity is None
        self.private = False

    def detached(self):
        self.private = True
        return self

    def __enter__(self):
        import sqlite_vec
        in_memory = self.transient or self.private
        if not in_memory:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(":memory:" if in_memory else self.path, timeout=policy.storage.sqlite_seconds)
        try:
            self.db.enable_load_extension(True)
            try:
                sqlite_vec.load(self.db)
            finally:
                self.db.enable_load_extension(False)
            if self.private and not self.transient and self.path.is_file():
                source = sqlite3.connect(self.path.absolute().as_uri() + "?mode=ro", uri=True)
                try:
                    source.backup(self.db)
                finally:
                    source.close()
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
        self.db.close()

    def _create(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.db.execute("PRAGMA user_version").fetchone()[0]:
                return
            self.db.execute("CREATE TABLE state(identity TEXT PRIMARY KEY, cursor INTEGER NOT NULL)")
            self.db.execute("INSERT INTO state VALUES(?,0)", (self.identity,))
            self.db.execute("CREATE TABLE content(id INTEGER PRIMARY KEY, digest TEXT UNIQUE NOT NULL)")
            self.db.execute(f"CREATE VIRTUAL TABLE vectors USING vec0(embedding float[{self.dimensions}] "
                            "distance_metric=cosine, shard INTEGER PARTITION KEY)")
            self.db.execute("CREATE TABLE passages(name TEXT PRIMARY KEY, owner INTEGER, vector INTEGER,"
                            " side TEXT, exchange_ok INTEGER, operations TEXT, origin TEXT)")
            self.db.execute("CREATE INDEX by_owner ON passages(owner)")
            self.db.execute("PRAGMA user_version=1")

    def cursor(self):
        return self.db.execute("SELECT cursor FROM state").fetchone()[0]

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

    def update(self, vectors, *, expected=None, revision=None, owners=(), passages=()):
        if not vectors and revision is None:
            return
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if expected is not None and self.cursor() != expected:
                raise ValueError(module_text("agent_common/store", "cursor_race"))
            for digest, vector in vectors.items():
                row = self.db.execute("INSERT OR IGNORE INTO content(digest) VALUES(?)", (digest,))
                if row.rowcount:
                    idx = row.lastrowid
                    self.db.execute("INSERT INTO vectors(rowid,embedding,shard) VALUES(?,?,?)",
                                    (idx, self._pack(vector), (idx - 1) // PARTITION))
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

    def centroids(self, groups):
        members = {}
        keys = {}
        for name, digests in groups.items():
            parts = sorted(set(digests))
            if len(parts) < 2:
                continue
            key = "centroid:" + self.content_key(json.dumps(parts))
            members[key] = parts
            keys[name] = key
        missing = members.keys() - self.known(members).keys()
        if missing:
            ids = self.known({part for k in missing for part in members[k]})
            new = {}
            for k in missing:
                rows = [self.db.execute("SELECT embedding FROM vectors WHERE rowid=?", (ids[d],)).fetchone()
                        for d in members[k]]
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
    from contextlib import closing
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
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            row = db.execute("SELECT identity FROM state").fetchone()
        if row:
            _, kind, identity, _ = json.loads(row[0])
            if kind == "memory" and identity and identity[0] == owner:
                for suffix in ("-shm", "-wal", "-journal", ""):
                    path.with_name(path.name + suffix).unlink(missing_ok=True)
