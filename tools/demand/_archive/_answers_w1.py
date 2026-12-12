# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_w1.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""写面批次 W1：artifacts-write / knowledge-write / library-design / todo-write / project-override-toggle。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402
from _wt import tail  # noqa: E402

E = "expect:1"

ART = {
    "Q.term.judge": ("写入成功 = 文件落在 scope 对应根内且内容完整", E),
    "Q.term.same": ("artifacts 写入与 artifacts 读取同一套 scope 解析", E),
    "Q.term.unit": ("大小为字节", E),
    "Q.act.post": ("{ok, path, bytes} + 写盘 effects", E),
    "Q.act.hidden": ("建目录、原子替换文件", E),
    "Q.act.order": ("scope 解析 → base → 组装相对路径 → save → apply", E),
    "Q.bound.input": ("scope 与相对路径必填，内容可为空串", E),
    "Q.bound.list": ("一次一个文件", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, path, bytes}", E),
    "Q.data.empty": ("空内容也落一个 0 字节文件", E),
    "Q.data.encoding": ("UTF-8", E),
    "Q.default.silent": ("无默认 scope", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("bad_scope 400、outside_root 400", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("工单交付件写入、文档上传", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("artifacts 模块 owner", E),
    "Q.life.retire": ("写入并入通用 store 时删除", E),
    "Q.compat.rename": ("改名断上传入口，不兼容", E),
    "Q.consist.name": ("id artifacts-write ↔ artifacts.save", E),
}

KNOW = {
    "Q.term.judge": ("写入成功 = 知识文档按 scope 落盘且可被 read 读回", E),
    "Q.term.same": ("knowledge-write 写正文，library-design 写库条目", E),
    "Q.term.unit": ("大小为字节", E),
    "Q.act.post": ("{ok, path, scope} + 写盘 effects", E),
    "Q.act.hidden": ("建目录、写文件、刷新索引", E),
    "Q.act.order": ("scope 解析 → save → apply", E),
    "Q.bound.input": ("scope/title/text 必填", E),
    "Q.bound.list": ("一次一篇", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, path, scope}", E),
    "Q.data.empty": ("空正文也落一篇空文档", E),
    "Q.data.encoding": ("UTF-8", E),
    "Q.default.silent": ("scope 缺省 public", E),
    "Q.default.conflict": ("无第二处默认", E),
    "Q.fail.codes": ("bad_scope 400、bad_title 400", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("岗位沉淀知识、手工 API", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("knowledge 模块 owner", E),
    "Q.life.retire": ("并入 artifacts 写入时删除", E),
    "Q.compat.rename": ("改名断沉淀链，不兼容", E),
    "Q.consist.name": ("id knowledge-write ↔ knowledge.save", E),
}

DESIGN = {
    "Q.term.judge": ("设计成功 = 新条目通过引用校验并写进对应 kind 的库文件", E),
    "Q.term.same": ("design 造条目，check 只校验不改档", E),
    "Q.term.unit": ("无计数单位", E),
    "Q.act.post": ("新条目 + 写盘 effects", E),
    "Q.act.hidden": ("写库文件；可能新增提示词模板", E),
    "Q.act.order": ("读 seed/用户库 → get 取基底 → design 造条目 → save_record → 写盘", E),
    "Q.bound.input": ("kind 与 id 必填；条目项按 kind 校验", E),
    "Q.bound.list": ("一次一条", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{item, path, effects}", E),
    "Q.data.empty": ("缺 kind/id → 400", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("模板项缺省取 kind 的基底", E),
    "Q.default.conflict": ("用户库覆盖种子库", E),
    "Q.fail.codes": ("bad_kind 400、bad_entry 400、conflict 409", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("资产页新建、拆解登记", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("library 模块 owner", E),
    "Q.life.retire": ("design 并入通用库编辑时删除", E),
    "Q.compat.rename": ("改名断新建入口，不兼容", E),
    "Q.consist.name": ("id library-design ↔ library.design + save_record", E),
}

TODO = {
    "Q.term.judge": ("写入成功 = 清单条目按操作增删改后写回会话记录", E),
    "Q.term.same": ("todo-write 改清单，todo-context 只读成形", E),
    "Q.term.unit": ("条目序位为整数", E),
    "Q.act.post": ("{ok, todos, effects:[写会话档]}", E),
    "Q.act.hidden": ("写会话记录的 todos 项", E),
    "Q.act.order": ("config → record_path → 读档 → todos.apply → 写盘", E),
    "Q.bound.input": ("id 与 ops 必填；ops 每项带 action/index/text", E),
    "Q.bound.list": ("一次可带多条操作，按序应用", E),
    "Q.bound.sort": ("保持清单原序，新增追加末尾", E),
    "Q.data.shape": ("{ok, todos:[{text,done,id}]}", E),
    "Q.data.empty": ("空 ops 视为无变更", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("done 缺省 false", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("not_found 404、bad_op 400", E),
    "Q.fail.silent": ("越界 index 跳过该条并继续", E),
    "Q.trig.entry": ("岗位工具 todo_write", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("todos 模块 owner", E),
    "Q.life.retire": ("清单并入任务项时删除", E),
    "Q.compat.rename": ("改名断工具，不兼容", E),
    "Q.consist.name": ("id todo-write ↔ todos.apply", E),
}

OVERRIDE = {
    "Q.term.judge": ("切换成功 = 项目覆盖层里该岗位/技能的禁用标记翻转", E),
    "Q.term.same": ("override 是项目级启停，库里的 enabled 是全局", E),
    "Q.term.unit": ("无计数单位", E),
    "Q.act.post": ("改后的项目视图 + 写盘 effects", E),
    "Q.act.hidden": ("写项目档 overrides", E),
    "Q.act.order": ("读项目档 → toggle → 写盘", E),
    "Q.bound.input": ("project/kind/id 必填；action 为 disable/enable", E),
    "Q.bound.list": ("一次一项", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, overrides}", E),
    "Q.data.empty": ("项目不存在 → not_found 404", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("无默认 action", E),
    "Q.default.conflict": ("项目覆盖层优先于库内全局状态", E),
    "Q.fail.codes": ("not_found 404、bad_action 400", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("项目详情页岗位/技能启停", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("projects 模块 owner", E),
    "Q.life.retire": ("启停并入库内全局开关时删除", E),
    "Q.compat.rename": ("改名断启停按钮，不兼容", E),
    "Q.consist.name": ("id project-override-toggle ↔ projects.toggle", E),
}

def logtail(path):
    return {
        "Q.log.body": ("无独立日志行：落盘的文件本身即留档", E),
        "Q.log.maxlen": ("无单条长度上限", E),
        "Q.log.rotate": ("无轮转", E),
        "Q.log.sensitive": ("不脱敏：存原文", E),
        "Q.log.level": ("无级别", E),
        "Q.log.fields": ("条目含 path/at/归属", E),
        "Q.log.place": (path, E),
    }


for name, base, path in [
    ("artifacts-write", ART, "artifacts/<scope>/<rel>"),
    ("knowledge-write", KNOW, "agent/knowledge/<scope>/<title>.md"),
    ("library-design", DESIGN, "agent/library/<kind>.yaml"),
    ("todo-write", TODO, "agent/logs/s/<id>.yaml"),
    ("project-override-toggle", OVERRIDE, "agent/projects/<name>/project.yaml"),
]:
    ans = dict(base)
    ans.update(tail(path))
    ans.update(logtail(path))
    print(name, apply(name, ans))
