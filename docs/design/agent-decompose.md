# decompose（agent/decompose）

## 职责边界

把技能/需求描述拆成可安装的技能：run（拆解）、install（落库）、inspect（检查）、deps_install
（依赖安装）、register（登记）、status（进度）。不负责模型调用细节（llm）、不负责岗位库读取（library）。

## 设计意图

拆解与安装分开，是因为拆解是"模型产物 + 人工可读"，安装才是"改库"。先落草稿再安装，能在
安装失败时保住草稿，避免"拆了半天全丢了"。

## 不变量

1. 安装是原子动作：要么完整落库，要么保持草稿；不允许半装。
2. 安装前必须 inspect 通过（文件齐、脚本可解析、依赖已声明）。
3. 依赖安装必须显式（`deps_install`），不允许安装过程"顺手 pip install"。
4. 同名技能覆盖需显式确认；默认保留旧版本。
5. 拆解输入来自需求/技能规格，不在代码里硬编码模板。

## 状态机与时序

draft → inspect →（deps 安装）→ install → registered → 可用。
时序：先 inspect 后 install；install 成功才 register。

## 失败与恢复

- inspect 失败：返回具体缺项（文件/脚本/依赖），草稿保留。
- install 失败：回滚到"未安装"，不留半套文件；重试幂等。
- 排查：`decompose.status` 看阶段；`decompose.inspect` 看缺什么。

## 边界：不该做什么

- 不要在拆解里直接写库。
- 不要跳过依赖声明"能跑就行"。
- 不要让拆解改岗位定义（那是 library）。

## 改动路径

1. `agent/decompose/__init__.py`：六个路由与阶段推进。
2. `agent/decompose/private/`：拆解产物校验与文件组装。
3. 改完跑 `python3 scripts/run_tests.py --modules test_decompose`。
