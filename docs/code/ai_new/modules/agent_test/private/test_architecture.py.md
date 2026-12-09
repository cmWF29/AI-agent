---
source: ai_new/modules/agent_test/private/test_architecture.py
hash: 40ab8b40a808e41ff72bbf52ba3ed07923061455a592e0f79bec8d51b348bcc0
symbols:
- src_files
- runtime_modules
- all_modules
- platform_modules
- _module_of
- _package_of
- _resolve
- _capability_exemptions
- test_groups_are_declared
- test_module_root_holds_only_init
- test_private_impl_lives_in_private_dir
- _imported_modules
- _open_calls
- _banned_hits
- test_no_cross_module_imports
- test_abilities_declare_effects_instead_of_touching_disk
- test_modules_have_no_policy_powers
- test_modules_touch_no_stdlib_io_directly
- test_modules_do_not_bring_their_own_clock_or_codec
- test_llm_does_not_own_the_network
- test_platform_modules_have_no_business_words
- test_no_prompt_text_in_code
- test_private_layer_hides_no_business_copy
- test_prompts_and_rules_are_data
- test_boot_exposes_only_main
- test_no_call_matrix_file
- test_demand_payload_fields_are_declared_in_contracts
- test_every_route_declares_contract_file
- test_demands_and_checks_are_bound_both_ways
- test_no_shared_data_bucket
- test_root_holds_only_two_entrypoints
- test_checks_list_ignores_runtime_data_root
- test_scope_params_declare_format
- test_conclusion_stages_can_read_and_write
- _views
- _parent_key
- test_one_root_for_the_whole_console
- test_breadcrumb_depth_matches_parent_chain
- test_nav_label_is_the_page_title
- test_section_layout_is_known
- _demands
- test_write_demands_declare_effect_ownership
- test_touch_points_at_real_data_source
- test_view_params_have_no_transforms
- test_section_as_belongs_to_view_data
- test_architecture_doc_has_no_dead_concepts
- test_readme_module_list_matches_tree
- test_counts_match_documented_facts
- test_startup_modules_match_documented_facts
- test_root_directory_has_exactly_two_scripts
- test_every_module_has_a_design_doc
- test_no_module_registers_routes_outside_its_package
- test_boot_is_the_only_root_without_setup
- test_document_numbers_have_a_source
- test_architecture_suite_asserts_more_than_it_declares
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# test_architecture.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

模块结构契约（评审者视角的静态检查）。

## 符号

### `src_files`（function）— 源码第 43 行
- 职责: 模块源码文件：`data/` 是运行期产物目录（交付件里可能有 .py），不算源码。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:43`

### `runtime_modules`（function）— 源码第 49 行
- 职责: 运行时模块（评审对象）：[(组, 模块, 目录)]。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:49`

### `all_modules`（function）— 源码第 59 行
- 职责: 全部模块（含评审者自己）。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:59`

### `platform_modules`（function）— 源码第 70 行
- 职责: 平台模块 = 在 setup 里装填了 ctx 面的模块（从装配图读，不维护名单）。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:70`

### `_module_of`（function）— 源码第 80 行
- 职责: 文件属于哪个模块：ai_new/modules/<组>/<模块>/... -> (组, 模块)。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:80`

### `_package_of`（function）— 源码第 91 行
- 职责: 文件所在包名（用于 import 解析）。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:91`

### `_resolve`（function）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:97`

### `_capability_exemptions`（function）— 源码第 110 行
- 职责: 从能力台账读豁免集合：自持标准库 IO / 自持时钟编解码的模块不在此闸扫描范围。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:110`

### `test_groups_are_declared`（method）— 源码第 126 行
- 职责: 装配清单只引用存在的组 —— 换组等于换一套装配。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:126`

### `test_module_root_holds_only_init`（method）— 源码第 135 行
- 职责: 模块根目录只放 __init__.py —— 其他实现一律进 private/。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:135`

### `test_private_impl_lives_in_private_dir`（method）— 源码第 141 行
- 职责: 私有实现只在 <module>/private/ 下；文件名不再承担"私有"这个语义。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:141`

### `_imported_modules`（method）— 源码第 151 行
- 职责: AST 取真实导入的模块名：`import os, sys`、`from pathlib import Path as P`、
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:151`

### `_open_calls`（method）— 源码第 166 行
- 职责: AST 找裸 `open(...)` 调用；`def open`、字符串里的 open 不算。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:166`

### `_banned_hits`（method）— 源码第 174 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:174`

### `test_no_cross_module_imports`（method）— 源码第 180 行
- 职责: 运行时模块之间不 import；agent_test 与 plat 平台设施除外。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:180`

### `test_abilities_declare_effects_instead_of_touching_disk`（method）— 源码第 206 行
- 职责: 能力不留副作用：写盘与驱动别的需求都是 effect，只能由需求经 runtime 执行。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:206`

### `test_modules_have_no_policy_powers`（method）— 源码第 228 行
- 职责: 运行时模块不许持有政策能力：没有 ctx.log、没有直接订阅。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:228`

### `test_modules_touch_no_stdlib_io_directly`（method）— 源码第 239 行
- 职责: 模块不自己碰文件/网络/进程：四个能力各管一段，其余模块只能调它们。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:239`

