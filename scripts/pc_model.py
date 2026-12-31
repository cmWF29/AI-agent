"""Bind the PC resident and relay to the same deployment settings."""
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
from urllib.request import urlopen

import yaml

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if __name__ == "__main__" and sys.argv[1:2] == ["--resident"] and os.environ.get("AI_NEW_DATA"):
    # The resident can start before the console at sign-in. Stage the matching
    # profile before importing hive_policy, which pins its revision at import.
    from ai_new.modules.agent_common.boot.private._release import sync_root
    sync_root(Path(os.environ["AI_NEW_DATA"]))
from hive_policy import (demand_directory, embedding_request, model_window, pc_ports, policy, resident_options, settings_path,
                         startup_settings)



def resident_settings():
    directory = demand_directory()
    profile = settings_path(directory).with_name("pc-model.yaml")
    config = yaml.safe_load(profile.read_bytes())
    pc = config["llm"]["profiles"]["pc"]
    pc = {**policy.pc.llm.profiles.pc.values(), **pc}
    overrides = startup_settings(directory)
    for name in ("model", "keep_alive", "context_length", "num_batch", "timeout"):
        key = "profile.pc." + name
        if key in overrides:
            pc[name] = overrides[key]
    todos = {**policy.pc.todos.values(), **config["todos"]}
    for key, value in overrides.items():
        if key.startswith("todos.embedding_"):
            todos[key.removeprefix("todos.")] = value
    config["ports"] = pc_ports({**policy.pc.ports.values(), **config["ports"]})
    for group in ("resident", "relay"):
        config[group].update(getattr(policy.pc, group).values())
    native = pc["model"] == config["resident"]["native_model"]
    if native and (window := model_window(pc, policy, managed=True)):
        pc["context_length"] = window["context_length"]
    return {
        "ports": config["ports"],
        "native": native,
        "tool_delimiters": pc.get("tool_delimiters") or {},
        "resident": config["resident"],
        "reranker": policy.reranker.values(),
        "reranker_model": policy.reranker_model.values(),
        "relay": config["relay"],
        "timeout": pc["timeout"],
        "models": {"/api/chat": pc["model"], "/api/embed": todos["embedding_model"]},
        "embedding": embedding_request(todos, [todos["embedding_model"]]),
        "warmup": dict(model=pc["model"], keep_alive=pc["keep_alive"], stream=False,
                       options=resident_options(pc)),
    }


SETTINGS = resident_settings()
PORTS = SETTINGS["ports"]
RELAY = SETTINGS["relay"]


def request_bytes(headers):
    lengths = headers.get_all("Content-Length", [])
    if len(lengths) != 1 or "Transfer-Encoding" in headers or not lengths[0].isdecimal():
        raise ValueError()
    size = int(lengths[0])
    if not 0 < size <= RELAY["request_bytes"]:
        raise ValueError()
    return size


def server_installation(ollama, resident, *, cuda):
    """Resolve the same bundled server and backend for every CUDA child."""
    binary = Path(ollama).resolve(strict=True).parent / resident["decoder_binary"]
    spec = dict(binary=str(binary))
    dependencies = [binary]
    if cuda:
        accelerator = binary.parent / resident["accelerator"]
        backend = accelerator / "ggml-cuda.dll"
        dependencies.append(backend)
        spec.update(backend=str(backend), accelerator=str(accelerator))
    for path in dependencies:
        if not path.is_file():
            raise ValueError(f"Missing resident dependency {path}. Check the installed Ollama bundle.")
    return spec


