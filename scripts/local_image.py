"""Run a local image service or deliver its output into the calling workspace."""
import base64
import binascii
import json
import subprocess
import sys
import uuid
from http.client import HTTPConnection, HTTPException
from pathlib import Path

import yaml

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hive_policy import module_text, policy, valid_image_arguments



def server_command(root, config):
    return [str(root / config["server"]), "--listen-ip", "127.0.0.1",
            "--listen-port", str(config["port"]), "--api-key-file", str(root / "service.key"),
            "--autodl", "off", *config["arguments"]]


def serve(root, config):
    argv = server_command(root, config)
    with (root / "service.log").open("wb") as stream:
        return subprocess.call(argv, cwd=root, stdout=stream, stderr=stream,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def decode_png(encoded):
    if not isinstance(encoded, str):
        raise ValueError(module_text("agent_common/tools", "renderer_base64"))
    payload = encoded.removeprefix("data:image/png;base64,")
    data = base64.b64decode(payload, validate=True)
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or not data.endswith(b"IEND\xaeB`\x82"):
        raise ValueError(module_text("agent_common/tools", "renderer_png", size=len(data)))
    return data


def render(root, config, prompt):
    key = (root / "service.key").read_text(encoding="ascii").strip()
    if not key:
        raise ValueError(module_text("agent_common/tools", "renderer_credential"))
    body = json.dumps(dict(config["render"], prompt=prompt), ensure_ascii=False).encode()
    conn = HTTPConnection("127.0.0.1", config["port"], timeout=config["timeout"])
    try:
        conn.request("POST", "/sdapi/v1/txt2img", body, {
            "Content-Type": "application/json", "Authorization": "Bearer " + key})
        response = conn.getresponse()
        raw = response.read()
        if response.status != 200:
            raise ValueError(module_text("agent_common/tools", "renderer_http", status=response.status, detail=raw[:policy.net.renderer_error_chars].decode(errors='replace')))
    finally:
        conn.close()
    result = json.loads(raw)
    outputs = result.get("images") if isinstance(result, dict) else None
    if not isinstance(outputs, list) or not outputs:
        raise ValueError(module_text("agent_common/tools", "renderer_empty"))
    paths = []
    for data in map(decode_png, outputs):
        path = Path("image-" + uuid.uuid4().hex + ".png")
        with path.open("xb") as stream:
            stream.write(data)
        paths.append(dict(path=path.name, bytes=len(data)))
    return dict(location="workspace", published=False, images=paths)


def main(argv):
    mode, settings, *values = argv
    path = Path(settings).resolve()
    config = yaml.safe_load(path.read_bytes())
    if mode == "serve":
        return serve(path.parent, config)
    if mode != "render" or not valid_image_arguments(values):
        raise ValueError(module_text("agent_common/tools", "renderer_input"))
    print(json.dumps(render(path.parent, config, values[0])))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, HTTPException, ValueError, binascii.Error) as exc:
        sys.exit(module_text("agent_common/tools", "renderer_error", error=exc))
