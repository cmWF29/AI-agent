"""常驻执行节点进程：真实监听端口、上报真实宿主容量、接收并执行真实作业。

与控制面解耦：节点只做出站 HTTP 注册/心跳（``scripts/push_node_client.py``），
同时在自己的 loopback 端口暴露健康探针与作业入口，控制面/运维不需要反向连进来。

用法::

    python3 scripts/node_agent.py --base http://127.0.0.1:8787 \
        --node dev-node-2 --port 9100 --workdir /tmp/hive/dev-node-2

作业入口 ``POST /exec``：``{"argv": [...], "timeout": 秒}``，只在该节点工作目录内执行，
返回真实退出码、stdout/stderr 与耗时；不做任何 mock 输出。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from push_node_client import PushNodeClient  # noqa: E402


def host_capacity(workdir: Path) -> dict:
    """读宿主真实容量：CPU 核数、物理内存、工作目录所在盘余量。

    Windows 没有 ``/proc/meminfo``，早先直接回落成 ``memory_mb: 0`` —— 容量上报是
    调度挑节点的依据，0 会被当成"没内存"绕过。这里按平台各取一次。
    """
    mem_kb = 0
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                mem_kb = int(line.split()[1])
                break
    except OSError:
        mem_kb = 0
    if not mem_kb and os.name == "nt":
        try:
            import ctypes

            class _MemStatus(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong),
                            ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

            status = _MemStatus()
            status.dwLength = ctypes.sizeof(_MemStatus)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                mem_kb = int(status.ullTotalPhys // 1024)
        except (AttributeError, OSError, ValueError):
            mem_kb = 0
    try:
        free = shutil.disk_usage(str(workdir)).free
    except OSError:
        free = 0
    return {
        "cpu": os.cpu_count() or 1,
        "memory_mb": int(mem_kb // 1024),
        "disk_mb": int(free // (1024 * 1024)),
    }


def host_load(jobs_running: int) -> dict:
    """读宿主真实负载采样（1 分钟均值），附当前在跑作业数。

    ``os.getloadavg`` 只有 Unix 有；Windows 上会抛 ``AttributeError``（不是 OSError），
    不接住就把整个节点进程打死（🔴 实测：Windows 节点首次心跳即
    ``AttributeError: module 'os' has no attribute 'getloadavg'``）。Windows 没有等价
    的 1/5/15 均值，如实回 0 并由 ``jobs`` 与容量字段表达负载。
    """
    getter = getattr(os, "getloadavg", None)
    if getter is None:
        one = five = fifteen = 0.0
    else:
        try:
            one, five, fifteen = getter()
        except OSError:
            one = five = fifteen = 0.0
    return {"load1": round(one, 2), "load5": round(five, 2),
            "load15": round(fifteen, 2), "jobs": int(jobs_running)}


class _Handler(BaseHTTPRequestHandler):
    server_version = "AI_NEW-node/0.2"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # 常驻进程不刷访问日志
        pass

    def _json(self, status: int, body: dict) -> None:
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = self.path.rstrip("/")
        if path in ("", "/health"):
            self._json(200, {"ok": True, "node": self.server.node_id,
                             "workdir": str(self.server.workdir),
                             "capacity": self.server.capacity,
                             "load": host_load(self.server.jobs_running)})
            return
        if path == "/jobs":
            self._json(200, {"ok": True, "jobs": list(self.server.jobs)})
            return
        self._json(404, {"ok": False, "code": "not_found"})

    def do_POST(self):
        if self.path.rstrip("/") != "/exec":
            self._json(404, {"ok": False, "code": "not_found"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            self._json(400, {"ok": False, "code": "bad_json"})
            return
        argv = payload.get("argv")
        if not isinstance(argv, list) or not argv:
            self._json(400, {"ok": False, "code": "bad_argv"})
            return
        timeout = float(payload.get("timeout") or 30.0)
        job_id = "job-%d" % int(time.time() * 1000)
        started = time.time()
        self.server.jobs_running += 1
        try:
            proc = subprocess.run(
                [str(a) for a in argv], cwd=str(self.server.workdir),
                capture_output=True, text=True, timeout=timeout)
            result = {
                "ok": proc.returncode == 0,
                "job": job_id,
                "argv": [str(a) for a in argv],
                "exit_code": proc.returncode,
                "stdout": proc.stdout[-8000:],
                "stderr": proc.stderr[-4000:],
                "duration_ms": int((time.time() - started) * 1000),
            }
        except subprocess.TimeoutExpired:
            result = {"ok": False, "job": job_id, "code": "timeout",
                      "duration_ms": int((time.time() - started) * 1000)}
        except OSError as exc:
            result = {"ok": False, "job": job_id, "code": "spawn_failed",
                      "detail": str(exc)}
        finally:
            self.server.jobs_running -= 1
        self.server.jobs.append({k: result.get(k) for k in
                                 ("job", "argv", "ok", "exit_code", "duration_ms")})
        self.server.jobs = self.server.jobs[-20:]
        self._json(200, result)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Hive AI 常驻执行节点")
    ap.add_argument("--base", required=True, help="控制面地址，如 http://127.0.0.1:8787")
    ap.add_argument("--node", required=True, help="节点 id")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=0, help="0 表示随机端口")
    ap.add_argument("--workdir", default="", help="作业工作目录，默认 /tmp/hive/<node>")
    ap.add_argument("--secret", default=os.environ.get("AI_NEW_NODE_TOKEN", ""))
    ap.add_argument("--ttl", type=float, default=30.0, help="租约 TTL 秒")
    ap.add_argument("--interval", type=float, default=2.0, help="心跳间隔秒")
    ap.add_argument("--role", default="executor", choices=["entry", "executor"],
                    help="节点角色：entry=对公网暴露的入口，executor=内网执行节点")
    ap.add_argument("--public-exposed", action="store_true",
                    help="该节点是否对公网暴露（entry 传 true，executor 缺省不暴露）")
    ap.add_argument("--region", default="", help="区域标记，如 cn-east")
    ap.add_argument("--transport", default="http", help="端点传输方式：http / unix / direct")
    ap.add_argument("--patrol", action="store_true", help="Enable local model patrol workers")
    args = ap.parse_args(argv)

    workdir = Path(args.workdir or ("/tmp/hive/" + args.node)).resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    capacity = host_capacity(workdir)

    server = ThreadingHTTPServer((args.host, args.port), _Handler)
    server.node_id = args.node
    server.workdir = workdir
    server.capacity = capacity
    server.jobs_running = 0
    server.jobs = []
    port = server.server_address[1]
    endpoint = "http://%s:%d" % (args.host, port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(json.dumps({"event": "listen", "node": args.node, "endpoint": endpoint,
                      "capacity": capacity}, ensure_ascii=False), flush=True)

    client = PushNodeClient(
        args.base, args.node, args.secret, endpoint=endpoint, transport=args.transport,
        role=args.role, public_exposed=args.public_exposed, region=args.region,
        capacity=capacity, lease_ttl=args.ttl,
        interval=args.interval, backoff_base=0.5, backoff_max=4.0)
    if args.patrol or (workdir / "patrol.enabled").is_file():
        from patrol_worker import start
        start(args, server)
    try:
        # 每轮心跳前把真实负载塞给客户端：run() 内的 heartbeat(self.load) 用它上报
        client.run(beat_hook=lambda: setattr(client, "load", host_load(server.jobs_running)))
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
