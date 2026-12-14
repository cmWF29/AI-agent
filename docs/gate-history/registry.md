# 登记项追溯索引

2026-12-13 [登记表](../../scripts/governance-registry.yaml)快照。问题按脚本职责整理，属于阅读提示。提交由 `git log -1 --diff-filter=A --format=%h -- scripts/<id>.py` 查得，只定位当前路径的添加记录，可能晚于原始问题。编号见[问题记录](README.md)，包含关联样本。待查表示本轮未建立关联。

|登记项|类型|添加提交|从什么问题查起|关联编号|
|---|---|---|---|---|
|[audit_flow_contract](../../scripts/audit_flow_contract.py)|executable|`fcda7f03`|流程种子与状态机定义能否对应？|待查|
|[gate_architecture](../../scripts/gate_architecture.py)|executable|`a601d4bd`|拆出的架构检查是否仍被执行？|待查|
|[gate_assertion_diversity](../../scripts/gate_assertion_diversity.py)|executable|`be544555`|一条证据能证明多少独立承诺？|12|
|[gate_assertion_freeze](../../scripts/gate_assertion_freeze.py)|executable|`be544555`|受验提交、测试和实现能否对应？|15|
|[gate_card_size](../../scripts/gate_card_size.py)|executable|`e66f32f0`|同组卡片的尺寸是否破坏布局？|待查|
|[gate_change_coupling](../../scripts/gate_change_coupling.py)|executable|`be544555`|改变的行为与需求声明是否一致？|16|
|[gate_ci_parity](../../scripts/gate_ci_parity.py)|executable|`2719ad8d`|本地与 CI 执行的检查能否对齐？|08|
|[gate_controls](../../scripts/gate_controls.py)|executable|`e44f9b87`|控件在各状态下允许哪些动作？|待查|
|[gate_copy](../../scripts/gate_copy.py)|executable|`fd665b4a`|可见文字是否违反界面文案约定？|待查|
|[gate_coverage](../../scripts/gate_coverage.py)|executable|`0cc68ca0`|公共入口哪些行或分支未经执行？|待查|
|[gate_deadcode](../../scripts/gate_deadcode.py)|executable|`e7643838`|哪些符号没有可追踪的引用？|待查|
|[gate_demand_answer_shape](../../scripts/gate_demand_answer_shape.py)|executable|`49b9a42a`|默认值、覆盖方法和影响是否可查？|待查|
|[gate_demand_assertion](../../scripts/gate_demand_assertion.py)|executable|`be544555`|断言能排除哪个错误结果？|12、13|
|[gate_demand_dedupe](../../scripts/gate_demand_dedupe.py)|executable|`49b9a42a`|平台约定有几份可能冲突的来源？|待查|
|[gate_demand_lifecycle](../../scripts/gate_demand_lifecycle.py)|executable|`6c548afa`|提交的后续工作由谁完成？|01|
|[gate_demand_qa](../../scripts/gate_demand_qa.py)|executable|`a5584c5c`|核对读取了什么，哪些问题仍未决？|06、14|
|[gate_demand_tests](../../scripts/gate_demand_tests.py)|executable|`3b57f135`|需求映射能否定位到具体测试？|待查|
|[gate_diff_coverage](../../scripts/gate_diff_coverage.py)|executable|`212de9da`|本次改动哪些行未经执行？|待查|
|[gate_evidence_change](../../scripts/gate_evidence_change.py)|executable|`be544555`|派生证据能否追到生成来源？|16|
|[gate_frontend](../../scripts/gate_frontend.py)|executable|`0cc68ca0`|前端信息量是否超出预算？|待查|
|[gate_implicit_defaults](../../scripts/gate_implicit_defaults.py)|executable|`99223796`|隐含默认值或静默异常替用户做了什么决定？|待查|
|[gate_internal_calls](../../scripts/gate_internal_calls.py)|executable|`be544555`|跨模块调用是否越过内部边界？|待查|
|[gate_inventory](../../scripts/gate_inventory.py)|executable|`702dd259`|控件、状态和去向是否与界面一致？|07|
|[gate_levels](../../scripts/gate_levels.py)|executable|`fd665b4a`|能力归属四级中的哪一级，有何依据？|待查|
|[gate_mutation_discrimination](../../scripts/gate_mutation_discrimination.py)|executable|`be544555`|目标行为被破坏时哪条断言发现了它？|17|
|[gate_ops](../../scripts/gate_ops.py)|executable|`369338f6`|每个指标是否有可追查的采集来源？|待查|
|[gate_prompt_semantics](../../scripts/gate_prompt_semantics.py)|executable|`be544555`|收到失败提示后能查证原因吗？|11|
|[gate_screens](../../scripts/gate_screens.py)|executable|`c056ea5c`|控件能否到达所声明的页面？|待查|
|[gate_semantics](../../scripts/gate_semantics.py)|helper|`a5584c5c`|报错有没有说清对象、原因和处置方法？|待查|
|[gate_skips](../../scripts/gate_skips.py)|executable|`a7c3aabc`|哪些测试实际没有执行？|08|
|[gate_spec_conformance](../../scripts/gate_spec_conformance.py)|executable|`be544555`|声明与实现双向对照，哪边有遗漏？|待查|
|[gate_test_gap](../../scripts/gate_test_gap.py)|report|`a5584c5c`|哪些已测试的行为尚未被需求提问？|待查|
|[gate_views](../../scripts/gate_views.py)|executable|`ea8eca2c`|条件引擎是否真的按规则控制界面？|03|
|[gate_wiring](../../scripts/gate_wiring.py)|executable|`749c380e`|用户输入能否逐项送达 API？|02|
|[scan_deps](../../scripts/scan_deps.py)|executable|`2719ad8d`|实际导入、依赖声明与安装清单能否对应？|待查|
