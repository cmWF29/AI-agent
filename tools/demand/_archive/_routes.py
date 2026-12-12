# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_routes.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""打印需求的路由序列、effects 与 tags（门禁同口径）。"""
import io
import sys

sys.path.insert(0, r"E:/AI/hive-ai/scripts")
import yaml
import gate_demand_qa as g

for name in sys.argv[1:]:
    p = r"E:/AI/hive-ai/ai_new/modules/agent_common/demand_engine/data/demands/" + name + ".yaml"
    d = yaml.safe_load(io.open(p, encoding="utf-8")) or {}
    print("==", name, "| tags:", d.get("tags"))
    print("routes:", ", ".join(g.routes(d.get("do"))))
    print("effects:", yaml.safe_dump(d.get("effects"), allow_unicode=True).strip().replace("\n", " ")[:300])
    print("expect:", str(d.get("expect"))[:400])
