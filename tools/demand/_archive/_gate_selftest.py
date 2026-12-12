# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_gate_selftest.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：gate_selftest.py

# -*- coding: utf-8 -*-
"""门禁自测：判定函数是否正确，以及「全答」时能否真的变绿。"""
import io
import os
import sys

import yaml

sys.path.insert(0, r'E:\AI\hive-ai\scripts')
import gate_demand_qa as g

# 1) answered() 的语义
cases = [
    (None, False), ('', False), ('  ', False), ([], False), ({}, False),
    ('utf-8', True), (['a'], True), ({'na': '不写落点', 'by': '本条无写操作'}, True),
    ({'na': '不写落点'}, False), ({'by': '本条无写操作'}, False),
]
for val, want in cases:
    got = g.answered(val)
    assert got == want, (val, got, want)

# 2) 全答 -> 变绿
bank = yaml.safe_load(io.open(g.BANK, encoding='utf-8').read())['questions']
rec = yaml.safe_load(io.open(os.path.join(g.DEM, 'archive-gc.yaml'), encoding='utf-8'))
rs = g.routes(rec.get('do'))
text = yaml.safe_dump(rec, allow_unicode=True)
need = [q for q in bank if q.get('base') or g.applies(q, rec, rs, text)]
rec['answers'] = {q['id']: {'na': '样例：本条不涉及', 'by': '自测构造'} for q in need}
missing = [q['id'] for q in need
           if g.followup_active(q, rec['answers']) and not g.answered(rec['answers'].get(q['id']))]
print('need=%d answered=%d missing=%d' % (len(need), len(need) - len(missing), len(missing)))
assert not missing, missing

# 3) followup_if 生效：granularity 填“整文件覆盖”时，Q.put.sep 不再要求
rec2 = {'answers': {'Q.put.granularity': '整文件覆盖'}}
sep = [q for q in bank if q['id'] == 'Q.put.sep'][0]
print('sep_active_when_not_append =', g.followup_active(sep, rec2['answers']))
assert g.followup_active(sep, rec2['answers']) is False
print('SELFTEST PASS')
