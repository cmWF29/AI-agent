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

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hive_policy import demand_directory, pc_ports, policy, settings_path, startup_settings



def resident_settings():
    directory = demand_directory()
    profile = settings_path(directory).with_name("pc-model.yaml")
    config = yaml.safe_load(profile.read_bytes())
    pc = config["llm"]["profiles"]["pc"]
    pc.update(policy.pc.llm.profiles.pc.values())
    overrides = startup_settings(directory)
    for name in ("model", "keep_alive", "context_length", "num_batch", "timeout"):
        key = "profile.pc." + name
        if key in overrides:
            pc[name] = overrides[key]
    if "todos.embedding_model" in overrides:
        config["todos"]["embedding_model"] = overrides["todos.embedding_model"]
    config["ports"] = pc_ports({**policy.pc.ports.values(), **config["ports"]})
    for group in ("resident", "relay"):
        config[group].update(getattr(policy.pc, group).values())
    return {
        "ports": config["ports"],
        "resident": config["resident"],
        "relay": config["relay"],
        "timeout": pc["timeout"],
        "models": {"/api/chat": pc["model"], "/api/embed": config["todos"]["embedding_model"]},
        "warmup": dict(model=pc["model"], keep_alive=pc["keep_alive"], stream=False,
                       options=dict(num_ctx=pc["context_length"], num_batch=pc["num_batch"])),
    }


SETTINGS = resident_settings()
PORTS = SETTINGS["ports"]
RELAY = SETTINGS["relay"]


class Inference(BaseHTTPRequestHandler):
    models = SETTINGS["models"]
    disable_nagle_algorithm = True
    protocol_version = "HTTP/1.1"
    timeout = SETTINGS["timeout"]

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
        port = PORTS["ollama"]
        timeout = RELAY["connect_timeout"] if self.command == "GET" else SETTINGS["timeout"]
        upstream = HTTPConnection("127.0.0.1", port, timeout=timeout)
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
            while block := reply.read1(policy.net.relay_chunk):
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
    delay = RELAY["retry_initial"]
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
        if time.monotonic() - opened >= RELAY["retry_reset"]:
            delay = RELAY["retry_initial"]
        time.sleep(delay)
        delay = min(RELAY["retry_max"], delay * 2)


def serve(host):
    with ThreadingHTTPServer(("127.0.0.1", PORTS["relay"]), Inference) as proxy:
        threading.Thread(target=proxy.serve_forever, daemon=True).start()
        args = ["ssh", "-NT", "-C", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
                "-o", f"ConnectTimeout={RELAY['ssh_timeout']}", "-o", "ExitOnForwardFailure=yes",
                "-o", f"ServerAliveInterval={RELAY['alive_interval']}", "-o", f"ServerAliveCountMax={RELAY['alive_count']}",
                "-R", f"127.0.0.1:{PORTS['forwarded']}:127.0.0.1:{PORTS['relay']}", host]
        try:
            reconnect(args)
        finally:
            proxy.shutdown()


if __name__ == "__main__":
    if sys.argv[1:] == ["--settings"]:
        print(json.dumps(SETTINGS))
    else:
        serve(sys.argv[1])
