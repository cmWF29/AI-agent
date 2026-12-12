# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_session_log.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""session-send 补日志族 7 题（会话记录即日志）。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402

E = "expect:1"

apply("session-send", {
    "Q.log.body": ("无独立日志行：会话记录本身即日志，单份 YAML 里 messages 逐条累积", E),
    "Q.log.maxlen": ("无上限：text 整段入 messages，不截断；只有 answers 截到 8 条", E),
    "Q.log.rotate": ("无轮转：容量靠 sessions.archive 归档，本需求不触发", E),
    "Q.log.sensitive": ("不脱敏：messages 存用户原文", E),
    "Q.log.level": ("无级别：消息即正文，不区分 debug/info", E),
    "Q.log.fields": ("必含 role/content/at/kind；qid/stage/answers 可选", E),
    "Q.log.place": ("agent/logs/s/<id>.yaml；目录由 write_text_atomic 创建", E),
})
