---
source: scripts/node_agent.py
hash: 037525f9997ff5d9e2273d31abc2880f3c8e795c2d980c6bc2b5feb73adbb161
symbols:
- host_capacity
- host_load
- log_message
- _json
- do_GET
- do_POST
- main
generated: gen_docs.py v1
updated_at: '2026-12-04T22:57:34'
---

# node_agent.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

常驻执行节点进程：真实监听端口、上报真实宿主容量、接收并执行真实作业。

## 符号

### `host_capacity`（function）
- 职责: 读宿主真实容量：CPU 核数、物理内存、工作目录所在盘余量。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `host_load`（function）
- 职责: 读宿主真实负载采样（1 分钟均值），附当前在跑作业数。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `log_message`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_json`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `do_GET`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `do_POST`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `main`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
