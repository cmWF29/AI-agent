# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_ticket_write.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""ticket 批写面：create / create-audit / close / freeze / unfreeze / message / note / split / stall-scan。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402
from _wt import tail  # noqa: E402

E = "expect:1"
P = "agent/tickets/<project>/tickets/<id>/ticket.yaml"

CREATE = {
    "Q.term.judge": ("建单成功 = 落一份工单档并给出 PM spawn 规格；重放回原单", E),
    "Q.term.same": ("建单与建审计单同一函数，kind=stall-audit 时跳过 PM", E),
    "Q.term.unit": ("编号 n 是当天序号；ID 形如 T-YYYYMMDD-000N", E),
    "Q.act.post": ("工单视图 + rec + path + spawn/bind 规格 + 落盘 effects", E),
    "Q.act.hidden": ("占幂等位、写工单档、派 PM 会话与首轮", E),
    "Q.act.order": ("校验 → claim → 造档 → settle → 派 PM；claim 必须在造档前", E),
    "Q.bound.input": ("project/title/goal 必填；kind/parent/meta 可选", E),
    "Q.bound.list": ("一次一张", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("视图 + rec/path/spawn/bind/effects；重放带 reused=true", E),
    "Q.data.empty": ("缺项目或标题 → 400，不建空单", E),
    "Q.data.encoding": ("UTF-8 YAML；时间 ISO8601", E),
    "Q.default.silent": ("标题缺省用模板 default_title；kind 缺省空", E),
    "Q.default.conflict": ("文案模板唯一来自 tickets/messages.yaml", E),
    "Q.fail.codes": ("missing_project 400、project_archived 409、pm_disabled 409、ticket_id_conflict 409、idem_in_flight 409、idem_abandoned 409、idem_ghost 409", E),
    "Q.fail.silent": ("不吞异常：建失败会 settle 成 failed 再抛", E),
    "Q.trig.entry": ("手工 API、工单页新建表单、PM 拆单", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("建单并入编排层时删除", E),
    "Q.compat.rename": ("改名断新建入口与派单链，不兼容", E),
    "Q.consist.name": ("id ticket-create ↔ tickets.create（claim 键 project+title+goal）", E),
}

AUDIT = {
    "Q.term.judge": ("审计单成功 = 造出 kind=stall-audit 的工单且不拉 PM", E),
    "Q.term.same": ("与 ticket-create 同一建单函数，只是 skip_pm", E),
    "Q.term.unit": ("编号同建单：当天序号", E),
    "Q.act.post": ("审计单视图 + spawn=null + 落盘 effects", E),
    "Q.act.hidden": ("占幂等位、写工单档；不派 PM", E),
    "Q.act.order": ("校验 → claim → 造档 → settle；无 PM 派发步骤", E),
    "Q.bound.input": ("project 与 goal 必填；kind 固定 stall-audit", E),
    "Q.bound.list": ("一次一张", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("视图 + spawn=null/bind=null", E),
    "Q.data.empty": ("缺项目 → 400", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("标题缺省用审计模板文案", E),
    "Q.default.conflict": ("无第二处默认", E),
    "Q.fail.codes": ("missing_project 400、project_archived 409、幂等三态 409", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("停滞扫描命中后自动建单", E),
    "Q.auth.who": ("内部定时与对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("停滞审计改为只记事件时删除", E),
    "Q.compat.rename": ("改名断扫描链，不兼容", E),
    "Q.consist.name": ("id ticket-create-audit ↔ tickets.create(kind=stall-audit)", E),
}

CLOSE = {
    "Q.term.judge": ("结单成功 = 子单全结 + verdict 合法 + 状态置 closed", E),
    "Q.term.same": ("closed 与 frozen 不同：closed 是终态，frozen 是可解冻的暂停", E),
    "Q.term.unit": ("无计数单位；closed 时间戳 ISO8601", E),
    "Q.act.post": ("结单视图与 effects：写工单档、固化对话、回收会话、通知父单", E),
    "Q.act.hidden": ("写档、固化 transcript、删除会话文件、通知父单", E),
    "Q.act.order": ("读档 → 项目守卫 → 子单守卫 → verdict 校验 → closefin → 回收 → 通知父单", E),
    "Q.bound.input": ("id/summary/verdict 必填；verdict 只认 accepted/rejected", E),
    "Q.bound.list": ("一张工单", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("结单视图 + effects 列表", E),
    "Q.data.empty": ("子单未结 → children_open 409，不给半结状态", E),
    "Q.data.encoding": ("UTF-8 YAML；时间 ISO8601", E),
    "Q.default.silent": ("summary 缺省空串；verdict 无默认，必须显式给", E),
    "Q.default.conflict": ("文案模板唯一来源 messages.yaml", E),
    "Q.fail.codes": ("not_found 404、project_archived 409、children_open 409、verdict_required 400", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("手工 API 与工单页结单表单", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("结单并入编排收尾时删除", E),
    "Q.compat.rename": ("改名断结单入口，不兼容", E),
    "Q.consist.name": ("id ticket-close ↔ tickets.close/closefin", E),
}

FREEZE = {
    "Q.term.judge": ("冻结成功 = 工单 frozen 位为真且登记会话全部带 manual_freeze 锁", E),
    "Q.term.same": ("frozen 与运行期机制锁不同：它由人触发、可解冻", E),
    "Q.term.unit": ("无计数单位；冻结原因文本原样入档", E),
    "Q.act.post": ("{ok, ticket, project, frozen:true, locked:[session], effects}", E),
    "Q.act.hidden": ("停掉在途会话、写工单档与每份会话档", E),
    "Q.act.order": ("守卫 → 收集会话 → freezep → stop → 写盘；守卫必须最先", E),
    "Q.bound.input": ("id 必填；reason 可选", E),
    "Q.bound.list": ("一张工单及其全部登记会话", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("回执五键 + effects（1 份工单 + N 份会话）", E),
    "Q.data.empty": ("工单没会话时 locked 为空，仍置 frozen", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("reason 缺省用模板文案", E),
    "Q.default.conflict": ("无第二处默认", E),
    "Q.fail.codes": ("not_found 404、project_archived 409、already_closed 409", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("手工 API 与工单页冻结按钮", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("暂停改由队列暂停承担时删除", E),
    "Q.compat.rename": ("改名断冻结入口，不兼容", E),
    "Q.consist.name": ("id ticket-freeze ↔ tickets.freezep", E),
}

UNFREEZE = {
    "Q.term.judge": ("解冻成功 = frozen 位清除且 manual_freeze 锁清空，会话随即被派发", E),
    "Q.term.same": ("解冻只清冻结锁；loop_detected/bind_mismatch 等机制锁不动", E),
    "Q.term.unit": ("无计数单位", E),
    "Q.act.post": ("回执 + effects：写工单档、写会话档、dispatch session-run", E),
    "Q.act.hidden": ("清锁、写盘、立即派发续跑", E),
    "Q.act.order": ("守卫 → unfreezep → 写盘 → dispatch；写盘先于派发", E),
    "Q.bound.input": ("id 必填", E),
    "Q.bound.list": ("一张工单及其会话", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("回执 + effects", E),
    "Q.data.empty": ("未冻结时解冻是空操作，仍回成功", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("无默认参数", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("not_found 404、already_closed 409", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("手工 API 与工单页解冻按钮", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("暂停机制改由队列承担时删除", E),
    "Q.compat.rename": ("改名断解冻入口，不兼容", E),
    "Q.consist.name": ("id ticket-unfreeze ↔ tickets.unfreezep", E),
}

MESSAGE = {
    "Q.term.judge": ("发消息成功 = 相对目标会话追加一条并派发驱动", E),
    "Q.term.same": ("与 session-send 写同一份会话记录，区别是这里先过工单与项目守卫", E),
    "Q.term.unit": ("无计数单位；时间为 ISO8601", E),
    "Q.act.post": ("工单视图 + effects（session-send + dispatch session-run）", E),
    "Q.act.hidden": ("不直接写盘：写盘与追加由 session-send 承担", E),
    "Q.act.order": ("校验 → 读单 → 结单守卫 → 项目归档守卫 → 解析目标 → 组装 effects", E),
    "Q.bound.input": ("id/text 必填；target 缺省 pm；qid/answers 透传", E),
    "Q.bound.list": ("单条消息", E),
    "Q.bound.sort": ("追加到末尾", E),
    "Q.data.shape": ("工单视图 + effects 两条", E),
    "Q.data.empty": ("text 空 → empty_text 400", E),
    "Q.data.encoding": ("UTF-8", E),
    "Q.default.silent": ("target 缺省 pm", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("not_found 404、already_closed 409、project_archived 409、no_session 409、empty_text 400", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("工单群聊输入框", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("前端直调 session-send 并自守时删除", E),
    "Q.compat.rename": ("改名断群聊发送，不兼容", E),
    "Q.consist.name": ("id ticket-message ↔ tickets.send", E),
}

NOTE = {
    "Q.term.judge": ("备注成功 = history 追加一条并落盘，回执给本次备注与条数", E),
    "Q.term.same": ("note 与 message 不同：note 进工单 history，不进会话", E),
    "Q.term.unit": ("history_count 是追加后的历史条数", E),
    "Q.act.post": ("{ok, ticket, project, note, history_count, effects}", E),
    "Q.act.hidden": ("写工单档（子单与往来记录逐条追加）", E),
    "Q.act.order": ("读单 → 结单守卫 → 项目守卫 → 文本校验 → note → 组装写盘", E),
    "Q.bound.input": ("id/text 必填", E),
    "Q.bound.list": ("单条备注入档", E),
    "Q.bound.sort": ("追加到末尾", E),
    "Q.data.shape": ("回执六键；不回整档历史", E),
    "Q.data.empty": ("text 空 → empty_text 400", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("无默认文本", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("not_found 404、already_closed 409、project_archived 409、empty_text 400", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("PM 记账工具与手工 API", E),
    "Q.auth.who": ("内部工具与对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("history 并入事件流时删除", E),
    "Q.compat.rename": ("改回执键断调用方，不兼容", E),
    "Q.consist.name": ("id ticket-note ↔ tickets.note_write", E),
}

SPLIT = {
    "Q.term.judge": ("拆单成功 = 原单 children 追加新子单，且子单各自落盘", E),
    "Q.term.same": ("split 与 append_child 是同一支：split 批量建子单", E),
    "Q.term.unit": ("子单编号同建单：当天序号", E),
    "Q.act.post": ("原单视图（children 已追加）+ 子单落盘 effects", E),
    "Q.act.hidden": ("写原单与每张子单，派子单 PM", E),
    "Q.act.order": ("读原单 → validate_split → 造子单 → 回写 children → 视图", E),
    "Q.bound.input": ("id 与拆分项列表必填；每项需 title/goal", E),
    "Q.bound.list": ("按拆分项逐条建单，不截断", E),
    "Q.bound.sort": ("子单按拆分顺序", E),
    "Q.data.shape": ("原单视图 + children id 列表", E),
    "Q.data.empty": ("无拆分项 → 400", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("子单 kind 缺省继承父单", E),
    "Q.default.conflict": ("无第二处默认", E),
    "Q.fail.codes": ("not_found 404、already_closed 409、bad_split 400", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("PM 拆单工具", E),
    "Q.auth.who": ("内部工具与对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("拆单并入建单批量模式时删除", E),
    "Q.compat.rename": ("改名断拆单链，不兼容", E),
    "Q.consist.name": ("id ticket-split ↔ tickets.split", E),
}

STALL = {
    "Q.term.judge": ("停滞 = 未结单且 updated 超过阈值未动，或被冻结超时", E),
    "Q.term.same": ("与 session-stuck-scan 判据不同：那边看会话是否在跑，这边看工单是否推进", E),
    "Q.term.unit": ("阈值为分钟；扫描结果为工单 id 列表", E),
    "Q.act.post": ("{stalled:[id], opened:[审计单 id], effects}", E),
    "Q.act.hidden": ("按配置开审计单；写审计单档", E),
    "Q.act.order": ("读配置 → 扫工单 → stall_scan 判定 → 建审计单 → apply", E),
    "Q.bound.input": ("enabled/threshold 由 config 给；入参可覆盖", E),
    "Q.bound.list": ("每轮扫描不限条数", E),
    "Q.bound.sort": ("按 updated 升序（最久未动在前）", E),
    "Q.data.shape": ("stalled/open 两个 id 列表 + effects", E),
    "Q.data.empty": ("无停滞 → 空列表，不建单", E),
    "Q.data.encoding": ("UTF-8", E),
    "Q.default.silent": ("阈值缺省取 config；未配置时用默认分钟数", E),
    "Q.default.conflict": ("入参覆盖 config，config 优先于代码兜底", E),
    "Q.fail.codes": ("无自有错误码；单张读失败跳过", E),
    "Q.fail.silent": ("读不出的工单跳过并计入未处理", E),
    "Q.trig.entry": ("定时任务与运维页「扫停滞」", E),
    "Q.auth.who": ("内部定时与对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("停滞并进秘书排期时删除", E),
    "Q.compat.rename": ("改名断定时链，不兼容", E),
    "Q.consist.name": ("id ticket-stall-scan ↔ tickets.stall_scan", E),
}

def logtail(path):
    return {
        "Q.log.body": ("无独立日志行：工单档的 history 本身即事件日志", E),
        "Q.log.maxlen": ("无单条长度上限", E),
        "Q.log.rotate": ("无轮转；结单后整档留档不清理", E),
        "Q.log.sensitive": ("不脱敏：存用户与岗位原文", E),
        "Q.log.level": ("无级别：history 条目即正文", E),
        "Q.log.fields": ("history 条目含 actor/text/at", E),
        "Q.log.place": (path, E),
    }


for name, base in [
    ("ticket-create", CREATE), ("ticket-create-audit", AUDIT), ("ticket-close", CLOSE),
    ("ticket-freeze", FREEZE), ("ticket-unfreeze", UNFREEZE), ("ticket-message", MESSAGE),
    ("ticket-note", NOTE), ("ticket-split", SPLIT), ("ticket-stall-scan", STALL),
]:
    ans = dict(base)
    ans.update(tail(P))
    ans.update(logtail(P))
    print(name, apply(name, ans))
