# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_fix_terms.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障/数据修补，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""批量改写答案源里的术语：整档覆盖→整份写入；断言文案里的「角色」→「岗位」；去后端字段词。"""

import glob
import io

PAIRS = [
    ("整档覆盖，无字段级增量", "整份写入，不做局部补丁"),
    ("整档覆盖", "整份写入"),
    ("驱动角色执行", "驱动岗位执行"),
    ("状态机默认值来自角色契约", "状态机默认值来自岗位契约"),
    ("PM/角色会话合并消息流", "PM 与岗位会话合并消息流"),
    ("会写盘（经 session-send）并触发角色执行", "会写盘（经 session-send）并触发岗位执行"),
    ("区块可见 = 各 data 别名取数成功且字段路径取得到；取不到即该区块空态",
     "区块可见 = 各数据源取数成功且有值；取不到即该区块空态"),
    ("统计值为整数个/篇；耗时字段是毫秒", "统计值为个数与篇数；耗时为毫秒"),
]

for path in sorted(glob.glob(r"E:/AI/_answers_*.py")):
    src = io.open(path, encoding="utf-8").read()
    new = src
    for a, b in PAIRS:
        new = new.replace(a, b)
    if new != src:
        io.open(path, "w", encoding="utf-8", newline="\n").write(new)
        print("patched", path)
