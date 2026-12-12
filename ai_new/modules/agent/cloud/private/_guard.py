"""出站与路径安全校验（纯函数，不联网、不碰盘）。

覆盖负向面：

- 协议：默认仅 ``https``；``http`` 须在配置白名单显式允许；
- 主机：回环 / 私网 / 链路本地 / IPv6 唯一本地 / 保留与测试网段一律拒绝；
- DNS：解析结果落在私网的地址拒绝（``ip_is_private`` 供解析接缝回填后判定）；
- 跳转：30x Location 指向被拦主机时拒绝；
- 路径：``..`` 穿越、绝对路径、UNC、Windows 保留名、编码穿越段拒绝；
- 体积：响应体/上传体超过上限拒绝。

本层只做判定；真实 DNS 解析与跟随跳转发生在 net 接缝，接入点在报告中标注边界。
"""
from __future__ import annotations

import ipaddress
import re

# 默认协议白名单：仅 https；http 须经配置 cloud.schemes 显式放开。
DEFAULT_SCHEMES = ("https",)

_WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}

_ENCODED_SEP = re.compile(r"%(2e|2f|5c|5e)", re.IGNORECASE)

# IPv4 拦截网段：回环 / 私网 / 链路本地 / 保留 / 测试网段 / 组播 / 未用。
_V4_BLOCKED = [
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("192.0.0.0/24"),
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("198.18.0.0/15"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
    ipaddress.ip_network("224.0.0.0/4"),
    ipaddress.ip_network("240.0.0.0/4"),
]

_V6_BLOCKED = [
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("::/128"),
    ipaddress.ip_network("fc00::/7"),   # 唯一本地地址 ULA
    ipaddress.ip_network("fe80::/10"),  # 链路本地
    ipaddress.ip_network("ff00::/8"),   # 组播
]


class GuardError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


# ---------------------------------------------------------------- 主机与协议

def _parse_url(url):
    """极简 URL 拆分：(scheme, host, path)；不引入 urllib 接缝外的解析库。"""
    text = str(url or "")
    scheme = ""
    if "://" in text:
        scheme, text = text.split("://", 1)
    path = ""
    if "/" in text:
        hostport, path = text.split("/", 1)
        path = "/" + path
    else:
        hostport = text
    if hostport.startswith("["):
        host = hostport[1:].split("]", 1)[0]
    elif hostport.count(":") > 1:
        host = hostport  # IPv6 字面量（未加方括号），整体保留
    elif ":" in hostport:
        host = hostport.rsplit(":", 1)[0]
    else:
        host = hostport
    return scheme.lower(), host.lower().strip("[]"), path


def _unwrap(ip):
    """IPv4-mapped IPv6（::ffff:a.b.c.d）解包成 IPv4 地址对象。"""
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    return ip


def ip_is_private(ip_text):
    """字面量 IP 是否落在拦截网段；无法解析返回 None（交域名白名单/解析接缝判定）。"""
    try:
        ip = ipaddress.ip_address(str(ip_text or "").strip())
    except ValueError:
        return None
    ip = _unwrap(ip)
    nets = _V4_BLOCKED if isinstance(ip, ipaddress.IPv4Address) else _V6_BLOCKED
    return any(ip in net for net in nets)


def host_is_blocked(host):
    """主机名/字面量地址拦截：字面量直判；域名不在这里做 DNS（解析接缝回填后判定）。"""
    raw = (host or "").strip().lower()
    if raw.startswith("["):
        h = raw[1:].split("]", 1)[0]
    else:
        h = raw
    if not h:
        return True
    if h in ("localhost", "localhost."):
        return True
    # 先按字面量 IP（IPv4/IPv6）直判；解析不成再剥端口重试 IPv4。
    verdict = ip_is_private(h)
    if verdict is not None:
        return bool(verdict)
    if ":" in h:
        verdict = ip_is_private(h.rsplit(":", 1)[0])
        if verdict is not None:
            return bool(verdict)
    return False


# 端点路径段上限：段数与单段长度（字符）。超限即拒，不做截断。
MAX_PATH_SEGMENTS = 32
MAX_PATH_SEGMENT_LEN = 255


def path_problems(path):
    """端点 URL 的 path 段校验（纯函数：只读入参、无共享可变状态）。

    逐条对应需求里的「端点穿越校验」：
      ``..`` 穿越                    -> path_traversal
      URL 编码穿越（%2e/%2f/%5c 及大小写混合） -> path_encoded_traversal
      绝对路径 / 前导分隔符 / UNC      -> path_absolute
      空段与 ``.`` 段                 -> path_bad_segment
      Windows 保留名（含带扩展名）     -> path_reserved_name
      段数超限                        -> path_too_deep
      单段超长                        -> path_segment_too_long

    返回错误码列表（空列表 = 通过）；同一码只出现一次。
    末尾斜杠产生的空尾段视为「目录结尾」予以忽略，中间空段仍拒。
    """
    raw = str(path or "")
    if raw in ("", "/"):
        return []
    found = []

    def add(code):
        if code not in found:
            found.append(code)

    if _ENCODED_SEP.search(raw):
        add("path_encoded_traversal")
    if raw.startswith("//") or raw.startswith("\\") or "\\" in raw:
        add("path_absolute")
    rel = raw[1:] if raw.startswith("/") else raw
    if rel.startswith("/"):
        add("path_absolute")
    segments = rel.split("/")
    # 只放过「末尾斜杠」产生的那一个空段（目录结尾），a// 仍算中间空段。
    if len(segments) > 1 and segments[-1] == "":
        segments.pop()
    if len(segments) > MAX_PATH_SEGMENTS:
        add("path_too_deep")
    for seg in segments:
        if seg in ("", "."):
            add("path_bad_segment")
        elif seg == "..":
            add("path_traversal")
        elif _reserved_name(seg):
            add("path_reserved_name")
        elif len(seg) > MAX_PATH_SEGMENT_LEN:
            add("path_segment_too_long")
    return found


def validate_endpoint(endpoint, cfg=None):
    """校验端点协议、主机与路径。返回 ``{"ok", "errors"}``；错误码见 messages.yaml。

    解析后立刻校验 path（使用前），path 非法与协议/主机非法同样进 ``errors``，
    由调用方按统一错误机制（``_err(code, status, message)`` / ApiError）返回，不降级。
    """
    cfg = cfg or {}
    schemes = tuple(cfg.get("schemes") or DEFAULT_SCHEMES)
    allowed_hosts = cfg.get("allowed_hosts") or []
    errors = []
    endpoint = str(endpoint or "").strip()
    scheme, host, path = _parse_url(endpoint)
    if not scheme:
        errors.append("bad_endpoint")
        return {"ok": False, "errors": errors}
    if scheme not in schemes:
        errors.append("bad_scheme")
    if host and host_is_blocked(host):
        errors.append("blocked_host")
    if allowed_hosts and host and host not in allowed_hosts:
        errors.append("host_not_whitelisted")
    for code in path_problems(path):
        if code not in errors:
            errors.append(code)
    return {"ok": not errors, "errors": errors, "host": host,
            "scheme": scheme, "path": path}


def validate_redirect(base_url, location, cfg=None):
    """校验 30x 跳转目标：相对地址拼回 base 后，按端点规则复检目标主机与路径。

    跳转同样能带走 path（``Location: /a/../../etc``），所以 path 段与端点同口径校验。
    """
    if not location:
        return {"ok": False, "errors": ["bad_redirect"]}
    base_scheme, base_host, _ = _parse_url(base_url)
    target_scheme, target_host, target_path = _parse_url(location)
    if not target_scheme:
        target_scheme = base_scheme
    if not target_host:
        target_host = base_host
    if host_is_blocked(target_host):
        return {"ok": False, "errors": ["redirect_blocked_host"], "host": target_host}
    schemes = tuple((cfg or {}).get("schemes") or DEFAULT_SCHEMES)
    if target_scheme not in schemes:
        return {"ok": False, "errors": ["bad_scheme"], "host": target_host}
    bad_path = path_problems(target_path if "://" in str(location) else str(location))
    if bad_path:
        return {"ok": False, "errors": bad_path, "host": target_host}
    return {"ok": True, "errors": [], "host": target_host}


# ---------------------------------------------------------------- 对象键路径

def _reserved_name(part):
    stem = part.split(".", 1)[0].upper()
    return stem in _WINDOWS_RESERVED


def sanitize_key(key):
    """远端对象键校验：拒绝绝对路径 / UNC / ``..`` 穿越 / 编码穿越 / Windows 保留名。

    返回规范化 posix 键；不可信返回 None。
    """
    rel = str(key or "").replace("\\", "/")
    lowered = rel.lower()
    if _ENCODED_SEP.search(rel):
        return None
    if lowered.startswith("//"):
        return None  # UNC 路径
    if rel.startswith("/"):
        return None  # 绝对路径
    rel = rel.lstrip("/")
    parts = [p for p in rel.split("/") if p not in ("", ".")]
    for part in parts:
        if part == ".." or _reserved_name(part):
            return None
    return "/".join(parts)


# ---------------------------------------------------------------- 体积上限

def check_body_size(data, max_bytes):
    """响应/上传体体积校验；超限抛 GuardError。max_bytes 为 0/缺省表示不限制。"""
    size = len(data or b"")
    limit = int(max_bytes or 0)
    if limit > 0 and size > limit:
        raise GuardError("body_too_large", "body exceeds %d bytes" % limit)
    return size
