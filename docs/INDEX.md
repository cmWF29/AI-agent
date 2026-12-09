# 索引：AI 先读这里

> 由 `scripts/gen_docs.py` 生成（模块清单随代码变）；设计文档为手写，不覆盖。
> 读法：本页路由 → 模块设计文档（设计意图/不变量/失败语义/改动路径）→
> `docs/code/*.md` 按行号定位符号 → 只打开你要改的那几行源码。
> 直接通读源码是最后手段：镜像文档已给每个符号的行号，通读等于重复付费。

## 任务路由

| 你要做什么 | 先读 | 入口 | 硬约束 |
| --- | --- | --- | --- |
| 改一条业务行为 / 加一条需求 | docs/design/demand_engine.md | `demand_engine/data/demands/*.yaml` | 需求树只有 call/send/when/foreach；不要加语法 |
| 改状态机 / 冻结 / 流转 | docs/design/tickets.md | `agent/tickets/__init__.py` | 状态枚举与迁移只在状态机表里加，不在路由里 if/else |
| 改落盘 / 存储 / 锁 | docs/design/store.md | `agent_common/store/private/` | 写盘一律经 runtime.apply effect；store 只做原语 |
| 改执行 / 会话跑批 | docs/design/react.md、docs/design/sessions.md | `agent_common/react/、agent/sessions/` | 上下文与预算在 react 侧收敛；会话产物在 sessions 侧 |
| 改效果清单 / 回滚语义 | docs/design/runtime.md | `agent_common/runtime/private/_core.py` | atomic 失败即停；settle 必须是 effect 串末条 |
| 换模型供应商 / 调重试与解码 | docs/design/agent_common-llm.md | `agent_common/llm/` | 重试与超时只在这一层定；上层不许再叠 |
| 跑命令 / 改执行器 | docs/design/agent_common-exec.md | `agent_common/exec/private/_runner.py` | argv 直传，禁 shell；超时看护先于喂数据 |
| 加工具 / 改工具白名单 | docs/design/agent_common-tools.md | `agent_common/tools/__init__.py` | 工具描述是元数据；repo_read 只参数级白名单 |
| 云备份 / 同步 / 凭据档案 | docs/design/agent-cloud.md | `agent/cloud/` | ssh 参数拒元字符；Digest nc 必须递增 |
| 定时任务 / 补跑 | docs/design/agent-timer.md | `agent/timer/__init__.py` | claim→执行→settle→推进，失败不推进 next_at |
| 排查线上故障 | docs/INDEX.md 故障段 → 对应模块设计文档 | `docs/deploy-topology.md` | 先看失败语义，再按行号打开源码，不通读 |

## 模块表

