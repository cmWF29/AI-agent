# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_state_anchor_check.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
import io
import sys

import yaml

sys.path.insert(0, r'E:\AI\hive-ai\scripts')
import gate_demand_qa as g

rec = yaml.safe_load(io.open(r'E:\AI\hive-ai\ai_new\modules\agent_common\demand_engine\data\demands\views-list.yaml', encoding='utf-8'))
ok = 'state:ai_new/modules/agent_common/demand_engine/data/console.yaml::click_machine'
print('valid  ->', g.resolve_anchor(ok, rec))
print('badfile->', g.resolve_anchor('state:no/such.yaml::x', rec))
print('badsym ->', g.resolve_anchor('state:ai_new/modules/agent_common/demand_engine/data/console.yaml::nope_xyz', rec))
assert g.resolve_anchor(ok, rec) is None
assert g.resolve_anchor('state:no/such.yaml::x', rec) is not None
assert g.resolve_anchor('state:ai_new/modules/agent_common/demand_engine/data/console.yaml::nope_xyz', rec) is not None
print('STATE ANCHOR OK')
