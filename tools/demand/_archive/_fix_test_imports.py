# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_fix_test_imports.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障/数据修补，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""补回被清理误删的模块级 import（测试里用到的私有别名）。"""

import io
import os
import re

PRIV = r"E:/AI/hive-ai/ai_new/modules/agent_test/private"

FIX = {
    "test_archive.py": "from ai_new.modules.agent_common.archive.private import _policy  # noqa: E402",
    "test_asr.py": "from ai_new.modules.agent.asr.private import _engine  # noqa: E402",
    "test_cloud.py": "from ai_new.modules.agent.cloud.private import _providers  # noqa: E402",
    "test_cloud_sync.py": "from ai_new.modules.agent.cloud.private import _providers  # noqa: E402",
    "test_cloud_webdav.py": "from ai_new.modules.agent.cloud.private import _webdav  # noqa: E402",
    "test_common_small_pkgs.py": "from ai_new.modules.agent_common.api.private import _gen  # noqa: E402",
    "test_demand_engine_edges.py": "from ai_new.modules.agent_common.demand_engine.private import _engine  # noqa: E402",
    "test_sandbox_host_routes.py": "from ai_new.modules.agent_common.host.private import _probe  # noqa: E402",
    "test_store_misc_edges.py": "from ai_new.modules.agent_common.store.private import _archive_read  # noqa: E402",
    "test_web_panel.py": "from ai_new.modules.agent.web.private import _panel  # noqa: E402",
}

for name, line in FIX.items():
    path = os.path.join(PRIV, name)
    src = io.open(path, encoding="utf-8").read()
    if line.split(" import ")[1].split()[0] + "  #" in src or line in src:
        print("skip", name)
        continue
    lines = src.split("\n")
    last = 0
    for i, l in enumerate(lines):
        s = l.strip()
        if s.startswith(("class ", "def ", "@", '"""', "'''")):
            if i > 0:
                break
        if re.match(r"^(from|import) ", l):
            last = i
    lines.insert(last + 1, line)
    io.open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
    print("fixed", name, "after line", last + 1)
