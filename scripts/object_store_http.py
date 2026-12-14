"""Serve real HTTP GET, PUT and ?list=json requests for cloud sync testing.

Write under --root using URL paths without their leading slash as object keys. Preserve directory
structure and return the http_dir provider's expected items[{key,digest,size}] fields.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "hive-objects/0.1"

    def log_message(self, fmt, *args):
        pass

    def _send(self, status, body=b"", ctype="application/json"):
        if isinstance(body, dict):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Type", ctype)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _safe_path(self, key):
        key = posixpath.normpath("/" + key).lstrip("/")
        if key.startswith("..") or "\\" in key:
            return None
        return self.server.root / key

    def do_GET(self):
        url = urlparse(self.path)
        if parse_qs(url.query).get("list"):
            prefix = (parse_qs(url.query).get("prefix") or [""])[0]
            items = []
            for p in sorted(self.server.root.rglob("*")):
                if p.is_file():
                    key = p.relative_to(self.server.root).as_posix()
                    if prefix and not key.startswith(prefix):
                        continue
                    items.append({"key": key, "size": p.stat().st_size,
                                  "digest": hashlib.sha256(p.read_bytes()).hexdigest()})
            self._send(200, {"ok": True, "items": items})
            return
        target = self._safe_path(url.path)
        if target is None or not target.is_file():
            self._send(404, {"ok": False, "code": "not_found"})
            return
        self._send(200, target.read_bytes(), "application/octet-stream")

    def do_PUT(self):
        length = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(length) if length else b""
        target = self._safe_path(urlparse(self.path).path)
        if target is None:
            self._send(400, {"ok": False, "code": "bad_key"})
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        self._send(200, {"ok": True, "size": len(data),
                         "digest": hashlib.sha256(data).hexdigest()})


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8099)
    ap.add_argument("--root", default="/opt/hive-objects")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer((args.host, args.port), _Handler)
    srv.root = root
    print(json.dumps({"event": "listen", "root": str(root), "port": srv.server_address[1]}),
          flush=True)
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
