"""Read scoped files. Cache character offsets only, never file contents."""
from __future__ import annotations

from hive_policy import module_text, policy

import base64
import codecs
import hashlib
import os
import stat
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path


_REVISIONS = ".hive-attachments"


def _fingerprint(origin):
    return hashlib.sha256(origin.encode("utf-8") + b"\0")


def _unavailable():
    return ValueError(module_text("agent_common/store", "invalid_attachment"))


def private_path(relative):
    return any(part.rstrip(" .").casefold() == _REVISIONS for part in relative.parts)


def public_path(root, path):
    """Keep the private revision namespace out of ordinary file operations."""
    if private_path(path.relative_to(root)):
        raise _unavailable()
    _regular_location(root, path)


def _regular_location(root, path):
    for current in (path, *path.parents):
        if current == root:
            break
        if current.is_symlink() or current.is_junction():
            raise _unavailable()
    if path.exists():
        record = path.stat(follow_symlinks=False)
        if record.st_nlink != 1 or not stat.S_ISREG(record.st_mode):
            raise _unavailable()


def attachment_path(root, path, revision):
    if (not isinstance(revision, str) or len(revision) != len(hashlib.sha256().hexdigest())
            or any(c not in "0123456789abcdef" for c in revision)):
        raise _unavailable()
    saved = path.parent / _REVISIONS / revision
    _regular_location(root, saved)
    return saved


def retained_copy(root, path, origin, raw):
    digest = _fingerprint(origin)
    digest.update(raw)
    revision = digest.hexdigest()
    saved = attachment_path(root, path, revision)
    if saved.exists() and saved.read_bytes() != raw:
        raise _unavailable()
    return revision, saved


def _verify_revision(stream, origin, revision):
    if revision is None:
        return
    checked = os.fstat(stream.fileno())
    if not stat.S_ISREG(checked.st_mode) or checked.st_nlink != 1:
        raise _unavailable()
    digest = _fingerprint(origin)
    while block := stream.read(policy.storage.read_bytes):
        digest.update(block)
    if digest.hexdigest() != revision:
        raise _unavailable()
    stream.seek(0)


def _version(stream):
    stat = os.fstat(stream.fileno())
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


