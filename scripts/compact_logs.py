"""Preview or compact a stopped Hive storage root. No ticket service is started."""
import argparse
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
import tempfile
import uuid


class Skip(Exception):
    """Leave an unrecognized, shared or active file untouched."""


def _uuid(name):
    try:
        return str(uuid.UUID(name)) == name
    except ValueError:
        return False


def _regular(path, *, directory=False):
    info = path.stat(follow_symlinks=False)
    if path.is_symlink() or path.is_junction() or path.resolve(strict=True) != path:
        raise Skip("linked path")
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise Skip("not a directory")
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise Skip("not a private regular file")
    return info


def _access(path, info):
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        # Require the staging file to have the same owner, group and DACL before writing.
        security = ctypes.WinDLL("advapi32", use_last_error=True).GetFileSecurityW
        security.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.LPVOID,
                             wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
        flags = 1 | 2 | 4  # OWNER_SECURITY_INFORMATION, GROUP_SECURITY_INFORMATION, DACL_SECURITY_INFORMATION
        length = wintypes.DWORD()
        security(str(path), flags, None, 0, ctypes.byref(length))
        descriptor = ctypes.create_string_buffer(length.value)
        if not security(str(path), flags, descriptor, length.value, ctypes.byref(length)):
            raise ctypes.WinError(ctypes.get_last_error())
        return descriptor.raw
    attributes = {k: os.getxattr(path, k) for k in os.listxattr(path)} if hasattr(os, "listxattr") else {}
    return info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode), attributes


def _identity(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _idle(path):
    if path.suffix == ".sqlite3" and any(os.path.lexists(str(path) + ext) for ext in ("-journal", "-wal", "-shm")):
        raise Skip("SQLite sidecar present")


@contextmanager
def _stage(path, original):
    descriptor, name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    os.close(descriptor)
    target = Path(name)
    try:
        access = _access(path, original)
        if os.name == "posix":
            os.chmod(target, stat.S_IMODE(original.st_mode))
        if _access(target, _regular(target)) != access:
            raise Skip("different staging owner or access controls")
        yield target
        if target.stat().st_size >= original.st_size:
            raise Skip("no file size reduction")
        with target.open("r+b") as stream:
            os.fsync(stream.fileno())
        os.utime(target, ns=(original.st_atime_ns, original.st_mtime_ns))
        fresh = _regular(target)
        if fresh.st_mtime_ns != original.st_mtime_ns or _access(target, fresh) != access:
            raise Skip("cannot preserve metadata")
        _idle(path)
        current = _regular(path)
        if _identity(current) != _identity(original) or _access(path, current) != access:
            raise Skip("source changed")
        os.replace(target, path)
    finally:
        target.unlink(missing_ok=True)


def _schema(db):
    return db.execute("SELECT type,name,sql FROM sqlite_schema ORDER BY name").fetchall()


def _database(path):
    return sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)


def _records(db):
    cursor = db.cursor()
    cursor.execute("SELECT bucket,name,rev,body FROM rows ORDER BY bucket,name,rev")
    return cursor


