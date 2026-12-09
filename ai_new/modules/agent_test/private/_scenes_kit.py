"""逐需求场景用例的公共工具：真装配、真进程、令牌取证、盘上完整性检查。

每个单点用例只碰"自己这条需求"的令牌，所以共用一个装配也不会互相污染。
"""
from __future__ import annotations

import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.boot.private._boot import _build as build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from _fixtures import stage, write_config  # noqa: E402

CASES = ROOT / "ai_new/modules/agent_test/data/demand-cases.yaml"


def load_cases():
    rec = yaml.safe_load(CASES.read_text(encoding="utf-8")) or {}
    return rec.get("cases") or {}


def free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def make_root():
    tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    root = Path(tmp.name)
    stage(root)
    write_config(root, {
        "server": {"host": "127.0.0.1", "port": 0, "token": "t"},
        "llm": {"base_url": "http://stub.local/v1", "api_key": "k", "model": "stub"},
        "tickets": {"stall_check": {"enabled": False}},
    })
    return tmp, root


def boot(root):
    os.environ["AI_NEW_DATA"] = str(root)
    ctx = Context(root)
    loaded = build(ctx)
    return ctx, loaded


def stop(ctx):
    rt = getattr(ctx, "runtime", None)
    if rt is not None:
        try:
            for key in list(rt.active_keys()):
                rt.stop(key)
        except Exception:  # noqa: BLE001
            pass
    http = getattr(ctx, "http", None)
    if http is not None:
        try:
            http.shutdown()
            http.server_close()
        except Exception:  # noqa: BLE001
            pass


def spawn(root, port):
    env = dict(os.environ, AI_NEW_DATA=str(root), AI_NEW_PORT=str(port),
               AI_NEW_STUB="1", PYTHONPATH=str(ROOT))
    log_path = root / ("svc-%d.log" % port)
    log = open(str(log_path), "wb")
    proc = subprocess.Popen([sys.executable, str(ROOT / "agent_start.py")],
                            cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    deadline = time.time() + 90
    while time.time() < deadline:
        if proc.poll() is not None:
            break
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
            conn.request("GET", "/api/health/live")
            resp = conn.getresponse()
            resp.read()
            conn.close()
            if resp.status == 200:
                return proc, log
        except Exception:  # noqa: BLE001
            time.sleep(0.2)
    proc.kill()
    try:
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-800:]
    except Exception:  # noqa: BLE001
        tail = ""
    raise AssertionError("服务没起来: %s" % tail)


def http_status(port, path, timeout=5):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        return resp.status, resp.read()
    finally:
        conn.close()


def tokens(case, tag):
    """这条需求的取证令牌：从它自己的 payload 里挑一个字符串字段注入。"""
    field = case.get("token_field") or ""
    if not field:
        return []
    out = []
    for i in range(4):
        out.append("tk|%s|%s|%d" % (case.get("did"), tag, i))
    return out


def payload_with(case, token=None):
    p = dict(case.get("payload") or {})
    field = case.get("token_field") or ""
    if token and field:
        p[field] = token
    return p


def call_once(ctx, case, token=None):
    """跑一次这条需求的第一步：返回 (ok, errcode_or_None)。"""
    payload = payload_with(case, token)
    try:
        if case.get("mode") == "view":
            ctx.api.call("demand_engine.view_spec", {"key": case.get("view_key")}, caller=None)
        else:
            ctx.api.call(case.get("call"), payload, caller=None)
        return True, None
    except ctx.ApiError as exc:
        code = getattr(exc, "code", None) or "ApiError"
        return False, str(code)
    except Exception as exc:  # noqa: BLE001
        return None, type(exc).__name__


def scan(root, needle):
    """数令牌在数据根里出现几次，并返回命中文件。"""
    hits, files = 0, []
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix in (".log", ".tmp"):
            if p.suffix == ".tmp":
                files.append(p)
            continue
        try:
            if p.stat().st_size > 8 * 1024 * 1024:
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:  # noqa: BLE001
            continue
        n = text.count(needle)
        if n:
            hits += n
            files.append(p)
    return hits, files


