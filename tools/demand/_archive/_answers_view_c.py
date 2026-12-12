# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_view_c.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""view 批次 C：projects-list / secretary-info / secretary / skill-chat / skill-decompose /
skills / spec / ticket-thread / tickets / timer / tools / trace / traces / user。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402
from _views_lib import view_answers  # noqa: E402

A = view_answers(
    key="projects", heading="项目",
    blocks="统计格、进行中项目卡、已归档卡、孤儿表、项目索引表；右上角「＋ 新建项目」",
    data="tree.items / tree.archived / tree.orphans / tree.counts.active_projects",
    empty="先建一个项目，工单都挂在项目里。",
    click="项目卡与索引行可点；「＋ 新建项目」可点",
    target="进项目详情或弹出新建项目表单",
    guard="无项目时只有新建可点",
    bound="全量返回；count_note 给活跃项目数",
    entry="左侧菜单「项目」进入",
    unit="计数为个项目",
)

B = view_answers(
    key="secretary-info", heading="群信息",
    blocks="队列概览统计、消息明细 stack、批次追溯表、定时任务表；右上角「聊天」",
    data="queue.rows / queue.batches / timers.items",
    empty="队列是空的：把想法发给项目秘书即可 / 还没有处理过的批次 / 本项目还没有定时器；回聊天页跟秘书说即可创建",
    click="「聊天」按钮可点；消息与批次不展开",
    target="返回群聊页；定时任务操作去定时器页",
    guard="无",
    sort="消息明细按 at 倒序；批次按合并顺序",
    bound="全量返回，count_note 告知条数",
    entry="从群聊页右上角「群信息」进入",
    unit="计数为条；时间为 ISO8601",
)

C = view_answers(
    key="secretary", heading="群聊秘书",
    blocks="秘聊消息流 + 输入框",
    data="queue（会话视图）/ timers",
    empty="还没有消息；跟秘书说第一句话",
    click="输入框可发消息；成员条不可点",
    target="发消息进队列，由秘书合并成批次并建单",
    guard="输入为空时发送键不可用",
    pending="发送中禁用发送键并显示进行中",
    entry="从项目页「群聊秘书」进入",
    bound="聊天流默认回最近若干条，更早的走归档读取",
)

D = view_answers(
    key="skill-chat", heading="技能拆解者",
    blocks="拆解者聊天区 + 输入框；右上角「拆解台账」",
    data="chat（会话视图）/ members（成员两项）",
    empty="把 Skill 包地址、版本和用途发给拆解者",
    click="输入框可发消息；「拆解台账」可点",
    target="发消息进会话，或跳拆解台账页",
    guard="输入为空时发送键不可用",
    pending="发送中禁用发送键并显示进行中",
    entry="从「技能拆解」页右上角进入",
    bound="聊天流默认回最近若干条，更早的走归档读取",
)

E = view_answers(
    key="skill-decompose", heading="技能拆解",
    blocks="拆解概览统计、空态引导、拆解任务表、登记交付件 stack、环境与依赖检查 kv、审计树；右上角「技能拆解者」",
    data="index.counts / index.tasks / index.summary / index.audit_tree",
    empty="点右上角「技能拆解者」，贴一份 Skill.md 包，扫描、探测并登记。 / 暂无登记交付件",
    click="「技能拆解者」可点；任务行可展开",
    target="进拆解者对话或展开任务明细",
    guard="无任务时只有对话可点",
    bound="全量返回，count_note 告知任务数",
    entry="左侧菜单「技能拆解」进入",
    unit="计数为个；阶段为状态枚举",
)

F = view_answers(
    key="skills", heading="技能",
    blocks="技能卡片列表；右上角「＋ 新建拆解」",
    data="list.items",
    empty="点右上角「新建拆解」，贴一份 Skill.md 包开始拆解入库。",
    click="卡片可点开技能；「＋ 新建拆解」可点",
    target="打开技能详情或弹出拆解表单（decompose.new）",
    guard="无技能时只有新建可点",
    pending="拆解提交中按钮禁用并显示进行中",
    entry="左侧菜单「技能」进入",
)

G = view_answers(
    key="spec", heading="契约样例",
    blocks="无区块：仅声明契约样例，供编译期比对",
    data="无数据源",
    empty="无空态：本视图不渲染数据",
    click="只读展示，整页不可点",
    target="无下钻",
    guard="无",
    entry="无入口：随文档与编译检查使用",
    bound="不适用",
    sort="不适用",
)

