# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_add_rel_q.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性题库增量写入，仅供追溯，不再维护

# -*- coding: utf-8 -*-
import io

p = r'E:\AI\hive-ai\docs\demand-question-bank.yaml'
s = io.open(p, encoding='utf-8').read()

add = (
    '#   7. 三种合法答案，没有第四种：适用已答 / 不适用（给理由+判据）/ 未定（进 gaps）。\n'
    '#      跳过不算答案；"无关"必须写成"不读该数据 / 不写该落点 / 无该副作用 / 该码不可能出现"。\n'
    '#   8. 只对共享原子的两问互问（同对象/同步骤/同落点/同失败码），不做 N^2 全配对。\n'
)

marker = '#\n# applies_to 谓词'
assert marker in s
s = s.replace(marker, add + marker, 1)

entry = '''
- id: Q.rel.share
  base: false
  ask: "本条与哪条需求共享同一份数据、同一个落点、同一把锁或同一个失败码？共享之处的口径（字段名/单位/时序/错误码）是否一致？"
  why: "共享原子处的口径不一致，是跨需求唯一无法靠单条测试发现的缺陷；问一次就能定"
  applies_to: [has_write]
  answer_at: "gaps"
  answer_shape: "<对端需求 id> × <共享原子> × <口径是否一致 / 谁改谁>"
  bad: "无跨模块依赖"
  raised_while: "views-list（同名不同物：views_index 与 demand_engine.list）"
  status: active
'''

if 'Q.rel.share' not in s:
    s = s.rstrip('\n') + '\n' + entry

io.open(p, 'w', encoding='utf-8').write(s)
print('ok', len(s))
