# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_probe_members.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障探针，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""服务侧核对：spawn 后工单 roles 与 thread 的 role_threads 是否成形。"""

import json
import sys
from pathlib import Path

ROOT = Path(r"E:/AI/hive-ai")
for p in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts" / "lib"),
          str(ROOT / "scripts" / "lib" / "layers")):
    sys.path.insert(0, p)

import _bootstrap  # noqa: E402
from perf_http import Client  # noqa: E402

boot = _bootstrap.boot(overrides={"timer": {"tick_interval_s": 3600, "min_interval_s": 0}})
try:
    c = Client("http://127.0.0.1:%d" % boot.port, "t")

    def call(name, payload=None):
        s, d = c.rpc(name, payload or {})
        r = (d.get("result") or {})
        return (r.get("result") or r)

    pid = call("projects-create", {"name": "成员探针"})["id"]
    tid = call("ticket-create", {"project": pid, "title": "成员探针单", "goal": "g"})["id"]
    call("ticket-message", {"id": tid, "text": "先给计划"})
    sp = call("ticket-role-spawn", {"id": tid, "role": "developer", "task": "产出 dev.md"})
    print("spawn:", sp)
    got = call("ticket-get", {"id": tid})
    tk = got.get("ticket") or got
    print("roles:", json.dumps(tk.get("roles"), ensure_ascii=False)[:400])
    th = call("ticket-thread", {"id": tid})
    inner = th
    print("out keys:", sorted(inner))
    print("roles_out:", json.dumps(inner.get("roles"), ensure_ascii=False)[:300])
    print("members n:", len(inner.get("members") or []))
    c.close()
finally:
    boot.cleanup()
