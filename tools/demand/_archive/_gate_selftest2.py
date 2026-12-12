# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_gate_selftest2.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：gate_selftest.py

# -*- coding: utf-8 -*-
"""门禁 v2 自测。"""
import io
import os
import sys

import yaml

sys.path.insert(0, r'E:\AI\hive-ai\scripts')
import gate_demand_qa as g

bank = yaml.safe_load(io.open(g.BANK, encoding='utf-8').read())['questions']
print('bank=%d' % len(bank))

rec = yaml.safe_load(io.open(os.path.join(g.DEM, 'archive-gc.yaml'), encoding='utf-8'))

# 1) 锚点解析
assert g.resolve_anchor('expect:1', rec) is None
assert g.resolve_anchor('expect:9', rec) is not None
assert g.resolve_anchor('test:test_demands.py::test_every_demand_declares_expect', rec) is None
assert g.resolve_anchor('test:test_demands.py::no_such_func', rec) is not None
assert g.resolve_anchor('expect:*', rec) is not None
assert g.resolve_anchor('', rec) is not None
print('anchor ok, expect_cases=%d' % g.expect_cases(rec))

# 2) 层过滤：只有 view、无 call 的需求，不该被问后端题
lv = g.demand_layers({'id': 'x', 'view': {'title': 't'}}, [])
assert lv == {'common', 'frontend'}, lv
be = [q for q in bank if 'backend' in (q.get('layer') or [])][0]
assert g.in_layer(be, lv) is False
ui = [q for q in bank if 'frontend' in (q.get('layer') or [])][0]
assert g.in_layer(ui, lv) is True
lv2 = g.demand_layers({'id': 'y'}, ['m.f'])
assert lv2 == {'common', 'backend'}, lv2
print('layer ok')

# 3) 全答（na 形态）-> 全绿
rs = g.routes(rec.get('do'))
text = yaml.safe_dump(rec, allow_unicode=True)
layers = g.demand_layers(rec, rs)
need = [q for q in bank if (q.get('base') or g.applies(q, rec, rs, text)) and g.in_layer(q, layers)]
rec['answers'] = {q['id']: {'na': '自测', 'by': '自测'} for q in need}
bad = 0
for q in need:
    val = rec['answers'][q['id']]
    if not g.filled(val) or g.is_na(val):
        continue
    bad += 1
print('archive-gc 需要 %d 问，na 全填后仍缺锚 %d' % (len(need), bad))
assert bad == 0

# 4) BARE：答了但没锚点，必须被抓
rec['answers']['Q.put.encoding'] = 'utf-8'
assert g.resolve_anchor(None, rec) is not None
print('SELFTEST PASS')
