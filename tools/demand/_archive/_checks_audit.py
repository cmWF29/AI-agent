# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_checks_audit.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""checks.yaml 覆盖率体检：需求被"具体用例节点"覆盖 vs 只靠 covers_all。"""
import io
import collections

import yaml

ROOT = r'E:\AI\hive-ai'
checks = (yaml.safe_load(io.open(ROOT + r'\ai_new\modules\agent_test\data\checks.yaml', encoding='utf-8')) or {}).get('checks') or []
demands = {}
for p in __import__('glob').glob(ROOT + r'\ai_new\modules\agent_common\demand_engine\data\demands\*.yaml'):
    rec = yaml.safe_load(io.open(p, encoding='utf-8')) or {}
    if rec.get('id'):
        demands[rec['id']] = rec

print('checks=%d  demands=%d' % (len(checks), len(demands)))
n_cases = sum(len(c.get('cases') or []) for c in checks)
with_demands = sum(1 for c in checks if c.get('demands'))
print('cases=%d  checks that name demands=%d' % (n_cases, with_demands))

named = collections.Counter()
for c in checks:
    for d in c.get('demands') or []:
        named[d] += 1
    for case in c.get('cases') or []:
        for d in case.get('demands') or []:
            named[d] += 1

only_all = [d for d in demands if named.get(d, 0) == 0]
print('只靠 covers_all（没有点名用例）的需求: %d / %d (%.0f%%)'
      % (len(only_all), len(demands), 100.0 * len(only_all) / len(demands)))
print('点名次数分布:', collections.Counter(named.values()).most_common())
print('每 check 的 cases 数 top:', collections.Counter(
    {c.get('id'): len(c.get('cases') or []) for c in checks}).most_common(6))
