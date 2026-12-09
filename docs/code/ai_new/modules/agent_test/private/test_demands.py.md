---
source: ai_new/modules/agent_test/private/test_demands.py
hash: f58b6461a066dcca502fe949e666fbdbf7890d38b1a05d2a058d68c778404559
symbols:
- demand_files
- load_all
- _collect_ops
- claimed
- all_expected
- _cases
- _shape
- __init__
- register
- call
- notify
- __init__
- own
- _real
- stat_size
- stat_mtime
- list_dir
- json_read
- yaml_read
- json_write
- yaml_write
- __init__
- run_callable
- arun_callable
- now
- __init__
- test_every_demand_declares_expect
- test_demand_trees_are_sequential_only
- test_engine_understands_only_explicit_control_flow
- test_demand_expressions_use_only_data_assembly
- test_steps_feed_required_contract_inputs
- test_expect_calls_exist_in_do
- test_every_demand_is_claimed_by_a_check
- test_every_demand_declares_tags
- test_tags_are_registered
- test_view_specs_are_bound
- _view_keys
- _check_action
- test_view_require_params_are_declared
- test_every_form_is_reachable_from_a_view_action
- test_form_submit_targets_existing_views
- test_checks_claim_only_existing_demands
- test_expectation_holds
- test_no_route_fires_without_an_expectation
- test_disabled_demand_is_silent
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_demands.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

需求契约：每条业务需求自带预期（输入 / 动作 / 输出），并且被验收清单点名。

## 符号

### `demand_files`（function）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:26`

### `load_all`（function）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:31`

### `_collect_ops`（function）— 源码第 35 行
- 职责: 递归收集语句树里出现的全部运算符（含嵌套 with 表达式）。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:35`

### `claimed`（function）— 源码第 47 行
- 职责: 验收清单里声明覆盖了哪些需求。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:47`

### `all_expected`（function）— 源码第 65 行
- 职责: 所有需求预期的服务并集：同一个点上可以有多条需求，桩要把它们全备齐。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:65`

### `_cases`（function）— 源码第 83 行
- 职责: 一条需求可以带多组 given/calls；单值 given 退化成一组。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:83`

### `_shape`（function）— 源码第 96 行
- 职责: 桩回一个通用形状：需求里常见的字段名都有值，避免 None 参与拼接。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:96`

### `__init__`（method）— 源码第 157 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:157`

### `register`（method）— 源码第 163 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:163`

### `call`（method）— 源码第 169 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:169`

### `notify`（method）— 源码第 183 行
- 职责: 单向投递：记一笔调用，回执只说明"已投递"。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:183`

### `__init__`（method）— 源码第 192 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:192`

### `own`（method）— 源码第 196 行
- 职责: 引擎读"自己的数据"：这里就是 demand_engine 的数据目录。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:196`

### `_real`（method）— 源码第 200 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:200`

### `stat_size`（method）— 源码第 203 行
- 职责: 指纹用：覆盖层按内容长度，真实文件按文件大小。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:203`

### `stat_mtime`（method）— 源码第 210 行
- 职责: 覆盖层每写一次推进一格版本，让引擎的热加载判断能看见"刚改过"。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:210`

### `list_dir`（method）— 源码第 217 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:217`

### `json_read`（method）— 源码第 221 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:221`

### `yaml_read`（method）— 源码第 227 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:227`

### `json_write`（method）— 源码第 230 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:230`

### `yaml_write`（method）— 源码第 234 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:234`

### `__init__`（method）— 源码第 242 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:242`

### `run_callable`（method）— 源码第 245 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:245`

### `arun_callable`（method）— 源码第 255 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:255`

### `now`（method）— 源码第 261 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:261`

### `__init__`（method）— 源码第 266 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:266`

### `test_every_demand_declares_expect`（method）— 源码第 275 行
- 职责: 预期三件事：在哪个点（given.on）、什么输入（given.event）、调什么（calls）。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:275`

### `test_demand_trees_are_sequential_only`（method）— 源码第 308 行
- 职责: 需求树只允许显式语句：call/send/when/foreach。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:308`

### `test_engine_understands_only_explicit_control_flow`（method）— 源码第 327 行
- 职责: 引擎只认需求自己的 when/foreach；until/wait/retry 仍不收。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:327`

### `test_demand_expressions_use_only_data_assembly`（method）— 源码第 336 行
- 职责: 表达式只允许取值/字面量：比较、逻辑、集合、度量、拼装都是业务装配，下沉模块纯函数。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:336`

### `test_steps_feed_required_contract_inputs`（method）— 源码第 348 行
- 职责: 需求步的 with 必须喂饱所调用能力的 req:true 入参。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:348`

### `test_expect_calls_exist_in_do`（method）— 源码第 385 行
- 职责: 预期里写的服务调用必须真在语句树里 —— 预期不能凭空写。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:385`

### `test_every_demand_is_claimed_by_a_check`（method）— 源码第 395 行
- 职责: 没有用例的需求不许上线。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:395`

### `test_every_demand_declares_tags`（method）— 源码第 401 行
- 职责: 标签是管理手段：每条需求至少一个标签，否则清单里它就无处归类。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:401`

### `test_tags_are_registered`（method）— 源码第 407 行
- 职责: 标签只能从清单取：清单外的标签名会让管理视图出现孤儿分类。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:407`

### `test_view_specs_are_bound`（method）— 源码第 417 行
- 职责: 视图闸：key 唯一、数据源必须是真需求、弹窗与跳转必须落地。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:417`

### `_view_keys`（method）— 源码第 465 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:465`

### `_check_action`（method）— 源码第 469 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demands.py:469`

### `test_view_require_params_are_declared`（method）— 源码第 478 行
- 职责: 页面声明要参数，就必须在 params 里列出来；否则前端拿不到值，页面永远空壳。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:478`

### `test_every_form_is_reachable_from_a_view_action`（method）— 源码第 491 行
- 职责: 表单规格不能只躺在目录里：必须至少被一条视图动作引用，否则用户点不到。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:491`

### `test_form_submit_targets_existing_views`（method）— 源码第 514 行
- 职责: 表单提交后的去向必须落地，不能指向空气。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:514`

### `test_checks_claim_only_existing_demands`（method）— 源码第 525 行
- 职责: 反过来：清单不许点名不存在的需求（需求下线后清单必须跟着改）。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:525`

### `test_expectation_holds`（method）— 源码第 531 行
- 职责: 真投一次：按 given 触发，调用顺序和载荷必须与预期一致。支持多组 cases。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:531`

### `test_no_route_fires_without_an_expectation`（method）— 源码第 566 行
- 职责: 这个点上任何被调起的服务，都必须属于某条需求的预期 —— 没有无主动作。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:566`

### `test_disabled_demand_is_silent`（method）— 源码第 577 行
- 职责: 下线就是下线：enabled=false 的需求在同一个点上不许再调服务。
- 位置: `ai_new/modules/agent_test/private/test_demands.py:577`
