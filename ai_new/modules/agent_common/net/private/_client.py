"""Send HTTP(S) requests with standard-library async streams. Return failures as {ok:false, error}.

Asyncio streams replace blocking urllib and yield while waiting for connections and responses. Retry
transient connection errors and 5xx responses after a short backoff. Do not retry 4xx request errors.
"""
from __future__ import annotations

from hive_policy import module_text, policy

import asyncio
from functools import cache
import math
import re
import ssl
from time import perf_counter
from urllib.parse import urlparse

# 连接类瞬时故障与 5xx 值得短退避重试；4xx 是请求本身问题，不重试。
_RETRYABLE_CODES = {"unreachable", "net_error"}


def _retryable(code, status):
    if code in _RETRYABLE_CODES:
        return True
    try:
        return int(status or 0) >= 500
    except (TypeError, ValueError):
        return False


def _err_text(exc):
    """故障文案：超时的异常自带空字符串，直接 str() 会得到空 error，日志里查不出原因。"""
    if isinstance(exc, asyncio.TimeoutError):
        return module_text("agent_common/net", "timeout")
    return str(exc) or type(exc).__name__


def _backoff(attempt):
    return asyncio.sleep(min(policy.net.retry_ceiling, policy.net.retry_initial * (attempt + 1)))


def _split_url(url):
    if not isinstance(url, str) or any(ch.isspace() or not ch.isprintable() for ch in url):
        raise ValueError
    pr = urlparse(url)
    if pr.scheme not in ("http", "https") or not pr.hostname or pr.port == 0:
        raise ValueError
    host = pr.hostname.encode("idna").decode("ascii")
    port = pr.port or (443 if pr.scheme == "https" else 80)
    path = pr.path or "/"
    if pr.params:
        path += ";" + pr.params
    if pr.query:
        path = path + "?" + pr.query
    return pr.scheme, host, port, path


def _raw_body(body):
    """请求体归一为字节：文本按 utf-8 编码；字节/字节透传（二进制对象通道用）。"""
    if body is None:
        return b""
    if isinstance(body, (bytes, bytearray)):
        return bytes(body)
    return str(body).encode("utf-8")


_TOKEN = re.compile(r"[!#$%&'*+.^_`|~0-9a-zA-Z-]+")


def _build_request(method, host, path, headers, body):
    if not _TOKEN.fullmatch(method):
        raise ValueError
    hdrs = {}
    for name, value in dict(headers or {}).items():
        value = str(value)
        if not _TOKEN.fullmatch(name) or any(not ch.isprintable() and ch != "\t" for ch in value):
            raise ValueError
        if name.lower() == "transfer-encoding":
            raise ValueError
        if name.lower() not in ("host", "content-length"):
            hdrs[name] = value
    hdrs["Host"] = host
    raw = _raw_body(body)
    if body is not None:
        hdrs["Content-Length"] = str(len(raw))
    lines = [" ".join((method, path, "HTTP/1.1"))]
    for k, v in hdrs.items():
        lines.append("%s: %s" % (k, v))
    head = ("\r\n".join(lines) + "\r\n\r\n").encode("utf-8")
    if body is not None:
        head += raw
    return head


@cache
def _tls_context():
    return ssl.create_default_context()


async def _open(scheme, host, port, timeout):
    ssl_ctx = _tls_context() if scheme == "https" else False
    return await asyncio.wait_for(
        asyncio.open_connection(host, port, ssl=ssl_ctx), timeout=timeout)


def _relay_key(ctx, scheme, host, port, path, headers):
    if (scheme == "http" and host == "127.0.0.1" and port == getattr(ctx, "cfg", {}).get("net", {}).get("relay_port")
            and path in ("/api/chat", "/api/tags", "/api/embed")
            and not any(k.lower() in ("authorization", "cookie", "connection") for k in headers or {})):
        return (host, port)


