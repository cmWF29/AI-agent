# -*- coding: utf-8 -*-
"""Shared paths and self-test support for tools/demand scripts.

Conventions
- ``--root`` defaults to the hive-ai root two directories above ``tools/demand``.
- ``--ai-root`` locates the external governance workspace (formerly E:\\AI), by default the parent of ``--root``.
- All scripts support ``--help`` and ``--selftest`` without requiring real demand data for tests.
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path
from typing import Callable, Optional, Sequence, Tuple


def default_root() -> Path:
    """Return the repository root two levels above tools/demand."""
    return Path(__file__).resolve().parents[2]


def default_ai_root(root: Path) -> Path:
    """Return the parent of the repository root as the governance workspace."""
    return Path(root).resolve().parent


def _parse_value_option(argv: Sequence[str], index: int, name: str) -> Tuple[Optional[str], int]:
    arg = argv[index]
    if "=" in arg:
        return arg.split("=", 1)[1], index + 1
    if index + 1 >= len(argv):
        raise SystemExit("%s requires a path" % name)
    return argv[index + 1], index + 2


def prepare(
    argv: Sequence[str],
    usage: str,
    selftest: Optional[Callable[[Path, Path], int]] = None,
) -> Tuple[list, Path, Path]:
    """Strip common options and return (remaining arguments, root, ai_root).

    Handle --help centrally for older scripts without argparse.
    Run the script-specific smoke test for --selftest.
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
                print("This tool provides no --selftest")
                raise SystemExit(2)
            try:
                rc = selftest(root, ai_root)
            except Exception:  # noqa: BLE001 - report self-test errors and exit with a nonzero status
                traceback.print_exc()
                rc = 1
            raise SystemExit(rc)
        if arg in ("-h", "--help"):
            print(usage.rstrip())
            print()
            print("Common options")
            print("  --root PATH       hive-ai root inferred from the script location by default")
            print("  --ai-root PATH    external workspace (spec-out/batches/ledger), defaulting to the parent of root")
            print("  --selftest        run a smoke test and exit with 0 on success")
            print("  -h, --help        show this help")
            raise SystemExit(0)
        rest.append(arg)
        i += 1
    return rest, root, ai_root


def require_file(path: Path, label: str) -> Path:
    if not path.is_file():
        raise FileNotFoundError("%s does not exist at %s" % (label, path))
    return path


def selftest_ok(name: str, detail: str = "") -> int:
    print("SELFTEST PASS %s%s" % (name, ("：" + detail) if detail else ""))
    return 0
