#!/usr/bin/env python3
"""门禁自检闸：凡是支持 `--self-test` 的门禁，必须真的跑一遍自检。

为什么需要：`--self-test` 是"往临时目录注入违规样本、断言门禁会红"的证明，
但没人调用就等于没有。这里自动发现（源码里出现 `--self-test` 的 gate_*.py），
逐个跑，任何一个自检不过即红——门禁不能只靠 README 里一句“支持自检”。

用法：
  python3 scripts/gate_self_tests.py            # 全部跑
  python3 scripts/gate_self_tests.py --list     # 只列出会被跑的门禁
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


def discover() -> list[Path]:
    found = []
    for path in sorted(SCRIPTS.glob("gate_*.py")):
        text = path.read_text(encoding="utf-8", errors="replace")
        if "--self-test" in text and path.name != "gate_self_tests.py":
            found.append(path)
    return found


def main(argv: list[str]) -> int:
    targets = discover()
    if "--list" in argv:
        print("\n".join(t.name for t in targets))
        return 0
    if not targets:
        print("没有可自检的门禁：拒绝静默通过（否则这条闸永远绿）")
        return 1
    bad = []
    for path in targets:
        proc = subprocess.run([sys.executable, str(path), "--self-test"],
                              cwd=str(ROOT), capture_output=True, text=True, timeout=300)
        out = ((proc.stdout or "") + (proc.stderr or "")).strip().splitlines()
        ok = proc.returncode == 0
        print("%s %s%s" % ("PASS" if ok else "RED ", path.name,
                           ("  " + out[-1]) if out else ""))
        if not ok:
            bad.append(path.name)
    print("自检 %d 个门禁：%d 通过 / %d 失败" % (len(targets), len(targets) - len(bad), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
