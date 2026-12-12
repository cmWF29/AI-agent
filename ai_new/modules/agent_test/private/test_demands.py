"""需求契约：每条业务需求自带预期（输入 / 动作 / 输出），并且被验收清单点名。

为什么这是"显式化需求"而不是额外负担：
- 需求本来就隐含了预期：在什么点上、拿到什么输入、调哪些服务、结果长什么样。
  不写出来，这四件事就只存在于作者脑子里，等于运行时糊浆。
- 写出来之后三件事同时成立：静态读得懂（calls 必须出现在 do 里）、
  跑得起来（用 given 真投一次）、下线时留痕（需求没了，它的用例一起失效）。
- 所以规则是双向闭合的：**没有用例的需求不许上线，没有需求可测的用例也不许存在**。
"""
import yaml
import functools
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.demand_engine.private import _engine, _lang  # noqa: E402
import _fixtures  # noqa: E402

DEMANDS = _fixtures.module_data("agent_common", "demand_engine") / "demands"
CHECKS = _fixtures.module_data("agent_test", "agent_test") / "checks.yaml"


def demand_files():
    return sorted(DEMANDS.glob("*.yaml"))


@functools.lru_cache(maxsize=1)
def load_all():
    out = []
    for p in demand_files():
        rec = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if rec.get("enabled", True) is not False:
            out.append(rec)
    return out


def _collect_ops(node, acc):
    """递归收集语句树里出现的全部运算符（含嵌套 with 表达式）。"""
    if isinstance(node, dict):
        if "op" in node:
            acc.append(node["op"])
        for value in node.values():
            _collect_ops(value, acc)
    elif isinstance(node, list):
        for value in node:
            _collect_ops(value, acc)


def claimed():
    """验收清单里声明覆盖了哪些需求。

    `covers_all: true` 的 check 是逐条执行全部需求契约的测试（test_demands），
    它诚实覆盖全部需求；其余 check 仍必须显式点名。
    """
    record = yaml.safe_load(CHECKS.read_text(encoding="utf-8"))
    out = set()
    checks = record.get("checks") or []
    if any(c.get("covers_all") for c in checks):
        out.update(rec.get("id") for rec in load_all() if rec.get("id"))
    for check in checks:
        out.update(check.get("demands") or [])
        for case in check.get("cases") or []:
            out.update(case.get("demands") or [])
    return out


def all_expected():
    """所有需求预期的服务并集：同一个点上可以有多条需求，桩要把它们全备齐。"""
    routes = set()
    for rec in load_all():
        exp = rec.get("expect") or {}
        routes.update(exp.get("calls") or [])
        for case in exp.get("cases") or []:
            routes.update(case.get("calls") or [])
    # B1 下沉：聚合能力内部编排的路由也属预期，桩要备 handler、无主动作校验要认得。
    cap_path = ROOT / "ai_new/modules/agent_common/api/data/capability-routes.yaml"
    if cap_path.is_file():
        manifest = yaml.safe_load(cap_path.read_text(encoding="utf-8")) or {}
        for name, spec in (manifest.get("capabilities") or {}).items():
            if name in routes:
                routes.update(spec.get("calls") or [])
    return sorted(routes)


def _cases(rec):
    """一条需求可以带多组 given/calls；单值 given 退化成一组。"""
    exp = rec.get("expect") or {}
    cases = exp.get("cases")
    if cases:
        for case in cases:
            yield {"given": case.get("given") or exp.get("given") or {},
                   "calls": case.get("calls") or [], "payload": case.get("payload") or {}}
    else:
        yield {"given": exp.get("given") or {}, "calls": exp.get("calls") or [],
               "payload": exp.get("payload") or {}}


