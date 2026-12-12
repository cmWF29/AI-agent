# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_add_ui_interact.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性题库增量写入，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""补前端交互族 6 题（可点/去向/门禁/等待/重复/状态机指针）。"""
import io

import yaml

P = r'E:\AI\hive-ai\docs\demand-question-bank.yaml'

Q = [
    ("Q.ui.click", "这个区块或这一行能不能点？", "clickable", ["能", "不能"],
     "二选一；能则说明可点区域是整个行还是某个图标", "能点吧"),
    ("Q.ui.target", "点击之后发生什么？", "click_target", ["跳视图（写明 key）", "调路由（写明名字）", "展开/收起", "只改本地状态"],
     "四选一，必须给出具体 key 或路由名", "打开详情"),
    ("Q.ui.guard", "什么条件下不可点？", "click_guard", ["无（永远可点）", "按状态置灰", "按权限隐藏"],
     "给判据：状态取值集合或权限项；置灰与隐藏要分清", "看情况"),
    ("Q.ui.pending", "点击后到结果返回之前显示什么？", "click_pending", ["按钮转圈并禁用", "整块骨架屏", "无反馈"],
     "三选一；并说明这段期间是否允许再次点击", "loading"),
    ("Q.ui.repeat", "重复点击如何处理？", "click_repeat", ["忽略后续", "排队执行", "并发执行"],
     "三选一；排队则给队列上限", "防抖"),
    ("Q.ui.state", "这块的点击状态机定义在哪里？（给指针，不要复述）", "state_ref",
     ["state:<仓库相对路径>::<符号>"],
     "state:<文件>::<符号>，符号必须真实存在；不得在此复述状态集", "有状态机"),
]

lines = ['\n# ══ 前端交互族：可点性与状态机（6 条单变量问）══\n']
for qid, ask, key, domain, shape, bad in Q:
    lines.append('- id: %s\n' % qid)
    lines.append('  base: false\n')
    lines.append('  layer: [frontend]\n')
    lines.append('  ask: "%s"\n' % ask)
    lines.append('  why: "可点性就是前端的状态机入口；不写清，前端只能靠猜，测试也只能靠截图对比"\n')
    lines.append('  applies_to: [has_view]\n')
    lines.append('  answer_at: "answers.%s"\n' % qid)
    lines.append('  answer_key: "%s"\n' % key)
    lines.append('  domain: [%s]\n' % ', '.join('"%s"' % d for d in domain))
    lines.append('  answer_shape: "%s"\n' % shape)
    lines.append('  bad: "%s"\n' % bad)
    lines.append('  raised_while: "console.yaml 已有 click_machine 规格，但需求侧从来没有指针到它"\n')
    lines.append('  status: active\n\n')

s = io.open(P, encoding='utf-8').read()
if 'Q.ui.click' not in s:
    s = s.rstrip('\n') + '\n' + ''.join(lines)
    io.open(P, 'w', encoding='utf-8').write(s)

d = yaml.safe_load(io.open(P, encoding='utf-8').read())
qs = d['questions']
print('total=%d  layers=%s' % (len(qs), {k: sum(1 for q in qs if k in (q.get('layer') or [])) for k in ('common', 'backend', 'frontend')}))
