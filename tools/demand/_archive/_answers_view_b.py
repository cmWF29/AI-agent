# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_view_b.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""view 批次 B：knowledge-doc / knowledge / logs / node-chat / nodes / position / positions / project-detail。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402
from _views_lib import view_answers  # noqa: E402

A = view_answers(
    key="knowledge-doc", heading="{route.name}",
    blocks="文档信息 kv、正文文档区",
    data="doc / doc.text",
    empty="无空态：文档不存在时整页报「未找到」",
    click="只读展示，整页不可点",
    target="无下钻",
    guard="无",
    entry="从「知识库」树点进来",
    bound="不适用：单篇全文",
)

B = view_answers(
    key="knowledge", heading="知识库",
    blocks="统计格 + 公共/项目/工单三级知识树",
    data="idx.tree / idx.counts",
    empty="流程运行后会把规范与结论沉淀到这里。",
    click="树可展开，叶子点开进知识文档页",
    target="展开分组或跳 view-knowledge-doc",
    guard="空分组不可展开",
)

C = view_answers(
    key="logs", heading="日志",
    blocks="统计格 + 事件/工具输出/群聊/会话留档树",
    data="idx.tree / idx.counts",
    empty="流程运行后，系统事件与往来记录会留档到这里。",
    click="树可展开，叶子可读",
    target="展开分组或读留档正文",
    guard="空分组不可展开",
    bound="树按需展开，不一次拉全量；计数在统计格告知",
)

D = view_answers(
    key="node-chat", heading="节点配置者",
    blocks="配置者聊天区 + 输入框 + 成员条",
    data="chat（会话视图）/ members（成员两项）",
    empty="说说要登记哪台机器、走什么传输",
    click="输入框可发消息；「节点台账」可点；成员条不可点",
    target="发消息进会话，或跳节点台账页",
    guard="输入为空时发送键不可用",
    pending="发送中禁用发送键并显示进行中",
    entry="从「节点」页右上角进入",
    unit="无计数单位；消息时间 ISO8601",
    bound="聊天流默认回最近若干条，更早的走归档读取",
)

E = view_answers(
    key="nodes", heading="节点",
    blocks="统计格、节点表、项目归属表、备份状态表、迁移记录表",
    data="data.nodes.nodes / data.assignments.assignments / data.backups.backups / data.migrations.migrations",
    empty="还没有节点备份 / 还没有迁移记录",
    click="节点行可点开节点卡；「节点配置者」按钮可点",
    target="打开节点详情或进节点配置者对话",
    guard="无登记节点时行不可点",
    sort="节点按登记顺序；归属表按项目名",
    bound="表格全量返回，无截断",
    entry="左侧菜单「节点」进入",
    unit="容量为字节数，健康为状态枚举，租约为 weak/strong",
)

F = view_answers(
    key="position", heading="{position.cn}",
    blocks="统计格、岗位信息 kv、流程阶段表、必须产出表、必做项表、红线表、提示词正文",
    data="position（岗位详情：stages/must_outputs/must_dos/forbidden/prompt）",
    empty="本岗位没有流程阶段 / 本岗位没有强制交付件 / 本岗位没有必做清单 / 本岗位没有红线",
    click="只读展示，整页不可点",
    target="无下钻",
    guard="无",
    entry="从「岗位」卡片点进来",
    bound="不适用：四张短表全量",
)

G = view_answers(
    key="positions", heading="岗位",
    blocks="岗位卡片列表",
    data="list.items",
    empty="暂无岗位",
    click="卡片可点开岗位详情",
    target="跳 view-position",
    guard="无岗位时无卡片可点",
    bound="全量返回，不截断",
)

H = view_answers(
    key="project-detail", heading="{project.name}",
    blocks="秘书队列卡、工单卡、岗位卡、技能卡、工具卡、项目根 kv、工作区表；右上角项目路径/重命名/归档/删除/新建工单",
    data="data.tickets.items / positions.items / skills.items / ptools.items / workspace.layers / data.workspace.root_label",
    empty="这个项目还没有工单，点右上角「＋ 新建工单」 / 这个项目还没有岗位 / 这个项目还没有技能 / 这个项目还没有工具",
    click="工单卡与岗位卡可点；五个动作按钮可点",
    target="进工单群聊、进岗位详情，或提交对应 demand（归档/删除/新建工单）",
    guard="归档/删除需二次确认；项目已归档时新建工单不可用",
    pending="动作提交中按钮禁用并显示进行中",
    sort="工单按 updated 倒序",
    bound="工单卡全量返回，不截断",
    entry="从「项目」列表点进来",
    unit="计数为个；时间为 ISO8601",
)

for name, ans in [
    ("view-knowledge-doc", A), ("view-knowledge", B), ("view-logs", C),
    ("view-node-chat", D), ("view-nodes", E), ("view-position", F),
    ("view-positions", G), ("view-project-detail", H),
]:
    print(name, apply(name, ans))
