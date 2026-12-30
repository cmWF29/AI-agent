"""Pure file utilities."""

from __future__ import annotations

from hive_policy import module_text, policy



import os

import re

import tempfile

import time

from pathlib import Path

# 平台开关只在这里断言一次：用例改这个常量，不再改全局 os.name（那会让 pathlib 在
# 异平台真的去实例化 WindowsPath/PosixPath，CI 必炸）。
PLATFORM = "nt" if os.name == "nt" else "posix"





def replace_file(src, dst, attempts=policy.storage.replace_attempts):

    """Replace atomically, retrying busy destinations only on Windows."""

    if type(attempts) is not int or attempts <= 0:
        raise ValueError(module_text("agent_common/store", "invalid_replace_attempts"))

    delay = policy.storage.retry_initial

    for i in range(attempts):

        try:

            os.replace(src, dst)
            if os.name == "posix":
                directory = os.open(Path(dst).parent, os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)

            return

        except PermissionError:

            if PLATFORM != "nt" or i + 1 >= attempts:

                raise

            time.sleep(delay)

            delay = min(delay * policy.storage.retry_multiplier, policy.storage.retry_ceiling)





def ensure_dir(path):

    Path(path).mkdir(parents=True, exist_ok=True)

    return Path(path)





def create_bytes_atomic(path, data):
    """Expose only a complete file and never replace an existing name."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as target:
            target.write(data)
            target.flush()
            os.fsync(target.fileno())
        if os.name == "nt":
            os.rename(tmp, path)
        else:
            os.link(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def write_text_atomic(path, text):

    """Flush the staged file before replacing its destination."""

    p = Path(path)

    p.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp = tempfile.mkstemp(dir=str(p.parent), suffix=".tmp")

    try:

        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:

            f.write(text)
            f.flush()
            os.fsync(f.fileno())

        replace_file(tmp, p)

    finally:

        if os.path.exists(tmp):

            os.unlink(tmp)

    return p





def write_bytes_atomic(path, data):

    """二进制原子写：临时文件 + 原子改名，掉电不留半个文件。"""

    p = Path(path)

    p.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp = tempfile.mkstemp(dir=str(p.parent), suffix='.tmp')

    try:

        with os.fdopen(fd, 'wb') as f:

            f.write(data)
            f.flush()
            os.fsync(f.fileno())

        replace_file(tmp, p)

    finally:

        if os.path.exists(tmp):

            os.unlink(tmp)

    return p





def _read_text_once(path):
    """单次读文本；单独成函数，平台分支用例可替换 IO 而不改真实 os.name。"""
    return Path(path).read_text(encoding="utf-8")


def read_text(path, attempts=policy.storage.read_attempts):
    """读文本；Windows 上目标正被原子改名/杀软扫描时短暂占用，退避重读。"""
    delay = policy.storage.retry_initial
    for i in range(attempts):
        try:
            return _read_text_once(path)
        except PermissionError:
            if PLATFORM != "nt" or i + 1 >= attempts:
                raise
            time.sleep(delay)
            delay = min(delay * policy.storage.retry_multiplier, policy.storage.retry_ceiling)





def write_text(path, text):

    p = Path(path)

    p.parent.mkdir(parents=True, exist_ok=True)

    p.write_text(text, encoding="utf-8")

    return p





def safe_id(text):

    t = (text or "").strip().lower()

    t = re.sub(r"[^a-z0-9\u4e00-\u9fff._-]+", "-", t)

    t = re.sub(r"-+", "-", t).strip(".-")

    return t or "item"





def write_bytes(path, data):

    p = Path(path)

    p.parent.mkdir(parents=True, exist_ok=True)

    p.write_bytes(data)

    return p





def modules_root():

    """仓库里的 modules 根（从本文件往上找）。"""

    for parent in Path(__file__).resolve().parents:

        if parent.name == "modules":

            return parent

    raise ValueError(module_text("agent_common/store", "missing_modules"))

