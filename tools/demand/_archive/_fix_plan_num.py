# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_fix_plan_num.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障/数据修补，仅供追溯，不再维护

# -*- coding: utf-8 -*-
import io

p = r'E:\AI\hive-ai\docs\demands-plan.md'
s = io.open(p, encoding='utf-8').read()
s = s.replace('| 待答总数 | 5,882 |', '| 待答总数 | 5,959 |')
s = s.replace('| 每条最少 / 中位 / 均值 / 最多 | 22 / 23 / 28.8 / 47 |',
              '| 每条最少 / 中位 / 均值 / 最多 | 22 / 23 / 29.2 / 48 |')
s = s.replace('这一轮迁移的真实分母是 5,882 个答案', '这一轮迁移的真实分母是 5,959 个答案')
io.open(p, 'w', encoding='utf-8').write(s)
print('ok')
