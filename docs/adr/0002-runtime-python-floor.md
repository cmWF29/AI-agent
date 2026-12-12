# 0002 运行时解释器下限与本地/CI 版本对齐

## 上下文

`agent_start.py` 新增启动版本守卫（契约 O11：低于下限必须启动即失败），下限写成 `MIN_PYTHON = (3, 13)`。
但仓库里其它三处环境口径仍是 3.11：

- `.python-version` = 3.11（开发机/工具链钉死文件）
- `.github/workflows/*.yml` 的 `python-version: "3.11"`（9 处）
- 已部署的 VPS（Ubuntu 20.04）只有 python3.8，deadsnakes 在 focal 上不提供 3.13

结果：契约说 3.13，CI 与本地钉死 3.11，VPS 连 3.11 都没有。谁都能"绿"，但绿的是另一套解释器，
等于没有验证真实运行时。

## 决定

1. **保留 3.13 作为唯一运行时下限**。O11 的判据（不满足即启动失败、并给出最低版本）已经写进
   `platform-contract.yaml`、题库与答案形状门禁，下限是被门禁钉住的契约，不为了实现方便下调。
2. `.python-version` 改为 `3.13`；CI 九个工作流的 `python-version` 全部改为 `3.13`。
   本地、CI、两台部署机从此跑同一解释器。
3. VPS 用 **python-build-standalone**（官方 CPython 免编译构建）装到 `/opt/python313`，
   不改发行版自带 python3；Windows 用 winget 装用户级 Python 3.13（`%LOCALAPPDATA%\Programs\Python\Python313`）。
   两处都不动系统解释器，避免影响机器上别的服务。

## 后果

- CI 的绿才是"生产解释器上的绿"。代价是 CI 镜像要拉 3.13，首次运行需要预热缓存。
- 3.13 下限把"老发行版 + 系统 python3"这条最省事的路堵死；升级路径是装独立解释器，
  而不是把下限往回改。
- `.python-version` 不再能当"最低版本"读：它表示"开发/CI 使用的版本"，最低版本只认
  `agent_start.MIN_PYTHON` 与 `platform-contract.yaml` 的依赖基线句。两处任何一处改了，另一处必须同改。

## 被否方案

- **把 MIN_PYTHON 降回 3.11**：等于为了让 VPS 少装一个解释器而改契约，违反"门禁不可反向工程"，
  而且 3.11 从未被 O11 的题库覆盖。
- **VPS 上升级到 Ubuntu 24.04**：为拿一个解释器换整个发行版，风险与收益不匹配。
- **CI 继续 3.11、只在本机 3.13**：两套解释器各绿各的，等于放弃"本地与 CI 同一套门禁"。