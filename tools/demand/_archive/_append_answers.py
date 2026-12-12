# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_append_answers.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""在已有 answers 上追加/覆盖若干题（不整体替换）。"""

import io
import os

import yaml

DEM = r"E:/AI/hive-ai/ai_new/modules/agent_common/demand_engine/data/demands"


def append(name, extra):
    path = os.path.join(DEM, name + ".yaml")
    rec = yaml.safe_load(io.open(path, encoding="utf-8")) or {}
    ans = dict(rec.get("answers") or {})
    for k, v in (extra or {}).items():
        if isinstance(v, tuple):
            v = {"value": v[0], "verified_by": v[1]}
        ans[k] = v
    rec["answers"] = ans
    io.open(path, "w", encoding="utf-8", newline="\n").write(
        yaml.safe_dump(rec, allow_unicode=True, sort_keys=False, width=1000))
    return len(ans)