async def _connect(key, scheme, host, port, limit):
    pool = getattr(asyncio.get_running_loop(), "_hive_idle", None)
    if key and pool:
        while pool:
            reader, writer, expiry = pool.pop()
            expiry.cancel()
            if not reader.at_eof() and not reader.exception() and not writer.is_closing():
                return reader, writer
            writer.close()
    return await _open(scheme, host, port, limit)


def _reuse(key, headers, reader, writer):
    if (not key or headers.get("x-hive-relay") != "1" or headers.get("connection", "").lower() == "close"
            or headers.get("transfer-encoding") != "chunked" or reader.at_eof()):
        return False
    loop = asyncio.get_running_loop()
    if not hasattr(loop, "_hive_idle"):
        loop._hive_idle = []
    pool = loop._hive_idle
    if len(pool) >= policy.net.pool_size:
        return False

    def expire():
        pool.remove(entry)
        writer.close()

    entry = (reader, writer, loop.call_later(policy.net.idle_seconds, expire))
    pool.append(entry)
    return True


async def _read_status(reader):
    status_line = await reader.readline()
    if not status_line:
        raise IOError(module_text("agent_common/net", "connection_closed"))
    parts = status_line.decode("utf-8", "replace").split()
    status = int(parts[1]) if len(parts) > 1 else 0
    headers = {}
    while True:
        line = await reader.readline()
        if line in (b"\r\n", b"\n", b""):
            break
        k, _, v = line.decode("utf-8", "replace").partition(":")
        headers[k.strip().lower()] = v.strip()
    return status, headers


async def _trailers(reader):
    while True:
        line = await reader.readline()
        if not line:
            raise IOError(module_text("agent_common/net", "bad_trailers"))
        if line in (b"\r\n", b"\n"):
            return


def _chunked(headers):
    return "chunked" in headers.get("transfer-encoding", "").lower()


async def _body_blocks(reader, headers, timeout=None):
    """Remove HTTP framing independently of the size of any model event."""
    chunked = _chunked(headers)
    length = headers.get("content-length")
    if not chunked and length is not None and not (length.isascii() and length.isdigit()):
        raise IOError(module_text("agent_common/net", "bad_length"))
    remaining = int(length) if not chunked and length is not None else None
    while True:
        if chunked:
            header = await asyncio.wait_for(reader.readline(), timeout)
            size = header.partition(b";")[0].strip()
            if not header.endswith(b"\r\n") or not re.fullmatch(rb"[0-9a-fA-F]+", size):
                raise IOError(module_text("agent_common/net", "bad_header"))
            remaining = int(size, 16)
            if not remaining:
                await asyncio.wait_for(_trailers(reader), timeout)
                return
        while remaining is None or remaining:
            width = policy.net.relay_chunk
            if remaining is not None:
                width = min(remaining, width)
            data = await asyncio.wait_for(reader.read(width), timeout)
            if not data:
                if remaining is not None:
                    raise IOError(module_text("agent_common/net", "short_body"))
                return
            if remaining is not None:
                remaining -= len(data)
            yield data
        if not chunked:
            return
        end = b"\r\n"
        if await asyncio.wait_for(reader.readexactly(len(end)), timeout) != end:
            raise IOError(module_text("agent_common/net", "bad_chunk_end"))


async def _read_body(reader, headers):
    return b"".join([data async for data in _body_blocks(reader, headers)])


def _prepare(url, method, headers, body, timeout):
    if not url:
        return {"ok": False, "error": module_text("agent_common/net", "no_url"), "code": "bad_request"}
    if body is not None and not isinstance(body, (str, bytes, bytearray)):
        return {"ok": False, "error": module_text("agent_common/net", "bad_body"),
                "code": "bad_body"}
    try:
        scheme, host, port, path = _split_url(url)
        authority = "[" + host + "]" if ":" in host else host
        if port != (443 if scheme == "https" else 80):
            authority += ":" + str(port)
        payload = _build_request(method, authority, path, headers, body)
        limit = float(timeout or policy.net.timeout_seconds)
        if not math.isfinite(limit) or limit <= 0:
            raise ValueError
        return scheme, host, port, path, payload, limit
    except (TypeError, ValueError, OverflowError):
        return {"ok": False, "error": module_text("agent_common/net", "bad_request"), "code": "bad_request"}


