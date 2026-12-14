# CI / 本地一致性例外登记表

本文件只登记**确属本地工作流、不应进入 GitHub Actions 合入闸**的本地清单项目。`scripts/gate_ci_parity.py` 会解析本文件：每条必须使用反引号给出 `scripts/...py` 路径，并在同一行写明 `理由：`；已被 CI 调用的项目不得继续登记为例外。

登记原则：

- 能在全新 CI checkout 中以仓库内输入稳定判定的门禁，必须加入 `.github/workflows/*.yml`，不能用本文件豁免。
- 共享库、本地报告生成器、依赖仓库外产物的澄清/演练工具，才允许登记为本地专属。
- 例外被 CI 接入、输入前提消失或理由失效时，必须删除对应条目。

## 本地专属例外

- `scripts/gate_semantics.py` — 本地专属；理由：它是门禁报错四段式共享库，只定义 `problem()` 与 `short()`，没有独立 CLI 判定入口；`gate_coverage.py`、`gate_deadcode.py`、`gate_demand_qa.py` 等通过 import 复用，CI 已由这些调用方门禁覆盖，直接执行该文件不产生门禁结论。 到期：2026-12-31（PM 首次登记，到期须由有权岗位复核理由是否仍成立）。
- `scripts/gate_test_gap.py` — 本地专属；理由：脚本头明确“退出码恒为 0：这是体检报告，不是门禁”，默认生成 `docs/test-gap.md` 供人工或 AI 继续判题，属于本地题库缺口分析器；强制映射校验由 CI 已运行的 `gate_demand_tests.py` 承担，不应把报告生成动作伪装成合入失败闸。 到期：2026-12-31（PM 首次登记，到期须由有权岗位复核理由是否仍成立）。
- `scripts/gate_demand_qa.py` — 本地专属；理由：它是需求问答与澄清阶段的本地工作台，输入是仓库外 `E:/AI/spec-out` 产物；CI 已运行 `gate_demand_tests.py` 校验需求↔用例映射、`gate_demand_lifecycle.py` 校验生命周期，在问答清账完成前不把该作者侧进度门接入合入闸；接入条件是默认模式在干净 CI 输入下 exit 0，再移入 `ci.yml` 的 static matrix 并删除本例外。**调用口径（台账、CI、人工复跑统一）**：`--clarify` 与 `--impl` 不带目录参数时按 `spec-out/_mech`（真实澄清产物 199 份）、`spec-out/_impl`（真实核对产物 199 份 verify）解析，不再读 `spec-out` 根目录残留的少量旧产物；脚本入口会打印 `clarify dir:` / `verify dir:` 实际目录。**2026-12-12 基线**（口径修正后）：`--clarify` 199 条红 / unspecified 2145 / partial 0 / 无锚 3；`--impl` demands 201 / verdicts 199 / drift 190（missing 41 / undeclared 30 / conflict 119）/ red 111 / unverified 2 / pass 90。 到期：2026-12-31（PM 首次登记，到期须由有权岗位复核理由是否仍成立）。
- `scripts/gate_demand_answer_shape.py` — 本地专属；理由：它检查 D26 澄清答案的“值 / 覆盖链 / 受影响面”三要素，默认输入是仓库外 `E:/AI/spec-out/_mech/*.clarify.json`，全新 CI checkout 不存在该目录；`--selftest` 只验证脚本正反例，不等同于真实澄清产物门禁，因此保留为本地澄清阶段工具；接入条件是 CI 提供固定夹具或产物目录，并以非 selftest 模式稳定 exit 0 后加入 `ci.yml`。 到期：2026-12-31（PM 首次登记，到期须由有权岗位复核理由是否仍成立）。