def decoder_command(ollama, models, settings):
    """Resolve the installed manifest without starting Ollama or duplicating its weights."""
    resident = settings["resident"]
    warmup = settings["warmup"]
    name, _, tag = warmup["model"].partition(":")
    if not all(re.fullmatch(r"[A-Za-z0-9][\w.-]*", value) for value in (name, tag)):
        raise ValueError("The managed decoder requires a locally installed library model and tag.")
    root = Path(models).resolve(strict=True)
    manifest = root / "manifests-v2/ollama.com/library" / name / tag
    try:
        payload = manifest.read_bytes()
    except FileNotFoundError:
        manifest = root / "manifests/registry.ollama.ai/library" / name / tag
        payload = manifest.read_bytes()
    layers = json.loads(payload)["layers"]
    weights = [layer for layer in layers if layer["mediaType"] == "application/vnd.ollama.image.model"]
    if len(weights) != 1 or not re.fullmatch(r"sha256:[0-9a-f]{64}", weights[0]["digest"]):
        raise ValueError(f"Expected one model blob in {manifest}.")
    layer = weights[0]
    blob = root / "blobs" / layer["digest"].replace(":", "-")
    if not blob.is_file() or blob.stat().st_size != layer["size"]:
        raise ValueError(f"Missing or incomplete model blob for {manifest}.")
    spec = server_installation(ollama, resident, cuda=True)
    options = warmup["options"]
    slots, batch = resident["parallel"], options["num_batch"]
    total_context = str(options["num_ctx"] * slots)
    scaling = []
    if settings["native"] and (window := model_window(warmup, policy, managed=True)):
        original = window["yarn_original_context"]
        if options["num_ctx"] > original:
            scaling = ["--rope-scaling", "yarn", "--rope-scale", str(window["context_length"] // original),
                       "--yarn-orig-ctx", str(original)]
    command = [
        "--model", str(blob), "--host", "127.0.0.1", "--port", str(settings["ports"]["decoder"]),
        "--offline", "--no-webui", "--no-jinja", "--chat-template", "chatml",
        "--ctx-size", total_context, "--parallel", str(slots),
        *scaling,
        *(["--cont-batching", "--no-kv-unified", "--slots"] if slots > 1 else []),
        "--slot-prompt-similarity", str(resident["slot_prompt_similarity"]),
        "--fit", "on", "--fit-ctx", total_context, "--fit-target", str(resident["fit_target_mib"]),
        "--batch-size", str(batch), "--ubatch-size", str(min(batch, resident["ubatch_size"])),
        "--load-mode", "none",
        "--cache-type-k", resident["kv_cache"], "--cache-type-v", resident["kv_cache"],
        "--flash-attn", "on" if resident["flash_attention"] else "off",
    ]
    return dict(spec, arguments=subprocess.list2cmdline(command))


def hub_cache():
    cache = Path(os.getenv("XDG_CACHE_HOME", Path.home() / ".cache"))
    home = Path(os.getenv("HF_HOME", cache / "huggingface"))
    return Path(os.getenv("HF_HUB_CACHE") or os.getenv("HUGGINGFACE_HUB_CACHE") or home / "hub").expanduser()


def verify_weights(path, digest, header=None):
    with path.open("rb") as stream:
        if header is not None:
            if stream.read(len(header)) != header:
                raise ValueError(f"Reranker header mismatch for {path}. Check the template and derived SHA-256.")
            stream.seek(0)
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"Reranker SHA-256 mismatch for {path}. Check the pinned weights and cache.")


def reranker_weights(settings):
    """Reuse the exact Hub snapshot or blob. Publish a download only after verification."""
    pin = settings["reranker_model"]
    repo, revision, filename, digest = (pin[k] for k in ("repository", "revision", "filename", "sha256"))
    if (not re.fullmatch(r"[\w-]+/[\w.-]+", repo) or repo.endswith(("/.", "/.."))
            or not re.fullmatch(r"[a-f0-9]{40}", revision) or not re.fullmatch(r"[\w.-]+\.gguf", filename)
            or not re.fullmatch(r"[a-f0-9]{64}", digest)):
        raise ValueError("Invalid reranker model pin in platform-contract.yaml.")
    hub = hub_cache() / ("models--" + repo.replace("/", "--"))
    snapshot = hub / "snapshots" / revision / filename
    blob = hub / "blobs" / digest

    for path in (snapshot, blob):
        if path.is_file():
            verify_weights(path, digest)
            return path
    if os.getenv("HF_HUB_OFFLINE", "").lower() in ("1", "true", "yes", "on"):
        raise FileNotFoundError(f"Offline mode requires the pinned reranker in {snapshot} or {blob}.")
    blob.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://huggingface.co/{repo}/resolve/{revision}/{filename}"
    with tempfile.TemporaryDirectory(dir=blob.parent) as temporary:
        pending = Path(temporary) / filename
        with urlopen(url, timeout=settings["reranker"]["download_timeout_seconds"]) as response, pending.open("wb") as target:
            shutil.copyfileobj(response, target)
        verify_weights(pending, digest)
        pending.replace(blob)
    return blob


