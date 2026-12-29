"""Implement HTTP service with the standard library's ThreadingHTTPServer."""
from __future__ import annotations

from hive_policy import knowledge_transfer, policy

import gzip
import select
import socket
import ssl
import threading
import time
import urllib.parse
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_CONSOLE = "/api/rpc/demand_engine/run"
_DEFAULT_BODY_LIMIT = policy.defaults.server.max_body_bytes
_DISCARD_LIMIT = policy.http.discard_bytes
_DISCARD_TIMEOUT = policy.http.discard_seconds


class _Server(ThreadingHTTPServer):
    """控制台一页会并发拉起几十个静态资源，默认 backlog=5 会把跨公网的突发连接丢进重试。"""
    daemon_threads = True
    request_queue_size = policy.http.queue_size
    tls_ctx = None

    def __init__(self, *args, **kwargs):
        self.slots = threading.BoundedSemaphore(policy.http.worker_limit)
        super().__init__(*args, **kwargs)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            request.settimeout(policy.http.read_timeout_seconds)
            self._serve_client(request, client_address)
        finally:
            self.slots.release()

    def _serve_client(self, request, client_address):
        """TLS 握手放进工作线程：半开连接只能占住自己，不能卡死整个 accept 队列。"""
        if self.tls_ctx is not None:
            try:
                request = self.tls_ctx.wrap_socket(request, server_side=True)
            except (ssl.SSLError, OSError):
                self.shutdown_request(request)
                return
        super().process_request_thread(request, client_address)


def _is_loopback(host):
    """回环判定：只有真正本机地址才算。0.0.0.0 / 具体外网地址都不算。"""
    return str(host or "").strip().lower() in ("127.0.0.1", "localhost", "::1")


def setup(ctx):
    """只建服务、绑端口，不接请求（接请求发生在 start 阶段）。"""
    host = ctx.cfg.get("server", {}).get("host", "127.0.0.1")
    port = int(ctx.cfg.get("server", {}).get("port", policy.defaults.server.port))
    # 对外监听却不要求登录 = 匿名可读一切（store 面放开时更甚）。默认配置只服务本机开发，
    # 这里把"绑了外网地址还免鉴权"改成启动期硬失败：宁可起不来，也不静默敞口。
    auth = (ctx.cfg.get("server") or {}).get("auth") or {}
    if not auth.get("enabled") and not _is_loopback(host):
        raise RuntimeError(
            "server.auth.enabled=false 且监听地址 %r 不是回环：这会把全部数据面匿名开放。"
            "对外提供服务前请置 server.auth.enabled=true 并设置强口令摘要。" % host)
    tls = ctx.cfg.get("server", {}).get("tls") or {}
    tls_ctx = None
    if tls.get("enabled"):
        if not tls.get("cert") or not tls.get("key"):
            raise ValueError("TLS requires both the configured certificate and key.")
        cert = str(ctx.storage.path("server.tls.cert", tls["cert"]))
        key = str(ctx.storage.path("server.tls.key", tls["key"]))
        # 3.12 起 ssl.wrap_socket 已移除，只能自建上下文再包 socket（协议版本显式给 TLS）。
        tls_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls_ctx.load_cert_chain(cert, key)
        # 监听 socket 保持明文；每个连接在 worker 里单独握手（见 process_request_thread）。
    server = _Server((host, port), _make_handler(ctx))
    server.tls_ctx = tls_ctx
    return server


def start(ctx, server):
    """装配全部完成后由组合根调用：开始接收请求。

    daemon 线程：常驻模式靠 ``_await_serve`` 的主线程等待信号保活；装配即返回的
    进程（单测/烟测/嵌入方）不应被 serve_forever 拖住解释器退出。
    """
    server._serving_thread = threading.Thread(target=server.serve_forever, daemon=True, name="http-serve")
    server._serving_thread.start()
    return server


def _content_length(headers):
    lengths = headers.get_all("Content-Length", [])
    if headers.get_all("Transfer-Encoding") or len(lengths) > 1:
        raise ValueError
    length = lengths[0].strip() if lengths else "0"
    if not length.isascii() or not length.isdecimal():
        raise ValueError
    return int(length)


