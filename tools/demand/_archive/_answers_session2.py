# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_session2.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""sessions 批次答案源（第二批 7 条）：run/spawn/destroy/finished/machine/resume/stuck-scan。

写盘机制统一来自 agent_common/store/private/_panel.py::_route_write
（codec.yaml_encode → write_text_atomic：同目录 mkstemp + os.replace，无 fsync），
因此 put.* 三十五题按同一机制作答，只有落点与是否原子因需求而异。
"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402

E = "expect:1"


def tail(path, over=None):
    """35 道写盘/开销题：默认落在 agent/logs 的会话档上，按需求覆盖。"""
    d = {
        "Q.act.pre": ("前提是会话档已存在；文件缺失按空记录处理", E),
        "Q.bound.time": ("无超时参数；耗时由下游模型调用决定", E),
        "Q.bound.size": ("无消息条数上限；结果摘要按 result_chars 截断", E),
        "Q.fail.partial": ("多文件时不保证同时成功：主档与附属档各写各的", E),
        "Q.fail.compensate": ("无补偿：单档失败不回滚已写的档", E),
        "Q.fail.retry": ("无自动重试，重放由调用方或 resume 承担", E),
        "Q.conc.lock": ("无会话级互斥：并发写同一档由后写者覆盖", E),
        "Q.idem.key": ("无幂等键；重复触发即重复执行", E),
        "Q.crash.reenter": ("崩溃留下的 running 记录由 session-resume 拉起或 session-stuck-scan 复位", E),
        "Q.crash.half": ("主档不会半截（原子替换）；不 fsync，掉电可能丢最后一次", E),
        "Q.trig.freq": ("每次派发一次，无节流", E),
        "Q.scope.owner": ("写入范围限本会话的记录与附属档", E),
        "Q.obs.metric": ("无指标埋点", E),
        "Q.obs.log": ("无结构化日志", E),
        "Q.log.fail": ("写失败直接抛，不另记失败日志", E),
        "Q.perf.cost": ("一次 O(消息数) 序列化", E),
        "Q.perf.scale": ("消息累积后每次整档重写，累计 O(n²)", E),
        "Q.rel.share": ("与 session-send/session-wait 读写同一份记录", E),
        "Q.put.path": (path, E),
        "Q.put.mkdir": ("是：write_text_atomic 内 mkdir(parents=True, exist_ok=True)", E),
        "Q.put.format": ("YAML（codec.yaml_encode）", E),
        "Q.put.encoding": ("UTF-8", E),
        "Q.put.compress": ("不压缩", E),
        "Q.put.newline": ("统一 \\n", E),
        "Q.put.trailing": ("以换行结尾", E),
        "Q.put.order": ("键序由编码器决定，业务不依赖", E),
        "Q.put.pretty": ("块状缩进，非 flow 单行", E),
        "Q.put.granularity": ("整份写入，不做局部补丁", E),
        "Q.put.sep": ("不适用：单文件", E),
        "Q.put.atomic": ("是：同目录 mkstemp 再 os.replace", E),
        "Q.put.fsync": ("否：写完不 fsync", E),
        "Q.put.half": ("主文件不会半截；掉电可能残留 *.tmp", E),
        "Q.put.max": ("无大小上限", E),
        "Q.put.over": ("存在即整份写入", E),
        "Q.put.cleaner": ("无即时清理；旧内容由 archive 归档", E),
    }
    d.update(over or {})
    return d