def reranker_gguf(settings):
    """Patch only the pinned GGUF v3 string. Tensor offsets are relative to the aligned data start."""
    pin = settings["reranker_model"]
    digest, template = pin["derived_sha256"], pin["template"]
    size, alignment = pin["header_bytes"], pin["alignment"]
    if (not re.fullmatch(r"[a-f0-9]{64}", digest) or digest == pin["sha256"]
            or size <= 0 or alignment <= 0 or template.count("{query}") != 1 or template.count("{document}") != 1):
        raise ValueError("Check the reranker GGUF layout, template and derived SHA-256 in platform-contract.yaml.")
    target = hub_cache() / "hive-rerank" / f"{digest}.gguf"
    with reranker_weights(settings).open("rb") as source:
        header = source.read(size)
        length = struct.Struct("<Q")
        key = b"tokenizer.chat_template.rerank"
        field = length.pack(len(key)) + key + b"\x08\x00\x00\x00"  # GGUF_TYPE_STRING
        prefix, found, tail = header.partition(field)
        if (not header.startswith(b"GGUF\x03\x00\x00\x00") or len(header) != size
                or not found or field in tail or len(tail) < length.size
                or source.read(-size % alignment) != bytes(-size % alignment)):
            raise ValueError("Check the pinned GGUF header, rerank metadata and tensor alignment.")
        end = length.size + length.unpack_from(tail)[0]
        if end > len(tail):
            raise ValueError("Truncated GGUF rerank template.")
        replacement = template.encode("utf-8")
        header = prefix + field + length.pack(len(replacement)) + replacement + tail[end:]
        header += bytes(-len(header) % alignment)
        if target.is_file():
            verify_weights(target, digest, header)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
                pending = Path(temporary) / target.name
                with pending.open("wb") as output:
                    output.write(header)
                    shutil.copyfileobj(source, output)
                verify_weights(pending, digest, header)
                pending.replace(target)
    return target


def reranker_command(ollama, settings):
    """The ranking server owns a distinct loopback port and no chat state."""
    rank = settings["reranker"]
    cuda = bool(rank["gpu_layers"])
    model = settings["reranker_model"]
    if cuda and rank["kv_cache"] not in model["gpu_kv_formats"]:
        raise ValueError(f"Unsupported GPU rank cache for {model['filename']}. "
                         f"Choose reranker.kv_cache from {model['gpu_kv_formats']}.")
    spec = server_installation(ollama, settings["resident"], cuda=cuda)
    spec.update(model_path=str(reranker_gguf(settings).absolute()), model_alias=model["derived_sha256"])
    command = [
        "--model", spec["model_path"], "--alias", spec["model_alias"], "--offline", "--host", "127.0.0.1",
        "--port", str(settings["ports"]["reranker"]), "--no-webui", "--reranking",
        "--pooling", "rank", "--embedding", "--ctx-size", str(rank["context_tokens"] * rank["parallel"]),
        "--batch-size", str(rank["batch_tokens"]), "--ubatch-size", str(rank["ubatch_tokens"]),
        "--parallel", str(rank["parallel"]), "--threads", str(rank["threads"]),
        "--fit", "off", "--device", "CUDA0" if cuda else "none", "-ngl", str(rank["gpu_layers"]),
    ]
    if cuda:
        command.extend(["--flash-attn", "on" if rank["flash_attention"] else "off",
                        "--cache-type-k", rank["kv_cache"], "--cache-type-v", rank["kv_cache"]])
    return dict(spec, arguments=subprocess.list2cmdline(command))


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
            size = request_bytes(self.headers)
            body = self.rfile.read(size)
            if len(body) != size:
                raise ValueError()
            request = json.loads(body)
            if not isinstance(request, dict) or request.get("model") != self.models[self.path]:
                raise ValueError()
        except ValueError:
            return self.send_error(400, "Check the PC inference model and request body")
        self.forward(body)

    def forward(self, body):
        chat = self.path in ("/api/chat", "/api/ps")
        port = PORTS["native" if chat and SETTINGS["native"] else "ollama"]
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
                self.send_error(502, "PC inference service unavailable")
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
    elif sys.argv[1:2] == ["--resident"]:
        if SETTINGS["native"]:
            SETTINGS["decoder"] = decoder_command(*sys.argv[2:], SETTINGS)
        SETTINGS["rank_server"] = reranker_command(sys.argv[2], SETTINGS)
        print(json.dumps(SETTINGS))
    else:
        serve(sys.argv[1])
