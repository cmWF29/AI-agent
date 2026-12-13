# undeclared_behavior=131 三路分诊合并（结果：大面积 contested，不采纳多数）

## 结论先行

三路独立、同一提交（df852fc2）、同一份输入、互不可见，各自给二值判定「该行为是否应当有需求声明」（yes = declare/existing，no = exempt）：

| 路 | 判据形态 | yes | no | 未定 |
|---|---|---:|---:|---:|
| A1 | E1 对外可见 / E2 用户可观测 / E3 平台内部；以 `_registry` 对 `platform:http` 的准入拦截为出口判据 | 37 | 94 | 0 |
| A2 | D1 已被现有需求覆盖 / D2 HTTP 响应·事件构造点可达 / D3 仅 api/** 内部注册表 | 126 | 1 | 4 |
| A3 | X1 全仓外部调用者 / X2 仅定义处 / X3 errcode 能否追到响应体赋值 | 123 | 5 | 3 |

**逐项一致性**：unanimous 34 / contested 90 / undecided 7（共 131）。

**两两分歧率**：
- A1↔A2：可比 127，一致 38，分歧率 **70.1%**
- A1↔A3：可比 128，一致 39，分歧率 **69.5%**
- A2↔A3：可比 124，一致 120，分歧率 **3.2%**

按 `docs/contest-log.md` 的机制（分歧率 ≥ 1/3 → contested，不许按多数硬判），
**131 条里 90 条判 contested，7 条 undecided，只有 34 条可采纳**；
A1↔A2/A3 的分歧率远超 1/3，因此「A2+A3 两票对 A1 一票」**不构成结论**。

## 34 条可采纳（三路一致 yes，全部是 errcode）

见 `docs/triage-undeclared-contested.tsv` 中 `状态=unanimous` 的行。

## 分歧的根因只有一个谓词，不是 90 个独立分歧

90 条 contested 里 **77 条 route** 的分歧完全同源：A1 判 no、A2/A3 判 yes。
三种判据对「对外可见」取的不是同一个事实：

- A1 的事实：这些 route 在 `api/data/capability-routes.yaml` 登记为进程内能力，
  由模块 `ctx.api.call(..., caller=None)` 互调；前端 console 的直连实参 9 个无一命中；
  HTTP 侧 `_registry._authorize` 对未入准入表的 `platform:http` 调用抛 `no_effect_context`，
  `internal=True` 的还被 `_server` 直接拒 `internal_route`。
- A2/A3 的事实：这些 route 在路由契约/注册元组里存在、handler 在生产代码里可被进程内调用，
  异常会经 `_json_error` 序列化，因此"应当有声明"。

**这两个事实都是真的，命题不同**：一个问"HTTP 报文能不能打到它"，一个问"它是不是行为面的一部分"。
判据没有把这件事钉死，所以三路各自合理地给出了相反答案——这正是"分歧率是判据质量的信号"。

## 处置（不投票，改判据）

1. **不产出「补声明队列」**：现在给出 37 或 85 或 123 条的队列，等于拿投票冒充结论。
2. 把根因提为二值决策 `OD-005`（见 `docs/open-decisions.md`）：**进程内能力路由（非平台准入、HTTP 被拒）算不算"对外行为面"，因而不需要需求声明？**
   这个问题有唯一正确答案，但答案属于平台模型的定义权，不属于采样。
3. 判据钉死后的复跑方式（钉死即可机械执行，不再需要多路）：
   - 若答案 = 算行为面 → 77 条 route 进补声明队列，判据 = 「route 在契约表出现即 declare」；
   - 若答案 = 不算 → 判据 = 「`platform:http` 准入表不含该 route 即 exempt」，并用一次真实 HTTP 请求取证（对 1 条样本发起请求，观察 `internal_route`/`no_effect_context` 还是 200），把"能否打到"变成观测而不是推断。
4. 90 条 contested 明细：`docs/triage-undeclared-contested.tsv`（kind / ref / A1 / A2 / A3 / 状态）。
   三路原始证据保留在：
   - `docs/triage-undeclared-A1.yaml`（131 条，declare 37 / exempt 94）
   - `docs/triage-undeclared-A2.yaml`（131 条，declare 85 / existing 41 / exempt 1 / manual 4）
   - `docs/triage-undeclared-A3.yaml`（131 条，declare 123 / exempt 5 / manual 3）

## 顺带发现（不影响上面的结论，但值得记）

- A1、A2、A3 都独立复现了 `undeclared_behavior=131（route 80 / event 3 / errcode 48）`，
  与 `gate_spec_conformance` 输出一致——闸的枚举本身是可信的，不可信的只是"应当声明吗"的判据。
- 三路都独立报了同一条与本次无关的红：`unstructured 7305 → 7755`（棘轮只许降）。
- 三路都没能在 Windows 本机执行（`manage_environment switch` 返回 SANDBOX_UNAVAILABLE），
  全部在精确 HEAD 的 Linux 克隆上取证；因此它们的 gate 退出码**不是** Windows 复跑结果。
  A1/A2/A3 的 yaml 已由我下载并落在 `E:\AI\hive-ai\docs\`。