async def _close(writer, limit):
    if writer is not None:
        try:
            writer.close()
            if not asyncio.current_task().cancelling():
                await asyncio.wait_for(writer.wait_closed(), timeout=limit)
        except Exception:
            pass


async def arequest(ctx, url, method="GET", headers=None, body=None, timeout=None, retries=policy.net.retries):
    prepared = _prepare(url, method, headers, body, timeout)
    if isinstance(prepared, dict):
        return prepared
    scheme, host, port, path, payload, limit = prepared
    try:
        async with asyncio.timeout(limit):
            key = _relay_key(ctx, scheme, host, port, path, headers)
            attempt = 0
            while True:
                writer = None
                try:
                    reader, writer = await _connect(key, scheme, host, port, limit)
                    writer.write(payload)
                    await writer.drain()
                    status, response = await _read_status(reader)
                    raw = b"" if method == "HEAD" else await _read_body(reader, response)
                    if _reuse(key, response, reader, writer):
                        writer = None
                    text = raw.decode("utf-8", "replace")
                    result = dict(ok=status < 400, status=status, headers=response, text=text, body=raw)
                    if result["ok"]:
                        return result
                    result.update(error=text, code="http_%d" % status)
                except Exception as exc:
                    code = "unreachable" if isinstance(exc, OSError) else "net_error"
                    result = dict(ok=False, status=0, error=_err_text(exc), code=code)
                finally:
                    await _close(writer, limit)
                if attempt >= retries or not _retryable(result["code"], result["status"]):
                    return result
                await _backoff(attempt)
                attempt += 1
    except TimeoutError as exc:
        return dict(ok=False, status=0, error=_err_text(exc), code="unreachable")


async def _iter_stream_lines(reader, headers, timeout):
    """Decode complete NDJSON/SSE lines, not socket buffers or HTTP chunks."""
    pending = bytearray()
    async for block in _body_blocks(reader, headers, timeout):
        start = 0
        while (end := block.find(b"\n", start)) >= 0:
            pending.extend(block[start:end + 1])
            yield bytes(pending)
            pending.clear()
            start = end + 1
        pending.extend(block[start:])
    if pending:
        yield bytes(pending)


