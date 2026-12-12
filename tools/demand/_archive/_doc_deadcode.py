# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_doc_deadcode.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""统计清理后死代码门禁的暴露面，并写进清理文档。"""
import io
import re
import subprocess

ROOT = r'E:\AI\hive-ai'
out = subprocess.run(['python', 'scripts/gate_deadcode.py'], cwd=ROOT,
                     capture_output=True, text=True).stdout
lines = [l for l in out.splitlines() if '全仓无引用' in l]
prod = [l for l in lines if '/agent_test/' not in l]
test = [l for l in lines if '/agent_test/' in l]
print('死代码总数=%d（产品代码 %d / 测试代码 %d）' % (len(lines), len(prod), len(test)))
names = [re.search(r'private[_/](\S+?)\.py:\d+ (\w+)', l).groups() for l in prod
         if re.search(r'private[_/](\S+?)\.py:\d+ (\w+)', l)]
print('样例:', names[:10])

doc = ROOT + r'\docs\test-private-removal.md'
s = io.open(doc, encoding='utf-8').read()
s = s.rstrip('\n') + '''

## 清理后暴露出来的死代码（重要）

删掉私有测试后跑 `scripts/gate_deadcode.py`，红了：**%d 个符号"全仓无引用"**（其中产品代码 %d 个、测试辅助函数 %d 个）。

这不是删坏了，这是删对了：
这些私有函数在生产代码里没有任何调用点，唯一的"引用者"就是刚被删掉的私有测试。
测试在给死代码续命——有测试、有覆盖率、有绿色 CI，但它根本不在任何需求的执行路径上。

样例：`sessions/private/_archive.py:86 archive_merge`、`sandbox/private/_winpath.py:125 guard_rel`、
`agent_common/host/private/_profile.py:53 resolve_layered`、`demand_engine/private/_engine.py:513 set_enabled`、
`agent_common/graph/private/_pure.py:110 step_limit`。

处置：不做白名单豁免。要么它被某条需求的 `do` 树真正调用，要么它该删。这是需求迁移时要一并裁决的事。
''' % (len(lines), len(prod), len(test))
io.open(doc, 'w', encoding='utf-8').write(s)
print('doc updated')
