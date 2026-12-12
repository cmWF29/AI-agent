# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\apply_inherit_all.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性批量数据迁移，仅供追溯，不再维护

"""给全部在役需求加根字段 `inherit: [platform-contract]`（幂等，已有则跳过）。

只动 enabled 不为 false 且不是 platform-contract 自身的 yaml；写前把原件备份到
E:\\AI\\spec-out\\_yaml-before-inherit\\。纯规则性改动，走脚本。
"""
import io
import os
import shutil
import sys

import yaml

DEM = r"E:\AI\hive-ai\ai_new\modules\agent_common\demand_engine\data\demands"
BAK = r"E:\AI\spec-out\_yaml-before-inherit"
LINE = "inherit: [platform-contract]\n"


def main():
    os.makedirs(BAK, exist_ok=True)
    done, skipped, disabled = [], [], []
    for name in sorted(os.listdir(DEM)):
        if not name.endswith(".yaml"):
            continue
        did = name[:-5]
        path = os.path.join(DEM, name)
        text = io.open(path, encoding="utf-8").read()
        try:
            rec = yaml.safe_load(text) or {}
        except Exception as e:
            print("解析失败 %s：%s" % (did, e))
            return 1
        if rec.get("enabled") is False or did == "platform-contract":
            disabled.append(did)
            continue
        lines = text.splitlines(keepends=True)
        if any(ln.startswith("inherit:") for ln in lines):
            skipped.append(did)
            continue
        at = None
        for i, ln in enumerate(lines):
            if ln.startswith("on:") or ln.startswith("'on':"):
                at = i + 1
        if at is None:
            for i, ln in enumerate(lines):
                if ln.startswith("callable:"):
                    at = i + 1
        if at is None:
            print("找不到锚点：%s" % did)
            return 1
        shutil.copy2(path, os.path.join(BAK, name))
        lines.insert(at, LINE)
        io.open(path, "w", encoding="utf-8", newline="\n").write("".join(lines))
        done.append(did)
    print("inserted=%d 已有=%d 跳过(退役/契约)=%d" % (len(done), len(skipped), len(disabled)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
