"""Read scoped files. Cache character offsets only, never file contents."""
from __future__ import annotations

from hive_policy import policy

import base64
import codecs
import os
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path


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
            raise OSError("File changed while opening a page. Read the current file again.")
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


def read_page(path, offset, limit, cap, keyword=None):
    if keyword is not None and (not isinstance(keyword, str) or not keyword):
        raise ValueError("Use a nonempty literal keyword or omit it for a page read.")
    if offset < 0 or (limit is not None and limit <= 0) or cap <= 0:
        raise ValueError("Use a nonnegative offset and a positive limit and byte allowance.")
    if not path.is_file():
        return dict(exists=False, size=0, encoding="utf8", text="", total=0, offset=offset)
    with path.open("rb") as stream:
        version = _version(stream)
        encoding, total, offsets = _layout(path, version)
        match = {}
        if keyword is not None:
            if encoding != "utf8":
                raise ValueError("Literal search requires UTF-8 text. Omit keyword to read this binary file.")
            hit, following = _find(stream, offsets, version, offset, keyword) if offset < total else (None, None)
            if _version(stream) != version:
                raise OSError("File changed during search. Read the current file again.")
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
                raise ValueError(f"The next UTF-8 character needs {required} bytes. Increase the page byte allowance.")
        if _version(stream) != version or (count and not body):
            raise OSError("File changed during paging. Read the current file again.")
        return dict(exists=True, size=version[2], encoding=encoding, text=body, total=total, offset=offset, **match)


def read_bytes_resolved(ctx, path):
    """Read an entire file for download, or return None if missing."""
    p = Path(path)
    if p.is_file():
        return p.read_bytes()
    return None


def read_text_resolved(ctx, path):
    """Decode UTF-8 with replacement for invalid bytes. Return None if missing."""
    raw = read_bytes_resolved(ctx, path)
    if raw is None:
        return None
    return raw.decode("utf-8", errors="replace")
