# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_proj_sec.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""projects 6 条 + secretary 6 条。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402
from _rb import rb  # noqa: E402
from _wt import tail  # noqa: E402

E = "expect:1"
PP = "agent/projects/<name>/project.yaml"


def logtail(path):
    return {
        "Q.log.body": ("无独立日志行：项目档即台账", E),
        "Q.log.maxlen": ("无单条长度上限", E),
        "Q.log.rotate": ("无轮转", E),
        "Q.log.sensitive": ("不脱敏：存项目名与路径", E),
        "Q.log.level": ("无级别", E),
        "Q.log.fields": ("项目档含 name/root/archived/overrides/created", E),
        "Q.log.place": (path, E),
    }


CREATE = {
    "Q.term.judge": ("创建成功 = 项目档落盘，同名项目不被覆盖", E),
    "Q.term.same": ("项目 = 一份 project.yaml；工单挂在项目目录下", E),
    "Q.term.unit": ("无计数单位；created 为 ISO8601", E),
    "Q.act.post": ("项目视图 + 落盘 effects", E),
    "Q.act.hidden": ("建项目目录与档案，写索引", E),
    "Q.act.order": ("校验名称 → 查重 → 造档 → 写盘", E),
    "Q.bound.input": ("name 必填；root 可选（缺省用默认根）", E),
    "Q.bound.list": ("一次一个项目", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("项目视图：name/root/archived/overrides/created/updated", E),
    "Q.data.empty": ("名称非法或已存在 → 400/409，不建空项目", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("root 缺省取项目根配置", E),
    "Q.default.conflict": ("入参 root 优先于配置", E),
    "Q.fail.codes": ("bad_name 400、project_exists 409", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("项目页新建表单、秘书建项", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("projects 模块 owner", E),
    "Q.life.retire": ("项目并入工作区自动发现时删除", E),
    "Q.compat.rename": ("改名断新建入口，不兼容", E),
    "Q.consist.name": ("id projects-create ↔ projects.create", E),
}

RENAME = {
    "Q.term.judge": ("重命名成功 = 档案 name 与新名一致且目录已迁移", E),
    "Q.term.same": ("rename 改名，set-root 改路径，两件事", E),
    "Q.term.unit": ("无计数单位", E),
    "Q.act.post": ("改后的项目视图 + 迁移 effects", E),
    "Q.act.hidden": ("改档案、搬目录、刷新索引引用", E),
    "Q.act.order": ("校验新名 → 查重 → 改档案 → 搬目录 → 写盘", E),
    "Q.bound.input": ("name 与 new_name 必填", E),
    "Q.bound.list": ("单个项目", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("项目视图", E),
    "Q.data.empty": ("新名为空或撞名 → 400/409", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("无默认新名", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("not_found 404、bad_name 400、project_exists 409", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("项目页重命名表单", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("projects 模块 owner", E),
    "Q.life.retire": ("项目名改为不可变 ID 时删除", E),
    "Q.compat.rename": ("改名断表单，不兼容", E),
    "Q.consist.name": ("id projects-rename ↔ projects.rename", E),
}

SET_ROOT = {
    "Q.term.judge": ("配置成功 = root 归一为绝对路径并落盘", E),
    "Q.term.same": ("set-root 改工作区根，rename 改名", E),
    "Q.term.unit": ("路径为绝对路径字符串", E),
    "Q.act.post": ("项目视图（root 已更新）+ 落盘 effects", E),
    "Q.act.hidden": ("写项目档；不搬动已有文件", E),
    "Q.act.order": ("读档 → 归一路径 → 写盘", E),
    "Q.bound.input": ("name 与 root 必填", E),
    "Q.bound.list": ("单个项目", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("项目视图", E),
    "Q.data.empty": ("root 为空 → 400", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("相对路径按仓库根解析", E),
    "Q.default.conflict": ("入参优先于配置", E),
    "Q.fail.codes": ("not_found 404、bad_root 400", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("项目页项目路径表单", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("projects 模块 owner", E),
    "Q.life.retire": ("根路径并入工作区设置时删除", E),
    "Q.compat.rename": ("改名断表单，不兼容", E),
    "Q.consist.name": ("id projects-set-root ↔ projects.set_root", E),
}

ARCHIVE = {
    "Q.term.judge": ("归档成功 = archived 为真，项目下写入口全部只读", E),
    "Q.term.same": ("归档是只读标记，删除才移除目录", E),
    "Q.term.unit": ("无计数单位", E),
    "Q.act.post": ("项目视图（archived=true）+ 落盘 effects", E),
    "Q.act.hidden": ("写项目档；在途会话不自动停", E),
    "Q.act.order": ("读档 → 置 archived → 写盘", E),
    "Q.bound.input": ("name 必填", E),
    "Q.bound.list": ("单个项目", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("项目视图", E),
    "Q.data.empty": ("项目不存在 → not_found 404", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("无默认", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("not_found 404", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("项目页归档按钮", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("projects 模块 owner", E),
    "Q.life.retire": ("归档并入删除的软删模式时删除", E),
    "Q.compat.rename": ("改名断归档按钮，不兼容", E),
    "Q.consist.name": ("id projects-archive ↔ projects.remove(archive)", E),
}

DELETE = {
    "Q.term.judge": ("删除成功 = 项目目录树被移除且索引不再列出", E),
    "Q.term.same": ("删除是物理移除；归档只是只读", E),
    "Q.term.unit": ("无计数单位", E),
    "Q.act.post": ("{ok, removed:[路径]} + 删除 effects", E),
    "Q.act.hidden": ("递归删目录；会话与定时器需先解绑，否则残留指向", E),
    "Q.act.order": ("校验未归档或在途 → 停会话 → 删目录 → 清索引", E),
    "Q.bound.input": ("name 必填；force 可选", E),
    "Q.bound.list": ("单个项目", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, removed}", E),
    "Q.data.empty": ("项目不存在 → not_found 404", E),
    "Q.data.encoding": ("UTF-8", E),
    "Q.default.silent": ("force 缺省 false：有在途工单即拒删", E),
    "Q.default.conflict": ("无第二处默认", E),
    "Q.fail.codes": ("not_found 404、project_busy 409", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("项目页删除按钮", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("projects 模块 owner", E),
    "Q.life.retire": ("项目改由外部路径托管时删除", E),
    "Q.compat.rename": ("改名断删除入口，不兼容", E),
    "Q.consist.name": ("id projects-delete ↔ projects.remove", E),
}

P_GET = rb(
    judge="命中 = 项目档存在；不存在给 not_found",
    same="get 读单项目，list 列全部",
    post="项目视图（name/root/archived/overrides/created/updated）",
    shape="七键视图",
    empty="not_found 404",
    codes="not_found 404",
    entry="项目详情页、派单前读取",
    consist="id projects-get ↔ projects.present",
    owner="projects",
    order="store.id 归一 → record_path → store.read → present",
    inp="name 必填",
)

P_LIST = rb(
    judge="列表 = walk 到的项目档，无 name 的残档跳过",
    same="list 与 tree 同源：tree 多一层归档与孤儿分组",
    post="{items:[项目视图]}",
    shape="items 每项七键视图",
    empty="无项目 → {items: []}",
    codes="无自有错误码",
    entry="项目页、运维总览",
    consist="id projects-list ↔ projects.screen",
    owner="projects",
    order="store.walk → projects.screen",
)

INTAKE = {
    "Q.term.judge": ("入队成功 = 消息追加进项目队列且状态 pending", E),
    "Q.term.same": ("intake 入队，flush 才合并成批次建单", E),
    "Q.term.unit": ("消息序号为整数；at 为 ISO8601", E),
    "Q.act.post": ("{ok, msg_id, queue} + 两份落盘 effects（队列与消息流水）", E),
    "Q.act.hidden": ("写字项目队列档与消息流水", E),
    "Q.act.order": ("项目守卫 → enqueue → 写盘", E),
    "Q.bound.input": ("project 与 text 必填", E),
    "Q.bound.list": ("单条消息", E),
    "Q.bound.sort": ("按入队顺序", E),
    "Q.data.shape": ("{ok, msg_id, queue:{messages,last_batch}}", E),
    "Q.data.empty": ("text 空 → empty_text 400", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("来源缺省 human", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("missing_project 400、not_found 404、empty_text 400", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("群聊输入框、秘书工具", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("secretary 模块 owner", E),
    "Q.life.retire": ("队列并入会话消息流时删除", E),
    "Q.compat.rename": ("改名断群聊，不兼容", E),
    "Q.consist.name": ("id secretary-intake ↔ secretary.push", E),
}

FLUSH = {
    "Q.term.judge": ("冲刷成功 = 队列里 pending 消息合并成一批并建单/派活", E),
    "Q.term.same": ("flush 合并建单，autoflush 只是自动触发它", E),
    "Q.term.unit": ("批次号为整数；at 为 ISO8601", E),
    "Q.act.post": ("{ok, batch:{no,msg_ids,title}} + 建单 effects", E),
    "Q.act.hidden": ("claim 批次、写队列档、派建单", E),
    "Q.act.order": ("claim_batch → merge 成 brief → title → 建单 → mark", E),
    "Q.bound.input": ("project 必填；force 可选", E),
    "Q.bound.list": ("一次合并队列里全部 pending 消息", E),
    "Q.bound.sort": ("按入队顺序合并", E),
    "Q.data.shape": ("{ok, batch:{no,msg_ids,title}, effects}", E),
    "Q.data.empty": ("无 pending → 空批次成功", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("撤回消息不参与合并", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("missing_project 400、batch_in_flight 409", E),
    "Q.fail.silent": ("建单失败回 pending 并记 last_error", E),
    "Q.trig.entry": ("秘书定时冲刷与手工冲刷", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("secretary 模块 owner", E),
    "Q.life.retire": ("合并逻辑并入建单时删除", E),
    "Q.compat.rename": ("改名断冲刷链，不兼容", E),
    "Q.consist.name": ("id secretary-flush ↔ secretary.flush", E),
}

DISCARD = {
    "Q.term.judge": ("撤回成功 = 该消息置 discarded 且后续合并跳过它", E),
    "Q.term.same": ("discard 撤回单条，delete 整个队列不在本需求", E),
    "Q.term.unit": ("无计数单位", E),
    "Q.act.post": ("{ok, msg_id, discarded:true} + 写盘 effects", E),
    "Q.act.hidden": ("写队列档", E),
    "Q.act.order": ("项目守卫 → 定位消息 → 置 discarded → 写盘", E),
    "Q.bound.input": ("project 与 msg_id 必填", E),
    "Q.bound.list": ("单条消息", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, msg_id, discarded}", E),
    "Q.data.empty": ("消息不存在 → not_found 404", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("无默认", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("missing_project 400、not_found 404", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("群聊消息撤回", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("secretary 模块 owner", E),
    "Q.life.retire": ("消息改为不可编辑时删除", E),
    "Q.compat.rename": ("改名断撤回，不兼容", E),
    "Q.consist.name": ("id secretary-discard ↔ secretary.discard", E),
}

AUTOFLUSH = {
    "Q.term.judge": ("自动冲刷 = 满足触发条件（到点或有 pending）时跑一次 flush", E),
    "Q.term.same": ("autoflush 是触发器，flush 是动作", E),
    "Q.term.unit": ("间隔为秒/分钟，由定时器 spec 给", E),
    "Q.act.post": ("{ok, flushed:[batch]} 或空", E),
    "Q.act.hidden": ("派 flush 需求；本身不写队列", E),
    "Q.act.order": ("判条件 → 调 flush；条件不满足直接返回", E),
    "Q.bound.input": ("无入参（project 由定时器作用域给）", E),
    "Q.bound.list": ("每轮一个项目一次", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, flushed} ", E),
    "Q.data.empty": ("无 pending → 不冲刷", E),
    "Q.data.encoding": ("UTF-8", E),
    "Q.default.silent": ("未配置触发条件时不自动冲刷", E),
    "Q.default.conflict": ("定时器配置优先于代码缺省", E),
    "Q.fail.codes": ("无自有错误码", E),
    "Q.fail.silent": ("冲刷失败留待下一轮，不重试同轮", E),
    "Q.trig.entry": ("定时器到点", E),
    "Q.auth.who": ("内部定时", E),
    "Q.life.owner": ("secretary 模块 owner", E),
    "Q.life.retire": ("并入 flush 的定时触发时删除", E),
    "Q.compat.rename": ("改名断定时链，不兼容", E),
    "Q.consist.name": ("id secretary-autoflush ↔ demand_engine.run(secretary-flush)", E),
}

S_INDEX = rb(
    judge="索引 = 项目队列的消息、批次与状态机",
    same="index 出队列全貌，list 出平铺消息",
    post="{rows, batches, status_machine}",
    shape="rows 每条含 id/text/at/state；batches 含 no/msg_ids/ticket",
    empty="空队列 → rows 与 batches 为空数组",
    codes="missing_project 400",
    entry="秘书群信息页",
    consist="id secretary-index ↔ secretary.list",
    owner="secretary",
    order="读队列档 → queue_view + status_machine",
    inp="project 必填",
    lst="全量返回，count_note 告知条数",
)

S_TIMERS = rb(
    judge="定时器清单 = 该项目作用域内的定时器",
    same="与 timer-list 同源，这里强制 project 隔离",
    post="{items:[定时器视图行]}",
    shape="行键同 timer-list",
    empty="项目无定时器 → {items: []}",
    codes="missing_project 400、forbidden 403",
    entry="秘书群信息页定时任务块",
    consist="id secretary-timers ↔ secretary.timers（转调 timer.list）",
    owner="secretary",
    order="项目守卫 → 转调 timer.list",
    inp="project 必填",
)

for name, base in [
    ("projects-create", CREATE), ("projects-rename", RENAME), ("projects-set-root", SET_ROOT),
    ("projects-archive", ARCHIVE), ("projects-delete", DELETE),
]:
    ans = dict(base)
    ans.update(tail(PP))
    ans.update(logtail(PP))
    print(name, apply(name, ans))

for name, base in [
    ("secretary-intake", INTAKE), ("secretary-flush", FLUSH), ("secretary-discard", DISCARD),
    ("secretary-autoflush", AUTOFLUSH),
]:
    ans = dict(base)
    ans.update(tail("agent/secretary/<project>/queue.yaml"))
    ans.update(logtail("agent/secretary/<project>/queue.yaml"))
    print(name, apply(name, ans))

for name, ans in [
    ("projects-get", P_GET), ("projects-list", P_LIST),
    ("secretary-index", S_INDEX), ("secretary-timers", S_TIMERS),
]:
    print(name, apply(name, ans))