def _shape(route, payload=None):
    """桩回一个通用形状：需求里常见的字段名都有值，避免 None 参与拼接。"""
    shape = {"ok": True, "route": route, "value": {}, "items": [], "id": "demo",
             "exists": False, "ts": 1000.0, "text": "", "prompt": "", "counts": {},
             "modules": [], "messages": [], "content": "", "total": 0,
             "token": "demo-token", "hex": "abc"}
    if route == "store.read_text":
        shape["value"] = ""  # 空文件：文本落在 value 上
    if route == "sessions.archive":
        # 切分有产出：foreach 里的 store.write 才会真被编排到（空 cold 会漏掉这段接线）
        shape.update({"rec": {"id": "s1", "messages": [], "meta": {}},
                      "cold": [{"path": "sessions/archive/s1/0001.yaml",
                                "value": {"id": "s1", "seq": 1, "kind": "archive",
                                          "messages": []}}], "moved": 6})
    if route == "config.get":
        shape["value"] = {"username": "admin", "password_hash": "abc",
                          "salt": "s", "ttl": 86400}
    if route == "tickets.create":
        shape.update({"id": "T-1", "project": "p1", "path": "projects/p1/tickets/T-1/ticket.yaml",
                      "rec": {"id": "T-1", "project": "p1"},
                      "spawn": {"kind": "pm", "role": "pm", "ticket": "T-1", "project": "p1"},
                      "bind": {"pm_text": "PM 已启动", "now": 1000.0},
                      "effects": [{"kind": "write", "module": "agent/tickets",
                                   "path": "projects/p1/tickets/T-1/ticket.yaml",
                                   "value": {"id": "T-1", "project": "p1"}}]})
    if route == "tickets.split":
        shape.update({"parent": "T-1", "project": "p1",
                      "path": "projects/p1/tickets/T-1/ticket.yaml",
                      "children": [{"title": "x", "goal": "g"}],
                      "bind_text": "", "effects": []})
    if route == "secretary.flush":
        shape.update({"empty": False, "batch": {"batch_id": "B-0001", "msg_ids": ["m-1"]},
                      "batch_id": "B-0001", "key": "k", "now": 1000.0,
                      "request": {"title": "x", "goal": "g", "project": "p1",
                                  "meta": {}, "auto_retrospective": False},
                      "brief": {}, "sources": {},
                      "effects": [{"kind": "write", "module": "agent/secretary",
                                   "path": "projects/p1/secretary.yaml", "value": {}}]})
    if route == "secretary.finish":
        shape.update({"ticket": "T-1", "batch": {}, "counts": {},
                      "effects": [{"kind": "write", "module": "agent/secretary",
                                   "path": "projects/p1/secretary.yaml", "value": {}}]})
    if route == "timer.plan":
        shape.update({"notify": [], "spawn": [], "skipped": [], "now": 1000.0,
                      "effects": []})
    if route == "projects.remove" and (payload or {}).get("purge") is True:
        # 真删项目由项目模块产出跨模块 effects；桩必须按契约给全，否则验收的是假空串。
        shape["effects"] = [
            {"kind": "remove", "module": "agent/projects", "path": "p.yaml"},
            {"kind": "remove_dir", "module": "agent/tickets", "path": "projects/p/tickets/t1"},
            {"kind": "remove_dir", "module": "agent/tickets", "path": "projects/p"},
            {"kind": "remove_dir", "module": "agent/knowledge", "path": "projects/p"},
            {"kind": "remove_dir", "module": "agent/artifacts", "path": "projects/p"},
            {"kind": "remove_dir", "module": "agent/logs", "path": "projects/p"},
        ]
    return shape


class _Api:
    """记录器：记下每条被调用的路由和载荷，再返回一个固定结果。"""

    def __init__(self, routes):
        self.calls = []
        self.handlers = {route: (lambda payload, caller=None, r=route: _shape(r, payload))
                         for route in routes}
        self.ApiError = RuntimeError

    def register(self, route, fn, description=""):
        self.handlers[route] = fn

    IDEM = ("store.claim", "store.renew", "store.settle", "store.sweep",
            "trace.open", "trace.close")

    def call(self, route, payload, caller=None, **_):
        # 幂等台账是引擎的每次派发都会碰的平台原语，不算业务调用，不进 calls。
        if route in self.IDEM:
            if route == "trace.open":
                return {"trace": "t-probe", "span": "s-probe", "parent": ""}
            if route == "trace.close":
                return {"written": True}
            return {"claimed": True, "status": "claimed", "settled": True, "renewed": True}
        self.calls.append({"route": route, "payload": payload, "caller": caller})
        handler = self.handlers.get(route)
        if handler is None:
            raise RuntimeError("需求调用了未注册的服务: %s" % route)
        return handler(payload, caller)

    def notify(self, route, payload, caller=None):
        """单向投递：记一笔调用，回执只说明"已投递"。"""
        self.calls.append({"route": route, "payload": payload, "caller": caller})
        return {"transport": "memory", "queued": route}


