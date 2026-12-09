# demand_engine（agent_common/demand_engine）

## 职责边界

装载需求 YAML、解析 `do` 树、按语句路由到能力、收集 effect、把结果交回调用方。不认识任何业务名词
（工单、会话、项目都只是能力名）。不负责落盘（runtime.apply），不负责前端渲染（web 壳按规格画）。

## 设计意图

用数据文件写编排，是因为业务顺序会反复微调，而每次微调都改 Python 代码意味着每次都要过全量门禁与
回归。写成 YAML 后，顺序修改是数据改动，静态闸能直接校验参数贯通与需求绑定。

被否决的方案：在需求之间加"分派表"（父需求指向子需求表）——那等于在数据文件里重建一个调度器，
与"引擎只解释、不认识业务"直接冲突；父需求带 `do` 树同理被否决。

## 不变量

1. 语句集合固定为 `call` / `send` / `when` / `foreach`（外加表达式 `get` / `lit`）。
   **不加 `let` / `fail` / 运算符 / 赋值**：需要计算就下沉模块纯函数。
2. 每条业务能力路由必须出现在某条需求的 `do` 树里；否则必须登记进 `platform-routes.yaml`
   并写 caller 与原因（`gate_wiring` 与写盘闸都依赖这一点）。
3. 零步需求只允许是 `view-*`：视图规格本身没有动作，不允许空转的写需求。
4. 需求 id 唯一；文件即需求，增删需求不需要改引擎代码。
5. 引擎侧不做重试：重试是能力的语义（exec timeout、store 冲突重试）。

## 状态机与时序

`demand_engine.run(id, input)`：装载 → 解析 → 顺序执行语句（when/foreach 显式块）→ 汇总 effects →
交 runtime.apply 执行 → 返回结构体。`batch` 是同层多条需求一次往返，逐条独立，任何一条失败不连坐。

## 失败与恢复

- 某语句能力失败：按需求作者写的 `on_error`（若有）或直接把失败返回；引擎不吞异常。
- 进程重启：需求是无状态数据，重启后直接可跑；在途会话的续跑由 sessions 负责，不靠引擎记忆。

## 边界：不该做什么

- 不要给 DSL 加语法糖（`if/while/try`）——DSL 一旦变成语言，就得为它写编译器、类型与错误定位。
- 不要在需求里写"调用某需求"来拼流程；跨需求的协作走 hooks（事件）而不是互相调用。
- 不要把业务判断塞进引擎（"如果是工单就…"），引擎不认识这些词。

## 改动路径

1. `agent_common/demand_engine/private/_lang.py`：语句集合与执行语义（改语法从这里开始）。
2. `agent_common/demand_engine/data/demands/*.yaml`：需求本体。
3. 改完跑 `python3 scripts/audit.py demands`（条数/步数/零步）与 `python3 scripts/gate_wiring.py`（参数贯通）。
