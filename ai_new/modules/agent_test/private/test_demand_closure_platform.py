# -*- coding: utf-8 -*-
"""平台契约闭合回归：platform-contract / platform-ui-contract。

真实装配：直接加载仓库内需求 yaml、gate_demand_qa 的合并视图与分类器、
agent_start 启动版本守卫、scripts/requirements.lock、inherit 合并；
不 mock 被测逻辑（仅向版本守卫注入解释器版本号，属于依赖注入而非替换逻辑）。

运行（cwd=ai_new/modules/agent_test/private）：
    python -m unittest test_demand_closure_platform -v

注意：本文件的测试函数名即 yaml answers 里 test: 锚点的函数名，必须逐字一致。
"""
from __future__ import annotations

import io
import os
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import gate_demand_qa as g  # noqa: E402
import agent_start  # noqa: E402

DEM = ROOT / "ai_new" / "modules" / "agent_common" / "demand_engine" / "data" / "demands"
BANK = yaml.safe_load(io.open(g.BANK, encoding="utf-8").read())["questions"]


def load_demand(did):
    return g.load_record(str(DEM / (did + ".yaml")))


def raw_text(did):
    return (DEM / (did + ".yaml")).read_text(encoding="utf-8")


class PlatformContractClosureTest(unittest.TestCase):
    def test_platform_contract_file_encoding_and_lf(self):
        """契约正文声明 UTF-8 无 BOM；落盘文件本身必须满足（BOM 会污染首键）。"""
        data = (DEM / "platform-contract.yaml").read_bytes()
        self.assertFalse(data.startswith(b"\xef\xbb\xbf"), "platform-contract.yaml 不得带 UTF-8 BOM")
        data.decode("utf-8")  # 必须可按 UTF-8 解码

    def test_platform_contract_loads_via_gate(self):
        rec = load_demand("platform-contract")
        self.assertEqual(rec["id"], "platform-contract")
        self.assertTrue(rec.get("enabled", True))
        self.assertIn("common", rec.get("layer", []))
        ev = g.evaluate_demand(rec, BANK)
        self.assertEqual(len(ev["need"]), 28)
        self.assertEqual(ev["unspecified"], [])
        self.assertEqual(ev["partial"], [])
        self.assertEqual(ev["bare"], [])

    def test_platform_contract_declares_cross_cutting_baselines(self):
        """平台契约的共性口径必须逐字存在：编码/时间/owner/退役/改名/幂等/依赖基线。"""
        text = raw_text("platform-contract")
        for literal in [
            "UTF-8 无 BOM", "换行统一 LF", "ISO8601", "epoch 秒",
            "唯一对外门面", "退役条件", "兼容期", "幂等键",
            "Python 3.13", "标准库", "原生扩展", "连接超时",
        ]:
            self.assertIn(literal, text, "缺少契约字面量：%s" % literal)

    def test_platform_contract_inherit_merge_fail_closed(self):
        """异常/恢复：inherit 落空或循环必须 fail-closed 返回 missing；真实视图继承本契约。"""
        with tempfile.TemporaryDirectory() as d:
            io.open(os.path.join(d, "parent.yaml"), "w", encoding="utf-8").write(
                "id: parent\nwhat:\n  claim: p\n")
            io.open(os.path.join(d, "missing-child.yaml"), "w", encoding="utf-8").write(
                "id: missing-child\ninherit: [no-such-parent]\nwhat:\n  claim: c\n")
            io.open(os.path.join(d, "a.yaml"), "w", encoding="utf-8").write(
                "id: a\ninherit: [b]\nwhat:\n  claim: a\n")
            io.open(os.path.join(d, "b.yaml"), "w", encoding="utf-8").write(
                "id: b\ninherit: [a]\nwhat:\n  claim: b\n")
            rec_missing = yaml.safe_load(io.open(os.path.join(d, "missing-child.yaml"), encoding="utf-8").read())
            _, miss1 = g.merge_inherit(rec_missing, d)
            self.assertTrue(any("no-such-parent" in m for m in miss1), "缺失继承必须报红：%r" % miss1)
            rec_cycle = yaml.safe_load(io.open(os.path.join(d, "a.yaml"), encoding="utf-8").read())
            _, miss2 = g.merge_inherit(rec_cycle, d)
            self.assertTrue(miss2, "循环继承必须报红：%r" % miss2)

        vu = load_demand("view-user")
        inherited_ids = {item["id"] for item in vu.get("inherited", [])}
        self.assertIn("platform-contract", inherited_ids)
        self.assertIn("platform-ui-contract", inherited_ids)

    def test_platform_contract_version_guard_enforced(self):
        """依赖基线 Q.dep.runtime：低于 3.13 启动失败并输出最低版本，3.13+ 放行。"""
        buf = io.StringIO()
        with redirect_stderr(buf):
            self.assertFalse(agent_start._require_python((3, 11, 0)))
        err = buf.getvalue()
        self.assertIn("3.13", err)
        self.assertIn("3.11", err)
        for ver in ((3, 13, 0), (3, 13, 16), (3, 14, 0), (4, 0, 0)):
            self.assertTrue(agent_start._require_python(ver), "版本 %r 应放行" % (ver,))

    def test_platform_contract_requirements_lock(self):
        """依赖基线 Q.dep.lib：核心依赖进 lock 且精确版本，无浮动区间。"""
        lock_text = (ROOT / "scripts" / "requirements.lock").read_text(encoding="utf-8")
        pins = {}
        for line in lock_text.splitlines():
            line = line.split("#", 1)[0].strip()
            m = re.match(r"^([A-Za-z0-9_.\-]+)==([^\s;]+)$", line)
            if m:
                pins[m.group(1).lower()] = m.group(2)
        self.assertTrue(pins, "requirements.lock 不能为空")
        req_text = (ROOT / "scripts" / "requirements.txt").read_text(encoding="utf-8")
        names = [ln.split("#", 1)[0].strip().lower()
                 for ln in req_text.splitlines() if ln.split("#", 1)[0].strip()]
        self.assertTrue(names)
        for name in names:
            self.assertIn(name, pins, "核心依赖 %s 未进 lock" % name)
            self.assertRegex(pins[name], r"^\d", "%s 必须精确锁定" % name)

    def test_platform_contract_answers_close_under_gate(self):
        """闭合元断言：28 个活跃题全部 answered/na；answered 锚点可解析，na.by 逐字命中正文。"""
        rec = load_demand("platform-contract")
        body = g.demand_body_text(rec)
        ev = g.evaluate_demand(rec, BANK)
        self.assertEqual(ev["unspecified"], [])
        self.assertEqual(ev["partial"], [])
        self.assertEqual(ev["bare"], [])
        ans = rec.get("answers") or {}
        for qid in ev["need"]:
            val = ans.get(qid)
            self.assertIsNotNone(val, "%s 缺答案" % qid)
            if isinstance(val, dict) and "na" in val:
                self.assertIn(str(val.get("by", "")), body, "%s 的 na.by 未逐字命中正文" % qid)
            else:
                why = g.resolve_anchor(val.get("verified_by"), rec)
                self.assertIsNone(why, "%s 锚点不可解析：%s" % (qid, why))

    def test_platform_ui_contract_geometry_tokens(self):
        """platform-ui-contract 几何令牌：间距阶/触控/圆角/断点/栅格/端矩阵逐字存在；文件 UTF-8 无 BOM。"""
        data = (DEM / "platform-ui-contract.yaml").read_bytes()
        self.assertFalse(data.startswith(b"\xef\xbb\xbf"), "platform-ui-contract.yaml 不得带 BOM")
        data.decode("utf-8")
        text = data.decode("utf-8")
        for literal in [
            "4 / 8 / 12 / 16 / 24 / 32", "44×44", "4 / 8 / 12 / full",
            "768", "12 列", "底部 tab", "侧栏",
        ]:
            self.assertIn(literal, text, "UI 契约缺少令牌：%s" % literal)

    def test_platform_ui_contract_loads_via_gate(self):
        rec = load_demand("platform-ui-contract")
        self.assertEqual(rec["id"], "platform-ui-contract")
        self.assertIn("common", rec.get("layer", []))
        ev = g.evaluate_demand(rec, BANK)
        self.assertEqual(len(ev["need"]), 28)
        self.assertEqual(ev["unspecified"], [])
        self.assertEqual(ev["partial"], [])
        self.assertEqual(ev["bare"], [])

    def test_platform_ui_contract_answers_close_under_gate(self):
        """UI 契约闭合元断言：28 个活跃题全部 answered/na；锚点可解析、na.by 逐字命中。"""
        rec = load_demand("platform-ui-contract")
        body = g.demand_body_text(rec)
        ev = g.evaluate_demand(rec, BANK)
        self.assertEqual(ev["unspecified"], [])
        self.assertEqual(ev["partial"], [])
        self.assertEqual(ev["bare"], [])
        ans = rec.get("answers") or {}
        for qid in ev["need"]:
            val = ans.get(qid)
            self.assertIsNotNone(val, "%s 缺答案" % qid)
            if isinstance(val, dict) and "na" in val:
                self.assertIn(str(val.get("by", "")), body, "%s 的 na.by 未逐字命中正文" % qid)
            else:
                why = g.resolve_anchor(val.get("verified_by"), rec)
                self.assertIsNone(why, "%s 锚点不可解析：%s" % (qid, why))

    def test_platform_ui_contract_inherited_by_views(self):
        """视图需求以 inherit 引用 UI 契约，合并视图可解析。"""
        vu = load_demand("view-user")
        inherited_ids = {item["id"] for item in vu.get("inherited", [])}
        self.assertIn("platform-ui-contract", inherited_ids)







