# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_drop_case.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""session-contract 里那条纯函数 case 已随清理删除，予以摘除并记账。"""
import io
import os

import yaml

ROOT = r'E:\AI\hive-ai'
CK = os.path.join(ROOT, 'ai_new/modules/agent_test/data/checks.yaml')
TARGET = 'test_flow_repush_with_unknown_stage_goes_idle'

data = yaml.safe_load(io.open(CK, encoding='utf-8').read()) or {}
for c in data.get('checks') or []:
    cases = c.get('cases') or []
    left = [x for x in cases if str(x.get('test') or '') != TARGET]
    if len(left) != len(cases):
        print('check %s: cases %d -> %d' % (c.get('id'), len(cases), len(left)))
        c['cases'] = left
io.open(CK, 'w', encoding='utf-8').write(
    yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=200))

doc = os.path.join(ROOT, 'docs/test-private-removal.md')
s = io.open(doc, encoding='utf-8').read()
s = s.rstrip('\n') + '''

## 附带摘除的一条 case

`session-contract` 里的 `test_run_pure.py::test_flow_repush_with_unknown_stage_goes_idle`
也是纯函数级用例（直接构造流程字典断言 `next`），随本次清理一并删除；
该需求的会话契约仍由 `covers_all`（逐条跑 204 条需求）兜底，待以 API 口补回。
'''
io.open(doc, 'w', encoding='utf-8').write(s)
print('doc updated')
