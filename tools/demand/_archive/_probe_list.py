# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_probe_list.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障探针，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""看 projects-list 返回的项目项结构（新建后）。"""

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
        return (d.get("result") or {}).get("result") or {"_err": s.code}

    print("create:", call("projects-create", {"name": "结构探针"})["name"])
    out = call("projects-list", {})
    print("list keys:", sorted(out))
    for it in (out.get("items") or []):
        print("item:", {k: (v if not isinstance(v, (dict, list)) else "...") for k, v in it.items()})
    c.close()
finally:
    boot.cleanup()
