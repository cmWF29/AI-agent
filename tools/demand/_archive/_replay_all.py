# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_replay_all.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""按依赖顺序重放全部答案源（幂等：每个脚本整体覆盖自己那几条需求）。"""

import subprocess
import sys

ORDER = [
    "_answers_channel.py", "_answers_chat2.py", "_answers_session.py", "_answers_session2.py",
    "_answers_session3.py", "_answers_ticket.py", "_answers_ticket_read.py", "_answers_ticket_write.py",
    "_answers_view_a.py", "_answers_view_b.py", "_answers_view_c.py", "_answers_know.py",
    "_answers_timer.py", "_answers_proj_sec.py", "_answers_thin.py", "_answers_read_big.py",
    "_answers_w1.py", "_answers_w2.py", "_answers_w3.py", "_answers_nodes.py",
    "_answers_last.py",
]

for name in ORDER:
    r = subprocess.run([sys.executable, r"E:/AI/" + name], capture_output=True, text=True, cwd=r"E:/AI/hive-ai")
    tail = (r.stdout or r.stderr or "").strip().splitlines()[-1:] or [""]
    print("%-28s rc=%s %s" % (name, r.returncode, tail[0][:60]))
