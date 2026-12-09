# web（agent/web）

## 职责边界

控制台外壳：静态页面、渲染脚本、按钮/控件规格（`console.yaml`）、可点实例清单的来源。
不负责业务数据（经 demand_engine 取）、不负责状态机语义（库与规格定义）。

## 设计意图

**前端只认规格，不自带第二份需求清单**：页面渲染由 `render.js` 按 view 规格画，控件是否可点、
点后去哪都由 `console.yaml` 声明。这样"界面是否合规"可以静态校验（`gate_views`/`gate_screens`/
`gate_controls`/`gate_copy`/`gate_card_size`），而不是靠人点一遍。

前端极简、去 AI 味：网格卡只放决策信息，说明不铺正文（`gate_frontend` 管预算）。

## 不变量

1. 前端不得硬编码需求 id 清单；需求从 `demand_engine.manifest/console` 取。
2. 每个可点元素必须能映射到控件 id（`ui_inventory` 活扫描缺 id 即红）。
3. 卡片同区同高同宽；序号与内联尺寸不允许（`gate_card_size`）。
4. 文案不重复标题、不铺解释段（`gate_copy`/`gate_frontend`）。
5. `manage.html` 是唯一外壳页；新增页面走 view 规格，不新增 html 文件。

## 状态机与时序

加载外壳 → 拉规格（manifest/console/click_machine）→ 渲染 → 交互按控件状态机迁移 → 需要数据时
走 `demand_engine.run/batch/resolve`。时序要点：先规格后渲染；渲染不触发写。

## 失败与恢复

- 规格缺失：页面报"规格未下发"，不猜结构。
- 接口失败：显示错误码与重试入口，不清空已有内容。
- 排查：`python3 scripts/ui_inventory.py --check`（需起服务）→ `gate_inventory`（静态自洽）。

## 边界：不该做什么

- 不要在 js 里写业务判断（"如果是工单就显示…"）。
- 不要新增第二套样式变量；极简优先。
- 不要把说明文字塞进卡片正文。

## 改动路径

1. `agent/web/data/console/render.js`：渲染主流程。
2. `agent/web/data/console/manage.html`、`app.js`、`boot.js`：外壳与启动。
3. `agent_common/demand_engine/data/console.yaml`：控件与点击状态机规格。
4. 改完跑 `python3 scripts/gate_frontend_suite.py`（七件合一）。
