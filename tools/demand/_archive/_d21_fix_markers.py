# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_d21_fix_markers.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""D21 落点：把「待定/待拍板/待确认」改写成 decided 三件套；真实产品语义（待人工补齐）不改。"""
import io

# 1) docs/demands-plan.md
p = r'E:/AI/hive-ai/docs/demands-plan.md'
t = io.open(p, encoding='utf-8').read()
t = t.replace('| P2 | 敲定 base 问题集（与人对齐边界） | ⬜ 进行中 | 本文件下方"待定" |',
              '| P2 | 敲定 base 问题集 | ✅ 已拍板（见下方「P2 决策」） | 本文件「P2 决策」段 |')
old = '''## 待定（P2）

- base 问题的边界原则：是"不问一定出事"，还是"答不出也要写明为什么不可能"？
- `Q.data.empty`、`Q.term.unit`、`Q.fail.silent`、`Q.act.order` 是否升为 base。
- 是否需要"反驳式"问题（"这条需求能不能删掉，删了谁会坏"）作为独立一组。'''
new = '''## P2 决策（decided / basis / revisit_if）

- decided: base 题的边界取「不问一定出事」——base:true 只留给「答不出就没法实现或没法验收」的题（词义判据、终态断言、隐藏副作用）。
  basis: 需求显性化（不可代入求值的词不算语义）+ 题库头部规则 6「base:true = 每条需求都必须答」。
  revisit_if: 出现「base 题在超过 1/3 需求上恒为 na」，说明它是条件题不是 base，降为 applies_to 命中式；回退成本=一次全量复扫。

- decided: `Q.data.empty`、`Q.term.unit`、`Q.fail.silent`、`Q.act.order` 均不升 base，保持 applies_to 命中式。
  basis: 这四题只对「有返回结构 / 有数值 / 有失败面 / 有多步」的需求成立；升 base 会让纯视图与纯读需求产生大量 na，违背「na 必须逐字 by」。
  revisit_if: 某题在 ≥90% 在役需求上被命中（applies 近似恒真）时再升 base；回退成本=改一行 base 字段 + 一次全量复扫。

- decided: 「反驳式」问题（这条需求能不能删、删了谁坏）不另起新组，由已入库的 Q.life.retire 承载。
  basis: 题库 §8「N 方全配对，不做相关性剪枝」；退役判定是需求生命周期的独立维度，已有题承载。
  revisit_if: 若出现「需求该退役但 Q.life.retire 答不出」的实例 ≥3 条，再拆细分题。'''
assert old in t, 'demands-plan anchor'
io.open(p, 'w', encoding='utf-8', newline='\n').write(t.replace(old, new))
print('demands-plan ok')

# 2) pm.md 提示词
p = r'E:/AI/hive-ai/ai_new/modules/agent/sessions/data/prompts/pm.md'
t = io.open(p, encoding='utf-8').read()
old = ('- 仅不可逆、破坏性、涉密钥/权限或预算冲突才停等用户拍板；其余缺口按最保守合理假设继续，'
       '并在 docs/pm/plan.md 写“假设与待确认”。\n'
       '- 已问过一次且用户未答复，禁止下一轮重复同一组问题；待确认项落进计划，按默认假设推进到计划/派发。')
new = ('- 任何不确定项先自己按设计哲学给默认决策，写成 `decided: <结论> | basis: <依据> | revisit_if: <什么条件下重审>`，'
       '落 docs/pm/plan.md；只有不可逆、破坏性、涉密钥/权限或预算冲突才停等用户。\n'
       '- 已问过一次且用户未答复，禁止下一轮重复同一组问题：把该决策按上面的格式写进计划并推进到派发，禁止留未决状态。')
assert old in t, 'pm.md anchor'
io.open(p, 'w', encoding='utf-8', newline='\n').write(t.replace(old, new))
print('pm.md ok')

# 3) docs/demand-questions.md
p = r'E:/AI/hive-ai/docs/demand-questions.md'
t = io.open(p, encoding='utf-8').read()
old = '不能挂在"待定"上过夜。'
new = '不能以未决状态过夜：开放式边界必须落 decided 三件套（结论 / 依据 / 重审条件）。'
assert old in t, 'demand-questions anchor'
io.open(p, 'w', encoding='utf-8', newline='\n').write(t.replace(old, new))
print('demand-questions ok')

# 4) decompose/_pure.py 文档字符串
p = r'E:/AI/hive-ai/ai_new/modules/agent/decompose/private/_pure.py'
t = io.open(p, encoding='utf-8').read()
old = '不再经过草稿待确认'
new = '不再进草稿人工确认链路'
assert old in t, 'decompose anchor'
io.open(p, 'w', encoding='utf-8', newline='\n').write(t.replace(old, new))
print('decompose ok')
