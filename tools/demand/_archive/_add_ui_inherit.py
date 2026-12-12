# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_add_ui_inherit.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性题库增量写入，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""给含 view 的视图需求补 inherit: [platform-contract, platform-ui-contract]。

规则：只动 demands 下带 `view:` 块、且当前 inherit 恰为 [platform-contract] 的 yaml；
幂等（已含 platform-ui-contract 的跳过），逐文件打印前后行。
"""
import io
import os
import re
import sys

DEM = r"E:/AI/hive-ai/ai_new/modules/agent_common/demand_engine/data/demands"
DRY = "--dry" in sys.argv
OLD = "inherit: [platform-contract]"
NEW = "inherit: [platform-contract, platform-ui-contract]"

done, skip = [], []
for name in sorted(os.listdir(DEM)):
    if not name.endswith(".yaml"):
        continue
    p = os.path.join(DEM, name)
    txt = io.open(p, encoding="utf-8").read()
    if not re.search(r"(?m)^\s+view:", txt):
        continue
    if "platform-ui-contract" in txt:
        skip.append(name)
        continue
    if OLD not in txt:
        skip.append(name + "(inherit 形态不同)")
        continue
    if not DRY:
        io.open(p, "w", encoding="utf-8", newline="\n").write(txt.replace(OLD, NEW, 1))
    done.append(name)

print("补 inherit：%d 个" % len(done))
for n in done:
    print("  " + n)
print("跳过：%d 个 %s" % (len(skip), ", ".join(skip) if skip else ""))
