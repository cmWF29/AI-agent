# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_do_tree.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""打印需求 do 树（缩进版），只给结构不跑契约。"""
import io
import sys

import yaml

for name in sys.argv[1:]:
    p = r"E:/AI/hive-ai/ai_new/modules/agent_common/demand_engine/data/demands/" + name + ".yaml"
    d = yaml.safe_load(io.open(p, encoding="utf-8"))
    print("==", name, "| tags:", d.get("tags"), "| module:", d.get("module"))

    def walk(node, ind):
        if isinstance(node, dict):
            if "call" in node or "send" in node:
                s = node.get("call") or node.get("send")
                extra = ""
                if isinstance(s, dict):
                    extra = " " + str({k: v for k, v in s.items() if k != "route"})
                print(" " * ind + "+ " + str(s if isinstance(s, str) else s.get("route")) + extra)
            for k, v in node.items():
                if k in ("call", "send"):
                    continue
                print(" " * ind + k + ":")
                walk(v, ind + 2)
        elif isinstance(node, list):
            for i in node:
                walk(i, ind)
        else:
            print(" " * ind + repr(node)[:80])

    walk(d.get("do"), 0)
