"""Ticket-local, rebuildable text postings. One row per authored field, before chunking."""
from bisect import bisect_right
import json
import re
import sqlite3
import zlib
from contextlib import closing

from hive_policy import module_text, policy


TRIGRAM = policy.storage.fts_trigram


def _pack(value):
    return zlib.compress(value.encode("utf-8"))


def _unpack(value):
    return zlib.decompress(value).decode("utf-8")


def _postings(value):
    """FTS5 stops at NUL. Project only its postings, then verify the original."""
    return value.replace("\x00", " ")


def _trigrams(value, budget):
    size = len(value) - TRIGRAM + 1
    for n in range(min(size, budget)):
        i = n if size <= budget else n * size // budget
        yield _quote(value[i:i+TRIGRAM])


def _refresh(db, identity, revision, cursor, changes, state):
    if not state or state[0] != identity:
        db.execute("DROP TABLE IF EXISTS text_terms")
        db.execute("DROP TABLE IF EXISTS text_fields")
        db.execute("DELETE FROM text_index")
        db.execute("CREATE TABLE text_fields(id INTEGER PRIMARY KEY, owner INTEGER, side TEXT, part TEXT,"
                   " origin TEXT, stamp REAL, automatic INTEGER, body BLOB, spans BLOB)")
        db.execute("CREATE INDEX by_text_owner ON text_fields(owner,side,part)")
        db.execute("CREATE VIRTUAL TABLE text_terms USING fts5(body,content='',detail=none,columnsize=0,"
                   " tokenize='trigram')")
    for layer, records in changes.items():
        for owner, fields in records.items():
            where = " FROM text_fields WHERE owner=? AND automatic=?"
            args = (owner, layer == "prose")
            for rowid, body in db.execute("SELECT id,body" + where, args):
                db.execute("INSERT INTO text_terms(text_terms,rowid,body) VALUES('delete',?,?)",
                           (rowid, _postings(_unpack(body))))
            db.execute("DELETE" + where, args)
            for f in fields:
                row = db.execute("INSERT INTO text_fields(owner,side,part,origin,stamp,automatic,body,spans) VALUES(?,?,?,?,?,?,?,?)",
                                 (owner, f["view"], f["part"], f["origin"], f["source_time"],
                                  layer == "prose", _pack(f["body"]), _pack(json.dumps(f.get("spans", [])))))
                db.execute("INSERT INTO text_terms(rowid,body) VALUES(?,?)", (row.lastrowid, _postings(f["body"])))
        cursor[layer] = revision
    db.execute("INSERT OR REPLACE INTO text_index VALUES (?,?,?)", (identity, cursor["prose"], cursor["tools"]))


def _quote(value):
    return '"' + value.replace('"', '""') + '"'


def _passages(match, body, boundaries, pattern, width, limit):
    """Keep the source on its storage host. Send distinct matching ranges only."""
    starts = json.loads(_unpack(boundaries))
    starts.append(len(body))
    hits = {}
    for occurrence in pattern.finditer(body):
        pos = bisect_right(starts, occurrence.start())
        start, stop = starts[pos - 1], starts[pos]
        if occurrence.end() > stop:
            start = occurrence.start()
            stop = start + width
        hits[start] = dict(match, offset=start, text=body[start:stop], chars=len(body))
        if len(hits) >= limit:
            break
    return list(hits.values())


def _select(db, query, options, terms):
    criteria, params = [], []
    for name, clause in (("before", "owner<?"), ("since", "stamp>=?"), ("until", "stamp<?"),
                         ("exclude_assignment", "(owner<>? OR side<>'input')"), ("origin", "origin=?")):
        if name in options:
            criteria.append(clause)
            params.append(options[name])
    automatic = terms is not None
    if automatic:
        criteria.append("automatic=1")
    # FTS5's trigram tokenizer cannot match fewer than three Unicode characters.
    indexed = bool(terms) if automatic else len(query) >= TRIGRAM and "\x00" not in query
    source = "text_fields"
    if indexed:
        source += " JOIN text_terms ON text_terms.rowid=text_fields.id"
        criteria.append("text_terms MATCH ?")
        # detail=none records document membership only. Verify phrases against original codepoints.
        clauses = [" AND ".join(dict.fromkeys(_trigrams(t, options["term_limit"])))
                   for t in terms or [query]]
        params.append(" OR ".join(clauses))
    scope = " FROM " + source + (" WHERE " + " AND ".join(criteria) if criteria else "")
    order = "owner DESC,side,part"
    # Sort addressing metadata only. A high-frequency term can match every archived field.
    fields = "text_fields.id,owner,side,part,origin,stamp"
    if automatic:
        pattern = re.compile("|".join(map(re.escape, terms or [query])), re.IGNORECASE)
    rows = db.execute("SELECT " + fields + scope + " ORDER BY " + order, params)
    total = 0
    matches = []
    for rowid, owner, side, part, origin, stamp in rows:
        raw, boundaries = db.execute("SELECT body,spans FROM text_fields WHERE id=?", (rowid,)).fetchone()
        body = _unpack(raw)
        match = dict(number=owner, view=side, part=part, origin=origin, source_time=stamp)
        if automatic:
            items = _passages(match, body, boundaries, pattern, options["width"], options["limit"])
            if items:
                matches.append(items)
            if len(matches) >= options["limit"]:
                break
            continue
        start = body.find(query)
        if start >= 0:
            total += 1
            if total > options.get("offset", 0) and len(matches) < options["limit"]:
                matches.append(dict(match, chars=len(body), offset=start, text=body[start:start + options["preview"]]))
    if automatic:
        matches = [rows[i] for i in range(max(map(len, matches), default=0))
                   for rows in matches if i < len(rows)][:options["limit"]]
    result = dict(matches=matches)
    if not automatic:
        result["total"] = total
    return result


def lookup(log, identity, *, cursor=None, changes=None, query=None, options=None, terms=None):
    # Detached snapshots never open a persistent database.
    with closing(log._connect() if log.revision else sqlite3.connect(":memory:")) as db, db:
        db.execute("BEGIN IMMEDIATE" if changes else "BEGIN")
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='text_index'").fetchone()
        state = db.execute("SELECT identity,prose,tools FROM text_index").fetchone() if exists else None
        previous = dict(prose=state[1], tools=state[2]) if state and state[0] == identity else dict(prose=0, tools=0)
        if cursor is None:
            return dict(cursor=previous, width=TRIGRAM)
        if previous != cursor or (state and max(state[1:]) > log.revision):
            raise ValueError(module_text("agent_common/store", "index_advanced"))
        if not exists:
            db.execute("CREATE TABLE text_index(identity TEXT PRIMARY KEY, prose INTEGER NOT NULL, tools INTEGER NOT NULL)")
        if changes or not state:
            _refresh(db, identity, log.revision, cursor, changes, state)
        return _select(db, query, options, terms)
