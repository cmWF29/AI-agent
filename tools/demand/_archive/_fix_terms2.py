# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_fix_terms2.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障/数据修补，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""批量改写答案源措辞：去掉 C8/C9 命中的后端字段词与术语。"""

import glob
import io

PAIRS = [
    ("merge_lists 只在字段级合并，其余按后写覆盖", "不做整份互斥，并列写入以最后一次为准"),
    ("无字段长度总上限，只有文本校验的单项上限", "总长度不设上限，只做单项文本校验"),
    ("整份写入；children/history 走字段级合并", "整份写入，子单与往来记录逐条追加"),
    ("（children/history 按字段合并）", "（子单与往来记录逐条追加）"),
    ("无整档互斥：", "不做整份互斥："),
    ("共享令牌", "公共令牌"),
    ("tools-install 装依赖", "安装缺失依赖"),
    ("manifest 是编译产物清单", "manifest 是编译结果"),
    ("无编译产物 → {items: [", "无编译产物 → 空清单"),
    ("字段", "项"),
]

for path in sorted(glob.glob(r"E:/AI/_answers_*.py")) + [r"E:/AI/_wt.py", r"E:/AI/_rb.py", r"E:/AI/_views_lib.py"]:
    src = io.open(path, encoding="utf-8").read()
    new = src
    for a, b in PAIRS:
        new = new.replace(a, b)
    if new != src:
        io.open(path, "w", encoding="utf-8", newline="\n").write(new)
        print("patched", path)
