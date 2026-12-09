# archive（agent_common/archive）

## 职责边界

归档读写：绝对路径解析（`archive.resolve_abs`）、历史版本读取、只读归档视图。不负责业务归档策略
（何时归档由 sessions/projects 决定）。

## 设计意图

归档必须**只读**：归档是"已发生事实"的快照，允许改归档等于允许改历史。读取时保留原始路径解析，
是为了让回执能定位到"哪一天哪一次"的产物。

## 不变量

1. 归档目录内只允许读，写操作一律拒绝（`archive_readonly` 用例覆盖）。
2. 路径解析必须归一化并限制在归档根内，拒绝 `..` 与空字节。
3. 归档内容不改写（搬运即原字节）。
4. 读取按需：大文件按区间读，不整包载入内存。

## 状态机与时序

归档写入（由 store.archive）→ 归档可读 →（清理由归档保留策略处理）。

## 失败与恢复

- 读取越界：直接拒绝并给原因，不"尝试就近目录"。
- 归档缺失：返回明确 code，不返回空内容冒充成功。

## 边界：不该做什么

- 不要在归档上实现"就地修补"。
- 不要把归档当主存储。

## 改动路径

1. `agent_common/archive/__init__.py`：`archive.resolve_abs`。
2. `agent_common/archive/private/`：路径解析与只读读取。
3. 改完跑 `python3 scripts/run_tests.py --modules test_archive`。
