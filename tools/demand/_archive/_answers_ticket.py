# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_ticket.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""第四批：ticket-role-spawn / ticket-thread / view-ops。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402

E = "expect:1"

SPAWN = {
    "Q.term.judge": ("派活成功 = 同工单同岗复用同一条会话线并追加任务，回执给出结论形状", E),
    "Q.term.same": ("与 session-spawn 是同一造档函数，工单侧只多做绑定与回执", E),
    "Q.term.unit": ("无计数单位；回执不带消息正文", E),
    "Q.act.post": ("回执十键：ticket/project/role/session/reused/delivered/status/role_state/stage/blocked_reason", E),
    "Q.act.hidden": ("写工单 roles 绑定（store.update）、派发 session-run、复用时会停当前轮再追任务", E),
    "Q.act.order": ("record_path → 读工单 → clock.now → role_name → session-spawn → store.update → dispatch → task_receipt", E),
    "Q.bound.input": ("ticket 与 role 必填；task 可选，无 task 时只建线不追加", E),
    "Q.bound.list": ("单岗位单次派活", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("回执小形状，刻意不背整档会话与工单历史", E),
    "Q.data.empty": ("复用且无 task → reused=true、delivered=false", E),
    "Q.data.encoding": ("UTF-8；字符串原样", E),
    "Q.default.silent": ("kind 缺省 role；project 缺省取工单项目", E),
    "Q.default.conflict": ("项目归属只信工单，入参 project 会被 bind_sync 归一", E),
    "Q.fail.codes": ("bad_request 400（缺工单/岗位）、role_disabled 403、not_found 404（工单不存在）", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("派单编排与手工 API", E),
    "Q.auth.who": ("内部派发与对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner，造档归 sessions", E),
    "Q.life.retire": ("编排层直连 session-spawn 时删除", E),
    "Q.compat.rename": ("改回执键即断派活方，不兼容", E),
    "Q.consist.name": ("id ticket-role-spawn ↔ tickets.record_path + store.update + sessions.spawn", E),
}

THREAD = {
    "Q.term.judge": ("线程 = 工单档案 + PM 与岗位会话合并消息流 + 成员与岗位实例清单", E),
    "Q.term.same": ("与 sessions.by_ticket 是同一批会话，thread 负责合并去重与补时间戳", E),
    "Q.term.unit": ("limit 按消息条数，缺省 200；omitted 是被裁掉的条数", E),
    "Q.act.post": ("{ticket, messages, members, roles, omitted} 的线程视图", E),
    "Q.act.hidden": ("纯读；不写盘、不动时间戳", E),
    "Q.act.order": ("读工单 → 读项目 → id 归一 → 读会话 → sessions.view → sessions.by_ticket → tickets.thread", E),
    "Q.bound.input": ("id 必填；缺省归一成空 id，落到 not_found", E),
    "Q.bound.list": ("默认只回最近 200 条：保留首 3 条 + 最近若干，余量用 omitted 告知", E),
    "Q.bound.sort": ("按 at 合并升序；历史无 at 的用会话 created + 序位补齐，保证同会话内单调", E),
    "Q.data.shape": ("messages 每条带 session/actor/at/content，members 带 session/role/display/status/kind/task", E),
    "Q.data.empty": ("工单档案缺失 → not_found 404，不给空线程", E),
    "Q.data.encoding": ("UTF-8；时间 ISO8601", E),
    "Q.default.silent": ("limit 缺省 200；工单已结且无会话状态时线程状态补 gone", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("not_found 404（工单不存在）", E),
    "Q.fail.silent": ("会话被回收不算失败：从工单 transcript 回填", E),
    "Q.trig.entry": ("工单群聊页", E),
    "Q.auth.who": ("对外 API；HTTP 需 token，缺 token 401", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("前端改为自己合并多会话时删除", E),
    "Q.compat.rename": ("改键断群聊页，不兼容", E),
    "Q.consist.name": ("id ticket-thread ↔ tickets.thread/threadp", E),
}

OPS = {
    "Q.term.judge": ("区块可见 = 各数据源取数成功且有值；取不到即该区块空态", E),
    "Q.term.same": ("as 是区块取数别名，与需求 id 不同物：一个视图可复用同一需求多次", E),
    "Q.term.unit": ("统计值为个数与篇数；耗时为毫秒", E),
    "Q.act.post": ("渲染统计 14 格、运行环境 kv、今日请求 stack、运行记录表四块", E),
    "Q.act.hidden": ("无副作用：视图只声明区块，取数由各 data 需求承担", E),
    "Q.act.order": ("四个 data 需求取数必须先于区块渲染；区块之间互不依赖可并行", E),
    "Q.bound.input": ("视图无入参；表单 ops.export 的包名可选", E),
    "Q.bound.list": ("运行记录只列最近 30 条并在 count_note 告知总数；今日请求全量", E),
    "Q.bound.sort": ("今日请求按 p95 降序；运行记录按事件时间倒序", E),
    "Q.data.shape": ("依赖 data.overview.*、data.logs.events、data.slow.items 三条路径；改名即断视图", E),
    "Q.data.empty": ("每块自带 empty.text（如“暂无运行记录；系统动作会自动追加到这里”）", E),
    "Q.data.encoding": ("UTF-8；时间由 when 格式化", E),
    "Q.default.silent": ("limit 30、空态文案、badge 后缀 ms 都写在需求 view 区块里", E),
    "Q.default.conflict": ("无 config 默认参与渲染", E),
    "Q.fail.codes": ("区块级失败：单个 data 失败只让该区块空态，不整页报错", E),
    "Q.fail.surface": ("区块空态或错误态；不弹整页错误", E),
    "Q.fail.silent": ("允许单区块静默空态，其余区块照常；用户从 count_note 与空态文案发现缺失", E),
    "Q.trig.entry": ("左侧菜单「运维」进入", E),
    "Q.auth.who": ("Web 视图，随站点登录态；无独立 token", E),
    "Q.life.owner": ("views 面 owner + 各 data 需求 owner 分工", E),
    "Q.life.retire": ("菜单合并或区块迁移到别的视图时删除", E),
    "Q.compat.rename": ("改 key=ops 即断菜单与路由，不兼容", E),
    "Q.consist.name": ("id view-ops ↔ view.key=ops ↔ 菜单 order 2", E),
    "Q.ui.text_source": ("文案写在需求 view 区块：label/heading/subheading/empty.text，不散在前端", E),
    "Q.ui.title": ("是：heading「运维」+ crumb [运维]", E),
    "Q.ui.max_len": ("统计 label 为短词；note 一句；超宽由前端省略号截断", E),
    "Q.ui.truncate": ("表格详情列超宽省略不换行；stack 标题单行省略", E),
    "Q.ui.empty": ("各区块 empty.text 自带文案，见需求 view.sections", E),
    "Q.ui.error": ("该区块显示错误/空态，其他区块照常渲染", E),
    "Q.ui.numfmt": ("计数为整数；时间用 when 格式化；毫秒带 ms 后缀", E),
    "Q.ui.i18n": ("否：中文单语", E),
    "Q.ui.click": ("统计卡不可点；今日请求条目与代表链路可点；运行记录表行不可点", E),
    "Q.ui.target": ("点开进 trace 视图：on_click {view: trace, params: {trace: row.trace}}", E),
    "Q.ui.guard": ("没有 trace 的条目不可点", E),
    "Q.ui.pending": ("提交类动作按钮禁用并显示进行中，不重复发请求", E),
    "Q.ui.repeat": ("提交中重复点击被忽略", E),
    "Q.ui.state": ("state:ai_new/modules/agent_common/demand_engine/data/demands/view-ops.yaml::actions", E),
}

for name, ans in [("ticket-role-spawn", SPAWN), ("ticket-thread", THREAD), ("view-ops", OPS)]:
    print(name, apply(name, ans))