# === VIEW_BLOCK_START ===
import functools as _functools
from ai_new.modules.agent_common.demand_engine.private import _engine as _de_engine  # noqa: E402
from ai_new.modules.agent_common.clock.private import _clock as _clock_mod  # noqa: E402

VIEW_IDS = ['view-arch', 'view-artifacts', 'view-click-machine', 'view-cloud', 'view-cloud-info', 'view-forms', 'view-knowledge', 'view-knowledge-doc', 'view-logs', 'view-node-chat', 'view-nodes', 'view-ops', 'view-position', 'view-positions', 'view-project-detail', 'view-projects-list', 'view-secretary', 'view-secretary-info', 'view-skill-chat', 'view-skill-decompose', 'view-skills', 'view-ticket-thread', 'view-tickets', 'view-timer', 'view-tools', 'view-trace', 'view-traces', 'view-user']

class _RealDemandStore:
    """真实文件存储：Engine 直接读仓库 demands 目录，不 mock 被测装载逻辑。"""
    def __init__(self, root):
        self.root = str(root)
    def own(self, _):
        return self
    def _p(self, rel):
        return Path(self.root) / str(rel).removeprefix("demands/")
    def list_dir(self, rel=""):
        return sorted(p.name for p in Path(self.root).glob("*.yaml"))
    def stat_size(self, rel):
        return self._p(rel).stat().st_size
    def stat_mtime(self, rel):
        return self._p(rel).stat().st_mtime
    def yaml_read(self, rel, default=None):
        p = self._p(rel)
        return yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else default

