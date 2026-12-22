"""Forward only Hive inference and embedding traffic to a local Ollama server."""
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
import subprocess
import sys
import threading
import time

import yaml


def resident_settings():
    profile = Path(__file__).resolve().parents[1] / "ai_new/modules/agent_common/config/data/pc-model.yaml"
    config = yaml.safe_load(profile.read_bytes())
    pc = config["llm"]["profiles"]["pc"]
    return {
        "models": {"/api/chat": pc["model"], "/api/embed": config["todos"]["embedding_model"]},
        "warmup": dict(model=pc["model"], keep_alive=pc["keep_alive"], stream=False,
                       options=dict(num_ctx=pc["context_length"], num_batch=pc["num_batch"])),
    }


class Inference(BaseHTTPRequestHandler):
    models = resident_settings()["models"]
    disable_nagle_algorithm = True
    protocol_version = "HTTP/1.1"
    timeout = 300

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path not in ("/api/tags", "/api/ps"):
            return self.send_error(404)
        self.forward(None)

    def do_POST(self):
        if self.path not in self.models:
            return self.send_error(404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size < 1 or self.headers.get("Transfer-Encoding"):
                raise ValueError()
            body = self.rfile.read(size)
            request = json.loads(body)
            if not isinstance(request, dict) or request.get("model") != self.models[self.path]:
                raise ValueError()
        except ValueError:
            return self.send_error(400, "Check the PC inference model and request body")
        self.forward(body)

    def forward(self, body):
        port = 11435 if self.path in ("/api/chat", "/api/ps") else 11434
        upstream = HTTPConnection("127.0.0.1", port, timeout=3 if self.command == "GET" else 300)
        started = False
        try:
            upstream.request(self.command, self.path, body, {"Content-Type": "application/json"})
            reply = upstream.getresponse()
            self.send_response(reply.status)
            self.send_header("Content-Type", reply.getheader("Content-Type", "application/json"))
            self.send_header("Transfer-Encoding", "chunked")
            self.send_header("X-Hive-Relay", "1")
            self.end_headers()
            started = True
            while block := reply.read1(65536):
                self.wfile.write(b"%x\r\n" % len(block) + block + b"\r\n")
            if reply.length:
                self.close_connection = True
                return
            self.wfile.write(b"0\r\n\r\n")
        except (OSError, HTTPException):
            self.close_connection = True
            if not started:
                self.send_error(502, "PC Ollama unavailable")
        finally:
            upstream.close()


def reconnect(args):
    """Reconnect the transport only. Never resubmit an inference request."""
    delay = 1
    while True:
        opened = time.monotonic()
        try:
            with subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as link:
                code = link.wait()
            logging.warning("Inference link closed with status %s.", code)
        except OSError as error:
            logging.warning("Could not start the inference link: %s", error)
        if time.monotonic() - opened >= 60:
            delay = 1
        time.sleep(delay)
        delay = min(30, delay * 2)


def serve(host):
    with ThreadingHTTPServer(("127.0.0.1", 11439), Inference) as proxy:
        threading.Thread(target=proxy.serve_forever, daemon=True).start()
        args = ["ssh", "-NT", "-C", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
                "-o", "ConnectTimeout=10", "-o", "ExitOnForwardFailure=yes",
                "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3",
                "-R", "127.0.0.1:11434:127.0.0.1:11439", host]
        try:
            reconnect(args)
        finally:
            proxy.shutdown()


if __name__ == "__main__":
    if sys.argv[1:] == ["--warmup"]:
        print(json.dumps(resident_settings()["warmup"]))
    else:
        serve(sys.argv[1])
