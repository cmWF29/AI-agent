# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_chat2.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""web-chat-reply / message-wire 的 answers 块。"""
import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402

R = "test:test_channel_routes.py::"
W = "test:test_sess_proj_routes.py::"

web = {
    "Q.term.judge": ("只回复用户消息：event.data.role == 'user'，否则 {ok:true, skipped:true}", R + "test_non_user_role_skipped"),
    "Q.term.same": ("channel 同 channel-post 的频道 id；role 语义同会话消息（user/assistant/system）", R + "test_assistant_reply_posted"),
    "Q.term.unit": ("无时间量；历史窗口由 channel.default_limit / max_limit 决定（int 条）", R + "test_read_tail_defaults_from_config"),
    "Q.act.post": ("同频道追加一条 rec：role=assistant 且 content=模型回复；失败时 role=system 且文案为模板 llm_failed", R + "test_assistant_reply_posted"),
    "Q.act.hidden": ("1 次 read_tail + 1 次 llm-chat 调用 + 1 次 channel.post（append_text+logs 清单）；均由 runtime.apply 落地", R + "test_assistant_reply_posted"),
    "Q.act.pre": ("role != user → 跳过（不读历史、不调模型、不写盘）", R + "test_non_user_role_skipped"),
    "Q.act.order": ("read_tail → 追加上下文 → llm-chat → post；顺序必须，post 依赖 answer", R + "test_assistant_reply_posted"),
    "Q.bound.input": ("channel/role/content 来自事件 data；缺 content → 空串；不校验类型", "expect:1"),
    "Q.bound.list": ("单条回复，不适用；历史窗口 ≤ channel.max_limit 条", R + "test_read_tail_honours_explicit_limits"),
    "Q.bound.sort": ("不适用：只回一条", "expect:1"),
    "Q.bound.time": ("本需求不设超时；LLM 超时由 llm-chat 决定", "expect:1"),
    "Q.bound.size": ("不截断回复；长度受上游模型限制", "expect:1"),
    "Q.data.shape": ("写回的是 channel.post 的 rec（id/seq/channel/role/content）；事件链不直接返回给前端", R + "test_assistant_reply_posted"),
    "Q.data.empty": ("模型 ok 但 content 空 → 追加一条空 assistant 消息", R + "test_llm_failure_becomes_system_message"),
    "Q.data.encoding": ("UTF-8；失败文案取自 channel/data/messages.yaml 的 llm_failed 模板（{error} 占位）", R + "test_llm_failure_becomes_system_message"),
    "Q.default.silent": ("role 缺失 → 不等于 user，按跳过处理；content 缺失 → 空串", R + "test_non_user_role_skipped"),
    "Q.default.conflict": ("无自有配置；历史窗口默认取 channel.default_limit（config）", R + "test_read_tail_defaults_from_config"),
    "Q.fail.codes": ("无自有码；模型 ok:false → 转 system 文案；llm 异常上抛为事件失败", R + "test_llm_failure_becomes_system_message"),
    "Q.fail.partial": ("用户消息已由 channel-post 落盘；回复失败只影响本轮回复，不回滚用户消息", R + "test_llm_failure_becomes_system_message"),
    "Q.fail.compensate": ("不回滚：失败以 system 消息可见；无补偿动作", R + "test_llm_failure_becomes_system_message"),
    "Q.fail.retry": ("无自动重试；事件重放会再回复一次（无幂等键）", "expect:1"),
    "Q.fail.silent": ("模型失败静默降级为 system 消息（可见，不抛）；其余异常不吞", R + "test_llm_failure_becomes_system_message"),
    "Q.conc.lock": ("无锁：同频道并发事件交错追加，seq 可能重号", "expect:1"),
    "Q.idem.key": ("无幂等键：同一事件重放 = 再回复一次", "expect:1"),
    "Q.crash.reenter": ("无重入：事件已消费即丢；重启不会补回复", "expect:1"),
    "Q.crash.half": ("append 原子改名，不留半截；无临时残留（除 *.tmp 崩溃残留）", "expect:1"),
    "Q.trig.entry": ("事件 channel.posted（setup 里 defer=true 的通知型钩子）", R + "test_assistant_reply_posted"),
    "Q.trig.freq": ("每条用户消息触发一次；无周期", "expect:1"),
    "Q.auth.who": ("internal 事件链：不注册 HTTP 路由，外部不可直接调", "expect:1"),
    "Q.scope.owner": ("按频道 id 归属；不校验项目/工单", "expect:1"),
    "Q.life.owner": ("channel 模块 owner；坏了表现为网页消息没人回", "expect:1"),
    "Q.life.retire": ("当 llm-chat 直接接管频道回复时删；引用：channel.posted 事件、视图聊天流", "expect:1"),
    "Q.obs.metric": ("无指标", "expect:1"),
    "Q.obs.log": ("不写日志正文；回复作为频道行落盘，logs 清单条目由 channel.post 登记", R + "test_assistant_reply_posted"),
    "Q.log.fail": ("append 失败 → 事件失败；无重试、无队列", "expect:1"),
    "Q.compat.rename": ("改事件名/路由名会断 web 页；不保留旧名", "expect:1"),
    "Q.consist.name": ("id web-chat-reply ↔ 事件 channel.posted ↔ 路由 channel.reply，一致", "expect:1"),
    "Q.perf.cost": ("每条消息：1 次全文件读 + 1 次 LLM 调用 + 1 次全文件重写", "expect:1"),
    "Q.perf.scale": ("先坏在 LLM 时延与整文件重写（行数 ×10 → 写耗时 ×10）", "expect:1"),
    "Q.rel.share": ("与 channel-post 写同一份频道文件，seq 口径一致；llm-chat 编排与 session-run 同一条链", "expect:1"),
    "Q.put.path": ("logs.paths.channel 模板 channels/{id}.jsonl（回复写回同频道）", R + "test_assistant_reply_posted"),
    "Q.put.mkdir": ("是：append_text_atomic 内 parents=True", "expect:1"),
    "Q.put.format": ("jsonl：单行 JSON", "expect:1"),
    "Q.put.encoding": ("UTF-8 无 BOM", "expect:1"),
    "Q.put.compress": ("无压缩", "expect:1"),
    "Q.put.newline": ("LF（0x0A）", "expect:1"),
    "Q.put.trailing": ("是：每条消息末尾补一个 LF", "expect:1"),
    "Q.put.order": ("稳定：id,seq,channel,role,content,ts,meta", "expect:1"),
    "Q.put.pretty": ("否：单行", "expect:1"),
    "Q.put.granularity": ("追加", "expect:1"),
    "Q.put.sep": ("换行分隔；单条无长度上限", "expect:1"),
    "Q.put.atomic": ("是：mkstemp + os.replace", "expect:1"),
    "Q.put.fsync": ("否：无 fsync", "expect:1"),
    "Q.put.half": ("不允许：原子改名", "expect:1"),
    "Q.put.max": ("无上限", "expect:1"),
    "Q.put.over": ("不适用：无上限判定", "expect:1"),
    "Q.put.cleaner": ("无人清理", "expect:1"),
    "Q.log.body": ("单行 JSON（jsonl）：{id,seq,channel,role,content,ts,meta}", R + "test_assistant_reply_posted"),
    "Q.log.maxlen": ("无上限：回复整段落盘，不截断", "expect:1"),
    "Q.log.rotate": ("无轮转；archive-gc 未声明覆盖 channel 面 → 记 gaps", "expect:1"),
    "Q.log.sensitive": ("不脱敏：频道存模型回复原文", "expect:1"),
    "Q.log.index": ("一对多：每条消息一行，清单每消息 1 条 kind=channel；无自动修复", R + "test_assistant_reply_posted"),
    "Q.log.level": ("无级别", "expect:1"),
    "Q.log.fields": ("必含 id/seq/channel/role/content/ts；meta 缺省 {}", "expect:1"),
    "Q.log.place": ("agent/logs 下 channels/{id}.jsonl；目录由 append_text 创建", "expect:1"),
}

