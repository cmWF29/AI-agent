# config（agent_common/config）

## 职责边界

配置读取与写入：按点号路径取值（`config.get`，脱敏视图走 `explain`）、写入并落盘
（`config.set_value`，只进程内）、环境变量覆盖表、默认值登记。不负责业务开关语义。

## 设计意图

**默认值必须显式登记**：`implicit-defaults.yaml` 是默认值的唯一清单，代码里出现"没传就当作 X"
必须登记，否则隐式默认值闸判红。原因：隐式默认值是最难查的线上差异来源——同一份代码在
两个环境行为不同，原因往往只是"某处 `or 3`"。

**读取脱敏，写入收口**：`config.get` 不传 key 返回脱敏视图；真值只给需求树在进程内取（否则
任意控制台会话都能读出 `password_hash` 与 `server.token`）。

## 不变量

1. 写入（`set_value`）是写盘能力：`writes=True` + `internal=True`，HTTP 不可达。
2. 默认值只能来自登记表；新增默认值必须同时更新 `implicit-defaults.yaml` 与用例。
3. 环境变量覆盖只按 `ENV_OVERRIDES` 表生效，未登记的环境变量不读。
4. `config.explain` 必须给每条已登记参数"人话说明 + 当前值（脱敏）"。
5. 写入后立即生效于 `ctx.cfg`（不重启即可读回），但"重启后仍在"要求写盘成功。

## 状态机与时序

装配读文件 → 应用环境变量覆盖 → 生成 `ctx.cfg` →（运行期 set_value）→ 落盘 → 更新内存。

## 失败与恢复

- 配置文件坏：启动失败并指名哪个文件哪一行，不用默认值顶替。
- 写盘失败：返回失败，内存值回滚（避免"看起来改了、重启就没了"）。
- 排查：`config.explain` 一页看全部参数，比翻日志快。

## 边界：不该做什么

- 不要在业务代码里 `os.environ.get(...)`（架构闸按 AST 判导入，环境读取只许在 config/boot）。
- 不要把密钥放进默认值。
- 不要给 config 加业务判断（"如果是生产就…"）。

## 改动路径

1. `agent_common/config/private/_loader.py`：加载、`_apply_env`、`set_value` 与 `get`。
2. `agent_common/config/data/implicit-defaults.yaml`：默认值登记表。
3. 改完跑 `python3 scripts/run_tests.py --modules test_config` 与 `gate_implicit_defaults`。