RUN = {
    "Q.term.judge": ("一轮跑完 = 记录收尾为 idle 且给出视图与副作用清单", E),
    "Q.term.same": ("run 与 session-send 操作同一份会话记录，但 run 是驱动岗位执行", E),
    "Q.term.unit": ("一轮 = 一次模型推进到收尾；轮数落在 steps", E),
    "Q.act.post": ("会话视图 + effects（写记录、写 wire 档、emit 收尾钩子）", E),
    "Q.act.hidden": ("写盘、调模型、超限归档、发 sessions.finished 钩子", E),
    "Q.act.order": ("读记录 → 契约与工具 → 注入任务/阶段 → 模型推进 → sessions.finish 收尾 → 写盘 → 视图 → emit_finished，顺序不可换", E),
    "Q.bound.input": ("id 必填；缺失时 record_path 渲染空 id，读不到记录即空跑", E),
    "Q.bound.list": ("单会话单轮", E),
    "Q.bound.sort": ("单轮，无排序", E),
    "Q.data.shape": ("视图键同 session-list 每项；另带 effects 列表", E),
    "Q.data.empty": ("记录不存在 → 空记录推进，收尾后仍给视图", E),
    "Q.data.encoding": ("UTF-8 YAML；时间 ISO8601", E),
    "Q.default.silent": ("result_chars/wire_keep/wire_files_keep 缺省取 config 缺省值", E),
    "Q.default.conflict": ("同名 config 键只有一处，不存在双默认", E),
    "Q.fail.codes": ("无自有错误码；模型失败由 react 侧记成消息", E),
    "Q.fail.silent": ("归档或 wire 裁剪失败不阻断主档收尾", E),
    "Q.trig.entry": ("派发链（session-send/ask、resume）与手工重跑", E),
    "Q.auth.who": ("内部派发与手工 API；HTTP 需 token，缺 token 401", E),
    "Q.life.owner": ("sessions 模块 owner，收尾语义在 _run_pure", E),
    "Q.life.retire": ("react-run 直接承担时删除", E),
    "Q.compat.rename": ("改名断派发键，不兼容", E),
    "Q.consist.name": ("id session-run ↔ 记录收尾链 finish/archive/wire_bundle/emit_finished", E),
}

