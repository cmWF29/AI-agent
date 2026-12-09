---
source: ai_new/modules/agent_test/private/test_cloud_pure_edges.py
hash: 6e6be381f1c2a304381bed412c8906b81f660fce9749e25790c14d1dd07fefd3
symbols:
- __init__
- call
- __init__
- test_seal_b64_encode_failure
- test_generate_key_file_write_failure_cleans_tmp
- test_generate_key_file_replace_failure_without_tmp
- test_generate_key_file_oserror_mapped
- _payload
- test_bad_provider
- test_unknown_category
- test_bad_conflict_policy
- test_bad_root_dir
- test_valid_profile_passes
- test_project_sync_view_included_and_excluded
- test_host_with_port
- test_sync_without_checksum
- test_sync_tree_copy_failure
- test_sync_tree_delete_propagates
- setUp
- tearDown
- test_transcribe_empty_parts
generated: gen_docs.py v1
updated_at: '2026-11-26T11:20:49'
---

# test_cloud_pure_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

cloud 纯计算/封装/rsync/守卫与 ASR 识别残余分支。

## 符号

### `__init__`（method）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:29`

### `call`（method）— 源码第 33 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:33`

### `__init__`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:49`

### `test_seal_b64_encode_failure`（method）— 源码第 54 行
- 职责: 信封成形阶段 base64 失败：显式报错，不吞成空串。
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:54`

### `test_generate_key_file_write_failure_cleans_tmp`（method）— 源码第 62 行
- 职责: 密钥落盘中途异常：临时文件被清掉，异常原样上抛。
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:62`

### `test_generate_key_file_replace_failure_without_tmp`（method）— 源码第 75 行
- 职责: 改名阶段先丢临时文件再失败：清理分支按“不存在”走，异常仍上抛。
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:75`

### `test_generate_key_file_oserror_mapped`（method）— 源码第 93 行
- 职责: 目录建不出来：OSError 归一成 master_key_missing 稳定错误码。
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:93`

### `_payload`（function）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:107`

### `test_bad_provider`（method）— 源码第 123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:123`

### `test_unknown_category`（method）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:128`

### `test_bad_conflict_policy`（method）— 源码第 132 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:132`

### `test_bad_root_dir`（method）— 源码第 136 行
- 职责: root_dir 含穿越段：委托 key 校验拒绝，不再靠前缀判断。
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:136`

### `test_valid_profile_passes`（method）— 源码第 141 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:141`

### `test_project_sync_view_included_and_excluded`（method）— 源码第 146 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:146`

### `test_host_with_port`（method）— 源码第 158 行
- 职责: host:port 形式剥端口再判私网；公网域名的端口不误伤。
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:158`

### `test_sync_without_checksum`（method）— 源码第 167 行
- 职责: checksum=False 时命令行不带 --checksum，其余开关照旧。
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:167`

### `test_sync_tree_copy_failure`（method）— 源码第 187 行
- 职责: 复制阶段 OSError 归一成 rsync_error，带原始细节。
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:187`

### `test_sync_tree_delete_propagates`（method）— 源码第 203 行
- 职责: delete=True 且源为目录内容形式：目标侧多出的文件与子目录一并删掉。
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:203`

### `setUp`（method）— 源码第 227 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:227`

### `tearDown`（method）— 源码第 232 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:232`

### `test_transcribe_empty_parts`（method）— 源码第 235 行
- 职责: 识别器分片与收尾都返回空文本：结果为空串而不是拼出空洞。
- 位置: `ai_new/modules/agent_test/private/test_cloud_pure_edges.py:235`
