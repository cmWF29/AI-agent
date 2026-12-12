# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_fix_test_imports3.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障/数据修补，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""给 test_asr / test_cloud 补回被误删的私有别名 import。"""

import io
import os
import re

PRIV = r"E:/AI/hive-ai/ai_new/modules/agent_test/private"

FIX = {
    "test_asr.py": "from ai_new.modules.agent.asr import _route_transcribe  # noqa: E402",
    "test_cloud.py": "from ai_new.modules.agent.cloud.private import _pure, _seal  # noqa: E402",
}

for name, line in FIX.items():
    path = os.path.join(PRIV, name)
    lines = [l for l in io.open(path, encoding="utf-8").read().split("\n") if l not in (line,)]
    pos = len(lines)
    for i, l in enumerate(lines):
        if re.match(r"^class ", l):
            pos = i
            break
    lines.insert(pos, line)
    io.open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
    print("placed", name, "at", pos + 1)
