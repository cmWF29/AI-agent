---
source: scripts/smoke_boot.py
hash: 2b8c0f1542ba838ac7c577f38d99bc4c9690aa58c90fe7205c93e9120d9230f6
symbols:
- _force_utf8_stdio
- _log
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T13:04:32'
---

# smoke_boot.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

装配烟测：临时数据目录里把全部模块 import + setup 起来，验证 Win/Linux 都能装配。

## 符号

### `_force_utf8_stdio`（function）— 源码第 19 行
- 职责: Windows runner（en-US 镜像）stdio 默认 ANSI 代码页 cp1252，中文 print 会抛
- 位置: `scripts/smoke_boot.py:19`

### `_log`（function）— 源码第 43 行
- 职责: 打印并立刻 flush：CI 日志按行落盘，缓冲不会把最后一段卡住的输出藏掉。
- 位置: `scripts/smoke_boot.py:43`

### `main`（function）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `scripts/smoke_boot.py:48`
