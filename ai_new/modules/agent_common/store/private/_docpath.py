"""Require the resolved realpath of each relative document path to stay inside the module data root.

Check containment without reading contents or writing files. Reject absolute paths, .. traversal,
URL-encoded and double-encoded traversal, UNC paths, null bytes, Windows reserved names and overlong paths.
"""
from __future__ import annotations

from hive_policy import module_text, policy

import re
import urllib.parse

from . import _panel

MAX_PATH_LEN = policy.storage.path_chars
MAX_SEG_LEN = policy.storage.segment_chars

_WIN_RESERVED = {"CON", "PRN", "AUX", "NUL"}
_WIN_RESERVED |= {"COM%d" % i for i in range(1, 10)}
_WIN_RESERVED |= {"LPT%d" % i for i in range(1, 10)}

_ABS_RE = re.compile(r"^[A-Za-z]:[\\/]")


def _decode_twice(raw):
    """剥两层百分号编码：单层 ``%2e%2e`` 与双重 ``%252e%252e`` 都还原成字面片段再判。"""
    once = urllib.parse.unquote(raw)
    if once != raw:
        return urllib.parse.unquote(once)
    return once


def _segments(rel):
    return [s for s in str(rel or "").replace("\\", "/").split("/")
            if s not in ("", ".")]


def _resolved_path(path):
    """Compare local and UNC drives consistently when Windows retains an extended prefix."""
    extended = "\\\\?\\"
    if not path.drive.startswith(extended):
        return path
    drive = path.drive[len(extended):]
    if drive.startswith("UNC\\"):
        drive = "\\\\" + drive[4:]
    elif not re.fullmatch(r"[a-zA-Z]:", drive):
        return path
    return type(path)(drive + "\\", *path.parts[1:])


def module_parts(module):
    name = str(module or "").replace("\\", "/")
    parts = name.split("/")
    if any(not s or s in (".", "..") or ":" in s or "\x00" in s or s.rstrip(" .") != s
           for s in parts):
        raise ValueError(module_text("agent_common/store", "module_parent"))
    return parts


def guard(module, rel, data_root=None):
    """集中越界/注入校验。

    返回 ``{ok, rel, real, root}``；失败 ``{ok: False, code, error}``。
    校验顺序：空字节 → 总长 → 编码还原 → 绝对/UNC → 穿越片段 → 保留名/段长 → realpath 包含。
    """
    raw = str(rel or "")
    if "\x00" in raw:
        return {"ok": False, "code": "null_byte", "error": module_text("agent_common/store", "null_byte")}
    if len(raw) > MAX_PATH_LEN:
        return {"ok": False, "code": "path_too_long", "error": module_text("agent_common/store", "path_length")}

    decoded = _decode_twice(raw)
    if decoded.startswith(("/", "\\")) or ":" in decoded:
        return {"ok": False, "code": "abs_path",
                "error": module_text("agent_common/store", "absolute")}

    parts = _segments(decoded)
    if any(s == ".." for s in parts):
        return {"ok": False, "code": "traversal", "error": module_text("agent_common/store", "parent_path")}
    for seg in parts:
        if len(seg) > MAX_SEG_LEN:
            return {"ok": False, "code": "path_too_long", "error": module_text("agent_common/store", "segment_length")}
        stem = seg.split(".")[0].upper()
        if stem in _WIN_RESERVED:
            return {"ok": False, "code": "reserved_name",
                    "error": module_text("agent_common/store", "reserved")}

    try:
        module_parts(module)
    except ValueError:
        return {"ok": False, "code": "traversal", "error": module_text("agent_common/store", "module_parent")}

    root_real = _panel._dir_of(module, data_root).resolve(strict=False)
    real = (root_real / decoded).resolve(strict=False)
    if not _resolved_path(real).is_relative_to(_resolved_path(root_real)):
        return {"ok": False, "code": "escape", "error": module_text("agent_common/store", "outside")}
    return {"ok": True, "rel": raw, "real": str(real), "root": str(root_real)}


def resolve(module, rel):
    """解析模块数据根之下的相对路径。

    返回 ``{ok, rel, real, root}``；失败 ``{ok: False, code, error}``。
    """
    return guard(module, rel)


def guard_pattern(pattern):
    """通配模式的越界校验：模式本身不许逃出数据根。

    ``guard`` 只管具体路径，``walk`` / ``walk_text`` / ``glob`` 用的是 pattern：
    ``../../*.py`` 不经过 guard，``rglob`` 会照着实打实地跨出数据根把源码读回来。
    这里与 guard 同一套逐段判定，只是放行通配符（``* ? [``）。

    返回 ``{ok, pattern}``；失败 ``{ok: False, code, error}``。
    """
    raw = str(pattern or "")
    if "\x00" in raw:
        return {"ok": False, "code": "null_byte", "error": module_text("agent_common/store", "pattern_null")}
    if len(raw) > MAX_PATH_LEN:
        return {"ok": False, "code": "path_too_long", "error": module_text("agent_common/store", "pattern_length")}
    decoded = _decode_twice(raw)
    if decoded.startswith(("/", "\\")) or ":" in decoded:
        return {"ok": False, "code": "abs_path",
                "error": module_text("agent_common/store", "pattern_absolute")}
    parts = _segments(decoded)
    if any(s == ".." for s in parts):
        return {"ok": False, "code": "traversal", "error": module_text("agent_common/store", "pattern_parent")}
    for seg in parts:
        if len(seg) > MAX_SEG_LEN:
            return {"ok": False, "code": "path_too_long", "error": module_text("agent_common/store", "pattern_segment")}
        stem = seg.split(".")[0].upper()
        if stem in _WIN_RESERVED:
            return {"ok": False, "code": "reserved_name",
                    "error": module_text("agent_common/store", "reserved")}
    return {"ok": True, "pattern": decoded}
