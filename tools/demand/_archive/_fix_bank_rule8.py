# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_fix_bank_rule8.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障/数据修补，仅供追溯，不再维护

# -*- coding: utf-8 -*-
import io

p = r'E:\AI\hive-ai\docs\demand-question-bank.yaml'
s = io.open(p, encoding='utf-8').read()

old = '#   8. 只对共享原子的两问互问（同对象/同步骤/同落点/同失败码），不做 N^2 全配对。\n'
new = ('#   8. N 方全配对，不做相关性剪枝：任何两问都可能相关，剪枝就是赌"我已知哪些无关"，赌错即隐藏耦合。\n'
       '#      N^2 的代价用 token 支付；新增一题导致全量复扫、门禁全红，是特性不是故障。\n'
       '#   9. 但题面必须原子、不带业务：用"判断词阈值从哪来、开闭区间"这种原子题，\n'
       '#      业务词只出现在 answer 里。带业务的题会发散，原子题才收敛。\n')
assert old in s
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('ok')
