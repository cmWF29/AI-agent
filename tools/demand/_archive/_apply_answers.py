# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_apply_answers.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""把已写好的答案块追加到需求 yaml（answers: 顶层）。已存在 answers: 则整体替换。"""
import io
import json
import re
import sys

import yaml

ROOT = "E:/AI/hive-ai/ai_new/modules/agent_common/demand_engine/data/demands"


def apply(name: str, answers: dict) -> None:
    path = "%s/%s.yaml" % (ROOT, name)
    src = io.open(path, encoding="utf-8").read()
    norm = {}
    for qid, val in answers.items():
        if isinstance(val, (list, tuple)):
            norm[qid] = {"value": val[0], "verified_by": val[1]}
        else:
            norm[qid] = val
    body = yaml.safe_dump({"answers": norm}, allow_unicode=True, sort_keys=False, width=120)
    if re.search(r"(?m)^answers:\s*$", src):
        src = re.sub(r"(?ms)^answers:\s*$.*\Z", body, src)
    else:
        src = src.rstrip("\n") + "\n" + body
    io.open(path, "w", encoding="utf-8", newline="\n").write(src)
    print("写入 %s：%d 条答案" % (name, len(answers)))


if __name__ == "__main__":
    data = json.load(io.open(sys.argv[1], encoding="utf-8"))
    for dem, ans in data.items():
        apply(dem, ans)
