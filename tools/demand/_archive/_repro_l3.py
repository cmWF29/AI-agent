# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_repro_l3.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""复现 L3 单场景：起服务 -> 跑 verify_e2e --scenario project -> 打印项目落盘。"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"E:/AI/hive-ai")
for p in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "lib"),
          str(ROOT / "scripts" / "lib" / "layers")):
    sys.path.insert(0, p)

import _bootstrap  # noqa: E402

boot = _bootstrap.boot(overrides={"timer": {"tick_interval_s": 3600, "min_interval_s": 0}})
try:
    env = dict(os.environ)
    env["HIVE_TOKEN"] = "t"
    env["PATH"] = r"D:\Git\cmd;" + env.get("PATH", "")
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "verify_e2e.py"),
                           "--scenario", "project", "http://127.0.0.1:%d" % boot.port],
                          cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=180)
    print("rc", proc.returncode)
    print((proc.stdout or "")[-1500:])
    print((proc.stderr or "")[-1500:])
    print("root", boot.root)
    for f in sorted(Path(boot.root).rglob("projects/*.yaml")):
        print("proj:", f.name, "|", f.read_text(encoding="utf-8")[:160].replace("\n", " "))
finally:
    boot.cleanup()
