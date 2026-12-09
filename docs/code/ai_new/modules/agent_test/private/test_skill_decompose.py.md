---
source: ai_new/modules/agent_test/private/test_skill_decompose.py
hash: 49944fafd264bed10e09e73dedbbbd0eb47a77fa9f369716b7ba067122ed2e4b
symbols:
- _sample
- _draft
- _bundle
- _fake_react
- _fake_exec
- setUpClass
- tearDownClass
- _lib
- _positions
- _apply
- test_normal_decompose_registers_and_is_referenceable
- test_missing_deps_blocks_registration
- test_illegal_bundle_rejected_with_code
- test_idempotent_rerun_keeps_product_count
- test_status_lists_tasks_products_and_audit
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_skill_decompose.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

skill 拆解扩展验收：安全读包、环境 / 依赖预检阻断、登记守卫、项目引用与幂等重跑。

## 符号

### `_sample`（function）— 源码第 24 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:24`

### `_draft`（function）— 源码第 28 行
- 职责: 模型返回成形草稿：岗位 + 流程节点 / 边 + 一个新工具。
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:28`

### `_bundle`（function）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:41`

### `_fake_react`（function）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:53`

### `_fake_exec`（function）— 源码第 62 行
- 职责: 打桩进程通道：隔离安装假装成功，不起真实 pip、不碰外壳。
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:62`

### `setUpClass`（method）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:69`

### `tearDownClass`（method）— 源码第 85 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:85`

### `_lib`（method）— 源码第 96 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:96`

### `_positions`（method）— 源码第 100 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:100`

### `_apply`（method）— 源码第 104 行
- 职责: 能力产 effect，需求 runtime.apply 落地；用例直调能力时手动补这一跳。
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:104`

### `test_normal_decompose_registers_and_is_referenceable`（method）— 源码第 110 行
- 职责: 正常包：预检 → 隔离装依赖 → 登记；岗位 / 工具 / 流程入库，可被项目引用并启停。
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:110`

### `test_missing_deps_blocks_registration`（method）— 源码第 169 行
- 职责: 缺依赖：预检进入阻断态，不登记任何岗位 / 工具 / 流程。
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:169`

### `test_illegal_bundle_rejected_with_code`（method）— 源码第 191 行
- 职责: 非法包：穿越 / 绝对路径 / 符号链接逃逸 / 脚本类型 / 非法包名一律拒绝并给错误码。
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:191`

### `test_idempotent_rerun_keeps_product_count`（method）— 源码第 227 行
- 职责: 同包同版本重跑：第二次登记复用既有产物，岗位 / 工具 / 流程数量不变。
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:227`

### `test_status_lists_tasks_products_and_audit`（method）— 源码第 272 行
- 职责: 台账只读：任务状态、产物引用、审计条目可一次取回。
- 位置: `ai_new/modules/agent_test/private/test_skill_decompose.py:272`
