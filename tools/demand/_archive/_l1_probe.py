# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_l1_probe.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""跑每个失败的 L1 模块，抓出 NameError 的缺失名字与该文件现有 import 区。"""

import os
import re
import subprocess
import sys

ROOT = r"E:/AI/hive-ai"
PRIV = os.path.join(ROOT, "ai_new/modules/agent_test/private")

MODULES = ["test_architecture", "test_archive", "test_asr", "test_cloud", "test_cloud_sync",
           "test_cloud_webdav", "test_common_small_pkgs", "test_demand_engine_edges",
           "test_sandbox_host_routes", "test_store_misc_edges", "test_web_panel"]

env = dict(os.environ)
env["AI_NEW_DATA"] = os.path.join(ROOT, "_tmp_l1probe")

for m in MODULES:
    r = subprocess.run([sys.executable, "-m", "unittest", m, "-v"], cwd=PRIV,
                       capture_output=True, text=True, env=env, timeout=600)
    out = (r.stdout or "") + (r.stderr or "")
    names = sorted(set(re.findall(r"NameError: name '(\w+)' is not defined", out)))
    others = sorted(set(l.strip() for l in out.splitlines()
                        if re.search(r"(Error|Exception|assert)", l) and "NameError" not in l))[:4]
    print("==", m, "missing:", names)
    for o in others:
        print("   ", o[:120])
