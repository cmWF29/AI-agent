# exec（agent_common/exec）

## 职责边界

进程执行的唯一入口：argv 直传（不经 shell）、沙箱组装（bwrap）、超时/取消、输出留存上限、
Windows Job Object 归属、退出码与错误收口。不负责策略（谁能跑什么由 tools/repo_read 白名单决定）。

## 设计意图

**argv 直传，禁止 `bash -c`**：一旦允许 shell 字符串，引号、通配、注入全部回来，白名单形同虚设。
**沙箱失败即拒绝**（`sandbox_unavailable`），不"降级到裸跑"：降级会让安全边界随环境漂移。

## 不变量

1. 喂 stdin 与读输出**并发**：子进程不读 stdin 时 `drain()` 会一直阻塞，超时看护必须先起来
   （R-10：10MB stdin + 不读 stdin 的子进程，1s 超时必须生效）。
2. **输出有上限**：超过 `max_out_chars` 只计数不再进内存，回执标 `truncated` 与丢了多少字符。
3. 超时/取消后必须 `kill` 并 `wait()`，不留僵尸；Windows 下子进程必须加入 Job Object，
   否则杀父进程后子进程还在。
4. 虚拟路径/绑定目录必须归一化后判越界；含空字节直接拒。
5. 退出码非 0 但被 kill 时，`ok=false` 且带 `killed: timeout|cancelled`。

## 状态机与时序

校验 argv → 组装沙箱 → spawn → 喂 stdin（旁路任务）+ 双泵读 → 看护循环（0.1s 轮询超时/取消）
→ kill（如需）→ 收尾泵与喂任务 → 拼结果。时序要点：看护先于喂数据；泵协程自己吞阅读异常。

## 失败与恢复

- spawn 失败：`spawn_failed` + 错误原文；不重试（重试是调用方语义）。
- 超时：`killed=timeout`，返回已读到的部分输出，便于诊断"卡在哪一步"。
- 输出截断：调用方据此知道回执不全，只能换更窄的命令重取，不要拿截断结果做判断。

## 边界：不该做什么

- 不要在 exec 里实现"命令白名单"——白名单属于 tools（repo_read 是参数级白名单）。
- 不要为图省事给 `shell=True`；也不要把 argv 拼成字符串再拆。
- 不要把超时改成"无限等待 + 外部监控"：进程内看护才是可靠的那一层。

## 改动路径

1. `agent_common/exec/private/_runner.py::_arun`：spawn/沙箱/泵/看护/收尾（148 行/29 分支）。
2. `_bwrap_command`：沙箱组装与虚拟路径绑定。
3. 改完跑 `python3 scripts/run_tests.py --modules test_exec_runner` 与 `test_exec_edges`。
