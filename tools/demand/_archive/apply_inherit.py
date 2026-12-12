# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\apply_inherit.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性批量数据迁移，仅供追溯，不再维护

"""给 18 条需求加根字段 `inherit: [platform-contract]`（幂等，已有则跳过）。

为什么用脚本：这是纯规则性批量改动（同一行插到同一位置），逐文件手改容易漏、容易改错缩进。
"""
import io
import sys
from pathlib import Path

DEM = Path(r"E:\AI\hive-ai\ai_new\modules\agent_common\demand_engine\data\demands")
IDS = """click-machine cloud-audit-list cloud-configure cloud-connection-test cloud-probe-roundtrip
cloud-profile-delete cloud-profile-get cloud-profile-list cloud-profile-save cloud-profile-switch
cloud-project-status cloud-provider-list cloud-status code-docs code-docs-group code-docs-read
console-chrome console-shell""".split()
LINE = "inherit: [platform-contract]\n"


def main():
    done, skipped, missing = [], [], []
    for did in IDS:
        p = DEM / (did + ".yaml")
        if not p.is_file():
            missing.append(did)
            continue
        text = io.open(p, encoding="utf-8").read()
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
            missing.append(did + "（找不到 on/callable 锚点）")
            continue
        lines.insert(at, LINE)
        io.open(p, "w", encoding="utf-8", newline="\n").write("".join(lines))
        done.append(did)
    print("inserted=%d skipped=%d problem=%d" % (len(done), len(skipped), len(missing)))
    if done:
        print("  + " + ", ".join(done))
    if skipped:
        print("  = " + ", ".join(skipped))
    if missing:
        print("  ! " + ", ".join(missing))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
