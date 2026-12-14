"""Copy each module's data to an external AI_NEW_DATA root to keep E2E writes out of the source tree.

Run python3 scripts/e2e_stage_data.py /tmp/hive-e2e-data and
then launch agent_start.py with AI_NEW_DATA=/tmp/hive-e2e-data.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = ROOT / "ai_new" / "modules"


def stage(dest: Path) -> int:
    dest.mkdir(parents=True, exist_ok=True)
    count = 0
    for group in sorted(p for p in MODULES.iterdir() if p.is_dir()):
        for module in sorted(p for p in group.iterdir()
                             if p.is_dir() and not p.name.startswith("__")):
            src = module / "data"
            if not src.is_dir():
                continue
            shutil.copytree(src, dest / group.name / module.name, dirs_exist_ok=True)
            count += 1
    return count


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("用法: python3 scripts/e2e_stage_data.py <dest-data-root>")
        return 2
    dest = Path(args[0]).resolve()
    if dest == (ROOT / "ai_new" / "modules").resolve():
        print("拒绝把源码树当外部数据根")
        return 2
    print("staged %d modules -> %s" % (stage(dest), dest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