def valid_files(files):
    """需求动过的文件必须是完整的一版：.json 要能解析且非空；锁文件本来就空，跳过。"""
    bad = []
    for p in files:
        if p.suffix == ".lock" or p.name.endswith(".lock"):
            continue
        if not p.exists():
            continue  # 快照与读取之间被轮转掉的文件，不算"撕坏"
        try:
            raw = p.read_text(encoding="utf-8", errors="ignore")
        except Exception as exc:  # noqa: BLE001
            bad.append("%s: %s" % (p.name, exc))
            continue
        if p.suffix == ".json" and not raw.strip():
            bad.append("%s: 空 JSON" % p.name)
        elif p.suffix in (".json", ".yaml"):
            # 这套存储的 .json 落盘其实是 YAML 文本，按 YAML 解析才是对的完整性判据。
            try:
                yaml.safe_load(raw) if raw.strip() else {}
            except Exception:  # noqa: BLE001
                bad.append("%s: 结构被撕成半截" % p.name)
    return bad


def orphan_tmp(root):
    return [p for p in root.rglob("*.tmp")]


def run_threads(fn, n=4):
    """起 n 个真线程同时跑 fn(i)，返回结果与异常。"""
    out, errors = [], []
    lock = threading.Lock()

    def wrap(i):
        try:
            r = fn(i)
            with lock:
                out.append(r)
        except Exception as exc:  # noqa: BLE001
            with lock:
                errors.append(type(exc).__name__)

    threads = [threading.Thread(target=wrap, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return out, errors


SKIP_SUFFIX = (".log", ".tmp")


def snapshot(root):
    """数据根快照：只记普通文件的 size/mtime/行数，用来判断"这条需求到底动了哪些盘"。"""
    out = {}
    for p in root.rglob("*"):
        if not p.is_file() or p.name.startswith("svc-") or p.suffix in SKIP_SUFFIX:
            continue
        try:
            st = p.stat()
            lines = 0
            if st.st_size <= 8 * 1024 * 1024:
                lines = p.read_text(encoding="utf-8", errors="ignore").count("\n")
            out[str(p.relative_to(root))] = (st.st_size, st.st_mtime_ns, lines)
        except Exception:  # noqa: BLE001
            continue
    return out


def changed(before, after):
    """新增或内容变大/改过的文件（按路径）。"""
    out = []
    for path, meta in after.items():
        old = before.get(path)
        if old is None or old[:2] != meta[:2]:
            out.append(path)
    return out


def file_lines(root, rel):
    return (root / rel).read_text(encoding="utf-8", errors="ignore").count("\n")


def _lookup(path, env):
    cur = env
    for part in str(path).split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def _resolve(node, env):
    """把需求 with 里的 get/lit 树按当前环境求值。"""
    if isinstance(node, dict):
        if "get" in node and len(node) == 1:
            return _lookup(node["get"], env)
        if "lit" in node and len(node) == 1:
            return node["lit"]
        return {k: _resolve(v, env) for k, v in node.items()}
    if isinstance(node, list):
        return [_resolve(x, env) for x in node]
    return node


def run_chain(ctx, case, payload=None):
    """按需求自己声明的 do 链逐步执行（不是只跑第一步）。

    返回 (ok, 最后一版输出或错误码)：链上任何一步抛 ApiError 都算结构化失败。
    """
    env = {"input": dict(payload if payload is not None else (case.get("payload") or {}))}
    last = None
    steps = case.get("steps") or []
    if not steps:
        steps = [{"call": case.get("call") or "", "with": {}, "as": ""}]
    for st in steps:
        name = st.get("call") or ""
        args = _resolve(st.get("with") or {}, env)
        try:
            last = ctx.api.call(name, args if isinstance(args, dict) else {}, caller=None)
        except ctx.ApiError as exc:
            return False, str(getattr(exc, "code", "") or exc)
        except Exception as exc:  # noqa: BLE001
            return None, type(exc).__name__
        if st.get("as"):
            env[str(st["as"])] = last
    return True, last
