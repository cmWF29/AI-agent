# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_cov_selftest.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""覆盖率门禁自测：scope_totals 只统计 __init__.py，且 100% 口径判定正确。"""
import sys

sys.path.insert(0, r'E:\AI\hive-ai\scripts')
import gate_coverage as gc

ROOT = str(gc.ROOT) + '\\'
files = {
    ROOT + 'ai_new\\modules\\agent_common\\archive\\__init__.py':
        {'summary': {'num_statements': 100, 'covered_lines': 100, 'num_branches': 20, 'covered_branches': 20,
                     'missing_lines': 0, 'missing_branches': 0}},
    ROOT + 'ai_new\\modules\\agent_common\\archive\\private\\_pure.py':
        {'summary': {'num_statements': 500, 'covered_lines': 10, 'num_branches': 100, 'covered_branches': 0,
                     'missing_lines': 490, 'missing_branches': 100}},
}
row = gc.scope_totals(files, ['ai_new/modules/*/*/__init__.py'])
print(row)
assert row['files'] == 1 and row['lines'] == 100 and row['branches'] == 20, row
print('API 面行 %.0f%% 分支 %.0f%%' % (gc._pct(row['covered'], row['lines']),
                                      gc._pct(row['branches_covered'], row['branches'])))

files['ai_new/modules/agent_common/archive/__init__.py'] = {
    'summary': {'num_statements': 100, 'covered_lines': 99, 'num_branches': 20, 'covered_branches': 20,
                'missing_lines': 1, 'missing_branches': 0}}
row2 = gc.scope_totals(files, ['ai_new/modules/*/*/__init__.py'])
print('缺一行时:', gc._pct(row2['covered'], row2['lines']))
assert gc._pct(row2['covered'], row2['lines']) < 100
print('gaps:', gc.scope_gaps(files, ['ai_new/modules/*/*/__init__.py']))
print('SELFTEST PASS')
