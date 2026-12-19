"""Read-only local viewer for Hive ticket checkpoints and routing journals."""
import argparse
import hashlib
import json
import threading
import sys
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def stamp(path):
    if not path.is_file():
        return (0, 0)
    st = path.stat()
    return st.st_mtime_ns, st.st_size


@lru_cache(maxsize=18)
def document(path, revision):
    if not revision[0]:
        return {}
    return yaml.load(path.read_bytes(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}


def read(path):
    return document(path, stamp(path))


def take(data, *keys):
    return {k: data[k] for k in keys if k in data}


def native_calls(entries):
    result = []
    for entry in entries or []:
        fn = entry.get("function") or entry
        args = fn.get("arguments")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                pass
        result.append(dict(name=fn.get("name"), arguments=args, id=entry.get("id")))
    return result


def project_node(node):
    view = take(node, "id", "kind", "alias", "text", "status", "parent", "attempts", "transfer",
                "interrupted", "receipt", "error", "feedback", "retired", "request_id", "last_dispatch",
                "notifications", "branches", "draft", "shared", "operation")
    view["proposal"] = native_calls(node.get("proposal"))
    if node.get("recall"):
        view["recall"] = take(node["recall"], "path", "id", "member", "root", "revision")
    result = node.get("result")
    if isinstance(result, dict):
        view["result"] = result.get("result")
    elif isinstance(result, str):
        view["result"] = result
    return view


def event(row):
    obj = take(row, "role", "text", "at", "occurrence", "tool", "error", "call_id")
    obj["requests"] = native_calls(row.get("requests"))
    obj["hits"] = [dict(take(h, "id", "path", "question"), children=len(h.get("tree", [])))
                   for h in row.get("hits", [])]
    obj["decisions"] = [take(d, "action", "path", "offered", "selected", "error", "calls",
                             "content_chars", "finish", "usage", "wire_path") for d in row.get("decisions", [])]
    return obj


@lru_cache(maxsize=4)
def journal(path, revision, ticket, sid):
    rows = []
    if revision[0]:
        with path.open("rb") as stream:
            for line in stream:
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    if not line.endswith(b"\n"):
                        break
                    raise
                if row.get("ticket") == ticket and row.get("session") == sid:
                    rows.append(event(row))
    return rows


def bank(path, group):
    revision = stamp(path)
    rows = document(path, revision).get(group, {})
    return dict(modified=revision[0] / 1e9, digest=hashlib.sha256(path.read_bytes()).hexdigest()
                if revision[0] else "", rows=rows)


class Reader:
    def __init__(self, root, project):
        self.root = root.resolve(strict=True) / "agent"
        self.project = project
        self.lock = threading.Lock()
        self.cache = {}

    def snapshot(self, requested):
        logs = self.root / "logs"
        todos = self.root / "todos"
        sessions = [take(r, "name", "ticket", "created") for r in read(logs / "index.yaml").get("entries", [])
                    if r.get("project") == self.project and r.get("kind") == "session"
                    and r.get("ticket") and r.get("name") and Path(r["name"]).name == r["name"]]
        if not sessions:
            raise LookupError("No ticket sessions recorded.")
        sessions.reverse()
        chosen = next((s for s in sessions if s["name"] == requested), None) if requested else sessions[0]
        if not chosen:
            raise LookupError("Session unavailable. Reload the latest ticket.")
        sid, ticket = chosen["name"], chosen["ticket"]
        session = logs / "sessions" / (sid + ".yaml")
        digest = hashlib.sha256(sid.encode()).hexdigest()[:16]
        events = todos / ("label-events-" + digest + ".jsonl")
        questions, labels = todos / "label-tree.yaml", todos / "tool-labels.yaml"
        record = self.root / "tickets/projects" / self.project / "tickets" / ticket / "ticket.yaml"
        files = [session, events, questions, labels, record, logs / "index.yaml"]
        key = (sid, tuple(map(stamp, files)))
        if self.cache.get("key") == key:
            return self.cache
        rec = read(session)
        if rec.get("id") != sid or rec.get("ticket") != ticket or rec.get("project") != self.project:
            raise LookupError("Waiting for the matching session checkpoint.")
        if rec.get("journal"):
            from ai_new.modules.agent_common.store.private._journal import Journal
            saved = Journal(logs / "journals", rec["journal"]).read("practice")
            rec = dict(rec, practices=[saved[k] for k in sorted(saved, key=int)])
        meta = rec.get("meta", {})
        ticket_row = read(record)
        nodes, turns = [], []
        records = rec.get("todos", [])
        if meta.get("serial"):
            records = [dict(id=sid, kind="session", status=meta.get("role_state"), text=meta.get("request"),
                            attempts=meta.get("practice_seq", 0), calls=rec.get("practices", []),
                            result=rec.get("summary"))]
        for item in records:
            for n in item["requests"] if item.get("kind") == "tool_service" else [item]:
                nodes.append(project_node(n))
                for call in n.get("calls", []):
                    messages = call.get("messages", [])
                    texts = [take(m, "role", "content", "name", "at") for m in messages if m.get("content")]
                    turns.append(dict(node=n["id"], attempt=call.get("attempt"), messages=texts,
                                      calls=native_calls(call.get("tool_calls")), offered=call.get("offered"),
                                      at=next((m["at"] for m in reversed(messages) if m.get("at")), None)))
        payload = dict(project=self.project, sessions=sessions, session=sid, ticket=ticket,
                       goal=meta.get("request") or ticket_row.get("goal") or "", created=rec.get("created"),
                       updated=rec.get("updated"), state="frozen" if ticket_row.get("frozen") else meta.get("role_state"),
                       nodes=nodes, turns=turns, events=journal(events, key[1][1], ticket, sid),
                       questions=bank(questions, "questions"), labels=bank(labels, "tools"))
        body = json.dumps(payload, ensure_ascii=False, default=str, separators=(",", ":")).encode()
        self.cache = dict(key=key, body=body, tag='"' + hashlib.sha256(body).hexdigest() + '"')
        return self.cache


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        url = urlsplit(self.path)
        port = self.server.server_port
        if self.headers.get("Host") not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
            self.send_error(403)
            return
        if url.path == "/":
            self.respond(200, Path(__file__).with_suffix(".html").read_bytes(), "text/html")
        elif url.path == "/snapshot":
            try:
                requested = parse_qs(url.query).get("session", [""])[0]
                with self.server.reader.lock:
                    data = self.server.reader.snapshot(requested)
                if self.headers.get("If-None-Match") == data["tag"]:
                    self.respond(304, b"", tag=data["tag"])
                else:
                    self.respond(200, data["body"], tag=data["tag"])
            except (OSError, LookupError, ValueError, yaml.YAMLError) as exc:
                reason = str(exc) if isinstance(exc, LookupError) else "Snapshot unavailable. Retrying."
                self.respond(503, json.dumps(dict(error=reason)).encode())
        else:
            self.send_error(404)

    def respond(self, code, body, mime="application/json", tag=None):
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; "
                         "style-src 'unsafe-inline'; connect-src 'self'; img-src data:; frame-ancestors 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        if tag:
            self.send_header("ETag", tag)
        if code != 304:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--project", required=True)
    parser.add_argument("--port", type=int, default=8796)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.reader = Reader(args.data, args.project)
    server.serve_forever()
