# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_ticket_read.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""ticket 批读面 7 条：list/get/file/files/role-task/roles。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402

E = "expect:1"

LIST = {
    "Q.term.judge": ("列表 = walk 到的工单档经 screen 取舍；没有 id 的残档跳过", E),
    "Q.term.same": ("一张工单 = 一份 ticket.yaml 记录，与群聊线程不同物", E),
    "Q.term.unit": ("计数为条；created/updated 为 ISO8601", E),
    "Q.act.post": ("{items:[工单视图]}", E),
    "Q.act.hidden": ("无副作用：只读盘再成形", E),
    "Q.act.order": ("config.get 取 glob 必须先于 store.walk；screen 最后", E),
    "Q.bound.input": ("无入参；限定项目由调用方在视图侧过滤", E),
    "Q.bound.list": ("全量返回，不截断", E),
    "Q.bound.sort": ("顺序 = walk 枚举序，不承诺稳定", E),
    "Q.data.shape": ("视图键 id/title/goal/project/kind/parent/status/pm/created/updated/closed/summary/verdict/roles/children/history", E),
    "Q.data.empty": ("无工单 → {items: []}", E),
    "Q.data.encoding": ("UTF-8 YAML；时间 ISO8601", E),
    "Q.default.silent": ("无默认参数", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("无自有错误码；walk 失败上抛", E),
    "Q.fail.silent": ("残档（无 id）静默跳过", E),
    "Q.trig.entry": ("全部工单页、项目页工单块", E),
    "Q.auth.who": ("对外 API 与视图；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("工单清单统一由项目树返回时删除", E),
    "Q.compat.rename": ("改键断工单卡，不兼容", E),
    "Q.consist.name": ("id ticket-list ↔ store.walk + tickets.screen", E),
}

GET = {
    "Q.term.judge": ("命中 = store.read 拿到非空工单档；空即 not_found", E),
    "Q.term.same": ("get 与 thread 读同一份工单档，get 只出档案不出消息流", E),
    "Q.term.unit": ("无计数单位；时间 ISO8601", E),
    "Q.act.post": ("工单视图；缺失给 {ok:false, code:not_found, status:404, error:missing 文案}", E),
    "Q.act.hidden": ("无副作用：只读", E),
    "Q.act.order": ("record_path → store.read → 读文案模板 → tickets.present", E),
    "Q.bound.input": ("id 必填；project 可选，缺省按目录反查", E),
    "Q.bound.list": ("单张工单", E),
    "Q.bound.sort": ("单条", E),
    "Q.data.shape": ("同 ticket-list 每项的视图键", E),
    "Q.data.empty": ("缺失给 404，不给空对象", E),
    "Q.data.encoding": ("UTF-8；时间 ISO8601", E),
    "Q.default.silent": ("project 缺省反查；反查不到就按 id 落在默认目录", E),
    "Q.default.conflict": ("路径模板唯一来自 paths.ticket", E),
    "Q.fail.codes": ("not_found 404", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("手工 API、工单详情、PM 工具", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("详情并入 thread 时删除", E),
    "Q.compat.rename": ("改键断详情页，不兼容", E),
    "Q.consist.name": ("id ticket-get ↔ tickets.present", E),
}

FILE = {
    "Q.term.judge": ("文件读取成功 = 工单目录下该相对路径存在且可读", E),
    "Q.term.same": ("与 ticket-files 的清单同源：清单列名，本条读正文", E),
    "Q.term.unit": ("大小为字节；行数为整数", E),
    "Q.act.post": ("返回文件正文与元信息（路径/大小）", E),
    "Q.act.hidden": ("无副作用：只读文本", E),
    "Q.act.order": ("record_path → 读工单档（确认归属）→ 读文件", E),
    "Q.bound.input": ("id 与相对路径必填；越出工单目录的路径按不存在处理", E),
    "Q.bound.list": ("单文件", E),
    "Q.bound.sort": ("单条", E),
    "Q.data.shape": ("{path, text, size} 形态；text 为 UTF-8 文本", E),
    "Q.data.empty": ("文件不存在 → not_found，不给空串冒充成功", E),
    "Q.data.encoding": ("UTF-8；二进制文件按文本读会乱码，界面只用于文本件", E),
    "Q.default.silent": ("无默认路径", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("not_found 404（工单或文件缺失）", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("工单文件页、交付件查看", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("文件读取并入 artifacts 读取时删除", E),
    "Q.compat.rename": ("改键断文件页，不兼容", E),
    "Q.consist.name": ("id ticket-file ↔ 单文件读取", E),
}

FILES = {
    "Q.term.judge": ("清单 = 工单目录下按 checks 的 glob 过滤后的交付件条目", E),
    "Q.term.same": ("与 artifacts 清单同一批文件，这里只列本工单内相对路径", E),
    "Q.term.unit": ("大小为字节；计数为条", E),
    "Q.act.post": ("{items:[{path,size,delivered}]} 形态的交付件清单", E),
    "Q.act.hidden": ("无副作用：只读目录", E),
    "Q.act.order": ("record_path → 读工单档 → files_filter 过滤", E),
    "Q.bound.input": ("id 必填；checks 来自工单流程声明", E),
    "Q.bound.list": ("全量返回，不截断", E),
    "Q.bound.sort": ("按路径字典序", E),
    "Q.data.shape": ("items 每项 path/size/delivered；delivered 表示是否命中必交件", E),
    "Q.data.empty": ("没有交付件 → {items: []}", E),
    "Q.data.encoding": ("UTF-8 路径；大小为字节", E),
    "Q.default.silent": ("未声明 checks 时只列目录不加判据", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("not_found 404（工单缺失）", E),
    "Q.fail.silent": ("读不出的子目录跳过", E),
    "Q.trig.entry": ("工单文件页、结单前交付件核对", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("并入 artifacts 索引时删除", E),
    "Q.compat.rename": ("改键断文件页，不兼容", E),
    "Q.consist.name": ("id ticket-files ↔ tickets.files_filter", E),
}

ROLE_TASK = {
    "Q.term.judge": ("派活成功 = 找到该岗位在本单的会话并追加任务，回执给结论形状", E),
    "Q.term.same": ("与 ticket-role-spawn 是同一套回执，task 版只对既有会话追加", E),
    "Q.term.unit": ("无计数单位；回执不带消息正文", E),
    "Q.act.post": ("回执十键：ticket/project/role/session/reused/delivered/status/role_state/stage/blocked_reason", E),
    "Q.act.hidden": ("派发 session-run；任务先追加进会话", E),
    "Q.act.order": ("读工单 → pick 选会话 → 派 demand → dispatch → 回执", E),
    "Q.bound.input": ("id 与 role 必填；task 可选", E),
    "Q.bound.list": ("单岗位单次", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("回执小形状，不背整档", E),
    "Q.data.empty": ("没有可用会话 → no_session 409", E),
    "Q.data.encoding": ("UTF-8", E),
    "Q.default.silent": ("target 缺省 pm（本需求按 role 指定）", E),
    "Q.default.conflict": ("项目归属只信工单", E),
    "Q.fail.codes": ("not_found 404、no_session 409", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("PM 派活工具与手工 API", E),
    "Q.auth.who": ("内部派发与对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("派活统一走 role-spawn 时删除", E),
    "Q.compat.rename": ("改回执键断派活方，不兼容", E),
    "Q.consist.name": ("id ticket-role-task ↔ tickets.pick + task_receipt", E),
}

ROLES = {
    "Q.term.judge": ("岗位清单 = 工单 roles 项逐项成形（session/role/status/display）", E),
    "Q.term.same": ("与 thread 的成员清单同源，roles 只列岗位实例不含 PM", E),
    "Q.term.unit": ("无计数单位", E),
    "Q.act.post": ("{items:[{session,role,status,display,task}]}", E),
    "Q.act.hidden": ("无副作用：只读", E),
    "Q.act.order": ("record_path → store.read → tickets.roles", E),
    "Q.bound.input": ("id 必填", E),
    "Q.bound.list": ("全量返回", E),
    "Q.bound.sort": ("按登记顺序", E),
    "Q.data.shape": ("items 每项 session/role/status/display/task", E),
    "Q.data.empty": ("没有岗位 → {items: []}", E),
    "Q.data.encoding": ("UTF-8", E),
    "Q.default.silent": ("status 缺省空串", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("not_found 404（工单缺失）", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("工单页岗位条、PM 工具", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("tickets 模块 owner", E),
    "Q.life.retire": ("并入 thread 成员清单时删除", E),
    "Q.compat.rename": ("改键断岗位条，不兼容", E),
    "Q.consist.name": ("id ticket-roles ↔ tickets.roles", E),
}

for name, ans in [
    ("ticket-list", LIST), ("ticket-get", GET), ("ticket-file", FILE),
    ("ticket-files", FILES), ("ticket-role-task", ROLE_TASK), ("ticket-roles", ROLES),
]:
    print(name, apply(name, ans))
