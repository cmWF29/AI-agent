# http（agent_common/http）

## 职责边界

入站传输实现：TCP/Unix 监听、请求解析（含 body 上限）、路由分发、SSE 长流、连接与超时上限、
健康探针直连出口。不负责鉴权语义（api 闸）、不负责业务。

## 设计意图

**上限先于解析**：没有连接名额与请求超时，一个慢客户端就能把进程内存吃光（本项目的 OOM 事故
来源之一）。所以名额（信号量）与 `settimeout` 在读取 body 之前就生效，超限直接 503。

**`_make_handler` 是已知超级函数**（408 行 / 72 分支）：它同时承担解析、分发、SSE、错误编码。
拆分方向见 BACKLOG D 族；在拆之前，任何新分支都会让它更难拆——新需求优先走路由而不是加 if。

## 不变量

1. 任何 body 都必须受上限约束；超限断开并回 413/503，不读进内存。
2. 每个请求有超时；超时后连接关闭，不留给线程池回收。
3. SSE 只允许 `stream=True` 的路由；游标由路由返回，http 层不自行推算。
4. 错误必须编码成统一结构（code/status），不要把 Python traceback 直接回给客户端。
5. 空 body 的 GET 与非阻塞探针（`health.live`）不能被鉴权闸挡住（部署脚本依赖它判活）。

## 状态机与时序

accept → 名额 → 读请求（带超时）→ 鉴权 → 分发 → 回包/转 SSE → 释放名额。
时序要点：名额在 accept 之后立即占用，处理完必须释放（异常路径也要释放）。

## 失败与恢复

- 名额耗尽：503 + 明确文案，负载均衡据此转移。
- 客户端提前断开（EPIPE/413）：吞掉写失败，不记成服务错误（blackbox 用例覆盖）。
- 排查：`health.live`（进程活着）→ `health.assemble`（装配完整）→ 再查具体路由。

## 边界：不该做什么

- 不要在 http 层做业务过滤或参数补全（那属于需求/能力）。
- 不要为了"兼容"放开 body 上限。
- 不要在这里加第三个 SSE 实现（一份就够）。

## 改动路径

1. `agent_common/http/private/_server.py`：`_Server`（名额/超时/`_inject_operator`）。
2. `agent_common/http/private/_make_handler` 所在文件：解析与分发（408 行，先从错误编码段读起）。
3. 改完跑 `python3 scripts/run_tests.py --modules test_http_server` 与 `test_http_limits`。
