# -*- coding: utf-8 -*-
"""tools/demand 收编脚本共享的路径与自测引导。

约定：
- ``--root`` 指向 hive-ai 仓库根，默认由本文件位置推断（``tools/demand`` 上两级）。
- ``--ai-root`` 指向仓库外的需求治理工作区（原 E:\\AI），默认是 ``--root`` 的父目录。
- 所有收编脚本均支持 ``--help`` 与 ``--selftest``；自测不得依赖真实需求数据。
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path
from typing import Callable, Optional, Sequence, Tuple


def default_root() -> Path:
    """返回默认仓库根：``<repo>/tools/demand/_demand_common.py`` 的上两级。"""
    return Path(__file__).resolve().parents[2]


def default_ai_root(root: Path) -> Path:
    """返回默认治理工作区：仓库根的父目录。"""
    return Path(root).resolve().parent


def _parse_value_option(argv: Sequence[str], index: int, name: str) -> Tuple[Optional[str], int]:
    arg = argv[index]
    if "=" in arg:
        return arg.split("=", 1)[1], index + 1
    if index + 1 >= len(argv):
        raise SystemExit("%s 后必须提供路径" % name)
    return argv[index + 1], index + 2


def prepare(
    argv: Sequence[str],
    usage: str,
    selftest: Optional[Callable[[Path, Path], int]] = None,
) -> Tuple[list, Path, Path]:
    """剥离通用参数并返回 ``(剩余参数, root, ai_root)``。

    ``--help`` 在此统一拦截，保证旧脚本即使没有 argparse 也有帮助；
    ``--selftest`` 调用各脚本自带的最小自测。
    """
    root = default_root()
    ai_root = default_ai_root(root)
    rest: list[str] = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("--root",) or arg.startswith("--root="):
            value, i = _parse_value_option(argv, i, "--root")
            root = Path(value).expanduser().resolve()
            ai_root = default_ai_root(root)
            continue
        if arg in ("--ai-root",) or arg.startswith("--ai-root="):
            value, i = _parse_value_option(argv, i, "--ai-root")
            ai_root = Path(value).expanduser().resolve()
            continue
        if arg == "--selftest":
            if selftest is None:
                print("该工具未提供 --selftest")
                raise SystemExit(2)
            try:
                rc = selftest(root, ai_root)
            except Exception:  # noqa: BLE001 - 自测需要把异常打印成非零退出
                traceback.print_exc()
                rc = 1
            raise SystemExit(rc)
        if arg in ("-h", "--help"):
            print(usage.rstrip())
            print()
            print("通用选项：")
            print("  --root PATH       hive-ai 仓库根；默认由脚本位置推断")
            print("  --ai-root PATH    仓库外治理工作区（spec-out/batches/台账）；默认 root 的父目录")
            print("  --selftest        运行最小自测，退出码 0 表示通过")
            print("  -h, --help        显示本帮助")
            raise SystemExit(0)
        rest.append(arg)
        i += 1
    return rest, root, ai_root


def require_file(path: Path, label: str) -> Path:
    if not path.is_file():
        raise FileNotFoundError("%s 不存在：%s" % (label, path))
    return path


def selftest_ok(name: str, detail: str = "") -> int:
    print("SELFTEST PASS %s%s" % (name, ("：" + detail) if detail else ""))
    return 0
