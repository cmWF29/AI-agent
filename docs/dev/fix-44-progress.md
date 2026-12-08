# 44 条缺陷修复进度（防中断锚点）

> 本文件是唯一进度真相。每完成一条就改本行状态并写证据（用例名 + 命令原文 + 退出码）。
> 会话中断后从这里恢复，不要凭记忆重推。

## 完成定义

一条算 done 必须同时满足：
1. 有会红的回归用例（修前红、修后绿），用例名写在本行；
2. 生产代码改到，且不留 `except: pass` 之类的新静默分支；
3. `python scripts/precheck.py --only <相关门禁> --fast` 通过。

## 状态表

| # | 问题 | 状态 | 证据 |
|---|---|---|---|
| 1 | store 读写路由匿名可达 | DONE | `_panel.py` `_HTTP_INTERNAL` 全集；`test_store_panel.test_setup_and_helpers` |
| 2 | walk/walk_text pattern 越界 | DONE | `_docpath.guard_pattern`；`test_store_misc_edges.test_pattern_rejections`（8 形态） |
| 17 | 坏输入静默吞并落盘 | DONE | `_server.py` 非 dict → 400 `bad_body`；`test_http_server.test_non_object_body_rejected_not_silently_emptied` |
| 22 | 超大请求被吞 | DONE | `max_body_bytes` 1MB；`test_http_server.test_oversize_body_rejected`（2MB → 413） |
| 44 | 默认免鉴权对外敞口 | DONE | `_server.setup` 非回环 + 免鉴权 → RuntimeError |
| 18 | 裸路由直调假成功 | DONE | `_registry._authorize` 增 `platform:http` 准入；业务路由不在 `platform-routes.yaml` → 400 `no_effect_context`；`test_core.test_auth_login_demand_is_public` 区分闸拒绝与业务 401 |
| 19 | 幂等台账脱钩 | PENDING | — |
| 20 | 业务失败空错误串 | DONE | `ApiError` 空 message 构造即 ValueError；`_server` 业务 ok:false → 按业务 status/code 映射 4xx/5xx；`test_core.test_auth_login_throttles_repeated_failures_by_peer` 断言 401 |
| 23 | 启动弄脏 git 工作区 | DONE | `api/data/gen/` 入 `.gitignore` 并 `git rm --cached`：bindings.yaml 是每次装配重编的编译产物（route_literals 随源码变） |
| 5 | runtime.stop 超时当收尾 | PENDING | — |
| 6 | 同 key 二次 dispatch 并发 | PENDING | — |
| 7 | dispatch slot 所有权竞态 | PENDING | — |
| 8 | spawn 不拦 in-flight | PENDING | — |
| 9 | freeze 旧快照写回 | PENDING | — |
| 10 | note_write 回退状态 | PENDING | — |
| 11 | talk 收尾窗口覆盖 | PENDING | — |
| 12 | timer 并发丢更新 | PENDING | — |
| 13 | channel seq 重号 | PENDING | — |
| 14 | defer 先摘后派 | PENDING | — |
| 24 | 并发渲染竞态 | PENDING（随 F 消解） | — |
| 25 | restorePage 不恢复版式 | PENDING（随 F 消解） | — |
| 31 | LAZY_TREE 只增不减 | PENDING（随 F 消解） | — |
| 26 | 轮询断链 | PENDING | — |
| 27 | 非工单视图无草稿 SSE | PENDING | — |
| 28 | 乐观发送丢消息 | PENDING | — |
| 29 | 401 当成功 | PENDING | — |
| 30 | 澄清卡静默失败 | PENDING | — |
| 32 | table 排序 dir 恒 0 | PENDING | — |
| 33 | logout 双绑定 | PENDING | — |
| 21 | 全 YAML 无协商 | PENDING | — |
| 37 | app.jsonl 不存在 | PENDING | — |
| 38 | trace 埋点空转 | PENDING | — |
| 42 | 一进程四 python 无说明 | PENDING | — |
| 43 | 启动日志一行 | PENDING | — |
| 34 | README 路由不符 | PENDING | — |
| 35 | 需求数 113 vs 204 | PENDING | — |
| 36 | DSL 禁令过时 | PENDING | — |
| 39 | test_start docstring 错名 | PENDING | — |
| 40 | 验收零覆盖真实 HTTP | PENDING | — |
| 41 | 前端无浏览器级测试 | PENDING | — |
| F | 整页 innerHTML 重建 | PENDING | — |

## 门禁同步状态

- `scripts/precheck.py`：已建，读 ci.yml 清单、锁 3.11、diff 覆盖率同口径
- ci.yml 缺 `gate_implicit_defaults` / `gate_levels`：待补
- CI 各 job 改调 precheck：待改
- `gate_docsync` 红（precheck.py 缺镜像）：待 gen_docs
- `gate_inventory` 红（sig 过期）：待 ui_inventory

## 恢复命令

```powershell
cd E:\AI\hive-ai
C:\Python311\python.exe scripts\precheck.py --fast        # 静态门禁全跑（本地=CI 口径）
C:\Python311\python.exe scripts\precheck.py --only gate_docsync.py
C:\Python311\python.exe scripts\run_tests.py --modules test_store_panel,test_http_server
```

跑全量（收口前最后一次）：

```powershell
C:\Python311\python.exe scripts\precheck.py            # 含两分片单测 + 覆盖率 + diff 覆盖率
```
