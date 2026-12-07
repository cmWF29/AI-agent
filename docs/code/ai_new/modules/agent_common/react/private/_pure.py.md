---
source: ai_new/modules/agent_common/react/private/_pure.py
hash: a818d4d63620ad4a511e5802303c6f36c46f89af00bbc69556b3c4efee1a2bad
symbols:
- schema
- stage_schema
- schemas
- assistant
- wire_pointer
- toolnames
- args
- toolmsg
- step
- acc_usage
- result
- summary_msg
- context_view
- compact_view
- _sig
- _merge_tail
- _keep_appended
- checkpoint
- classify_tool
- strip_fence
- extract_json
- _textify
- _questions
- parse_final
- _verdict
- summarize
- attach_protocol
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

ReAct 纯函数：把响应切成消息、把工具定义切成模型能吃的形状。循环在 react-run 需求里。

## 符号

### `schema`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `stage_schema`（function）
- 职责: 阶段迁移工具：只在模型确实想换阶段时调用；能否迁移由状态机校验，不负责结束轮次。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `schemas`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `assistant`（function）
- 职责: 助手消息成形：正文 + 工具调用 + 时刻；带了上游网络报文就一并挂上，方便回查原文。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `wire_pointer`（function）
- 职责: 报文指针：正文落独立 wire 文件，会话消息只留定位与摘要。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `toolnames`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `args`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `toolmsg`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `step`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `acc_usage`（function）
- 职责: 用量账目累加：acc + add → 新账目；add 为空原样返回 acc。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `result`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `summary_msg`（function）
- 职责: 滚动摘要消息成形：role 留 assistant 供上游识别，kind 标记摘要只供展示/治理。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `context_view`（function）
- 职责: 构造发往上游的上下文视图。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `compact_view`（function）
- 职责: 轮内压缩视图：system 原样 + LLM 产出的 state + 最后一条 user + 最近工具轮次。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_sig`（function）
- 职责: 消息同一条判据：只比角色与正文，时间/序号变化不算另起一条。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_merge_tail`（function）
- 职责: 把「快照尾部有、本轮消息里丢了」的条目按原位补回去。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_keep_appended`（function）
- 职责: 检查点写盘前保住「本轮快照之后才追加的人类消息」。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `checkpoint`（function）
- 职责: 轮内检查点成形：在会话快照上覆盖本轮累积消息/摘要/步数与时间，供中间落盘。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `classify_tool`（function）
- 职责: 工具输出分级：按字符数判定是否超限需落盘只回路径。纯计算，不碰盘。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `strip_fence`（function）
- 职责: 剥掉模型常见的 ```json 代码围栏，留出可解析正文；纯字符串处理，不解析 JSON。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `extract_json`（function）
- 职责: 从夹带前后解释文字的正文里截取首个 { 到末个 } 的 JSON 区间；无括号则原样返回。纯字符串处理。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_textify`（function）
- 职责: 收口字段定型为字符串：None 为空，其余类型转文本；不做结构化序列化（归 codec）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_questions`（function）
- 职责: 澄清问题卡片定型：只收可被界面直接渲染的问题与选项。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `parse_final`（function）
- 职责: 拆分收口步的结构化输出：reply 进气泡，summary 存滚动摘要。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_verdict`（function）
- 职责: 验收结论只认三态白名单：模型写“通过/accepted（正文）”一律不当结构化结论。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `summarize`（function）
- 职责: 滚动摘要收口：模型给了就听模型的，没给就把本轮工具往返压成一段系统兜底。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `attach_protocol`（function）
- 职责: 把收口输出协议约定追加到首条 system 消息；无 system 或无协议文本则原样返回。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