def _check(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity check failed")


def _journal_file(path, info, apply):
    from ai_new.modules.agent_common.store.private import _journal, _log_codec
    with closing(_database(path)) as source, closing(sqlite3.connect(":memory:")) as schema:
        _journal.create_tables(schema)
        if _schema(source) != _schema(schema) or any(
                source.execute(pragma).fetchone() != schema.execute(pragma).fetchone()
                for pragma in ("PRAGMA application_id", "PRAGMA user_version", "PRAGMA encoding")):
            raise Skip("unknown journal schema")
        _check(source)
        savings = 0
        for bucket, name, rev, value in _records(source):
            if (bucket not in {"checkpoint", "source", "ticket", "inbox", "decision", "delivery",
                               "frame", "practice", "timeline"}
                    or not isinstance(name, str) or type(rev) is not int or rev <= 0):
                raise Skip("unknown journal key")
            _journal.decode(value)
            if isinstance(value, str):
                packed = _log_codec.pack(value)
                if isinstance(packed, bytes):
                    savings += len(value.encode("utf-8")) - len(packed)
    if not apply or not savings:
        return savings
    with _stage(path, info) as target:
        with closing(_database(path)) as source, closing(sqlite3.connect(target)) as dest, dest:
            # The only writable database is disposable until verification and replacement.
            dest.execute("PRAGMA journal_mode=OFF")
            _journal.create_tables(dest)
            dest.executemany("INSERT INTO rows VALUES (?,?,?,?)",
                             ((bucket, name, rev, _log_codec.pack(value) if isinstance(value, str) else value)
                              for bucket, name, rev, value in _records(source)))
        with closing(_database(path)) as source, closing(_database(target)) as dest:
            _check(dest)
            if _schema(source) != _schema(dest):
                raise ValueError("journal schema changed")
            for old, new in zip(_records(source), _records(dest), strict=True):
                if old[:-1] != new[:-1] or _log_codec.unpack(old[-1]) != _log_codec.unpack(new[-1]):
                    raise ValueError("journal verification failed")
        saved = info.st_size - target.stat().st_size
    return saved


def _archive_file(path, info, apply):
    from ai_new.modules.agent_common.store.private import _log_codec
    raw = path.read_bytes()
    original = _log_codec.unpack(raw)
    if path.suffix == ".json":
        item = json.loads(original)
        if (not isinstance(item, dict) or set(item) != {"text"} or not isinstance(item["text"], str)
                or hashlib.sha256(item["text"].encode("utf-8")).hexdigest() != path.stem):
            raise Skip("unrecognized context source or digest")
    else:
        for line in original.rstrip("\n").split("\n"):
            item = json.loads(line)
            if not isinstance(item, dict) or set(item) != {"wire"} or not isinstance(item["wire"], dict):
                raise Skip("unrecognized wire record")
    if raw.startswith(b"\x1f\x8b"):
        return 0
    packed = _log_codec.pack(original)
    if isinstance(packed, str):
        return 0
    if apply:
        with _stage(path, info) as target:
            target.write_bytes(packed)
            if _log_codec.unpack(target.read_bytes()).encode("utf-8") != raw:
                raise ValueError("archive verification failed")
    return len(raw) - len(packed)


def _candidates(root, kind, row):
    directory = root / kind
    if not os.path.lexists(directory):
        return
    _regular(directory, directory=True)
    for entry in sorted(directory.iterdir()):
        if kind == "journals":
            if entry.suffix == ".sqlite3" and _uuid(entry.stem):
                yield entry
            continue
        if kind == "context" and not _uuid(entry.name):
            continue
        if kind == "wire" and not re.fullmatch(r"run-[\w-]+", entry.name):
            continue
        try:
            _regular(entry, directory=True)
        except Skip as reason:
            row["skipped"] += 1
            print("Skipped", entry.relative_to(root), reason, file=sys.stderr)
            continue
        pattern = r"[a-f0-9]{64}\.json" if kind == "context" else r"practice-[1-9][0-9]*\.jsonl"
        for path in sorted(entry.iterdir()):
            if re.fullmatch(pattern, path.name):
                yield path


def compact(data_root, *, apply=False):
    root = data_root.absolute() / "agent" / "logs"
    for directory in (data_root.absolute(), root.parent, root):
        _regular(directory, directory=True)
    counts = {}
    for kind in ("journals", "wire", "context"):
        row = counts[kind] = dict.fromkeys(("files", "changed", "saved_bytes", "skipped", "errors"), 0)
        try:
            for path in _candidates(root, kind, row):
                row["files"] += 1
                try:
                    info = _regular(path)
                    _idle(path)
                    saved = (_journal_file if kind == "journals" else _archive_file)(path, info, apply)
                    if saved:
                        row["changed"] += 1
                        row["saved_bytes"] += saved
                except Skip as reason:
                    row["skipped"] += 1
                    print("Skipped", path.relative_to(root), reason, file=sys.stderr)
                except (ValueError, OSError, sqlite3.Error, RecursionError) as exc:
                    row["errors"] += 1
                    print("Failed", path.relative_to(root), type(exc).__name__, file=sys.stderr)
        except (Skip, OSError) as exc:
            row["errors"] += 1
            print("Cannot finish scanning", kind, exc, file=sys.stderr)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True, help="Local AI_NEW_DATA with matching demand YAML.")
    parser.add_argument("--apply", action="store_true", help="Replace verified files. Stop all readers and writers first.")
    args = parser.parse_args()
    if os.environ.get("AI_NEW_STORE_URL"):
        parser.error("Run on the local storage host.")
    os.environ["AI_NEW_DATA"] = str(args.data_root.absolute())
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    try:
        counts = compact(args.data_root, apply=args.apply)
    except (Skip, OSError) as exc:
        parser.error(str(exc))
    print("Bytes saved on disk" if args.apply else "Preview of payload savings before SQLite page overhead")
    print(json.dumps(counts, sort_keys=True))
    return int(any(row["errors"] for row in counts.values()))


if __name__ == "__main__":
    raise SystemExit(main())
