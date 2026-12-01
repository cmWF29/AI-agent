---
source: ai_new/modules/agent_common/scope/private/_pure.py
hash: 4b24484e7d064eb34096cbb4ce71c26ac77f8d37200a377a24c127284a5caab5
symbols:
- _text
- clean
- rel
generated: gen_docs.py v1
updated_at: '2026-12-01T11:52:10'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

语义范围归一：项目/工单的“层路径”收敛成纯标识，纯函数，不读盘。

## 符号

### `_text`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `clean`（function）
- 职责: 项目/工单标识归一：只剥层前缀，不改大小写（大小写由 store.id 统一）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `rel`（function）
- 职责: 路径去重：path 已带层根时剥掉，避免 base + path 拼成两层前缀。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
