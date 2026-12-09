"""通信的服务端：把本进程的路由挂到本机 IPC 上。

三条本机通道，语义都是"消息"，不是"函数调用"：

    unix  本地 socket（AF_UNIX，文件路径，权限 0600）
    tcp   网络 socket（AF_INET，只允许绑 127.0.0.1）
    shm   共享内存信箱（两个 mmap 文件 + flock，请求与应答各一份）

协议统一：4 字节长度前缀 + UTF-8 的 YAML flow 报文；报文是
`{token, route, payload}`，应答是 `{ok, result}` 或 `{ok, error, code}`。
谁提供能力谁起监听：listen 由部署意图编出来，绑定里没出现的通道就不开端口。
"""
from __future__ import annotations

import hmac
import mmap
import os
import socket
import threading
import time
from pathlib import Path

from ai_new.modules.agent_common.plat.private import _lock as plat_lock
from ai_new.modules.agent_common.plat.private import _net as plat_net

from . import _wire

HDR = _wire.HDR               # (length, seq)；与客户端共用一份
SHM_SIZE = 512 * 1024


class Server:
    def __init__(self, ctx):
        self.ctx = ctx
        self._threads = []
        self._stop = threading.Event()
        self._closed = []
        self._unlink = []

    # ---- 对外：按部署意图起监听 ----
    def start(self, listen, kinds):
        """kinds：绑定里实际出现的通道集合，只开用到的那些。"""
        listen = listen or {}
        started = []
        if "unix" in kinds and (listen.get("unix") or {}).get("path"):
            self._start_unix(listen["unix"]["path"])
            started.append({"kind": "unix", "path": listen["unix"]["path"]})
        if "tcp" in kinds and (listen.get("tcp") or {}).get("port"):
            host = listen["tcp"].get("host") or "127.0.0.1"
            port = int(listen["tcp"]["port"])
            self._start_tcp(host, port)
            started.append({"kind": "tcp", "addr": "%s:%d" % (host, port)})
        if "shm" in kinds and (listen.get("shm") or {}).get("dir"):
            self._start_shm(listen["shm"]["dir"])
            started.append({"kind": "shm", "dir": listen["shm"]["dir"]})
        return started

    def stop(self):
        self._stop.set()
        for closer in self._closed:
            try:
                closer()
            except OSError:
                pass
        # 监听 socket 关闭后 accept 线程会醒；显式 join 收口，不依赖解释器退出回收。
        for thread in self._threads:
            if thread.is_alive():
                thread.join(timeout=2.0)
        for path in self._unlink:
            try:
                os.unlink(path)
            except OSError:
                pass

    # ---- 报文处理（三种通道共用）----
    def handle(self, text):
        try:
            rec = self.ctx.codec.yaml_decode(text)["value"] or {}
        except Exception as exc:  # noqa: BLE001
            return self._encode({"ok": False, "error": "报文解码失败: %s" % exc,
                                 "code": "decode_failed"})
        token = ((getattr(self.ctx, "cfg", None) or {}).get("server") or {}).get("token") or ""
        # 常量时间比较：`!=` 会按首字节差异提前返回，同机攻击者可据时延逐步猜令牌（R-07）
        if token and not hmac.compare_digest(str(rec.get("token") or ""), str(token)):
            return self._encode({"ok": False, "error": "令牌不匹配", "code": "unauthorized"})
        route = str(rec.get("route") or "")
        payload = rec.get("payload") or {}
        tid = str(rec.get("trace") or "")
        if tid:
            try:
                self.ctx.api.call("trace.attach", {"trace": tid},
                                  caller="platform:api-server", direct=True)
            except Exception:
                pass
        if not route:
            return self._encode({"ok": False, "error": "缺 route", "code": "bad_request"})
        try:
            result = self.ctx.api.call(route, payload, caller="platform:api-server", direct=True)
            return self._encode({"ok": True, "result": result})
        except Exception as exc:  # noqa: BLE001 —— 远端错误原样回头
            return self._encode({"ok": False, "error": "%s: %s" % (type(exc).__name__, exc),
                                 "code": getattr(exc, "code", "")})

    def _encode(self, value):
        return self.ctx.codec.yaml_encode_flow(value)["text"]

    # ---- unix socket（Windows 退 loopback TCP）----
    def _start_unix(self, path):
        path = str(path)
        if not plat_net.supports_unix_socket():
            self._start_unix_tcp_fallback(path)
            return
        try:
            os.unlink(path)
        except OSError:
            pass
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(path)
        os.chmod(path, 0o600)
        srv.listen(64)
        self._closed.append(srv.close)
        self._unlink = getattr(self, "_unlink", []) + [path]
        t = threading.Thread(target=self._accept, args=(srv,), daemon=True,
                             name="api-unix")
        t.start()
        self._threads.append(t)

    def _start_unix_tcp_fallback(self, unix_path):
        """无 AF_UNIX 的平台：绑 loopback 随机端口，地址写侧车文件供客户端回连。"""
        srv, host, port = plat_net.loopback_listen()
        addr_file = plat_net.addr_file_for(unix_path)
        plat_net.write_addr_file(addr_file, host, port)
        self._closed.append(srv.close)
        self._unlink = getattr(self, "_unlink", []) + [addr_file]
        t = threading.Thread(target=self._accept, args=(srv,), daemon=True,
                             name="api-unix-tcp")
        t.start()
        self._threads.append(t)

    # ---- tcp socket ----
    def _start_tcp(self, host, port):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            srv.bind((host, port))
            srv.listen(64)
        except OSError as exc:
            srv.close()
            raise OSError("tcp 监听绑定失败 %s:%s: %s" % (host, port, exc))
        # 轮询超时：stop() 后 accept 及时退出，不卡在阻塞 accept 上。
        srv.settimeout(plat_net.LISTEN_TIMEOUT)
        self._closed.append(srv.close)
        t = threading.Thread(target=self._accept, args=(srv,), daemon=True,
                             name="api-tcp")
        t.start()
        self._threads.append(t)

    def _accept(self, srv):
        while not self._stop.is_set():
            try:
                conn, _addr = srv.accept()
            except socket.timeout:
                continue  # 轮询超时：回头检查 stop 位，不是连接错误
            except OSError:
                return
            threading.Thread(target=self._serve_one, args=(conn,), daemon=True).start()

    def _serve_one(self, conn):
        try:
            with conn:
                conn.settimeout(30)
                body = _wire.read_frame(conn)
                if body is None:
                    return
                reply = self.handle(body.decode("utf-8", "replace")).encode("utf-8")
                _wire.send_frame(conn, reply)
        except Exception:  # noqa: BLE001 — 单连接异常不能带崩服务线程
            return

    # ---- 共享内存信箱 ----
    def _start_shm(self, directory):
        d = Path(directory)
        d.mkdir(parents=True, exist_ok=True)
        os.chmod(d, 0o700)   # 信箱目录只给本机 owner：报文是业务正文，不该被同机他人读
        self._shm_req = d / "req.bin"
        self._shm_resp = d / "resp.bin"
        for f in (self._shm_req, self._shm_resp):
            _ensure_shm_file(f)
        t = threading.Thread(target=self._shm_loop, args=(self._shm_req, self._shm_resp),
                             daemon=True, name="api-shm")
        t.start()
        self._threads.append(t)

    def _shm_loop(self, req, resp):
        seen = 0
        shm_lock_timeout = 5.0
        while not self._stop.is_set():
            body, seq = "", 0
            with open(req, "r+b") as fh:
                mm = mmap.mmap(fh.fileno(), SHM_SIZE)
                req_lock = plat_lock.ExclusiveLock(fh, path=str(req),
                                                   timeout=shm_lock_timeout)
                try:
                    req_lock.acquire()
                except plat_lock.LockError:
                    mm.close()
                    time.sleep(0.002)
                    continue
                try:
                    ln, sq = HDR.unpack_from(mm, 0)
                    if sq and sq != seen and 0 < ln <= SHM_SIZE - HDR.size:
                        body = mm[HDR.size:HDR.size + ln].decode("utf-8", "replace")
                        seq = sq
                finally:
                    req_lock.release()
                    mm.close()
            if not seq:
                time.sleep(0.002)
                continue
            seen = seq
            text = self.handle(body).encode("utf-8")[:SHM_SIZE - HDR.size]
            with open(resp, "r+b") as fh:
                mm = mmap.mmap(fh.fileno(), SHM_SIZE)
                resp_lock = plat_lock.ExclusiveLock(fh, path=str(resp),
                                                    timeout=shm_lock_timeout)
                try:
                    resp_lock.acquire()
                except plat_lock.LockError:
                    mm.close()
                    continue
                try:
                    HDR.pack_into(mm, 0, len(text), seq)
                    mm[HDR.size:HDR.size + len(text)] = text
                finally:
                    resp_lock.release()
                    mm.close()


def kinds_in(bindings):
    """绑定里实际用到的通道（direct 不需要监听）。"""
    found = set()
    for spec in ((bindings or {}).get("routes") or {}).values():
        kind = (spec or {}).get("kind") or "direct"
        if kind != "direct":
            found.add(kind)
    default_kind = ((bindings or {}).get("default") or {}).get("kind") or "direct"
    if default_kind != "direct":
        found.add(default_kind)
    return found


def _ensure_shm_file(path, size=None):
    """建信箱文件并钉权限 0600：旧实现只建文件不设权限（R-04），同机任何用户可读。"""
    size = SHM_SIZE if size is None else int(size)
    path = Path(path)
    if not path.exists() or path.stat().st_size < size:
        with open(path, "wb") as fh:
            fh.write(b"\0" * size)
    os.chmod(path, 0o600)
    return path
