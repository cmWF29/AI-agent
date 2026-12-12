# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_layer_saving.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
import io
import os
import sys

import yaml

sys.path.insert(0, r'E:\AI\hive-ai\scripts')
import gate_demand_qa as g

bank = yaml.safe_load(io.open(g.BANK, encoding='utf-8').read())['questions']
with_layer = without = 0
view_only = 0
for n in sorted(x for x in os.listdir(g.DEM) if x.endswith('.yaml')):
    rec = yaml.safe_load(io.open(os.path.join(g.DEM, n), encoding='utf-8')) or {}
    rs = g.routes(rec.get('do'))
    text = yaml.safe_dump(rec, allow_unicode=True)
    layers = g.demand_layers(rec, rs)
    if rec.get('view') and not rs:
        view_only += 1
    for q in bank:
        if not (q.get('base') or g.applies(q, rec, rs, text)):
            continue
        without += 1
        if g.in_layer(q, layers):
            with_layer += 1
print('view_only_demands=%d' % view_only)
print('without_layer=%d  with_layer=%d  saved=%d (%.1f%%)' %
      (without, with_layer, without - with_layer, 100.0 * (without - with_layer) / max(1, without)))
