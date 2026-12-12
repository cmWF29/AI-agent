# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_doc_answer_contract.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
import io

P = r'E:\AI\hive-ai\docs\demand-yaml.md'
s = io.open(P, encoding='utf-8').read()

block = '''
## 7. 答案契约（v2）：answers 块

语义仍写在 `means` / 每步 `why·reads·writes·on_fail` / `outcomes` 里，供人读；但**每一条答案必须在 `answers` 块留下一个可审计的索引项**，否则门禁看不见它。

```yaml
answers:
  Q.put.encoding: "utf-8"                       # 已答，但没有锚点 → 门禁判 BARE
  Q.put.encoding:
    value: "utf-8"
    verified_by: "expect:1"                     # 有锚点 → 通过
  Q.bound.input:
    na: "本需求入参只有一个 path，无默认值问题"
    by: "do[0].with 全为必填，无分支"            # 不适用，但必须给理由与判据
```

三种形态，只有三种：

1. `value` + `verified_by`：答了，且能被一条断言证明。
2. `na` + `by`：本条不涉及，理由与判据都要给。**na 不需要测试锚点**，因为它断言的是"不发生"。
3. 其余一律红：空值、裸值（无锚点）、只给 na 不给 by。

`verified_by` 两种写法，门禁会真去解析：

- `expect:<n>` —— 本条需求 `expect` 的第 n 组（1 起）。用来承接"这条需求的验收用例"。
- `test:<文件名>::<函数>` —— `ai_new/modules/agent_test/private/` 下的真实用例。

解析不到就是红。这样做的目的只有一个：**问了必须有测**。问题若不能落在一条断言上，它要么是废话，要么是测试漏了。

## 8. 领域分层（layer）：标签，不是问题

题库里的题永远是原子的；分层只是给题打标签，用来决定"这条需求要不要答它"。

- 题上：`layer: [common]` / `[backend]` / `[frontend]`（可多选）
- 需求上：可显式写 `layer: [backend]`；不写就按形状推断——有 `view` 记 frontend，有 `call` 记 backend，任何需求都带 common。

判定：题目 layer 与需求 layer 有交集才要求回答。

当前题库分布（74 题）：common 29 / backend 37 / frontend 8。落到 204 条需求上，需答 7,395 问：common 4,718、backend 2,437、frontend 240。

**注意分层的真实收益**：目前只省掉 1% 的题量（纯视图需求 30 条），因为绝大多数需求是前后端混合体。分层现在的价值是语义正确（不该问后端的不问），等 frontend 题从 8 条长到几十条，纯后端需求才会真正省下来。
'''

if '答案契约（v2）' not in s:
    s = s.rstrip('\n') + '\n' + block
io.open(P, 'w', encoding='utf-8').write(s)
print('ok')