### `test_modules_do_not_bring_their_own_clock_or_codec`（method）— 源码第 264 行
- 职责: 时间和编码也是能力：业务模块只能问 clock / codec。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:264`

### `test_llm_does_not_own_the_network`（method）— 源码第 284 行
- 职责: llm 不持有网络/序列化/配置实现；这些经 api 通道委托 net/codec/config 路由。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:284`

### `test_platform_modules_have_no_business_words`（method）— 源码第 292 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:292`

### `test_no_prompt_text_in_code`（method）— 源码第 306 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:306`

### `test_private_layer_hides_no_business_copy`（method）— 源码第 316 行
- 职责: 业务私有层不内置面向用户/模型的中文文案；诊断与身份枚举走白名单。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:316`

### `test_prompts_and_rules_are_data`（method）— 源码第 347 行
- 职责: 每样数据都在它主人自己的 data 里，没有一个公共筐。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:347`

### `test_boot_exposes_only_main`（method）— 源码第 364 行
- 职责: 组合根对外只能有 main；自己不定义公开函数，也不提供 ctx 面。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:364`

### `test_no_call_matrix_file`（method）— 源码第 378 行
- 职责: 调用矩阵已下架：能力只对需求开放，接线关系只写在需求的 do 树里。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:378`

### `test_demand_payload_fields_are_declared_in_contracts`（method）— 源码第 387 行
- 职责: 需求里传的每个字段都必须在契约里声明：字段名只许出现在数据里，不许只在代码里。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:387`

### `test_every_route_declares_contract_file`（method）— 源码第 415 行
- 职责: 每个模块的 data/api.yaml 必须是合法结构：module 名与目录一致，routes 是字典。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:415`

### `test_demands_and_checks_are_bound_both_ways`（method）— 源码第 443 行
- 职责: 需求 ↔ 用例双向闭合：没用例的需求不许上线，没需求的用例也不许留着。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:443`

### `test_no_shared_data_bucket`（method）— 源码第 462 行
- 职责: 数据跟着模块走：不许出现公共数据根，也不许用旧的全局存储接口。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:462`

### `test_root_holds_only_two_entrypoints`（method）— 源码第 478 行
- 职责: 根目录只有两个脚本和一个包：没有第三个特殊目录。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:478`

### `test_checks_list_ignores_runtime_data_root`（method）— 源码第 502 行
- 职责: 门禁清单跟测试模块走，不跟 AI_NEW_DATA 的运行时数据根走。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:502`

### `test_scope_params_declare_format`（method）— 源码第 521 行
- 职责: 凡是 project/ticket 参数，必须声明 format: scope-id。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:521`

### `test_conclusion_stages_can_read_and_write`（method）— 源码第 543 行
- 职责: 结论阶段（review/report）必须能读证据、能写结论。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:543`

### `_views`（method）— 源码第 573 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:573`

### `_parent_key`（method）— 源码第 585 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:585`

### `test_one_root_for_the_whole_console`（method）— 源码第 593 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:593`

### `test_breadcrumb_depth_matches_parent_chain`（method）— 源码第 603 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:603`

### `test_nav_label_is_the_page_title`（method）— 源码第 641 行
- 职责: 导航名就是页面名：侧栏与标题不许两种叫法，否则面包屑第一级会跟着漂。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:641`

### `test_section_layout_is_known`（method）— 源码第 660 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:660`

### `_demands`（method）— 源码第 682 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:682`

### `test_write_demands_declare_effect_ownership`（method）— 源码第 690 行
- 职责: 落盘需求必须显式声明 effects.modules；嵌套需求必须显式声明 demands。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:690`

### `test_touch_points_at_real_data_source`（method）— 源码第 719 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:719`

### `test_view_params_have_no_transforms`（method）— 源码第 734 行
- 职责: 视图取数参数由引擎填：引擎只认 route/data 取值，不认 |when 这类渲染变换。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:734`

### `test_section_as_belongs_to_view_data`（method）— 源码第 744 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:744`

### `test_architecture_doc_has_no_dead_concepts`（method）— 源码第 766 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:766`

### `test_readme_module_list_matches_tree`（method）— 源码第 774 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:774`

### `test_counts_match_documented_facts`（method）— 源码第 806 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:806`

### `test_startup_modules_match_documented_facts`（method）— 源码第 815 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:815`

### `test_root_directory_has_exactly_two_scripts`（method）— 源码第 830 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:830`

### `test_every_module_has_a_design_doc`（method）— 源码第 836 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:836`

### `test_no_module_registers_routes_outside_its_package`（method）— 源码第 849 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:849`

### `test_boot_is_the_only_root_without_setup`（method）— 源码第 865 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:865`

### `test_document_numbers_have_a_source`（method）— 源码第 879 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:879`

### `test_architecture_suite_asserts_more_than_it_declares`（method）— 源码第 906 行
- 职责: 断言密度 ≥2.0：一个用例只断一次，等于把"验了什么"交给方法名自证。
- 位置: `ai_new/modules/agent_test/private/test_architecture.py:906`
