# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_thin.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""薄读面批次：trace / tools(读) / api / health / sandbox / todo / console / demands / views。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402
from _rb import rb  # noqa: E402

TRACE_GET = rb(
    judge="命中 = 内存环形缓冲里还有这条 trace；过期即无",
    same="get 取单条瀑布，list 列请求清单，同源不同粒度",
    post="{trace, spans:[{name,start,dur,status,parent}]}",
    shape="spans 每项 name/start/dur_ms/status/parent",
    empty="没有采样到 → not_found 404",
    codes="not_found 404",
    entry="运维页点开一条请求",
    consist="id trace-get ↔ trace.get",
    owner="trace",
    unit="耗时毫秒；start 为相对偏移",
)

TRACE_LIST = rb(
    judge="清单 = 采样缓冲里的请求，按耗时倒序取前若干",
    same="list 是原始请求清单，slow 是按阶段聚合",
    post="{items:[{trace,name,dur_ms,status}], total}",
    shape="items 每条 trace/name/dur_ms/status",
    empty="今日无采样 → {items: [], total: 0}",
    codes="无自有错误码",
    entry="链路页、运维页",
    consist="id trace-list ↔ trace.list",
    owner="trace",
    lst="只回前 20 条，total 给总数",
    sort="慢请求排前面",
)

TRACE_SLOW = rb(
    judge="聚合 = 按阶段名归并同批请求，算 p50/p95/max/err",
    same="slow 是统计视图，list 是明细",
    post="{items:[{name,n,p50_ms,p95_ms,max_ms,err,samples}]}",
    shape="items 每项六键 + 代表链路",
    empty="无采样 → {items: []}",
    codes="无自有错误码",
    entry="运维页「今日请求」",
    consist="id trace-slow ↔ trace.slow",
    owner="trace",
    sort="按 p95 降序",
    unit="耗时为毫秒；n/err 为整数",
)

TOOLS_LIST = rb(
    judge="工具 = 代码里注册的内置能力清单",
    same="tools-list 列全部，position-tools 按岗位裁剪",
    post="{items:[{name,desc,deps}], total}",
    shape="items 每项 name/desc/deps",
    empty="无工具 → {items: [], total: 0}",
    codes="无自有错误码",
    entry="工具页",
    consist="id tools-list ↔ tools.list",
    owner="tools",
)

TOOLS_DEPS = rb(
    judge="依赖检查 = 每个工具声明的外部依赖是否可导入",
    same="deps 只报状态，install 才装",
    post="{items:[{name,ok,missing}]}",
    shape="items 每项 name/ok/missing",
    empty="工具无依赖 → ok 为真、missing 为空",
    codes="无自有错误码",
    entry="工具页依赖块",
    consist="id tools-deps ↔ tools.deps",
    owner="tools",
)

TOOLS_INSTALL = rb(
    judge="安装 = 对缺失依赖执行安装并回执结果",
    same="install 动环境；deps 只读检查",
    post="{ok, installed:[包], failed:[{name,error}]}",
    shape="installed/failed 两个数组",
    empty="无缺失 → 空数组成功",
    codes="无自有错误码：失败进 failed",
    entry="工具页「安装缺失依赖」",
    consist="id tools-install ↔ tools.install_missing",
    owner="tools",
    hidden="有副作用：装依赖会改运行环境",
)

API_SNAP = rb(
    judge="快照 = 当前注册路由的方法/路径/归属模块清单",
    same="snapshot 是路由全量，demands-list 是需求全量",
    post="{items:[{route,module,kind}], count}",
    shape="items 每项 route/module/kind",
    empty="无路由 → {items: [], count: 0}",
    codes="无自有错误码",
    entry="契约页、门禁巡检",
    consist="id api-snapshot ↔ api.snapshot",
    owner="api",
    lst="全量返回",
    sort="按路由名字典序",
)

API_NOTIFY = rb(
    judge="通知成功 = 事件按约定投递给订阅方；无订阅方即空操作",
    same="notify 是事件投递，不是 HTTP 路由",
    post="{ok, delivered:[订阅方]}",
    shape="{ok, delivered}",
    empty="无订阅 → delivered 为空数组",
    codes="无自有错误码",
    entry="内部事件总线",
    consist="id api-notify ↔ 事件声明（本需求无路由，只有约定）",
    owner="api",
    order="声明在 events，投递由事件层完成",
    inp="事件名与负载由发布方给",
    hidden="无落盘；投递失败只记事件层日志",
    auth="内部调用",
)

HEALTH_LIVE = rb(
    judge="存活 = 进程能响应且时钟可取",
    same="live 只报活着，self 报依赖健康",
    post="{ok, ts}",
    shape="{ok:bool, ts}",
    empty="不适用",
    codes="无自有错误码",
    entry="探针与运维页",
    consist="id health-live ↔ health.live",
    owner="health",
    order="clock.now → health.live",
)

HEALTH_SELF = rb(
    judge="自检 = 各依赖探针全部 ok 才算健康",
    same="self 是聚合，live 是单点",
    post="{ok, checks:[{name,ok,detail}], host}",
    shape="checks 每项 name/ok/detail",
    empty="无探针 → checks 为空数组",
    codes="无自有错误码：结果进 checks",
    entry="运维页与启动自检",
    consist="id health-self ↔ health.assemble",
    owner="health",
    order="跑各探针 → host.info → clock.now → assemble",
)

