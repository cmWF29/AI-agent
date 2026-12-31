"""Revisioned rows published by an atomic document replacement."""
from contextlib import closing
import hashlib
import json
import sqlite3
import uuid

from hive_policy import InvalidCheckpoint, check_decision, check_inbox, check_ticket_snapshot, checkpoint_error, module_text

from . import _files, _log_codec, _xlock


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def decode(body):
    return json.loads(_log_codec.unpack(body))


def create_tables(db):
    db.execute("CREATE TABLE IF NOT EXISTS rows(bucket TEXT, name TEXT, rev INTEGER, body TEXT,"
               " PRIMARY KEY(bucket,name,rev)) WITHOUT ROWID")
    db.execute("CREATE INDEX IF NOT EXISTS by_revision ON rows(rev)")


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
    def lookup_text(self, identity, **request):
        from . import _fulltext
        return _fulltext.lookup(self, identity, **request)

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
                    return (row[0], decode(row[1])) if row else (None, None)

                version, identity = latest("checkpoint", "head")
                if (version != self.revision or identity != self._identity(
                        payload["owner"], payload["ticket"], payload["project"], ref)):
                    raise checkpoint_error("checkpoint_mismatch", self.revision)
                if last is not None:
                    answer = latest("practice", last)[1]
                    for row in (answer, latest("timeline", last)[1]):
                        if not isinstance(row, dict) or type(row.get("practice_id")) is not int or row["practice_id"] != last:
                            return False
                frame = latest("frame", depth - 1)[1] if depth else None
                if depth and not isinstance(frame, dict):
                    return False
                if payload.get("delivery") is not None:
                    _, row = latest("delivery", payload["delivery"])
                    if not isinstance(row, dict) or not isinstance(row.get("content"), str):
                        return False
                if payload.get("inspection"):
                    return True
                version, marker = latest("checkpoint", "inputs")
                if version != self.revision or not isinstance(marker, dict):
                    raise checkpoint_error("inputs_missing", self.revision)
                inbox_rev, cursor = latest("inbox", "cursor")
                check_inbox(cursor, latest("inbox", "request")[1], self.revision)
                if type(marker.get("inbox")) is not int or marker["inbox"] != inbox_rev:
                    raise checkpoint_error("inbox_mismatch", self.revision)
                if type(payload["human_count"]) is not int or cursor["human_count"] != payload["human_count"]:
                    raise checkpoint_error("human_mismatch", self.revision)
                ticket_rev, ticket = latest("ticket", "state")
                check_ticket_snapshot(dict(id=payload["owner"], ticket=payload["ticket"], project=payload["project"]),
                                      ticket, self.revision)
                if (type(marker.get("ticket")) is not int or marker["ticket"] != ticket_rev
                        or not isinstance(latest("ticket", ticket["count"] - 1)[1], dict)):
                    raise checkpoint_error("ticket_snapshot_mismatch", self.revision)
                if last is not None:
                    decision_rev, decision = latest("decision", last)
                    check_decision(ref, last, answer.get("prepared_revision"), decision)
                    if decision_rev != answer["prepared_revision"]:
                        raise checkpoint_error("decision_mismatch", self.revision)
                waiting = payload.get("waiting")
                if ((frame or {}).get("state") == "waiting_model") != (waiting is not None):
                    raise checkpoint_error("decision_mismatch", self.revision)
                if waiting is not None:
                    decision_rev, decision = latest("decision", waiting)
                    check_decision(ref, waiting, payload.get("prepared_revision"), decision)
                    events = frame.get("events")
                    if (waiting != (last or 0) + 1 or decision_rev != self.revision
                            or decision["journal"] != ref or not events
                            or not isinstance(events[-1], dict) or events[-1].get("practice") != waiting):
                        raise checkpoint_error("decision_mismatch", self.revision)
                return True
        except InvalidCheckpoint:
            raise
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
                return {} if row is None else {str(key): decode(row[0])}
            rows = db.execute("SELECT name,body FROM rows JOIN "
                              "(SELECT name,MAX(rev) AS rev FROM rows WHERE bucket=? AND rev<=? GROUP BY name) "
                              "USING(name,rev) WHERE bucket=?", (bucket, self.revision, bucket))
            return {name: decode(body) for name, body in rows}

    def changes(self, bucket, after, *, keys_only=False):
        if not self.has_changes(after):
            return {}
        with closing(self._connect()) as db:
            if keys_only:
                rows = db.execute("SELECT DISTINCT name FROM rows INDEXED BY by_revision "
                                  "WHERE bucket=? AND rev>? AND rev<=?", (bucket, after, self.revision))
                return {key: None for key, in rows}
            rows = db.execute("SELECT name,body FROM rows JOIN "
                              "(SELECT name,MAX(rev) AS rev FROM rows INDEXED BY by_revision "
                              "WHERE bucket=? AND rev>? AND rev<=? GROUP BY name) "
                              "USING(name,rev) WHERE bucket=?", (bucket, after, self.revision, bucket))
            return {key: decode(value) for key, value in rows}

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
                row = decode(body)
                result[name] = {k: row[k] for k in fields if k in row}
            return result

    def expand(self, records, bucket, reference):
        saved = self.read(bucket)
        return [saved[str(item[reference])] if reference in item else item for item in records]

    def _stage(self, changes, *, identity=None):
        revision = self.reference()["revision"]
        with closing(self._connect()) as db, db:
            if not self.revision:
                create_tables(db)
            # A crash after commit but before publication leaves only invisible rows.
            db.execute("DELETE FROM rows WHERE rev>?", (self.revision,))
            for bucket, name, value in changes:
                body = encode(value)
                if self.revision and bucket == "frame":
                    current = db.execute("SELECT body FROM rows WHERE bucket=? AND name=? "
                                         "ORDER BY rev DESC LIMIT 1", (bucket, str(name))).fetchone()
                    if current and _log_codec.unpack(current[0]) == body:
                        continue
                db.execute("INSERT INTO rows VALUES (?,?,?,?)",
                           (bucket, str(name), revision, _log_codec.pack(body)))
            if identity is not None:
                # Bind unchanged snapshots to their original revisions too. Losing a whole
                # delta must not make an older, internally consistent snapshot admissible.
                def anchor(bucket, name):
                    return db.execute("SELECT MAX(rev) FROM rows WHERE bucket=? AND name=?",
                                      (bucket, name)).fetchone()[0]

                marker = dict(ticket=anchor("ticket", "state"), inbox=anchor("inbox", "cursor"))
                for key, value in (("head", identity), ("inputs", marker)):
                    db.execute("INSERT INTO rows VALUES ('checkpoint',?,?,?)",
                               (key, revision, _log_codec.pack(encode(value))))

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
            self._stage(changes, identity=marker)
            _files.write_text_atomic(path, text)
            self.digest = hashlib.sha256(text.encode("utf-8")).digest()
            self.revision = revision
        return dict(ok=True)
