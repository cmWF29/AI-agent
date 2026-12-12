# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_drop_checks_and_doc.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""1) 移除 4 个指向已删纯私有测试的 check；2) 重写清理清单文档。"""
import io
import os

import yaml

ROOT = r'E:\AI\hive-ai'
CK = os.path.join(ROOT, 'ai_new/modules/agent_test/data/checks.yaml')
DROP = {'language', 'transport', 'react-mechanisms', 'sandbox'}

data = yaml.safe_load(io.open(CK, encoding='utf-8').read()) or {}
checks = data.get('checks') or []
dropped = [c for c in checks if c.get('id') in DROP]
keep = [c for c in checks if c.get('id') not in DROP]
data['checks'] = keep
io.open(CK, 'w', encoding='utf-8').write(
    yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=200))

doc = '''# 私有函数测试清理记录

口径：**测试只打公共 API**（每个模块 `__init__.py` 注册的路由与公开函数）。
直接调用 `private/**` 内部函数的用例全部删除——私有函数只被模块 API 内部调用，
入口处的公共 API 测试已经把数据筛过一遍，再对内部点对点测试，只是把实现细节冻住：
重构必红、文案改动必红，而需求语义变了反而未必红。

## 结果

| 项 | 数量 |
| --- | --- |
| 删除用例函数 | 1,076 个（原 2,009） |
| 删除代码行 | 13,968 行（原 40,168） |
| 整文件删除 | 29 个（原 118） |
| 部分删除 | 56 个文件 |
| 剩余用例 | 931 个 / 89 个文件 |
| 语法体检 | 0 处错误；无残留对已删模块的 import |

## 因此被摘掉的检查项（待以 API 口重写）

这 4 个 check 的实现文件被整体删除（它们 100% 只打私有函数），已从 `checks.yaml` 移除：

- `language`（需求语言与引擎）→ 原 `test_demand_engine.py`，现由 `test_demands`（逐条跑 204 条需求契约）承担
- `transport`（通信通道抽象）→ 原 `test_transport.py`，待重写为「按需求 do 树跑通、transport 可切换」的 API 级用例
- `react-mechanisms`（ReAct 机制）→ 原 `test_react_mechanisms.py`，待重写为「走 react 路由 + 状态机断言」
- `sandbox`（沙箱隔离）→ 原 `test_sandbox.py`，待重写为「越界请求经 API 被拒」

**这四项不是"不用测了"，是"要换门口测"。** 属于欠账，记在这里，迁移需求 yaml 时按需补。

## 覆盖率口径随之变更

`scripts/coverage.json` + `scripts/gate_coverage.py`：

- 旧：整体行/分支 100% + 关键模块 100%（实际上是被私有函数测试撑起来的）
- 新：**公共 API 面 100%**（`ai_new/modules/*/*/__init__.py`，当前 42 个文件），行与分支都要 100%
- `private/**` 不再设门槛；整体覆盖率只打印，不进门槛
'''
io.open(os.path.join(ROOT, 'docs/test-private-removal.md'), 'w', encoding='utf-8').write(doc)
print('checks %d -> %d；文档已写' % (len(checks), len(keep)))
