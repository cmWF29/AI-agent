"""Handle JSON, YAML, SSE, binary conversions and digests. Return failures as {ok: False, error} without raising exceptions."""
from __future__ import annotations

from hive_policy import module_text, policy

import base64
import hashlib
import json
import secrets
import uuid
import zlib

import yaml

# 优先 C 扩展 Loader/Dumper（libyaml），解析/序列化大报文约快一个数量级；
# 环境无 C 扩展时回退纯 Python Safe 版本，语义同为安全子集。
_YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
_YAML_DUMPER = getattr(yaml, "CSafeDumper", yaml.SafeDumper)


# Strict codecs for in-process parsing, including duplicate-key and streaming checks.
loads = json.loads
dumps = json.dumps
JSONDecodeError = json.JSONDecodeError


def pack_text(text):
    """Store UTF-8 text without normalizing its contents or line endings."""
    return base64.b64encode(zlib.compress(text.encode("utf-8"))).decode("ascii")


def unpack_text(blob):
    try:
        return zlib.decompress(base64.b64decode(blob, validate=True)).decode("utf-8")
    except (TypeError, zlib.error, ValueError):
        raise ValueError("Invalid compressed UTF-8 text.") from None


def uuid_text(value):
    return str(uuid.UUID(value))


def json_encode(value):
    try:
        return {"ok": True, "text": json.dumps(value, ensure_ascii=False)}
    except (TypeError, ValueError) as exc:
        return {"ok": False, "error": str(exc), "code": "encode_failed"}


def distinct_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError(module_text("agent_common/codec", "duplicate_key", key=repr(key)))
        fields[key] = value
    return fields


def json_decode(text, unique_keys=False):
    try:
        return {"ok": True, "value": json.loads(text or "null", object_pairs_hook=distinct_fields if unique_keys else None)}
    except (TypeError, ValueError) as exc:
        return {"ok": False, "error": str(exc), "code": "decode_failed"}


def yaml_encode(value):
    try:
        text = yaml.dump(value, Dumper=_YAML_DUMPER, allow_unicode=True,
                         sort_keys=False, default_flow_style=False)
        return {"ok": True, "text": text}
    except (TypeError, ValueError, yaml.YAMLError) as exc:
        return {"ok": False, "error": str(exc), "code": "encode_failed"}


def yaml_encode_flow(value):
    """报文/SSE 用：YAML flow 单行，保持现有分帧与 Content-Length。"""
    try:
        # 无限宽度：不然长值会在 80 列处折行，SSE 只认 `data:` 首行，帧就被截断
        text = yaml.dump(value, Dumper=_YAML_DUMPER, allow_unicode=True,
                         sort_keys=False, default_flow_style=True, width=10 ** 9)
        return {"ok": True, "text": text.strip()}
    except (TypeError, ValueError, yaml.YAMLError) as exc:
        return {"ok": False, "error": str(exc), "code": "encode_failed"}


def yaml_decode(text):
    if isinstance(text, str) and text.startswith('{"'):
        try:
            return {"ok": True, "value": json.loads(text)}
        except ValueError:
            pass
    try:
        return {"ok": True, "value": yaml.load(text or "null", Loader=_YAML_LOADER)}
    except yaml.YAMLError as exc:
        return {"ok": False, "error": str(exc), "code": "decode_failed"}


def sse_decode(text):
    """把 `data: {...}` 行解析成对象列表；非 data 行（注释/空行）忽略。"""
    if not isinstance(text, (str, bytes, bytearray)):
        return {"ok": False, "error": module_text("agent_common/codec", "invalid_sse"), "code": "decode_failed"}
    if isinstance(text, (bytes, bytearray)):
        text = bytes(text).decode("utf-8", "replace")
    items = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("data:"):
            continue
        chunk = line[5:].strip()
        if chunk == "[DONE]":
            continue
        try:
            items.append(json.loads(chunk))
        except ValueError:
            continue
    return {"ok": True, "items": items}


_DIGEST_ALGOS = {"md5", "sha1", "sha224", "sha256", "sha384", "sha512", "blake2b", "blake2s"}
_NONCE_MIN = policy.session.nonce_floor
_NONCE_MAX = policy.session.nonce_ceiling


def digest(text, algorithm="sha256"):
    """摘要：内容指纹，不是业务语义。

    算法名来自不可信输入，不能直接 ``getattr(hashlib, name)``：那会把
    ``pbkdf2_hmac``/``scrypt`` 这类高开销函数当成摘要调用，形成 CPU/内存放大。
    只放行固定摘要族，未知算法返回结构化错误。
    """
    algo_name = str(algorithm or "sha256").strip().lower()
    if algo_name not in _DIGEST_ALGOS:
        return {"ok": False, "error": module_text("agent_common/codec", "digest_failure", algorithm=algo_name),
                "code": "bad_algorithm"}
    try:
        algo = getattr(hashlib, algo_name)
        raw = text if isinstance(text, (bytes, bytearray)) else str(text or "").encode("utf-8")
        return {"ok": True, "hex": algo(bytes(raw)).hexdigest()}
    except (AttributeError, TypeError, ValueError) as exc:
        return {"ok": False, "error": str(exc), "code": "bad_algorithm"}


def nonce(length=policy.session.nonce_bytes):
    """安全随机令牌：URL 安全，给会话/一次性凭证用。

    长度是调用方可控值，必须有硬上限；否则一个请求就能让 ``token_urlsafe``
    分配超大字符串，拖垮进程。低于 8 仍按 8，高于 4096 按 4096。
    """
    try:
        size = max(_NONCE_MIN, min(_NONCE_MAX, int(length or policy.session.nonce_bytes)))
        return {"ok": True, "token": secrets.token_urlsafe(size)}
    except (TypeError, ValueError) as exc:
        return {"ok": False, "error": str(exc), "code": "nonce_failed"}


def hex_from_base64(text):
    try:
        return {"ok": True, "hex": base64.b64decode(str(text or ""), validate=True).hex()}
    except (TypeError, ValueError) as exc:
        return {"ok": False, "error": str(exc), "code": "decode_failed"}