message_wire = {
    "Q.term.judge": ("报文原文 = messages[seq].wire 及其 ref 指向的旁路文件；seq = 会话 messages 的原始索引（0 起）", "expect:1"),
    "Q.term.same": ("wire 的 ref 是旁路文件路径；wire 本体是请求/响应摘要（url/headers/body）", "expect:1"),
    "Q.term.unit": ("seq: int 索引（0 起）；无时间单位", "expect:1"),
    "Q.act.post": ("{ok:true, session, seq, role, at, wire:{...}}；ref 可读时返回旁路原文，读不到退回指针摘要", "expect:1"),
    "Q.act.hidden": ("无副作用：只读会话记录与旁路文件", "expect:1"),
    "Q.act.order": ("record_path → store.read → wire_at → wire_load；必须按序（后者吃前者）", "expect:1"),
    "Q.bound.input": ("session 必填（缺 → 路径为空读不到，返回 not_found/no_wire）；seq 必须 int，非法 → seq=-1 → not_found 404", "expect:1"),
    "Q.bound.list": ("不适用：取单条", "expect:1"),
    "Q.bound.sort": ("不适用：按 seq 精确取", "expect:1"),
    "Q.data.shape": ("{ok:bool, session:str, seq:int, role:str, at:str, wire:{url,headers,body,...}}；前端展开报文依赖 wire", "expect:1"),
    "Q.data.empty": ("取不到 → {ok:false, code:not_found|no_wire, status:404, error:<模板文案>}；不是 null", "expect:1"),
    "Q.data.encoding": ("UTF-8；旁路文件按行 json_decode，首条 id 命中即返回", "expect:1"),
    "Q.default.silent": ("tpl 缺失 → error 为空串；wire 无 ref → 原样返回摘要", "expect:1"),
    "Q.default.conflict": ("无 config 参与", "expect:1"),
    "Q.fail.codes": ("not_found（seq 越界/会话不存在，404）、no_wire（该消息无 wire.url，404）；均带前端文案", "expect:1"),
    "Q.fail.silent": ("旁路文件不可读或解析失败 → 退回指针摘要，不报错（views 不炸）；其余不吞", "expect:1"),
    "Q.trig.entry": ("手工 API / 前端展开报文；callable:true，无定时器无事件", "expect:1"),
    "Q.auth.who": ("对外 API（callable）；HTTP token 层鉴权；越权 401", "expect:1"),
    "Q.life.owner": ("sessions 模块 owner；坏了表现为报文展开空白", "expect:1"),
    "Q.life.retire": ("当群聊视图不再携带 wire 指针时删；引用：视图报文展开", "expect:1"),
    "Q.compat.rename": ("改路由名会断前端展开；不保留旧名", "expect:1"),
    "Q.consist.name": ("id message-wire ↔ 调用 sessions.wire_at/wire_load ↔ 落点 s/{id}.yaml，一致", "expect:1"),
}

apply("web-chat-reply", web)
apply("message-wire", message_wire)