SPAWN = {
    "Q.term.judge": ("创建成功 = 落一份新会话档并给出视图；同工单同岗在途则复用", E),
    "Q.term.same": ("spawn 建新档；ensure/talk 复用同一批记录", E),
    "Q.term.unit": ("seq 是 kind 内序号，取已有最大值 + 1", E),
    "Q.act.post": ("会话视图 + rec + effects（写记录、写日志索引）", E),
    "Q.act.hidden": ("写盘、写日志索引、claim 幂等闸、复用时会追发任务", E),
    "Q.act.order": ("claim → 复用判定 → 造记录 build → view → 写档 → 日志索引；claim 必须在造档前", E),
    "Q.bound.input": ("ticket/role/kind 决定身份；role 与 kind 空时按 role 处理", E),
    "Q.bound.list": ("一次一个会话", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("视图 + rec + effects；复用回执另有 reused/reused_session/delivered", E),
    "Q.data.empty": ("无工单（全局岗位）也允许，scope 为空串", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("kind 缺省 role；prompt 缺省读内置提示词文件", E),
    "Q.default.conflict": ("提示词两路来源：入参优先，其次内置文件，只有这一处优先级", E),
    "Q.fail.codes": ("role_disabled 403；idem_abandoned 409", E),
    "Q.fail.silent": ("claim 未拿到但未 abandoned 时继续走复用判定，不静默丢弃", E),
    "Q.trig.entry": ("派单/编排、ensure 全局岗位入口", E),
    "Q.auth.who": ("内部派发与手工 API；HTTP 需 token", E),
    "Q.life.owner": ("sessions 模块 owner", E),
    "Q.life.retire": ("岗位创建统一由编排层造档时删除", E),
    "Q.compat.rename": ("改名断派单链，不兼容", E),
    "Q.consist.name": ("id session-spawn ↔ sessions.spawn/_spawn/_reuse", E),
}

DESTROY = {
    "Q.term.judge": ("销毁 = 记录置 gone 并落盘，不是删文件", E),
    "Q.term.same": ("gone 是终态，与 resume 跳过、复用排除同一判定", E),
    "Q.term.unit": ("无；updated 更新时间戳", E),
    "Q.act.post": ("置 gone 后的会话视图", E),
    "Q.act.hidden": ("写盘：整份写入", E),
    "Q.act.order": ("store.id → record_path → 读档 → clock.now → sessions.gone → 写档 → 视图", E),
    "Q.bound.input": ("id 必填；缺失落到 default 记录", E),
    "Q.bound.list": ("单会话", E),
    "Q.bound.sort": ("单条", E),
    "Q.data.shape": ("会话视图，status=gone", E),
    "Q.data.empty": ("记录不存在时在空记录上置 gone，仍返回视图", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("无默认参数", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("无自有错误码；写失败上抛", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("手工 API 与清理入口", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("sessions 模块 owner", E),
    "Q.life.retire": ("改由归档清理承担时删除", E),
    "Q.compat.rename": ("改名断清理入口，不兼容", E),
    "Q.consist.name": ("id session-destroy ↔ sessions.gone + store.write", E),
}

FINISHED = {
    "Q.term.judge": ("收尾事件 = 会话一轮结束的 sessions.finished 钩子被消费并推进工单", E),
    "Q.term.same": ("与 session-run 的收尾是同一时刻：run 发钩子，本需求消费", E),
    "Q.term.unit": ("seq 唯一标识同一会话的第几次收尾", E),
    "Q.act.post": ("推进后的工单写盘与派发 effects；含 usage/review 标记", E),
    "Q.act.hidden": ("写工单与工作区文本、发后续派发、写用量与评审标记", E),
    "Q.act.order": ("读会话 → 契约与条件裁决 → 评审 → 工单消息 → flow_plan → 标记 → 写盘 → apply", E),
    "Q.bound.input": ("事件数据带 id/kind/role/ticket；ticket 缺失即空工单", E),
    "Q.bound.list": ("单会话单次收尾", E),
    "Q.bound.sort": ("单条", E),
    "Q.data.shape": ("写盘结果 + effects（demands 派发清单）", E),
    "Q.data.empty": ("ticket 为空时不推进工单，只写会话侧", E),
    "Q.data.encoding": ("UTF-8 YAML/文本", E),
    "Q.default.silent": ("模板缺省取 messages.yaml 的行；缺省不阻断", E),
    "Q.default.conflict": ("文案模板唯一来源 agent/sessions/messages.yaml", E),
    "Q.fail.codes": ("无自有错误码；钩子异常由事件层记", E),
    "Q.fail.silent": ("工单写失败不回滚会话侧已写内容", E),
    "Q.trig.entry": ("sessions.finished 事件", E),
    "Q.auth.who": ("内部事件消费，不对外暴露", E),
    "Q.life.owner": ("sessions 模块 owner + tickets 模块协同", E),
    "Q.life.retire": ("工单推进统一由编排层承担时删除", E),
    "Q.compat.rename": ("改事件名即断钩子，不兼容", E),
    "Q.consist.name": ("id session-finished ↔ 事件 sessions.finished ↔ flow_plan/review_mark/usage_mark", E),
}

MACHINE = {
    "Q.term.judge": ("状态机变更 = 在 meta 上增删改后并入快照并落盘", E),
    "Q.term.same": ("machine 与 meta.stage/states 是同一套状态机描述", E),
    "Q.term.unit": ("无单位；state 名为短标识", E),
    "Q.act.post": ("改后会话视图", E),
    "Q.act.hidden": ("写盘", E),
    "Q.act.order": ("读档 → 契约 → sessions.machine_apply → 写档 → 视图", E),
    "Q.bound.input": ("id 必填；machine 变更指令可选，缺省等价空操作", E),
    "Q.bound.list": ("单会话", E),
    "Q.bound.sort": ("单条", E),
    "Q.data.shape": ("会话视图，meta 内是改后的状态机", E),
    "Q.data.empty": ("记录缺失时在空记录上应用，得到最小 meta", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("无默认变更", E),
    "Q.default.conflict": ("状态机默认值来自岗位契约，不另有默认", E),
    "Q.fail.codes": ("无自有错误码；非法变更由 machine_apply 拒绝（返回原记录）", E),
    "Q.fail.silent": ("非法变更静默保持原样", E),
    "Q.trig.entry": ("手工 API 与配置面状态机编辑", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("sessions 模块 owner", E),
    "Q.life.retire": ("状态机并入 library 编辑时删除", E),
    "Q.compat.rename": ("改名断配置面，不兼容", E),
    "Q.consist.name": ("id session-machine ↔ sessions.machine_apply", E),
}

RESUME = {
    "Q.term.judge": ("续跑 = 残留 running 会话按 plan 分类后拉起，或标 stale", E),
    "Q.term.same": ("与 stuck-scan 同一批记录，但 resume 负责拉起，scan 只复位", E),
    "Q.term.unit": ("max 是单次拉起条数，缺省 5", E),
    "Q.act.post": ("effects（写记录 + dispatch session-run）与 resumed/stale 清单", E),
    "Q.act.hidden": ("写盘与派发（交 runtime.apply）", E),
    "Q.act.order": ("glob → 逐条 read → clock.now → sessions.resume_plan → 组装 effects", E),
    "Q.bound.input": ("enabled 缺省 true；max 缺省 5", E),
    "Q.bound.list": ("最多 max 条被拉起，其余留 stale", E),
    "Q.bound.sort": ("按 glob 枚举序处理", E),
    "Q.data.shape": ("{effects, resumed:[id], stale:[id]}", E),
    "Q.data.empty": ("无残留 running → {effects: [], resumed: [], stale: []}", E),
    "Q.data.encoding": ("UTF-8；清单为 id 数组", E),
    "Q.default.silent": ("enabled 缺省开；max 缺省 5", E),
    "Q.default.conflict": ("enabled 只此一处默认", E),
    "Q.fail.codes": ("无自有错误码；单条读失败跳过", E),
    "Q.fail.silent": ("读不出的记录跳过，不阻断整批", E),
    "Q.trig.entry": ("启动钩子与手工 API", E),
    "Q.auth.who": ("内部启动流程；HTTP 需 token", E),
    "Q.life.owner": ("sessions 模块 owner", E),
    "Q.life.retire": ("启动统一由编排 reconcile 承担时删除", E),
    "Q.compat.rename": ("改名断启动链，不兼容", E),
    "Q.consist.name": ("id session-resume ↔ sessions.resume_plan（路由名 resume）", E),
}

STUCK = {
    "Q.term.judge": ("僵死 = running 但不在活跃表（stuck_missing_task），或活跃但 idle 超阈值（stuck_stalled）", E),
    "Q.term.same": ("与 resume 判据互补：scan 只看该不该复位，不看该不该重跑", E),
    "Q.term.unit": ("idle_minutes 是阈值分钟数，0 表示只看活跃表", E),
    "Q.act.post": ("{effects, stuck:[id], keep:[...]}", E),
    "Q.act.hidden": ("写盘（复位 idle），不重跑", E),
    "Q.act.order": ("glob → 逐条 read + clock.since → stuck_plan → effects", E),
    "Q.bound.input": ("enabled 缺省 true；idle_minutes 缺省 0", E),
    "Q.bound.list": ("不限制条数，逐条判定", E),
    "Q.bound.sort": ("按 glob 枚举序", E),
    "Q.data.shape": ("同 post 三键；keep 是未复位的判定明细", E),
    "Q.data.empty": ("无 running → {effects: [], stuck: [], keep: [...]}", E),
    "Q.data.encoding": ("UTF-8", E),
    "Q.default.silent": ("idle_minutes 缺省 0 = 只按活跃表判僵死", E),
    "Q.default.conflict": ("无第二处阈值默认", E),
    "Q.fail.codes": ("无自有错误码；单条读失败跳过", E),
    "Q.fail.silent": ("读不出的记录跳过", E),
    "Q.trig.entry": ("定时扫描与手工 API", E),
    "Q.auth.who": ("内部定时；HTTP 需 token", E),
    "Q.life.owner": ("sessions 模块 owner", E),
    "Q.life.retire": ("并入 resume 的 reconcile 时删除", E),
    "Q.compat.rename": ("改名断定时链，不兼容", E),
    "Q.consist.name": ("id session-stuck-scan ↔ sessions.stuck_plan（路由名 scan_stuck）", E),
}

def logtail(path_desc):
    return {
        "Q.log.body": ("无独立日志行：会话记录本身即日志", E),
        "Q.log.maxlen": ("无单条长度上限；只有 result 摘要按 result_chars 截断", E),
        "Q.log.rotate": ("无轮转；容量由 sessions.archive 归档", E),
        "Q.log.sensitive": ("不脱敏：messages 存用户原文", E),
        "Q.log.level": ("无级别：消息与状态即正文", E),
        "Q.log.fields": ("必含 id/status/updated；消息条目含 role/content/at/kind", E),
        "Q.log.place": (path_desc, E),
    }


for name, base, tailkw in [
    ("session-run", RUN, dict(path="agent/logs/s/<id>.yaml；wire 档在独立目录")),
    ("session-spawn", SPAWN, dict(path="agent/logs/s/<kind>-<seq>.yaml")),
    ("session-destroy", DESTROY, dict(path="agent/logs/s/<id>.yaml")),
    ("session-finished", FINISHED, dict(path="agent/logs/tickets/<id>.yaml 与工作区文本")),
    ("session-machine", MACHINE, dict(path="agent/logs/s/<id>.yaml")),
    ("session-resume", RESUME, dict(
        path="agent/logs/s/<id>.yaml",
        over={"Q.put.granularity": ("按条覆盖：每条被拉起/标 stale 的记录各写一份", E)},
    )),
    ("session-stuck-scan", STUCK, dict(
        path="agent/logs/s/<id>.yaml",
        over={"Q.put.granularity": ("按条覆盖：只写被复位的记录", E)},
    )),
]:
    merged = dict(base)
    merged.update(tail(**tailkw))
    merged.update(logtail(tailkw["path"]))
    print(name, apply(name, merged))