H = view_answers(
    key="ticket", heading="工单群聊",
    blocks="工单群聊消息流 + 输入框（数据源含工单线程、草稿、项目树）",
    data="thread.thread / data.thread.ticket / draft",
    empty="还没有消息，PM 正在准备…",
    click="输入框可发消息；消息不可点",
    target="发消息进工单线程并触发 PM 推进",
    guard="输入为空时发送键不可用",
    pending="发送中禁用并显示进行中",
    entry="从项目页工单卡进入",
    bound="线程默认回最近 200 条，omitted 告知被裁条数",
)

I = view_answers(
    key="tickets", heading="全部工单",
    blocks="统计格 + 工单卡片清单",
    data="tickets.items",
    empty="在项目里新建工单后，这里会按最近活动列出来",
    click="工单卡可点进群聊",
    target="跳 view-ticket-thread",
    guard="无工单时无卡可点",
    sort="按 updated 倒序",
    bound="全量返回，不截断",
    entry="从项目页「全部工单」进入",
)

J = view_answers(
    key="timers", heading="定时器",
    blocks="调度概览统计、空态引导、按项目分组 stack、定时任务表；表单 timer.edit",
    data="index.groups / index.rows / index.counts",
    empty="让项目秘书按周期安排提醒或建单，创建后会出现在这里。 / 还没有按项目分组的定时任务 / 还没有定时器；让项目秘书按周期安排提醒或建单",
    click="任务行可点开改表达式表单",
    target="弹出 timer.edit 表单，提交后更新表达式与时区",
    guard="已暂停的任务仍可改表达式",
    pending="提交中表单按钮禁用并显示进行中",
    sort="按项目分组，组内按下次触发时间",
    bound="全量返回，count_note 告知条数",
    entry="左侧菜单「定时器」进入",
    unit="时间为 ISO8601；表达式为 cron 串",
)

K = view_answers(
    key="tools", heading="工具",
    blocks="统计格 + 工具清单 stack（说明、依赖与参数）；右上角「安装缺失依赖」",
    data="list.items / deps",
    empty="暂无工具",
    click="清单条目可展开；「安装缺失依赖」可点",
    target="展开用法说明，或安装缺失依赖",
    guard="依赖已齐时安装按钮置灰",
    pending="安装中按钮禁用并显示进行中",
    bound="全量返回，count_note 告知工具数",
    entry="左侧菜单「工具」进入",
    unit="计数为个",
)

L = view_answers(
    key="trace", heading="链路 {route.trace}",
    blocks="统计格、耗时瀑布、节点明细表",
    data="data.t.spans",
    empty="没有采到这个 trace（可能跨天或未采样） / 暂无节点",
    click="只读展示，节点不可点",
    target="无下钻",
    guard="无",
    entry="从「链路」列表或运维 stack 点进来",
    unit="耗时为毫秒；横轴为总时长",
    bound="不适用：单条链路全量",
)

M = view_answers(
    key="traces", heading="链路",
    blocks="统计格、空态引导、请求清单（前 20）、按阶段聚合 stack",
    data="data.list.items / data.list.total / data.slow.items",
    empty="有请求后才有瀑布。 / 今天还没有链路采样（config.trace.sample 调高可全采） / 暂无采样",
    click="请求行可点开瀑布；stack 条目可展开",
    target="跳 view-trace 查看单条瀑布",
    guard="没有 trace id 的行不可点",
    sort="慢请求排前面；聚合按 p95 降序",
    bound="请求清单只列前 20，count_note 告知总数",
    entry="左侧菜单「链路」进入（挂在运维下）",
    unit="耗时为毫秒；计数为条",
)

N = view_answers(
    key="user", heading="我的",
    blocks="账号信息 kv；改密走表单 auth.change",
    data="me（auth-status）",
    empty="无空态：登录态必有账号信息",
    click="「修改密码」按钮可点",
    target="弹出 auth.change 表单",
    guard="未登录不可见本页",
    pending="提交中按钮禁用并显示进行中",
    entry="右上角「我的」进入",
    unit="无计数单位",
    bound="不适用",
)

for name, ans in [
    ("view-projects-list", A), ("view-secretary-info", B), ("view-secretary", C),
    ("view-skill-chat", D), ("view-skill-decompose", E), ("view-skills", F),
    ("view-spec", G), ("view-ticket-thread", H), ("view-tickets", I),
    ("view-timer", J), ("view-tools", K), ("view-trace", L),
    ("view-traces", M), ("view-user", N),
]:
    print(name, apply(name, ans))
