# ADR 0008：私有层覆盖率阈值提案（critical_modules 模块级门槛）

- 状态：**已采纳（基线起步）**（2026-12-13；`scripts/coverage.json` 已启用 `private_pure_globs`，阈值取实测基线 行 86% / 分支 73%，棘轮只升不降）

## 背景

当前覆盖率口径的唯一真源是 `scripts/coverage.json`：

- `api_globs = ["ai_new/modules/*/*/__init__.py"]`，只对每个模块的公共门面要求行/分支 100%
  （`api_line/api_branch = 100.0`）；
- 整体 `line/branch = 0.0`，`gate_coverage.py` 仅打印、不作门槛；
- `critical_modules = []`，没有任何模块级关键阈值；
- `changed_line = 100.0`，改动行门禁卡 100%。

这套口径与 DESIGN-PHILOSOPHY §7.7 自洽：测试只打公共 API，私有实现靠 API 黑盒间接覆盖，
避免把实现细节冻进断言。但评审（2026-12-12 交叉验证 H4）指出真实代价：`tickets`、`sessions`、
`demand_engine` 等模块的 `private/_pure.py` 状态机/纯函数目前没有任何阈值兜底，核心分支可能
长期裸奔而门面覆盖率依然 100%。是否要给私有层设门槛，需要一次正式决策；本轮任务明确要求
**不修改 `scripts/coverage.json`**，故先以 ADR 提案固化路径。

## 决策（提议，尚未生效）

1. **本轮维持现状口径**：`scripts/coverage.json` 不改，文档统一到"门面 100%、整体仅打印、
   `critical_modules=[]`、`changed_line=100`"，见 `docs/testing-layers.md` 与
   `docs/technical-principles.md`。
2. 若后续决定给私有层加门槛，优先启用 `coverage.json` 已预留的 `critical_modules`，
   **按模块 `private/_pure.py` 纯函数文件设模块级行/分支阈值**，而不是把整体 `line/branch`
   一次性拉到 100%。
3. 试点顺序建议 `tickets`（工单状态机/分单）、`sessions`（并发闸门/生命周期）、
   `demand_engine`（需求解释/效果契约）三个高风险模块；阈值从实测基线起步、分批抬到 100，
   每批在干净 CI 输入下 `gate_coverage.py` 与 `gate_diff_coverage.py` 均 exit 0 才算接入。
4. 门槛对象只限纯函数文件（`_pure.py` / 状态机），不把 IO、装配、传输等私有实现纳入，
   避免逼出"直接调私有函数"的点对点测试，违背 §7.7 的测试面原则。
5. 接入时同步更新 `docs/testing-layers.md`、`docs/technical-principles.md`、
   `docs/metrics.json`（如需）与本 ADR 状态为"已采纳"，并在 `docs/ci-parity-exceptions.md`
   确认覆盖率门禁已在 CI 运行。

## 后果

- 收益：核心状态机纯函数的分支不再只靠门面黑盒间接命中，回归与并发/异常分支有硬门槛兜底。
- 代价：模块级阈值需要持续维护基线与豁免；纯函数与 IO 的边界要在模块内保持清晰，否则门槛
  会把可测性差的装配代码也卷进来。
- 风险：若一次性对全部私有代码设 100%，会产生大面积红与为凑覆盖而写的实现细节测试，
  与"测试只打公共 API"的哲学冲突，故必须分批、只卡纯函数。

## 被否掉的替代方案

- **直接把整体 `line/branch` 设为 100%**：私有 IO/装配代码难以在不破坏 §7.7 的前提下覆盖，
  会逼出大量点对点私有测试，重构必红；否决。
- **维持现状、永不设私有门槛**：核心状态机纯函数裸奔的风险无任何阈值兜底，评审 H4 指出的
  缺口长期存在；否决，故保留本提案作为后续决策入口。
- **本轮直接改 `scripts/coverage.json` 落地**：任务约束本轮不改该文件，且尚无试点基线与
  CI 干净输入验证；改为先提案、后分批落地。