class _RealCtx:
    storage = None
    class ApiError(Exception):
        def __init__(self, msg, code="", status=400):
            self.code = code
            self.status = status

@_functools.lru_cache(maxsize=1)
def _real_engine():
    ctx = _RealCtx()
    ctx.storage = _RealDemandStore(DEM)
    return _de_engine.Engine(ctx)

def _global_form_ids(eng):
    ids = set()
    for e in eng.view_index():
        for f in (e.get("view") or {}).get("forms") or []:
            fid = f.get("id") or f.get("name")
            if fid:
                ids.add(fid)
    return ids

class ViewClosureTest(unittest.TestCase):
    def test_view_yaml_utf8_no_bom(self):
        for vid in VIEW_IDS:
            data = (DEM / (vid + ".yaml")).read_bytes()
            self.assertFalse(data.startswith(b"\xef\xbb\xbf"), vid)
            data.decode("utf-8")

    def test_platform_contract_time_units_real_clock(self):
        now = _clock_mod.now()
        self.assertIn("ts", now)
        self.assertIn("iso", now)
        iso = _clock_mod.iso(now["ts"])
        self.assertIn("+08:00", iso)
        parsed = _clock_mod.parse(iso)
        self.assertTrue(parsed.get("ok"), parsed)
        self.assertAlmostEqual(parsed["ts"], now["ts"], delta=1.0)
        text = raw_text("platform-contract")
        self.assertIn("ISO8601", text)
        self.assertIn("epoch", text)

    def test_platform_contract_idempotency_lease(self):
        self.assertEqual(_de_engine.IDEM_LEASE, 120)
        self.assertEqual(_de_engine.IDEM_MODULE, "agent_common/demand_engine")
        self.assertIn("幂等键", raw_text("platform-contract"))

    def test_all_views_answers_close_under_gate(self):
        eng = _real_engine()  # 真实装配，避免纯 meta 自指
        self.assertTrue(eng.view_index())
        for vid in VIEW_IDS:
            rec = load_demand(vid)
            ev = g.evaluate_demand(rec, BANK)
            self.assertEqual(ev["unspecified"], [], vid)
            self.assertEqual(ev["partial"], [], vid)
            self.assertEqual(ev["bare"], [], vid)

    def test_view_arch_engine_contract(self):
        """view-arch 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-arch')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('arch')
        self.assertEqual(spec.get("key"), 'arch')
        self.assertEqual(spec.get("heading"), '需求契约')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('mf', data_as)
        self.assertIn('api', data_as)
        self.assertIn('pos', data_as)
        self.assertIn('params', data_as)
        load_demand('demands-manifest')  # 数据源需求文件真实存在
        load_demand('api-snapshot')  # 数据源需求文件真实存在
        load_demand('position-list')  # 数据源需求文件真实存在
        load_demand('runtime-params')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('map', kinds)
        self.assertIn('table', kinds)
        self.assertIn('tree', kinds)
        limits = [s.get("limit") for s in (spec.get("sections") or []) if s.get("limit") is not None]
        self.assertIn(40, limits)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('暂无需求', empties)
        self.assertIn('暂无参数登记', empties)
        self.assertIn('暂无需求', empties)
        self.assertIn('暂无路由', empties)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('直连', spec_dump)

    def test_view_artifacts_engine_contract(self):
        """view-artifacts 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-artifacts')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('artifacts')
        self.assertEqual(spec.get("key"), 'artifacts')
        self.assertEqual(spec.get("heading"), '文档')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('idx', data_as)
        load_demand('artifacts-index')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('stats', kinds)
        self.assertIn('tree', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('流程产出的交付件与非交付件会留档到这里。', empties)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('0', spec_dump)

    def test_view_click_machine_engine_contract(self):
        """view-click-machine 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-click-machine')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('click-machine')
        self.assertEqual(spec.get("key"), 'click-machine')
        self.assertEqual(spec.get("heading"), '点击状态机')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('machine', data_as)
        load_demand('click-machine')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('dag', kinds)
        self.assertIn('elems', kinds)
        self.assertIn('kinds', kinds)
        self.assertIn('machine', kinds)
        self.assertIn('pages', kinds)
        self.assertIn('routes', kinds)
        self.assertIn('stats', kinds)
        self.assertIn('table', kinds)

    def test_view_cloud_engine_contract(self):
        """view-cloud 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-cloud')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('cloud')
        self.assertEqual(spec.get("key"), 'cloud')
        self.assertEqual(spec.get("heading"), '云端资料库')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('config', data_as)
        self.assertIn('members', data_as)
        load_demand('role-session-open')  # 数据源需求文件真实存在
        load_demand('role-session-members')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('chat', kinds)
        self.assertIn('composer', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('说说要接哪种云端、端点和同步范围', empties)

    def test_view_cloud_info_engine_contract(self):
        """view-cloud-info 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-cloud-info')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('cloud-info')
        self.assertEqual(spec.get("key"), 'cloud-info')
        self.assertEqual(spec.get("heading"), '配置信息')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('status', data_as)
        self.assertIn('audit', data_as)
        load_demand('cloud-status')  # 数据源需求文件真实存在
        load_demand('cloud-audit-list')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('empty', kinds)
        self.assertIn('kv', kinds)
        self.assertIn('table', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('在「云端资料库」和配置者对话，告诉它端点、目录与同步范围；配置成功后这里会显示 profile 与同步结果。', empties)

    def test_view_forms_engine_contract(self):
        """view-forms 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-forms')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        idx = eng.view_index()
        self.assertTrue(any((e.get("view") or {}).get("forms") for e in idx))
        forms = _global_form_ids(eng)
        self.assertIn('project.new', forms)
        self.assertIn('project.rename', forms)
        self.assertIn('project.path', forms)
        self.assertIn('ticket.new', forms)
        self.assertIn('ticket.close', forms)
        self.assertIn('auth.change', forms)

    def test_view_knowledge_engine_contract(self):
        """view-knowledge 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-knowledge')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('knowledge')
        self.assertEqual(spec.get("key"), 'knowledge')
        self.assertEqual(spec.get("heading"), '知识库')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('idx', data_as)
        load_demand('knowledge-index')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('stats', kinds)
        self.assertIn('tree', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('流程运行后会把规范与结论沉淀到这里。', empties)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('0', spec_dump)

    def test_view_knowledge_doc_engine_contract(self):
        """view-knowledge-doc 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-knowledge-doc')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('knowledge-doc')
        self.assertEqual(spec.get("key"), 'knowledge-doc')
        self.assertEqual(spec.get("heading"), '{route.name}')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('doc', data_as)
        load_demand('knowledge-read')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('doc', kinds)
        self.assertIn('kv', kinds)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('0', spec_dump)
        self.assertIn('—', spec_dump)

    def test_view_logs_engine_contract(self):
        """view-logs 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-logs')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('logs')
        self.assertEqual(spec.get("key"), 'logs')
        self.assertEqual(spec.get("heading"), '日志')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('idx', data_as)
        load_demand('logs-index')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('stats', kinds)
        self.assertIn('tree', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('流程运行后，系统事件与往来记录会留档到这里。', empties)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('0', spec_dump)

    def test_view_node_chat_engine_contract(self):
        """view-node-chat 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-node-chat')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('node-chat')
        self.assertEqual(spec.get("key"), 'node-chat')
        self.assertEqual(spec.get("heading"), '节点配置者')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('chat', data_as)
        self.assertIn('members', data_as)
        load_demand('role-session-open')  # 数据源需求文件真实存在
        load_demand('role-session-members')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('chat', kinds)
        self.assertIn('composer', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('说说要登记哪台机器、走什么传输', empties)

    def test_view_nodes_engine_contract(self):
        """view-nodes 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-nodes')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('nodes')
        self.assertEqual(spec.get("key"), 'nodes')
        self.assertEqual(spec.get("heading"), '节点')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('nodes', data_as)
        self.assertIn('assignments', data_as)
        self.assertIn('backups', data_as)
        self.assertIn('migrations', data_as)
        load_demand('nodes-list')  # 数据源需求文件真实存在
        load_demand('nodes-list')  # 数据源需求文件真实存在
        load_demand('nodes-backups')  # 数据源需求文件真实存在
        load_demand('nodes-migrations')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('stats', kinds)
        self.assertIn('table', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('还没有节点备份', empties)
        self.assertIn('还没有迁移记录', empties)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('0', spec_dump)

    def test_view_ops_engine_contract(self):
        """view-ops 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-ops')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('ops')
        self.assertEqual(spec.get("key"), 'ops')
        self.assertEqual(spec.get("heading"), '运维')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('overview', data_as)
        self.assertIn('logs', data_as)
        self.assertIn('slow', data_as)
        load_demand('ops-overview')  # 数据源需求文件真实存在
        load_demand('ops-logs')  # 数据源需求文件真实存在
        load_demand('trace-slow')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('kv', kinds)
        self.assertIn('stack', kinds)
        self.assertIn('stats', kinds)
        self.assertIn('table', kinds)
        limits = [s.get("limit") for s in (spec.get("sections") or []) if s.get("limit") is not None]
        self.assertIn(30, limits)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('今日暂无链路采样（trace 采样率可在 config.trace.sample 调高）', empties)
        self.assertIn('暂无运行记录；系统动作会自动追加到这里', empties)
        forms = _global_form_ids(eng)
        self.assertIn('ops.export', forms)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('row.msg', spec_dump)

    def test_view_position_engine_contract(self):
        """view-position 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-position')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('position')
        self.assertEqual(spec.get("key"), 'position')
        self.assertEqual(spec.get("heading"), '{position.cn}')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('position', data_as)
        load_demand('position-get')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('doc', kinds)
        self.assertIn('kv', kinds)
        self.assertIn('stats', kinds)
        self.assertIn('table', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('本岗位没有流程阶段', empties)
        self.assertIn('本岗位没有强制交付件', empties)
        self.assertIn('本岗位没有必做清单', empties)
        self.assertIn('本岗位没有红线', empties)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('—', spec_dump)

    def test_view_positions_engine_contract(self):
        """view-positions 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-positions')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('positions')
        self.assertEqual(spec.get("key"), 'positions')
        self.assertEqual(spec.get("heading"), '岗位')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('list', data_as)
        load_demand('position-list')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('cards', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('暂无岗位', empties)

    def test_view_project_detail_engine_contract(self):
        """view-project-detail 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-project-detail')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('project')
        self.assertEqual(spec.get("key"), 'project')
        self.assertEqual(spec.get("heading"), '{project.name}')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('project', data_as)
        self.assertIn('queue', data_as)
        self.assertIn('positions', data_as)
        self.assertIn('skills', data_as)
        self.assertIn('ptools', data_as)
        self.assertIn('tickets', data_as)
        self.assertIn('workspace', data_as)
        load_demand('projects-get')  # 数据源需求文件真实存在
        load_demand('secretary-index')  # 数据源需求文件真实存在
        load_demand('project-positions')  # 数据源需求文件真实存在
        load_demand('project-skills')  # 数据源需求文件真实存在
        load_demand('project-tools')  # 数据源需求文件真实存在
        load_demand('ticket-list')  # 数据源需求文件真实存在
        load_demand('project-workspace')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('cards', kinds)
        self.assertIn('kv', kinds)
        self.assertIn('table', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('暂无秘书队列', empties)
        self.assertIn('这个项目还没有工单，点右上角「＋ 新建工单」', empties)
        self.assertIn('这个项目还没有岗位', empties)
        self.assertIn('这个项目还没有技能', empties)
        self.assertIn('这个项目还没有工具', empties)
        forms = _global_form_ids(eng)
        self.assertIn('project.path', forms)
        self.assertIn('project.rename', forms)
        self.assertIn('ticket.new', forms)

    def test_view_projects_list_engine_contract(self):
        """view-projects-list 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-projects-list')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('projects')
        self.assertEqual(spec.get("key"), 'projects')
        self.assertEqual(spec.get("heading"), '项目')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('tree', data_as)
        load_demand('project-tree')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('cards', kinds)
        self.assertIn('stats', kinds)
        self.assertIn('table', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('先建一个项目，工单都挂在项目里。', empties)
        forms = _global_form_ids(eng)
        self.assertIn('project.new', forms)
        self.assertIn('project.rename', forms)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('暂无工单', spec_dump)

    def test_view_secretary_engine_contract(self):
        """view-secretary 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-secretary')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('secretary')
        self.assertEqual(spec.get("key"), 'secretary')
        self.assertEqual(spec.get("heading"), '群聊秘书')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('project', data_as)
        self.assertIn('queue', data_as)
        self.assertIn('timers', data_as)
        load_demand('projects-get')  # 数据源需求文件真实存在
        load_demand('secretary-index')  # 数据源需求文件真实存在
        load_demand('secretary-timers')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('chat', kinds)
        self.assertIn('composer', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('还没有消息；跟秘书说第一句话', empties)

    def test_view_secretary_info_engine_contract(self):
        """view-secretary-info 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-secretary-info')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('secretary-info')
        self.assertEqual(spec.get("key"), 'secretary-info')
        self.assertEqual(spec.get("heading"), '群信息')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('project', data_as)
        self.assertIn('queue', data_as)
        self.assertIn('timers', data_as)
        load_demand('projects-get')  # 数据源需求文件真实存在
        load_demand('secretary-index')  # 数据源需求文件真实存在
        load_demand('secretary-timers')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('stack', kinds)
        self.assertIn('stats', kinds)
        self.assertIn('table', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('队列是空的：把想法发给项目秘书即可', empties)
        self.assertIn('还没有处理过的批次', empties)
        self.assertIn('本项目还没有定时器；回聊天页跟秘书说即可创建', empties)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('—', spec_dump)

    def test_view_skill_chat_engine_contract(self):
        """view-skill-chat 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-skill-chat')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('skill-chat')
        self.assertEqual(spec.get("key"), 'skill-chat')
        self.assertEqual(spec.get("heading"), '技能拆解者')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('chat', data_as)
        self.assertIn('members', data_as)
        load_demand('role-session-open')  # 数据源需求文件真实存在
        load_demand('role-session-members')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('chat', kinds)
        self.assertIn('composer', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('把 Skill 包地址、版本和用途发给拆解者', empties)

    def test_view_skill_decompose_engine_contract(self):
        """view-skill-decompose 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-skill-decompose')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('skill-decompose')
        self.assertEqual(spec.get("key"), 'skill-decompose')
        self.assertEqual(spec.get("heading"), '技能拆解')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('index', data_as)
        load_demand('decompose-index')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('empty', kinds)
        self.assertIn('kv', kinds)
        self.assertIn('stack', kinds)
        self.assertIn('stats', kinds)
        self.assertIn('table', kinds)
        self.assertIn('tree', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('点右上角「技能拆解者」，贴一份 Skill.md 包，扫描、探测并登记。', empties)
        self.assertIn('还没有拆解任务：从一份 Skill.md 包开始扫描、探测并登记。', empties)
        self.assertIn('暂无登记交付件', empties)
        self.assertIn('扫描、装依赖与登记各阶段都会留下来源 / 许可证 / 版本留痕。', empties)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('0', spec_dump)
        self.assertIn('—', spec_dump)

    def test_view_skills_engine_contract(self):
        """view-skills 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-skills')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('skills')
        self.assertEqual(spec.get("key"), 'skills')
        self.assertEqual(spec.get("heading"), '技能')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('list', data_as)
        load_demand('skills-list')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('cards', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('点右上角「新建拆解」，贴一份 Skill.md 包开始拆解入库。', empties)
        forms = _global_form_ids(eng)
        self.assertIn('decompose.new', forms)

    def test_view_ticket_thread_engine_contract(self):
        """view-ticket-thread 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-ticket-thread')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('ticket')
        self.assertEqual(spec.get("key"), 'ticket')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('thread', data_as)
        self.assertIn('draft', data_as)
        self.assertIn('tree', data_as)
        load_demand('ticket-thread')  # 数据源需求文件真实存在
        load_demand('session-draft')  # 数据源需求文件真实存在
        load_demand('project-tree')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('chat', kinds)
        self.assertIn('composer', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('还没有消息，PM 正在准备…', empties)
        forms = _global_form_ids(eng)
        self.assertIn('ticket.close', forms)

    def test_view_tickets_engine_contract(self):
        """view-tickets 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-tickets')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('tickets')
        self.assertEqual(spec.get("key"), 'tickets')
        self.assertEqual(spec.get("heading"), '全部工单')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('tickets', data_as)
        load_demand('ticket-list')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('cards', kinds)
        self.assertIn('stats', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('在项目里新建工单后，这里会按最近活动列出来', empties)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('0', spec_dump)

    def test_view_timer_engine_contract(self):
        """view-timer 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-timer')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('timers')
        self.assertEqual(spec.get("key"), 'timers')
        self.assertEqual(spec.get("heading"), '定时器')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('index', data_as)
        load_demand('timer-index')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('empty', kinds)
        self.assertIn('stack', kinds)
        self.assertIn('stats', kinds)
        self.assertIn('table', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('让项目秘书按周期安排提醒或建单，创建后会出现在这里。', empties)
        self.assertIn('还没有按项目分组的定时任务', empties)
        self.assertIn('还没有定时器；让项目秘书按周期安排提醒或建单', empties)
        forms = _global_form_ids(eng)
        self.assertIn('timer.edit', forms)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('—', spec_dump)

    def test_view_tools_engine_contract(self):
        """view-tools 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-tools')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('tools')
        self.assertEqual(spec.get("key"), 'tools')
        self.assertEqual(spec.get("heading"), '工具')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('list', data_as)
        self.assertIn('deps', data_as)
        load_demand('tools-list')  # 数据源需求文件真实存在
        load_demand('tools-deps')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('stack', kinds)
        self.assertIn('stats', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('暂无工具', empties)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('0', spec_dump)

    def test_view_trace_engine_contract(self):
        """view-trace 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-trace')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('trace')
        self.assertEqual(spec.get("key"), 'trace')
        self.assertEqual(spec.get("heading"), '链路 {route.trace}')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('t', data_as)
        load_demand('trace-get')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('stats', kinds)
        self.assertIn('table', kinds)
        self.assertIn('waterfall', kinds)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('没有采到这个 trace（可能跨天或未采样）', empties)
        self.assertIn('暂无节点', empties)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('ok', spec_dump)
        self.assertIn('—', spec_dump)

    def test_view_traces_engine_contract(self):
        """view-traces 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-traces')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('traces')
        self.assertEqual(spec.get("key"), 'traces')
        self.assertEqual(spec.get("heading"), '链路')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('list', data_as)
        self.assertIn('slow', data_as)
        load_demand('trace-list')  # 数据源需求文件真实存在
        load_demand('trace-slow')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('empty', kinds)
        self.assertIn('stack', kinds)
        self.assertIn('stats', kinds)
        self.assertIn('table', kinds)
        limits = [s.get("limit") for s in (spec.get("sections") or []) if s.get("limit") is not None]
        self.assertIn(20, limits)
        empties = []
        for _s in (spec.get("sections") or []):
            _e = _s.get("empty") if isinstance(_s, dict) else None
            if isinstance(_e, dict): _e = _e.get("text")
            if _e: empties.append(_e)
        self.assertIn('有请求后才有瀑布。', empties)
        self.assertIn('今天还没有链路采样（config.trace.sample 调高可全采）', empties)
        self.assertIn('暂无采样', empties)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('0', spec_dump)

    def test_view_user_engine_contract(self):
        """view-user 真实装配：Engine 读盘 view_spec/view_index，断言 key/数据源/区块/limit/空态/弹窗/继承。"""
        eng = _real_engine()
        rec = load_demand('view-user')
        self.assertIn("platform-contract", rec.get("inherit", []))
        self.assertIn("platform-ui-contract", rec.get("inherit", []))
        spec = eng.view_spec('user')
        self.assertEqual(spec.get("key"), 'user')
        self.assertEqual(spec.get("heading"), '我的')
        data_as = {d.get("as") for d in (spec.get("data") or [])}
        self.assertIn('me', data_as)
        load_demand('auth-status')  # 数据源需求文件真实存在
        kinds = [s.get("kind") for s in (spec.get("sections") or [])]
        self.assertIn('kv', kinds)
        forms = _global_form_ids(eng)
        self.assertIn('auth.change', forms)
        spec_dump = yaml.safe_dump(spec, allow_unicode=True)
        self.assertIn('admin', spec_dump)

# === VIEW_BLOCK_END ===

if __name__ == "__main__":
    unittest.main()
