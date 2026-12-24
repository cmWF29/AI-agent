"""Revisioned rows published by an atomic document replacement."""
from contextlib import closing
import hashlib
import json
import sqlite3
import uuid

from . import _files, _xlock


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


class Journal:
    def __init__(self, directory, ref):
        self.uid = str(uuid.UUID(ref["id"])) if ref else str(uuid.uuid4())
        self.revision = ref["revision"] if ref else 0
        self.path = (directory / (self.uid + ".sqlite3")).absolute()
        self.digest = None

    def reference(self):
        return dict(id=self.uid, revision=self.revision + 1)

    def _connect(self):
        if not self.revision:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            return sqlite3.connect(self.path)
        return sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True)

    def first_revision(self, bucket, key):
        if not self.revision:
            return None
        with closing(self._connect()) as db:
            return db.execute("SELECT MIN(rev) FROM rows WHERE bucket=? AND name=? AND rev<=?",
                              (bucket, str(key), self.revision)).fetchone()[0]

    def read(self, bucket, key=None):
        if not self.revision:
            return {}
        with closing(self._connect()) as db:
            if key is not None:
                row = db.execute("SELECT body FROM rows WHERE bucket=? AND name=? AND rev<=? "
                                 "ORDER BY rev DESC LIMIT 1", (bucket, str(key), self.revision)).fetchone()
                return {} if row is None else {str(key): json.loads(row[0])}
            rows = db.execute("SELECT name,body FROM rows JOIN "
                              "(SELECT name,MAX(rev) AS rev FROM rows WHERE bucket=? AND rev<=? GROUP BY name) "
                              "USING(name,rev) WHERE bucket=?", (bucket, self.revision, bucket))
            return {name: json.loads(body) for name, body in rows}

    def changes(self, bucket, after):
        if not 0 <= after <= self.revision:
            raise ValueError("Invalid journal cursor.")
        if self.revision == after:
            return {}
        with closing(self._connect()) as db:
            rows = db.execute("SELECT name,body FROM rows JOIN "
                              "(SELECT name,MAX(rev) AS rev FROM rows INDEXED BY by_revision "
                              "WHERE bucket=? AND rev>? AND rev<=? GROUP BY name) "
                              "USING(name,rev) WHERE bucket=?", (bucket, after, self.revision, bucket))
            return {key: json.loads(value) for key, value in rows}

    def expand(self, records, bucket, reference):
        saved = self.read(bucket)
        return [saved[str(item[reference])] if reference in item else item for item in records]

    def _stage(self, changes):
        with closing(self._connect()) as db, db:
            if not self.revision:
                db.execute("CREATE TABLE IF NOT EXISTS rows(bucket TEXT, name TEXT, rev INTEGER, body TEXT,"
                           " PRIMARY KEY(bucket,name,rev)) WITHOUT ROWID")
                db.execute("CREATE INDEX IF NOT EXISTS by_revision ON rows(rev)")
            # A crash after commit but before publication leaves only invisible rows.
            db.execute("DELETE FROM rows WHERE rev>?", (self.revision,))
            for bucket, name, value in changes:
                body = encode(value)
                if self.revision and bucket == "frame":
                    current = db.execute("SELECT body FROM rows WHERE bucket=? AND name=? "
                                         "ORDER BY rev DESC LIMIT 1", (bucket, str(name))).fetchone()
                    if current == (body,):
                        continue
                db.execute("INSERT INTO rows VALUES (?,?,?,?)",
                           (bucket, str(name), self.revision + 1, body))

    def publish(self, ctx, path, expected, head, changes):
        text = encode(head)
        with _xlock.lock_file(str(path) + ".cas.lock"):
            raw = path.read_bytes() if path.exists() else None
            if self.digest is None or raw is None or hashlib.sha256(raw).digest() != self.digest:
                current = ctx.codec.yaml_decode(raw.decode("utf-8")) if raw is not None else {"ok": True}
                if not current.get("ok"):
                    raise ValueError("Cannot decode the current session. No checkpoint was written.")
                if current.get("value") != expected:
                    return dict(conflict=True, current=current.get("value"))
            self._stage(changes)
            _files.write_text_atomic(path, text)
            self.digest = hashlib.sha256(text.encode("utf-8")).digest()
            self.revision += 1
        return dict(ok=True)