@lru_cache(maxsize=policy.storage.archive_cache)
def _layout(path, version):
    decoder = codecs.getincrementaldecoder("utf-8")()
    offsets = [(0, 0)]
    chars = 0
    with path.open("rb") as stream:
        if _version(stream) != version:
            raise OSError(module_text("agent_common/store", "open_changed"))
        try:
            while block := stream.read(policy.storage.read_bytes):
                chars += len(decoder.decode(block))
                offsets.append((chars, stream.tell() - len(decoder.getstate()[0])))
            decoder.decode(b"", final=True)
        except UnicodeDecodeError:
            return "binary", 4 * ((version[2] + 2) // 3), ()
    return "utf8", chars, tuple(offsets)


def _find(stream, offsets, version, start, keyword):
    first, byte = offsets[bisect_right(offsets, (start, version[2])) - 1]
    stream.seek(byte)
    decoder = codecs.getincrementaldecoder("utf-8")()
    carry = ""
    found = None
    while block := stream.read(max(policy.storage.read_bytes, len(keyword))):
        text = carry + decoder.decode(block)
        pos = text.find(keyword, max(0, start - first))
        if pos >= 0:
            if found is not None:
                return found, first + pos
            found = first + pos
            start = found + 1
            again = text.find(keyword, pos + 1)
            if again >= 0:
                return found, first + again
        keep = min(len(text), len(keyword) - 1)
        first += len(text) - keep
        carry = text[-keep:] if keep else ""
    return found, None


def read_page(path, offset, limit, cap, keyword=None, *, origin=None, revision=None, archive=False):
    if keyword is not None and (not isinstance(keyword, str) or not keyword):
        raise ValueError(module_text("agent_common/store", "empty_keyword"))
    if offset < 0 or (limit is not None and limit <= 0) or cap <= 0:
        raise ValueError(module_text("agent_common/store", "invalid_page"))
    if not path.is_file():
        return dict(exists=False, size=0, encoding="utf8", text="", total=0, offset=offset)
    if archive:
        from . import _log_codec
        text = _log_codec.unpack(bounded_bytes(path))
        result = dict(exists=True, size=len(text.encode()), encoding="utf8", total=len(text), offset=offset)
        if keyword is not None:
            hit = text.find(keyword, offset)
            if hit < 0:
                return dict(result, text="", matched=False)
            following = text.find(keyword, hit + 1)
            result.update(offset=hit, matched=True, next_match_offset=following if following >= 0 else None)
            offset = hit
        page = text[offset:offset + min(limit or cap, cap)]
        result["text"] = page.encode()[:cap].decode(errors="ignore")
        if page and not result["text"]:
            raise ValueError(module_text("agent_common/store", "page_bytes", size=len(page[0].encode())))
        return result
    with path.open("rb") as stream:
        version = _version(stream)
        _verify_revision(stream, origin, revision)
        encoding, total, offsets = _layout(path, version)
        match = {}
        if keyword is not None:
            if encoding != "utf8":
                raise ValueError(module_text("agent_common/store", "binary_search"))
            hit, following = _find(stream, offsets, version, offset, keyword) if offset < total else (None, None)
            if _version(stream) != version:
                raise OSError(module_text("agent_common/store", "search_changed"))
            if hit is None:
                return dict(exists=True, size=version[2], encoding=encoding, text="", total=total,
                            offset=offset, matched=False)
            match = dict(matched=True, next_match_offset=following)
            offset = hit
        count = min(max(total - offset, 0), cap, limit if limit is not None else cap)
        body = ""
        if count and encoding == "binary":
            start, skip = divmod(offset, 4)
            stream.seek(3 * start)
            raw = stream.read(3 * ((skip + count + 3) // 4))
            body = base64.b64encode(raw).decode("ascii")[skip:skip + count]
        elif count:
            char_start, byte_start = offsets[bisect_right(offsets, (offset, version[2])) - 1]
            stream.seek(byte_start)
            span = offset - char_start + count
            chunk = codecs.getincrementaldecoder("utf-8")().decode(stream.read(4 * span))
            text = chunk[offset - char_start:span]
            body = text.encode("utf-8")[:cap].decode("utf-8", errors="ignore")
            if text and not body:
                required = len(text[0].encode("utf-8"))
                raise ValueError(module_text("agent_common/store", "page_bytes", size=required))
        if _version(stream) != version or (count and not body):
            raise OSError(module_text("agent_common/store", "paging_changed"))
        return dict(exists=True, size=version[2], encoding=encoding, text=body, total=total, offset=offset, **match)


def bounded_bytes(path, remaining=None):
    limit = policy.storage.whole_file_bytes if remaining is None else remaining
    with path.open("rb") as stream:
        raw = stream.read(min(limit, os.fstat(stream.fileno()).st_size) + 1)
        if len(raw) > limit or stream.read(1):
            raise ValueError(module_text("agent_common/store", "whole_file_limit"))
        return raw


def read_bytes_resolved(ctx, path, *, origin=None, revision=None, bounded=False):
    """Read an entire file for download, or return None if missing."""
    p = Path(path)
    if p.is_file():
        raw = bounded_bytes(p) if bounded else p.read_bytes()
        if revision is not None:
            digest = _fingerprint(origin)
            digest.update(raw)
            if digest.hexdigest() != revision:
                raise _unavailable()
        return raw
    return None


def read_text_resolved(ctx, path):
    """Decode UTF-8 with replacement for invalid bytes. Return None if missing."""
    raw = read_bytes_resolved(ctx, path)
    if raw is None:
        return None
    return raw.decode("utf-8", errors="replace")
