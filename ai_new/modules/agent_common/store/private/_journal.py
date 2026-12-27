"""Revisioned rows published by an atomic document replacement."""
from contextlib import closing
from itertools import chain
import hashlib
import json
import sqlite3
import uuid

from hive_policy import module_text

from . import _files, _xlock


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


class JournalCursor:
    """Both the storage host and its client advance from the same published reference."""

    def __init__(self, ref):
        if ref is None or ref == {}:
            self.uid, self.revision = str(uuid.uuid4()), 0
        else:
            if (not isinstance(ref, dict) or not isinstance(ref.get("id"), str)
                    or type(ref.get("revision")) is not int or ref["revision"] < 0):
                raise ValueError(module_text("agent_common/store", "journal_cursor"))
            self.uid, self.revision = str(uuid.UUID(ref["id"])), ref["revision"]
        self.digest = None

    def reference(self):
        return dict(id=self.uid, revision=self.revision + 1)

    def next_revision(self, head):
        target = head["journal"]
        if (type(target.get("revision")) is not int
                or any(target.get(key) != value for key, value in self.reference().items())):
            raise ValueError(module_text("agent_common/store", "journal_cursor"))
        return target["revision"]

    def has_changes(self, after):
        if type(after) is not int or not 0 <= after <= self.revision:
            raise ValueError(module_text("agent_common/store", "journal_cursor"))
        return after < self.revision

    def numbered(self, bucket, first, last, fields):
        """Read a contiguous interval from its first committed row at this revision."""
        if (type(first) is not int or type(last) is not int or not 0 <= first <= last
                or not isinstance(fields, (list, tuple)) or not all(isinstance(k, str) for k in fields)):
            raise ValueError(module_text("agent_common/store", "journal_cursor"))
        return self._numbered(bucket, first, last, fields) if self.revision else {}


class Journal(JournalCursor):
    def __init__(self, directory, ref):
        super().__init__(ref)
        self.path = (directory / (self.uid + ".sqlite3")).absolute()

    @staticmethod
    def _identity(owner, ticket, project, ref):
        return [owner, ticket, project, ref.get("last"), ref.get("depth")]

    def available(self, payload):
        """Check indexed anchors only. A read-only open must never recreate a lost journal."""
        ref = payload["ref"]
        last, depth = ref.get("last"), ref["depth"]
        if self.revision <= 0 or depth < 0 or (last is not None and last <= 0) or self.path.is_symlink():
            return False
        try:
            with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)) as db:
                def latest(bucket, name):
                    row = db.execute("SELECT rev,body FROM rows WHERE bucket=? AND name=? AND rev<=? "
                                     "ORDER BY rev DESC LIMIT 1", (bucket, str(name), self.revision)).fetchone()
                    return (row[0], json.loads(row[1])) if row else (None, None)

                version, identity = latest("checkpoint", "head")
                if (version != self.revision or identity != self._identity(
                        payload["owner"], payload["ticket"], payload["project"], ref)):
                    return False
                if last is not None:
                    for bucket in ("practice", "timeline"):
                        _, row = latest(bucket, last)
                        if not isinstance(row, dict) or row.get("practice_id") != last:
                            return False
                if depth and not isinstance(latest("frame", depth - 1)[1], dict):
                    return False
                if payload.get("delivery") is not None:
                    _, row = latest("delivery", payload["delivery"])
                    if not isinstance(row, dict) or not isinstance(row.get("content"), str):
                        return False
                return True
        except (sqlite3.Error, OSError, ValueError, OverflowError):
            return False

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
        if not self.has_changes(after):
            return {}
        with closing(self._connect()) as db:
            rows = db.execute("SELECT name,body FROM rows JOIN "
                              "(SELECT name,MAX(rev) AS rev FROM rows INDEXED BY by_revision "
                              "WHERE bucket=? AND rev>? AND rev<=? GROUP BY name) "
                              "USING(name,rev) WHERE bucket=?", (bucket, after, self.revision, bucket))
            return {key: json.loads(value) for key, value in rows}

    def _numbered(self, bucket, first, last, fields):
        with closing(self._connect()) as db:
            rows = db.execute("SELECT name,body FROM rows JOIN "
                              "(SELECT name,MAX(rev) AS rev FROM rows INDEXED BY by_revision "
                              "WHERE bucket=? AND rev>=(SELECT MIN(rev) FROM rows WHERE bucket=? AND name=?) "
                              "AND rev<=? AND CAST(name AS INTEGER) BETWEEN ? AND ? GROUP BY name) "
                              "USING(name,rev) WHERE bucket=?",
                              (bucket, bucket, str(first), self.revision, first, last, bucket))
            result = {}
            for name, body in rows:
                row = json.loads(body)
                result[name] = {k: row[k] for k in fields if k in row}
            return result

    def expand(self, records, bucket, reference):
        saved = self.read(bucket)
        return [saved[str(item[reference])] if reference in item else item for item in records]

    def _stage(self, changes):
        revision = self.reference()["revision"]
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
                           (bucket, str(name), revision, body))

    def publish(self, ctx, path, expected, head, changes):
        revision = self.next_revision(head)
        text = encode(head)
        with _xlock.lock_file(str(path) + ".cas.lock"):
            raw = path.read_bytes() if path.exists() else None
            if self.digest is None or raw is None or hashlib.sha256(raw).digest() != self.digest:
                current = ctx.codec.yaml_decode(raw.decode("utf-8")) if raw is not None else {"ok": True}
                if not current.get("ok"):
                    raise ValueError("Cannot decode the current session. No checkpoint was written.")
                if current.get("value") != expected:
                    return dict(conflict=True, current=current.get("value"))
            # Even a header-only revision must be distinguishable from a missing
            # commit. Stage its identity in the same transaction as the changes.
            marker = self._identity(head.get("id"), head.get("ticket"), head.get("project"), head["journal"])
            self._stage(chain(changes, [("checkpoint", "head", marker)]))
            _files.write_text_atomic(path, text)
            self.digest = hashlib.sha256(text.encode("utf-8")).digest()
            self.revision = revision
        return dict(ok=True)
