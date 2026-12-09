# AGENTS.md — 在这个仓库里干活的读法

**先读 `docs/INDEX.md`，再读对应模块的设计文档，最后按行号打开源码。不要整目录通读源码。**

## 阅读顺序（固定三步）

1. `docs/INDEX.md`：按"你要做什么"找到模块与设计文档；没有对应任务就按模块表找。
2. `docs/design/<group>-<module>.md`：设计意图、不变量、失败语义、改动路径。**这层写的是判断，不是摘要。**
3. `docs/code/<源码路径>.md`：符号索引，每个符号带源码行号。只打开你真正要改的那几行。

跳过第 1、2 步直接读源码的代价：同一份信息多付几倍 token，而且看不到"为什么不这么做"，
很容易把已经否决的方案再实现一遍。

## 要动手时

- 改业务顺序 → 改 `demand_engine/data/demands/*.yaml`，不要改引擎（DSLL 不加语法）。
- 改落盘/锁/权限 → 读 `docs/design/agent_common-store.md`，写盘必须走 `runtime.apply`。
- 改消息/结算/游标 → 读 `docs/design/agent-channel.md`：settle 必须是效果串末条。
- 改回合/预算/上下文 → 读 `docs/design/agent_common-react.md`；`_route_run` 是已知超级函数，别顺手重排。
- 改工单状态/冻结 → 读 `docs/design/agent-tickets.md`：状态只经状态机表迁移，冻结双写。
- 改会话续跑/归档 → 读 `docs/design/agent-sessions.md`。

## 改完必跑

```
python3 scripts/precheck.py --fast --relax-python --jobs 8   # 静态门禁（清单来自 ci.yml）
python3 scripts/gen_docs.py --write                          # 刷新镜像文档与 INDEX
python3 scripts/gate_design_docs.py                          # 设计文档不许缺节/占位
```

## 新增模块

必须在 `docs/design/<group>-<module>.md` 按 `docs/design/README.md` 写齐七节，否则
`gate_design_docs.py` 直接红（基线债务表只覆盖既有缺口，不覆盖新模块）。
