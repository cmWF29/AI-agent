# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_session3.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""sessions 批次答案源（第三批 3 条）：role-session-members/message/open。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402

E = "expect:1"


def tail(path, over=None):
    d = {
        "Q.act.pre": ("前提是会话档已存在；文件缺失按空记录处理", E),
        "Q.bound.time": ("无超时参数", E),
        "Q.bound.size": ("无消息条数上限，answers 只留前 8 条", E),
        "Q.fail.partial": ("写与派发分两步，写成功派发失败会留下未跑的消息", E),
        "Q.fail.compensate": ("无补偿：失败不回滚已追加的消息", E),
        "Q.fail.retry": ("无自动重试；重发即重复追加", E),
        "Q.conc.lock": ("无会话级互斥：并发写同档由后写者覆盖", E),
        "Q.idem.key": ("无幂等键：同 text 重发就是两条消息", E),
        "Q.crash.reenter": ("崩溃后重发会再追加；已写消息不丢", E),
        "Q.crash.half": ("主档不会半截（原子替换）；不 fsync，掉电可能丢最后一次", E),
        "Q.trig.freq": ("每次交互一次，无节流", E),
        "Q.scope.owner": ("写入范围限本会话记录", E),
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


def logtail(path):
    return {
        "Q.log.body": ("无独立日志行：会话记录本身即日志", E),
        "Q.log.maxlen": ("无单条长度上限", E),
        "Q.log.rotate": ("无轮转；容量由 sessions.archive 归档", E),
        "Q.log.sensitive": ("不脱敏：存用户原文", E),
        "Q.log.level": ("无级别：消息即正文", E),
        "Q.log.fields": ("必含 role/content/at/kind", E),
        "Q.log.place": (path, E),
    }


MEMBERS = {
    "Q.term.judge": ("成员 = 固定两项：真人 + 本会话岗位", E),
    "Q.term.same": ("成员里的 role 与会话记录 role 同一身份，只是展示层多一个中文称呼", E),
    "Q.term.unit": ("无计数单位", E),
    "Q.act.post": ("{items:[{role,display,status}]}，恒两项", E),
    "Q.act.hidden": ("只读：不写盘", E),
    "Q.act.order": ("读词表 → 读岗位库 → library.get → sessions.members", E),
    "Q.bound.input": ("role 必填；缺省则岗位项 display 退化为空串", E),
    "Q.bound.list": ("固定两项，不随会话数增长", E),
    "Q.bound.sort": ("固定顺序：真人在前、岗位在后", E),
    "Q.data.shape": ("items 每项三个键 role/display/status；status 恒 active", E),
    "Q.data.empty": ("岗位查不到 → display 回落 role 原值，仍给两项", E),
    "Q.data.encoding": ("UTF-8", E),
    "Q.default.silent": ("词表缺 member_user 时 display 为空串", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("无自有错误码；读失败上抛", E),
    "Q.fail.silent": ("词表缺失静默空串", E),
    "Q.trig.entry": ("群聊头部成员条", E),
    "Q.auth.who": ("对外 API；HTTP 需 token，缺 token 401", E),
    "Q.life.owner": ("sessions 模块 owner", E),
    "Q.life.retire": ("群聊改为按工单列成员时删除", E),
    "Q.compat.rename": ("改键断成员条，不兼容", E),
    "Q.consist.name": ("id role-session-members ↔ sessions.members", E),
}

MESSAGE = {
    "Q.term.judge": ("发送成功 = human 消息追加进记录并派发 session-run", E),
    "Q.term.same": ("与 session-send 追加同一份 messages，只是入口走配置者对话", E),
    "Q.term.unit": ("at 为 ISO8601 字符串", E),
    "Q.act.post": ("{ok:true, id, effects:[写记录, dispatch session-run]}", E),
    "Q.act.hidden": ("写盘并派发驱动", E),
    "Q.act.order": ("sessions.talk 先于 runtime.apply：先成形副作用再提交", E),
    "Q.bound.input": ("id 与 text 都必填，缺任一即 400；qid/answers/stage 可选", E),
    "Q.bound.list": ("单条消息", E),
    "Q.bound.sort": ("追加到末尾", E),
    "Q.data.shape": ("ok/id/effects 三键", E),
    "Q.data.empty": ("text 空串被拒（400），不写空消息", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("qid/stage 缺省不写键；answers 缺省为空", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("bad_request 400（缺 id/空 text）、not_found 404（会话不存在）", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("配置者对话输入框", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("sessions 模块 owner", E),
    "Q.life.retire": ("前端改用 session-send 时删除", E),
    "Q.compat.rename": ("改名断配置者对话，不兼容", E),
    "Q.consist.name": ("id role-session-message ↔ sessions.talk + runtime.apply", E),
}

OPEN = {
    "Q.term.judge": ("打开成功 = 同 role+purpose 复用已有会话，否则走统一 spawn 新建", E),
    "Q.term.same": ("与 session-spawn 是同一造档函数，open 多了 purpose 长期键", E),
    "Q.term.unit": ("seq 为 kind 内序号", E),
    "Q.act.post": ("会话视图 + rec + reused 标记 + effects", E),
    "Q.act.hidden": ("新建时写盘并派发；复用时只读", E),
    "Q.act.order": ("ensure 的复用扫描必须先于 spawn", E),
    "Q.bound.input": ("role 与 meta.purpose 必填，缺任一即 400 bad_request", E),
    "Q.bound.list": ("一次一个会话", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("复用回执带 reused=true 与空 effects；新建回执带 effects", E),
    "Q.data.empty": ("没有任何匹配记录才新建", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("kind 缺省 role", E),
    "Q.default.conflict": ("purpose 只来自入参，无第二处默认", E),
    "Q.fail.codes": ("bad_request 400（缺 role/purpose）、role_disabled 403（项目禁用岗位）", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("配置面打开岗位会话", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("sessions 模块 owner", E),
    "Q.life.retire": ("配置面改走 session-spawn 时删除", E),
    "Q.compat.rename": ("改名断配置面，不兼容", E),
    "Q.consist.name": ("id role-session-open ↔ sessions.ensure（内部回落 spawn）", E),
}

for name, base, path in [
    ("role-session-members", MEMBERS, None),
    ("role-session-message", MESSAGE, "agent/logs/s/<id>.yaml"),
    ("role-session-open", OPEN, "agent/logs/s/<kind>-<seq>.yaml"),
]:
    merged = dict(base)
    if path:
        merged.update(tail(path))
        merged.update(logtail(path))
    print(name, apply(name, merged))
