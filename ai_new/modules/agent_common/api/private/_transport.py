"""通信是抽象：同一份模板代码，换部署只重编绑定。

模块里写的永远是 `ctx.api.call(route, payload, caller)`（或 `notify` 单向投递）。这条调用
走哪条通道，不由代码决定，由 `data/deploy.yaml` 编译出的 `data/gen/bindings.yaml` 决定：

    direct  同进程直连（单机默认，唯一零拷贝）
    unix    本地 socket（AF_UNIX，同机跨进程）
    tcp     网络 socket（AF_INET，本机 127.0.0.1；跨机不在本轮范围）
    shm     共享内存信箱（mmap + flock，同机跨进程，大块报文不复制）

四条通道都是"消息"：统一 4 字节长度前缀 + UTF-8 YAML flow 报文。
没有绑定文件时默认全直连——单进程里跑，和以前完全一样。
"""
from __future__ import annotations

import mmap
import socket
import time
from pathlib import Path

from ai_new.modules.agent_common.plat.private import _lock as plat_lock
from ai_new.modules.agent_common.plat.private import _net as plat_net

from . import _wire

HDR = _wire.HDR


class Transport:
    def __init__(self, ctx):
        self.ctx = ctx
        self._bindings = None
        self._seq = 0

    # ---- 绑定（懒加载：装配早期还没有 storage）----
    def bindings(self):
        if self._bindings is None:
            md = self.ctx.storage.own(__file__)
            raw = md.read_text("gen/bindings.yaml") if md.exists("gen/bindings.yaml") else "{}"
            self._bindings = (self.ctx.codec.yaml_decode(raw or "{}")["value"] or {})
        return self._bindings

    def reload(self):
        self._bindings = None

    def listen(self):
        return self.bindings().get("listen") or {}

    def kind_for(self, route):
        """返回 (通道, 地址)。地址从 listen 段取：同机通道只有一个入口，换端口改部署意图。"""
        routes = self.bindings().get("routes") or {}
        item = routes.get(route) or routes.get(route.split(".")[0] + ".*")
        spec = item or (self.bindings().get("default") or {})
        kind = spec.get("kind") or "direct"
        listen = self.listen()
        if kind == "direct":
            return kind, None
        if kind == "unix":
            return kind, (listen.get("unix") or {}).get("path")
        if kind == "tcp":
            row = listen.get("tcp") or {}
            if not row.get("port"):
                return kind, None
            return kind, "%s:%s" % (row.get("host") or "127.0.0.1", row["port"])
        if kind == "shm":
            return kind, (listen.get("shm") or {}).get("dir")
        raise self.ctx.ApiError("未知通信通道: %s (route %s)" % (kind, route),
                                code="bad_transport", status=500)

    def describe(self):
        return {"default": (self.bindings().get("default") or {}).get("kind") or "direct",
                "routes": self.bindings().get("routes") or {},
                "listen": self.listen(),
                "source": "data/gen/bindings.yaml" if self.bindings() else "未生成，全直连"}

    def _timeout(self):
        api = (getattr(self.ctx, "cfg", None) or {}).get("api") or {}
        try:
            return float(api.get("transport_timeout") or 10)
        except (TypeError, ValueError):
            return 10.0

    # ---- 派发 ----
    def send(self, route, payload, handler, caller=None):
        kind, addr = self.kind_for(route)
        if kind == "direct":
            return handler(self.ctx, payload or {})
        body = self._pack(route, payload)
        if kind == "unix":
            return self._unix(addr, route, body, expect=True)
        if kind == "tcp":
            return self._tcp(addr, route, body, expect=True)
        if kind == "shm":
            return self._shm(addr, route, body, expect=True)
        raise self.ctx.ApiError("未知通信通道: %s" % kind, code="bad_transport", status=500)

    def notify(self, route, payload, handler, caller=None):
        """单向投递：不解析应答，只承诺"已发出"。"""
        kind, addr = self.kind_for(route)
        if kind == "direct":
            handler(self.ctx, payload or {})
            return {"transport": "direct", "sent": route}
        body = self._pack(route, payload)
        if kind == "unix":
            self._unix(addr, route, body, expect=False)
        elif kind == "tcp":
            self._tcp(addr, route, body, expect=False)
        elif kind == "shm":
            self._shm(addr, route, body, expect=False)
        else:
            raise self.ctx.ApiError("未知通信通道: %s" % kind, code="bad_transport", status=500)
        return {"transport": kind, "sent": route}

    # ---- 报文 ----
    def _pack(self, route, payload):
        token = ((getattr(self.ctx, "cfg", None) or {}).get("server") or {}).get("token") or ""
        api = getattr(self.ctx, "api", None)
        tid = ""
        try:
            tid = str(api.trace_id() or "") if api is not None else ""
        except Exception:  # noqa: BLE001 — 链路身份不能阻断业务报文
            tid = ""
        return _wire.pack(self.ctx.codec, route, payload, token, trace=tid)

    def _unpack(self, route, text):
        rec = self.ctx.codec.yaml_decode(text)["value"] or {}
        if not rec.get("ok"):
            raise self.ctx.ApiError("远端调用被拒: %s %s" % (route, rec.get("error")),
                                    code=rec.get("code") or "remote_error", status=502)
        return rec.get("result")

    # ---- unix socket（无 AF_UNIX 的平台退 loopback TCP）----
    def _unix(self, addr, route, body, expect=True):
        if not addr:
            raise self.ctx.ApiError("通道 unix 缺少 listen.unix.path: %s" % route,
                                    code="bad_transport", status=500)
        timeout = self._timeout()
        if plat_net.supports_unix_socket():
            conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            conn.settimeout(timeout)
            try:
                conn.connect(str(addr))
                return self._roundtrip(conn, route, body, expect)
            except OSError as exc:
                raise self.ctx.ApiError("本地 socket 调用失败: %s (%s)" % (route, exc),
                                        code="remote_error", status=502)
            finally:
                conn.close()
        row = plat_net.read_addr_file(plat_net.addr_file_for(str(addr)))
        if row is None:
            raise self.ctx.ApiError(
                "通道 unix 在本机退 loopback，但连接文件缺失: %s" % addr,
                code="bad_transport", status=500)
        host, port = row
        conn = None
        try:
            conn = plat_net.connect_loopback(host, port, timeout)
            return self._roundtrip(conn, route, body, expect)
        except OSError as exc:
            raise self.ctx.ApiError("本地回退 socket 调用失败: %s (%s)" % (route, exc),
                                    code="remote_error", status=502)
        finally:
            if conn is not None:
                conn.close()

    # ---- tcp socket ----
    def _tcp(self, addr, route, body, expect=True):
        if not addr:
            raise self.ctx.ApiError("通道 tcp 缺少 listen.tcp: %s" % route,
                                    code="bad_transport", status=500)
        host, _, port = str(addr).partition(":")
        conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        conn.settimeout(self._timeout())
        try:
            conn.connect((host, int(port)))
            return self._roundtrip(conn, route, body, expect)
        except OSError as exc:
            raise self.ctx.ApiError("网络 socket 调用失败: %s (%s)" % (route, exc),
                                    code="remote_error", status=502)
        finally:
            conn.close()

    def _roundtrip(self, conn, route, body, expect):
        _wire.send_frame(conn, body)
        if not expect:
            return None
        data = _wire.read_frame(conn)
        if data is None:
            raise self.ctx.ApiError("远端提前断开: %s" % route, code="remote_error", status=502)
        return self._unpack(route, data.decode("utf-8", "replace"))

    # ---- 共享内存信箱 ----
    def _next_seq(self):
        self._seq = (self._seq + 1) % 0x7FFFFFFF
        return self._seq or 1

    def _shm_lock(self, addr, route, timeout):
        """信箱是单槽：写请求到读到应答必须整段独占，否则并发两方互相覆盖（R-11）。

        服务端只按 req.bin 最新内容取请求、只写 resp.bin，不碰这个锁文件，
        所以客户端持锁等应答不会把服务端挡在门外。
        """
        slot = Path(addr) / "slot.lock"
        try:
            fh = open(slot, "a+b")  # noqa: SIM115 — 与锁同生命周期
        except OSError as exc:
            raise self.ctx.ApiError("共享内存不可用: %s (%s)" % (route, exc),
                                    code="remote_error", status=502)
        lock = plat_lock.ExclusiveLock(fh, path=str(slot), timeout=timeout)
        try:
            lock.acquire()
        except plat_lock.LockError as exc:
            fh.close()
            raise self.ctx.ApiError("共享内存锁等待超时: %s (%s)" % (route, exc),
                                    code="remote_timeout", status=504)
        except BaseException:
            fh.close()
            raise
        return lock, fh

    def _shm(self, addr, route, body, expect=True):
        if not addr:
            raise self.ctx.ApiError("通道 shm 缺少 listen.shm.dir: %s" % route,
                                    code="bad_transport", status=500)
        timeout = self._timeout()
        lock, fh = self._shm_lock(addr, route, timeout)
        try:
            return self._shm_once(Path(addr) / "req.bin", Path(addr) / "resp.bin",
                                  route, body, expect, timeout)
        finally:
            try:
                lock.release()
            finally:
                fh.close()

    def _shm_once(self, req, resp, route, body, expect, lock_timeout):
        seq = self._next_seq()
        try:
            with open(req, "r+b") as fh:
                mm = mmap.mmap(fh.fileno(), 0)
                req_lock = plat_lock.ExclusiveLock(fh, path=str(req),
                                                  timeout=lock_timeout)
                try:
                    req_lock.acquire()
                except plat_lock.LockError as exc:
                    mm.close()
                    raise self.ctx.ApiError("共享内存锁等待超时: %s (%s)" % (route, exc),
                                            code="remote_timeout", status=504)
                try:
                    HDR.pack_into(mm, 0, len(body), seq)
                    mm[8:8 + len(body)] = body
                finally:
                    req_lock.release()
                    mm.close()
        except OSError as exc:
            raise self.ctx.ApiError("共享内存写失败: %s (%s)" % (route, exc),
                                    code="remote_error", status=502)
        if not expect:
            return None
        deadline = time.time() + self._timeout()
        while time.time() < deadline:
            try:
                with open(resp, "r+b") as fh:
                    mm = mmap.mmap(fh.fileno(), 0)
                    resp_lock = plat_lock.ExclusiveLock(fh, path=str(resp),
                                                        timeout=lock_timeout)
                    try:
                        resp_lock.acquire()
                    except plat_lock.LockError:
                        mm.close()
                        time.sleep(0.002)
                        continue
                    try:
                        ln, rseq = HDR.unpack_from(mm, 0)
                        text = mm[8:8 + ln].decode("utf-8", "replace") if rseq == seq and ln > 0 else None
                    finally:
                        resp_lock.release()
                        mm.close()
            except OSError as exc:
                raise self.ctx.ApiError("共享内存读失败: %s (%s)" % (route, exc),
                                        code="remote_error", status=502)
            if text is not None:
                return self._unpack(route, text)
            time.sleep(0.002)
        raise self.ctx.ApiError("共享内存应答超时: %s" % route,
                                code="remote_timeout", status=504)
