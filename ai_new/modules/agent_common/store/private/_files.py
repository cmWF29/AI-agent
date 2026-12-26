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

    """原子改名；Windows 上杀软/读句柄短暂占用目标时退避重试，不把并发放大成写失败。"""

    delay = policy.storage.retry_initial

    for i in range(attempts):

        try:

            os.replace(src, dst)

            return

        except PermissionError:

            if PLATFORM != "nt" or i + 1 >= attempts:

                raise

            time.sleep(delay)

            delay = min(delay * policy.storage.retry_multiplier, policy.storage.retry_ceiling)





def ensure_dir(path):

    Path(path).mkdir(parents=True, exist_ok=True)

    return Path(path)





def write_text_atomic(path, text):

    """先写临时文件再改名：断电/并发都不会留下半个文件。"""

    p = Path(path)

    p.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp = tempfile.mkstemp(dir=str(p.parent), suffix=".tmp")

    try:

        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:

            f.write(text)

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





def append_text_atomic(path, text):

    """追加写走「读全量 → 临时文件 → 原子改名」：不留半截文件。



    这只防半截落盘，不替代互斥锁；并发写同一文档的临界区要由调用方经

    文档级锁包住。

    """

    p = Path(path)

    p.parent.mkdir(parents=True, exist_ok=True)

    existing = p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""

    fd, tmp = tempfile.mkstemp(dir=str(p.parent), suffix=".tmp")

    try:

        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:

            f.write(existing)

            f.write(text)

        replace_file(tmp, p)

    finally:

        if os.path.exists(tmp):

            os.unlink(tmp)

    return p





def remove_tree(path):

    import shutil

    shutil.rmtree(str(path), ignore_errors=True)





def pack(dest, entries, only=None):

    """entries: [(目录, 归档前缀)]；把目录内容压进 dest（zip）。

    only 非空时只打包相对目录根、且 posix 相对路径命中清单的文件（装配给的 scripts 清单）；
    缺省 None 时全量 rglob，保持旧行为。
    """

    import zipfile

    dest = Path(dest)

    dest.parent.mkdir(parents=True, exist_ok=True)

    allowed = set(only) if only else None

    with zipfile.ZipFile(str(dest), "w", zipfile.ZIP_DEFLATED) as zf:

        for root, arc in entries:

            root = Path(root)

            if not root.is_dir():

                continue

            for item in sorted(root.rglob("*")):

                if item.is_file():

                    rel = item.relative_to(root).as_posix()

                    if allowed is not None and rel not in allowed:

                        continue

                    zf.write(str(item), (arc.rstrip("/") + "/" + rel).lstrip("/"))

    return dest





def modules_root():

    """仓库里的 modules 根（从本文件往上找）。"""

    for parent in Path(__file__).resolve().parents:

        if parent.name == "modules":

            return parent

    raise ValueError(module_text("agent_common/store", "missing_modules"))

