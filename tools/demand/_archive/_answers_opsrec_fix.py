# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_opsrec_fix.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""补 ops-record 的 Q.log.index。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402

apply("ops-record", {
    "Q.log.index": ("一对多：正文一行一事件，清单每次写都登记一条 kind=event；不一致不自动修复", "expect:1"),
})
