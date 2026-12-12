# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_w3.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""写面 W3：react-run / ops-record / skill 三件 / decompose 四件。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402
from _wt import tail  # noqa: E402

E = "expect:1"

REACT = {
    "Q.term.judge": ("一轮成功 = 模型按工具循环推进到给出最终结果", E),
    "Q.term.same": ("react 是模型循环，session-run 是它的外层收尾", E),
    "Q.term.unit": ("步数为整数；token 为整数", E),
    "Q.act.post": ("{result:{text,steps,usage}} 形态的最终结果", E),
    "Q.act.hidden": ("调上游模型、压缩上下文；不直接写盘", E),
    "Q.act.order": ("读会话 → 组装提示词与工具 → 循环 → 压缩 → 汇总结果", E),
    "Q.bound.input": ("id 必填；max_steps 缺省取配置", E),
    "Q.bound.list": ("工具调用按步累加，超上限即收束", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{text, steps, usage:{in,out}}", E),
    "Q.data.empty": ("模型无输出 → text 空串", E),
    "Q.data.encoding": ("UTF-8", E),
    "Q.default.silent": ("温度/top_p 缺省取配置", E),
    "Q.default.conflict": ("会话 meta 覆盖全局配置", E),
    "Q.fail.codes": ("upstream_error 502、step_limit 409", E),
    "Q.fail.silent": ("单次工具失败作为观察回灌模型，不中断", E),
    "Q.trig.entry": ("session-run 内部调用", E),
    "Q.auth.who": ("内部调用", E),
    "Q.life.owner": ("react 模块 owner", E),
    "Q.life.retire": ("模型循环并入 session-run 时删除", E),
    "Q.compat.rename": ("改名断会话驱动，不兼容", E),
    "Q.consist.name": ("id react-run ↔ react.run + react.result", E),
}

OPSREC = {
    "Q.term.judge": ("记录成功 = 事件以 jsonl 行追加进运行记录文件并入库索引", E),
    "Q.term.same": ("ops-record 记运行事件，ops-logs 读它", E),
    "Q.term.unit": ("耗时毫秒；时间 ISO8601", E),
    "Q.act.post": ("{ok, line, path}", E),
    "Q.act.hidden": ("追加一行 jsonl、写日志索引", E),
    "Q.act.order": ("clock.now → ops.record → json_encode → log_line → append_text → logs.record", E),
    "Q.bound.input": ("event 必填；detail/level 可选", E),
    "Q.bound.list": ("一次一行", E),
    "Q.bound.sort": ("追加到末尾，天然时间序", E),
    "Q.data.shape": ("{ts,level,event,detail,demand} 单行 JSON", E),
    "Q.data.empty": ("无 detail 时该键缺省", E),
    "Q.data.encoding": ("UTF-8，一行一 JSON，换行分隔", E),
    "Q.default.silent": ("level 缺省 info", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("无自有错误码；写失败上抛", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("每次需求执行后自动记录", E),
    "Q.auth.who": ("内部调用", E),
    "Q.life.owner": ("ops 模块 owner", E),
    "Q.life.retire": ("并入 trace 事件流时删除", E),
    "Q.compat.rename": ("改名断日志页，不兼容", E),
    "Q.consist.name": ("id ops-record ↔ ops.record + ops.log_line", E),
    "Q.log.index": ("一对多：正文一行一事件，清单每次写都登记一条 kind=event；不一致不自动修复", E),
}

SK_DISABLE = {
    "Q.term.judge": ("禁用成功 = 技能条目 enabled=false 并写回库文件", E),
    "Q.term.same": ("disable/enable 同一函数两个方向", E),
    "Q.term.unit": ("无计数单位", E),
    "Q.act.post": ("{ok, skill:{id,enabled:false}} + 写盘", E),
    "Q.act.hidden": ("写库文件", E),
    "Q.act.order": ("读库 → get → skill_status → save_record → 写盘", E),
    "Q.bound.input": ("id 必填", E),
    "Q.bound.list": ("一次一个技能", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, skill}", E),
    "Q.data.empty": ("技能不存在 → not_found 404", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("无默认", E),
    "Q.default.conflict": ("项目覆盖层可反过来启停", E),
    "Q.fail.codes": ("not_found 404", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("技能页启停", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("library 模块 owner", E),
    "Q.life.retire": ("并入 override 时删除", E),
    "Q.compat.rename": ("改名断启停，不兼容", E),
    "Q.consist.name": ("id skill-disable ↔ library.skill_status", E),
}

SK_ENABLE = dict(SK_DISABLE)
SK_ENABLE.update({
    "Q.term.judge": ("启用成功 = 技能条目 enabled=true 并写回库文件", E),
    "Q.act.post": ("{ok, skill:{id,enabled:true}} + 写盘", E),
    "Q.consist.name": ("id skill-enable ↔ library.skill_status", E),
})

SK_UNINSTALL = {
    "Q.term.judge": ("卸载成功 = 技能包目录与库条目、引用一并移除", E),
    "Q.term.same": ("uninstall 删资产；disable 只停用", E),
    "Q.term.unit": ("无计数单位", E),
    "Q.act.post": ("{ok, removed:[路径], refs_cleared:[...]}", E),
    "Q.act.hidden": ("删包目录、清库条目与岗位/流程引用", E),
    "Q.act.order": ("读库 → 查引用 → 清引用 → 删条目 → 删目录", E),
    "Q.bound.input": ("id 必填", E),
    "Q.bound.list": ("一次一个技能", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, removed, refs_cleared}", E),
    "Q.data.empty": ("不存在 → not_found 404", E),
    "Q.data.encoding": ("UTF-8", E),
    "Q.default.silent": ("仍有引用时默认拒删", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("not_found 404、in_use 409", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("技能页卸载", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("library 模块 owner", E),
    "Q.life.retire": ("拆解登记改为可覆盖升级时删除", E),
    "Q.compat.rename": ("改名断卸载，不兼容", E),
    "Q.consist.name": ("id skill-uninstall ↔ library.skill_uninstall", E),
}

DEC_DEPS = {
    "Q.term.judge": ("装依赖成功 = 清单里每个缺失依赖都装上或明确记录失败", E),
    "Q.term.same": ("deps 装依赖，install 装 Skill 包本体", E),
    "Q.term.unit": ("包数为整数", E),
    "Q.act.post": ("{ok, installed:[包], failed:[{name,error}]}", E),
    "Q.act.hidden": ("改运行环境（pip/npm 等）", E),
    "Q.act.order": ("读清单 → 逐个装 → 记录结果 → apply", E),
    "Q.bound.input": ("task 或 deps 列表必填", E),
    "Q.bound.list": ("按清单全量装，单条失败不中断", E),
    "Q.bound.sort": ("按清单顺序", E),
    "Q.data.shape": ("{ok, installed, failed}", E),
    "Q.data.empty": ("无缺失 → 空数组成功", E),
    "Q.data.encoding": ("UTF-8", E),
    "Q.default.silent": ("无清单时不装", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("无自有错误码：失败进 failed", E),
    "Q.fail.silent": ("单条失败继续装其余", E),
    "Q.trig.entry": ("拆解安装阶段", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("decompose 模块 owner", E),
    "Q.life.retire": ("依赖改由镜像预装时删除", E),
    "Q.compat.rename": ("改名断安装链，不兼容", E),
    "Q.consist.name": ("id decompose-deps ↔ decompose.deps_install", E),
}

DEC_INSPECT = {
    "Q.term.judge": ("检查成功 = 包内容扫描出岗位/工具/流程清单与风险项", E),
    "Q.term.same": ("inspect 只扫描，install 才落地", E),
    "Q.term.unit": ("条目数为整数", E),
    "Q.act.post": ("{items:[{kind,name}], risks:[], manifest}", E),
    "Q.act.hidden": ("读包、解压临时目录；不落库", E),
    "Q.act.order": ("读包文本 → inspect → 结果", E),
    "Q.bound.input": ("source 或 text 必填", E),
    "Q.bound.list": ("全量列出包内条目", E),
    "Q.bound.sort": ("按 kind 分组", E),
    "Q.data.shape": ("{items, risks, manifest}", E),
    "Q.data.empty": ("空包 → items 为空 + risk 标记", E),
    "Q.data.encoding": ("UTF-8；包内二进制跳过", E),
    "Q.default.silent": ("无许可证项按 unknown 记", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("bad_package 400", E),
    "Q.fail.silent": ("单文件解析失败跳过并记 risk", E),
    "Q.trig.entry": ("技能拆解页扫描", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("decompose 模块 owner", E),
    "Q.life.retire": ("扫描并入 install 预检时删除", E),
    "Q.compat.rename": ("改名断扫描，不兼容", E),
    "Q.consist.name": ("id decompose-inspect ↔ decompose.inspect", E),
}

DEC_INSTALL = {
    "Q.term.judge": ("安装成功 = 包内容解出并落到技能目录、依赖就绪", E),
    "Q.term.same": ("install 落盘，register 才写库条目", E),
    "Q.term.unit": ("文件数为整数", E),
    "Q.act.post": ("{ok, path, files} + 写盘 effects", E),
    "Q.act.hidden": ("解包写目录、装依赖", E),
    "Q.act.order": ("read_text → run 解包 → install 落盘 → apply", E),
    "Q.bound.input": ("task 或包文本必填", E),
    "Q.bound.list": ("一个包一次", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, path, files}", E),
    "Q.data.empty": ("空包 → bad_package 400", E),
    "Q.data.encoding": ("UTF-8 文本，二进制原样", E),
    "Q.default.silent": ("目标目录缺省按包名", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("bad_package 400、install_failed 500", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("拆解安装阶段", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("decompose 模块 owner", E),
    "Q.life.retire": ("改为直接从远端包运行时不落盘", E),
    "Q.compat.rename": ("改名断安装链，不兼容", E),
    "Q.consist.name": ("id decompose-install ↔ decompose.install", E),
}

DEC_REG = {
    "Q.term.judge": ("登记成功 = 岗位/工具/流程条目写进库并可被引用", E),
    "Q.term.same": ("register 写库，install 写文件", E),
    "Q.term.unit": ("条目数为整数", E),
    "Q.act.post": ("{ok, registered:{roles,tools,flows}} + 写盘", E),
    "Q.act.hidden": ("写库文件、写审计条目", E),
    "Q.act.order": ("read_text → run 解析 → register 写库 → apply", E),
    "Q.bound.input": ("task 与条目清单必填", E),
    "Q.bound.list": ("按解析结果全量登记", E),
    "Q.bound.sort": ("按 kind 分组", E),
    "Q.data.shape": ("{ok, registered}", E),
    "Q.data.empty": ("无条目 → 400", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("同名条目已存在时按覆盖处理", E),
    "Q.default.conflict": ("用户库覆盖种子库", E),
    "Q.fail.codes": ("bad_entry 400、conflict 409", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("拆解登记阶段", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("decompose 模块 owner", E),
    "Q.life.retire": ("登记并入 library-design 时删除", E),
    "Q.compat.rename": ("改名断登记链，不兼容", E),
    "Q.consist.name": ("id decompose-register ↔ decompose.register", E),
}


def logtail(path, extra=""):
    return {
        "Q.log.body": ("无独立日志行：该档本身即留档" + extra, E),
        "Q.log.maxlen": ("无单条长度上限", E),
        "Q.log.rotate": ("无轮转", E),
        "Q.log.sensitive": ("不脱敏：存原文", E),
        "Q.log.level": ("无级别", E),
        "Q.log.fields": ("条目含 at/action/归属", E),
        "Q.log.place": (path, E),
    }


for name, base, path, extra in [
    ("react-run", REACT, "不落盘：模型输出由 session-run 收尾写入", ""),
    ("ops-record", OPSREC, "agent/logs/ops-<day>.jsonl（追加行）", "，一行一事件"),
    ("skill-disable", SK_DISABLE, "agent/library/skills.yaml", ""),
    ("skill-enable", SK_ENABLE, "agent/library/skills.yaml", ""),
    ("skill-uninstall", SK_UNINSTALL, "agent/library/skills.yaml", ""),
    ("decompose-deps", DEC_DEPS, "agent/decompose/<task>.yaml", ""),
    ("decompose-inspect", DEC_INSPECT, "agent/decompose/<task>.yaml", ""),
    ("decompose-install", DEC_INSTALL, "agent/decompose/<task>.yaml", ""),
    ("decompose-register", DEC_REG, "agent/library/*.yaml", ""),
]:
    ans = dict(base)
    ans.update(tail(path))
    ans.update(logtail(path, extra))
    print(name, apply(name, ans))