class _Storage:
    """读真实 data/demands，写落在内存覆盖层（用例不碰用户数据，但下线要真生效）。"""

    def __init__(self):
        self.written = {}
        self.rev = 0

    def own(self, anchor):
        """引擎读"自己的数据"：这里就是 demand_engine 的数据目录。"""
        return self

    def _real(self, rel):
        return _fixtures.module_data("agent_common", "demand_engine") / rel

    def stat_size(self, rel):
        """指纹用：覆盖层按内容长度，真实文件按文件大小。"""
        if rel in self.written:
            return len(yaml.safe_dump(self.written[rel], allow_unicode=True))
        path = self._real(rel)
        return path.stat().st_size if path.is_file() else 0

    def stat_mtime(self, rel):
        """覆盖层每写一次推进一格版本，让引擎的热加载判断能看见"刚改过"。"""
        if rel in self.written:
            return float(self.rev) + 1.0
        path = self._real(rel)
        return path.stat().st_mtime if path.is_file() else 0.0

    def list_dir(self, rel=""):
        return [p.name for p in sorted(
            (_fixtures.module_data("agent_common", "demand_engine") / rel).glob("*"))]

    def json_read(self, rel, default=None):
        if rel in self.written:
            return self.written[rel]
        path = _fixtures.module_data("agent_common", "demand_engine") / rel
        return yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else default

    def yaml_read(self, rel, default=None):
        return self.json_read(rel, default)

    def json_write(self, rel, obj):
        self.written[rel] = obj
        self.rev += 1

    def yaml_write(self, rel, obj):
        self.json_write(rel, obj)


class _Nested:
    """嵌套 run 桩：引擎对 `demand_engine.run` 走 run_callable 直连，不经过 api.call，
    这里补记一笔，让 expect.calls 能看见这一跳（否则预期永远无法被验证）。"""

    def __init__(self, api):
        self.api = api

    def run_callable(self, demand_id, input=None):
        self.api.calls.append({"route": "demand_engine.run",
                               "payload": {"id": demand_id, "input": input or {}},
                               "caller": None})
        if demand_id == "session-spawn":
            return {"ok": True, "result": {"id": "S-PM"}}
        if demand_id == "ticket-create":
            return {"ok": True, "result": {"id": "T-1", "ticket": "T-1"}}
        return {}

    async def arun_callable(self, demand_id, input=None):
        return self.run_callable(demand_id, input)


class _Clock:
    ts = 1000.0
    def now(self):
        return {"ts": _Clock.ts, "iso": "2026-11-21T00:00:00"}


class _Ctx:
    def __init__(self, api, storage):
        self.api = api
        self.storage = storage
        self.clock = _Clock()
        self.ApiError = RuntimeError
        self.demand_engine = _Nested(api)


