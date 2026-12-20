"""Run acceptance checks with python test_start.py [--only CHECK] [--smoke].

This script drives verification. The other entry point, agent_start.py,
starts the application.

See agent_test/data/checks.yaml for the static and runtime checks.
Smoke mode starts agent_start.py with temporary data and a free port.
  Wait for readiness and inspect health, modules, requirements, hooks and logs.
  Stop the temporary process after checking the assembled application.
"""
import importlib
import json
import os
import shutil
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


def _get(url, path, token=""):
    req = urllib.request.Request(url + path, headers={"X-Auth-Token": token} if token else {})
    return json.load(urllib.request.urlopen(req, timeout=5))


def _stage(dest):
    """Stage each module’s data under the matching module path in dest."""
    modules = ROOT / "ai_new" / "modules"
    for group in sorted(p for p in modules.iterdir() if p.is_dir()):
        for module in sorted(p for p in group.iterdir() if p.is_dir() and not p.name.startswith("__")):
            src = module / "data"
            if src.is_dir():
                shutil.copytree(src, dest / group.name / module.name, dirs_exist_ok=True)


def smoke():
    """Launch the real entry point, check readiness and console output, then stop it."""
    workdir = Path(tempfile.mkdtemp(prefix="ai_new_smoke_"))
    data = workdir / "data"
    _stage(data)
    port = _free_port()
    config = data / "agent_common" / "config" / "config.json"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(json.dumps({
        "server": {"host": "127.0.0.1", "port": port, "token": ""},
        "tickets": {"stall_check": {"enabled": False}},
    }), encoding="utf-8")

    env = dict(os.environ, AI_NEW_DATA=str(data), AI_NEW_PORT=str(port))
    proc = subprocess.Popen([sys.executable, str(ENTRY)], cwd=str(ROOT), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    base = "http://127.0.0.1:%d" % port
    failures = []
    try:
        live = None
        for _ in range(100):
            if proc.poll() is not None:
                break
            try:
                live = _get(base, "/api/health/live")
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.1)
        if not live:
            out, err = proc.communicate(timeout=5)
            return ["agent_start.py failed to start.\n%s\n%s" % (out[-1500:], err[-1500:])]
        print("  Process %s reported ready at %s" % (proc.pid, live))

        modules = _get(base, "/api/health/self")["modules"]
        # Derive the expected set from disk to expose both missing and extra modules.
        mod_root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ai_new", "modules")
        expected = sorted(d for d in os.listdir(mod_root)
                          if os.path.isdir(os.path.join(mod_root, d)) and not d.startswith("_"))
        got = sorted(str(m).split(".")[-1] for m in modules)
        print("  Modules: %d (on disk %d)" % (len(got), len(expected)))
        if got != expected:
            failures.append("Module mismatch. Missing %s / extra %s"
                            % (sorted(set(expected) - set(got)), sorted(set(got) - set(expected))))

        demands = _get(base, "/api/demand_engine/list")
        points = _get(base, "/api/hooks/points")
        print("  Requirements: %s | hook points: %d" % ([d["id"] for d in demands], len(points)))
        # Every subscription must resolve and every declared hook must have a subscriber.
        declared = {p["name"] for p in points}
        subscribed = set()
        for rec in demands:
            if rec.get("enabled", True):
                subscribed.update(rec.get("on") or [])
        unknown = sorted(subscribed - declared)
        orphan = sorted(declared - subscribed)
        if unknown:
            failures.append("Subscriptions to undeclared hooks: %s" % unknown)
        if orphan:
            failures.append("Hooks without a subscribing requirement: %s" % orphan)

        page = urllib.request.urlopen(base + "/", timeout=5).read().decode("utf-8")
        print("  Console: %d characters, title present %s" % (len(page), "Hive AI" in page))
        if "Hive AI" not in page:
            failures.append("The console home page is empty. Check web.asset.")

        log = data / "agent_common" / "ops" / "logs" / "app.jsonl"
        print("  Operations log: %s lines (expect none without a subscriber)"
              % (len(log.read_text(encoding="utf-8").strip().splitlines())
                 if log.is_file() else 0))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:  # noqa: PERF203
            proc.kill()
        shutil.rmtree(workdir, ignore_errors=True)
    return failures


def main(argv=None):
    argv = list(argv or [])
    code = importlib.import_module("ai_new.modules.agent_test").main([arg for arg in argv if arg != "--smoke"])
    if "--smoke" in argv:
        print("\n== smoke (launching agent_start.py)")
        problems = smoke()
        for problem in problems:
            print("  !! %s" % problem)
        print("  Smoke result: %s" % ("PASS" if not problems else "FAIL"))
        if problems:
            code = 1
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