async def arequest_stream(ctx, url, method="POST", headers=None, body=None, timeout=None,
                          retries=policy.net.retries, stop_when=None, stop_event=None):
    """Record each event before checking the native event or visible text predicate."""
    prepared = _prepare(url, method, headers, body, timeout)
    if isinstance(prepared, dict):
        return prepared
    scheme, host, port, path, payload, limit = prepared
    items = []
    raw_lines = []
    last = None
    attempt = 0
    started = perf_counter()
    while True:
        connecting = perf_counter()
        first = None
        reader = writer = None
        connected = False
        timing = None
        try:
            key = _relay_key(ctx, scheme, host, port, path, headers)
            reader, writer = await _connect(key, scheme, host, port, limit)
            opened = perf_counter()
            writer.write(payload)
            await asyncio.wait_for(writer.drain(), timeout=limit)
            status, resp_headers = await asyncio.wait_for(_read_status(reader), timeout=limit)
            received = perf_counter()
            connected = True
            if status >= 400:
                # 错误体不是 SSE：整段读出来交上层按 error.code 归类。当成“没有 data 帧”
                # 回成功会把 400 洗成空答复，还会因为不读 body 卡在 keep-alive 上等下一行。
                raw = await asyncio.wait_for(_read_body(reader, resp_headers), timeout=limit)
                text = raw.decode("utf-8", "replace")
                last = {"ok": False, "status": status, "error": text,
                        "raw": text, "code": "http_%d" % status}
                # 4xx 是请求本身问题不重试；5xx 值得按 status 退避重试一次
                if status < 500 or attempt >= retries:
                    return last
            else:
                native = path == "/api/chat"
                interruption = None
                relay = native and key and resp_headers.get("x-hive-relay") == "1"
                framed = _chunked(resp_headers) or "content-length" in resp_headers
                complete = False
                async for raw in _iter_stream_lines(reader, resp_headers, limit):
                    if complete:
                        continue  # Drain framing only, never dispatch after the terminal event.
                    try:
                        line = raw.decode("utf-8").strip()
                    except UnicodeDecodeError:
                        return dict(ok=False, status=status, error=module_text("agent_common/net", "invalid_utf8"), code="invalid_stream")
                    if not line or (not native and not line.startswith("data:")):
                        continue
                    chunk = line if native else line[5:].strip()
                    if chunk == "[DONE]":
                        if not framed:
                            break
                        complete = True
                        continue
                    dec = ctx.api.call("codec.json_decode", {"text": chunk, "unique_keys": True}, caller=None)
                    obj = dec.get("value")
                    if not dec.get("ok") or not isinstance(obj, dict):
                        return dict(ok=False, status=status, error=module_text("agent_common/net", "invalid_json"), code="invalid_stream")
                    if first is None:
                        first = perf_counter()
                    items.append(obj)
                    raw_lines.append(line)
                    if native and callable(stop_event):
                        interruption = stop_event(obj)
                        if interruption:
                            break
                    delta = (obj.get("choices") or [{}])[0].get("delta") or {}
                    piece = (obj.get("message") or delta).get("content")
                    if callable(stop_when) and isinstance(piece, str) and piece and not obj.get("error"):
                        interruption = stop_when(piece)
                        if interruption:
                            break
                    if native and obj.get("done") is True:
                        complete = True
                        if not framed:
                            break
                else:
                    if complete and relay and _reuse(key, resp_headers, reader, writer):
                        writer = None
                ended = perf_counter()
                phases = {"prior_attempts": connecting - started, "connect": opened - connecting,
                          "send_to_headers": received - opened, "total_to_end": ended - started}
                if first is not None:
                    phases.update(headers_to_first_event=first - received, first_event_to_end=ended - first)
                timing = {key: round(seconds * 1000, 3) for key, seconds in phases.items()}
                result = {"ok": True, "status": status, "items": items, "timing_ms": timing,
                          "raw": "\n".join(raw_lines)}
                if interruption:
                    result["interruption"] = interruption
                return result
        except Exception as exc:  # noqa: BLE001 —— 读帧阶段失败不外抛
            code = "unreachable" if isinstance(exc, (IOError, OSError, asyncio.TimeoutError)) else "stream_error"
            last = {"ok": False, "status": 0, "error": _err_text(exc), "code": code}
            if connected and raw_lines:
                last["raw"] = "\n".join(raw_lines)
            if connected or attempt >= retries or not _retryable(code, 0):
                return last
        finally:
            await _close(writer, limit)
            if timing is not None:
                timing["close"] = round((perf_counter() - ended) * 1000, 3)
        await _backoff(attempt)
        attempt += 1


def request(ctx, url, method="GET", headers=None, body=None, timeout=None, retries=policy.net.retries):
    """同步壳：桥接异步核心到进程级事件循环，供同步内部调用与测试直调。"""
    loop = ctx.api._ensure_loop()
    return asyncio.run_coroutine_threadsafe(
        arequest(ctx, url, method=method, headers=headers, body=body,
                 timeout=timeout, retries=retries), loop).result()


def request_stream(ctx, url, method="POST", headers=None, body=None, timeout=None,
                   retries=policy.net.retries):
    """同步壳：桥接异步核心到进程级事件循环，供同步内部调用与测试直调。"""
    loop = ctx.api._ensure_loop()
    return asyncio.run_coroutine_threadsafe(
        arequest_stream(ctx, url, method=method, headers=headers, body=body,
                        timeout=timeout, retries=retries),
        loop).result()

