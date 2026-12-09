# scope（agent_common/scope）

## 职责边界

作用域守卫：解析 `scope`/`rel`/`args`/`clean`——回答"这次调用属于哪个项目/工单/会话，能不能碰这条数据"。
不负责鉴权（auth）、不负责数据读写（store）。

## 设计意图

**守卫是纯函数，且必须先于 IO**：所有按归属读写的能力（tickets、sessions、knowledge）第一步都是
scope 解析，拿不到合法作用域就直接拒。把这一步做成独立模块，是为了让"绕过守卫"在代码审阅时可见——
路由里出现直接拼路径而不经 scope 的，就是漏洞。

## 不变量

1. 无作用域不写：任何写操作缺 `scope` 一律拒绝。
2. `rel`/`clean` 归一化后判越界（`..`、空字节、绝对路径注入），越界拒绝。
3. `args` 只透传授权过的字段，不做"默认补全"。
4. 作用域对象不可变（解析一次，不就地修改）。
5. 守卫失败返回明确 code（`bad_scope` 类），不返回空作用域放行。

## 状态机与时序

调用进入 → scope 解析 → 能力执行 → 结果按作用域过滤。

## 失败与恢复

- 解析失败：请求被拒，不降级为"全局作用域"。
- 越界：拒并记录（审计条目），不尝试"就近可用路径"。

## 边界：不该做什么

- 不要在业务路由里手写作用域判断（必须走 scope）。
- 不要把 scope 缓存在内存跨请求复用。

## 改动路径

1. `agent_common/scope/__init__.py`：四个路由（clean/rel/resolve/args）。
2. `agent_common/scope/private/`：归一化与越界判定。
3. 改完跑 `python3 scripts/run_tests.py --modules test_scope`。