SB_CAP = rb(
    judge="能力 = 当前平台支持的隔离手段集合（winjob/rlimit/namespace 等）",
    same="capability 报能力，plan 给执行方案",
    post="{items:[{kind,supported,detail}]}",
    shape="items 每项 kind/supported/detail",
    empty="无能力 → 空数组（视为只能裸跑）",
    codes="无自有错误码",
    entry="启动自检、沙箱页",
    consist="id sandbox-capability ↔ sandbox.capability",
    owner="sandbox",
)

SB_PLAN = rb(
    judge="方案 = 按能力与请求限制算出实际生效的隔离参数",
    same="plan 只算不执行",
    post="{plan:{limits,isolation,fallback}}",
    shape="plan 三键",
    empty="无可用隔离 → fallback 标裸跑",
    codes="no_capability 409",
    entry="执行前规划",
    consist="id sandbox-plan ↔ sandbox.plan",
    owner="sandbox",
)

TODO_CTX = rb(
    judge="上下文 = 把 todos 清单压成模型可读的短块",
    same="context 只读成形，todo-write 才改清单",
    post="{text, open:[...], done:[...]}",
    shape="text 为拼接块；open/done 为条目数组",
    empty="无 todo → text 空串",
    codes="无自有错误码",
    entry="会话驱动组装提示词",
    consist="id todo-context ↔ todos.context",
    owner="todos",
)

CONSOLE_CHROME = rb(
    judge="外壳 = 菜单、面包屑与页面注册表",
    same="chrome 是壳，某页的 view 是内容",
    post="{menu, routes, pages}",
    shape="menu/routes/pages 三块",
    empty="无页面 → 三块为空",
    codes="无自有错误码",
    entry="前端首屏",
    consist="id console-chrome ↔ demand_engine.chrome",
    owner="demand_engine",
)

CONSOLE_SHELL = rb(
    judge="页面壳 = 当前路由对应的视图声明与取数清单",
    same="shell 按路由给一页，chrome 给全局",
    post="{view, data:[demand]}",
    shape="view 为区块声明，data 为取数别名",
    empty="路由不存在 → not_found 404",
    codes="not_found 404",
    entry="前端路由切换",
    consist="id console-shell ↔ demand_engine.console",
    owner="demand_engine",
)

D_LIST = rb(
    judge="清单 = 全部需求声明（id/title/tags/是否 callable）",
    same="list 是需求清单，manifest 是编译结果",
    post="{items:[{id,title,tags,callable}]}",
    shape="items 每项 id/title/tags/callable",
    empty="无需求 → {items: []}",
    codes="无自有错误码",
    entry="契约页",
    consist="id demands-list ↔ demand_engine.list",
    owner="demand_engine",
    sort="按 id 字典序",
)

D_MANIFEST = rb(
    judge="清单 = 每条需求编译出的调用序列与偏差",
    same="manifest 是编译结果，list 是声明",
    post="{items:[{id,calls,drift}], count}",
    shape="items 每项 id/calls/drift",
    empty="没有编译结果 → 空清单], count: 0}",
    codes="无自有错误码",
    entry="契约页需求清单",
    consist="id demands-manifest ↔ demand_engine.manifest",
    owner="demand_engine",
    sort="偏差非 0 优先",
)

V_INDEX = rb(
    judge="索引 = 视图注册表（key/menu/heading）",
    same="views-index 是索引，views-list 是平铺列表",
    post="{items:[{key,heading,menu}]}",
    shape="items 每项 key/heading/menu",
    empty="无视图 → {items: []}",
    codes="无自有错误码",
    entry="前端菜单装配",
    consist="id views-index ↔ demand_engine.views_index",
    owner="demand_engine",
)

V_LIST = rb(
    judge="列表 = 全部 view 需求声明",
    same="list 与 index 同源，粒度不同",
    post="{items:[{id,key,heading}]}",
    shape="items 每项 id/key/heading",
    empty="无视图 → {items: []}",
    codes="无自有错误码",
    entry="契约页视图清单",
    consist="id views-list ↔ demand_engine.list(view)",
    owner="demand_engine",
)

for name, ans in [
    ("trace-get", TRACE_GET), ("trace-list", TRACE_LIST), ("trace-slow", TRACE_SLOW),
    ("tools-list", TOOLS_LIST), ("tools-deps", TOOLS_DEPS), ("tools-install", TOOLS_INSTALL),
    ("api-snapshot", API_SNAP), ("api-notify", API_NOTIFY),
    ("health-live", HEALTH_LIVE), ("health-self", HEALTH_SELF),
    ("sandbox-capability", SB_CAP), ("sandbox-plan", SB_PLAN),
    ("todo-context", TODO_CTX), ("console-chrome", CONSOLE_CHROME), ("console-shell", CONSOLE_SHELL),
    ("demands-list", D_LIST), ("demands-manifest", D_MANIFEST),
    ("views-index", V_INDEX), ("views-list", V_LIST),
]:
    print(name, apply(name, ans))