class DemandContractTest(unittest.TestCase):
    def test_every_demand_declares_expect(self):
        """预期三件事：在哪个点（given.on）、什么输入（given.event）、调什么（calls）。"""
        problems = []
        for rec in load_all():
            exp = rec.get("expect") or {}
            given = exp.get("given") or {}
            if rec.get("view") and not rec.get("callable"):
                # 页面声明类需求：只声明视图规格，不编排服务，预期就是"空输入 + 不调服务"
                if rec.get("do"):
                    problems.append("%s 是视图声明，do 必须为空（页面不许编排业务）" % rec.get("id"))
                if not isinstance(given.get("input"), dict):
                    problems.append("%s 是视图声明，必须有 expect.given.input" % rec.get("id"))
                if not isinstance(exp.get("calls"), list):
                    problems.append("%s 是视图声明，expect.calls 必须是列表" % rec.get("id"))
                continue
            if rec.get("callable"):
                # 编排需求不挂在点上，它被"按名调用"，所以预期的是 input
                if not isinstance(given.get("input"), dict):
                    problems.append("%s 是 callable 需求，必须有 expect.given.input" % rec.get("id"))
                if rec.get("on"):
                    problems.append("%s 是 callable 需求，不该再挂 hook 点" % rec.get("id"))
            else:
                if not given.get("on"):
                    problems.append("%s 没有 expect.given.on" % rec.get("id"))
                elif given["on"] not in (rec.get("on") or []):
                    problems.append("%s 的 given.on 不在自己的 on 列表里: %s"
                                    % (rec.get("id"), given["on"]))
                if not isinstance(given.get("event"), dict):
                    problems.append("%s 的 given.event 必须是对象" % rec.get("id"))
            if not exp.get("calls"):
                problems.append("%s 没有 expect.calls（预期要调哪些服务）" % rec.get("id"))
        self.assertEqual(problems, [], "需求预期不完整: %s" % problems)

    def test_demand_trees_are_sequential_only(self):
        """需求树只允许显式语句：call/send/when/foreach。

        when/foreach 是需求自己的控制流；等待、重试、并行仍下沉模块。
        """
        control = {"until", "wait", "retry", "parallel", "compensate", "branch"}
        problems = []
        for rec in load_all():
            for stmt in rec.get("do") or []:
                if not isinstance(stmt, dict):
                    problems.append("%s 有非对象语句: %r" % (rec.get("id"), stmt))
                    continue
                hit = control & set(stmt.keys())
                if hit:
                    problems.append("%s 出现控制流语句 %s" % (rec.get("id"), sorted(hit)))
                if not ({"call", "send", "when", "foreach"} & set(stmt.keys())):
                    problems.append("%s 有未知语句: %s" % (rec.get("id"), sorted(stmt.keys())))
        self.assertEqual(problems, [], "需求树仍有控制流: %s" % problems)

    def test_engine_understands_only_explicit_control_flow(self):
        """引擎只认需求自己的 when/foreach；until/wait/retry 仍不收。"""
        src = (ROOT / "ai_new/modules/agent_common/demand_engine/private/_lang.py").read_text(
            encoding="utf-8")
        self.assertIn('if "when" in stmt', src)
        self.assertIn('if "foreach" in stmt', src)
        for token in ('if "until" in stmt', 'if "wait" in stmt', 'if "retry" in stmt'):
            self.assertNotIn(token, src, "引擎仍保留未授权控制流: %s" % token)

    def test_demand_expressions_use_only_data_assembly(self):
        """表达式只允许取值/字面量：比较、逻辑、集合、度量、拼装都是业务装配，下沉模块纯函数。"""
        allowed = set()
        problems = []
        for rec in load_all():
            ops = []
            _collect_ops(rec.get("do"), ops)
            stray = sorted(set(ops) - allowed)
            if stray:
                problems.append("%s 出现应下沉的运算符 %s" % (rec.get("id"), stray))
        self.assertEqual(problems, [], "需求树仍有业务判断运算符: %s" % problems)

    def test_steps_feed_required_contract_inputs(self):
        """需求步的 with 必须喂饱所调用能力的 req:true 入参。

        契约声明了必给的键、编排漏传，就是账目/状态在重组处丢字段
        （react-run 重组结果漏传 usage、token 账本线上归零的根因回归）。
        只做机械键位比对，不判语义。
        """
        contracts = {}
        for path in ROOT.glob("ai_new/modules/**/data/api.yaml"):
            try:
                doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            except Exception:
                continue
            for name, spec in doc.items():
                if isinstance(spec, dict) and isinstance(spec.get("in"), dict):
                    contracts[name] = {k for k, v in spec["in"].items()
                                       if isinstance(v, dict) and v.get("req") is True}
        problems = []

        def walk(did, node):
            if isinstance(node, dict):
                fn = node.get("call")
                if isinstance(fn, str) and fn in contracts:
                    miss = contracts[fn] - set((node.get("with") or {}).keys())
                    if miss:
                        problems.append("%s 调 %s 漏传必给入参 %s"
                                        % (did, fn, sorted(miss)))
                for val in node.values():
                    walk(did, val)
            elif isinstance(node, list):
                for val in node:
                    walk(did, val)

        for rec in load_all():
            walk(rec.get("id"), rec.get("do"))
        self.assertEqual(problems, [], "需求步与能力契约脱节: %s" % problems)

    def test_expect_calls_exist_in_do(self):
        """预期里写的服务调用必须真在语句树里 —— 预期不能凭空写。"""
        problems = []
        for rec in load_all():
            declared = set(_lang.routes_of(rec.get("do")))
            for route in (rec.get("expect") or {}).get("calls") or []:
                if route not in declared:
                    problems.append("%s 预期调 %s，但 do 里没有" % (rec.get("id"), route))
        self.assertEqual(problems, [], "预期与语句树不一致: %s" % problems)

    def test_every_demand_is_claimed_by_a_check(self):
        """没有用例的需求不许上线。"""
        orphans = [rec.get("id") for rec in load_all()
                   if rec.get("id") not in claimed()]
        self.assertEqual(orphans, [], "这些需求没有被任何验收清单点名: %s" % orphans)

    def test_every_demand_declares_tags(self):
        """标签是管理手段：每条需求至少一个标签，否则清单里它就无处归类。"""
        bare = [rec.get("id") for rec in load_all()
                if not isinstance(rec.get("tags"), list) or not rec.get("tags")]
        self.assertEqual(bare, [], "这些需求没有标签: %s" % bare)

    def test_tags_are_registered(self):
        """标签只能从清单取：清单外的标签名会让管理视图出现孤儿分类。"""
        registry = ROOT / "ai_new/modules/agent_common/demand_engine/data/tags.yaml"
        known = {t.get("id") for t in (yaml.safe_load(registry.read_text(encoding="utf-8"))
                                       or {}).get("tags", [])}
        stray = sorted({t for rec in load_all() for t in (rec.get("tags") or [])} - known)
        self.assertEqual(stray, [], "这些标签没有在 tags.yaml 登记: %s" % stray)
        dup = [t for t in known if list(known).count(t) > 1]
        self.assertEqual(len(known), len(set(known)), "tags.yaml 里标签 id 重复: %s" % dup)

    def test_view_specs_are_bound(self):
        """视图闸：key 唯一、数据源必须是真需求、弹窗与跳转必须落地。

        页面声明不编排服务，但它引用的每一个名字都必须真实存在 ——
        否则前端会拿到一个指向空气的按钮，而回归毫无察觉。
        """
        demands = load_all()
        ids = {rec.get("id") for rec in demands}
        keyed = self._view_keys(demands)
        forms, problems = set(), []
        for rec in demands:
            spec = rec.get("view") or {}
            for f in spec.get("forms") or []:
                if not f.get("id"):
                    problems.append("%s 有表单缺 id" % rec.get("id"))
                if f.get("id") in forms:
                    problems.append("表单 id 重复: %s" % f.get("id"))
                submit = f.get("submit") or {}
                if submit.get("demand") not in ids:
                    problems.append("表单 %s 提交的需求不存在: %s" % (f.get("id"), submit.get("demand")))
                forms.add(f.get("id"))
            if not spec.get("key"):
                continue
            key = spec.get("key")
            if not spec.get("sections"):
                problems.append("视图 %s 没有区块" % key)
            for src in spec.get("data") or []:
                if src.get("demand") not in ids:
                    problems.append("视图 %s 的数据源不是需求: %s" % (key, src.get("demand")))
            for act in spec.get("actions") or []:
                self._check_action(key, act, ids, forms, keyed, problems)
            for sec in spec.get("sections") or []:
                for act in sec.get("actions") or []:
                    self._check_action(key, act, ids, forms, keyed, problems)
                nav = sec.get("on_click") or {}
                if nav.get("view") and nav["view"] not in keyed:
                    problems.append("视图 %s 的区块跳转指向不存在的视图: %s" % (key, nav["view"]))
                for act in (sec.get("filters") or []):
                    if act.get("key") and act.get("demand") and act["demand"] not in ids:
                        problems.append("视图 %s 的筛选动作需求不存在: %s" % (key, act["demand"]))
        keys = [(rec.get("view") or {}).get("key") for rec in demands
                if (rec.get("view") or {}).get("key")]
        dup = sorted({k for k in keys if keys.count(k) > 1})
        if dup:
            problems.append("视图 key 重复: %s" % dup)
        self.assertEqual(problems, [], "视图规格越界: %s" % problems)

    @staticmethod
    def _view_keys(demands):
        return {(rec.get("view") or {}).get("key") for rec in demands
                if (rec.get("view") or {}).get("key")}

    def _check_action(self, key, act, ids, forms, keyed, problems):
        if act.get("demand") and act["demand"] not in ids:
            problems.append("视图 %s 的动作需求不存在: %s" % (key, act["demand"]))
        if act.get("modal") and act["modal"] not in forms:
            problems.append("视图 %s 引用了不存在的表单: %s" % (key, act["modal"]))
        after = act.get("after") or {}
        if after.get("view") and after["view"] not in keyed:
            problems.append("视图 %s 的动作去向指向不存在的视图: %s" % (key, after["view"]))

    def test_view_require_params_are_declared(self):
        """页面声明要参数，就必须在 params 里列出来；否则前端拿不到值，页面永远空壳。"""
        problems = []
        for rec in load_all():
            spec = rec.get("view") or {}
            if not spec.get("key"):
                continue
            params = set(spec.get("params") or [])
            for need in spec.get("require") or []:
                if need not in params:
                    problems.append("%s require %s 但 params 没有" % (spec["key"], need))
        self.assertEqual(problems, [], "视图参数声明越界: %s" % problems)

    def test_every_form_is_reachable_from_a_view_action(self):
        """表单规格不能只躺在目录里：必须至少被一条视图动作引用，否则用户点不到。"""
        forms, refs = set(), set()
        for rec in load_all():
            spec = rec.get("view") or {}
            for f in spec.get("forms") or []:
                if f.get("id"):
                    forms.add(f["id"])

        def walk(o):
            if isinstance(o, dict):
                if o.get("modal"):
                    refs.add(o["modal"])
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        for rec in load_all():
            walk(rec.get("view") or {})
        missing = sorted(forms - refs)
        self.assertEqual(missing, [], "这些表单没有任何入口动作: %s" % missing)

    def test_form_submit_targets_existing_views(self):
        """表单提交后的去向必须落地，不能指向空气。"""
        views = self._view_keys(load_all())
        problems = []
        for rec in load_all():
            for f in (rec.get("view") or {}).get("forms") or []:
                then = ((f.get("submit") or {}).get("then") or {})
                if then.get("view") and then["view"] not in views:
                    problems.append("%s 提交后指向不存在的视图: %s" % (f.get("id"), then["view"]))
        self.assertEqual(problems, [], "表单提交去向越界: %s" % problems)

    def test_checks_claim_only_existing_demands(self):
        """反过来：清单不许点名不存在的需求（需求下线后清单必须跟着改）。"""
        ids = {rec.get("id") for rec in load_all()}
        ghosts = sorted(claimed() - ids)
        self.assertEqual(ghosts, [], "验收清单点名了不存在的需求: %s" % ghosts)

    def test_expectation_holds(self):
        """真投一次：按 given 触发，调用顺序和载荷必须与预期一致。支持多组 cases。"""
        for rec in load_all():
            exp = rec.get("expect") or {}
            for case in _cases(rec):
                given = case["given"]
                routes = case["calls"]
                api = _Api(all_expected())
                ctx = _Ctx(api, _Storage())
                engine = _engine.Engine(ctx)
                if rec.get("callable"):
                    engine.run_callable(rec.get("id"), given.get("input") or {})
                    results = []
                else:
                    results = engine.dispatch(given.get("on"), given.get("event") or {})

                fired = [c["route"] for c in api.calls]
                position = 0
                for route in routes:
                    found = next((i for i in range(position, len(fired)) if fired[i] == route), None)
                    self.assertIsNotNone(found, "%s 预期调 %s，实际只调了 %s"
                                         % (rec.get("id"), routes, fired))
                    position = found + 1
                mine_results = [r for r in results if r.get("demand") == rec.get("id")]
                self.assertTrue(all(r.get("ok") for r in mine_results),
                                "%s 执行出现错误: %s" % (rec.get("id"), mine_results))

                scope = {"event": given.get("event") or {}, "hook": given.get("on"),
                         "input": given.get("input") or {}}
                for call in api.calls:
                    for key, expr in ((case["payload"].get(call["route"])) or {}).items():
                        self.assertEqual(
                            call["payload"].get(key), _lang.eval_expr(expr, scope),
                            "%s: %s 收到的 %s 与预期不符" % (rec.get("id"), call["route"], key))

    def test_no_route_fires_without_an_expectation(self):
        """这个点上任何被调起的服务，都必须属于某条需求的预期 —— 没有无主动作。"""
        known = set(all_expected())
        for rec in load_all():
            given = (rec.get("expect") or {}).get("given") or {}
            api = _Api(known)
            ctx = _Ctx(api, _Storage())
            _engine.Engine(ctx).dispatch(given.get("on"), given.get("event") or {})
            stray = sorted({c["route"] for c in api.calls} - known)
            self.assertEqual(stray, [], "%s 触发了没有预期解释的调用: %s" % (rec["id"], stray))

    def test_disabled_demand_is_silent(self):
        """下线就是下线：enabled=false 的需求在同一个点上不许再调服务。"""
        for rec in load_all():
            given = (rec.get("expect") or {}).get("given") or {}
            mine = (rec.get("expect") or {}).get("calls") or []
            api = _Api(mine)
            ctx = _Ctx(api, _Storage())
            engine = _engine.Engine(ctx)
            engine.set_enabled(rec["id"], False)
            engine.dispatch(given.get("on"), given.get("event") or {})
            fired = [c["route"] for c in api.calls]
            self.assertEqual([r for r in fired if r in mine], [],
                             "%s 下线后仍在执行（同一批里还有别人: %s）" % (rec["id"], fired))


if __name__ == "__main__":
    unittest.main(verbosity=2)