| 模块 | 文件 | 设计文档 | 入口 |
| --- | --- | --- | --- |
| `agent/artifacts` | 5 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent/artifacts/private/__init__.py` |
| `agent/asr` | 6 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent/asr/private/__init__.py` |
| `agent/auth` | 5 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent/auth/private/__init__.py` |
| `agent/channel` | 5 | docs/design/agent-channel.md | `ai_new/modules/agent/channel/private/__init__.py` |
| `agent/cloud` | 12 | docs/design/agent-cloud.md | `ai_new/modules/agent/cloud/private/__init__.py` |
| `agent/decompose` | 5 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent/decompose/private/__init__.py` |
| `agent/health` | 4 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent/health/private/__init__.py` |
| `agent/knowledge` | 6 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent/knowledge/private/__init__.py` |
| `agent/library` | 9 | docs/design/agent-library.md | `ai_new/modules/agent/library/private/__init__.py` |
| `agent/logs` | 5 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent/logs/private/__init__.py` |
| `agent/nodes` | 5 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent/nodes/private/__init__.py` |
| `agent/projects` | 6 | docs/design/agent-projects.md | `ai_new/modules/agent/projects/private/__init__.py` |
| `agent/sandbox` | 5 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent/sandbox/private/__init__.py` |
| `agent/secretary` | 5 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent/secretary/private/__init__.py` |
| `agent/sessions` | 9 | docs/design/agent-sessions.md | `ai_new/modules/agent/sessions/private/__init__.py` |
| `agent/tickets` | 5 | docs/design/agent-tickets.md | `ai_new/modules/agent/tickets/private/__init__.py` |
| `agent/timer` | 5 | docs/design/agent-timer.md | `ai_new/modules/agent/timer/private/__init__.py` |
| `agent/todos` | 4 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent/todos/__init__.py` |
| `agent/web` | 14 | docs/design/agent-web.md | `ai_new/modules/agent/web/private/__init__.py` |
| `agent_common/api` | 15 | docs/design/agent_common-api.md | `ai_new/modules/agent_common/api/private/__init__.py` |
| `agent_common/archive` | 10 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_common/archive/__init__.py` |
| `agent_common/boot` | 6 | docs/design/agent_common-boot.md | `ai_new/modules/agent_common/boot/private/__init__.py` |
| `agent_common/clock` | 4 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_common/clock/private/__init__.py` |
| `agent_common/codec` | 3 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_common/codec/__init__.py` |
| `agent_common/config` | 6 | docs/design/agent_common-config.md | `ai_new/modules/agent_common/config/private/__init__.py` |
| `agent_common/demand_engine` | 213 | docs/design/agent_common-demand_engine.md | `ai_new/modules/agent_common/demand_engine/__init__.py` |
| `agent_common/exec` | 4 | docs/design/agent_common-exec.md | `ai_new/modules/agent_common/exec/private/__init__.py` |
| `agent_common/graph` | 4 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_common/graph/private/__init__.py` |
| `agent_common/hooks` | 4 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_common/hooks/private/__init__.py` |
| `agent_common/host` | 4 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_common/host/__init__.py` |
| `agent_common/http` | 3 | docs/design/agent_common-http.md | `ai_new/modules/agent_common/http/private/__init__.py` |
| `agent_common/llm` | 4 | docs/design/agent_common-llm.md | `ai_new/modules/agent_common/llm/private/__init__.py` |
| `agent_common/memory` | 4 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_common/memory/private/__init__.py` |
| `agent_common/net` | 3 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_common/net/__init__.py` |
| `agent_common/ops` | 4 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_common/ops/private/__init__.py` |
| `agent_common/plat` | 7 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_common/plat/private/__init__.py` |
| `agent_common/react` | 5 | docs/design/agent_common-react.md | `ai_new/modules/agent_common/react/private/__init__.py` |
| `agent_common/runtime` | 4 | docs/design/agent_common-runtime.md | `ai_new/modules/agent_common/runtime/private/__init__.py` |
| `agent_common/scope` | 3 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_common/scope/__init__.py` |
| `agent_common/store` | 12 | docs/design/agent_common-store.md | `ai_new/modules/agent_common/store/private/__init__.py` |
| `agent_common/tools` | 7 | docs/design/agent_common-tools.md | `ai_new/modules/agent_common/tools/private/__init__.py` |
| `agent_common/trace` | 3 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_common/trace/__init__.py` |
| `agent_test/__init__.py` | 1 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_test/__init__.py` |
| `agent_test/data` | 1 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_test/data/checks.yaml` |
| `agent_test/private` | 123 | ❌ 缺（按 docs/design/README.md 模板补） | `ai_new/modules/agent_test/private/_fixtures.py` |

## 故障段

- 服务起不来：`docs/design/store.md`（权限/数据根）→ `docs/design/api.md`（准入表缺失会 503）。
- 消息丢了/重复：`docs/design/channel.md`（settle 位置）→ `docs/design/runtime.md`（atomic）。
- 会话卡住/空转：`docs/design/react.md`（循环与预算）→ `docs/design/sessions.md`。
- 工单不动：`docs/design/tickets.md`（冻结位与在途判定）。
