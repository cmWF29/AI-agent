"""Keep the original UTF-8 text or store a smaller, independently readable gzip member."""
import gzip
import io
from pathlib import Path
import zlib

from hive_policy import module_text, policy


def archive(module, relative):
    if module != "agent/logs":
        return False
    match Path(relative).parts:
        case ("wire", _, name):
            return name.startswith("practice-") and name.endswith(".jsonl")
        case ("context", _, name):
            return name.endswith(".json")
    return False


def pack(text):
    raw = text.encode("utf-8")
    if len(raw) > policy.storage.whole_file_bytes:
        raise ValueError(module_text("agent_common/store", "whole_file_limit"))
    if len(raw) >= policy.storage.log_gzip_min_bytes:
        packed = gzip.compress(raw, compresslevel=policy.storage.log_gzip_level, mtime=0)
        if len(packed) < len(raw):
            return packed
    return text


def unpack(body):
    """SQLite returns TEXT as str. Files and SQLite BLOBs supply bytes."""
    if isinstance(body, str):
        return body
    if not isinstance(body, bytes):
        raise ValueError(module_text("agent_common/store", "invalid_log_record"))
    limit = policy.storage.whole_file_bytes
    if len(body) > limit:
        raise ValueError(module_text("agent_common/store", "whole_file_limit"))
    if body.startswith(b"\x1f\x8b"):
        try:
            # Concatenated members share one output budget.
            with gzip.GzipFile(fileobj=io.BytesIO(body), mode="rb") as stream:
                raw = stream.read(limit + 1)
            if len(raw) > limit:
                raise ValueError(module_text("agent_common/store", "whole_file_limit"))
            return raw.decode("utf-8")
        except (gzip.BadGzipFile, EOFError, zlib.error) as exc:
            raise ValueError(module_text("agent_common/store", "invalid_log_record")) from exc
    return body.decode("utf-8")
