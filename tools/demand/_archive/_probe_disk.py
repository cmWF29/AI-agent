# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_probe_disk.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障探针，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""起一份真服务，建项目+工单，dump 落盘树，用于核对着陆路径。"""

import sys
from pathlib import Path

ROOT = Path(r"E:/AI/hive-ai")
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts" / "lib")); sys.path.insert(0, str(ROOT / "scripts" / "lib" / "layers"))
sys.path.insert(0, str(ROOT / "scripts"))

import _bootstrap  # noqa: E402

boot = _bootstrap.boot(overrides={"timer": {"tick_interval_s": 3600, "min_interval_s": 0}})
try:
    from perf_http import Client
    c = Client("http://127.0.0.1:%d" % boot.port, "t")


    def call(name, payload=None):
        sample, data = c.rpc(name, payload or {})
        if not sample.ok:
            raise SystemExit("%s 失败 %s" % (name, sample.code))
        return (data.get("result") or {}).get("result") or {}

    proj = call("projects-create", {"name": "落盘巡检探针"})
    print("project", proj)
    tk = call("ticket-create", {"project": proj["id"], "title": "落盘巡检工单",
                               "goal": "验证落盘"})
    print("ticket", tk)
    call("ticket-message", {"id": tk["id"], "text": "探针消息"})
    files = sorted(str(p.relative_to(boot.root)) for p in boot.root.rglob("*")
                   if p.is_file())
    print("files", len(files))
    for f in files[:60]:
        print("  ", f)
    c.close()
finally:
    boot.stop()
