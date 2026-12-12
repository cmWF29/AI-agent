# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_dbg_gate.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

import importlib.util, tempfile, pathlib
spec = importlib.util.spec_from_file_location("g", r"E:\AI\hive-ai\scripts\gate_demand_spec.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
tmp = pathlib.Path(tempfile.mkdtemp())
d = tmp / "ai_new/modules/agent_common/demand_engine/data/demands"
d.mkdir(parents=True)
(tmp / "ai_new/modules/agent_common/config/data").mkdir(parents=True)
(tmp / "ai_new/modules/agent_common/config/data/config.default.yaml").write_text("a: {b: 1}\n", encoding="utf-8")
(d / "good.yaml").write_text("""id: good
title: 好需求
description: 好需求，口径 x ≥ 1 字节。
callable: true
'on': []
do:
- call: a.b
  required: true
expect: {given: {input: {x: 1}}, calls: [a.b], payload: {}, promise: 'x 落盘且 status=done'}
spec:
  tier: L2
  what: {trigger: [{kind: api, ref: a.b}], object: o, change: c, criteria: [{id: k, rule: x>=1, source: 'config:a.b'}]}
  how: [{step: s1, call: a.b, purpose: p, owner: capability, on_fail: stop}]
  normal: {given: {input: {x: 1}}, then: ['m:data/x.yaml#status == done']}
  exception: [{when: 输入非法, detect: 'capability a.b code=bad', owner: demand, behavior: stop, observable: {trace: t}, retry: none, final: 无副作用}]
  storage: {writes: [{module: m, path: data/x.yaml, atomic: json_write}], truth: m}
  idem: {key: [x], replay: 拒绝}
""", encoding="utf-8")
for r in m.scan(tmp):
    print(r["id"], r["gaps"])
