"""图模式纯函数：并行分支合并、步数上限语义、门禁拒绝原因、嵌套子流程清单归属。

全部纯函数：不读盘、不取时钟、不挂私有状态；合并策略与归属规则由调用方经入参数据驱动。
本模块不引入任何外部图运行时，只把现有 ReAct 循环 / 状态机里已经在跑的模式收成可测纯规则。

模式对照（LangGraph 成熟做法 → 本仓库落点）：
- reducer 合并：同一状态键被并行多路写入时，按声明策略合并（默认标量覆盖、列表追加去重）；
- recursion limit：步数到限是显式的正常收口，不算失败；
- 门禁拒绝原因：把 must 未交齐 / forbid 命中归一成结构化原因，带清单 id 与原文；
- 嵌套子流程：子流程清单归子流程自身校验，父流程只汇总 must id 供回卷展示。
"""
from __future__ import annotations

APPEND = "append"
UNION = "union"
REPLACE = "replace"
CONFLICT = "conflict"
MERGE_POLICIES = (APPEND, UNION, REPLACE, CONFLICT)

# 到限收口的显式语义：与现有 react 行为一致——步数耗尽不是 failed / cancelled，
# 而是正常关闭一轮；上层据 outcome 决定补摘要还是告警。
EXHAUSTED_CLOSE = "exhausted_closed"
RUNNING = "running"


def _as_list(value):
    if isinstance(value, list):
        return list(value)
    if value is None:
        return []
    return [value]