def _console_origin(headers, peer, mode):
    host = headers.get("Host", "")
    origin = headers.get("Origin")
    if (len(headers.get_all("Host", [])) != 1 or len(headers.get_all("Origin", [])) > 1
            or headers.get_content_type() not in ("application/yaml", "application/json")
            or headers.get("Sec-Fetch-Site", "same-origin") != "same-origin"
            or origin is not None and origin not in ("http://" + host, "https://" + host)):
        return False
    if mode in ("session", "login"):
        return True
    try:
        parsed = urllib.parse.urlsplit("//" + host)
        return (mode == "open" and _is_loopback(peer) and _is_loopback(parsed.hostname)
                and not parsed.username and not parsed.password)
    except ValueError:
        return False


def _logout_matches(args, session, mode):
    return mode == "session" and bool(session) and args.get("token", session) == session


def _make_handler(ctx):
    console = frozenset(ctx.api.call("store.read", dict(module="agent_common/demand_engine",
                        path="console.yaml", required=True), caller=None)["value"]["console"])
    class _Handler(BaseHTTPRequestHandler):
        server_version = "AI_NEW/0.1"
        _reading_body = False
        _unread = False
        # HTTP/1.1：连接可复用。默认的 HTTP/1.0 每条响应就关连接，一个页面十来个资源
        # 就是十几次 TLS 握手；跨公网时每一次握手两个 RTT，手感就是"处处都慢半秒"。
        # 所有响应都带 Content-Length，满足 1.1 复用条件。
        protocol_version = "HTTP/1.1"
        # 小包不攒：一次 RPC 的响应只有几百字节，Nagle 会让它多等一个 ACK。
        disable_nagle_algorithm = True

        def log_message(self, fmt, *args):  # 请求日志走自己的 log，不用 stderr 刷屏
            pass

        def send_response(self, code, message=None):
            """所有响应统一带安全头：不嗅探类型、不嵌第三方框、不把带令牌的 URL 送出去。"""
            super().send_response(code, message)
            if self._unread:
                self.close_connection = True
                self.send_header("Connection", "close")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")

        def _write(self, data):
            """写响应体：客户端提前断开不是服务错误，不再向上抛成 500 或打堆栈。

            浏览器切页、SSE 被掐断、移动端弱网都会让 ``write`` 抛 BrokenPipe/
            ConnectionReset；连接已不可用，只能关掉，不能把异常再交给 ``_json_error``
            二次写响应（那会变成同一请求的第二次异常与 stderr 噪声）。
            """
            try:
                self.wfile.write(data)
                return True
            except (BrokenPipeError, ConnectionResetError, OSError):
                self.close_connection = True
                return False

        def do_GET(self):
            self._route("GET")

        def do_POST(self):
            self._route("POST")

        def _route(self, method):
            self._unread = True
            try:
                try:
                    self._length = _content_length(self.headers)
                except ValueError:
                    raise ctx.ApiError("Invalid request framing.", code="bad_framing", status=400) from None
                self._unread = bool(self._length)
                parsed = urllib.parse.urlparse(self.path)
                path = parsed.path
                if path.startswith("/api/"):
                    self._api(method, path, parsed)
                else:
                    self._static(path)
            except (BrokenPipeError, ConnectionResetError):
                # 客户端在响应写完前断开：连接已经不可用，不把它当服务端异常。
                self.close_connection = True
            except Exception as e:  # noqa: BLE001
                try:
                    self._json_error(e)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    self.close_connection = True


        def _connected(self):
            """Check for a closed transport without consuming the next keep-alive request."""
            conn = self.connection
            try:
                if hasattr(select, "POLLRDHUP"):
                    poll = select.poll()
                    poll.register(conn, select.POLLRDHUP | select.POLLHUP | select.POLLERR)
                    return not poll.poll(0)
                readable, _, errors = select.select([conn], [], [conn], 0)
                return not errors and (not readable or bool(socket.socket.recv(conn, 1, socket.MSG_PEEK)))
            except (OSError, ValueError):
                return False

        def _api(self, method, path, parsed):
            if path == "/api/node/rpc":
                if method != "POST":
                    raise ctx.ApiError("Use POST for node RPC.", code="method_not_allowed", status=405)
                import hmac
                expected = str((ctx.cfg.get("server") or {}).get("token") or "")
                given = str(self.headers.get("X-Auth-Token") or "")
                if not expected or not hmac.compare_digest(given, expected):
                    raise ctx.ApiError("Node authentication failed.", code="unauthorized", status=401)
                body = self._read_json_body(node=True)
                if body is None:
                    return
                route = body.get("route")
                if not isinstance(route, str) or not (route.startswith("store.") or route.startswith("cluster.store.")):
                    raise ctx.ApiError("Unknown node RPC route.", code="no_route", status=404)
                handler = getattr(ctx, "node_rpc", None)
                if handler is None:
                    raise ctx.ApiError("Node storage RPC is not available.", code="node_rpc_unavailable", status=503)
                try:
                    result = handler(route, body.get("payload") or {})
                except ctx.ApiError:
                    raise
                except Exception as exc:  # noqa: BLE001 - reported to the calling node
                    raise ctx.ApiError("%s: %s" % (type(exc).__name__, exc),
                                       code="node_rpc_failed", status=400) from exc
                self._json_ok({"result": result})
                return
            if path != _CONSOLE:
                raise ctx.ApiError("Unknown console endpoint.", code="no_route", status=404)
            if method != "POST":
                raise ctx.ApiError("Use POST for console requests.", code="method_not_allowed", status=405)
            body = self._read_json_body()
            if body is None:
                return
            name = body.get("id")
            if not isinstance(name, str) or name not in console:
                raise ctx.ApiError("Unknown console operation.", code="no_route", status=404)
            args = body.get("input", {})
            if not isinstance(args, dict):
                raise ctx.ApiError("Expected an input object.", code="bad_input", status=400)
            session = _extract_token(self)
            if name == "auth-login":
                args["peer"] = str(self.client_address[0] or "")
                mode = "login"
            else:
                mode = self._verified_mode(session)
            if not _console_origin(self.headers, self.client_address[0], mode):
                raise ctx.ApiError("Use the signed-in console or local development host.",
                                   code="console_access", status=403)
            if name == "auth-logout":
                if not _logout_matches(args, session, mode):
                    raise ctx.ApiError("Use the current console session.", code="console_access", status=403)
                args = {"token": session}
            connected = ctx.demand_engine.client_connected
            token = connected.set(self._connected)
            try:
                result = ctx.api.call("demand_engine.run", dict(id=name, input=args),
                                      caller="platform:http", direct=True)
            finally:
                connected.reset(token)
            if isinstance(result, dict) and result.get("ok") is False:
                # 业务层 ok:false 不是成功：旧实现照样回 200，error 还是空串，
                # 前端只能显示"请求成功"但什么都没发生。这里映射成非 2xx 并保证有原因。
                # 需求引擎把真实失败步收在 failed.result（内层才是能力的 code/status）。
                failed = result.get("failed") or {}
                inner = failed.get("result") if isinstance(failed.get("result"), dict) else {}
                code = str(result.get("code") or failed.get("code") or inner.get("code") or "biz_failed")
                reason = str(result.get("error") or failed.get("error") or inner.get("error") or "").strip() \
                    or ("业务失败：%s" % code)
                try:
                    status = int(result.get("status") or failed.get("status") or inner.get("status"))
                except (TypeError, ValueError):
                    status = 0
                if not 400 <= status <= 599:
                    status = _biz_status(code)
                self._json_error(ctx.ApiError(reason, code=code, status=status))
                return
            self._json_ok({"result": result})
            if name == "settings-control" and args.get("restart") and (result.get("result") or {}).get("restarting"):
                self.wfile.flush()
                ctx.request_restart()

        def _verified_mode(self, session):
            verdict = ctx.api.call("auth.verify", {"token": session}, direct=True)
            if not verdict.get("allow"):
                raise ctx.ApiError("Sign in again.", code="unauthorized", status=401)
            return verdict.get("mode")

        def _read_json_body(self, *, node=False):
            # 只处理读请求阶段的 413，业务层也可能返回相同状态。
            self._reading_body = True
            try:
                return self._parse_json_body(node)
            finally:
                self._reading_body = False

        def _too_large(self, key, limit):
            message = f"Request body {self._length} bytes exceeds {key}={limit}. No operation executed."
            self._json_error(ctx.ApiError(message, code="payload_too_large", status=413))
            self.close_connection = True

        def _parse_json_body(self, node):
            length = self._length
            if length <= 0:
                return {}
            limit = int((ctx.cfg.get("server") or {}).get("max_body_bytes")
                        or _DEFAULT_BODY_LIMIT)
            large = length > limit
            if large:
                if self.headers.get("X-Hive-Transfer") != "knowledge":
                    return self._too_large("server.max_body_bytes", limit)
                if length > policy.http.knowledge_transfer_bytes:
                    return self._too_large("http.knowledge_transfer_bytes", policy.http.knowledge_transfer_bytes)
                # Node requests are already authenticated. Verify the console
                # before reading extra bytes and recheck its session at dispatch.
                if not node:
                    mode = self._verified_mode(_extract_token(self))
                    if not _console_origin(self.headers, self.client_address[0], mode):
                        raise ctx.ApiError("Use the signed-in console or local development host.",
                                           code="console_access", status=403)
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise ctx.ApiError("Incomplete request body.", code="bad_framing", status=400)
            self._unread = False
            out = (ctx.codec.json_decode if large else ctx.codec.yaml_decode)(raw.decode("utf-8"))
            if not out.get("ok"):
                self._json_error(ctx.ApiError("请求体不是合法 YAML",
                                              code="bad_json", status=400))
                return None
            body = out["value"]
            # 非对象一律拒绝：纯文本在 YAML 里是合法标量（"hello" 也是一份合法 YAML），
            # 旧实现 isinstance 判断后静默返回 {}，于是坏输入被当成"空消息"落盘还触发
            # 下游需求（含一次真实 LLM 调用）。这里必须 400，不许降级成空。
            if not isinstance(body, dict):
                self._json_error(ctx.ApiError("请求体必须是对象",
                                              code="bad_body", status=400))
                return None
            if large and not knowledge_transfer(body.get("route" if node else "id"),
                                                body.get("payload" if node else "input"), node=node):
                return self._too_large("server.max_body_bytes", limit)
            return body

        def _static(self, path):
            """静态资源归 web 模块：http 只搬字节，不认识页面内容。

            页面级资源在鉴权前先问 web.gate：未登录直接 302 到登录页，
            不把控制台先发给浏览器再靠前端 401 跳转。
            """
            rel = path.lstrip("/") or "manage.html"
            gate = ctx.api.call("web.gate", {"path": rel}, caller=None, direct=True)
            if not gate.get("public"):
                verdict = ctx.api.call("auth.verify", {"token": _extract_token(self)},
                                       caller=None, direct=True)
                if not verdict.get("allow"):
                    self.send_response(302)
                    target = "/" + (gate.get("to") or "login.html")
                    self.send_header("Location", target)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
            try:
                asset = ctx.web.asset(ctx, path.lstrip("/") or "manage.html")
            except ctx.ApiError as e:
                self._json_error(e)
                return
            raw = str(asset.get("content") or "").encode("utf-8")
            # 合成包路径不变、内容会变：只能靠校验。ETag 按未压缩字节算，
            # 命中就回 304，客户端不用重下几 KB，也不至于拿到旧 JS。
            etag = '"%x-%x"' % (zlib.crc32(raw), len(raw))
            cache = ("no-cache" if (asset.get("no_cache") or Path(rel).suffix == ".html")
                     else "public, max-age=300")
            if self.headers.get("If-None-Match") == etag:
                self.send_response(304)
                self.send_header("ETag", etag)
                self.send_header("Cache-Control", cache)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            data, zipped = self._zip(raw)
            self.send_response(200)
            self.send_header("Content-Type", asset.get("content_type") or "text/plain; charset=utf-8")
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", cache)
            if zipped:
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self._write(data)

        def _zip(self, data):
            """传输编码不是业务：客户端说能收 gzip 就把大响应压了再发，页面首屏才跟得上。

            压缩门限走配置，小响应不白付压缩开销。
            """
            floor = int(ctx.api.call("config.get", {"key": "web.gzip_min_bytes"},
                                     caller=None, direct=True).get("value") or policy.defaults.web.gzip_min_bytes)
            if len(data) < floor:
                return data, False
            if "gzip" not in (self.headers.get("Accept-Encoding") or "").lower():
                return data, False
            return gzip.compress(data, policy.http.gzip_level), True

        def _json_ok(self, obj):
            out = ctx.codec.yaml_encode_flow({"ok": True, **obj} if isinstance(obj, dict) else obj)
            data = out["text"].encode("utf-8")
            data, zipped = self._zip(data)
            self.send_response(200)
            self.send_header("Content-Type", "application/yaml; charset=utf-8")
            if zipped:
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self._write(data)

        def _json_error(self, e):
            if isinstance(e, ctx.ApiError):
                status, code, message = e.status, e.code, e.message
            elif isinstance(e, ValueError):
                status, code, message = 400, "bad_request", str(e)
            else:
                # 没有需求订阅"http 失败"，就只能把堆栈打到 stderr：不自己记日志
                import traceback
                traceback.print_exc()
                status, code, message = 500, "internal", "internal error"
            out = ctx.codec.yaml_encode_flow({"ok": False, "error": message, "code": code})
            data = out["text"].encode("utf-8")
            self.send_response(status)
            oversize = self._reading_body and status == 413
            if oversize and not self._unread:
                self.send_header("Connection", "close")
            self.send_header("Content-Type", "application/yaml; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self._write(data) and oversize:
                self._close_oversize()

        def _close_oversize(self):
            # 413 已写出。立即全关会因在途上传触发 TCP 重置，让客户端丢掉响应。
            # 先发 FIN，再限时、限量丢弃传输层余量，不按声明长度读取或解析正文。
            conn = self.connection
            try:
                conn.shutdown(socket.SHUT_WR)
                deadline = time.monotonic() + _DISCARD_TIMEOUT
                remaining = _DISCARD_LIMIT
                buf = bytearray(policy.http.discard_buffer)
                while remaining:
                    timeout = deadline - time.monotonic()
                    if timeout <= 0:
                        break
                    conn.settimeout(timeout)
                    size = conn.recv_into(buf, min(remaining, len(buf)))
                    if not size:
                        break
                    remaining -= size
            except OSError:
                # 对端已断开或超时，交还给 socketserver 关闭。
                return

    return _Handler


def _biz_status(code):
    """业务错误码 → HTTP 状态。请求形状错是 4xx，实体不存在是 404，其余业务失败是 502。

    不是"所有失败都 500"：`bad_*` 是调用方写错，`*not_found`/`no_*` 是资源不存在，
    两者都不该让客户端以为是服务端崩了。
    """
    code = str(code or "")
    if code.startswith("bad_") or code in ("bad_request", "invalid"):
        return 400
    if code.endswith("not_found") or code.startswith("no_"):
        return 404
    if code in ("unauthorized", "auth_failed", "bad_token", "bad_credentials"):
        return 401
    if code in ("forbidden",):
        return 403
    if code in ("too_many_attempts", "throttled", "rate_limited", "locked"):
        return 429
    if code in ("login_guard_unavailable",):
        return 503
    return 502


def _extract_token(handler, allow_query=False):
    got = handler.headers.get("X-Auth-Token") or ""
    if not got:
        cookie = handler.headers.get("Cookie") or ""
        for part in cookie.split(";"):
            k, _, v = part.strip().partition("=")
            if k == "hive_token":
                got = v
    # EventSource 不能设请求头，只有 SSE 允许把 token 放 query；普通 API 拒绝，
    # 免得令牌落进访问日志、Referer 或浏览器历史。
    if not got and allow_query:
        query = urllib.parse.parse_qs(urllib.parse.urlparse(handler.path).query)
        got = (query.get("token") or [""])[0]
    return got
