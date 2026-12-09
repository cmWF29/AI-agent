"""核心流程冒烟：真实装配（临时 data 目录）+ HTTP 端到端。

业务闭环一律走需求入口（demand_engine.run），模块能力只在纯形状/守卫层做单点断言。
"""
import yaml
import os
import http.client
import socket
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.boot.private._boot import _build as build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from ai_new.modules.agent.auth.private import _pure as auth_pure  # noqa: E402
from ai_new.modules.agent.library.private import _pure as lib_pure  # noqa: E402
from ai_new.modules.agent.decompose.private import _pure as decompose_pure  # noqa: E402
from ai_new.modules.agent.sessions.private import _run_pure as sess_run  # noqa: E402
from ai_new.modules.agent import sessions as sess_mod  # noqa: E402
from ai_new.modules.agent.sessions.private import _pure as sess_pure  # noqa: E402
from ai_new.modules.agent.tickets.private import _pure as ticket_pure  # noqa: E402
from ai_new.modules.agent.projects.private import _pure as projects_pure  # noqa: E402
from ai_new.modules.agent_common.react.private import _pure as react_pure  # noqa: E402
from ai_new.modules.agent_common.tools.private import _pure as tools_pure  # noqa: E402
from ai_new.modules.agent_common.host.private import _probe as host_probe  # noqa: E402
from _fixtures import stage, write_config  # noqa: E402
import _fixtures  # noqa: E402


class FakeNet:
    """测试用传输：不联网，按 OpenAI SSE 的形状回一段事件列表（编排和编解码都真跑）。"""

    def __init__(self):
        self.calls = 0

    def __call__(self, ctx, payload):
        self.calls += 1
        return {"ok": True, "status": 200, "headers": {},
                "items": [{"choices": [{"delta": {"content": "（测试）已完成。"},
                                        "finish_reason": "stop"}]}]}


def _fn_lits(node, out):
    """需求里 `fn: {lit: 路由}` 是锁内回调，也是被编排的能力，不能算孤儿路由。"""
    if isinstance(node, dict):
        fn = node.get("fn")
        if isinstance(fn, dict) and fn.get("lit"):
            out.add(str(fn["lit"]))
        for v in node.values():
            _fn_lits(v, out)
    elif isinstance(node, list):
        for v in node:
            _fn_lits(v, out)


def _demand_bound_routes():
    """需求 do 树编排的路由 ∪ 已编排聚合能力的内部路由（B1 下沉，见 capability-routes.yaml）。"""
    from ai_new.modules.agent_common.demand_engine.private import _lang
    demand_bound = set()
    demands = _fixtures.module_data("agent_common", "demand_engine") / "demands"
    for path in sorted(demands.glob("*.yaml")):
        rec = yaml.safe_load(path.read_text(encoding="utf-8"))
        demand_bound.update(_lang.routes_of(rec.get("do")))
        _fn_lits(rec.get("do"), demand_bound)
    cap_path = ROOT / "ai_new/modules/agent_common/api/data/capability-routes.yaml"
    internal = set()
    if cap_path.is_file():
        manifest = yaml.safe_load(cap_path.read_text(encoding="utf-8")) or {}
        for name, spec in (manifest.get("capabilities") or {}).items():
            if name in demand_bound:
                internal.update(spec.get("calls") or [])
    return demand_bound | internal


class CoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 后台会话收尾与临时目录删除存在毫秒级竞态；清理失败不能把整轮回归判红。
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        root = Path(cls.tmp.name)
        stage(root)
        write_config(root, {
            "server": {"host": "127.0.0.1", "port": 0, "token": "t"},
            "llm": {"base_url": "http://stub.local/v1", "api_key": "k", "model": "stub"},
            "tickets": {"stall_check": {"enabled": False}},
        })
        os.environ["AI_NEW_DATA"] = str(root)
        cls.ctx = Context(root)
        cls.loaded = build(cls.ctx)
        cls.fake_net = FakeNet()
        cls.ctx.api.substitute("net.request", cls.fake_net)
        cls.ctx.api.substitute("net.request_stream", cls.fake_net)
        cls.server = cls.ctx.http
        cls.port = cls.server.server_address[1]
        # 种子会话（模块自带样例）：用例间隔离时保留，其余用例自建的会话一律清掉。
        seed_dir = ROOT / "ai_new" / "modules" / "agent" / "logs" / "data" / "sessions"
        cls.seed_session_ids = {p.stem for p in seed_dir.glob("*.yaml")} if seed_dir.is_dir() else set()

    @classmethod
    def tearDownClass(cls):
        rt = getattr(cls.ctx, "runtime", None)
        if rt is not None:
            for key in list(rt.active_keys()):
                rt.stop(key)
        cls.server.shutdown()
        cls.server.server_close()
        os.environ.pop("AI_NEW_DATA", None)
        cls.tmp.cleanup()

    def setUp(self):
        """用例隔离：先收口前序用例后台派发的会话任务，再清掉非种子会话记录，
        避免残留在途状态串扰后续 resume 计数 / spawn 同岗复用判定。"""
        rt = getattr(self.ctx, "runtime", None)
        if rt is not None:
            for key in list(rt.active_keys()):
                rt.stop(key)
            # 钩子轮询线程每 2s 会把延迟点领走：计数断言必须由用例自己 drain，
            # 否则 pending() 是竞态（慢机器上断言前被领走/派发后又入队）。
            # 轮询本身的行为由 test_runtime_core 单独覆盖。
            rt.stop_hook_poller()
        for rel in self._glob("agent/logs", "sessions/*.yaml"):
            sid = str(rel).rsplit("/", 1)[-1].rsplit(".", 1)[0]
            if sid not in self.seed_session_ids:
                self.ctx.api.call("store.remove",
                                  {"module": "agent/logs", "path": rel})

    # ---- 架构不变量 ----

    def test_every_registered_route_declares_contract(self):
        """消息结构是数据：注册的每条路由都要在模块 data/api.yaml 里声明收发字段。"""
        contracts = self.ctx.api._load_contracts()
        missing = sorted(name for name in self.ctx.api._routes if name not in contracts)
        self.assertEqual(missing, [], "这些路由没有消息契约（去补模块 data/api.yaml）: %s" % missing)
        dead = sorted(r for r in contracts if r not in self.ctx.api._routes)
        self.assertEqual(dead, [], "契约里写了没注册的路由（发出去了就是死名）: %s" % dead)

    def test_call_identity_is_judged_by_ledger(self):
        """调用方身份不是自报的：handler 执行期按所属模块判定；跨模块直调必须登记。"""
        from ai_new.modules.agent_common.api.private import _registry as reg
        ctx = self.ctx
        token = reg._SCOPE.set("probe")
        try:
            # 未登记：业务模块越界直调，enforce 下拒绝
            with self.assertRaises(Exception) as caught:
                ctx.api.call("health.live", {}, caller=None, direct=True)
            self.assertEqual(getattr(caught.exception, "code", ""),
                             "internal_call_unregistered")
            # 登记后放行：台账是显式的，不是后门
            ctx.api._calls = {"probe": ("health",)}
            ctx.api._calls_seen = len(ctx.loaded)
            self.assertTrue(ctx.api.call("health.live", {}, caller=None, direct=True)["ok"])
        finally:
            reg._SCOPE.reset(token)
            ctx.api._calls = None
            ctx.api._calls_seen = -1
        # 平台身份（远端服务端/HTTP 闸）不受台账限制
        self.assertTrue(ctx.api.call("health.live", {}, caller="platform:test",
                                     direct=True)["ok"])

    def test_contract_enforces_required_fields(self):
        """enforce 模式下缺必填字段直接拒；warn 模式只留证据，不改变行为。"""
        route = self.ctx.api._routes["store.read"]
        handler = route["fn"]
        ctx = self.ctx
        # warn（默认）：缺字段照跑，但留证据
        ctx.api._warned.clear()
        payload = {"module": "agent", "path": "not-exist.yaml"}
        ctx.api.call("store.read", payload, caller=None, direct=True)
        self.assertEqual(ctx.api._warned, [], "这条路由不该有必填字段告警")
        # enforce：造一个缺失必填的调用，确认门禁会拒
        ctx.cfg.setdefault("api", {})["contract_mode"] = "enforce"
        try:
            with self.assertRaises(ctx.ApiError) as caught:
                ctx.api._check("store.read", {})
            self.assertEqual(getattr(caught.exception, "code", ""), "bad_payload")
        finally:
            ctx.cfg["api"]["contract_mode"] = "warn"

    def test_all_modules_loaded(self):
        expect = {"config", "store", "hooks", "demand_engine", "api", "tools", "llm", "react",
                  "knowledge", "artifacts", "library", "sessions", "projects",
                  "tickets", "health", "ops", "web", "http",
                  "channel", "net", "host", "codec", "clock", "auth", "runtime", "exec",
                  "decompose", "asr", "logs", "todos", "trace",
                  "archive", "cloud", "graph", "nodes", "sandbox", "secretary", "timer",
                  "plat", "scope", "memory"}
        self.assertEqual(set(self.loaded), expect)

    def test_modules_have_no_log_capability(self):
        """ctx 上没有日志：记日志是运维的业务，模块只能 emit hook。"""
        self.assertFalse(hasattr(self.ctx, "log"), "ctx 不该有 log 能力")
        self.assertFalse(hasattr(self.ctx, "bus"), "ctx 不该有总线能力")
        self.assertTrue(hasattr(self.ctx, "hooks"), "ctx 应该有 hooks 能力")

    def test_api_executor_pool_capacity_is_configured(self):
        """api-loop 桥接执行器是有界池，容量由 config.runtime.api_workers 显性声明。

        并发建单在执行器线程内回投 loop 跑嵌套需求；池容量必须留足并发+嵌套余量，
        否则执行器线程被占满、嵌套协程拿不到线程形成循环等待。
        """
        import concurrent.futures
        loop = self.ctx.api._ensure_loop()
        executor = loop._default_executor
        self.assertIsInstance(executor, concurrent.futures.ThreadPoolExecutor)
        expect = self.ctx.api._cfg_int("api_workers", 32)
        self.assertEqual(executor._max_workers, expect)
        self.assertGreaterEqual(expect, 16)

    def test_runtime_hook_points_match_static_scan(self):
        """运行期的点必须等于静态扫描出来的点：否则静态图就是在骗人。"""
        from ai_new.modules.agent_common.boot.private._boot import _plan
        static = set(_plan()["hooks"]["declared"])
        runtime = {p["name"] for p in self.ctx.api.call("hooks.points")}
        self.assertEqual(runtime, static)

    def test_demand_calls_bind_to_real_routes(self):
        """需求绑定的 func 必须真注册：改函数名/删函数，静态和运行期都躲不过。"""
        from ai_new.modules.agent_common.demand_engine.private import _lang
        # 需求是进程内调用：internal 只表示“HTTP 不放行”，不代表没注册。
        # 所以这里对注册表全集断言，而不是对外可见的 routes() 目录。
        meta = set(self.ctx.api._routes)
        problems = []
        for path in sorted(_fixtures.module_data("agent_common", "demand_engine")
                           .joinpath("demands").glob("*.yaml")):
            rec = yaml.safe_load(path.read_text(encoding="utf-8"))
            for route in _lang.routes_of(rec.get("do")):
                if route not in meta:
                    problems.append("%s 调了不存在的 func: %s" % (rec.get("id"), route))
        self.assertEqual(problems, [], "需求绑定了不存在的功能: %s" % problems)

    def test_demand_test_map_is_fresh(self):
        """需求 ↔ 用例映射是算出来的，不是手写的：表过期即失败。"""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "gate_demand_tests", ROOT / "scripts" / "gate_demand_tests.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.problems(), [],
                         "需求↔用例映射门禁未通过（跑 scripts/gate_demand_tests.py --write 刷新）")

    def test_every_control_has_a_declared_state_machine(self):
        """每个按钮都有自己的状态机：页面控件与 console.yaml controls 双向闭合。

        加/删按钮而不登记，或登记了却已删掉按钮，这里直接失败——不靠人记得。
        """
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "gate_controls", ROOT / "scripts" / "gate_controls.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.problems(), [], "控件状态机门禁未通过（见 scripts/gate_controls.py）")

    def test_views_guarded_and_tool_card_single_exit(self):
        """视图层静态门禁：条件表达式可解析、项目/工单页写操作带归档判据、工具卡单一折叠出口。"""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "gate_views", ROOT / "scripts" / "gate_views.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.problems(), [], "视图层门禁未通过（见 scripts/gate_views.py）")

    def test_ops_metrics_have_real_sources(self):
        """运维指标门禁：统计条与指标清单一一对应，每个指标的取数源真实存在。"""
        import importlib.util
        spec = importlib.util.spec_from_file_location("gate_ops", ROOT / "scripts" / "gate_ops.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.problems(), [], "运维指标门禁未通过（见 scripts/gate_ops.py）")

    def test_screen_machine_is_closed(self):
        """界面状态图门禁：页面/浮层节点闭合、浮层可关、壳层控件已登记、入口全可达；
        并且运行时推导（demand_engine.screens）与静态推导（gate_screens）节点一致。"""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "gate_screens", ROOT / "scripts" / "gate_screens.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.problems(), [], "界面状态图门禁未通过（见 scripts/gate_screens.py）")
        shell, views = mod.load()
        nodes, _ = mod.derive(shell, views)
        runtime = self.ctx.demand_engine.screens()
        self.assertEqual({s["id"] for s in runtime["states"]}, set(nodes),
                         "运行时界面状态与静态扫描不一致（引擎推导漏了页面）")

    def test_registered_routes_are_demand_bound_or_platform(self):
        """注册表只收两类路由：被需求 do 树编排的业务能力，或清单登记的平台入口。

        只在模块内部进程内直调、不被任何需求/外部调用的纯函数，不许挂成 API。
        """
        from ai_new.modules.agent_common.demand_engine.private import _lang
        demand_bound = _demand_bound_routes()
        manifest = yaml.safe_load((ROOT / "ai_new/modules/agent_common/api/data"
                               / "platform-routes.yaml").read_text(encoding="utf-8"))
        platform = set(manifest.get("routes") or {})
        registered = {r["name"] for r in self.ctx.api.routes()}
        stray = sorted(registered - demand_bound - platform)
        self.assertEqual(stray, [],
                         "注册了既无需求编排、也未登记为平台入口的路由: %s" % stray)
        # 内部路由不走 HTTP，也不进平台准入表；但它们不是"私下注册"：每条必须写 doc 说明
        # 为什么不能远程调，并且清单里若真有它只能是 caller: internal（两边口径不许打架）。
        callers = {n: str((row or {}).get("caller") or "")
                   for n, row in (manifest.get("routes") or {}).items()}
        internal = self.ctx.api.internal_routes()
        self.assertTrue(internal, "内部路由一条都没有：要么全被误开放，要么取证口坏了")
        for name, row in internal.items():
            self.assertTrue(str(row.get("doc") or "").strip(),
                            "内部路由 %s 没写 doc：必须说明为什么不能远程调" % name)
            self.assertNotIn(name, registered, "内部路由混进了公开面: %s" % name)
            if name in callers:
                self.assertEqual(callers[name], "internal", "内部路由在准入表里必须是 caller: internal: %s" % name)

    def test_privileged_routes_are_internal(self):
        """执行/写盘入口只能进程内调：HTTP 闸按 internal 拒绝，控制台不走后门。

        控制台只经 demand_engine 驱动需求；这些原语一旦对 HTTP 开放，任何拿到
        控制台会话的人都直接获得命令执行或任意文件写。
        store 的读也在内：store.read 能读到 server.token、llm.api_key、password_hash，
        读面等于凭据面；前端没有任何 /api/rpc/store/* 调用，转 internal 不影响控制台。
        """
        for name in ("tools.execute", "store.write", "store.write_text",
                     "store.write_bytes", "store.remove", "store.remove_dir",
                     "store.update", "store.cas", "store.append_text",
                     "store.read", "store.read_text", "store.read_bytes",
                     "store.glob", "store.walk", "store.walk_text",
                     "config.set_value", "runtime.apply", "tickets.send"):
            route = self.ctx.api.route(name)
            self.assertTrue(route and route.get("internal"), name)
        for name in ("demand_engine.run", "auth.status"):
            route = self.ctx.api.route(name)
            self.assertFalse(route.get("internal"), name)
        # 对外路由目录不含 internal：文档与前端可见面只列公开能力
        self.assertNotIn("tools.execute", {r["name"] for r in self.ctx.api.routes()})

    def test_write_routes_are_governed(self):
        """落盘是有副作用的业务动作：写能力要么被需求编排，要么是清单登记的平台件。

        取证走全量注册表 + 注册期 writes 声明（`api.write_routes()`），不再用
        过滤 internal 的 `routes()` 与手抄清单求交——那样交集恒空，闸是空转的。
        """
        demand_bound = _demand_bound_routes()
        manifest = yaml.safe_load((ROOT / "ai_new/modules/agent_common/api/data"
                                   / "platform-routes.yaml").read_text(encoding="utf-8"))
        platform = set(manifest.get("routes") or {})

        def violations(rows):
            declared = {n for n, r in rows.items() if r.get("writes")}
            return sorted(declared - demand_bound - platform)

        rows = self.ctx.api.write_routes()
        self.assertTrue(rows, "写路由声明为空：闸会退化成空转")
        self.assertEqual(violations(rows), [],
                         "存在未被需求或平台授权的写路由: %s" % violations(rows))
        # 反例自测：确有写盘声明、又不在授权面里的路由必须被抓出来
        self.assertEqual(violations({"fake.write": {"writes": True}}), ["fake.write"])

    def test_console_carries_no_business_demand_ids(self):
        """控制台外壳只认规格，不许自带第二份需求清单。

        HTML/JS 里出现需求 id 字面量，就等于页面又存了一份需求：改需求会漏改页面。
        允许的只有清单登记的平台入口（views-list / auth-logout）。
        """
        console = ROOT / "ai_new/modules/agent/web/data/console"
        html = "\n".join(f.read_text(encoding="utf-8") for f in sorted(
            list(console.glob("*.html")) + list(console.glob("*.js"))))
        entries = yaml.safe_load((ROOT / "ai_new/modules/agent_common/demand_engine/data"
                                 / "console-entries.yaml").read_text(encoding="utf-8"))
        allowed = set(entries.get("entries") or [])
        demands_dir = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"
        ids = {p.stem for p in demands_dir.glob("*.yaml")}
        hits = sorted(d for d in ids
                      if ('"%s"' % d) in html or ("'%s'" % d) in html)
        stray = [h for h in hits if h not in allowed]
        self.assertEqual(stray, [],
                         "控制台硬编码了业务需求 id，外壳又存了一份需求清单: %s" % stray)

    def test_console_click_bindings_are_stable_ids(self):
        """点击绑定必须是"单调 id 表 + 保活带走"，不许用数组下标。

        下标在下次渲染/换页时会被改写；保活页拿回来的 DOM 还指着旧下标，
        结果就是"第一次能点，回来再点没反应"。判据三条：
        1. 生成属性走 id（`data-act="${id}"`），没有 `${ACTS.length - 1}` 这类序号；
        2. 派发端按 id 查表（`ACTS.get(...)`），不是 `ACTS[Number(...)]`；
        3. 保活实例保存并在恢复时接管这张表。
        """
        console = ROOT / "ai_new/modules/agent/web/data/console"
        render = (console / "render.js").read_text(encoding="utf-8")
        boot = (console / "boot.js").read_text(encoding="utf-8")
        app = (console / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("ACTS.length - 1", render, "点击绑定又退回数组下标了")
        self.assertIn("ACTS.set(id", render, "缺少 id 绑定表写入")
        self.assertIn("ACTS.get(", boot, "派发端必须按 id 查表")
        self.assertNotIn("ACTS[Number(", boot, "派发端退回下标查表")
        self.assertIn("acts: ACTS", app, "保活实例没有带上绑定表")
        self.assertNotIn("click >= 0", render, "点击 id 是字符串，不能再跟 0 比大小（会把整张卡片点死）")
        self.assertIn("click ? `data-go=", render, "data-go 必须按 id 真值生成")
        self.assertIn("ACTS = k.acts", app, "恢复时没有接管这一页的绑定表")

    def test_console_clicks_have_one_entry_and_state_machine(self):
        """所有点击只有一个入口：handleClick + 显式状态迁移表。"""
        console = ROOT / "ai_new/modules/agent/web/data/console"
        boot = (console / "boot.js").read_text(encoding="utf-8")
        self.assertEqual(boot.count('document.addEventListener("click"'), 1,
                         "点击入口必须唯一，别处不许再挂 click")
        # 状态与门禁不再写死在前端：规格来自后端 shell.click_machine，页面必须按它迁移
        for token in ("setClickMachine", "uiAllowed", "uiEnter", "uiExit", "click_machine"):
            self.assertIn(token, boot, "点击状态机必须规格驱动，缺: %s" % token)
        self.assertNotIn("const UIS_NEXT", boot, "迁移表不许再写死在前端")

    def test_click_machine_spec_covers_every_clickable_kind(self):
        """规格与页面必须齐：页面上每一个可点位置，都得在规格里声明门禁。

        粒度是"语义位置"（页头按钮 / 卡内按钮 / 表格行 / 树节点 …），
        由渲染层直接写在 data-clk 上；解析表只留兜底，不再维护第二份种类清单。
        """
        import re
        import yaml
        root = ROOT
        spec = yaml.safe_load((root / "ai_new/modules/agent_common/demand_engine/data/console.yaml")
                             .read_text(encoding="utf-8"))["click_machine"]
        kinds = {k["key"] for k in spec["kinds"]}
        web = root / "ai_new/modules/agent/web/data/console"
        boot = (web / "boot.js").read_text(encoding="utf-8")
        # 已接线的种类 = CLICK_HANDLERS 的键（这里就是"点了会发生什么"的唯一清单）
        block = boot[boot.index("const CLICK_HANDLERS"):boot.index("function handleClick")]
        wired = set(re.findall(r"^  ([a-z_]+)\s*\(", block, re.M))
        # 页面上写死的种类（模板里动态给 kind 的由 handler 覆盖）
        rendered = set()
        for f in web.glob("*.js"):
            rendered |= set(re.findall(r'data-clk="([a-z_]+)"', f.read_text(encoding="utf-8")))
        rendered |= set(re.findall(r'data-clk="([a-z_]+)"', (web / "manage.html").read_text(encoding="utf-8")))
        self.assertTrue(wired, "前端 CLICK_HANDLERS 缺失")
        self.assertEqual(wired - kinds, set(), "前端接线的种类规格没声明: %s" % (wired - kinds))
        self.assertEqual(kinds - wired, set(), "规格声明的种类前端没接线: %s" % (kinds - wired))
        self.assertEqual(rendered - kinds, set(), "页面标了规格未声明的种类: %s" % (rendered - kinds))
        # 兜底表只能指向已声明的种类
        legacy = boot[boot.index("const LEGACY_KINDS"):boot.index("function resolveKind")]
        legacy_kinds = set(re.findall(r'\["([a-z_]+)"', legacy))
        self.assertEqual(legacy_kinds - kinds, set(), "兜底表含未声明种类: %s" % (legacy_kinds - kinds))
        for k in spec["kinds"]:
            self.assertIn("allow", k, "种类 %s 必须声明允许态（门禁）" % k["key"])
            self.assertTrue(k["allow"], "种类 %s 的 allow 不能为空" % k["key"])
        states = {s["key"] for s in spec["states"]}
        for k in spec["kinds"]:
            self.assertTrue(set(k["allow"]) <= states, "种类 %s 的 allow 含未声明状态" % k["key"])
            for fld in ("enter", "exit"):
                if k.get(fld):
                    self.assertIn(k[fld], states, "种类 %s 的 %s 指向未声明状态" % (k["key"], fld))
        # 每种控件的迁移必须真的存在于迁移表，否则门禁放行后第一步就违规
        trans = spec["transitions"]
        for k in spec["kinds"]:
            for now in k["allow"]:
                if k.get("enter"):
                    self.assertIn(k["enter"], trans.get(now, []),
                                  "种类 %s 在 %s 下要迁到 %s，但迁移表没这条" % (k["key"], now, k["enter"]))
            if k.get("enter") and k.get("exit"):
                self.assertIn(k["exit"], trans.get(k["enter"], []),
                              "种类 %s 从 %s 回不到 %s" % (k["key"], k["enter"], k["exit"]))
        # 展示页的数字必须是算出来的，不能手写死
        view = (root / "ai_new/modules/agent_common/demand_engine/data/demands/view-click-machine.yaml") \
            .read_text(encoding="utf-8")
        self.assertIn("click_machine.edges", view, "展示页的迁移条数必须取后端算出的 edges")
        self.assertIn("kind: machine", view, "展示页必须把状态机画成图，不能只有文字表")
        self.assertIn("edges", (root / "ai_new/modules/agent_common/demand_engine/__init__.py").read_text(encoding="utf-8"))
        for now, nxt in trans.items():
            self.assertIn(now, states, "迁移表源状态未声明: %s" % now)
            self.assertTrue(set(nxt) <= states, "迁移目标未声明: %s" % nxt)
        # 手势状态必须与订单状态机同一套：press/drag/scroll 不能是前端私有的
        for st in ("press", "drag", "scroll"):
            self.assertIn(st, states, "手势状态 %s 没进状态机规格" % st)

    def test_console_scripts_have_no_duplicate_toplevel_names(self):
        """console 的 js 会合成一个脚本执行：顶层同名函数后者覆盖前者。

        这个坑踩过一次：渲染层的 machineHtml 被 boot.js 的同名函数盖掉，
        区块渲染出空壳，页面和测试都不报错。这里钉死。
        """
        import re
        web = ROOT / "ai_new/modules/agent/web/data/console"
        names = {}
        for f in web.glob("*.js"):
            for m in re.finditer(r"^function ([A-Za-z_$][\w$]*)\s*\(", f.read_text(encoding="utf-8"), re.M):
                names.setdefault(m.group(1), []).append(f.name)
        dup = {k: v for k, v in names.items() if len(v) > 1}
        self.assertEqual(dup, {}, "console.js 顶层重名函数（后者会覆盖前者）: %s" % dup)

    def test_console_render_keeps_scroll_position(self):
        """重渲染不许把用户滚到的位置清掉：整页 render 与局部 refreshAs 都要记账再还。

        真因是重建滚动容器（.chat 就在被替换的区块里、兜底轮询还整页重建），
        scrollTop 天然归零，看起来就是"自己跳到最上面"。
        """
        app = (ROOT / "ai_new/modules/agent/web/data/console/app.js").read_text(encoding="utf-8")
        for token in ("function scrollMarks()", "function scrollRestore(marks)",
                      "const SCROLL_BOTTOM", "SCROLL_USER_AT", "requestAnimationFrame"):
            self.assertIn(token, app, "缺滚动记账工具: %s" % token)
        self.assertGreaterEqual(app.count("scrollRestore(marks)"), 2,
                                "整页 render 与局部 refreshAs 都必须还原滚动位置")
        self.assertGreaterEqual(app.count("const marks = scrollMarks()"), 2,
                                "两处重渲染前都要先记账")
        # 整页渲染只允许走 renderView 这一处，且必须被记账包住
        self.assertEqual(app.count("renderView(spec, ctx)"), 1, "整页渲染入口必须唯一")
        i = app.index("renderView(spec, ctx)")
        window = app[max(0, i - 400):i]
        self.assertIn("scrollMarks()", window, "renderView 之前必须记账")
        self.assertIn("scrollRestore(marks)", app[i:i + 400], "renderView 之后必须还原")
        # 兜底轮询仍会整页重渲染，所以上面的保护必须留在轮询路径上
        self.assertIn("await render({ keepBanner: true })", app, "兜底轮询必须走 render")

    def test_console_shell_is_backend_driven(self):
        """导航、品牌、字与配色都只存后端一份：页面改了后端也跟着变，反过来也一样。

        判据两条：
        1. 页面里没有硬编码的导航项，也没有视图菜单声明的名字（加视图不必改页面）；
        2. console-shell 的菜单由视图规格汇总，临时加一个带 menu 的视图，导航立刻多一项。
        """
        import re
        console = ROOT / "ai_new/modules/agent/web/data/console"
        raw = (console / "manage.html").read_text(encoding="utf-8")
        html = "\n".join(f.read_text(encoding="utf-8") for f in sorted(console.glob("*.js")))
        # 注释里提到业务词不算存了一份清单，只看真正会渲染出去的 HTML
        visible = re.sub(r"/\*.*?\*/", "", raw, flags=re.S)
        visible = re.sub(r"<!--.*?-->", "", visible, flags=re.S)
        self.assertNotIn('data-nav="', visible,
                         "页面硬编码了导航项：菜单必须由后端菜单下发（视图规格 view.menu）")
        demands_dir = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"
        labels = set()
        for path in sorted(demands_dir.glob("view-*.yaml")):
            rec = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            menu = ((rec.get("view") or {}).get("menu") or {})
            for key in ("label", "short"):
                if menu.get(key):
                    labels.add(str(menu[key]))
        self.assertTrue(labels, "没有任何视图声明 menu，导航无从生成")
        leaked = sorted(word for word in labels if word in visible)
        self.assertEqual(leaked, [],
                         "页面上写死了导航名，改视图菜单会漏改页面: %s" % leaked)
        # 渲染层不认识角色名与字段名：配色、称呼、字段显示名都在后端词表
        for word in ("developer", "tester", "reviewer", "TOOL_META_LABELS"):
            self.assertNotIn(word, html, "渲染层写死了业务词表项: %s" % word)

        engine = self.ctx.demand_engine
        menus = engine.console()["menus"]
        # 侧栏先按组排（组序由菜单自己声明），组内再按 order
        self.assertEqual([m["key"] for m in menus][:2], ["projects", "knowledge"],
                         "菜单顺序应由视图 menu.order 决定")
        groups = [m["group"] for m in menus]
        self.assertEqual(groups, sorted(groups, key=lambda g: [m for m in menus if m["group"] == g][0]["group_order"]),
                         "菜单必须按 group_order 分组连续排列: %s" % groups)
        self.assertTrue(all(m["group"] for m in menus), "每个导航项都要归组: %s" % menus)
        # 菜单是视图的属性：临时挂一个带 menu 的视图，导航就自动多一项
        engine.reload()
        base = engine._load()
        probe = {"id": "view-probe", "title": "探针页", "enabled": True,
                 "tags": ["view"], "on": [], "do": [],
                 "view": {"key": "probe", "heading": "探针页",
                          "menu": {"order": 99, "label": "探针九十九"}}}
        engine._cache = list(base) + [probe]
        try:
            got = engine.console()["menus"]
            self.assertEqual(got[-1]["key"], "probe", "新视图没自动进导航：菜单不是从视图汇总的")
            self.assertEqual(got[-1]["label"], "探针九十九")
        finally:
            engine.reload()

    # ---- 需求编排闭环 ----

    def _run(self, demand, input=None):
        """按名跑一条 callable 需求，返回引擎结果 {ok, demand, result, calls}。"""
        return self.ctx.api.call("demand_engine.run",
                                 {"id": demand, "input": input or {}})

    def _clean_hooks(self):
        """用例隔离：先 drain 消化前序残留 defer，再清空队列，避免跨用例串扰污染计数。"""
        self.ctx.hooks.drain()
        self.ctx.hooks.clear()

    def _glob(self, module, pattern):
        return self.ctx.api.call("store.glob",
                                 {"module": module, "pattern": pattern})["items"]

    def _remove_session(self, sid):
        """用例收尾：删掉本用例在盘上造的会话，避免残留在途记录串扰后续
        resume 计数 / spawn 同岗复用判定。"""
        if not sid:
            return
        self.ctx.api.call("store.remove",
                          {"module": "agent/logs", "path": "sessions/%s.yaml" % sid})

    def test_knowledge_roundtrip(self):
        self._run("knowledge-write", {"layer": "public", "name": "arch-note",
                                      "content": "架构约定：模块只能通过 api 调用。"})
        r = self._run("knowledge-read", {"layer": "public", "name": "arch-note"})
        self.assertIn("架构约定", r["result"]["content"])
        # public 层没有就是没有：读不到回 not_found，不抛异常
        miss = self._run("knowledge-read", {"layer": "public", "name": "secretary"})
        self.assertFalse(miss["result"].get("ok", True))
        # 出厂规范模板归文档（非交付件/系统内置），按需读，不进知识检索与注入上下文
        tmpl = self._run("artifacts-read", {"layer": "public",
                                            "path": "plan-structure.md"})["result"]
        self.assertIn("计划结构模板", tmpl["text"])
        self.assertIn("验收标准", tmpl["text"])
        # 知识检索只命中 LLM 沉淀，不卷入文档模板
        found = self._run("knowledge-search", {"query": "架构约定"})["result"]
        self.assertTrue(any("arch-note" in i["path"] for i in found["items"]))
        comp = self._run("knowledge-compose", {"prefixes": ["public/"]})["result"]
        self.assertIn("架构约定", comp["text"])
        # 清单落盘：知识条目恒 category=knowledge、source=llm、doc_kind 为空
        kidx = self.ctx.api.call("store.read", {
            "module": "agent/knowledge", "path": "index.yaml",
            "fallback": {"entries": []}})["value"]
        kentry = next(e for e in kidx["entries"] if e["path"] == "public/arch-note.md")
        self.assertEqual(kentry["category"], "knowledge")
        self.assertEqual(kentry["source"], "llm")
        self.assertEqual(kentry["layer"], "public")
        self.assertIsNone(kentry["doc_kind"])

    def test_knowledge_index_tree_groups_tickets_under_project(self):
        """知识目录树：公共平铺，项目文档与其工单文档按归属归到项目节点下。"""
        rows = [
            {"path": "public/plan-structure.md"},
            {"path": "projects/重构/pm-decisions.md"},
            {"path": "tickets/t-20261117-0004/ticket-brief.md"},
            {"path": "tickets/t-20261118-0003/pm-decisions.md"},
        ]
        tickets = [
            {"id": "T-20261117-0004", "project": "重构", "title": "登录闭环"},
            {"id": "T-20261118-0003", "project": "重构", "title": "群聊流式"},
        ]
        out = self.ctx.api.call("knowledge.index", {"rows": rows, "tickets": tickets})
        self.assertEqual(
            {k: out["counts"][k] for k in ("public", "project", "ticket", "project_groups", "placed", "orphan")},
            {"public": 1, "project": 1, "ticket": 2, "project_groups": 1, "placed": 2, "orphan": 0})
        top = {n["type"] + ":" + n.get("label", ""): n for n in out["tree"]}
        self.assertIn("public:公共", top)
        proj = top["project:重构"]
        kinds = [c["type"] for c in proj["children"]]
        self.assertEqual(kinds.count("doc"), 1)
        ticket_nodes = [c for c in proj["children"] if c["type"] == "ticket"]
        self.assertEqual(len(ticket_nodes), 2)
        for node in ticket_nodes:
            self.assertEqual(len(node["children"]), 1)
            self.assertEqual(node["children"][0]["project"], "重构")
            self.assertTrue(node["label"].startswith("T-"))
        # 没有文档的在建项目也要出现在树里：children 为空，渲染层给"这一层还没有文档"
        empty = self.ctx.api.call("knowledge.index", {
            "rows": [], "tickets": [],
            "projects": [{"id": "p-empty", "name": "空项目"}]})
        node = next(n for n in empty["tree"] if n["type"] == "project")
        self.assertEqual(node["label"], "空项目")
        self.assertEqual(node["children"], [])
        self.assertEqual(empty["counts"]["project_groups"], 1)

        # 工单档案缺失项目归属时是孤儿：不挂顶层、不冒充项目层，由清理脚本从数据摘除
        orphan = self.ctx.api.call("knowledge.index", {
            "rows": [{"path": "tickets/t-orphan/note.md"}], "tickets": []})
        self.assertEqual(orphan["tree"][0]["type"], "public")
        self.assertEqual(len(orphan["tree"]), 1)
        self.assertEqual(orphan["counts"]["orphan"], 0)
        self.assertFalse(any(n["type"] == "orphan" for n in orphan["tree"]))

    def test_channel_post_tail_roundtrip(self):
        """频道：需求发两条、按序读回；watch 门面按游标回 {items, cursor}。"""
        self._run("channel-post", {"channel": "probe-ch", "role": "user", "content": "一"})
        self._run("channel-post", {"channel": "probe-ch", "role": "user", "content": "二"})
        t = self._run("channel-tail", {"channel": "probe-ch", "limit": 5})["result"]
        mine = [m["content"] for m in t["messages"] if m["role"] == "user"]
        self.assertEqual(mine, ["一", "二"])
        meta = {r["name"]: r for r in self.ctx.api.routes()}
        self.assertIn("channel.tail", meta)
        # watch 是流式门面：委托 channel-since，按游标取增量
        self.assertTrue(meta["channel.watch"]["stream"])
        w = self.ctx.api.call("channel.watch", {"channel": "probe-ch", "cursor": 0})
        self.assertGreaterEqual(w["cursor"], 2)
        self.assertTrue(any(i["content"] == "二" for i in w["items"]))
        # 游标之后不再重复推
        w2 = self.ctx.api.call("channel.watch", {"channel": "probe-ch", "cursor": w["cursor"]})
        self.assertEqual(w2["items"], [])
        self.ctx.hooks.drain()   # 收尾：延迟点在这里跑掉，不留给下一条用例

    def test_chat_demand_answers_and_does_not_self_trigger(self):
        """一条业务闭环：用户消息 → 模型 → 回复写回；assistant 不再触发模型。

        channel.posted 是延迟点：发消息的请求只入队，响应写完（drain）之后才跑模型。
        """
        key = "rt-chat"
        self._clean_hooks()
        before = self.fake_net.calls
        self._run("channel-post", {"channel": key, "role": "user", "content": "在吗"})
        self.assertEqual(self.fake_net.calls, before, "发消息的请求里不该等模型")
        self.assertEqual(self.ctx.hooks.pending(), 1, "应该有一个延迟派发在排队")
        self.ctx.hooks.drain()
        self.assertEqual(self.fake_net.calls, before + 1, "响应写完后的延迟派发要跑一次模型")
        rows = self._run("channel-tail", {"channel": key, "limit": 10})["result"]["messages"]
        self.assertEqual(rows[-1]["role"], "assistant")
        self.assertIn("测试", rows[-1]["content"])
        self.ctx.hooks.drain()   # assistant 落盘也会触发一次点，需求自己按 role 跳过
        self.assertEqual(self.fake_net.calls, before + 1, "assistant 消息不能再触发模型（会自激）")

    def test_chat_drain_async_dispatches_reply(self):
        """异步轨收尾：drain_async 经 adispatch/arun/acall 直连事件循环，回复照常落盘。"""
        import asyncio
        self._clean_hooks()
        key = "rt-chat-async"
        self._run("channel-post", {"channel": key, "role": "user", "content": "异步在吗"})
        self.assertEqual(self.ctx.hooks.pending(), 1, "应该有一个延迟派发在排队")
        loop = self.ctx.api._ensure_loop()
        asyncio.run_coroutine_threadsafe(self.ctx.hooks.drain_async(), loop).result(timeout=10)
        rows = self._run("channel-tail", {"channel": key, "limit": 10})["result"]["messages"]
        self.assertEqual(rows[-1]["role"], "assistant")
        self.assertIn("测试", rows[-1]["content"])
        self.ctx.hooks.drain()

    def test_defer_queue_persists_and_replays_after_restart(self):
        """延迟事件落盘：入队即持久化；新 Runtime 从盘回填；认领/清空后盘上摘除。"""
        from ai_new.modules.agent_common.runtime.private import _core
        rt = self.ctx.runtime
        rt.clear_hooks()
        rt.enqueue_hook("channel.posted",
            {"level": "info", "data": {"channel": "persist-ch", "role": "user"}})
        rt.enqueue_hook("sessions.finished",
            {"level": "info", "data": {"session": "persist-sess"}})
        self.assertEqual(rt.pending_hooks(), 2)
        row = self.ctx.api.call("store.read",
            {"module": "agent/logs", "path": "hook-queue.yaml", "fallback": {}})
        self.assertTrue(row.get("exists"), "队列文件应已落盘")
        items = (row.get("value") or {}).get("items") or []
        self.assertEqual([i["hook"] for i in items], ["channel.posted", "sessions.finished"])

        # 模拟进程重启：新 Runtime 从盘上残留回填待派发事件
        rebooted = _core.Runtime(self.ctx)
        self.assertEqual(rebooted.pending_hooks(), 2, "重启后应回填两条待派发事件")

        # 逐条认领：只打 in-flight 标记；成功 ack 才从队列摘除（失败要能重试）
        batch = rt.claim_hooks(1)
        self.assertEqual(len(batch), 1)
        self.assertEqual(rt.pending_hooks(), 2, "认领不摘除，等派发结果")
        rt.ack_hooks([batch[0]["seq"]])
        self.assertEqual(rt.pending_hooks(), 1, "派发成功后才摘除")
        rt.clear_hooks()
        self.assertEqual(rt.pending_hooks(), 0)
        row2 = self.ctx.api.call("store.read",
            {"module": "agent/logs", "path": "hook-queue.yaml", "fallback": {}})
        items2 = (row2.get("value") or {}).get("items") or []
        self.assertEqual(items2, [], "清空后盘上不应残留事件")


        """起进程这类能力只给进程内用：HTTP 通道一律 403，不给远程执行留口子。"""
        body = self.ctx.codec.yaml_encode({"argv": ["python3", "-c", "print(1)"]}).get("text") or ""
        req = urllib.request.Request(
            "http://127.0.0.1:%d/api/rpc/exec/run" % self.port,
            data=str(body).encode("utf-8"),
            headers={"X-Auth-Token": "t", "Content-Type": "application/yaml"})
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(cm.exception.code, 403)
        self.assertNotIn("exec.run", [r["name"] for r in self.ctx.api.routes()],
                         "内部路由不该出现在对外路由清单里")

    def test_runtime_stream_events_pushes_on_change_and_clears(self):
        """草稿事件流：订阅后 put/clear 唤醒推快照；游标对齐后不重复推。"""
        import threading, time as _time
        key = "events-probe"
        self.ctx.runtime.stream_clear(key)
        r1 = self.ctx.runtime.stream_events(key, cursor=None, timeout=0.2)
        self.assertEqual(r1["items"][0]["text"], "")
        self.assertFalse(r1["items"][0]["running"])
        cursor = r1["cursor"]

        def writer():
            _time.sleep(0.2)
            self.ctx.runtime.stream_put(key, "你好")
        threading.Thread(target=writer, daemon=True).start()
        r2 = self.ctx.runtime.stream_events(key, cursor=cursor, timeout=3)
        self.assertTrue(r2["items"])
        self.assertEqual(r2["items"][0]["text"], "你好")
        self.assertTrue(r2["items"][0]["running"])

        r3 = self.ctx.runtime.stream_events(key, cursor=r2["cursor"], timeout=0.2)
        self.assertEqual(r3["items"], [], "游标对齐后无变化不应重复推")

        self.ctx.runtime.stream_clear(key)
        r4 = self.ctx.runtime.stream_events(key, cursor=r2["cursor"], timeout=3)
        self.assertFalse(r4["items"][0]["running"], "定稿清空后推空快照")
        meta = {r["name"]: r for r in self.ctx.api.routes()}
        self.assertTrue(meta["runtime.stream_events"]["stream"])

    def test_net_stream_pushes_draft_and_collects_frames(self):
        """SSE 流式出站：逐帧正文增量进草稿槽，事件对象汇总交 decode_sse 归一。"""
        import json
        import http.server
        import threading
        from ai_new.modules.agent_common.net.private import _client as net_client

        frames = [
            {"choices": [{"delta": {"content": "你好"}}]},
            {"choices": [{"delta": {"content": "世界"}, "finish_reason": "stop"}]},
        ]
        body = "".join("data: %s\n\n" % json.dumps(f, ensure_ascii=False) for f in frames)
        body += "data: [DONE]\n\n"

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(body.encode("utf-8"))

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        key = "sse-probe"
        try:
            url = "http://127.0.0.1:%d/v1/chat/completions" % server.server_address[1]
            resp = net_client.request_stream(self.ctx, url=url, method="POST",
                                              headers={}, body="{}", timeout=10,
                                              stream_key=key)
            self.assertTrue(resp.get("ok"), "流式请求应成功: %s" % resp)
            self.assertEqual(len(resp.get("items") or []), 2)
            draft = self.ctx.runtime.stream_get(key)
            self.assertEqual(draft["text"], "你好世界", "逐帧正文要累积进草稿槽")
            merged = self.ctx.api.call("llm.decode_sse", {"items": resp["items"]})
            self.assertEqual(merged["content"], "你好世界")
        finally:
            server.shutdown()
            server.server_close()
            self.ctx.runtime.stream_clear(key)

    def test_net_request_decodes_chunked_body(self):
        """非流响应 chunked 编码：按块解码还原完整 JSON，不被 keep-alive 挂住。"""
        import http.server
        import threading
        from ai_new.modules.agent_common.net.private import _client as net_client

        body = '{"answer":"chunked-ok"}'.encode("utf-8")
        b1, b2 = body[:7], body[7:]

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                self.wfile.write(("%x\r\n" % len(b1)).encode() + b1 + b"\r\n")
                self.wfile.write(("%x\r\n" % len(b2)).encode() + b2 + b"\r\n")
                self.wfile.write(b"0\r\n\r\n")

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = "http://127.0.0.1:%d/v1/chat/completions" % server.server_address[1]
            resp = net_client.request(self.ctx, url=url, method="GET", timeout=10)
            self.assertTrue(resp.get("ok"), resp)
            dec = self.ctx.api.call("codec.json_decode", {"text": resp["text"]})
            self.assertEqual(dec["value"]["answer"], "chunked-ok")
        finally:
            server.shutdown()
            server.server_close()

    def test_net_unreachable_returns_error_code(self):
        """连接不可达：非流与流都归 unreachable 失败结果，不外抛；retries=0 不拖退避。"""
        from ai_new.modules.agent_common.net.private import _client as net_client
        req = net_client.request(self.ctx, url="http://127.0.0.1:1/nope",
                                 timeout=2, retries=0)
        self.assertFalse(req["ok"])
        self.assertEqual(req["code"], "unreachable")
        stream = net_client.request_stream(self.ctx, url="http://127.0.0.1:1/nope",
                                           method="POST", body="{}", timeout=2, retries=0)
        self.assertFalse(stream["ok"])
        self.assertEqual(stream["code"], "unreachable")

    def test_net_passes_through_4xx_status(self):
        """4xx 是请求本身问题：传输成功即透传状态码，不当瞬时故障重试。"""
        import http.server
        import threading
        from ai_new.modules.agent_common.net.private import _client as net_client

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(404)
                self.send_header("Content-Length", len(b"not found"))
                self.end_headers()
                self.wfile.write(b"not found")

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = "http://127.0.0.1:%d/missing" % server.server_address[1]
            resp = net_client.request(self.ctx, url=url, method="GET", timeout=10, retries=0)
            self.assertTrue(resp["ok"])
            self.assertEqual(resp["status"], 404)
        finally:
            server.shutdown()
            server.server_close()

    def test_net_passes_through_5xx_status(self):
        """5xx 响应体正常读出：状态码透传，业务层据状态判定；读阶段异常才走重试。"""
        import http.server
        import threading
        from ai_new.modules.agent_common.net.private import _client as net_client

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(500)
                self.send_header("Content-Length", len(b"boom"))
                self.end_headers()
                self.wfile.write(b"boom")

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = "http://127.0.0.1:%d/err" % server.server_address[1]
            resp = net_client.request(self.ctx, url=url, method="GET", timeout=10, retries=0)
            self.assertTrue(resp["ok"])
            self.assertEqual(resp["status"], 500)
        finally:
            server.shutdown()
            server.server_close()

    def test_net_stream_skips_bad_frames_and_stops_on_done(self):
        """坏 JSON / 非对象帧被跳过，合法帧保留；[DONE] 提前结束读取。"""
        import json
        import http.server
        import threading
        from ai_new.modules.agent_common.net.private import _client as net_client

        body = "data: {not-json\n\n"
        body += "data: %s\n\n" % json.dumps({"choices": [{"delta": {"content": "保留"}}]},
                                              ensure_ascii=False)
        body += "data: [DONE]\n\n"

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(body.encode("utf-8"))

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        key = "sse-bad"
        try:
            url = "http://127.0.0.1:%d/v1/chat/completions" % server.server_address[1]
            resp = net_client.request_stream(self.ctx, url=url, method="POST",
                                              headers={}, body="{}", timeout=10,
                                              stream_key=key, retries=0)
            self.assertTrue(resp["ok"], resp)
            self.assertEqual(len(resp["items"]), 1)
            self.assertEqual(self.ctx.runtime.stream_get(key)["text"], "保留")
        finally:
            server.shutdown()
            server.server_close()
            self.ctx.runtime.stream_clear(key)

    def test_net_stream_eof_keeps_received_frames(self):
        """流中途断线：已收到的帧保留返回，不当失败（草稿槽不回滚）。"""
        import json
        import http.server
        import threading
        from ai_new.modules.agent_common.net.private import _client as net_client

        body = "data: %s\n\n" % json.dumps({"choices": [{"delta": {"content": "半条"}}]},
                                            ensure_ascii=False)

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(body.encode("utf-8"))
                # 不发 [DONE]，返回即关连接，模拟上游断线

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        key = "sse-eof"
        try:
            url = "http://127.0.0.1:%d/v1/chat/completions" % server.server_address[1]
            resp = net_client.request_stream(self.ctx, url=url, method="POST",
                                              headers={}, body="{}", timeout=10,
                                              stream_key=key, retries=0)
            self.assertTrue(resp["ok"], resp)
            self.assertEqual(len(resp["items"]), 1)
            self.assertEqual(self.ctx.runtime.stream_get(key)["text"], "半条")
        finally:
            server.shutdown()
            server.server_close()
            self.ctx.runtime.stream_clear(key)

    def test_net_stream_read_timeout_returns_error(self):
        """连接建立后上游不吐帧：读帧超时归 unreachable，流已连上不重试。"""
        import time
        import http.server
        import threading
        from ai_new.modules.agent_common.net.private import _client as net_client

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                time.sleep(3)  # 保持连接但不发任何帧

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = "http://127.0.0.1:%d/v1/chat/completions" % server.server_address[1]
            resp = net_client.request_stream(self.ctx, url=url, method="POST",
                                              headers={}, body="{}", timeout=1,
                                              retries=0)
            self.assertFalse(resp["ok"])
            self.assertEqual(resp["code"], "unreachable")
        finally:
            server.shutdown()
            server.server_close()


        """purge 硬删会话前：stop 置打断位、等后台任务收尾，再从运行表摘除，定稿不会写回。"""
        import concurrent.futures, time as _time
        box = {"done": False}
        def work():
            _time.sleep(0.05)
            box["done"] = True
        fut = concurrent.futures.ThreadPoolExecutor(max_workers=1).submit(work)
        self.ctx.runtime._runs["stop-probe"] = fut
        self.ctx.runtime.stop("stop-probe")
        self.assertNotIn("stop-probe", self.ctx.runtime._runs)
        self.assertNotIn("stop-probe", self.ctx.runtime._cancel)
        self.assertFalse(self.ctx.runtime.cancelled("stop-probe", 0))
        self.assertTrue(box["done"], "stop 应等任务收尾后再返回")

    def test_runtime_dispatch_clears_run_slot_after_finish(self):
        """后台任务跑完（正常/报错/被接管作废）即自清运行表，死任务条目不随工单数堆积。"""
        import time as _time
        key = "rt-cleanup-probe"
        self.ctx.runtime.dispatch({"demand": "projects-list", "key": key, "input": {}})
        deadline = _time.perf_counter() + 5
        while _time.perf_counter() < deadline:
            th = self.ctx.runtime._runs.get(key)
            if th is None or th.done():
                break
            _time.sleep(0.02)
        self.assertNotIn(key, self.ctx.runtime._runs, "跑完后运行表应自清，死任务条目不残留")
        self.assertNotIn(key, self.ctx.runtime._cancel)

    def test_artifacts_roundtrip_and_escape(self):
        self._run("artifacts-write", {"layer": "ticket", "project": "p1", "ticket": "T-1",
                                      "path": "docs/handoff/dev.md", "content": "改动点：x"})
        r = self._run("artifacts-read", {"layer": "ticket", "project": "p1", "ticket": "T-1",
                                         "path": "docs/handoff/dev.md"})
        self.assertIn("改动点", r["result"]["text"])
        # 读回 size 必须是实际 UTF-8 字节数，不能恒为 0
        self.assertEqual(r["result"]["size"], len("改动点：x".encode("utf-8")))
        # 清单落盘：文档条目恒 category=document，缺省 doc_kind=artifact、source=llm
        aidx = self.ctx.api.call("store.read", {
            "module": "agent/artifacts", "path": "index.yaml",
            "fallback": {"entries": []}})["value"]
        aentry = next(e for e in aidx["entries"] if e["path"].endswith("dev.md"))
        self.assertEqual(aentry["category"], "document")
        self.assertEqual(aentry["doc_kind"], "artifact")
        self.assertEqual(aentry["source"], "llm")
        # 越界在纯函数里拦：rel 直接给失败形状，不落到盘上
        esc = self.ctx.api.call("artifacts.rel",
                                {"base": "projects/p1/tickets/T-1", "path": "../../escape.md"})
        self.assertFalse(esc.get("ok", True))
        # 模型把层根+相对路径整段回传（甚至把 projects/tickets 前缀塞进 project/ticket）
        # 不得落到 projects/projects-* 暗路径；写读必须命中同一份文件。
        self._run("artifacts-write", {
            "layer": "ticket", "project": "projects/p1", "ticket": "tickets/T-1",
            "path": "projects/p1/tickets/T-1/docs/handoff/full.md", "content": "整段路径"})
        full = self._run("artifacts-read", {
            "layer": "ticket", "project": "projects/p1", "ticket": "tickets/T-1",
            "path": "docs/handoff/full.md"})
        self.assertTrue(full["ok"], full)
        self.assertIn("整段路径", full["result"]["text"])
        self.assertTrue(full["result"]["exists"])
        self.assertFalse(any("projects/projects-" in p for p in
                             self._glob("agent/artifacts", "projects/**")))

    def test_scope_clean_and_tool_boundary(self):
        """范围归一只有一处：工具边界剥层前缀，纯函数剥重复路径根。"""
        rel = self.ctx.api.call("scope.rel", {
            "base": "projects/p1/tickets/T-1",
            "path": "projects/p1/tickets/T-1/docs/a.md"})
        self.assertEqual(rel.get("value"), "docs/a.md")
        self.assertEqual(self.ctx.api.call("scope.rel", {
            "base": "projects/p1", "path": "docs/a.md"}).get("value"), "docs/a.md")
        self.assertEqual(self.ctx.api.call("scope.rel", {
            "base": "projects/p1", "path": "projects/p1"}).get("value"), "")
        self.assertEqual(self.ctx.api.call("scope.rel", {
            "path": "docs/a.md"}).get("value"), "docs/a.md")
        self.assertEqual(self.ctx.api.call("scope.clean", {
            "kind": "project", "raw": "P2"}).get("value"), "P2")
        self.assertEqual(self.ctx.api.call("scope.clean", {
            "kind": "ticket", "raw": "T-2"}).get("value"), "T-2")
        self.assertEqual(self.ctx.api.call("scope.clean", {
            "kind": "ticket", "raw": "tickets/T-3"}).get("value"), "T-3")
        self.assertFalse(self.ctx.api.call("scope.clean", {
            "kind": "role", "raw": "x"}).get("ok", True))
        self.assertFalse(self.ctx.api.call("scope.resolve", {
            "kind": "role", "raw": "x"}).get("ok", True))
        args = self.ctx.api.call("scope.args", {
            "args": {"project": "projects/P1/tickets/T-1",
                     "ticket": "projects/P1/tickets/T-1"}})
        self.assertTrue(args.get("ok"), args)
        self.assertEqual(args["args"]["project"], "P1")
        self.assertEqual(args["args"]["ticket"], "T-1")

    def test_artifacts_ticket_layer_resolves_project_from_ticket(self):
        """工单层交付件只给 ticket 时，必须从工单档案回查项目；查不到要显式拒绝。"""
        import time as _time
        stamp = str(_time.time_ns())
        project = "art-resolve-" + stamp
        self._run("projects-create", {"name": project})
        created = self._run("ticket-create", {"project": project, "title": "交付件归属",
                                              "goal": "验证 ticket 层读路径"})
        tid = created["result"]["id"]
        wrote = self._run("artifacts-write", {
            "layer": "ticket", "ticket": tid, "path": "docs/only-ticket.md",
            "content": "只给 ticket 也能读"})
        self.assertTrue(wrote["ok"], wrote)
        read = self._run("artifacts-read", {
            "layer": "ticket", "ticket": tid, "path": "docs/only-ticket.md"})
        self.assertTrue(read["ok"], read)
        self.assertIn("只给 ticket 也能读", read["result"]["text"])
        missing_file = self._run("artifacts-read", {
            "layer": "ticket", "ticket": tid, "path": "docs/no-such.md"})
        self.assertTrue(missing_file["ok"], missing_file)
        self.assertFalse(missing_file["result"]["exists"])
        self.assertEqual(missing_file["result"]["size"], 0)
        missing = self._run("artifacts-read", {
            "layer": "ticket", "ticket": "T-no-such-" + stamp, "path": "x.md"})
        self.assertFalse(missing["ok"])
        self.assertEqual((missing.get("failed") or {}).get("result", {}).get("code"),
                         "missing_project")

    def test_artifacts_index_tree_groups_tickets_under_project(self):
        """文档目录树：公共平铺，项目文档与其工单文档按归属归到项目节点下。"""
        rows = [
            {"path": "public/plan-structure.md", "layer": "public",
             "doc_kind": "non_artifact", "source": "system", "name": "plan-structure.md"},
            {"path": "projects/重构/docs/notes.md", "layer": "project", "project": "重构",
             "doc_kind": "artifact", "source": "system", "name": "notes.md"},
            {"path": "projects/重构/tickets/t-20261117-0003/docs/pm/plan.md", "layer": "ticket",
             "project": "重构", "ticket": "t-20261117-0003",
             "doc_kind": "artifact", "source": "system", "name": "plan.md"},
        ]
        tickets = [{"id": "T-20261117-0003", "project": "重构", "title": "流式去重"}]
        out = self.ctx.api.call("artifacts.group", {"entries": rows, "tickets": tickets})
        self.assertEqual(out["counts"], {"public": 1, "project": 1, "ticket": 1})
        top = {n["type"] + ":" + n.get("label", ""): n for n in out["tree"]}
        self.assertIn("public:公共", top)
        proj = top["project:重构"]
        kinds = [c["type"] for c in proj["children"]]
        self.assertEqual(kinds.count("doc"), 1)
        ticket_nodes = [c for c in proj["children"] if c["type"] == "ticket"]
        self.assertEqual(len(ticket_nodes), 1)
        self.assertEqual(ticket_nodes[0]["children"][0]["project"], "重构")
        self.assertTrue(ticket_nodes[0]["label"].startswith("T-"))

    def test_codec_decode_hex_utf8_and_binary(self):
        """hex 解码成形：utf8 直出；非 utf8 退 base64；超阈值标 truncated。"""
        text = "计划正文"
        raw = text.encode("utf-8")
        ok = self.ctx.api.call("codec.decode_hex", {"hex": raw.hex(),
                                                    "size": len(raw), "max_bytes": 4096})
        self.assertEqual(ok["encoding"], "utf8")
        self.assertEqual(ok["text"], text)
        self.assertFalse(ok["truncated"])
        bin_raw = b"\xff\xfe\x00\x01"
        bad = self.ctx.api.call("codec.decode_hex", {"hex": bin_raw.hex(),
                                                      "size": len(bin_raw), "max_bytes": 4096})
        self.assertEqual(bad["encoding"], "binary")
        self.assertTrue(bad["needs_encode"])
        self.assertTrue(bad["text"])
        trunc = self.ctx.api.call("codec.decode_hex", {"hex": raw.hex(),
                                                       "size": len(raw), "max_bytes": 2})
        self.assertTrue(trunc["truncated"])

    def test_logs_index_tree_leaf_carries_name_and_type(self):
        """日志目录叶子：带 type=log 与 name/path，前端按叶子渲染不空卡。"""
        rows = [
            {"path": "channels/web.jsonl", "layer": "public", "kind": "channel",
             "name": "web.jsonl", "source": "system"},
            {"path": "projects/重构/tickets/t-1/tool/a.txt", "layer": "ticket",
             "project": "重构", "ticket": "t-1", "kind": "tool", "name": "a.txt"},
        ]
        tickets = [{"id": "T-1", "project": "重构", "title": "工具输出"}]
        out = self.ctx.api.call("logs.group", {"entries": rows, "tickets": tickets})
        self.assertEqual(out["counts"], {"public": 1, "project": 0, "ticket": 1})
        leaf = out["tree"][0]["children"][0]
        self.assertEqual(leaf["type"], "log")
        self.assertEqual(leaf["name"], "web.jsonl")
        self.assertEqual(leaf["path"], "channels/web.jsonl")
        proj = next(n for n in out["tree"] if n["type"] == "project")
        tnode = proj["children"][0]
        self.assertEqual(tnode["children"][0]["type"], "log")

    def test_tool_boundary_normalizes_scope(self):
        """工具执行边界先剥层前缀：模型传整段 project/ticket 也不会拼暗路径。"""
        import time as _time
        stamp = str(_time.time_ns())
        project = "scope-tool-" + stamp
        self._run("projects-create", {"name": project})
        t = self._run("ticket-create", {"project": project, "title": "边界归一",
                                        "goal": "验证工具参数边界"})["result"]
        pid = self.ctx.api.call("store.id", {"value": project}, caller=None)["id"]
        tid = self.ctx.api.call("store.id", {"value": t["id"]}, caller=None)["id"]
        wrote = self.ctx.api.call("tools.execute", {
            "name": "artifact_write",
            "args": {"layer": "ticket", "project": "projects/" + pid,
                     "ticket": "tickets/" + t["id"],
                     "path": "projects/%s/tickets/%s/docs/boundary.md" % (pid, t["id"]),
                     "content": "边界归一"}}, caller=None)
        self.assertTrue(wrote.get("ok"), wrote)
        read = self.ctx.api.call("tools.execute", {
            "name": "artifact_read",
            "args": {"layer": "ticket", "project": "projects/" + pid,
                     "ticket": "tickets/" + t["id"], "path": "docs/boundary.md"}},
            caller=None)
        self.assertIn("边界归一", read.get("text", ""))
        self.assertFalse(any("projects/projects-" in p for p in
                             self._glob("agent/artifacts", "projects/**")))

    def test_bindrole_concurrent_update_keeps_all_roles(self):
        """并行派岗只走锁内读改写：两个会话同时绑，任何一条都不能被旧快照覆盖。"""
        import concurrent.futures
        import time as _time
        stamp = str(_time.time_ns())
        project = "role-race-" + stamp
        self._run("projects-create", {"name": project})
        t = self._run("ticket-create", {"project": project, "title": "并发绑岗",
                                        "goal": "验证角色绑定不丢"})["result"]
        tp = self.ctx.api.call("tickets.record_path", {"id": t["id"]}, caller=None)

        def bind(i):
            return self.ctx.api.call("store.update", {
                "module": "agent/tickets", "path": tp["path"],
                "fn": "tickets.bindrole",
                "args": {"session": "s%d-%s" % (i, stamp), "role": "developer",
                         "display": "dev%d" % i, "task": "t%d" % i,
                         "now": "2026-12-01T00:00:0%d" % i}}, caller=None)

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            out = list(ex.map(bind, (1, 2)))
        self.assertTrue(all(x.get("ok") for x in out), out)
        rec = self.ctx.api.call("store.read", {
            "module": "agent/tickets", "path": tp["path"]}, caller=None)["value"]
        sessions = {r.get("session") for r in rec.get("roles") or []}
        self.assertEqual(sessions, {"s1-" + stamp, "s2-" + stamp},
                         "并发绑岗被旧快照覆盖: %s" % rec.get("roles"))

    def test_ticket_artifact_project_follows_ticket(self):
        """ticket 层写产物：归属项目以工单记录为准，模型传错/漏填都不能错位到 projects/item。"""
        proj = self._run("projects-create", {"name": "产物归属项目"})["result"]
        pid = proj["id"]
        t = self._run("ticket-create", {"title": "归属工单", "goal": "x",
                                        "project": pid})["result"]
        # 故意传错 project：落盘仍归工单记录的项目
        self._run("artifacts-write", {"layer": "ticket", "project": "WRONG-PID",
                                      "ticket": t["id"], "path": "docs/pm/plan.md",
                                      "content": "计划正文"})
        # 漏填 project：同样归工单项目，不兜底到 projects/item
        self._run("artifacts-write", {"layer": "ticket", "ticket": t["id"],
                                      "path": "docs/pm/note.md", "content": "备注正文"})
        nid = self.ctx.api.call("store.id", {"value": t["id"]})["id"]
        paths = self._glob("agent/artifacts", "projects/**")
        self.assertTrue(any("projects/%s/tickets/%s/" % (pid, nid) in p for p in paths),
                        "产物应落在工单归属项目下: %s" % paths)
        self.assertFalse(any("projects/wrong-pid" in p for p in paths),
                         "错误 project 不得被采信: %s" % paths)
        self.assertFalse(any("/projects/item/" in p for p in paths),
                         "漏填 project 不得兜底到 projects/item: %s" % paths)

    def test_project_workspace_root_config(self):
        """项目路径：建项目时落到档案，工作区解析给出共享层与工单隔离目录；清空回 legacy。"""
        root = Path(tempfile.mkdtemp(dir=self.tmp.name)) / "workspace-root"
        created = self._run("projects-create", {
            "name": "workspace-config", "root": str(root)})["result"]
        self.assertEqual(Path(created["root"]), root.resolve())
        ws = self._run("project-workspace", {"project": created["id"]})["result"]
        self.assertTrue(ws["ok"])
        self.assertEqual(ws["mode"], "root")
        self.assertEqual(ws["root_label"], str(root.resolve()))
        for layer in ("documents", "logs", "artifacts", "tickets"):
            try:
                Path(ws["dirs"][layer]).resolve().relative_to(root.resolve())
            except ValueError:
                self.fail("工作区层越出项目根: %s" % ws["dirs"][layer])
        self.assertEqual(Path(ws["dirs"]["tickets"]).resolve(), root.resolve() / "tickets")
        self.assertEqual(ws["ticket_pattern"], str(root.resolve() / "tickets") + "/<工单ID>")
        self.assertEqual([x["name"] for x in ws["layers"]],
                         ["项目根", "公共文档", "公共日志", "公共交付件", "工单工作区"])

        self._run("projects-set-root", {
            "id": created["id"], "root": ""})
        after = self._run("projects-get", {"id": created["id"]})["result"]
        self.assertEqual(after["root"], "")
        ws2 = self._run("project-workspace", {"project": created["id"]})["result"]
        self.assertEqual(ws2["mode"], "legacy")
        self.assertEqual(ws2["root_label"], "系统默认目录")
        self.assertIsNone(ws2["root"])
        # 同一状态两处口径必须一致：折叠区里项目根那行不得再喊“未配置”。
        self.assertEqual([x for x in ws2["layers"] if x["name"] == "项目根"][0]["path"],
                         ws2["root_label"])

    def test_project_lifecycle(self):
        """项目：建 → 列表露出字段 → 归档 → 彻底删除（纯形状解包不能漏层）。"""
        created = self._run("projects-create", {"name": "proj-test"})["result"]
        self.assertTrue(created["id"])
        self.assertEqual(created["name"], "proj-test")
        self.assertFalse(created["archived"])
        self.assertTrue(created["created"])

        pid = created["id"]
        rec = self.ctx.api.call("store.read", {"module": "agent/projects",
                                "path": pid + ".yaml"}).get("value") or {}
        ov = rec.get("overrides") or {}
        for kind in ("roles", "flows", "skills", "tools"):
            self.assertEqual(ov.get(kind) or [], [], "新项目覆盖层应默认为全启用: %s" % kind)
        for fname in ("roles.yaml", "flows.yaml", "skills.yaml", "tools.yaml"):
            snap = self.ctx.api.call("store.read", {"module": "agent/projects",
                                     "path": "projects/%s/%s" % (pid, fname)})
            self.assertIsNone(snap.get("value"), "新项目不应再物理拷贝库副本: %s" % fname)
        pos = self._run("project-positions", {"id": pid})["result"]
        self.assertGreaterEqual(len(pos["items"]), 1)

        listed = self._run("projects-list", {})["result"]["items"]
        mine = [p for p in listed if p["id"] == created["id"]]
        self.assertEqual(len(mine), 1)

        archived = self._run("projects-archive", {"id": created["id"]})["result"]
        self.assertTrue(archived["archived"])

        gone = self._run("projects-delete", {"id": created["id"], "purge": True})["result"]
        self.assertTrue(gone["deleted"])
        after = self._run("projects-list", {})["result"]["items"]
        self.assertFalse(any(p["id"] == created["id"] for p in after))

    def test_project_purge_cascades_children(self):
        """彻底删项目：工单、PM 会话、项目产物、项目知识一并清；public 知识保留。"""
        proj = self._run("projects-create", {"name": "级联删除项目"})["result"]
        pid = proj["id"]
        t = self._run("ticket-create", {"title": "级联工单", "goal": "x",
                                         "project": pid})["result"]
        pm = t["pm"]
        self._run("artifacts-write", {"layer": "ticket", "project": pid, "ticket": t["id"],
                                      "path": "docs/pm/plan.md", "content": "计划正文"})
        self._run("knowledge-write", {"layer": "project", "project": pid, "name": "decisions",
                                      "content": "项目取舍"})
        self._run("knowledge-write", {"layer": "ticket", "ticket": t["id"], "name": "note",
                                      "content": "工单层知识"})
        self._run("knowledge-write", {"layer": "public", "name": "keep-public",
                                       "content": "全局保留"})
        # 对照项目：purge 本项目时它的工单/会话/知识必须原样保留
        proj2 = self._run("projects-create", {"name": "留存对照项目"})["result"]
        t2 = self._run("ticket-create", {"title": "对照工单", "project": proj2["id"]})["result"]
        pm2 = t2["pm"]
        self._run("knowledge-write", {"layer": "project", "project": proj2["id"],
                                      "name": "keep-other", "content": "对照项目取舍"})
        # 删前确实落了盘（按精确会话文件判定，避免 pm-1 命中 pm-12 之类历史样例）
        pm_path = "sessions/%s.yaml" % pm
        self.assertIn(pm_path, self._glob("agent/logs", "sessions/*.yaml"))
        self.assertTrue(any(pid in a for a in self._glob("agent/artifacts", "projects/**")))
        self.assertTrue(any(pid in k for k in self._glob("agent/knowledge", "projects/**")))

        # 删除前等在途会话收尾：否则最后一轮落盘会把刚删的 pm 会话写回来。
        for _ in range(200):
            if not self.ctx.runtime.active_keys():
                break
            time.sleep(0.02)
        self._run("projects-delete", {"id": pid, "purge": True})

        # 项目档与工单目录
        self.assertFalse(any(p["id"] == pid for p in
                             self._run("projects-list", {})["result"]["items"]))
        self.assertFalse(any(x["id"] == t["id"] for x in
                             self._run("ticket-list", {})["result"]["items"]))
        # 会话按被删工单集合清掉
        self.assertNotIn(pm_path, self._glob("agent/logs", "sessions/*.yaml"))
        # 项目产物 / 项目知识前缀整棵清掉
        self.assertEqual(self._glob("agent/artifacts", "projects/%s/**" % pid), [])
        self.assertEqual(self._glob("agent/knowledge", "projects/%s/**" % pid), [])
        # 工单 ticket 层知识随工单清掉（前缀 tickets/<tid>，不在项目知识树下；tid 归一为小写）
        nid = self.ctx.api.call("store.id", {"value": t["id"]})["id"]
        self.assertEqual(self._glob("agent/knowledge", "tickets/%s/**" % nid), [])
        # 索引也是归属的一部分：知识/产物/日志清单里不得再有已删项目或工单的条目
        gone_tickets = {str(t["id"]).lower(), nid}
        for module in ("agent/knowledge", "agent/artifacts", "agent/logs"):
            row = self.ctx.api.call("store.read", {"module": module,
                                                   "path": "index.yaml"})
            entries = (row.get("value") or {}).get("entries") or []
            self.assertFalse(any(e.get("project") == pid or
                                 str(e.get("ticket") or "").lower() in gone_tickets
                                 for e in entries),
                             "%s 清单仍留有已删项目条目: %s" % (module, entries))
        # public 层知识不被误删
        pub = self._run("knowledge-read", {"layer": "public", "name": "keep-public"})
        self.assertIn("全局保留", pub["result"]["content"])
        # 对照项目的工单、会话、项目知识原样保留
        self.assertTrue(any(x["id"] == t2["id"] for x in
                             self._run("ticket-list", {})["result"]["items"]))
        self.assertTrue(any(pm2 in s for s in self._glob("agent/logs", "sessions/*.yaml")))
        other = self._run("knowledge-read", {"layer": "project", "project": proj2["id"],
                                              "name": "keep-other"})
        self.assertIn("对照项目取舍", other["result"]["content"])

    def test_project_rename_keeps_identity_and_data(self):
        """改名只换显示名：id 稳定，工单/知识仍挂同一项目；删除仍能级联清干净。"""
        proj = self._run("projects-create", {"name": "改名前项目"})["result"]
        pid = proj["id"]
        t = self._run("ticket-create", {"title": "改名工单", "project": pid})["result"]
        self._run("knowledge-write", {"layer": "project", "project": pid,
                                      "name": "identity-note", "content": "身份不变"})
        renamed = self._run("projects-rename", {"id": pid, "name": "改名后项目"})["result"]
        self.assertEqual(renamed["id"], pid)
        self.assertEqual(renamed["name"], "改名后项目")
        got = self._run("projects-get", {"id": pid})["result"]
        self.assertEqual(got["name"], "改名后项目")
        self.assertTrue(any(x["id"] == t["id"] and x["project"] == pid for x in
                             self._run("ticket-list", {})["result"]["items"]))
        note = self._run("knowledge-read", {"layer": "project", "project": pid,
                                            "name": "identity-note"})
        self.assertIn("身份不变", note["result"]["content"])
        # 改名后删除，仍按同一 id 清掉知识目录与索引
        self._run("projects-delete", {"id": pid, "purge": True})
        self.assertEqual(self._glob("agent/knowledge", "projects/%s/**" % pid), [])
        row = self.ctx.api.call("store.read", {"module": "agent/knowledge",
                                               "path": "index.yaml"})
        entries = (row.get("value") or {}).get("entries") or []
        self.assertFalse(any(e.get("project") == pid for e in entries))

    def test_ticket_lifecycle_and_role_tool(self):
        proj = self._run("projects-create", {"name": "工单归属项目"})["result"]
        c = self._run("ticket-create", {"title": "冒烟任务", "goal": "验证工单流程",
                                        "project": proj["id"]})
        t = c["result"]
        self.assertTrue(t["pm"], "PM 会话未创建")
        self.assertEqual(t["status"], "running", "PM 已开工，状态应离开排队态")
        # 建单即交首轮开工：dispatch 一把钥匙指向 PM 会话，由 apply 后台派发
        run_eff = next((e for e in t["effects"] if e["kind"] == "dispatch"), None)
        self.assertIsNotNone(run_eff, "建单后未派发首轮 session-run")
        self.assertEqual(run_eff["id"], "session-run")
        self.assertEqual(run_eff["key"], t["pm"])
        self.assertEqual(run_eff["input"], {"id": t["pm"]})
        # PM 会话挂在工单上；拉一个角色会话
        rs = self._run("ticket-role-spawn", {"id": t["id"], "role": "developer",
                                             "task": "写一份 docs/handoff/developer.md"})
        self.assertTrue(rs["result"]["session"].startswith("role-"))
        # 列表与回读
        lst = self._run("ticket-list", {})
        self.assertTrue(any(x["id"] == t["id"] for x in lst["result"]["items"]))
        g = self._run("ticket-get", {"id": t["id"]})
        self.assertEqual(g["result"]["status"], "running")
        # 无子单，可直接结单
        self._run("ticket-close", {"id": t["id"], "summary": "验证完成",
                                   "verdict": "accepted"})
        got = self._run("ticket-get", {"id": t["id"]})
        self.assertEqual(got["result"]["status"], "closed")

    def test_ticket_role_spawn_reuses_same_role_on_second_call(self):
        """AC1/AC3 端到端：同工单同岗位第二次派单复用旧会话并追加任务，任务不被收尾覆盖。

        T-20261129-0001：这里曾先 runtime.stop(sid1) 再手工置 idle，等于先停轮次再写盘，
        把竞态直接绕过去了（AC3 明令禁止）。现在走真实 spawn/reuse，不加 sleep、不停轮次。
        竞态本身由 test_run_pure 的 finish+latest 确定性用例覆盖；本用例只核用户可观察结果：
        同岗复用、两条任务都在且不重复、追加任务排在首轮之后、最终 idle。
        """
        proj = self._run("projects-create", {"name": "同岗复用项目"})["result"]
        t = self._run("ticket-create", {"title": "同岗复用", "project": proj["id"]})["result"]
        r1 = self._run("ticket-role-spawn", {"id": t["id"], "role": "developer",
                                             "task": "第一条任务"})["result"]
        sid1 = r1["session"]
        path = "sessions/%s.yaml" % sid1
        # 不再断言“首轮仍在途”：test_core 里 spawn 返回时首轮常已自然收尾（status=idle），
        # 该前提不成立；不为造在途而加 sleep/stop/Event（AC3 禁止绕竞态）。
        # 收尾合并的确定性竞态由 test_run_pure 的 finish+latest 用例覆盖，
        # 本用例只验端到端可观察结果：同岗复用、追加任务保留且不重复、顺序在首轮之后、终态 idle。
        r2 = self._run("ticket-role-spawn", {"id": t["id"], "role": "developer",
                                                "task": "第二条任务"})["result"]
        self.assertEqual(r2["session"], sid1, "同岗不得新建第二条")
        self.assertTrue(r2.get("reused"), "工单回执应标重复用")
        g2 = self._run("ticket-get", {"id": t["id"]})["result"]
        self.assertEqual([x["session"] for x in g2["roles"]], [sid1],
                         "工单 roles 只能挂一条同岗会话线")
        # 先等第二条任务真正进会话：复用派单是异步起轮的，会话可能短暂回 idle，
        # 旧条件（idle 且全局无 active）会在任务入队前就 break，CI 慢机上稳定误判丢失。
        deadline = time.time() + 60
        fresh = {}
        while time.time() < deadline:
            fresh = self.ctx.api.call("store.read", {"module": "agent/logs",
                                                     "path": path}).get("value") or {}
            if any("第二条任务" in str(m.get("content") or "")
                   for m in fresh.get("messages") or []):
                break
            time.sleep(0.05)
        # 再等本轮收尾落盘：状态回 idle 即收口（收尾写盘就是被测路径）。
        while time.time() < deadline:
            fresh = self.ctx.api.call("store.read", {"module": "agent/logs",
                                                     "path": path}).get("value") or {}
            if fresh.get("status") == "idle":
                break
            time.sleep(0.05)
        contents = [m.get("content") for m in fresh.get("messages") or []]
        if __import__("os").environ.get("DBG"):
            __import__("sys").stderr.write("DBG messages=%r\n" % [(m.get("id"), m.get("role"), (m.get("content") or "")[:20]) for m in fresh.get("messages") or []])
        self.assertIn("第二条任务", contents, "运行中追加的任务被旧轮收尾覆盖丢失")
        self.assertEqual(contents.count("第二条任务"), 1, "追加任务重复落库")
        first_idx = next((i for i, c in enumerate(contents)
                          if "第一条任务" in str(c or "")), None)
        self.assertIsNotNone(first_idx, "首轮任务被覆盖丢失")
        self.assertGreater(contents.index("第二条任务"), first_idx,
                           "盘上顺序被改写：追加任务应排在首轮任务之后")
        self.assertEqual(fresh.get("status"), "idle", "收尾未把会话复位 idle")
        got = self._run("ticket-get", {"id": t["id"]})["result"]
        self.assertTrue(any(h.get("event") == "role_reuse" for h in got["history"]))

    def test_ticket_close_archives_transcript_and_recycles_sessions(self):
        """结单：往来对话固化进工单 transcript，随后 PM/角色会话文件被回收。"""
        proj = self._run("projects-create", {"name": "结单回收项目"})["result"]
        c = self._run("ticket-create", {"title": "回收工单", "goal": "结单后回收会话",
                                        "project": proj["id"]})
        t = c["result"]
        pm = t["pm"]
        rs = self._run("ticket-role-spawn", {"id": t["id"], "role": "developer",
                                             "task": "写交接文档"})
        role_sid = rs["result"]["session"]
        self.assertTrue(any(pm in s for s in self._glob("agent/logs", "sessions/*.yaml")))
        pre = self.ctx.api.call("store.read", {
            "module": "agent/logs", "path": "index.yaml",
            "fallback": {"entries": []}})["value"]["entries"]
        pre_names = {e["name"] for e in pre}
        self.assertIn(pm, pre_names, "PM 会话未登记日志清单")
        self.assertIn(role_sid, pre_names, "角色会话未登记日志清单")
        pm_entry = next(e for e in pre if e["name"] == pm)
        self.assertEqual(pm_entry["category"], "log")
        self.assertEqual(pm_entry["source"], "system")
        self.assertEqual(pm_entry["kind"], "session")
        closed = self._run("ticket-close", {"id": t["id"], "summary": "验收通过",
                                   "verdict": "accepted"})
        removed = [e["path"] for e in closed["result"]["effects"] if e["kind"] == "remove"]
        self.assertIn("sessions/%s.yaml" % pm, removed)
        self.assertIn("sessions/%s.yaml" % role_sid, removed)
        left = self._glob("agent/logs", "sessions/*.yaml")
        # 精确到文件名：子串匹配会把 pm-2 撞上 pm-20.yaml 这类别的用例产物，负载下假红
        left_names = {s.rsplit("/", 1)[-1] for s in left}
        self.assertNotIn("%s.yaml" % pm, left_names, "PM 会话未被回收")
        self.assertNotIn("%s.yaml" % role_sid, left_names, "角色会话未被回收")
        post = self.ctx.api.call("store.read", {
            "module": "agent/logs", "path": "index.yaml",
            "fallback": {"entries": []}})["value"]["entries"]
        post_names = {e["name"] for e in post}
        self.assertNotIn(pm, post_names, "PM 会话清单条目未随回收清除")
        self.assertNotIn(role_sid, post_names, "角色会话清单条目未随回收清除")
        # 对话已固化：会话文件删除后，线程仍从工单 transcript 回填出往来消息
        th = self._run("ticket-thread", {"id": t["id"]})["result"]
        self.assertTrue(th["thread"]["messages"], "结单后工单未回填留档对话")

    def test_project_tree_thread_and_positions(self):
        """项目→工单分级树；工单 1:1 主会话线程；岗位带流程规范。"""
        proj = self._run("projects-create", {"name": "分级树项目"})["result"]
        c = self._run("ticket-create", {"title": "分级工单", "project": proj["id"]})["result"]
        tree = self._run("project-tree", {})["result"]
        node = next((n for n in tree["items"] if n["project"]["id"] == proj["id"]), None)
        self.assertIsNotNone(node, "分级树里找不到项目节点")
        self.assertTrue(any(x["id"] == c["id"] for x in node["tickets"]))
        th = self._run("ticket-thread", {"id": c["id"]})["result"]
        self.assertEqual(th["ticket"]["id"], c["id"])
        self.assertEqual(th["thread"]["id"], c["pm"])
        self.assertIn("roles", th)
        plist = self._run("position-list", {})["result"]
        self.assertTrue(plist["items"])
        arch = next((x for x in plist["items"] if x["id"] == "architect"), None)
        self.assertIsNotNone(arch)
        self.assertIn("flow", arch)
        pget = self._run("position-get", {"id": "architect"})["result"]
        self.assertEqual(pget["id"], "architect")
        self.assertTrue(pget["prompt_file"])
        self.assertTrue(pget["prompt"].strip(), "岗位详情应透出提示词正文")
        arch_check = (pget["flow"]["checks"] or [])[0]
        self.assertTrue(arch_check["desc"], "检查规则应带可读说明")
        self.assertIn("任一", arch_check["desc"])
        # PM 作为内置只读岗位进库，不可派单；单条详情同样可取 sessions 侧提示词正文
        pm = next((x for x in plist["items"] if x["id"] == "pm"), None)
        self.assertIsNotNone(pm, "岗位库缺只读 PM 条目")
        self.assertTrue(pm["readonly"])
        self.assertTrue(pm["system"])
        pmget = self._run("position-get", {"id": "pm"})["result"]
        self.assertEqual(pmget["id"], "pm")
        self.assertTrue(pmget["readonly"])
        self.assertTrue(pmget["prompt"].strip(), "PM 详情应透出 sessions 侧提示词正文")

    def test_ticket_child_append_survives_stale_snapshot(self):
        """父单挂子单必须锁内读改写：旧快照回写不能把并发追加的 children 抹掉。

        这段真实复现拆单竞态：A 先读到没有子单的父档，B 挂上 T-1/T-2，
        A 再整档写回。`merge_lists` 让 A 的 children/history 按追加语义合并，
        挂链本身走 `store.update`，读与写在同一个锁里。
        """
        path = "tests/T-race.yaml"
        base = {"id": "T-race", "children": [], "history": [{"event": "build"}]}
        self.ctx.api.call("store.write", {"module": "agent/tickets", "path": path,
                                          "value": base}, caller=None)
        stale = {"id": "T-race", "children": [], "history": [{"event": "build"}]}
        for child in ("T-1", "T-2"):
            out = self.ctx.api.call("tickets.append_child", {
                "path": path, "child": child, "tpl": "拆出 {child}", "now": 1}, caller=None)
            self.assertTrue(out.get("ok"), out)
            applied = self.ctx.api.call("runtime.apply", {"effect": out["effects"]}, caller=None)
            self.assertTrue(applied.get("ok"), applied)
        self.ctx.api.call("store.write", {
            "module": "agent/tickets", "path": path, "value": stale,
            "merge_lists": ["children", "history"]}, caller=None)
        rec = self.ctx.api.call("store.read", {
            "module": "agent/tickets", "path": path}, caller=None).get("value") or {}
        self.assertEqual(rec.get("children"), ["T-1", "T-2"])
        # 追加事件也在：旧快照里的 build 在前，盘上新增的 child_split 不丢。
        self.assertEqual([x.get("event") for x in rec.get("history") or []],
                         ["build", "child_split", "child_split"])

        # 存储原语自己的边界：缺档、缺函数、坏档都不静默覆盖。
        self.assertEqual(self.ctx.api.call("store.update", {
            "module": "agent/tickets", "path": "tests/none.yaml",
            "fn": "tickets.bindchild"}, caller=None).get("code"), "not_found")
        self.assertEqual(self.ctx.api.call("store.update", {
            "module": "agent/tickets", "path": path}, caller=None).get("code"), "missing_fn")
        self.assertEqual(self.ctx.api.call("tickets.append_child", {
            "path": "", "child": "T-3"}, caller=None).get("code"), "bad_input")
        self.assertEqual(self.ctx.api.call("tickets.append_child", {
            "path": path, "child": ""}, caller=None).get("code"), "bad_input")
        self.ctx.api.call("store.write_text", {
            "module": "agent/tickets", "path": "tests/bad.yaml", "text": "["}, caller=None)
        self.assertEqual(self.ctx.api.call("store.write", {
            "module": "agent/tickets", "path": "tests/bad.yaml", "value": {"a": 1},
            "merge_lists": ["children"]}, caller=None).get("code"), "decode_error")
        self.assertEqual(self.ctx.api.call("store.update", {
            "module": "agent/tickets", "path": "tests/bad.yaml",
            "fn": "tickets.bindchild"}, caller=None).get("code"), "decode_error")
        # 纯函数拒绝时 update 不落盘
        self.assertEqual(self.ctx.api.call("store.update", {
            "module": "agent/tickets", "path": path, "fn": "tickets.err",
            "args": {"code": "refused", "status": 409}}, caller=None).get("code"), "refused")

    def test_ticket_requires_existing_project(self):
        """工单必须绑定存在的项目：缺项目 / 项目不存在都被拦下。"""
        miss = self._run("ticket-create", {"title": "无项目工单"})["result"]
        self.assertEqual(miss["code"], "missing_project")
        ghost = self._run("ticket-create", {"title": "幽灵项目工单",
                                            "project": "no-such-proj"})["result"]
        self.assertEqual(ghost["code"], "not_found")

    def test_stall_audit_ticket_skips_pm_and_dispatch(self):
        """停滞审计单不拉 PM，也不派发首轮开工。"""
        proj = self._run("projects-create", {"name": "审计归属项目"})["result"]
        audit = self._run("ticket-create", {"title": "停滞审计", "project": proj["id"],
                                            "kind": "stall-audit"})["result"]
        self.assertEqual(audit["pm"], "")
        self.assertNotIn("dispatch", [e["kind"] for e in audit["effects"]])

    def test_session_spawn_send_run_wait(self):
        sp = self._run("session-spawn", {"kind": "role", "role": "developer",
                                          "name": "dev", "ticket": "T-1"})
        sid = sp["result"]["id"]
        self.assertEqual(sp["result"]["status"], "idle")
        # 角色人设必须进 system 消息（嵌套需求结果要解到 .result.prompt）
        sysmsg = next(m for m in sp["result"]["messages"] if m["role"] == "system")
        # 岗位提示词已是纯 prose（不再套“你是 XX 角色”模板），按角色专属职责句断言
        self.assertIn("按验收标准实现代码并交付", sysmsg["content"])
        # 岗位红线/必做进系统提示词；工具清单按岗位名单裁剪落会话 meta
        self.assertIn("必须做到", sysmsg["content"])
        self.assertIn("禁止事项", sysmsg["content"])
        names = {t["name"] for t in sp["result"].get("meta", {}).get("tools") or []}
        self.assertIn("artifact_read", names)
        self.assertNotIn("role_spawn", names)
        # 流程约束独立成结构化消息：流程标识/当前态/状态全集/验收标准随消息落盘
        ctx_msg = next((m for m in sp["result"]["messages"]
                        if m.get("kind") == "flow-context"), None)
        self.assertIsNotNone(ctx_msg, "应落独立流程约束消息")
        c = ctx_msg["constraint"]
        self.assertEqual(c["flow"]["id"], "developer")
        self.assertIn("understand", c["active"])
        # 开发岗真实 git 流程：理解 → 特性分支 → 实现 → 自验 → CI → 评审合并
        self.assertEqual([s["id"] for s in c["states"]],
                         ["understand", "branch", "implement", "verify", "deliver", "ci", "merge"])
        self.assertTrue(c["checks"])
        self.assertEqual(sp["result"]["meta"]["flow"]["id"], "developer")
        self._run("session-send", {"id": sid, "text": "开始"})
        # 收口步桩返回严格 JSON：reply 进气泡，summary 拆出存滚动摘要
        import json as _json
        def stub_json(ctx, payload):
            return {"ok": True, "status": 200, "headers": {},
                    "items": [{"choices": [{"delta": {"content": _json.dumps(
                        {"reply": "（测试）已完成。", "summary": "本轮结论：验证通过"},
                         ensure_ascii=False)}, "finish_reason": "stop"}]}]}
        self.ctx.api.substitute("net.request_stream", stub_json)
        try:
            self._run("session-run", {"id": sid})
            done = self._run("session-wait", {"id": sid})["result"]
            self.assertEqual(done["status"], "idle")
            self.assertIn("测试", done["content"])
            # 一轮收口后滚动摘要已回填；原始往返仍全量存档
            rec = self.ctx.api.call("store.read", {"module": "agent/logs",
                                    "path": "sessions/%s.yaml" % sid}).get("value") or {}
            self.assertEqual(rec.get("summary"), "本轮结论：验证通过")
            self.assertTrue(any(m["role"] == "assistant" for m in rec.get("messages") or []))
            # 状态机卡片和工具清单同级：每轮都压进首条 system，收口后随会话存档
            head = next(m for m in rec["messages"] if m["role"] == "system")["content"]
            self.assertIn("## 流程阶段", head)
            self.assertIn("当前阶段", head)
            self.assertIn("understand", head)
            self.assertEqual(head.count("## 流程阶段"), 1)
            # 纯文本结束不再回灌：阶段原样继承，也不产生“未上报 stage”的告警
            self.assertFalse(any(m.get("kind") == "stage-nudge" for m in rec["messages"]))
            self.assertNotIn("stage_alert", rec["meta"])
            # 存档气泡只存 reply，不夹带摘要 JSON
            self.assertNotIn("summary", done["content"])
        finally:
            self.ctx.api.substitute("net.request_stream", self.fake_net)
            self._remove_session(sid)

    def test_spawn_pm_keeps_ref_contract(self):
        """PM 的 states 只有 {ref}：spawn 覆盖层不能把它清空，否则首轮迁移必 illegal_start。"""
        sp = self._run("session-spawn", {"kind": "role", "role": "pm",
                                         "name": "pm", "ticket": "T-REF"})["result"]
        machine = sp["meta"]["machine"]
        self.assertEqual(machine["initial"], "req.intake")
        self.assertIn("req.intake", machine["by_id"])
        self.assertIn("req.structure", machine["by_id"])
        self.assertEqual(sp["meta"]["active"], ["req.intake"])
        self._remove_session(sp["id"])

    def test_spawn_reuses_active_same_role_no_duplicate(self):
        """重复触发同岗：已有在途会话时复用，不并出第二条同岗线。"""
        sp1 = self._run("session-spawn", {"kind": "role", "role": "developer",
                                          "name": "dev", "ticket": "T-IDEM"})["result"]
        sid1 = sp1["id"]
        # 模拟后台已接手：置在途并回写落盘
        path = "sessions/%s.yaml" % sid1
        rec = self.ctx.api.call("store.read", {"module": "agent/logs",
                                               "path": path}).get("value") or {}
        rec = self.ctx.api.call("sessions.mark", {"rec": rec, "status": "running"})
        self.ctx.api.call("store.write", {"module": "agent/logs", "path": path, "value": rec})
        # 第二次同工单同岗触发：复用已有在途会话，不新建
        sp2 = self._run("session-spawn", {"kind": "role", "role": "developer",
                                          "name": "dev", "ticket": "T-IDEM"})["result"]
        self.assertEqual(sp2["id"], sid1, "在途同岗会话应被复用，不新建")
        self.assertTrue(sp2.get("reused"), "复用分支应带 reused 标记")
        # 落盘上该工单的 developer 会话仍只有一条
        rows = [self.ctx.api.call("store.read", {"module": "agent/logs", "path": p}).get("value") or {}
                for p in self._glob("agent/logs", "sessions/*.yaml")]
        dev = [r for r in rows if r.get("ticket") == "T-IDEM" and r.get("role") == "developer"]
        self.assertEqual(len(dev), 1)
        self.ctx.api.call("store.remove", {"module": "agent/logs",
                                           "path": "sessions/%s.yaml" % sid1})

    def test_spawn_reuses_idle_same_role_and_delivers_task(self):
        """重复 role_spawn：已有 idle 同岗会话时复用，并把新任务作为 user 消息追加。"""
        sp1 = self._run("session-spawn", {"kind": "role", "role": "developer",
                                          "name": "dev", "ticket": "T-IDLE"})["result"]
        sid1 = sp1["id"]
        path = "sessions/%s.yaml" % sid1
        rec = self.ctx.api.call("store.read", {"module": "agent/logs",
                                               "path": path}).get("value") or {}
        rec = self.ctx.api.call("sessions.mark", {"rec": rec, "status": "idle"})
        self.ctx.api.call("store.write", {"module": "agent/logs", "path": path, "value": rec})
        sp2 = self._run("session-spawn", {"kind": "role", "role": "developer",
                                          "name": "dev", "ticket": "T-IDLE",
                                          "task": "补充任务：沿同一会话继续"})["result"]
        self.assertEqual(sp2["id"], sid1, "idle 同岗会话应被复用，不新建")
        self.assertTrue(sp2.get("reused"), "复用分支应带 reused 标记")
        fresh = self.ctx.api.call("store.read", {"module": "agent/logs",
                                                 "path": path}).get("value") or {}
        self.assertEqual(fresh.get("status"), "queued", "复用后应回到 queued 等派发")
        self.assertEqual((fresh.get("messages") or [])[-1].get("content"),
                         "补充任务：沿同一会话继续")
        rows = [self.ctx.api.call("store.read", {"module": "agent/logs", "path": p}).get("value") or {}
                for p in self._glob("agent/logs", "sessions/*.yaml")]
        dev = [r for r in rows if r.get("ticket") == "T-IDLE" and r.get("role") == "developer"]
        self.assertEqual(len(dev), 1)
        self.ctx.api.call("store.remove", {"module": "agent/logs",
                                           "path": "sessions/%s.yaml" % sid1})

    def test_react_stash_tool_output_branches(self):
        """T1 大输出分级：阈值内全文；落盘成功回日志路径；apply 失败兜底全文回填。"""
        from ai_new.modules.agent_common import react as react_mod
        stash = react_mod._stash_tool_output
        session = {"id": "s1", "ticket": "T-1", "project": "p"}
        big = "x" * 1001
        orig_record = self.ctx.api.route("logs.record")["fn"]
        orig_apply = self.ctx.runtime.apply
        try:
            # 阈值内：不碰盘，全文回填
            short = stash(self.ctx, session, "c1", "短", 1000)
            self.assertFalse(short["stashed"])
            self.assertEqual(short["content"], "短")
            # 超限 + 落盘成功：回 ticket 层日志路径与读取提示
            self.ctx.api.substitute("logs.record",
                                    lambda ctx, p: {"entry": {}, "effects": []})
            self.ctx.runtime.apply = lambda req: {"applied": [{"ok": True}]}
            ok = stash(self.ctx, session, "c1", big, 1000)
            self.assertTrue(ok["stashed"])
            self.assertIn("projects/p/tickets/T-1/tool/c1.txt", ok["content"])
            # 超限 + 有回执但 apply 任一失败：回退全文并标 write_failed
            self.ctx.api.substitute("logs.record",
                                    lambda ctx, p: {"entry": {},
                                                     "effects": [{"kind": "write"}]})
            self.ctx.runtime.apply = lambda req: {"applied": [{"ok": False, "code": "apply_error"}]}
            failed = stash(self.ctx, session, "c1", big, 1000)
            self.assertFalse(failed["stashed"])
            self.assertEqual(failed["content"], big)
            self.assertEqual(failed.get("fallback"), "write_failed")
        finally:
            self.ctx.api.substitute("logs.record", orig_record)
            self.ctx.runtime.apply = orig_apply

    def test_react_checkpoint_writes_session_record(self):
        """轮内检查点：带 path 时收口步经 runtime.apply 把会话记录写回，崩溃后存档不丢本轮增量。"""
        import json as _json
        def stub_json(ctx, payload):
            return {"ok": True, "status": 200, "headers": {},
                    "items": [{"choices": [{"delta": {"content": _json.dumps(
                        {"reply": "（测试）完成", "summary": "摘要"},
                         ensure_ascii=False)}, "finish_reason": "stop"}]}]}
        self.ctx.api.substitute("net.request_stream", stub_json)
        captured = []
        orig_apply = self.ctx.runtime.apply
        def spy(req):
            eff = (req or {}).get("effect")
            if isinstance(eff, list):
                captured.extend(eff)
            elif eff:
                captured.append(eff)
            return orig_apply(req)
        self.ctx.runtime.apply = spy
        try:
            self._run("react-run", {
                "session": {"id": "cp-1", "summary": "旧摘要"},
                "messages": [{"role": "system", "content": "人设"},
                             {"role": "user", "content": "指令"}],
                "tools": [], "path": "sessions/cp-1.yaml",
                "cancel": {"id": "cp-1", "since": 0}})
            writes = [e for e in captured if e.get("kind") == "write"
                      and e.get("module") == "agent/logs"]
            self.assertTrue(writes, "收口步应落一条会话检查点")
            ck = writes[-1]["value"]
            self.assertEqual(ck["id"], "cp-1")
            self.assertTrue(any(m["role"] == "assistant" for m in ck["messages"]))
            self.assertEqual(ck["summary"], "摘要")
        finally:
            self.ctx.runtime.apply = orig_apply
            self.ctx.api.substitute("net.request_stream", self.fake_net)

    def test_react_tool_calls_run_concurrently(self):
        """同一轮多个 tool_call 并发提交工具池：总耗时≈max(单工具) 而非 sum；回填按原序。"""
        import threading as _threading
        import time as _time
        starts = []
        barrier = _threading.Barrier(2)

        def slow_tool(ctx, payload):
            starts.append(_time.perf_counter())
            # 真正的并发证明：两条工具必须同时进入，串行会让第一条 BrokenBarrier。
            barrier.wait(timeout=20.0)
            _time.sleep(0.05)
            return {"ok": True, "content": "done:" + str(payload.get("name"))}

        orig_execute = self.ctx.api._routes["tools.execute"]["fn"]
        self.ctx.api.substitute("tools.execute", slow_tool)
        state = {"n": 0}

        def stub_net(ctx, payload):
            state["n"] += 1
            if state["n"] == 1:
                return {"ok": True, "status": 200, "headers": {}, "items": [{
                    "choices": [{"delta": {"tool_calls": [
                        {"index": 0, "id": "c1", "function": {"name": "t1", "arguments": "{}"}},
                        {"index": 1, "id": "c2", "function": {"name": "t2", "arguments": "{}"}}]},
                        "finish_reason": "tool_calls"}]}]}
            return {"ok": True, "status": 200, "headers": {}, "items": [{
                "choices": [{"delta": {"content": '{"reply":"完成","summary":""}',
                                      "finish_reason": "stop"}}]}]}

        self.ctx.api.substitute("net.request_stream", stub_net)
        try:
            t0 = _time.perf_counter()
            res = self._run("react-run", {
                "session": {"id": "cc-1", "summary": ""},
                "messages": [{"role": "user", "content": "并行跑两个"}],
                "tools": [{"name": "t1"}, {"name": "t2"}],
                "path": "", "cancel": {"id": "cc-1", "since": 0}})
            elapsed = _time.perf_counter() - t0
            self.assertEqual(len(starts), 2, "两条工具都应被执行")
            msgs = res["result"]["messages"]
            tool_msgs = [m for m in msgs if m.get("role") == "tool"]
            self.assertEqual([m.get("tool_call_id") for m in tool_msgs],
                             ["c1", "c2"], "工具回填应保持模型给出的原顺序")
            # barrier 已证明两条工具同时进入；墙钟只做退化上限，不卡慢机。
            self.assertLess(starts[1] - starts[0], 1.0)
            self.assertLess(elapsed, 1.5, "总耗时不应退化成串行两倍以上")
        finally:
            self.ctx.api.substitute("tools.execute", orig_execute)
            self.ctx.api.substitute("net.request_stream", self.fake_net)

    def test_react_records_artifact_and_shell_evidence(self):
        """写盘/命令证据只从工具真实回执入账：空路径、空 argv 不能伪造证据。"""
        import json as _json
        calls = []

        def stub_tool(ctx, payload):
            name = payload.get("name")
            calls.append(name)
            if name == "artifact_write":
                args = payload.get("args") or {}
                if isinstance(args, str):
                    args = _json.loads(args or "{}")
                return {"ok": True, "path": args.get("path") or "", "size": 120}
            return {"ok": True, "code": 0}

        def stub_net(ctx, payload):
            if len(calls) < 4:
                tool_calls = [
                    {"index": 0, "id": "a1", "function": {
                        "name": "artifact_write", "arguments": _json.dumps({"path": "out.md"})}},
                    {"index": 1, "id": "a2", "function": {
                        "name": "artifact_write", "arguments": "{}"}},
                    {"index": 2, "id": "s1", "function": {
                        "name": "shell", "arguments": _json.dumps({"argv": ["git", "status"]})}},
                    {"index": 3, "id": "s2", "function": {
                        "name": "shell", "arguments": "{}"}}]
                return {"ok": True, "status": 200, "headers": {}, "items": [{
                    "choices": [{"delta": {"tool_calls": tool_calls},
                                "finish_reason": "tool_calls"}]}]}
            return {"ok": True, "status": 200, "headers": {}, "items": [{
                "choices": [{"delta": {"content": '{"reply":"完成","summary":""}',
                                      "finish_reason": "stop"}}]}]}

        orig_execute = self.ctx.api._routes["tools.execute"]["fn"]
        self.ctx.api.substitute("tools.execute", stub_tool)
        self.ctx.api.substitute("net.request_stream", stub_net)
        try:
            res = self._run("react-run", {
                "session": {"id": "ev-1", "summary": "", "meta": {"stage": "s"}},
                "messages": [{"role": "user", "content": "写交付件"}],
                "tools": [{"name": "artifact_write"}, {"name": "shell"}],
                "path": "", "cancel": {"id": "ev-1", "since": 0}})
            result = res["result"]
            self.assertEqual([a["path"] for a in result["stage_artifacts"]], ["out.md"])
            self.assertEqual([c["argv"] for c in result["stage_commands"]],
                             [["git", "status"]])
            self.assertIn("artifact_write", result["stage_actions"])
            self.assertIn("shell", result["stage_actions"])
        finally:
            self.ctx.api.substitute("tools.execute", orig_execute)
            self.ctx.api.substitute("net.request_stream", self.fake_net)

    def test_react_run_passes_usage_into_result(self):
        """usage 账必须随 react 结果透传到需求结果：react-run 重组结果时漏传 usage，
        会话 meta 与工单账本就永远是空账（线上 token 计量归零的根因回归）。

        账目只认上游真实回的 usage，SSE 流尾事件带账（DeepSeek 末块）就该被拾取。
        """
        def stub_net(ctx, payload):
            return {"ok": True, "status": 200, "headers": {}, "items": [
                {"choices": [{"delta": {"content": '{"reply":"完成","summary":""}'},
                              "finish_reason": "stop"}],
                 "usage": {"prompt_tokens": 11, "completion_tokens": 5,
                           "total_tokens": 16, "prompt_cache_hit_tokens": 2,
                           "prompt_cache_miss_tokens": 9}}]}

        self.ctx.api.substitute("net.request_stream", stub_net)
        try:
            res = self._run("react-run", {
                "session": {"id": "usg-1", "summary": ""},
                "messages": [{"role": "user", "content": "回一句"}],
                "tools": [], "path": "", "cancel": {"id": "usg-1", "since": 0}})
            usage = res["result"]["usage"]
            self.assertEqual(usage["prompt_tokens"], 11)
            self.assertEqual(usage["completion_tokens"], 5)
            self.assertEqual(usage["total_tokens"], 16)
            self.assertEqual(usage["cache_hit_tokens"], 2)
            self.assertEqual(usage["cache_miss_tokens"], 9)
            self.assertEqual(usage["calls"], 1)
        finally:
            self.ctx.api.substitute("net.request_stream", self.fake_net)

    def test_session_resume_demand_forms_effects(self):
        """启动续跑需求：读配置/文案 → 能力分类残留 running → 成形 write+dispatch 效果清单。

        中断文案来自 sessions/messages.yaml 模板，纯函数只做分类与字段定型。
        """
        for sid in ("rs-1", "rs-2"):
            self.ctx.api.call("store.write", {"module": "agent/logs",
                "path": "sessions/%s.yaml" % sid,
                "value": {"id": sid, "kind": "role", "role": "developer",
                          "ticket": "T-1", "status": "running", "messages": [],
                          "meta": {}, "updated": 0}})
        r = self._run("session-resume", {})
        self.assertTrue(r["ok"])
        effects = r["result"]["effects"]
        writes = [e for e in effects if e.get("kind") == "write"]
        dispatches = [e for e in effects if e.get("kind") == "dispatch"]
        self.assertEqual(len(writes), 2)
        self.assertEqual(len(dispatches), 2)
        for w in writes:
            self.assertEqual(w["value"]["status"], "idle")
            self.assertEqual(w["value"]["meta"]["last_error"]["code"],
                             "interrupted_on_boot")
        self.assertEqual(writes[0]["value"]["meta"]["last_error"]["error"],
                         "进程重启前卡在运行中，已自动重新驱动")
        self.assertEqual({d["input"]["id"] for d in dispatches}, {"rs-1", "rs-2"})
        # 清理本用例写入的残留会话，避免盘上 running 状态污染后续 spawn 查重
        for sid in ("rs-1", "rs-2"):
            self.ctx.api.call("store.remove", {"module": "agent/logs",
                                               "path": "sessions/%s.yaml" % sid})

    def test_runtime_call_nested_demand_skips_loop_bridge(self):
        """能力内同步壳嵌套需求直接走同步引擎，不经 demand_engine.run async 路由回投 loop。

        经 async 路由会在执行器线程占线等嵌套协程收口，并发占满池后循环等待；
        同步轨递归在当前线程跑完即返回，断掉池线程 ↔ loop 等待环。
        """
        routed = []
        orig_call = self.ctx.api.call

        def spy(name, payload=None, caller=None):
            if name == "demand_engine.run":
                routed.append(name)
            return orig_call(name, payload, caller=caller)

        self.ctx.api.call = spy
        try:
            res = self.ctx.runtime.call("session-resume", {})
        finally:
            self.ctx.api.call = orig_call
        self.assertEqual(routed, [], "同步壳嵌套需求不应回投 loop 跑 async 需求")
        self.assertIsInstance(res, dict)

    def test_session_stuck_scan_demand_forms_effects(self):
        """自愈扫描需求：无在途任务的 running 会话被复位 idle，成形 write 效果交 apply。"""
        self.ctx.api.call("store.write", {"module": "agent/logs",
            "path": "sessions/ss-1.yaml",
            "value": {"id": "ss-1", "kind": "role", "role": "developer",
                      "ticket": "T-1", "status": "running", "messages": [],
                      "meta": {}, "updated": 0}})
        r = self._run("session-stuck-scan", {})
        self.assertTrue(r["ok"])
        writes = [e for e in r["result"]["effects"] if e.get("kind") == "write"]
        self.assertEqual(len(writes), 1)
        self.assertEqual(writes[0]["value"]["status"], "idle")
        self.assertEqual(writes[0]["value"]["meta"]["last_error"]["code"],
                         "stuck_missing_task")
        self.assertEqual(writes[0]["value"]["meta"]["last_error"]["error"],
                         "运行期扫描发现会话卡死或停滞超时，已复位等待重新驱动")
        self.ctx.api.call("store.remove", {"module": "agent/logs",
                                           "path": "sessions/ss-1.yaml"})

    def test_react_non_structured_keeps_old_summary(self):
        """T2 非结构化收口不清空滚动摘要；旧摘要跨轮保留。"""
        import json as _json
        sp = self._run("session-spawn", {"kind": "role", "role": "developer",
                                        "name": "dev2", "ticket": "T-1"})
        sid = sp["result"]["id"]
        try:
            self._run("session-send", {"id": sid, "text": "开始"})

            def stub_json(ctx, payload):
                return {"ok": True, "status": 200, "headers": {},
                        "items": [{"choices": [{"delta": {"content": _json.dumps(
                            {"reply": "第一轮", "summary": "旧摘要"},
                             ensure_ascii=False)}, "finish_reason": "stop"}]}]}

            self.ctx.api.substitute("net.request_stream", stub_json)
            self._run("session-run", {"id": sid})
            self._run("session-wait", {"id": sid})

            def stub_plain(ctx, payload):
                return {"ok": True, "status": 200, "headers": {},
                        "items": [{"choices": [{"delta": {"content": "一段普通答复，没有 JSON 壳"},
                                              "finish_reason": "stop"}]}]}

            self.ctx.api.substitute("net.request_stream", stub_plain)
            self._run("session-send", {"id": sid, "text": "再来"})
            self._run("session-run", {"id": sid})
            self._run("session-wait", {"id": sid})
            rec = self.ctx.api.call("store.read", {"module": "agent/logs",
                                    "path": "sessions/%s.yaml" % sid}).get("value") or {}
            self.assertEqual(rec.get("summary"), "旧摘要\n一段普通答复，没有 JSON 壳")
        finally:
            self.ctx.api.substitute("net.request_stream", self.fake_net)
            self._remove_session(sid)

    def test_ops_overview_logs_and_library(self):
        o = self._run("ops-overview")["result"]
        self.assertIn("sessions", o)
        logs = self._run("ops-logs")["result"]
        self.assertIn("events", logs)
        lib = self._run("library-summary")["result"]
        self.assertGreaterEqual(lib["counts"]["roles"], 8)

    # ---- 内置工具 / 外部工具边界与依赖就绪 ----

    def test_tool_library_splits_builtin_and_external(self):
        """内置清单只列代码内置；内置行字段齐全、来源标记正确。外部边界由注册表占位用例覆盖。"""
        builtin_list = self._run("tools-list")["result"]
        for row in builtin_list["items"]:
            self.assertTrue(row["builtin"], "工具库混入外部能力: %s" % row["name"])
            self.assertEqual(row["source"], "内置")
        required = {"name", "desc", "module", "params", "kinds", "deps",
                    "status", "status_text", "missing", "builtin", "source"}
        for row in builtin_list["items"]:
            self.assertTrue(required <= set(row), "工具行缺字段: %s" % (required - set(row)))
        self.assertGreaterEqual(len(builtin_list["items"]), 1)

    def test_external_tool_registers_and_runs_pending(self):
        """外部登记工具装配进注册表但不进内置清单；占位执行回 external_pending，业务参数透传、tool 键剥离。"""
        reg = self.ctx.tools
        reg.register_demand("probe_ext_img", "探测用外部生图",
                            [{"name": "prompt", "type": "string", "required": True}],
                            demand="tool-external-run", module="external", builtin=False)
        self.assertTrue(reg.has("probe_ext_img"))
        self.assertNotIn("probe_ext_img", {t["name"] for t in reg.list_tools()})
        out = self.ctx.api.call("tools.execute",
                                {"name": "probe_ext_img", "args": {"prompt": "一只猫"}})
        self.assertFalse(out.get("ok", True))
        self.assertEqual(out.get("code"), "external_pending")
        self.assertEqual(out.get("tool"), "probe_ext_img")
        self.assertEqual(out.get("args"), {"prompt": "一只猫"})

    def test_project_tool_override_toggle_pick_and_execute(self):
        """项目覆盖层禁用工具：pick 名单剔除、execute 拦截；启用后恢复占位执行。公共库定义不被改写。"""
        created = self._run("projects-create", {"name": "工具覆盖项目"})["result"]
        pid = created["id"]
        row = self.ctx.api.call("store.read", {"module": "agent_common/tools",
                                              "path": "tools.yaml"})
        tools = dict(row.get("value") or {})
        tools["ext_demo_tool"] = {"desc": "公共登记探测工具",
                                  "params": [{"name": "prompt", "type": "string"}],
                                  "module": "external", "kinds": ["role"], "deps": {}}
        self.ctx.api.call("store.write", {"module": "agent_common/tools",
                                          "path": "tools.yaml", "value": tools})

        picked = self.ctx.api.call("tools.pick", {"project": pid, "tools": [], "kind": "role"})
        self.assertIn("ext_demo_tool", {t["name"] for t in picked["items"]})

        self._run("project-override-toggle", {"project": pid, "kind": "tools",
                                              "id": "ext_demo_tool", "enabled": False})
        picked = self.ctx.api.call("tools.pick", {"project": pid, "tools": [], "kind": "role"})
        self.assertNotIn("ext_demo_tool", {t["name"] for t in picked["items"]})

        with self.assertRaises(Exception) as cm:
            self.ctx.api.call("tools.execute", {"name": "ext_demo_tool",
                                                "args": {"prompt": "x"},
                                                "session": {"project": pid}})
        self.assertEqual(cm.exception.code, "no_tool")

        self._run("project-override-toggle", {"project": pid, "kind": "tools",
                                              "id": "ext_demo_tool", "enabled": True})
        out = self.ctx.api.call("tools.execute", {"name": "ext_demo_tool",
                                                  "args": {"prompt": "x"},
                                                  "session": {"project": pid}})
        self.assertEqual(out.get("code"), "external_pending")
        self.assertEqual(out.get("tool"), "ext_demo_tool")

    def test_project_role_override_rejects_unknown_role(self):
        """未知岗位 id 不得写进项目覆盖层：入口层校验公共库 + 用户层岗位集合，显式 404。"""
        created = self._run("projects-create", {"name": "未知岗位项目"})["result"]
        pid = created["id"]
        out = self._run("project-override-toggle", {"project": pid, "kind": "roles",
                                                    "id": "no-such-role", "enabled": False})
        self.assertFalse(out.get("ok"))
        self.assertEqual(out.get("result", {}).get("code"), "role_not_found")
        self.assertEqual(out.get("result", {}).get("status"), 404)
        row = self.ctx.api.call("store.read", {"module": "agent/projects",
                                               "path": "%s.yaml" % pid})
        self.assertEqual((row.get("value") or {}).get("overrides", {}).get("roles"), [])

    def test_tools_open_to_all_roles(self):
        """工具全量放行：岗位名单不再裁剪，任何岗位都取得到 shell/repo_read。

        权限收口只留项目显式禁用——岗位名单裁剪就是“活干不动”的根源
        （PM 的 repo_read tool_forbidden、只读岗取不到 shell 空转的根因回归）。
        """
        row = self.ctx.api.call("store.read", {"module": "agent/library",
                                               "path": "roles.yaml"})
        roles = row.get("value") or {}

        def picked(role):
            rec = roles.get(role) or {}
            res = self.ctx.api.call("tools.pick",
                                    {"tools": rec.get("tools") or [], "kind": "role"})
            return {t["name"] for t in res["items"]}

        for role in ("developer", "tester", "reviewer", "researcher", "pm"):
            names = picked(role)
            self.assertIn("shell", names, role)
            self.assertIn("repo_read", names, role)

    def test_exec_creates_ticket_workspace(self):
        """项目配了根路径：工单目录不存在时，执行层按工作区路径创建并以它为 cwd。"""
        root = Path(tempfile.mkdtemp(dir=self.tmp.name)) / "shell-ws"
        created = self._run("projects-create", {
            "name": "shell-workspace", "root": str(root)})["result"]
        ws = self._run("project-workspace", {"project": created["id"]})["result"]
        ticket_dir = Path(ws["dirs"]["tickets"]) / "T-WS-1"
        out = self.ctx.api.call("exec.run", {
            "argv": [sys.executable, "-c", "import os; print(os.getcwd())"],
            "cwd": str(ticket_dir), "ensure_cwd": True})
        self.assertTrue(out.get("ok"), out)
        self.assertEqual(Path(out["out"].strip()).resolve(), ticket_dir.resolve())
        self.assertTrue(ticket_dir.is_dir())

    def test_exec_runs_real_subprocess_and_captures_output(self):
        """异步子进程核心：起真实解释器，收 stdout/stderr 与退出码。"""
        code = "import sys; sys.stdout.write('out-ok'); sys.stderr.write('err-ok')"
        res = self.ctx.api.call("exec.run", {"argv": [sys.executable, "-c", code]})
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["code"], 0)
        self.assertIn("out-ok", res["out"])
        self.assertIn("err-ok", res["err"])

    def test_exec_kills_on_timeout(self):
        """超时打断：长睡眠进程被 kill，killed=timeout。"""
        res = self.ctx.api.call(
            "exec.run",
            {"argv": [sys.executable, "-c", "import time; time.sleep(5)"], "timeout": 0.3})
        self.assertFalse(res["ok"])
        self.assertEqual(res["killed"], "timeout")
        self.assertNotEqual(res["code"], 0)

    def test_project_skills_and_tools_list(self):
        """项目技能/工具清单取数：直读公共库并按覆盖层打标记，成行字段齐全。"""
        created = self._run("projects-create", {"name": "清单项目"})["result"]
        pid = created["id"]
        skills = self._run("project-skills", {"id": pid})["result"]
        self.assertIsInstance(skills["items"], list)
        tools = self._run("project-tools", {"id": pid})["result"]
        self.assertIsInstance(tools["items"], list)
        required = {"name", "desc", "module", "params", "kinds", "deps",
                    "status", "status_text", "missing", "builtin", "source"}
        for row in tools["items"]:
            self.assertTrue(required <= set(row), "项目工具行缺字段: %s" % (required - set(row)))

    def test_install_plan_empty_deps_is_ready(self):
        """空依赖清单的安装计划直接就绪；有未在位 pip 包才进待装清单。"""
        plan = tools_pure.install_plan({"tools": [], "snapshot": {}})
        self.assertTrue(plan["ready"])
        self.assertEqual(plan["pip"], [])
        tool = {"name": "x", "deps": {"pip": ["numpy"]}}
        plan2 = tools_pure.install_plan({"tools": [tool], "snapshot": {"pip": {}}})
        self.assertFalse(plan2["ready"])
        self.assertIn("numpy", plan2["pip"])

    def test_deps_report_groups_present_and_missing(self):
        """盘点按类别聚合在位/缺失：在位项进 present，缺失项带归属工具；统计与可装标志成形。"""
        tools = [
            {"name": "a", "deps": {"pip": ["numpy"], "cli": ["ffmpeg"], "env": ["HOME"]}},
            {"name": "b", "deps": {"pip": ["nonexistent_pkg_zzz"], "config": ["db.url"]}},
        ]
        snapshot = {"pip": {"numpy": True}, "cli": {"ffmpeg": True},
                    "env": {"HOME": "/home"}, "config": {"db.url": ""}}
        rep = tools_pure.deps_report({"tools": tools, "snapshot": snapshot})
        self.assertEqual(rep["total"], 2)
        self.assertEqual(rep["ready"], 1)
        self.assertEqual(rep["missing_tools"], 1)
        self.assertIn("numpy", rep["groups"]["pip"]["present"])
        self.assertIn("ffmpeg", rep["groups"]["cli"]["present"])
        self.assertIn("HOME", rep["groups"]["env"]["present"])
        pip_missing = [m["name"] for m in rep["groups"]["pip"]["missing"]]
        cfg_missing = [m["name"] for m in rep["groups"]["config"]["missing"]]
        self.assertIn("nonexistent_pkg_zzz", pip_missing)
        self.assertIn("db.url", cfg_missing)
        self.assertTrue(rep["can_install"])
        self.assertFalse(rep["install_blocked"])
        self.assertIn("nonexistent_pkg_zzz", rep["plan"]["pip"])
        self.assertEqual(rep["pip_missing"], 1)
        self.assertEqual(rep["manual_missing"], 1)

    def test_deps_report_all_ready_blocks_install(self):
        """全部在位时盘点就绪、无可自动装项，安装按钮应被禁用。"""
        tools = [{"name": "a", "deps": {"pip": ["numpy"]}}]
        rep = tools_pure.deps_report({"tools": tools,
                                      "snapshot": {"pip": {"numpy": True}}})
        self.assertEqual(rep["total"], 1)
        self.assertEqual(rep["ready"], 1)
        self.assertEqual(rep["missing_tools"], 0)
        self.assertTrue(rep["plan"]["ready"])
        self.assertFalse(rep["can_install"])
        self.assertTrue(rep["install_blocked"])
        self.assertEqual(rep["pip_missing"], 0)
        self.assertEqual(rep["manual_missing"], 0)

    def test_tools_deps_demand_runs_report(self):
        """盘点需求闭环：取外部登记与禁用过滤 → tools.deps 成形分类盘点，只读不装包。"""
        rep = self._run("tools-deps")["result"]
        for key in ("total", "ready", "missing_tools", "can_install",
                    "install_blocked", "pip_missing", "manual_missing",
                    "plan", "groups"):
            self.assertIn(key, rep, "盘点结果缺字段: %s" % key)
        self.assertGreaterEqual(rep["total"], 1)
        for kind in ("pip", "cli", "env", "config", "resources"):
            self.assertIn(kind, rep["groups"])

    def test_pip_name_maps_to_import_name(self):
        """pip 规范名与导入名不一致时，探测按映射后的导入名走；未收录的兜底连字符转下划线。"""
        self.assertEqual(host_probe._import_name("PyMuPDF"), "fitz")
        self.assertEqual(host_probe._import_name("python-docx"), "docx")
        self.assertEqual(host_probe._import_name("beautifulsoup4"), "bs4")
        self.assertEqual(host_probe._import_name("opencv-python"), "cv2")
        self.assertEqual(host_probe._import_name("numpy"), "numpy")

    def test_assembled_demands_include_new_entries(self):
        """装配后需求清单含本轮入口（冒烟断言固化进门禁，避免下线后静默丢失）。"""
        listed = self.ctx.api.call("demand_engine.list", {})
        ids = {d.get("id") for d in listed}
        for need in ("tools-list", "tools-deps", "tools-install", "decompose-install",
                     "skills-list", "skill-disable", "skill-enable", "skill-uninstall",
                     "view-tools", "view-skills"):
            self.assertIn(need, ids, "装配后需求清单缺少: %s" % need)

    # ---- 调用面与 HTTP 通道 ----

    def test_module_caller_is_forbidden(self):
        """能力只对需求开放：模块自己伸手会被注册表拦（旧跨模块矩阵已收敛成这道闸）。"""
        with self.assertRaises(Exception) as cm:
            self.ctx.api.call("tickets.view", {"rec": {}}, caller="sessions")
        self.assertIn("能力只能由需求调用", str(cm.exception))

    def test_demand_caller_allowed(self):
        r = self.ctx.api.call("tickets.view", {"rec": {}}, caller="demand_engine")
        self.assertIsInstance(r, dict)

    def test_sse_gate_rejects_non_stream_and_unknown(self):
        """SSE 入口：未知路由 404；已注册但非流式 400。流式路由仅 channel.watch。"""
        def _open(path):
            req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path),
                                         headers={"X-Auth-Token": "t"})
            return urllib.request.urlopen(req, timeout=5)

        with self.assertRaises(urllib.error.HTTPError) as cm:
            _open("/api/sse/nope/route").read()
        self.assertEqual(cm.exception.code, 404)

        with self.assertRaises(urllib.error.HTTPError) as cm:
            _open("/api/sse/clock/now").read()
        self.assertEqual(cm.exception.code, 400, "非流式路由必须被 SSE 入口拒绝")

    def test_health_and_http(self):
        h = self._run("health-self")["result"]
        self.assertTrue(h["ok"])
        self.assertGreaterEqual(len(h["modules"]), 19)
        # library 快照是 demand_engine.run 包裹层，计数在内层 result.counts
        lib_counts = h["library"]["counts"]
        self.assertIsNotNone(lib_counts)
        self.assertIn("roles", lib_counts)
        self.assertIn("flows", lib_counts)
        req = urllib.request.Request(
            "http://127.0.0.1:%d/api/rpc/demand_engine/run" % self.port,
            data=yaml.safe_dump({"id": "health-self"}, allow_unicode=True, sort_keys=False, default_flow_style=True).strip().encode("utf-8"), method="POST",
            headers={"X-Auth-Token": "t", "Content-Type": "application/yaml"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = yaml.safe_load(resp.read().decode("utf-8"))
        self.assertTrue(body["ok"])
        self.assertGreaterEqual(len(body["result"]["result"]["modules"]), 19)
        # 无 token 必须 401
        bad = urllib.request.Request("http://127.0.0.1:%d/api/rpc/clock/now" % self.port)
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(bad, timeout=5)

    def test_health_live_public_and_assemble_gated(self):
        """存活探头免鉴权且 uptime 非负；业务概览自检无令牌必须 401。"""
        live = urllib.request.Request(
            "http://127.0.0.1:%d/api/health/live" % self.port)
        with urllib.request.urlopen(live, timeout=5) as resp:
            body = yaml.safe_load(resp.read().decode("utf-8"))
        self.assertTrue(body["ok"])
        self.assertGreaterEqual(body["uptime"], 0)

        assemble = urllib.request.Request(
            "http://127.0.0.1:%d/api/health/assemble" % self.port)
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(assemble, timeout=5)
        self.assertEqual(cm.exception.code, 401)

    def _raw_http(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        hdr = {"X-Auth-Token": "t"}
        hdr.update(headers or {})
        conn.request(method, path, body=body, headers=hdr)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, dict(resp.getheaders()), data

    def test_http_method_and_path_edges(self):
        """GET 写路由 405；拼错的 API 404；RPC 少一段 400；模块清单可读。"""
        status, _h, _b = self._raw_http("GET", "/api/rpc/clock/now")
        self.assertEqual(status, 405, _b[:200])
        status, _h, _b = self._raw_http("GET", "/api/no_such_route")
        self.assertEqual(status, 404)
        status, _h, body = self._raw_http("POST", "/api/rpc/clock",
                                      b"{}", {"Content-Type": "application/yaml"})
        self.assertIn(status, (400, 404))
        self.assertIn(b"bad_path", body)
        status, _h, body = self._raw_http("GET", "/api/modules")
        self.assertEqual(status, 200)
        self.assertIn(b"modules", body)

    def test_http_body_framing_edges(self):
        """chunked / 非法长度 / 超限 / 非 YAML 都必须结构化拒绝，不读脏字节。"""
        # chunked：直接走 socket，http.client 不接受手工 Transfer-Encoding。
        raw = (b"POST /api/rpc/clock/now HTTP/1.1\r\nHost: 127.0.0.1\r\n"
               b"X-Auth-Token: t\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\n")
        sock = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        sock.sendall(raw)
        reply = b""
        while b"\r\n\r\n" not in reply:
            chunk = sock.recv(4096)
            if not chunk:
                break
            reply += chunk
        head, _, body = reply.partition(b"\r\n\r\n")
        length = 0
        for line in head.split(b"\r\n"):
            if line.lower().startswith(b"content-length:"):
                length = int(line.split(b":", 1)[1].strip())
        while len(body) < length:
            chunk = sock.recv(4096)
            if not chunk:
                break
            body += chunk
        reply = head + b"\r\n\r\n" + body
        sock.close()
        self.assertIn(b"400", reply.split(b"\r\n", 1)[0])
        self.assertIn(b"bad_framing", reply)

        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.putrequest("POST", "/api/rpc/clock/now")
        conn.putheader("X-Auth-Token", "t")
        conn.putheader("Content-Length", "99999999")
        conn.endheaders()
        resp = conn.getresponse()
        self.assertEqual(resp.status, 413)
        resp.read()
        conn.close()

        status, _h, body = self._raw_http("POST", "/api/rpc/clock/now",
                                      b"{{{not-yaml",
                                      {"Content-Type": "application/yaml"})
        self.assertEqual(status, 400)
        self.assertIn(b"bad_json", body)

    def test_http_static_etag_gzip(self):
        status, headers, _body = self._raw_http("GET", "/manage.html")
        self.assertEqual(status, 200)
        self.assertTrue(headers.get("ETag"))
        status, _h, body = self._raw_http("GET", "/manage.html",
                                      headers={"If-None-Match": headers["ETag"]})
        self.assertEqual(status, 304)
        status, headers, body = self._raw_http("GET", "/manage.html",
                                           headers={"Accept-Encoding": "gzip"})
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Encoding"), "gzip")
        self.assertGreater(len(body), 0)

    def test_sse_stream_and_client_disconnect(self):
        """SSE 真开流；客户端读一帧后断开，服务端只关连接不抛 500。"""
        sock = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        sock.sendall(b"GET /api/sse/channel/watch?token=t HTTP/1.1\r\n"
                     b"Host: 127.0.0.1\r\nAccept: text/event-stream\r\n\r\n")
        first = sock.recv(4096)
        self.assertIn(b"200", first.split(b"\r\n", 1)[0])
        sock.close()
        # 再开一条短连接，验证服务仍能正常响应，没有被断连打崩。
        status, _h, _b = self._raw_http("GET", "/api/health/live")
        self.assertEqual(status, 200)

    def test_rpc_endpoint_returns_raw_result(self):
        """网络通道的服务端：/api/rpc/ 返回未包装的原始结果，供另一个进程直接消费。"""
        req = urllib.request.Request(
            "http://127.0.0.1:%d/api/rpc/clock/now" % self.port, method="POST",
            headers={"X-Auth-Token": "t", "Content-Type": "application/yaml"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            rec = yaml.safe_load(resp.read().decode("utf-8"))
        self.assertTrue(rec["ok"])
        self.assertIn("ts", rec["result"])

    # ---- 鉴权（登录 / 会话 / 旧令牌兼容） ----

    def test_auth_pure_functions(self):
        self.assertTrue(auth_pure.credentials_ok(
            {"username": "admin", "expect_username": "admin",
             "digest": "h", "expect_hash": "h"})["ok"])
        self.assertFalse(auth_pure.credentials_ok(
            {"username": "admin", "expect_username": "root",
             "digest": "h", "expect_hash": "h"})["ok"])
        self.assertFalse(auth_pure.credentials_ok(
            {"username": "admin", "expect_username": "admin",
             "digest": "x", "expect_hash": "h"})["ok"])
        rec = auth_pure.build_session({"token": "tok", "username": "admin",
                                       "issued": 1000.0, "ttl": 60})
        self.assertEqual(rec["expires"], 1060.0)
        self.assertTrue(auth_pure.session_valid({"record": rec, "now": 1030.0})["valid"])
        expired = auth_pure.session_valid({"record": rec, "now": 2000.0})
        self.assertFalse(expired["valid"])
        self.assertTrue(expired["expired"])
        self.assertEqual(auth_pure.session_view({"record": rec}),
                         {"token": "tok", "username": "admin", "expires": 1060.0})

    def test_position_pure_functions(self):
        # 评审三态：无缺口达标；有缺口未超限回催并计数；到上限不再催
        self.assertEqual(lib_pure.reviewp({"missing": [], "retries": 0, "max_retries": 2})["verdict"], "pass")
        gap = [{"path": "docs/a.md"}]
        rep = lib_pure.reviewp({"missing": gap, "retries": 0, "max_retries": 2})
        self.assertEqual(rep["verdict"], "repush")
        self.assertEqual(rep["retries"], 1)
        self.assertIn("docs/a.md", rep["missing_text"])
        exh = lib_pure.reviewp({"missing": gap, "retries": 2, "max_retries": 2})
        self.assertEqual(exh["verdict"], "exhausted")
        self.assertEqual(exh["retries"], 2)
        # 提示词拼装：正文 + 必做 + 红线分段；段标题来自 messages.yaml
        lib_tpl = self.ctx.api.call("store.read", {
            "module": "agent/library", "path": "messages.yaml"}, caller=None).get("value") or {}
        block = lib_pure.prompt_blocks({"text": "正文", "must_dos": ["做 A"],
                                         "forbidden": ["禁 B"], "tpl": lib_tpl})
        self.assertIn("正文", block["system"])
        self.assertIn("必须做到", block["system"])
        self.assertIn("做 A", block["system"])
        self.assertIn("禁止事项", block["system"])
        self.assertIn("禁 B", block["system"])
        self.assertIn("任务清单纪律", block["system"])
        self.assertIn("`todo`", block["system"])
        # 阶段段刷新：替换旧阶段段，人设正文与 user 消息保留
        seed_msgs = [{"role": "system",
                      "content": "## 通用规则\n规则\n\n## 流程阶段\n当前阶段：理解（understand）"},
                     {"role": "user", "content": "x"}]
        ref = sess_pure.refresh_stage_message(
            {"messages": seed_msgs, "stage": "## 流程阶段\n当前阶段：实现（implement）"})
        ref_sys = ref["messages"][0]["content"]
        self.assertIn("规则", ref_sys)
        self.assertIn("implement", ref_sys)
        self.assertNotIn("understand", ref_sys)
        self.assertEqual(ref["messages"][1]["content"], "x")
        # 已派角色注入：清单并入 system，重复角色去重；空清单原样返回
        inj = sess_pure.inject_assigned_message(
            {"messages": seed_msgs, "roles": [{"role": "developer"}, {"role": "developer"}],
             "heading": "## 已分派角色"})
        inj_sys = inj["messages"][0]["content"]
        self.assertIn("developer", inj_sys)
        self.assertEqual(inj_sys.count("developer"), 1)
        inj_empty = sess_pure.inject_assigned_message(
            {"messages": seed_msgs, "roles": [], "heading": "## 已分派角色"})
        self.assertEqual(inj_empty["messages"][0]["content"], seed_msgs[0]["content"])
        # 交付件条目 → 路径清单
        self.assertEqual(ticket_pure.paths(
            {"items": [{"path": "x/a.py"}, {"nopath": 1}]})["paths"], ["x/a.py"])
        # 工单 touch：只刷新最后活动时间，不动状态与历史
        touched = ticket_pure.touch({"rec": {"id": "T-1", "status": "queued",
                                             "history": [{"at": 1, "event": "note"}]}, "now": 999})
        self.assertEqual(touched["updated"], 999)
        self.assertEqual(touched["status"], "queued")
        self.assertEqual(len(touched["history"]), 1)
        # 闭环注入消息：role 仍为 user（喂模型），打 note 标记供前端归系统条
        note_rec = sess_run.appendmsg({"rec": {"id": "s-1", "messages": [], "status": "idle"},
                                       "text": "回催", "kind": "note", "now": 5})
        note_msg = note_rec["messages"][0]
        self.assertEqual(note_msg["role"], "user")
        self.assertEqual(note_msg["kind"], "note")
        # 结单留档：system 人设不进 transcript，往来对话按会话固化
        arch = ticket_pure.archive_transcript({
            "rec": {"id": "T-1"},
            "pm": {"session": "pm-1", "messages": [
                {"role": "system", "content": "人设大段"},
                {"role": "user", "content": "开工"},
                {"role": "assistant", "content": "计划已出"}]},
            "roles": [{"session": "role-1", "role": "developer",
                       "messages": [{"role": "system", "content": "角色人设"},
                                    {"role": "assistant", "content": "交付完成"}]}]})
        pm_msgs = arch["transcript"]["pm"]["messages"]
        self.assertFalse(any(m["role"] == "system" for m in pm_msgs))
        self.assertEqual([m["content"] for m in pm_msgs], ["开工", "计划已出"])
        role_msgs = arch["transcript"]["roles"][0]["messages"]
        self.assertEqual([m["content"] for m in role_msgs], ["交付完成"])

    def test_bindrole_same_session_keeps_one_line(self):
        """同一会话返工只更新任务书，不再 append 第二条同岗线；不同会话同岗仍并行保留。"""
        rec = ticket_pure.build({"id": "T-1", "title": "建单", "now": 1})
        rec = ticket_pure.bindrole({"rec": rec, "session": "role-1", "role": "developer",
                                    "display": "开发A", "task": "第一版", "now": 2})
        rec = ticket_pure.bindrole({"rec": rec, "session": "role-1", "role": "developer",
                                    "display": "开发A2", "task": "返工", "now": 3})
        self.assertEqual(len(rec["roles"]), 1)
        self.assertEqual(rec["roles"][0]["display"], "开发A2")
        self.assertEqual(rec["roles"][0]["task"], "返工")
        rec = ticket_pure.bindrole({"rec": rec, "session": "role-2", "role": "developer",
                                    "display": "开发B", "task": "并行", "now": 4})
        self.assertEqual([r["session"] for r in rec["roles"]], ["role-1", "role-2"])

    def test_history_event_carries_recipient(self):
        """历程事件带接收人 to/to_kind：建单→本单，PM 开工→PM，派角色→岗位，拆子单→子工单，评审/回催→本单。"""
        rec = ticket_pure.build({"id": "T-1", "title": "建单", "now": 1})
        created = rec["history"][0]
        self.assertEqual((created["to"], created["to_kind"]), ("T-1", "ticket"))

        rec = ticket_pure.bindpm({"rec": rec, "session": "pm-1", "pm_text": "PM 开工", "now": 2})
        self.assertEqual(rec["status"], "running", "PM 开工后必须离开排队态")
        # 已在跑的单再次绑 PM 不改状态；终态更不许被回退成进行中
        for state in ("running", "closed"):
            again = ticket_pure.bindpm({"rec": {"id": "T-%s" % state, "status": state,
                                                "pm": "pm-0"}, "session": "pm-9",
                                        "pm_text": "重挂", "now": 3})
            self.assertEqual(again["status"], state)
        pm = rec["history"][-1]
        self.assertEqual((pm["to"], pm["to_kind"]), ("pm-1", "pm"))

        rec = ticket_pure.bindrole({"rec": rec, "session": "role-1", "role": "developer",
                                    "display": "开发", "task": "交付", "now": 3})
        role = rec["history"][-1]
        self.assertEqual((role["to"], role["to_kind"]), ("开发", "role"))

        rec = ticket_pure.bindchild({"rec": rec, "child": "T-2",
                                     "tpl": "拆出子单 {child}", "now": 4})
        child = rec["history"][-1]
        self.assertEqual((child["to"], child["to_kind"]), ("T-2", "ticket"))

        for verdict, event in (("repush", "repush"), ("pass", "review_pass"),
                               ("exhausted", "exhausted")):
            out = ticket_pure.review_mark({"rec": rec, "verdict": verdict, "now": 5,
                                           "repush_text": "补缺口", "pass_text": "达标",
                                           "exhausted_text": "卡点"})
            ev = out["history"][-1]
            self.assertEqual(ev["event"], event)
            self.assertEqual((ev["to"], ev["to_kind"]), ("T-1", "ticket"))

        role_push = ticket_pure.review_mark({"rec": rec, "verdict": "repush", "now": 6,
                                            "repush_text": "补缺口", "to": "tester",
                                            "to_kind": "role"})
        ev = role_push["history"][-1]
        self.assertEqual((ev["to"], ev["to_kind"]), ("tester", "role"))

    def test_purge_orphan_tickets_script(self):
        """孤儿工单清理脚本：盘点→备份→删除→清清单，幂等；在册工单条目保留。"""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "purge_orphan_tickets", ROOT / "scripts" / "purge_orphan_tickets.py")
        purge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(purge)
        with tempfile.TemporaryDirectory() as td:
            agent = Path(td) / "ai_new" / "modules" / "agent"
            # 在册工单：挂在项目下，清理后保留
            tdir = agent / "tickets" / "data" / "projects" / "重构" / "tickets" / "T-1"
            tdir.mkdir(parents=True)
            (tdir / "ticket.yaml").write_text(
                yaml.safe_dump({"id": "T-1", "project": "重构"}), encoding="utf-8")
            # knowledge：在册条目 + 孤儿条目与孤儿目录
            kdata = agent / "knowledge" / "data"
            (kdata / "tickets" / "t-x").mkdir(parents=True)
            (kdata / "tickets" / "t-x" / "note.md").write_text("x", encoding="utf-8")
            # tool/ 是全局审计桶，不是工单，不能被当孤儿整棵删
            (kdata / "tickets" / "tool").mkdir(parents=True)
            (kdata / "tickets" / "tool" / "audit.txt").write_text("a", encoding="utf-8")
            (kdata / "index.yaml").write_text(yaml.safe_dump({"entries": [
                {"layer": "ticket", "ticket": "T-1", "path": "tickets/T-1/note.md"},
                {"layer": "ticket", "ticket": "t-x", "path": "tickets/t-x/note.md"}]}),
                encoding="utf-8")
            # artifacts：孤儿目录与清单条目
            adir = agent / "artifacts" / "data" / "projects" / "p" / "tickets" / "t-y"
            adir.mkdir(parents=True)
            (adir / "plan.md").write_text("y", encoding="utf-8")
            (agent / "artifacts" / "data" / "index.yaml").write_text(yaml.safe_dump(
                {"entries": [{"layer": "ticket", "ticket": "t-y",
                              "path": "projects/p/tickets/t-y/plan.md"}]}),
                encoding="utf-8")

            plan = purge.plan(agent)
            tids = {t for g in plan["orphans"] for t in g["tids"]}
            self.assertEqual(tids, {"t-x", "t-y"})

            result = purge.apply(plan, timestamp="test-001")
            self.assertTrue(Path(result["manifest"]).is_file())
            # 孤儿目录与文件已删
            self.assertFalse((kdata / "tickets" / "t-x").exists())
            self.assertTrue((kdata / "tickets" / "tool" / "audit.txt").is_file())
            self.assertFalse(adir.exists())
            # 清单条目已摘除，在册工单条目保留
            kidx = yaml.safe_load((kdata / "index.yaml").read_text(encoding="utf-8"))
            self.assertEqual([e["ticket"] for e in kidx["entries"]], ["T-1"])
            # 幂等：第二次盘点为空
            self.assertEqual(purge.plan(agent)["orphans"], [])

    def test_stage_forbidden_action_point(self):
        """越阶段写动作在执行点就被拦，不能等迁移时才发现。"""
        c = {"initial": "u", "by_id": {
            "u": {"next": ["b"], "gate": {"hard": [
                {"kind": "no_shell_write", "text": "理解阶段禁写"},
                {"kind": "no_code_write", "text": "理解阶段禁写代码"}]}},
            "b": {"next": ["i"], "gate": {"hard": [
                {"kind": "no_shell_write", "text": "分支阶段禁写"}]}},
            "i": {"next": [], "gate": {"hard": [
                {"kind": "git_guard", "text": "必须先拉分支"}]}},
            "d": {"terminal": True, "gate": {"hard": [
                {"kind": "artifact_min", "min_bytes": 40, "text": "终态无交付件"}]}}}}
        bad = lib_pure.stage_forbiddenp({
            "contract": c, "stage": "u", "tool": "shell",
            "argv": ["sed", "-i", "s/a/b/", "/workspace/x.py"]})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["hits"], ["理解阶段禁写"])
        self.assertEqual(bad["next"], ["b"])
        probe = lib_pure.stage_forbiddenp({
            "contract": c, "stage": "u", "tool": "shell",
            "argv": ["grep", "-n", "x", "/workspace/x.py"]})
        self.assertTrue(probe["ok"])
        # 工单交付件是岗位文档：docs 里写 .py/.cs 快照不算改码（AC4）。
        # 改码只认真实仓库工作区变化，由迁移时带 changes 判定（见 test_role_gates 流转回归）。
        code = lib_pure.stage_forbiddenp({
            "contract": c, "stage": "u", "tool": "artifact_write",
            "path": "docs/snapshot.cs"})
        self.assertTrue(code["ok"], code)
        hit = lib_pure.stage_transitionp({
            "contract": c, "prev": "u", "nxt": "b", "checked": [],
            "todos": [1], "changes": ["src/app.cs"]})
        self.assertFalse(hit["ok"])
        self.assertEqual(hit["code"], "forbidden_hit")
        self.assertEqual(hit["violations"], ["理解阶段禁写代码"])
        # 分支在上一阶段建立：实现阶段 commit 不能被当前阶段切片误判为没拉分支
        ok = lib_pure.stage_forbiddenp({
            "contract": c, "stage": "i", "tool": "shell",
            "argv": ["git", "-C", "/workspace", "commit", "-m", "x"],
            "commands": [{"stage": "b", "ok": True,
                          "argv": ["git", "-C", "/workspace", "checkout", "-b", "f"]}]})
        self.assertTrue(ok["ok"])
        # artifact_min 是阶段收口条件，不是单个只读动作的红线：终端只读探针不能被锁死
        probe2 = lib_pure.stage_forbiddenp({
            "contract": c, "stage": "d", "tool": "shell",
            "argv": ["git", "-C", "/workspace", "status", "--short"]})
        self.assertTrue(probe2["ok"])

    def test_stage_state_machine(self):
        stages = [
            {"id": "a", "cn": "甲", "desc": "d-a", "tools": ["t1"], "next": ["b"]},
            {"id": "b", "cn": "乙", "desc": "d-b", "tools": ["t1", "t2"], "next": ["a", "c"]},
            {"id": "c", "cn": "丙", "tools": ["t3"], "next": [], "terminal": True},
        ]
        contract = lib_pure.stage_contractp({"stages": stages})
        self.assertEqual(contract["initial"], "a")
        self.assertEqual(contract["terminals"], ["c"])
        self.assertEqual(set(contract["by_id"]), {"a", "b", "c"})
        # 契约定形：空 stages 直通空
        empty = lib_pure.stage_contractp({"stages": []})
        self.assertEqual(empty["initial"], "")
        self.assertEqual(empty["terminals"], [])
        # 跳转校验：开局进初始、合法边、原地停留、未上报直通
        self.assertTrue(lib_pure.stage_transitionp(
            {"contract": contract, "prev": "", "nxt": "a"})["ok"])
        ok = lib_pure.stage_transitionp({"contract": contract, "prev": "a", "nxt": "b"})
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["stage"], "b")
        # 迁移后活跃集合只留目标态，旧态不再拖清单
        self.assertEqual(ok["active"], ["b"])
        stay = lib_pure.stage_transitionp({"contract": contract, "prev": "b", "nxt": "b"})
        self.assertFalse(stay["ok"])
        self.assertEqual(stay["code"], "already_at_stage")
        self.assertEqual(stay["stage"], "b")
        self.assertEqual(stay["next"], ["a", "c"])
        unset = lib_pure.stage_transitionp({"contract": contract, "prev": "b", "nxt": ""})
        self.assertTrue(unset["ok"])
        self.assertEqual(unset["stage"], "b")
        # 一轮可多跳：a→c 沿 a→b→c 合法，落到目标态
        jump = lib_pure.stage_transitionp({"contract": contract, "prev": "a", "nxt": "c"})
        self.assertTrue(jump["ok"])
        self.assertEqual(jump["stage"], "c")
        self.assertEqual(jump["active"], ["c"])
        # 逆向边不存在、未知阶段、开局未进初始都拦下并保留 prev
        bad = lib_pure.stage_transitionp({"contract": contract, "prev": "c", "nxt": "a"})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "illegal_edge")
        self.assertEqual(bad["stage"], "c")
        unknown = lib_pure.stage_transitionp({"contract": contract, "prev": "b", "nxt": "zz"})
        self.assertFalse(unknown["ok"])
        self.assertEqual(unknown["code"], "unknown_stage")
        start = lib_pure.stage_transitionp({"contract": contract, "prev": "", "nxt": "b"})
        self.assertFalse(start["ok"])
        self.assertEqual(start["code"], "illegal_start")
        self.assertEqual(lib_pure._edge_verdict("实现完成 待自验"), "")
        self.assertEqual(lib_pure._edge_verdict("verdict=通过"), "")
        # 迁移边 verdict 条件：正文写通过不算，缺结构化字段原地拒绝
        vstages = [
            {"id": "a", "cn": "甲", "tools": ["t1"], "next": ["b", "c"],
             "when": {"b": "verdict=accepted", "c": "verdict=rejected 打回重做"}},
            {"id": "b", "cn": "乙", "tools": ["t2"], "next": []},
            {"id": "c", "cn": "丙", "tools": ["t3"], "next": []},
        ]
        vc = lib_pure.stage_contractp({"stages": vstages})
        vmiss = lib_pure.stage_transitionp({"contract": vc, "prev": "a", "nxt": "b"})
        self.assertFalse(vmiss["ok"])
        self.assertEqual(vmiss["code"], "verdict_unmet")
        self.assertEqual(vmiss["missing"], ["verdict=accepted"])
        # 缺项明细带上"补什么"，不能只丢 verdict 标签
        self.assertEqual(vmiss["missing_detail"][0]["id"], "verdict=accepted")
        self.assertIn("verdict=accepted", vmiss["missing_detail"][0]["need"])
        vok = lib_pure.stage_transitionp({"contract": vc, "prev": "a", "nxt": "b",
                                          "verdict": "accepted"})
        self.assertTrue(vok["ok"])
        vbad = lib_pure.stage_transitionp({"contract": vc, "prev": "a", "nxt": "b",
                                           "verdict": "rejected"})
        self.assertFalse(vbad["ok"])
        self.assertEqual(vbad["code"], "verdict_unmet")
        # TODO 硬门禁：阶段声明 todo_min 后，清单为空原地拒绝；有条目才放行
        tstage = [{"id": "a", "cn": "甲", "next": ["b"],
                   "gate": {"must": [{"id": "m1"}], "todo_min": 1}},
                  {"id": "b", "cn": "乙", "next": []}]
        tc = lib_pure.stage_contractp({"stages": tstage})
        tmiss = lib_pure.stage_transitionp({"contract": tc, "prev": "a", "nxt": "b",
                                            "checked": ["m1"], "todos": []})
        self.assertFalse(tmiss["ok"])
        self.assertEqual(tmiss["code"], "checklist_unmet")
        self.assertIn("todo>=1", tmiss["missing"])
        self.assertEqual(tmiss["missing_detail"][0]["id"], "todo>=1")
        tok = lib_pure.stage_transitionp({"contract": tc, "prev": "a", "nxt": "b",
                                          "checked": ["m1"],
                                          "todos": [{"id": "t1", "text": "做"}]})
        self.assertTrue(tok["ok"])
        # 只读回执等价：阶段 must 认 ticket_read_doc，实际用了 artifact_read 也算交齐
        rstage = [{"id": "a", "cn": "甲", "next": ["b"],
                   "gate": {"must": [{"id": "m1", "evidence": {"tool": "ticket_read_doc"}}]}},
                  {"id": "b", "cn": "乙", "next": []}]
        rc = lib_pure.stage_contractp({"stages": rstage})
        alias = lib_pure.stage_transitionp({"contract": rc, "prev": "a", "nxt": "b",
                                            "called_tools": ["artifact_read"]})
        self.assertTrue(alias["ok"], alias)
        neither = lib_pure.stage_transitionp({"contract": rc, "prev": "a", "nxt": "b",
                                             "called_tools": ["shell"]})
        self.assertFalse(neither["ok"])
        self.assertEqual(neither["missing"], ["m1"])
        # 工具类缺项明细：说清缺哪条、补什么（真实调用哪个工具）
        self.assertEqual(neither["missing_detail"][0]["id"], "m1")
        self.assertIn("ticket_read_doc", neither["missing_detail"][0]["need"])
        # 命令证据只认登记的类型：commit 单独判定，未知类型不能放行
        self.assertTrue(lib_pure._is_command_evidence(
            ["git", "commit", "-m", "x"], "commit"))
        # git 全局选项在子命令前：-C 指向工作区，不能因此判“没拉分支”
        self.assertTrue(lib_pure._is_branch_cmd(
            ["git", "-C", "/workspace", "checkout", "-b", "feat/T-1"]))
        self.assertTrue(lib_pure._is_branch_cmd(
            ["git", "--git-dir=/r/.git", "switch", "-c", "feat/T-1"]))
        self.assertFalse(lib_pure._is_branch_cmd(
            ["git", "-C", "/workspace", "branch", "feat/T-1"]))
        self.assertFalse(lib_pure._is_command_evidence(
            ["git", "status"], "commit"))
        self.assertFalse(lib_pure._is_command_evidence(
            ["git", "status"], "unknown"))
        # 阶段动作证据必须落到真实命令：只跑 ls 不能冒充“拉分支”或“写代码”
        cstage = [{"id": "a", "cn": "甲", "next": ["b"],
                   "gate": {"must": [
                       {"id": "m1", "evidence": {"command": "branch"}},
                       {"id": "m2", "evidence": {"command": "write"}}]}},
                  {"id": "b", "cn": "乙", "next": []}]
        cc = lib_pure.stage_contractp({"stages": cstage})
        read_only = lib_pure.stage_transitionp({
            "contract": cc, "prev": "a", "nxt": "b",
            "commands": [{"argv": ["ls", "-l"], "ok": True},
                          {"argv": ["git", "status"], "ok": True}]})
        self.assertFalse(read_only["ok"])
        self.assertEqual(read_only["missing"], ["m1", "m2"])
        # 命令类缺项明细：必须让模型知道要跑什么命令（T-20261206-0006：拿到裸
        # "developer.branch.m1" 却不知道要跑 git checkout -b）
        det = {d["id"]: d for d in read_only["missing_detail"]}
        self.assertEqual(set(det), {"m1", "m2"})
        self.assertIn("checkout -b", det["m1"]["need"])
        self.assertIn("command:write", det["m2"]["need"])
        # 缺口渲染走明细："缺哪条：原文（补：…）"，回催文案不再只有裸 id
        gap_tpl = self.ctx.api.call("store.read", {
            "module": "agent/library", "path": "messages.yaml"}, caller=None).get("value") or {}
        gaps = lib_pure.stage_gapsp({
            "tpl": gap_tpl,
            "gate_alert": {"code": "checklist_unmet",
                           "missing": read_only["missing"],
                           "missing_detail": read_only["missing_detail"]}})
        texts = [g["text"] for g in gaps["missing"]]
        self.assertTrue(texts[0].startswith("m1"))
        self.assertIn("补：", texts[0])
        self.assertIn("git checkout -b", texts[0])
        real = lib_pure.stage_transitionp({
            "contract": cc, "prev": "a", "nxt": "b",
            "commands": [{"argv": ["git", "checkout", "-b", "feat-x"], "ok": True},
                          {"argv": ["sed", "-i", "s/a/b/", "x.py"], "ok": True}]})
        self.assertTrue(real["ok"], real)
        hstage = [{"id": "a", "cn": "甲", "next": ["b"],
                   "gate": {"hard": [{"kind": "no_shell_write", "text": "越权写"}]}},
                  {"id": "b", "cn": "乙", "next": []}]
        hc = lib_pure.stage_contractp({"stages": hstage})
        blocked = lib_pure.stage_transitionp({
            "contract": hc, "prev": "a", "nxt": "b",
            "commands": [{"argv": ["git", "checkout", "-b", "feat-x"], "ok": True},
                          {"argv": ["python3", "-c", "open('x.py','w').write('x')"],
                           "ok": True}]})
        self.assertFalse(blocked["ok"])
        self.assertEqual(blocked["code"], "forbidden_hit")
        # 阶段隔离：上一阶段（implement）的写命令不能把 verify 判成违规
        bstage = [{"id": "a", "cn": "甲", "next": ["b"],
                   "gate": {"hard": [{"kind": "no_shell_write", "text": "越权写"}]}},
                  {"id": "b", "cn": "乙", "next": []}]
        bc = lib_pure.stage_contractp({"stages": bstage})
        old_write = lib_pure.stage_transitionp({
            "contract": bc, "prev": "a", "nxt": "b",
            "commands": [{"argv": ["sed", "-i", "s/a/b/", "x.py"],
                          "ok": True, "stage": "implement"}]})
        self.assertTrue(old_write["ok"], old_write)
        same_stage = lib_pure.stage_transitionp({
            "contract": bc, "prev": "a", "nxt": "b",
            "commands": [{"argv": ["sed", "-i", "s/a/b/", "x.py"],
                          "ok": True, "stage": "a"}]})
        self.assertFalse(same_stage["ok"])
        self.assertEqual(same_stage["code"], "forbidden_hit")
        # 工具裁剪：阶段 tools 与全集取交集；dict 取 name，字符串直接比
        items = [{"name": "t1"}, {"name": "t2"}, {"name": "t3"}, "t4"]
        cut = lib_pure.stage_toolsp({"contract": contract, "stage": "b", "items": items})
        self.assertEqual([t["name"] for t in cut["items"]], ["t1", "t2"])
        # 阶段未列 tools 回退全集；无契约直通全集
        full = lib_pure.stage_toolsp({"contract": contract, "stage": "c", "items": items})
        self.assertEqual([t["name"] for t in full["items"] if isinstance(t, dict)], ["t3"])
        passthrough = lib_pure.stage_toolsp({"contract": empty, "stage": "", "items": items})
        self.assertEqual(passthrough["items"], items)
        # 包装态自己没有 tools：只给 next 首步的工具，终态 ticket_close 不许在最外层可见
        wrap = {"by_id": {
            "w": {"next": ["w.s1"]},
            "w.s1": {"next": ["w.s2"], "tools": ["t1", "t2"]},
            "w.s2": {"next": [], "tools": ["t3", "close"]}}}
        cut = lib_pure.stage_toolsp({"contract": wrap, "active": ["w"], "items": items})
        self.assertEqual([t["name"] for t in cut["items"] if isinstance(t, dict)],
                         ["t1", "t2"])
        # 编排工具只认当前阶段白名单：包装态不能因为图里有 req.split 就拿到 role_spawn
        wrap_orch = {"by_id": {
            "w": {"next": ["w.req.intake"]},
            "w.req.intake": {"next": ["w.req.split"], "tools": ["ticket_read_doc"]},
            "w.req.split": {"tools": ["role_spawn"]}}}
        cut = lib_pure.stage_toolsp({"contract": wrap_orch, "active": ["w"],
                                     "items": [{"name": "role_spawn"}, {"name": "ticket_read_doc"}]})
        self.assertNotIn("role_spawn", [t["name"] for t in cut["items"]])
        self.assertIn("ticket_read_doc", [t["name"] for t in cut["items"]])
        split = lib_pure.stage_toolsp({"contract": wrap_orch, "active": ["w.req.split"],
                                       "items": [{"name": "role_spawn"}, {"name": "x"}]})
        self.assertIn("role_spawn", [t["name"] for t in split["items"]])
        # 多跳路径解析：含两端、原地、空起点、不可达、环都收敛
        self.assertEqual(lib_pure._stage_path(contract["by_id"], "a", "c"), ["a", "b", "c"])
        self.assertEqual(lib_pure._stage_path(contract["by_id"], "b", "b"), ["b"])
        self.assertIsNone(lib_pure._stage_path(contract["by_id"], "", "c"))
        self.assertIsNone(lib_pure._stage_path(contract["by_id"], "a", "zz"))
        cyc = {"a": {"next": ["b"]}, "b": {"next": ["a"]}, "c": {"next": []}}
        self.assertIsNone(lib_pure._stage_path(cyc, "a", "c"))
        # 阶段段文本：标题/当前阶段/可跳转来自模板与数据；无契约返空
        lib_tpl = self.ctx.api.call("store.read", {
            "module": "agent/library", "path": "messages.yaml"}, caller=None).get("value") or {}
        blk = lib_pure.stage_blockp({"contract": contract, "stage": "b", "tpl": lib_tpl})["system"]
        self.assertIn("乙", blk)
        self.assertIn("b", blk)
        self.assertFalse(lib_pure.stage_blockp({"contract": empty, "stage": "", "tpl": lib_tpl})["system"])
        # 阶段缺口：非终态追加一条；终态不追加；非法跳转告警追加；无契约直通 base
        base = [{"path": "docs/a.md"}]
        g_open = lib_pure.stage_gapsp({"contract": contract, "stage": "b", "base": base, "tpl": lib_tpl})
        self.assertEqual(len(g_open["missing"]), 1)   # 非终态不算缺口，正常推进不消耗回催次数
        g_term = lib_pure.stage_gapsp({"contract": contract, "stage": "c", "base": base, "tpl": lib_tpl})
        self.assertEqual(len(g_term["missing"]), 1)
        g_alert = lib_pure.stage_gapsp({"contract": contract, "stage": "c",
                                        "stage_alert": {"code": "illegal_edge", "nxt": "zz"},
                                        "base": base, "tpl": lib_tpl})
        self.assertEqual(len(g_alert["missing"]), 2)
        g_plain = lib_pure.stage_gapsp({"contract": empty, "stage": "", "base": base, "tpl": lib_tpl})
        self.assertEqual(g_plain["missing"], base)
        # 收口解析：stage 随结构化对象拆出；非结构化回退空串
        f = react_pure.parse_final({"obj": {"reply": "答", "summary": "摘", "stage": "b"},
                                    "content": "x"})
        self.assertTrue(f["structured"])
        self.assertEqual(f["stage"], "b")
        f_plain = react_pure.parse_final({"obj": None, "content": "普通正文"})
        self.assertEqual(f_plain["stage"], "")
        # verdict 只认三态白名单：正文 accepted 不构成结构化结论
        fv = react_pure.parse_final({"obj": {"reply": "过", "verdict": "accepted"},
                                     "content": "x"})
        self.assertEqual(fv["verdict"], "accepted")
        fbad = react_pure.parse_final({"obj": {"reply": "过", "verdict": "通过"},
                                       "content": "x"})
        self.assertEqual(fbad["verdict"], "")
        # result 透出 stage
        res = react_pure.result({"messages": [], "stage": "b"})
        self.assertEqual(res["stage"], "b")
        # 嵌套子状态机：点分路径、父子/深度索引归一
        tree = [{"id": "x", "cn": "X", "next": ["x.y"], "children": [
            {"id": "y", "cn": "Y", "terminal": True}]}]
        c2 = lib_pure.stage_contractp({"states": tree})
        self.assertEqual(c2["by_id"]["x.y"]["cn"], "Y")
        self.assertEqual(c2["parents"]["x.y"], "x")
        self.assertEqual(c2["children"]["x"], ["x.y"])
        self.assertEqual(c2["depth"]["x.y"], 1)
        self.assertEqual(c2["initial"], "x")
        self.assertEqual(c2["terminals"], ["x.y"])
        # 并发活跃集合：多源可达即合法，非终态源保留并并入目标
        ok = lib_pure.stage_transitionp({"contract": contract,
                                         "active": ["a", "b"], "nxt": "c"})
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["stage"], "c")
        self.assertIn("b", ok["active"])
        self.assertIn("c", ok["active"])
        # 交付件条件未达标拦截：源状态 checks 无落盘文件 → condition_unmet 保留活跃态
        cc = lib_pure.stage_contractp({"states": [
            {"id": "s1", "next": ["s2"], "checks": [
                {"kind": "glob", "paths": ["**/*.py"], "match": "any"}]},
            {"id": "s2", "terminal": True}]})
        un = lib_pure.stage_transitionp({"contract": cc, "prev": "s1",
                                         "nxt": "s2", "files": [], "contents": {}})
        self.assertFalse(un["ok"])
        self.assertEqual(un["code"], "condition_unmet")
        self.assertEqual(un["active"], ["s1"])
        # 条件缺口必须带出结构化规则（文件 pattern/大小/匹配方式），模型才知道补哪个交付件
        self.assertEqual(un["missing"][0]["kind"], "glob")
        self.assertEqual(un["missing"][0]["paths"], ["**/*.py"])
        self.assertEqual(un["missing"][0]["stage"], "s1")
        self.assertIn("**/*.py", un["missing"][0]["text"])
        # 交付件达标放行
        reached = lib_pure.stage_transitionp({"contract": cc, "prev": "s1",
                                              "nxt": "s2", "files": ["a.py"], "contents": {}})
        self.assertTrue(reached["ok"])
        # 角色顶层交付约束并入条件缺口
        cc2 = lib_pure.stage_contractp({"checks": [
            {"kind": "glob", "paths": ["**/*.md"], "match": "any"}], "states": [
            {"id": "s1", "next": ["s2"]}, {"id": "s2", "terminal": True}]})
        miss = lib_pure.stage_conditionsp({"contract": cc2, "active": ["s2"],
                                           "files": [], "contents": {}, "tpl": lib_tpl})
        self.assertEqual(len(miss["missing"]), 1)
        early = lib_pure.stage_conditionsp({"contract": cc2, "active": ["s1"],
                                            "files": [], "contents": {}, "tpl": lib_tpl})
        self.assertEqual(early["missing"], [])
        # 结论型检查：note 备注达标放行；无备注/仅系统事件记缺口
        cc_note = lib_pure.stage_contractp({"states": [
            {"id": "n1", "next": ["n2"], "checks": [{"kind": "note"}]},
            {"id": "n2", "terminal": True}]})
        nmiss = lib_pure.stage_transitionp({"contract": cc_note, "prev": "n1", "nxt": "n2",
                                            "files": [], "contents": {}, "notes": []})
        self.assertFalse(nmiss["ok"])
        self.assertEqual(nmiss["code"], "condition_unmet")
        hist_sys = [{"event": "pm_start", "text": "PM 会话已拉起"},
                    {"event": "role_spawn", "text": "x"}]
        nmiss2 = lib_pure.stage_transitionp({"contract": cc_note, "prev": "n1", "nxt": "n2",
                                             "files": [], "contents": {}, "notes": hist_sys})
        self.assertFalse(nmiss2["ok"])
        hist_note = hist_sys + [{"event": "note", "text": "评审通过，缺口已补齐"}]
        nok = lib_pure.stage_transitionp({"contract": cc_note, "prev": "n1", "nxt": "n2",
                                          "files": [], "contents": {}, "notes": hist_note})
        self.assertTrue(nok["ok"])
        cmiss = lib_pure.stage_conditionsp({"contract": cc_note, "active": ["n1"],
                                            "files": [], "contents": {}, "notes": [],
                                            "tpl": lib_tpl})
        self.assertEqual(len(cmiss["missing"]), 1)
        cp = lib_pure.checkp({"rec": {"checks": [{"kind": "note"}]},
                              "notes": [{"event": "note", "text": "结论"}]})
        self.assertEqual(cp["missing"], [])
        cp2 = lib_pure.checkp({"rec": {"checks": [{"kind": "note"}]}, "notes": []})
        self.assertEqual(len(cp2["missing"]), 1)
        # 旧流程 nodes/edges 归一为状态机 states：边转 next 邻接，末态标 terminal
        fs = lib_pure.flow_to_statesp({"nodes": ["n1", "n2"], "edges": [["n1", "n2"]]})
        self.assertEqual(fs["states"][0]["next"], ["n2"])
        self.assertTrue(fs["states"][1]["terminal"])
        # 多活跃状态工具取并集
        items = [{"name": "t1"}, {"name": "t2"}, {"name": "t3"}]
        cut = lib_pure.stage_toolsp({"contract": contract, "active": ["a", "b"], "items": items})
        self.assertEqual([t["name"] for t in cut["items"]], ["t1", "t2"])
        # 动态增删改：增节点、删节点及其出边、追加邻接
        ov = lib_pure.stage_apply_overridesp({"states": [
            {"id": "a", "next": ["b"]}, {"id": "b", "next": []}],
            "add": [{"id": "c", "next": []}],
            "remove": ["b"], "edges": [["a", "c"]]})
        ov_by = {s["id"]: s for s in ov["states"]}
        self.assertIn("c", ov_by)
        self.assertNotIn("b", ov_by)
        self.assertEqual(ov_by["a"]["next"], ["c"])
        # 契约写回快照：回收不在新契约的活跃态，全部失效则回退初始
        contract2 = lib_pure.stage_contractp({"states": [
            {"id": "a", "next": ["b"]}, {"id": "b", "terminal": True}]})
        applied = sess_pure.machine_applyp({"rec": {"meta": {"active": ["a", "ghost"]}},
                                            "contract": contract2})
        self.assertEqual(applied["meta"]["active"], ["a"])
        self.assertEqual(applied["meta"]["machine"]["initial"], "a")
        app2 = sess_pure.machine_applyp({"rec": {"meta": {"active": ["ghost"]}},
                                         "contract": contract2})
        self.assertEqual(app2["meta"]["active"], ["a"])

    def test_seed_flow_refs_wired(self):
        """种子岗位流程经 ref 复用公共子流程：契约展开子链全路径与终态。"""
        seed = yaml.safe_load((ROOT /
            "ai_new/modules/agent/library/data/seed.yaml").read_text(encoding="utf-8"))
        refs = lib_pure.stage_refsp({"seed": seed, "flows": {}})["refs"]
        roles = lib_pure._records({"seed": seed, "user": {}, "kind": "roles"})
        pm = lib_pure.stage_contractp({"states": roles["pm"]["states"], "refs": refs,
                                       "checks": roles["pm"].get("checks")})
        self.assertEqual(pm["initial"], "req.intake")
        self.assertEqual(pm["terminals"], ["req.close"])
        self.assertIn("req.intake", [s["path"] for s in pm["states"]])
        ops = lib_pure.stage_contractp({"states": roles["ops"]["states"], "refs": refs,
                                        "checks": roles["ops"].get("checks")})
        self.assertEqual(ops["initial"], "health")
        # 终态含归档收口与“判定正常在跑”的跳过分支，按集合比对，不写死顺序。
        self.assertEqual(sorted(ops["terminals"]),
                         sorted(["health.audit.close", "health.scan.skip"]))
        self.assertIn("health.ops.diagnose", [s["path"] for s in ops["states"]])
        self.assertIn("requirement-owner", refs)
        self.assertIn("ticket-health", refs)

    def test_react_context_pure_functions(self):
        # 发往视图：system 保留，历史往返剔除，摘要占位 + 本轮指令保留
        msgs = [
            {"role": "system", "content": "人设"},
            {"role": "user", "content": "历史指令一"},
            {"role": "assistant", "content": "历史答复"},
            {"role": "tool", "tool_call_id": "c1", "name": "x", "content": "历史工具结果"},
            {"role": "user", "content": "本轮指令"},
        ]
        view = react_pure.context_view({"messages": msgs, "summary": "旧摘要"})
        self.assertEqual([m["role"] for m in view["messages"]],
                         ["system", "assistant", "user"])
        # 无阶段时保留最新一条催办是既有设计（见 test_react_pure 的同名用例），
        # 复核后不当缺陷处理：这里只确认它不会被误删。
        transient = msgs + [{"role": "system", "kind": "stage-reject",
                             "stage": "a", "content": "旧阶段回执"}]
        keep_one = react_pure.context_view({"messages": transient, "summary": ""})
        self.assertEqual([m["content"] for m in keep_one["messages"]
                          if m.get("kind") == "stage-reject"], ["旧阶段回执"])
        keep = react_pure.context_view({"messages": transient + [
            {"role": "system", "kind": "stage-reject", "stage": "a",
             "content": "本阶段回执"}], "summary": "", "stage": "a"})
        self.assertEqual([m["content"] for m in keep["messages"]
                          if m.get("kind") == "stage-reject"], ["本阶段回执"])
        self.assertEqual(view["messages"][1]["kind"], "summary")
        self.assertEqual(view["messages"][1]["content"], "旧摘要")
        self.assertEqual(view["messages"][2]["content"], "本轮指令")
        # 交接文档原样进上下文：confirmed 事实不能被记忆摘要替代
        handoff = "version: 1\nconfirmed:\n  - id: C1\n    fact: 已确认"
        view1b = react_pure.context_view({"messages": msgs, "summary": "旧摘要",
                                           "handoff_text": handoff})
        handoff_msgs = [m for m in view1b["messages"]
                        if m.get("kind") == "handoff"]
        self.assertEqual([m["content"] for m in handoff_msgs], [handoff])
        self.assertEqual(view1b["messages"][0]["content"], "人设")
        # 无摘要时不插摘要消息
        view2 = react_pure.context_view({"messages": msgs, "summary": ""})
        self.assertEqual([m["role"] for m in view2["messages"]], ["system", "user"])
        # 轮内压缩：system 原样，旧工具往返由 state 替代，只留最近工具轮
        round_msgs = [
            {"role": "system", "content": "人设"},
            {"role": "user", "content": "本轮指令"},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "c1"}]},
            {"role": "tool", "tool_call_id": "c1", "content": "旧结果"},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "c2"}]},
            {"role": "tool", "tool_call_id": "c2", "content": "新结果"},
        ]
        cv = react_pure.compact_view({"messages": round_msgs, "summary": "LLM 压出的 state",
                                      "keep": 1})
        self.assertEqual([m["role"] for m in cv["messages"]],
                         ["system", "assistant", "user", "assistant", "tool"])
        self.assertEqual(cv["messages"][1]["kind"], "summary")
        self.assertEqual(cv["messages"][2]["content"], "本轮指令")
        self.assertEqual(cv["messages"][4]["tool_call_id"], "c2")
        # 工具输出分级：阈值内全文，超限标记落盘
        self.assertFalse(react_pure.classify_tool(
            {"content": "短", "threshold": 1000})["large"])
        big = "x" * 1001
        cls = react_pure.classify_tool({"content": big, "threshold": 1000})
        self.assertTrue(cls["large"])
        self.assertEqual(cls["size"], 1001)
        # 收口结构化拆分：剥围栏 → 解码 → reply 进气泡，summary 存滚动摘要
        import json as _json2
        fenced = '```json\n{"reply": "已完成", "summary": "结论 A，路径 x"}\n```'
        stripped = react_pure.strip_fence({"text": fenced})
        obj = _json2.loads(stripped["text"])
        fin = react_pure.parse_final({"obj": obj, "content": fenced})
        self.assertTrue(fin["structured"])
        self.assertEqual(fin["reply"], "已完成")
        self.assertEqual(fin["summary"], "结论 A，路径 x")
        # 非结构化文本：整段作答复，摘要留空回退
        plain = react_pure.parse_final({"obj": None, "content": "就是一段普通答复"})
        self.assertFalse(plain["structured"])
        self.assertEqual(plain["reply"], "就是一段普通答复")
        self.assertEqual(plain["summary"], "")
        # 协议约定追加到首条 system，其余消息不动
        proto = react_pure.attach_protocol({
            "messages": [{"role": "system", "content": "人设"},
                         {"role": "user", "content": "开工"}],
            "protocol": "收口返回 JSON"})
        self.assertIn("收口返回 JSON", proto["messages"][0]["content"])
        self.assertEqual(proto["messages"][1]["content"], "开工")

        # T3 第二轮视图带上一轮摘要；换一轮摘要即被新值覆盖
        view3 = react_pure.context_view({"messages": [
            {"role": "system", "content": "人设"}, {"role": "user", "content": "本轮"}],
            "summary": "上一轮结论"})
        self.assertEqual([m["role"] for m in view3["messages"]], ["system", "assistant", "user"])
        self.assertEqual(view3["messages"][1]["kind"], "summary")
        self.assertEqual(view3["messages"][1]["content"], "上一轮结论")
        view3b = react_pure.context_view({"messages": [
            {"role": "system", "content": "人设"}, {"role": "user", "content": "本轮"}],
            "summary": "更新后的结论"})
        self.assertEqual(view3b["messages"][1]["content"], "更新后的结论")

        # T4 parse_final 字段定型：reply=None 置空、非字符串转文本、obj 为 list 回退、单键可解析
        f4 = react_pure.parse_final({"obj": {"reply": None, "summary": 123}, "content": "x"})
        self.assertTrue(f4["structured"])
        self.assertEqual(f4["reply"], "")
        self.assertEqual(f4["summary"], "123")
        f4list = react_pure.parse_final({"obj": ["a"], "content": "普通正文"})
        self.assertFalse(f4list["structured"])
        self.assertEqual(f4list["reply"], "普通正文")
        self.assertEqual(f4list["summary"], "")
        f4one = react_pure.parse_final({"obj": {"reply": "只答复"}, "content": "x"})
        self.assertTrue(f4one["structured"])
        self.assertEqual(f4one["reply"], "只答复")
        self.assertEqual(f4one["summary"], "")

        # T5 strip_fence：无围栏原样、单行围栏、缺尾围栏；纯文本不动
        self.assertEqual(react_pure.strip_fence({"text": "裸文本"})["text"], "裸文本")
        self.assertEqual(react_pure.strip_fence(
            {"text": '```json\n{"a": 1}\n```'})["text"], '{"a": 1}')
        self.assertEqual(react_pure.strip_fence(
            {"text": '```json\n{"a": 1}'})["text"], '{"a": 1}')
        self.assertEqual(react_pure.strip_fence(
            {"text": '```json {"a": 1} ```'})["text"], '{"a": 1}')

        # T6 attach_protocol：无 system 不改消息、空协议原样、多 system 只改首条
        no_sys = react_pure.attach_protocol(
            {"messages": [{"role": "user", "content": "开工"}], "protocol": "收口 JSON"})
        self.assertEqual(no_sys["messages"][0]["content"], "开工")
        empty_proto = react_pure.attach_protocol(
            {"messages": [{"role": "system", "content": "人设"}], "protocol": "  "})
        self.assertEqual(empty_proto["messages"][0]["content"], "人设")
        multi = react_pure.attach_protocol({
            "messages": [{"role": "system", "content": "首条"},
                         {"role": "system", "content": "次条"}],
            "protocol": "收口 JSON"})
        self.assertIn("收口 JSON", multi["messages"][0]["content"])
        self.assertEqual(multi["messages"][1]["content"], "次条")

        # T7 classify_tool：size 恰等于阈值不判 large，超 1 字符才落盘
        self.assertFalse(react_pure.classify_tool(
            {"content": "x" * 1000, "threshold": 1000})["large"])
        self.assertTrue(react_pure.classify_tool(
            {"content": "x" * 1001, "threshold": 1000})["large"])
        self.assertEqual(react_pure.classify_tool(
            {"content": "x" * 1001, "threshold": 1000})["size"], 1001)

        # 检查点成形：快照拷贝，覆盖 messages/summary/steps/updated，其余字段原样保留
        rec = {"id": "s1", "kind": "role", "status": "running", "summary": "旧",
               "messages": [{"role": "system", "content": "人设"}], "steps": 2}
        ck = react_pure.checkpoint({"rec": rec,
            "messages": [{"role": "system"}, {"role": "user", "content": "指令"},
                         {"role": "assistant", "content": "回"}],
            "summary": "新摘要", "steps": 4, "now": "t2"})
        self.assertEqual(ck["id"], "s1")
        self.assertEqual(ck["status"], "running")
        self.assertEqual(len(ck["messages"]), 3)
        self.assertEqual(ck["summary"], "新摘要")
        self.assertEqual(ck["steps"], 4)
        self.assertEqual(ck["updated"], "t2")
        # 不改动原快照
        self.assertEqual(rec["summary"], "旧")
        self.assertEqual(rec["steps"], 2)

        now = 1000000

        # 启动续跑计划：开开关且未超上限 → resume 标记中断痕迹并复位 idle；超出上限 → stale 复位
        rows2 = [
            {"path": "a.yaml", "rec": {"id": "a", "status": "running"}},
            {"path": "b.yaml", "rec": {"id": "b", "status": "running"}},
            {"path": "c.yaml", "rec": {"id": "c", "status": "running"}},
            {"path": "d.yaml", "rec": {"id": "d", "status": "idle"}},
        ]
        plan = sess_run.resume_plan({"rows": rows2, "now": now, "enabled": True, "max": 2,
                                     "resume_text": "续跑提示", "stale_text": "复位提示"})
        self.assertEqual([i["id"] for i in plan["resume"]], ["a", "b"])
        self.assertEqual([i["id"] for i in plan["stale"]], ["c"])
        ra = plan["resume"][0]["rec"]
        self.assertEqual(ra["status"], "idle")
        self.assertEqual(ra["meta"]["resumed"], 1)
        self.assertEqual(ra["meta"]["last_error"]["code"], "interrupted_on_boot")
        self.assertEqual(ra["meta"]["last_error"]["error"], "续跑提示")
        self.assertEqual(ra["updated"], now)
        sc = plan["stale"][0]["rec"]
        self.assertEqual(sc["meta"]["last_error"]["error"], "复位提示")
        # 关开关：running 全部归 stale，不续跑
        off = sess_run.resume_plan({"rows": rows2, "now": now, "enabled": False, "max": 2,
                                    "resume_text": "续跑提示", "stale_text": "复位提示"})
        self.assertEqual(off["resume"], [])
        self.assertEqual([i["id"] for i in off["stale"]], ["a", "b", "c"])
        # max=0 不限制条数
        allr = sess_run.resume_plan({"rows": rows2, "now": now, "enabled": True, "max": 0,
                                    "resume_text": "续跑提示", "stale_text": "复位提示"})
        self.assertEqual(len(allr["resume"]), 3)

    def test_session_stuck_plan_classifies_missing_and_stalled(self):
        """自愈扫描：任务丢失 / 停滞超阈值复位 idle；在途新鲜会话保留；非 running 不碰。"""
        now = 1000000
        rows = [
            {"path": "dead.yaml", "rec": {"id": "dead", "status": "running"}, "idle_seconds": 3},
            {"path": "stalled.yaml", "rec": {"id": "stalled", "status": "running"}, "idle_seconds": 99999},
            {"path": "live.yaml", "rec": {"id": "live", "status": "running"}, "idle_seconds": 5},
            {"path": "idle.yaml", "rec": {"id": "idle", "status": "idle"}, "idle_seconds": 1},
        ]
        plan = sess_run.stuck_plan({"rows": rows, "active": ["stalled", "live"], "now": now,
                                    "enabled": True, "idle_seconds": 30 * 60,
                                    "stale_text": "卡死复位提示"})
        self.assertEqual([i["id"] for i in plan["stuck"]], ["dead", "stalled"])
        self.assertEqual(plan["keep"], ["live"])
        dead = plan["stuck"][0]["rec"]
        self.assertEqual(dead["status"], "idle")
        self.assertEqual(dead["meta"]["last_error"]["code"], "stuck_missing_task")
        self.assertEqual(dead["updated"], now)
        stalled = plan["stuck"][1]["rec"]
        self.assertEqual(stalled["meta"]["last_error"]["code"], "stuck_stalled")
        self.assertEqual(stalled["meta"]["last_error"]["error"], "卡死复位提示")
        # 关开关：一律保留不复位
        off = sess_run.stuck_plan({"rows": rows, "active": [], "now": now,
                                   "enabled": False, "idle_seconds": 30 * 60,
                                   "stale_text": "x"})
        self.assertEqual(off["stuck"], [])
        self.assertEqual(len(off["keep"]), 3)
        # 不设停滞阈值：在途会话不按 stalled 复位，仅任务丢失的复位
        nolimit = sess_run.stuck_plan({"rows": rows, "active": ["stalled", "live"], "now": now,
                                        "enabled": True, "idle_seconds": 0,
                                        "stale_text": "x"})
        self.assertEqual([i["id"] for i in nolimit["stuck"]], ["dead"])
        self.assertEqual(nolimit["keep"], ["stalled", "live"])

    def test_active_same_role_idempotent_dedupe(self):
        """同工单同岗在途查重：只并在途（queued/running/stalled），排除空闲/终态/异岗异单。"""
        records = [
            {"id": "role-1", "ticket": "T-1", "role": "developer", "status": "running"},
            {"id": "role-2", "ticket": "T-1", "role": "developer", "status": "idle"},
            {"id": "role-3", "ticket": "T-1", "role": "designer", "status": "running"},
            {"id": "role-4", "ticket": "T-2", "role": "developer", "status": "queued"},
            {"id": "role-5", "ticket": "T-1", "role": "developer", "status": "stalled"},
        ]
        dup = sess_run.active_same_role({"ticket": "T-1", "role": "developer", "records": records})
        self.assertEqual([r["id"] for r in dup["items"]], ["role-1", "role-5"])
        # 异岗：designer 的在途会话不进 developer 结果；独立查 designer 命中自身
        idle = sess_run.active_same_role({"ticket": "T-1", "role": "designer", "records": records})
        self.assertEqual([r["id"] for r in idle["items"]], ["role-3"])
        # ticket / role 任一为空不并线，避免误合
        self.assertEqual(
            sess_run.active_same_role({"ticket": "", "role": "developer", "records": records})["items"], [])
        self.assertEqual(
            sess_run.active_same_role({"ticket": "T-1", "role": "", "records": records})["items"], [])

    def test_skill_unit_pure_functions(self):
        # install_parts：流程拆不出 → flow=null、skill.flow 留空；岗位/工具带同一 skill 归属
        draft_empty = {"id": "ppt_design_skill",
                       "role": {"cn": "演示文稿设计师", "must_dos": ["出稿"],
                                "forbidden": ["不改码"], "tools": ["artifact_read"]},
                       "flow": {"checks": [], "nodes": [], "edges": []},
                       "tools": [{"name": "ppt_render", "desc": "渲染", "params": [],
                                  "deps": {"pip": ["python-pptx"]}}]}
        out = decompose_pure.install_parts(
            {"draft": draft_empty, "meta": {"id": "ppt_design_skill", "doc": "做PPT", "version": "v1"},
             "source": "github:x", "now": "t1"})
        self.assertNotIn("flow", out)
        self.assertEqual(out["skill"]["status"], "enabled")
        self.assertEqual(out["role"]["skill"], "ppt_design_skill")
        self.assertEqual(out["tools"][0]["skill"], "ppt_design_skill")
        self.assertIn("artifact_read", out["role"]["tools"])
        self.assertIn("ppt_render", out["role"]["tools"])
        # 带检查项与状态节点 → 直接成形在岗位记录里，不再另起流程实体
        draft_flow = dict(draft_empty)
        draft_flow["flow"] = {"checks": [{"kind": "file", "paths": ["docs/a.md"]}],
                              "nodes": [{"id": "n1", "cn": "出稿"}], "edges": []}
        out2 = decompose_pure.install_parts(
            {"draft": draft_flow, "meta": {"id": "ppt_design_skill"}, "now": "t2"})
        self.assertEqual(out2["role"]["checks"][0]["kind"], "file")
        self.assertEqual(out2["role"]["kind"], "process")
        self.assertEqual(out2["role"]["nodes"][0]["id"], "n1")
        # 缺标识 → 成形报错，不落有效记录
        bad = decompose_pure.install_parts({"draft": {"role": {}}})
        self.assertFalse(bad["ok"])

    def test_decompose_safe_pkg_validates_name(self):
        # 合法名 / 带版本约束 / 环境标记 → 剥成纯包名；注入字符与路径 → 拒
        self.assertEqual(decompose_pure.safe_pkg("python-pptx")["pkg"], "python-pptx")
        self.assertEqual(decompose_pure.safe_pkg("python-pptx==1.0.0b8")["pkg"],
                         "python-pptx")
        self.assertFalse(decompose_pure.safe_pkg('requests; python_version>"3.8"')["ok"])
        self.assertFalse(decompose_pure.safe_pkg("pptx; rm -rf /")["ok"])
        self.assertFalse(decompose_pure.safe_pkg("foo/bar")["ok"])
        self.assertFalse(decompose_pure.safe_pkg("")["ok"])
        # 工具定义：拉文档、装 pip、跑命令三个拆解期动作
        names = [t["name"] for t in decompose_pure.tool_defs()]
        self.assertEqual(names, ["fetch_url", "pip_install", "shell"])

    def test_decompose_run_reacts_with_restricted_tools(self):
        import json
        draft = {"role": {"cn": "演示师", "must_dos": ["出稿"], "forbidden": [],
                          "tools": []},
                 "flow": {"checks": [], "nodes": [], "edges": []},
                 "new_tools": [{"name": "ppt_render", "desc": "渲染", "params": [],
                                "deps": {"pip": ["python-pptx"]}}]}
        captured = {}

        def fake_react(ctx, payload):
            captured["tools"] = [t["name"] for t in payload.get("tools") or []]
            text = json.dumps(draft, ensure_ascii=False)
            return {"steps": 1, "messages": [{"role": "assistant", "content": text}],
                    "last": {"role": "assistant", "content": text},
                    "cancelled": False, "failed": None}

        original = self.ctx.api.route("react.run")["fn"]
        self.ctx.api.substitute("react.run", fake_react)
        try:
            r = self.ctx.api.call("decompose.run", {
                "skill_md": "---\nname: ppt_x\ndescription: 演示\n---\n正文", "system": ""})
        finally:
            self.ctx.api.substitute("react.run", original)
        self.assertEqual(captured["tools"], ["fetch_url", "pip_install", "shell"])
        self.assertEqual(r["draft"]["id"], "ppt_x")
        self.assertEqual([t["name"] for t in r["draft"]["tools"]], ["ppt_render"])
        # 工具已注册；fetch_url/pip_install 是拆解专用不进普通名单，shell 已提升为内置
        for tn in ("fetch_url", "pip_install", "shell"):
            self.assertTrue(self.ctx.tools.has(tn))
        listed = {t["name"] for t in self.ctx.tools.list_tools()}
        self.assertNotIn("fetch_url", listed)
        self.assertNotIn("pip_install", listed)
        self.assertIn("shell", listed)

    def test_decompose_install_effects_only_on_valid_parts(self):
        draft = {"id": "ppt_x",
                 "role": {"cn": "演示师", "must_dos": ["出稿"], "forbidden": [],
                          "tools": []},
                 "flow": {"checks": [], "nodes": [], "edges": []},
                 "tools": [{"name": "ppt_render", "desc": "渲染", "params": [],
                            "deps": {"pip": ["python-pptx"]}}]}
        parts = decompose_pure.install_parts(
            {"draft": draft, "meta": {"id": "ppt_x", "doc": "演示"}, "now": "t1"})
        eff = decompose_pure.install_effects(
            {"parts": parts, "roles": {}, "flows": {}, "tools": {}, "skills": {}})
        self.assertTrue(eff["ok"])
        paths = [e["path"] for e in eff["effects"]]
        self.assertIn("roles.yaml", paths)
        self.assertIn("tools.yaml", paths)
        self.assertIn("skills.yaml", paths)
        self.assertNotIn("flows.yaml", paths, "流程拆不出不写 flows.yaml")
        # 无效产物（缺 skill）→ 空 effects，不落盘
        bad = decompose_pure.install_effects({"parts": {"role": {}}})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["effects"], [])

    def test_decompose_install_route_skips_write_on_invalid(self):
        r = self.ctx.api.call("decompose.install",
                              {"draft": None, "meta": {}, "source": "", "now": "t"})
        self.assertFalse(r["ok"])
        self.assertEqual(r["effects"], [])

    def test_decompose_install_reports_upstream_failure(self):
        """模型没交答复时，需求回上游错误码，不许误报成"缺少标识 id"。"""
        def dead_react(ctx, payload):
            return {"steps": 0, "messages": [], "last": {},
                    "failed": {"ok": False, "code": "no_key"}}

        original = self.ctx.api.route("react.run")["fn"]
        self.ctx.api.substitute("react.run", dead_react)
        try:
            r = self._run("decompose-install", {
                "skill_md": "---\nname: weekly_x\ndescription: 周报\n---\n正文",
                "source": "weekly_x"})
        finally:
            self.ctx.api.substitute("react.run", original)
        self.assertFalse(r["ok"])
        res = r["result"]
        self.assertFalse(res["ok"])
        self.assertEqual(res["code"], "no_answer")
        self.assertNotIn("标识", res["error"])

    def test_decompose_install_end_to_end_writes_library(self):
        """真链路：包正文 → 模型拆解 JSON → 四库合并 → Skill 单元落盘可列。"""
        import json
        draft = {"role": {"cn": "周报汇总员", "must_dos": ["读工单"], "forbidden": [],
                          "tools": ["tickets-list"]},
                 "flow": {"checks": ["四节齐全"], "nodes": [], "edges": []},
                 "new_tools": [{"name": "weekly_render", "desc": "渲染周报",
                                "params": [], "deps": {"pip": [], "scripts": []}}]}

        def fake_react(ctx, payload):
            text = json.dumps(draft, ensure_ascii=False)
            return {"steps": 1, "messages": [{"role": "assistant", "content": text}],
                    "last": {"role": "assistant", "content": text},
                    "cancelled": False, "failed": None}

        lib = (("agent/library", "skills.yaml"), ("agent/library", "roles.yaml"),
               ("agent/library", "flows.yaml"), ("agent_common/tools", "tools.yaml"))
        before = {(m, p): self.ctx.api.call("store.read", {"module": m, "path": p}).get("value")
                  for m, p in lib}

        original = self.ctx.api.route("react.run")["fn"]
        self.ctx.api.substitute("react.run", fake_react)
        try:
            r = self._run("decompose-install", {
                "skill_md": "---\nname: weekly_review\ndescription: 周报\n---\n正文",
                "source": "weekly_review"})
            self.assertTrue(r["ok"], r)
            skills = self.ctx.api.call("store.read", {"module": "agent/library",
                                                      "path": "skills.yaml"}).get("value") or {}
            self.assertIn("weekly_review", skills)
            roles = self.ctx.api.call("store.read", {"module": "agent/library",
                                                     "path": "roles.yaml"}).get("value") or {}
            self.assertTrue(any((v or {}).get("skill") == "weekly_review" for v in roles.values()))
        finally:
            self.ctx.api.substitute("react.run", original)
            for (m, p), val in before.items():  # 新增记录回滚，避免污染后续用例
                self.ctx.api.call("store.write", {"module": m, "path": p,
                                                  "value": {} if val is None else val})


        # skills_listp：关联岗位中文名、流程在库与否、工具名、启停文本
        skills = {"s1": {"id": "s1", "cn": "PPT师", "status": "enabled", "role": "r1",
                         "flow": "f1", "tools": ["t1"], "builtin": False},
                  "s2": {"id": "s2", "cn": "生图师", "status": "disabled", "role": "r2",
                         "flow": "", "tools": ["t2"], "builtin": False}}
        roles = {"r1": {"id": "r1", "cn": "PPT师", "skill": "s1",
                        "states": [{"id": "a", "next": []}]},
                 "r2": {"id": "r2", "cn": "生图师", "skill": "s2", "states": []}}
        tools = {"t1": {"name": "t1", "skill": "s1"}, "t2": {"name": "t2", "skill": "s2"}}
        listed = lib_pure.skills_listp({"skills": skills, "roles": roles,
                                        "tools": tools})["items"]
        row1 = next(x for x in listed if x["id"] == "s1")
        row2 = next(x for x in listed if x["id"] == "s2")
        self.assertEqual(row1["role_cn"], "PPT师")
        self.assertTrue(row1["has_flow"])
        self.assertEqual(row1["status"], "enabled")
        self.assertEqual(row1["tools"], "t1")
        self.assertFalse(row2["has_flow"])
        self.assertEqual(row2["status"], "disabled")

        # disabled_p：只成形已禁用标识清单
        self.assertEqual(lib_pure.disabled_p({"skills": skills})["ids"], ["s2"])

        # 岗位清单摘除禁用 Skill 的岗位；seed 为空时不含内置条目
        pos = lib_pure.positionsp({"seed": {}, "user": roles, "skills": skills})["items"]
        self.assertIn("r1", [p["id"] for p in pos])
        self.assertNotIn("r2", [p["id"] for p in pos])

        # skill_statusp：翻转状态；内置受保护
        on = lib_pure.skill_statusp({"id": "s1", "record": skills["s1"],
                                     "status": "disabled", "now": "t3"})
        self.assertEqual(on["status"], "disabled")
        self.assertEqual(on["updated"], "t3")
        prot = lib_pure.skill_statusp({"id": "b", "record": {"builtin": True},
                                       "status": "disabled", "now": "t"})
        self.assertFalse(prot["ok"])
        self.assertEqual(prot["status"], 403)

        # skill_uninstallp：级联删岗位/流程/工具/Skill；内置受保护
        removed = lib_pure.skill_uninstallp(
            {"id": "s1", "skills": dict(skills), "roles": dict(roles),
             "flows": {}, "tools": dict(tools)})
        self.assertNotIn("s1", removed["skills"])
        self.assertNotIn("r1", removed["roles"])
        self.assertNotIn("f1", removed["flows"])
        self.assertNotIn("t1", removed["tools"])
        self.assertIn("s2", removed["skills"])
        prot_un = lib_pure.skill_uninstallp(
            {"id": "b", "skills": {"b": {"builtin": True}}, "roles": {}, "flows": {}, "tools": {}})
        self.assertFalse(prot_un["ok"])
        self.assertEqual(prot_un["status"], 403)

        # 工具合并：归属禁用 Skill 的外部工具不进清单；清单行带 skill 归属
        merged = tools_pure.merge({"builtin": [], "external": tools, "disabled": ["s2"]})
        self.assertEqual([t["name"] for t in merged["items"]], ["t1"])
        listing = tools_pure.listing({"tools": merged["items"], "snapshot": {}})["items"]
        self.assertEqual(listing[0]["skill"], "s1")

    def test_project_override_pure_parts_and_toggle(self):
        """覆盖层纯函数：缺省五类空清单；禁用加入、启用移出、去重保序；非法类型/标识返错误形状。"""
        empty = projects_pure.override_parts({"rec": {}})
        self.assertEqual(empty, {"roles": [], "flows": [], "skills": [], "tools": [], "states": []})
        rec = {"id": "p1", "overrides": {"roles": [" dev ", "dev"], "tools": ["t1"]}}
        parts = projects_pure.override_parts({"rec": rec})
        self.assertEqual(parts["roles"], ["dev"])
        self.assertEqual(parts["tools"], ["t1"])

        off = projects_pure.toggle_override({"rec": rec, "kind": "roles",
                                            "id": "qa", "enabled": False, "now": "t1"})
        self.assertEqual(off["overrides"]["roles"], ["dev", "qa"])
        on = projects_pure.toggle_override({"rec": off, "kind": "roles",
                                           "id": "dev", "enabled": True, "now": "t2"})
        self.assertEqual(on["overrides"]["roles"], ["qa"])
        # 状态节点覆盖：禁用状态入清单、启用移出，与岗位/工具同构
        st_off = projects_pure.toggle_override({"rec": rec, "kind": "states",
                                               "id": "verify", "enabled": False, "now": "t1"})
        self.assertEqual(st_off["overrides"]["states"], ["verify"])
        st_on = projects_pure.toggle_override({"rec": st_off, "kind": "states",
                                              "id": "verify", "enabled": True, "now": "t2"})
        self.assertEqual(st_on["overrides"]["states"], [])

        bad_kind = projects_pure.toggle_override({"rec": {}, "kind": "billing",
                                                  "id": "x", "enabled": False})
        self.assertFalse(bad_kind["ok"])
        missing_id = projects_pure.toggle_override({"rec": {}, "kind": "roles",
                                                    "id": "  ", "enabled": False})
        self.assertFalse(missing_id["ok"])

    def test_project_screen_filters_non_record_files(self):
        """列表/分级树：messages.yaml 这类无档案 id 的文案模板 dict 不渲染成空壳项目。"""
        rows = [{"id": "p1", "name": "项目一", "created": "t1"},
                {"missing": "项目不存在: {id}", "conflict": "项目已存在: {id}"},
                None]
        items = projects_pure.screen({"rows": rows})["items"]
        self.assertEqual([x["id"] for x in items], ["p1"])

        tree = projects_pure.tree({"projects": rows, "tickets": []})["items"]
        self.assertEqual([x["project"]["id"] for x in tree], ["p1"])

    def test_flow_plan_effects(self):
        rec = {"id": "role-1", "kind": "role", "role": "developer",
               "ticket": "T-1", "project": "p1", "meta": {"stage": "s"}}
        gap = [{"path": "docs/a.md"}]
        repush = sess_run.flow_plan({
            "rec": rec, "review": {"verdict": "repush", "missing": gap, "retries": 1},
            "ticket": "T-1", "repush_text": "补缺口", "retrospect_text": "", "exhausted_text": ""})
        kinds = [e["kind"] for e in repush["effects"]]
        self.assertIn("write", kinds)
        self.assertIn("dispatch", kinds)
        self.assertEqual(repush["rec"]["meta"]["retries"], 1)
        passed = sess_run.flow_plan({
            "rec": rec, "review": {"verdict": "pass", "missing": [], "retries": 1},
            "ticket": "T-1", "repush_text": "", "retrospect_text": "复盘", "exhausted_text": "",
            "retrospect_enabled": True})
        self.assertIn("dispatch", [e["kind"] for e in passed["effects"]])
        self.assertTrue(passed["rec"]["meta"]["retrospected"])
        # 已复盘过一轮：不再重复触发复盘，避免闭环空转
        again = sess_run.flow_plan({
            "rec": passed["rec"], "review": {"verdict": "pass", "missing": [], "retries": 1},
            "ticket": "T-1", "repush_text": "", "retrospect_text": "复盘", "exhausted_text": "",
            "retrospect_enabled": True})
        self.assertNotIn("dispatch", [e["kind"] for e in again["effects"]])
        # 复盘开关关闭：达标也不注入复盘提示、不再驱动复盘轮，只落盘
        off = sess_run.flow_plan({
            "rec": rec, "review": {"verdict": "pass", "missing": [], "retries": 1},
            "ticket": "T-1", "repush_text": "", "retrospect_text": "复盘", "exhausted_text": "",
            "retrospect_enabled": False})
        self.assertNotIn("dispatch", [e["kind"] for e in off["effects"]])
        self.assertFalse(off["rec"]["meta"].get("retrospected"))
        # 工单未显式设置时回退全局默认；默认关闭同样不复盘
        default_off = sess_run.flow_plan({
            "rec": rec, "review": {"verdict": "pass", "missing": [], "retries": 1},
            "ticket": "T-1", "repush_text": "", "retrospect_text": "复盘", "exhausted_text": "",
            "retrospect_default": False})
        self.assertNotIn("dispatch", [e["kind"] for e in default_off["effects"]])
        exhausted = sess_run.flow_plan({
            "rec": rec, "review": {"verdict": "exhausted", "missing": gap, "retries": 2},
            "ticket": "T-1", "repush_text": "", "retrospect_text": "", "exhausted_text": "卡点"})
        kinds = [e["kind"] for e in exhausted["effects"]]
        self.assertIn("demand", kinds)
        self.assertNotIn("dispatch", kinds)
        # 会话标识缺失：不写盘、不再驱动，避免落出 sessions/None.yaml 孤儿
        orphan = sess_run.flow_plan({
            "rec": {"id": "", "meta": {}}, "review": {"verdict": "pass"},
            "ticket": "T-1", "repush_text": "", "retrospect_text": "复盘", "exhausted_text": ""})
        self.assertEqual(orphan["effects"], [])

    def test_flow_plan_awaiting_user_skips_review_loop(self):
        """对话型会话仅读知识后向用户提问、无产物/编排动作：判等待用户，只落盘不回催不复盘。"""
        waiting_msgs = [
            {"role": "system", "content": "人设"},
            {"role": "user", "content": "开工"},
            {"role": "assistant", "tool_calls": [{"function": {"name": "knowledge_search"}}],
             "content": "先查知识"},
            {"role": "tool", "name": "knowledge_search", "content": '{"items": []}'},
            {"role": "assistant", "content": "需求信息不足，请补充被测对象与验收标准。"},
        ]
        rec = {"id": "ch-1", "kind": "channel", "role": "", "ticket": "T-1",
               "meta": {}, "messages": waiting_msgs}
        plan = sess_run.flow_plan({
            "rec": rec, "review": {"verdict": "pass", "missing": [], "retries": 0},
            "ticket": "T-1", "repush_text": "", "retrospect_text": "复盘", "exhausted_text": ""})
        self.assertEqual(plan["verdict"], "waiting")
        kinds = [e["kind"] for e in plan["effects"]]
        self.assertEqual(kinds, ["write"])
        self.assertNotIn("dispatch", kinds)
        self.assertFalse(plan["rec"]["meta"].get("retrospected"))

    def test_flow_plan_auto_session_not_waiting(self):
        """后台自动会话（pm/role）不设等待闸门：读类工具后陈述也按终态判定进入闭环。"""
        auto_msgs = [
            {"role": "system", "content": "人设"},
            {"role": "user", "content": "工单任务"},
            {"role": "assistant", "tool_calls": [{"function": {"name": "ticket_read_doc"}}],
             "content": "先读工单"},
            {"role": "tool", "name": "ticket_read_doc", "content": '{"ok": true}'},
            {"role": "assistant", "content": "需求要点已梳理，进入编排与分派。"},
        ]
        rec = {"id": "pm-1", "kind": "pm", "role": "pm", "ticket": "T-1",
               "meta": {"stage": "b"}, "messages": auto_msgs}
        plan = sess_run.flow_plan({
            "rec": rec, "review": {"verdict": "repush", "missing": [{"kind": "stage"}],
                                   "retries": 1},
            "ticket": "T-1", "repush_text": "回催", "retrospect_text": "复盘",
            "exhausted_text": "卡点"})
        self.assertNotEqual(plan["verdict"], "waiting")
        self.assertIn("dispatch", [e["kind"] for e in plan["effects"]])

    def test_flow_plan_delivered_round_not_waiting(self):
        """本轮有写产物工具调用：不算等待，正常进入评审闭环。"""
        done_msgs = [
            {"role": "system", "content": "人设"},
            {"role": "user", "content": "开工"},
            {"role": "assistant", "tool_calls": [{"function": {"name": "artifact_write"}}],
             "content": "写计划"},
            {"role": "tool", "name": "artifact_write", "content": '{"written": true}'},
            {"role": "assistant", "content": "计划已落盘。"},
        ]
        rec = {"id": "pm-1", "kind": "pm", "role": "", "ticket": "T-1",
               "meta": {"stage": "s"}, "messages": done_msgs}
        plan = sess_run.flow_plan({
            "rec": rec, "review": {"verdict": "pass", "missing": [], "retries": 0},
            "ticket": "T-1", "repush_text": "", "retrospect_text": "复盘", "exhausted_text": "",
            "retrospect_enabled": True})
        self.assertNotEqual(plan["verdict"], "waiting")
        self.assertIn("dispatch", [e["kind"] for e in plan["effects"]])

    def test_flow_plan_stage_unset_no_dispatch_but_evidence(self):
        """缺 stage 时不再自动拉起下一轮，但开发证据仍由机器生成。"""
        rec = {"id": "role-9", "kind": "role", "role": "developer",
               "ticket": "T-9", "project": "p1",
               "meta": {"stage": "", "stage_alert": {"code": "stage_unset"}},
               "messages": [
                   {"role": "user", "content": "实现功能"},
                   {"role": "assistant", "tool_calls": [{"function": {
                       "name": "shell", "arguments": "{\"cmd\": \"pytest\"}"}}], "content": ""},
                   {"role": "tool", "content": "{\"ok\": true}"},
                   {"role": "assistant", "content": "已实现并跑过测试。"}]}
        plan = sess_run.flow_plan({
            "rec": rec, "review": {"verdict": "repush", "missing": [{"kind": "stage"}],
                                   "retries": 1}, "ticket": "T-9",
            "repush_text": "回催", "retrospect_text": "复盘", "exhausted_text": "卡点"})
        kinds = [e["kind"] for e in plan["effects"]]
        self.assertNotIn("dispatch", kinds)
        ev = [e for e in plan["effects"] if e["kind"] == "write_workspace_text"]
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["path"], "docs/dev-report.md")
        self.assertEqual(ev[0]["ticket"], "T-9")
        self.assertIn("pytest", ev[0]["text"])
        self.assertIn("已实现并跑过测试", ev[0]["text"])

    def test_react_schema_normalizes_list_to_array(self):
        """内部 list 类型要归一为模型侧 JSON Schema 的 array，并带 items。"""
        sch = react_pure.schema({"name": "ticket_split", "desc": "拆单",
                                 "tool": [{"name": "children", "type": "list",
                                           "desc": "子任务清单", "required": True},
                                          {"name": "force", "type": "boolean",
                                           "desc": "强制", "required": False}]})
        props = sch["function"]["parameters"]["properties"]
        self.assertEqual(props["children"]["type"], "array")
        self.assertEqual(props["children"]["items"], {"type": "object"})
        self.assertEqual(props["force"]["type"], "boolean")
        self.assertEqual(sch["function"]["parameters"]["required"], ["children"])

    def test_react_result_carries_failure(self):
        """后端未答复的原因要随结果透出，不能在循环里丢掉。"""
        res = react_pure.result({"messages": [{"role": "user", "content": "x"}],
                                  "steps": 0, "cancelled": False,
                                  "failed": {"code": "net_error", "error": "连不上"}})
        self.assertEqual(res["failed"]["code"], "net_error")
        self.assertFalse(res["cancelled"])

    def test_finish_persists_session_patch_todos(self):
        """todo 只活在轮内快照上：收尾必须把清单写回会话，否则下一轮门禁永远缺 todo。"""
        rec = {"id": "s-1", "messages": [], "meta": {"stage": "a"}}
        done = sess_run.finish({"rec": rec, "out": {"messages": [], "steps": 1,
                                 "todos": [{"id": "1", "text": "x"}]},
                                "latest": {}, "now": 1, "result_chars": 0})
        self.assertEqual(done["todos"], [{"id": "1", "text": "x"}])

    def test_finish_persists_stage_actions(self):
        """动作账本必须随收尾落盘，否则下一轮 required_tools 查不到本阶段证据。"""
        rec = {"id": "s-1", "messages": [], "meta": {"stage": "req.close"}}
        done = sess_run.finish({"rec": rec, "out": {"messages": [], "steps": 1,
                                 "stage": "req.close",
                                 "stage_actions": ["ticket_close"]},
                                "latest": {}, "now": 1, "result_chars": 0})
        self.assertEqual(done["meta"]["stage_actions"], ["ticket_close"])

    def test_finish_clears_stage_actions_when_stage_changes(self):
        """换阶段即清零；旧阶段的工具成功不能冒充新阶段证据。"""
        rec = {"id": "s-1", "messages": [],
               "meta": {"stage": "req.knowledge", "stage_actions": ["artifact_write"]}}
        done = sess_run.finish({"rec": rec, "out": {"messages": [], "steps": 1,
                                 "stage": "req.close",
                                 "stage_actions": ["artifact_write"]},
                                "latest": {}, "now": 1, "result_chars": 0})
        self.assertEqual(done["meta"]["stage"], "req.close")
        self.assertEqual(done["meta"]["stage_actions"], [])

    def test_session_recall_reads_raw_messages_after_compression(self):
        """压缩只裁推理视图：回溯工具必须能从原始 messages 按关键词取回细节与序号。"""
        session = {"id": "pm-9", "messages": [
            {"role": "user", "content": "【埋点 #01】编号=PLUM-4417；数值=8841"},
            {"role": "assistant", "content": "确认"},
            {"role": "user", "content": "【埋点 #02】编号=BIRCH-2093；数值=2917"},
        ]}
        got = sess_mod._tool_session_recall(None, {"query": "PLUM-4417"}, session)
        self.assertTrue(got["ok"])
        self.assertEqual(got["total"], 1)
        self.assertEqual(got["matches"][0]["index"], 1)
        self.assertIn("8841", got["matches"][0]["content"])
        many = sess_mod._tool_session_recall(None, {"query": "埋点", "limit": 1}, session)
        self.assertEqual(many["total"], 2)
        self.assertTrue(many["truncated"])
        miss = sess_mod._tool_session_recall(None, {"query": "不存在的编号"}, session)
        self.assertEqual(miss["total"], 0)
        bad = sess_mod._tool_session_recall(None, {"query": ""}, session)
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "query_required")
        none = sess_mod._tool_session_recall(None, None, None)
        self.assertEqual(none["code"], "query_required")
        # 命中片段窗口 + 总预算 + 工具调用参数检索：长会话只回有效证据，不把执行上下文撑爆
        long_msgs = [
            {"role": "user", "content": "A" * 500 + "NEEDLE" + "B" * 100,
             "tool_calls": [{"name": "todo", "args": {"q": "NEEDLE"}}]},
            {"role": "assistant", "content": "NEEDLE" + "C" * 100},
            {"role": "tool", "content": "D" * 500 + "NEEDLE"},
        ] + [{"role": "user", "content": "E" * 500 + "NEEDLE" + "F" * 100}
             for _ in range(22)]
        capped = sess_mod._tool_session_recall(
            None, {"query": "NEEDLE", "limit": "bad"}, {"id": "pm-9", "messages": long_msgs})
        self.assertTrue(capped["ok"])
        self.assertEqual(capped["total"], 25)
        self.assertTrue(capped["truncated"])
        self.assertLess(len(capped["matches"]), 15)
        self.assertTrue(all("NEEDLE" in m["content"] for m in capped["matches"]))
        self.assertNotIn("tool_calls", capped["matches"][0])
        budgeted = sess_mod._tool_session_recall(
            None, {"query": "NEEDLE", "limit": 20}, {"id": "pm-9", "messages": long_msgs})
        self.assertTrue(budgeted["truncated"])
        self.assertGreater(len(budgeted["matches"]), len(capped["matches"]))
        tail = sess_mod._tool_session_recall(
            None, {"query": "NEEDLE"},
            {"id": "pm-9", "messages": [{"content": "A" * 500 + "NEEDLE" + "B" * 500}]})
        self.assertTrue(tail["matches"][0]["content"].endswith("..."))

    def test_finish_records_and_clears_last_error(self):
        """失败原因落进会话 meta；下一轮成功后清除上一次的错误痕迹。"""
        rec = {"id": "pm-1", "meta": {}}
        failed_out = {"messages": [], "steps": 0, "last": None, "cancelled": False,
                      "failed": {"code": "llm_error", "error": "余额不足"}}
        done = sess_run.finish({"rec": rec, "out": failed_out, "latest": {}, "now": 1,
                                "result_chars": 500})
        self.assertEqual(done["meta"]["last_error"]["error"], "余额不足")
        self.assertTrue(done["result"].get("failed"))
        ok_out = {"messages": [{"role": "assistant", "content": "好"}], "steps": 1,
                  "last": {"content": "好"}, "cancelled": False, "failed": None}
        cleared = sess_run.finish({"rec": done, "out": ok_out, "latest": {}, "now": 2,
                                   "result_chars": 500})
        self.assertNotIn("last_error", cleared["meta"])

    def test_finish_does_not_duplicate_checkpointed_run_messages(self):
        """轮内检查点已把本轮消息写进 latest，收尾不能把同一批消息再拼一遍。

        这是线上一次工具调用出现两张卡（“执行中” + “结果”）的根因：同一轮 assistant/tool
        往返在会话里存了两份，前端按 tool_call_id 配对时第一份永远等不到结果。
        """
        base = [{"role": "user", "content": "开始"}]
        run = [{"role": "assistant", "content": "", "at": 10,
                "tool_calls": [{"id": "call_1", "function": {"name": "artifact_write"}}]},
               {"role": "tool", "content": "已落盘", "at": 11, "tool_call_id": "call_1"}]
        rec = {"id": "role-1", "messages": base}
        out = {"messages": base + run, "steps": 2, "last": {"content": ""},
               "cancelled": False, "failed": None}
        latest = {"messages": base + run}
        done = sess_run.finish({"rec": rec, "out": out, "latest": latest, "now": 12,
                                "result_chars": 500})
        self.assertEqual(len(done["messages"]), 3)
        self.assertEqual([m["role"] for m in done["messages"]], ["user", "assistant", "tool"])

    def test_finish_keeps_messages_arrived_during_run(self):
        """运行期间真正新插入的用户消息仍要接在尾部，不能被检查点去重误删。"""
        base = [{"role": "user", "content": "开始"}]
        run = [{"role": "assistant", "content": "处理中", "at": 10}]
        rec = {"id": "role-1", "messages": base}
        out = {"messages": base + run, "steps": 1, "last": {"content": "处理中"},
               "cancelled": False, "failed": None}
        latest = {"messages": base + run + [{"role": "user", "content": "补充一句"}]}
        done = sess_run.finish({"rec": rec, "out": out, "latest": latest, "now": 12,
                                "result_chars": 500})
        self.assertEqual([m.get("content") for m in done["messages"]],
                         ["开始", "处理中", "补充一句"])

    def test_finish_records_stage_and_alert(self):
        """合法跳转落新阶段；非法跳转保留旧阶段并留告警；无校验时按 out.stage 落库。"""
        base_out = {"messages": [], "steps": 1, "last": {"content": "好"},
                    "cancelled": False, "failed": None}
        ok = sess_run.finish({"rec": {"id": "s-1", "meta": {"stage": "a"}},
                              "out": dict(base_out, stage="b"),
                              "stage_check": {"ok": True, "code": "ok", "stage": "b"},
                              "latest": {}, "now": 1, "result_chars": 500})
        self.assertEqual(ok["meta"]["stage"], "b")
        self.assertNotIn("stage_alert", ok["meta"])
        bad = sess_run.finish({"rec": {"id": "s-1", "meta": {"stage": "a"}},
                               "out": dict(base_out, stage="c"),
                               "stage_check": {"ok": False, "code": "illegal_edge", "stage": "a"},
                               "latest": {}, "now": 2, "result_chars": 500})
        self.assertEqual(bad["meta"]["stage"], "a")
        self.assertEqual(bad["meta"]["stage_alert"]["code"], "illegal_edge")
        self.assertEqual(bad["meta"]["stage_alert"]["nxt"], "c")
        plain = sess_run.finish({"rec": {"id": "s-1", "meta": {}},
                                 "out": dict(base_out, stage="a"),
                                 "latest": {}, "now": 3, "result_chars": 500})
        self.assertEqual(plain["meta"]["stage"], "a")
        closed = sess_run.finish({
            "rec": {"id": "pm-1", "meta": {"stage": "req.intake",
                    "machine": {"terminals": ["req.close"]},
                    "active": ["req.intake"], "stage_alert": {"code": "x"}}},
            "out": dict(base_out, stage=""),
            "stage_check": {"ok": True, "code": "unset", "stage": "req.intake",
                            "active": ["req.intake"]},
            "ticket_status": "closed",
            "latest": {}, "now": 4, "result_chars": 500})
        self.assertEqual(closed["meta"]["stage"], "req.close")
        self.assertEqual(closed["meta"]["active"], ["req.close"])
        self.assertNotIn("stage_alert", closed["meta"])

    def test_thread_exposes_session_meta(self):
        """线程视图要露出主会话 meta，界面才能判断 PM 有无卡点。"""
        thread = {"id": "pm-2", "name": "pm", "status": "idle",
                  "role": "", "updated": 1, "meta": {"tools": []}, "messages": []}
        out = ticket_pure.threadp({"ticket": {"id": "T-1", "roles": []}, "thread": thread})
        self.assertEqual(out["thread"]["meta"], {"tools": []})

    def test_thread_read_budget_trims_long_history(self):
        """700+ 条线程不能整份回前端：默认限额保留首 3 条 + 最近上下文，并如实报 omitted。"""
        thread = {"id": "pm-1", "name": "pm", "status": "idle", "role": "", "created": 1,
                  "updated": 2, "meta": {},
                  "messages": [{"role": "assistant", "content": str(i)} for i in range(250)]}
        out = ticket_pure.threadp({"ticket": {"id": "T-1", "roles": []}, "thread": thread,
                                   "limit": 10})
        msgs = out["thread"]["messages"]
        self.assertEqual(len(msgs), 10)
        self.assertEqual(out["thread"]["total"], 250)
        self.assertEqual(out["thread"]["omitted"], 240)
        self.assertEqual([m["content"] for m in msgs[:3]], ["0", "1", "2"])
        self.assertEqual([m["content"] for m in msgs[-1:]], ["249"])

    def test_thread_messages_carry_at(self):
        """群聊按时间穿插表征：历史消息缺时间戳时用会话起始时刻补，且同会话单调递增。"""
        ticket = {"id": "T-1", "roles": [{"session": "role-1", "role": "developer"}],
                  "transcript": {}}
        thread = {"id": "pm-1", "name": "pm", "status": "idle", "role": "", "created": 100,
                  "updated": 200, "meta": {}, "messages": [{"role": "user", "content": "a"},
                                                            {"role": "assistant", "content": "b"}]}
        live = [{"id": "role-1", "role": "developer", "status": "busy", "created": 150,
                 "messages": [{"role": "assistant", "content": "c"},
                              {"role": "assistant", "content": "d", "at": 190}]}]
        out = ticket_pure.threadp({"ticket": ticket, "thread": thread, "role_threads": live})
        ats = [m.get("at") for m in out["thread"]["messages"]]
        self.assertTrue(all(isinstance(a, (int, float)) for a in ats), ats)
        pm_ats = [m["at"] for m in out["thread"]["messages"] if m["session"] == "pm-1"]
        self.assertEqual(pm_ats, sorted(pm_ats))
        role_ats = [m["at"] for m in out["thread"]["messages"] if m["session"] == "role-1"]
        self.assertEqual(role_ats, sorted(role_ats))
        self.assertEqual(role_ats[-1], 190)

    def test_thread_members_carry_task(self):
        """成员卡要展示职责，members 必须自带 task，前端不得回查 roles 补字段。"""
        ticket = {"id": "T-1", "goal": "把需求做完",
                  "roles": [{"session": "role-1", "role": "developer",
                             "display": "探针", "task": "任务 x"}],
                  "transcript": {}}
        thread = {"id": "pm-1", "name": "pm-t-1", "status": "idle",
                  "role": "", "updated": 1, "meta": {"tools": []}, "messages": []}
        out = ticket_pure.threadp({"ticket": ticket, "thread": thread})
        by_sid = {m["session"]: m for m in out["members"]}
        self.assertEqual(by_sid["pm-1"]["task"], "把需求做完")
        self.assertEqual(by_sid["role-1"]["task"], "任务 x")

    def test_spawn_refuses_role_disabled_by_project(self):
        """项目里禁用岗位必须联动到派单：禁掉的岗位不能再被拉起，且拒绝原因要显形。

        走需求入口而不是直连能力：项目档案由编排层读出并作为 project_overrides 传给能力，
        sessions 不自己碰 projects 目录；引擎把失败那一步（sessions.spawn）连带 ApiError 文案带出来。
        """
        self.ctx.api.call("store.write", {"module": "agent/projects", "path": "p-demo.yaml",
            "value": {"id": "p-demo", "name": "p-demo",
                      "overrides": {"roles": ["developer"]}}}, caller=None)
        res = self.ctx.api.call("demand_engine.run", {"id": "session-spawn", "input": {
            "kind": "role", "role": "developer", "project": "p-demo",
            "ticket": "T-x", "name": "x"}}, caller=None)
        self.assertFalse(res.get("ok"))
        failed = res.get("failed") or {}
        self.assertEqual(failed.get("call"), "sessions.spawn")
        self.assertIn("已被禁用", failed.get("error", ""))
        self.assertIn("p-demo", failed.get("error", ""))
        self.ctx.api.call("store.remove", {"module": "agent/projects",
            "path": "p-demo.yaml"}, caller=None)

    def test_thread_carries_wire_brief_and_wire_at_reads_raw(self):
        """报文原文不再随群聊流下发：视图只带摘要与序位，原文按需回读同一条消息。"""
        from ai_new.modules.agent.tickets.private import _pure as ticket_pure
        from ai_new.modules.agent.sessions.private import _pure as session_pure
        raw = {"url": "http://x/v1/chat/completions", "model": "m", "status": 200,
               "stream": True, "request": '{"messages":[]}', "response": "data: {\"a\":1}"}
        stamped = ticket_pure._stamp([{"role": "assistant", "content": "hi", "wire": raw}],
                                     "s1", "pm", 1.0)
        brief = stamped[0]["wire"]
        self.assertEqual(brief["seq"], 0)
        self.assertEqual(brief["req_len"], len(raw["request"]))
        self.assertNotIn("request", brief)
        got = session_pure.wire_at({"rec": {"id": "s1", "messages": [
            {"role": "assistant", "wire": raw}]}, "seq": 0})
        self.assertTrue(got["ok"])
        self.assertEqual(got["wire"]["request"], raw["request"])
        miss = session_pure.wire_at({"rec": {"id": "s1", "messages": []}, "seq": 0})
        self.assertFalse(miss["ok"])

    def test_react_summarize_falls_back_only_without_model_summary(self):
        """逐轮压缩：模型给了摘要就听模型的；没给（步数耗尽/中断）才由系统按上限补工具往返。"""
        from ai_new.modules.agent_common.react.private import _pure as react_pure
        new = [{"role": "assistant", "tool_calls": [
                    {"function": {"name": "artifact_read", "arguments": "{\"path\":\"docs/a.md\"}"}}]},
               {"role": "tool", "content": "文件正文前 20 字…"}]
        by_model = react_pure.summarize({"summary": "本轮已定稿", "messages": new,
                                         "by_model": True, "chars": 600, "title": "兜底"})
        self.assertEqual(by_model["summary"], "本轮已定稿")
        self.assertFalse(by_model["fallback"])
        fb = react_pure.summarize({"summary": "旧摘要", "messages": new,
                                   "by_model": False, "chars": 600, "title": "兜底"})
        self.assertTrue(fb["fallback"])
        self.assertIn("旧摘要", fb["summary"])
        self.assertIn("artifact_read", fb["summary"])
        self.assertIn("文件正文", fb["summary"])
        capped = react_pure.summarize({"summary": "", "messages": new,
                                       "by_model": False, "chars": 40, "title": "兜底"})
        self.assertLessEqual(len(capped["summary"]), 41)

    def test_llm_wire_masks_secret_and_keeps_raw(self):
        """网络报文要能原样回查：请求体与响应原文保留，密钥类头打码。"""
        from ai_new.modules.agent_common.llm.private import _client as llm_client
        wire = llm_client.wire({"url": "http://x/v1/chat/completions",
            "headers": {"Content-Type": "application/json", "Authorization": "Bearer sk-1",
                        "X-Api-Key": "sk-2"},
            "request": '{"model":"m","messages":[]}',
            "status": 200, "response": 'data: {"choices":[]}', "model": "m", "stream": True})
        self.assertEqual(wire["headers"]["Authorization"], "***")
        self.assertEqual(wire["headers"]["X-Api-Key"], "***")
        self.assertEqual(wire["headers"]["Content-Type"], "application/json")
        self.assertIn('"model"', wire["request"])
        self.assertTrue(wire["response"].startswith("data:"))
        self.assertTrue(wire["stream"])

    def test_todo_ops_crud_and_patch(self):
        """待办是模型自排计划的工具：增删查改都走同一条能力，改过才回会话补丁。"""
        from ai_new.modules.agent.todos.private import _pure as todo_pure
        st = {"todos": []}
        for action, kw in [("add", {"text": "读需求", "status": "doing"}),
                           ("add", {"text": "写代码"})]:
            out = todo_pure.apply_ops({"todos": st["todos"], "limit": 40, "args": dict(action=action, **kw)})
            self.assertTrue(out["ok"])
            st["todos"] = out["todos"]
        self.assertEqual([t["id"] for t in st["todos"]], ["t1", "t2"])
        self.assertEqual(st["todos"][1]["status"], "pending")
        upd = todo_pure.apply_ops({"todos": st["todos"], "limit": 40,
                                   "args": {"action": "update", "id": "t2", "status": "done"}})
        self.assertEqual(upd["counts"], {"total": 2, "pending": 0, "doing": 1, "done": 1})
        gone = todo_pure.apply_ops({"todos": upd["todos"], "limit": 40,
                                    "args": {"action": "remove", "id": "t1"}})
        self.assertEqual([t["id"] for t in gone["todos"]], ["t2"])
        bad = todo_pure.apply_ops({"todos": gone["todos"], "limit": 40,
                                   "args": {"action": "update", "id": "t9", "status": "done"}})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "not_found")
        rep = todo_pure.apply_ops({"todos": gone["todos"], "limit": 40,
                                   "args": {"action": "replace",
                                            "items": [{"text": "甲", "status": "todo"},
                                                      {"text": "乙", "status": "done"}]}})
        self.assertEqual([t["status"] for t in rep["todos"]], ["pending", "done"])
        self.assertEqual(todo_pure.apply_ops({"todos": rep["todos"], "limit": 40,
                                              "args": {"action": "clear"}})["todos"], [])

    def test_todo_apply_declares_session_patch_only_when_changed(self):
        """落盘是会话检查点的事：只有改动才回补丁，查询不产生写盘。"""
        out = self.ctx.api.call("todos.apply", {
            "todos": [{"id": "t1", "text": "甲", "status": "doing"}], "limit": 40,
            "args": {"action": "add", "text": "乙"}}, caller=None)
        self.assertIn("session_patch", out)
        self.assertEqual(len(out["session_patch"]["todos"]), 2)
        ro = self.ctx.api.call("todos.apply", {
            "todos": out["todos"], "args": {"action": "list"}}, caller=None)
        self.assertNotIn("session_patch", ro)

    def test_todos_apply_contract_accepts_tool_args(self):
        """todo-write 传的是 args，不是旧字段 ops；契约必须跟真实入口一致。"""
        self.ctx.api._check("todos.apply", {"args": {"action": "list"}, "todos": []})

    def test_todo_tool_is_demand_bound(self):
        """待办的增删查改必须是工具，且工具只是需求身份，不持有实现、不自己写盘。"""
        item = self.ctx.tools._tools.get("todo")
        self.assertIsNotNone(item)
        self.assertEqual(item["demand"], "todo-write")
        self.assertIsNone(item["fn"])

    def test_stage_tool_whitelists_keep_todo(self):
        """阶段裁剪按状态 tools 白名单走：漏了 todo 就会把待办工具裁掉，数据契约必须齐。"""
        seed = self.ctx.api.call("store.read", {
            "module": "agent/library", "path": "seed.yaml"}, caller=None)["value"]
        misses = []
        for flow in seed.get("flows") or []:
            for stage in flow.get("states") or []:
                names = stage.get("tools")
                if isinstance(names, list) and "todo" not in names:
                    misses.append("%s/%s" % (flow.get("id"), stage.get("id")))
        self.assertEqual(misses, [], "这些状态白名单没有 todo: %s" % misses)

    def test_bind_tools_marks_project_disabled(self):
        """岗位↔流程↔项目工具绑定要能一行摊开：可用数、禁用名与状态链都在行上。"""
        items = [{"id": "developer", "tools": ["artifact_read", "shell", "todo"],
                  "stages": [{"id": "understand", "cn": "研读"},
                             {"id": "implement", "cn": "实现"}]}]
        out = lib_pure.bind_tools({"items": items, "disabled": ["shell"], "kind": "roles"})
        row = out["items"][0]
        self.assertEqual(row["tools_sum"], "2/3")
        self.assertEqual(row["tools_disabled"], ["shell"])
        self.assertEqual(row["stage_text"], "研读 → 实现")

    def test_thread_members_carry_machine(self):
        """状态机可视化要显式看见每个角色在哪个阶段，members 必须带流程链与活跃集合。"""
        ticket = {"id": "T-1", "goal": "把需求做完",
                  "roles": [{"session": "role-1", "role": "developer", "display": "探针"}],
                  "transcript": {}}
        stage = {"id": "implement", "cn": "实现", "desc": "按方案落地",
                 "next": ["verify"], "tools": ["read"], "terminal": False}
        thread = {"id": "pm-1", "name": "pm-t-1", "status": "busy", "role": "",
                  "updated": 1, "meta": {"tools": []}, "messages": [],
                  "flow": {"id": "pm", "cn": "PM 流程"}, "stage": "analyze",
                  "active": ["analyze", "plan"], "stages": [stage]}
        role_threads = [{"id": "role-1", "role": "developer", "name": "探针",
                         "status": "running", "messages": [], "stage": "implement",
                         "active": ["implement"], "stages": [stage]}]
        out = ticket_pure.threadp({"ticket": ticket, "thread": thread,
                                   "role_threads": role_threads})
        by_sid = {m["session"]: m for m in out["members"]}
        pm = by_sid["pm-1"]["machine"]
        self.assertEqual(pm["stage"], "analyze")
        self.assertEqual(pm["active"], ["analyze", "plan"])
        self.assertEqual(pm["flow"]["cn"], "PM 流程")
        role = by_sid["role-1"]["machine"]
        self.assertEqual(role["stage"], "implement")
        self.assertEqual(role["states"][0]["cn"], "实现")
        self.assertNotIn("tools", role["states"][0])
        self.assertNotIn("machine", out["thread"]["meta"])
        self.assertEqual(out["thread"]["machine"]["stage"], "analyze")

    def test_thread_does_not_duplicate_pm_session(self):
        """by_ticket 会把 PM 主会话一并归集；线程视图不得把它当角色二次并入成员与消息流。"""
        intro = "工单 T-1\n\n标题：测试\n\n需求原文：\n\n测试链路是否Ok"
        ticket = {"id": "T-1", "roles": [{"session": "role-1", "role": "developer",
                                          "display": "探针", "task": "任务 x"}],
                  "transcript": {}}
        thread = {"id": "pm-1", "name": "pm-t-1", "status": "running",
                  "role": "", "updated": 1, "meta": {"tools": []},
                  "messages": [{"role": "user", "content": intro}]}
        role_threads = [
            {"id": "pm-1", "role": "", "name": "pm-t-1", "status": "running",
             "messages": [{"role": "user", "content": intro}]},
            {"id": "role-1", "role": "developer", "name": "探针", "status": "busy",
             "messages": [{"role": "user", "content": "角色任务"}]},
        ]
        out = ticket_pure.threadp({"ticket": ticket, "thread": thread,
                                   "role_threads": role_threads})
        pm_members = [m for m in out["members"] if m["session"] == "pm-1"]
        self.assertEqual(len(pm_members), 1)
        self.assertEqual(len(out["members"]), 2)
        self.assertEqual([r["session"] for r in out["roles"]], ["role-1"])
        intros = [m for m in out["thread"]["messages"] if m["content"] == intro]
        self.assertEqual(len(intros), 1)
        self.assertEqual(len(out["thread"]["messages"]), 2)

    def test_auth_verify_session_path_is_guarded_and_expiry_is_enforced(self):
        """会话令牌只走合法字符路径；过期会话拒绝，越界令牌不读盘。"""
        server = self.ctx.cfg["server"]
        old = dict(server.get("auth") or {})
        auth_cfg = self.ctx.cfg.setdefault("auth", {})
        old_paths = auth_cfg.get("paths")
        root = Path(self.tmp.name)
        session_dir = root / "agent/auth" / "sessions"
        session_dir.mkdir(parents=True, exist_ok=True)
        safe = session_dir / "safe-token.yaml"
        safe.write_text(yaml.safe_dump({
            "token": "safe-token", "username": "admin", "expires": 9999999999,
            "ttl": 60}, allow_unicode=True), encoding="utf-8")
        outside = root / "outside.yaml"
        outside.write_text(yaml.safe_dump({
            "token": "../../../outside", "username": "admin",
            "expires": 9999999999}, allow_unicode=True), encoding="utf-8")
        server["auth"] = {"enabled": True, "username": "admin",
                          "password_hash": "h", "salt": "", "ttl": 60}
        try:
            self.assertTrue(self.ctx.api.call(
                "auth.verify", {"token": "safe-token"})["allow"])
            safe.write_text(yaml.safe_dump({
                "token": "safe-token", "username": "admin", "expires": 1,
                "ttl": 60}, allow_unicode=True), encoding="utf-8")
            self.assertFalse(self.ctx.api.call(
                "auth.verify", {"token": "safe-token"})["allow"])
            self.assertFalse(self.ctx.api.call(
                "auth.verify", {"token": "../../../outside"})["allow"])
            # 配置把会话模板写成空：没有路径也要拒绝，不能拿空路径去读
            auth_cfg["paths"] = {"session": ""}
            self.assertFalse(self.ctx.api.call(
                "auth.verify", {"token": "safe-token"})["allow"])
            # 配置被写成越界模板：store.read 的路径守卫抛错，鉴权层按未登录收口
            auth_cfg["paths"] = {"session": "../outside.yaml"}
            self.assertFalse(self.ctx.api.call(
                "auth.verify", {"token": "safe-token"})["allow"])
        finally:
            server["auth"] = old
            if old_paths is None:
                auth_cfg.pop("paths", None)
            else:
                auth_cfg["paths"] = old_paths

    def test_auth_verify_legacy_token(self):
        """夹具配了旧令牌 t：命中放行，空/错令牌拒绝。"""
        self.assertTrue(self.ctx.api.call("auth.verify", {"token": "t"})["allow"])
        self.assertFalse(self.ctx.api.call("auth.verify", {"token": "nope"})["allow"])
        self.assertFalse(self.ctx.api.call("auth.verify", {"token": ""})["allow"])

    def test_auth_status_is_public(self):
        """状态路由不鉴权：登录页要先问当前是否需要登录。"""
        req = urllib.request.Request("http://127.0.0.1:%d/api/auth/status" % self.port)
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = yaml.safe_load(resp.read().decode("utf-8"))
        self.assertTrue(body["ok"])
        self.assertTrue(body["legacy"])

    def test_auth_login_success_issues_valid_session_with_default_ttl(self):
        """登录真跑一遍：摘要比对通过才会发令牌，非正 ttl 回落到 86400，令牌能过闸。"""
        import hashlib
        server = self.ctx.cfg["server"]
        old = dict(server.get("auth") or {})
        server["auth"] = {"enabled": True, "username": "admin", "salt": "s",
                          "password_hash": hashlib.sha256(b"s:123456").hexdigest(),
                          "ttl": -1}
        try:
            before = self.ctx.api.call("clock.now", {})["ts"]
            req = urllib.request.Request(
                "http://127.0.0.1:%d/api/rpc/demand_engine/run" % self.port,
                data=yaml.safe_dump({"id": "auth-login",
                                     "input": {"username": "admin", "password": "123456"}},
                                    allow_unicode=True, sort_keys=False,
                                    default_flow_style=True).strip().encode("utf-8"),
                method="POST", headers={"Content-Type": "application/yaml"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                body = yaml.safe_load(resp.read().decode("utf-8"))
            inner = ((body.get("result") or {}).get("result") or {})
            self.assertTrue(inner.get("token"), inner)
            self.assertEqual(inner.get("username"), "admin")
            self.assertGreater(inner.get("expires"), before + 86000)
            self.assertLessEqual(inner.get("expires"), before + 86400 + 2)
            status, _, _ = self._http(
                "/api/rpc/clock/now", "POST", b"{}",
                {"X-Auth-Token": inner["token"], "Content-Type": "application/yaml"})
            self.assertEqual(status, 200)
            # 令牌放 query 只允许 SSE（EventSource 不能设头）；普通 API 必须拒绝，
            # 否则令牌会落进访问日志、Referer 和浏览器历史。
            status, _, _ = self._http("/api/modules?token=" + inner["token"])
            self.assertEqual(status, 401)

            # ttl 非数字不能把登录打 500：解析失败按缺省 86400 发会话。
            server["auth"]["ttl"] = "oops"
            data = yaml.safe_dump({"id": "auth-login",
                                   "input": {"username": "admin", "password": "123456"}},
                                  allow_unicode=True, sort_keys=False,
                                  default_flow_style=True).strip().encode("utf-8")
            status, _, raw = self._http(
                "/api/rpc/demand_engine/run", "POST", data,
                {"Content-Type": "application/yaml"})
            self.assertEqual(status, 200)
            inner2 = ((yaml.safe_load(raw.decode("utf-8")).get("result") or {}).get("result") or {})
            self.assertTrue(inner2.get("token"), inner2)
            self.assertGreater(inner2.get("expires"), before + 86000)

            # 需求 id 是不可信输入：数组/对象不能进 set 查找，也不能拿去做 demand 字典键。
            for bad in ([], {}, 0, ""):
                data = yaml.safe_dump({"id": bad, "input": {}}, allow_unicode=True).encode("utf-8")
                status, _, body = self._http(
                    "/api/rpc/demand_engine/run", "POST", data,
                    {"X-Auth-Token": inner["token"], "Content-Type": "application/yaml"})
                self.assertEqual(status, 400, bad)
                self.assertIn("bad_id", body.decode("utf-8"))
            status, _, body = self._http(
                "/api/rpc/demand_engine/run", "POST",
                yaml.safe_dump({"id": "auth-status", "input": []}, allow_unicode=True).encode("utf-8"),
                {"X-Auth-Token": inner["token"], "Content-Type": "application/yaml"})
            self.assertEqual(status, 400)
            self.assertIn("bad_input", body.decode("utf-8"))
            # 不传 input 是合法省略，按空对象处理，不能因为 None 掉进类型错误。
            status, _, _ = self._http(
                "/api/rpc/demand_engine/run", "POST",
                yaml.safe_dump({"id": "auth-status"}, allow_unicode=True).encode("utf-8"),
                {"X-Auth-Token": inner["token"], "Content-Type": "application/yaml"})
            self.assertEqual(status, 200)
        finally:
            server["auth"] = old

    def test_auth_login_throttles_repeated_failures_by_peer(self):
        """连续失败先计数再锁定：锁定期内正确口令也拒绝；换个 IP 不被牵连。"""
        import hashlib
        server = self.ctx.cfg["server"]
        old = dict(server.get("auth") or {})
        server["auth"] = {"enabled": True, "username": "admin", "salt": "s",
                          "password_hash": hashlib.sha256(b"s:123456").hexdigest(),
                          "ttl": 60,
                          "login_guard": {"enabled": True, "max_failures": 3,
                                          "window_seconds": 60, "lock_seconds": 120}}
        self.ctx.api.call("store.remove", {"module": "agent/auth",
                                           "path": "login-throttle.json"}, caller=None)
        try:
            for i in range(3):
                out = self.ctx.api.call("auth.login", {
                    "username": "admin", "password": "wrong", "peer": "203.0.113.9"},
                    caller=None)
                self.assertEqual(out["code"], "bad_credentials", i)
                self.assertFalse(out["ok"])
            blocked = self.ctx.api.call("auth.login", {
                "username": "admin", "password": "wrong", "peer": "203.0.113.9"},
                caller=None)
            self.assertEqual(blocked["code"], "too_many_attempts")
            self.assertEqual(blocked["status"], 429)
            self.assertGreaterEqual(blocked["retry_after"], 1)
            # 锁定期内即使口令正确也不再做凭据比对，避免被当成账号探测侧信道。
            still = self.ctx.api.call("auth.login", {
                "username": "admin", "password": "123456", "peer": "203.0.113.9"},
                caller=None)
            self.assertEqual(still["code"], "too_many_attempts")
            # 换 IP 不受另一出口的锁定影响；成功登录会清掉自己的键。
            other = self.ctx.api.call("auth.login", {
                "username": "admin", "password": "123456", "peer": "203.0.113.10"},
                caller=None)
            self.assertTrue(other.get("token"), other)
            # HTTP 层注入的连接地址覆盖 body 里的 peer：攻击者不能伪造别的 IP
            # 把锁定转嫁给他人，也不能借已锁定 IP 绕过本机计数。
            sent = yaml.safe_dump({"id": "auth-login",
                                   "input": {"username": "admin", "password": "wrong",
                                             "peer": "203.0.113.9"}},
                                  allow_unicode=True, default_flow_style=True).strip()
            status, _, raw = self._http(
                "/api/rpc/demand_engine/run", "POST", sent.encode("utf-8"),
                {"Content-Type": "application/yaml"})
            # 业务 ok:false 不再伪装成 200：凭据错是 401，body 顶层就带 code。
            self.assertEqual(status, 401)
            spoof = yaml.safe_load(raw.decode("utf-8"))
            self.assertEqual(spoof.get("code"), "bad_credentials", spoof)
            sent = yaml.safe_dump({"username": "admin", "password": "wrong",
                                   "peer": "203.0.113.9"},
                                  allow_unicode=True, default_flow_style=True).strip()
            status, _, raw = self._http(
                "/api/auth/login", "POST", sent.encode("utf-8"),
                {"Content-Type": "application/yaml"})
            self.assertEqual(status, 401)
            direct = yaml.safe_load(raw.decode("utf-8"))
            self.assertEqual(direct.get("code"), "bad_credentials", direct)
            ledger = self.ctx.api.call("store.read", {
                "module": "agent/auth", "path": "login-throttle.json"}, caller=None)
            self.assertNotIn("ip:203.0.113.10", ledger.get("value") or {})
            self.assertIn("ip:203.0.113.9", ledger.get("value") or {})
        finally:
            server["auth"] = old
            self.ctx.api.call("store.remove", {"module": "agent/auth",
                                               "path": "login-throttle.json"}, caller=None)

    def test_auth_login_guard_disabled_skips_ledger(self):
        """显式关掉登录守卫时不能因为台账不可写把登录打成 503。"""
        import hashlib
        server = self.ctx.cfg["server"]
        old = dict(server.get("auth") or {})
        server["auth"] = {"enabled": True, "username": "admin", "salt": "s",
                          "password_hash": hashlib.sha256(b"s:123456").hexdigest(),
                          "ttl": 60, "login_guard": {"enabled": False}}
        self.ctx.api.call("store.remove", {"module": "agent/auth",
                                           "path": "login-throttle.json"}, caller=None)
        try:
            bad = self.ctx.api.call("auth.login", {
                "username": "admin", "password": "wrong", "peer": "198.51.100.7"},
                caller=None)
            self.assertEqual(bad["code"], "bad_credentials")
            exists = self.ctx.api.call("store.exists", {
                "module": "agent/auth", "path": "login-throttle.json"}, caller=None)
            self.assertFalse(exists.get("exists"))
            good = self.ctx.api.call("auth.login", {
                "username": "admin", "password": "123456", "peer": "198.51.100.7"},
                caller=None)
            self.assertTrue(good.get("token"), good)
        finally:
            server["auth"] = old
            self.ctx.api.call("store.remove", {"module": "agent/auth",
                                               "path": "login-throttle.json"}, caller=None)

    def test_auth_login_demand_is_public(self):
        """登录需求本身必须先可达：不带令牌也能过闸进到需求内部。

        凭据错是需求内部的 401（code=bad_credentials），不是闸拒绝的 401（code=unauthorized）：
        状态码相同，靠 code 区分"进了业务"还是"被门口拦下"。
        """
        sent = yaml.safe_dump({"id": "auth-login", "input": {"username": "a", "password": "b"}},
                              allow_unicode=True, sort_keys=False,
                              default_flow_style=True).strip()
        status, _h, raw = self._http("/api/rpc/demand_engine/run", "POST",
                                     sent.encode("utf-8"),
                                     {"Content-Type": "application/yaml"})
        body = yaml.safe_load(raw.decode("utf-8"))
        self.assertEqual(status, 401)
        self.assertEqual(body.get("code"), "bad_credentials", body)

    def _http(self, path, method="GET", body=None, headers=None):
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            resp = conn.getresponse()
            data = resp.read()
            return resp.status, dict(resp.getheaders()), data
        finally:
            conn.close()

    def test_http_get_is_read_only_and_carries_security_headers(self):
        """GET 只留给读入口；带令牌也不能用链接触发写路由。"""
        status, headers, _ = self._http("/api/health/live")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(headers.get("Referrer-Policy"), "no-referrer")

        self.assertEqual(self._http("/api/auth/status")[0], 200)
        # 未知路由是 404 no_route；形状不合法是 404 bad_path；只有“存在但只收 POST”才是 405。
        status, _, data = self._http("/api/nope/nope")
        self.assertEqual(status, 404)
        self.assertIn("no_route", data.decode("utf-8"))
        status, _, data = self._http("/api/a")
        self.assertEqual(status, 404)
        self.assertIn("bad_path", data.decode("utf-8"))
        for path in ("/api/rpc/clock/now?token=t",
                     "/api/projects/remove?id=missing&token=t"):
            status, _, data = self._http(path)
            self.assertEqual(status, 405, path)
            self.assertIn("method_not_allowed", data.decode("utf-8"))

        # 改密不在匿名 allowlist 里：没有会话令牌必须 401，不能靠“前缀是 auth”放行。
        status, _, _ = self._http("/api/auth/change_password", "POST",
                                  b"{}", {"Content-Type": "application/yaml"})
        self.assertEqual(status, 401)

    def test_http_rejects_oversize_and_chunked_bodies(self):
        """请求体先量长度再读；chunked 不解析，避免未消费字节污染下一条请求。"""
        server = self.ctx.cfg["server"]
        old = server.get("max_body_bytes")
        server["max_body_bytes"] = 1024
        try:
            status, _, data = self._http(
                "/api/auth/status", "POST", b"x" * 2048,
                {"Content-Type": "application/yaml"})
            self.assertEqual(status, 413)
            self.assertIn("payload_too_large", data.decode("utf-8"))
        finally:
            if old is None:
                server.pop("max_body_bytes", None)
            else:
                server["max_body_bytes"] = old

        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.putrequest("POST", "/api/auth/status")
            conn.putheader("Transfer-Encoding", "chunked")
            conn.endheaders()
            conn.send(b"0\r\n\r\n")
            resp = conn.getresponse()
            body = resp.read().decode("utf-8")
        finally:
            conn.close()
        self.assertEqual(resp.status, 400)
        self.assertIn("bad_framing", body)

        # Content-Length 必须是非负整数：非数字/负数一律 400，不拿 int() 异常打 500。
        for bad_len in ("abc", "-1"):
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            try:
                conn.putrequest("POST", "/api/auth/status")
                conn.putheader("Content-Length", bad_len)
                conn.endheaders()
                resp = conn.getresponse()
                body = resp.read().decode("utf-8")
            finally:
                conn.close()
            self.assertEqual(resp.status, 400, bad_len)
            self.assertIn("bad_framing", body)

    def test_static_data_files_require_login(self):
        """api.yaml 等数据文件不能因为不是 HTML 就匿名可取；壳资源仍放行。"""
        status, headers, _ = self._http("/api.yaml")
        self.assertEqual(status, 302)
        self.assertEqual(headers.get("Location"), "/login.html")
        self.assertEqual(self._http("/login.html")[0], 200)
        self.assertEqual(self._http("/assets/shoelace/themes/light.css")[0], 200)


    def test_next_seq_seeds_from_disk_baseline(self):
        """新桶以磁盘最大号为基线，首号 = baseline + 1。"""
        self.assertEqual(self.ctx.storage.next_seq("test:seed", 9), 10)

    def test_next_seq_is_unique_under_concurrency(self):
        """AtomicAdd 发号：多线程同桶取号不重复，且从基线连续递增。"""
        import threading
        bucket = "test:counter"
        n_threads, per = 8, 50
        collected = [[] for _ in range(n_threads)]

        def worker(i):
            for _ in range(per):
                collected[i].append(self.ctx.storage.next_seq(bucket, 0))

        threads = [threading.Thread(target=worker, args=(i,), daemon=True)
                   for i in range(n_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        flat = [v for part in collected for v in part]
        self.assertEqual(len(flat), n_threads * per)
        self.assertEqual(len(set(flat)), len(flat), "并发取号出现重复: %s" % flat)
        self.assertEqual(sorted(flat), list(range(1, n_threads * per + 1)))
    def test_view_index_exposes_every_modal_form(self):
        """系统级 UT：运行时视图目录必须把页面引用的每个弹窗表单都送到前端。

        YAML 结构测试只能证明“form id 写对了”；这里直接跑真实引擎的 view_index，
        防的是“规格没随首屏下发，按钮静默无反应”这类接线断裂。
        """
        index = self.ctx.demand_engine.view_index()
        forms = {f.get("id") for item in index
                 for f in ((item.get("view") or {}).get("forms") or [])}
        missing = []

        def walk(obj, owner):
            if isinstance(obj, dict):
                if obj.get("modal") and obj["modal"] not in forms:
                    missing.append("%s -> %s" % (owner, obj["modal"]))
                for v in obj.values():
                    walk(v, owner)
            elif isinstance(obj, list):
                for v in obj:
                    walk(v, owner)

        for rec in self.ctx.demand_engine._load():
            walk(rec.get("view") or {}, rec.get("id") or "?")
        self.assertEqual(missing, [], "这些弹窗没有随视图目录下发: %s" % missing)


class StageGateTest(unittest.TestCase):
    """状态机清单契约：must 打勾项随提示词下发，迁移时后端逐条校验。"""

    def setUp(self):
        import importlib.util, sys, os
        mods = [m for m in sys.modules if m.startswith("modules.")]
        for m in list(mods):
            del sys.modules[m]
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        spec = importlib.util.spec_from_file_location("lib_pure_gate", os.path.join(
            root, "agent", "library", "private", "_pure.py"))
        self.pure = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.pure)
        self.stages = [
            {"id": "a", "cn": "甲", "next": ["b"],
             "gate": {"must": [{"id": "a.m1", "text": "写结论"},
                               {"id": "a.m2", "text": "给依据"}],
                      "forbid": ["改业务代码"]}},
            {"id": "b", "cn": "乙", "terminal": True}]

    def test_gate_blocks_until_every_must_checked(self):
        c = self.pure.stage_contractp({"stages": self.stages})
        miss = self.pure.stage_transitionp({"contract": c, "prev": "a", "nxt": "b"})
        self.assertFalse(miss["ok"])
        self.assertEqual(miss["code"], "checklist_unmet")
        self.assertEqual(miss["missing"], ["a.m1", "a.m2"])
        self.assertEqual(miss["stage"], "a")
        part = self.pure.stage_transitionp({"contract": c, "prev": "a", "nxt": "b",
                                            "checked": ["a.m1"]})
        self.assertEqual(part["missing"], ["a.m2"])
        ok = self.pure.stage_transitionp({"contract": c, "prev": "a", "nxt": "b",
                                          "checked": ["a.m1", "a.m2"]})
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["stage"], "b")
        # 迁移后活跃集合只留目标态，旧态不再拖清单
        self.assertEqual(ok["active"], ["b"])

    def test_gate_checks_redline_and_stay(self):
        c = self.pure.stage_contractp({"stages": self.stages})
        vio = self.pure.stage_transitionp({"contract": c, "prev": "a", "nxt": "b",
                                           "checked": ["a.m1", "a.m2"],
                                           "violations": ["直接改了业务代码"]})
        self.assertFalse(vio["ok"])
        self.assertEqual(vio["code"], "forbidden_hit")
        # 非终态原地“迁移”是空操作：不能返回 ok，否则模型会反复对当前态调迁移
        stay = self.pure.stage_transitionp({"contract": c, "prev": "a", "nxt": "a"})
        self.assertFalse(stay["ok"])
        self.assertEqual(stay["code"], "already_at_stage")
        # 终态原地核验仍允许：它不是“再迁移一次才完成”，而是复核收口
        tstay = self.pure.stage_transitionp({"contract": c, "prev": "b", "nxt": "b",
                                             "stay_terminal": True})
        self.assertTrue(tstay["ok"])


class TicketPureEdgeTest(unittest.TestCase):
    """工单纯函数边界：通配、缺档、筛单、备注、评审事件、清单基准与留档裁剪。"""

    def test_glob_variants(self):
        self.assertTrue(ticket_pure._glob("a/b.md", "a/*.md"))
        self.assertTrue(ticket_pure._glob("a/b/c.md", "a/**/*.md"))
        self.assertTrue(ticket_pure._glob("a/b.md", "a/?.md"))
        self.assertFalse(ticket_pure._glob("a/b.md", "a/*.txt"))
        self.assertFalse(ticket_pure._glob("a/b.md", ""))
        self.assertTrue(ticket_pure._glob("./a/./b.md", "a/b.md"))
        self.assertTrue(ticket_pure._glob("a/b.md", "**"))
        self.assertFalse(ticket_pure._glob("a/b.md", "**/x"))
        self.assertFalse(ticket_pure._glob("a", "a?"))
        self.assertTrue(ticket_pure._glob("", ""))

    def test_next_n_ignores_bad_ids(self):
        out = ticket_pure.next_n({"day": "20260101", "ids": [
            "bad", "T-20260101-x", "T-20260102-99", "T-20260101-3"]})
        self.assertEqual(out["n"], 4)
        self.assertEqual(ticket_pure.next_n({"day": "20260101", "ids": None})["n"], 1)

    def test_missing_record_and_view_edges(self):
        self.assertEqual(ticket_pure.thread({"ticket": None})["code"], "not_found")
        self.assertEqual(ticket_pure.thread({"ticket": None, "tpl": "缺 {id}", "id": "T1"})["error"],
                         "缺 T1")
        self.assertEqual(ticket_pure.present({"rec": None})["code"], "not_found")
        self.assertEqual(ticket_pure.present({"rec": None, "tpl": "缺 {id}", "id": "T2"})["error"],
                         "缺 T2")
        view = ticket_pure.view({"rec": {}})
        self.assertEqual(view["children"], [])
        self.assertEqual(view["roles"], [])
        self.assertEqual(view["history"], [])

    def test_screen_filters_and_note_branch(self):
        rows = [None, {"id": "a", "status": "queued", "project": "p1"},
                {"id": "b", "status": "closed", "project": "p1"},
                {"id": "c", "status": "queued", "project": "p2"},
                {"history": [], "updated": 3}]
        self.assertEqual([x["id"] for x in ticket_pure.screen({"rows": rows})["items"]],
                         ["a", "b", "c"])
        self.assertEqual([x["id"] for x in ticket_pure.screen(
            {"rows": rows, "status": "queued", "project": "p1"})["items"]], ["a"])
        rec = ticket_pure.note({"rec": {"history": []}, "text": "   ", "now": 1})
        self.assertEqual(rec["history"], [])
        rec = ticket_pure.note({"rec": {}, "text": "备注", "now": 2})
        self.assertEqual(rec["history"][-1]["event"], "note")
        self.assertEqual(rec["updated"], 2)

    def test_review_and_pick_and_branch(self):
        self.assertEqual(ticket_pure.review_mark({"rec": {"id": "T"}, "verdict": "waiting"})["id"],
                         "T")
        repush = ticket_pure.review_mark({"rec": {"id": "T"}, "verdict": "repush",
                                           "repush_text": "补", "now": 3})
        self.assertEqual(repush["history"][-1]["to"], "T")
        self.assertEqual(repush["history"][-1]["to_kind"], "ticket")
        role = ticket_pure.review_mark({"rec": {"id": "T"}, "verdict": "repush",
                                         "repush_text": "补", "to": "s1", "now": 4})
        self.assertEqual(role["history"][-1]["to_kind"], "role")
        self.assertEqual(ticket_pure.branch({"children": [
            {"status": "closed"}, {"status": "queued"}]})["all_closed"], False)
        self.assertTrue(ticket_pure.branch({"children": []})["all_closed"])
        rec = {"roles": [{"role": "dev", "display": "开发", "session": "s1"}]}
        self.assertEqual(ticket_pure.pick({"rec": rec, "target": "开发"})["session"], "s1")
        self.assertEqual(ticket_pure.pick({"rec": rec, "target": "none"})["session"], "")
        self.assertEqual(ticket_pure.resolve_target({"rec": {"pm": "spm"}, "target": "pm"})["session"],
                         "spm")

    def test_ticket_files_and_paths(self):
        out = ticket_pure.files_filter({"ticket": "", "items": [{"path": "a"}]})
        self.assertEqual(out["items"], [])
        items = [{"path": "projects/p/tickets/T1/docs/pm/plan.md"},
                 {"path": "projects/p/tickets/T1/docs/dev/code.py"},
                 {"path": "other/x.md"}]
        out = ticket_pure.files_filter({"ticket": "T1", "items": items, "pattern": "docs/pm/*"})
        self.assertEqual([i["path"] for i in out["items"]], ["docs/pm/plan.md"])
        out = ticket_pure.files_filter({"ticket": "T1", "items": items})
        self.assertEqual(len(out["items"]), 3)
        self.assertEqual(ticket_pure.paths(
            {"items": [{"path": "a"}, {}, {"path": ""}, "bad"]}),
            {"paths": ["a"], "sizes": {"a": 0}})

    def test_template_stale_and_record_path(self):
        self.assertEqual(ticket_pure.msg({"tpl": "hi {name}", "vars": {"name": "x"}})["text"],
                         "hi x")
        self.assertEqual(ticket_pure.msg({"tpl": "hi {missing}"})["text"], "hi {missing}")
        self.assertEqual(ticket_pure.stale({"rec": {"status": "closed"},
                                             "idle_seconds": 999, "limit_seconds": 1})["stale"],
                         False)
        self.assertTrue(ticket_pure.stale({"rec": {}, "idle_seconds": 10,
                                           "limit_seconds": 10})["stale"])
        self.assertEqual(ticket_pure.record_path({"id": "T1"})["path"], "T1")
        self.assertEqual(ticket_pure.record_path({
            "id": "T1", "paths": {"record": "projects/{project}/tickets/{id}.yaml"}})["path"],
            "tickets/T1.yaml")
        self.assertEqual(ticket_pure.record_path({
            "id": "T1", "project": "p1",
            "paths": {"record": "projects/{project}/tickets/{id}.yaml"}})["path"],
            "projects/p1/tickets/T1.yaml")

    def test_archive_and_brief_helpers(self):
        rec = ticket_pure.archive_transcript({"rec": {"id": "T"},
                                              "pm": {"messages": [
                                                  {"role": "system", "content": "人设"},
                                                  {"role": "assistant", "content": "hi",
                                                   "ts": 1, "tool_calls": [{"a": 1}]},
                                                  "raw"]},
                                              "roles": [{"role": "dev", "messages": [
                                                  {"role": "system", "content": "x"}]}]})
        self.assertEqual(len(rec["transcript"]["pm"]["messages"]), 2)
        self.assertEqual(rec["transcript"]["roles"][0]["display"], "dev")
        brief = ticket_pure._state_brief({"machine": {"states": [{"id": "a"}],
                                                       "flow": {"id": "f"}}})
        self.assertEqual(brief["states"][0]["id"], "a")
        brief = ticket_pure._state_brief({"stages": [{"id": "b", "terminal": 1}, "x"]})
        self.assertEqual(brief["states"][0]["id"], "b")
        self.assertTrue(brief["states"][0]["terminal"])
        self.assertEqual(ticket_pure._todo_brief({"todos": [
            {"status": "done"}, {"status": "doing", "text": "做"}]})["current"], "做")
        self.assertEqual(ticket_pure._todo_brief({})["total"], 0)
        self.assertIsNone(ticket_pure._wire_brief(None, 1))
        self.assertIsNone(ticket_pure._wire_brief({"method": "GET"}, 1))
        wire = ticket_pure._wire_brief({"url": "u", "request": {"a": 1},
                                        "response": None, "stream": 1}, 7)
        self.assertEqual(wire["req_len"], len(str({"a": 1})))
        self.assertEqual(wire["res_len"], 0)
        self.assertEqual(wire["seq"], 7)
        self.assertEqual(ticket_pure._tpl_text({"tpl": "x"}, "k"), "")
        self.assertEqual(ticket_pure._tpl_text({"tpl": {"k": "v {id}"}}, "k", id="T"), "v T")



class UsageMarkTest(unittest.TestCase):
    """工单用量账本聚合（2026-12-07 token 用量账本）。"""

    def test_rollup_totals_rate_and_cost(self):
        rec = {"id": "T-1", "usage": {"roles": {"role-1": {
            "role": "pm", "prompt_tokens": 100, "completion_tokens": 10,
            "total_tokens": 110, "cache_hit_tokens": 50,
            "cache_miss_tokens": 50, "calls": 2}}}}
        out = ticket_pure.usage_mark({
            "rec": rec, "session": "role-2", "role": "developer",
            "usage": {"prompt_tokens": 300, "completion_tokens": 20,
                      "total_tokens": 320, "cache_hit_tokens": 200,
                      "cache_miss_tokens": 100, "calls": 3},
            "pricing": {"input_cache_hit": 0.04, "input_cache_miss": 2.0,
                        "output": 8.0}})
        u = out["usage"]
        self.assertEqual(u["prompt_tokens"], 400)
        self.assertEqual(u["calls"], 5)
        self.assertEqual(u["roles"]["role-2"]["role"], "developer")
        self.assertEqual(u["cache_hit_rate"], 0.625)  # 250 / 400
        # 250*0.04 + 150*2 + 30*8 = 550 元/百万 tokens，/1e6 = 0.00055
        self.assertAlmostEqual(u["cost_cny"], 0.00055, places=6)

    def test_no_pricing_keeps_tokens_only(self):
        out = ticket_pure.usage_mark({
            "rec": {"id": "T-1"}, "session": "role-1", "role": "pm",
            "usage": {"prompt_tokens": 10, "completion_tokens": 1,
                      "cache_hit_tokens": 0, "cache_miss_tokens": 10, "calls": 1}})
        self.assertIn("prompt_tokens", out["usage"])
        self.assertNotIn("cost_cny", out["usage"])

    def test_empty_usage_returns_rec_unchanged(self):
        rec = {"id": "T-1"}
        self.assertEqual(ticket_pure.usage_mark({"rec": rec, "session": "s"}), rec)


if __name__ == "__main__":
    unittest.main(verbosity=2)
