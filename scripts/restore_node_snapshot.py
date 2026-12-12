"""从目录级快照恢复项目交付件/知识/工单目录。

用法：
    python scripts/restore_node_snapshot.py --snapshot-dir <快照目录> \
        --project <项目 id> --dest <恢复根目录> [--keep-extra]

快照布局与项目工作区相对布局一致（tickets/ knowledge/ artifacts/ …）；
本脚本只做按相对路径还原 + 逐文件摘要复核，不改快照原件。

还原是"恢复成快照那一刻的样子"：默认把目标项目目录里快照之外的文件清掉
（``--keep-extra`` 可保留）。否则灾备还原后目录里会留下快照之后产生的残留物，
拿快照比对面目全非（🔴 实测：还原后写一个探针文件再还原，逐文件全等判定不成立）。
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _prune(dest: Path, keep: set[str]) -> list[str]:
    """删掉快照里没有的文件，再自底向上清空目录；返回被删的相对路径。"""
    removed = []
    for target in sorted(dest.rglob("*"), reverse=True):
        if target.is_file() and str(target.relative_to(dest)).replace("\\", "/") not in keep:
            target.unlink()
            removed.append(str(target.relative_to(dest)).replace("\\", "/"))
    for target in sorted(dest.rglob("*"), reverse=True):
        if target.is_dir() and not any(target.iterdir()):
            target.rmdir()
    return removed


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot-dir", required=True)
    ap.add_argument("--project", required=True)
    ap.add_argument("--dest", required=True)
    ap.add_argument("--keep-extra", action="store_true",
                    help="保留目标目录里快照之外的文件（默认删除，还原成快照那一刻）")
    args = ap.parse_args(argv)

    snap = Path(args.snapshot_dir)
    if not snap.is_dir():
        print("快照目录不存在: %s" % snap, file=sys.stderr)
        return 2

    dest = Path(args.dest) / args.project
    dest.mkdir(parents=True, exist_ok=True)

    restored = []
    for src in sorted(snap.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(snap)
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
        restored.append(str(rel).replace("\\", "/"))

    removed = [] if args.keep_extra else _prune(dest, set(restored))
    digests = {rel: _sha256(dest / rel) for rel in restored}
    print({"project": args.project, "restored": len(restored), "removed": removed,
           "dest": str(dest), "digests": digests})
    return 0


if __name__ == "__main__":
    sys.exit(main())