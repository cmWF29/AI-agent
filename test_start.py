"""Run acceptance checks with python test_start.py [--only CHECK] [--smoke] [--browser].

This script drives verification. The other entry point, agent_start.py,
starts the application.

See agent_test/data/checks.yaml for the static and runtime checks.
Smoke mode starts agent_start.py with temporary data and a free port.
  Verify the console and its bootstrap requests before and after a restart.
"""

from hive_policy import policy
import importlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

ENTRY = ROOT / "agent_start.py"


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _ready(base):
    import yaml
    request = urllib.request.Request
    with urllib.request.urlopen(base + "/", timeout=policy.acceptance.page_seconds) as response:
        page = response.read().decode("utf-8")
    if "<title>Hive</title>" not in page or 'id="tickets"' not in page:
        raise ValueError("Missing Hive console")
    for name in ("projects-list", "ticket-models", "auth-status"):
        req = request(base + "/api/rpc/demand_engine/run",
                      headers={"Content-Type": "application/yaml"},
                      data=json.dumps(dict(id=name, input={})).encode())
        with urllib.request.urlopen(req, timeout=policy.acceptance.api_seconds) as response:
            reply = yaml.safe_load(response.read())
        if not reply.get("ok") or not isinstance(reply.get("result"), dict):
            raise ValueError(f"Console bootstrap failed at {name}")


def _cycle(port, data):
    env = dict(os.environ, AI_NEW_DATA=str(data), AI_NEW_PORT=str(port))
    with tempfile.TemporaryFile() as output:
        proc = subprocess.Popen([sys.executable, "-B", str(ENTRY)], cwd=ROOT, env=env,
                                stdout=output, stderr=subprocess.STDOUT)
        reason = "Process exited before the console became ready."
        try:
            deadline = time.monotonic() + policy.acceptance.startup_seconds
            while proc.poll() is None and time.monotonic() < deadline:
                try:
                    _ready(f"http://127.0.0.1:{port}")
                    print(f"  Process {proc.pid} served the console and bootstrap requests.")
                    return []
                except (OSError, ValueError) as exc:
                    reason = str(exc)
                    time.sleep(policy.acceptance.probe_interval)
        finally:
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=policy.acceptance.shutdown_seconds)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=policy.acceptance.shutdown_seconds)
        output.seek(0)
        return [reason, output.read().decode("utf-8", errors="replace")[-policy.acceptance.diagnostic_chars:]]


def smoke():
    from ai_new.modules.agent_test.private._fixtures import stage, write_config
    with tempfile.TemporaryDirectory(prefix="hive-smoke-") as directory:
        data = stage(Path(directory) / "data")
        port = _free_port()
        if any((data / "agent/logs/sessions").glob("*.yaml")):
            return ["Unexpected session data in the startup fixture."]
        write_config(data, dict(server=dict(host="127.0.0.1", port=port, auth=dict(enabled=False))))
        return _cycle(port, data) or _cycle(port, data)


def main(argv=None):
    argv = list(argv or [])
    code = importlib.import_module("ai_new.modules.agent_test").main([arg for arg in argv if arg not in ("--smoke", "--browser")])
    if "--smoke" in argv:
        print("\n== smoke (launching agent_start.py)")
        problems = smoke()
        for problem in problems:
            print("  !! %s" % problem)
        print("  Smoke result: %s" % ("PASS" if not problems else "FAIL"))
        if problems:
            code = 1
    if "--browser" in argv:
        from ai_new.modules.agent_test.private.test_web_panel import browser_acceptance
        browser_acceptance()
        print("  Browser result: PASS")
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
