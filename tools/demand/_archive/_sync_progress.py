# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_sync_progress.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""同步进度文档：demands-migration.md 与 DESIGN-PHILOSOPHY.md 的数字与勾选。"""

import io
import re

DONE = [
    "session-list", "session-get", "session-state", "session-wait", "session-send",
    "session-ask", "session-draft", "session-run", "session-spawn", "session-destroy",
    "session-finished", "session-machine", "session-resume", "session-stuck-scan",
    "role-session-members", "role-session-message", "role-session-open",
    "ticket-role-spawn", "ticket-thread", "view-ops",
]

p = r"E:/AI/hive-ai/docs/demands-migration.md"
s = io.open(p, encoding="utf-8").read()
for name in DONE:
    s = re.sub(r"\| (⬜) (.*?`%s`.*?\|)" % re.escape(name), r"| ✅ |\2", s)
s = s.replace("进度：11 / 204", "进度：31 / 204")
io.open(p, "w", encoding="utf-8", newline="\n").write(s)

p2 = r"E:/AI/hive-ai/DESIGN-PHILOSOPHY.md"
d = io.open(p2, encoding="utf-8").read()
d = d.replace(
    "- 需求总数 204，已迁移 11 条；其中 **6 条已答满题库并通过门禁**：`channel-list` / `channel-post` / `channel-since` / `channel-tail` / `web-chat-reply` / `message-wire`。",
    "- 需求总数 204，语义迁移 31 条；其中 **26 条已答满题库并通过门禁**：channel 五条与 `message-wire`，sessions 面 14 条（list/get/state/wait/send/ask/draft/run/spawn/destroy/finished/machine/resume/stuck-scan），角色会话三条（members/message/open），外加 `ticket-role-spawn` / `ticket-thread` / `view-ops`。",
)
d = d.replace(
    "- 题库 80 题（10 条 base；common 29 / backend 37 / frontend 14），全需求需答 6,993 问，已答 215 问，其余 6,778 问待答。",
    "- 题库 80 题（10 条 base；common 29 / backend 37 / frontend 14），全需求需答 7,053 问，已答 1,078 问，其余 5,975 问待答（191 条需求仍红）。",
)
io.open(p2, "w", encoding="utf-8", newline="\n").write(d)
print("ok")
