# ADR 0005：控制台四条已知缺陷的判据与改法

- 状态：已采纳（2026-12-12）
- 背景：交接文档 §7.4 列了四条"能从用户视角看见"的缺陷，并规定每条要先用需求钉住
  期望，再改实现，验收按用户视角走。

## 逐条决定

### 1. 退役视图静默回落（`?view=code-doc` → 项目页）

改法：`demand_engine.resolve` 不再把不认识的视图键换成默认页，而是回同一份响应：

- 退役键（需求里声明 `retired` + `view_key`）→ 回 `retired: {key, reason, migration,
  alternative, alternative_label}`；
- 其余未知键 → 回 `unknown: true`；
- 两者 HTTP 都 200、`view` 仍是请求的那一个键，前端原地渲染说明卡并保留地址。

判据：页面出现「该视图已退役」+ 替代入口链接；未知视图出现「未知视图」错误页；
不出现"点进去却在项目页"的静默换页。

被否：在前端维护一份退役表（视图名又被复制到前端，和"前端不内置业务"冲突）。

### 2. 秘书队列空态误报

改法：`view-project-detail` 的 queue 区块拆成 `empty.text`（暂无秘书队列）与
`error.text`（读取失败，点开仍可查看）；`render.js` 的 `queueState()` 区分
`missing`（数据源没回来）与 `empty`（回来了但一条没有）。

判据：队列 0 条时出现「暂无秘书队列」且**不**出现"读取失败"；取数失败才出现失败文案，
两种情况下"点开仍可看"的入口都在。

### 3. 需求三口径不一致（页面 206 / 门禁 201 / 磁盘 204）

改法：`demand_engine.manifest` 给每条需求补 `status: active|retired|disabled`，
并回 `counts` 三档；`view-arch` 的计数行改成
「在役 X / 退役 Y / 禁用 Z（合计 N 条）」。

判据：页面上的三个数各自可解释，且 `在役 + 退役 + 禁用 = 合计`；门禁只数在役可调，
磁盘只数文件份数——三者不再互相冒充，口径写进 `docs/demand-counts.md`。

被否：把 manifest 过滤成只发在役（退役记录就查不到了），或让门禁去数退役（门禁失去
"这条需求真能跑"的含义）。

### 4. 冷缓存首屏 10s

改法：登录页不再拉 shoelace（此前要等 350+ 个 chunk 才把 `sl-input` 水合出来），
表单换成原生 `input`/`button` + 静态兜底文案；控制台 `#view-body` 首屏放纯 CSS 骨架屏。

判据：冷缓存（清 HTTP 缓存）首访登录页，HTML 到达即可输入并提交；控制台首屏先出骨架，
不出现长时间空白。

被否：只加骨架屏不动 shoelace（输入框仍然要等水合，首图仍是 10s）；把 shoelace 预加载
（chunk 数量不变，只是更早开始下载）。

## 影响

- `scripts/verify_api_e2e.py::scenario_retired_view` 的期望从"回退到默认页并带
  `fallback_from`"改成"保留 view 键 + retired/unknown 标记"。
- 新增 `ai_new/modules/agent_test/private/test_console_view_notice.py` 钉住四条判据。