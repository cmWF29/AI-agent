"""控制台纯函数与 IM 视图契约：先钉住时间、分组和既有控件，再允许动样式。

保护的对象不是某个 CSS 类名，而是三件用户能感知的事实：
1. 无效/零时间戳不能渲染成 1970 年，日期签用「今天/昨天/日期」短格式；
2. 同一发言人短时间内的连续消息要并成一组，超过窗口才重新显示头像与名字；
3. 工单群聊改成 IM 布局时，结单、语音、备注、澄清、待办、原始报文、成员卡一个都不能丢。
"""
from __future__ import annotations

import json
import os
import subprocess
import unittest
from pathlib import Path

import yaml

def _demand_flat(rec):
    """需求 yaml 的 what/how 两段式合回平面记录：所有读取入口都从这里过。"""
    if not isinstance(rec, dict) or not ("what" in rec or "how" in rec):
        return rec
    cached = globals().get("_DEMAND_SCHEMA_MOD")
    if cached is None:
        import importlib.util as _ilu
        import os as _os
        _d = _os.path.dirname(_os.path.abspath(__file__))
        while _d and not _os.path.isdir(_os.path.join(_d, "ai_new")):
            _n = _os.path.dirname(_d)
            if _n == _d:
                break
            _d = _n
        _p = _os.path.join(_d, "ai_new", "modules", "agent_common",
                           "demand_engine", "private", "_schema.py")
        _spec = _ilu.spec_from_file_location("_demand_schema_flat", _p)
        cached = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(cached)
        globals()["_DEMAND_SCHEMA_MOD"] = cached
    return cached.flatten(rec)

ROOT = Path(__file__).resolve().parents[4]
CONSOLE = ROOT / "ai_new" / "modules" / "agent" / "web" / "data" / "console"
DEMANDS = ROOT / "ai_new" / "modules" / "agent_common" / "demand_engine" / "data" / "demands"


def _view(name):
    return (_demand_flat(yaml.safe_load((DEMANDS / ("view-%s.yaml" % name)).read_text(encoding="utf-8")) or {})).get("view") or {}


def _console():
    return yaml.safe_load((ROOT / "ai_new" / "modules" / "agent_common" / "demand_engine"
                           / "data" / "console.yaml").read_text(encoding="utf-8")) or {}


NODE_PROBE = r"""
const fs = require('fs');
const vm = require('vm');
const store = new Map();
const box = {
  console,
  sessionStorage: {getItem: (k) => store.get(k) || null, setItem: (k, v) => store.set(k, v)},
  localStorage: {getItem: () => null, setItem: () => {}},
  window: {},
  document: {querySelector: () => null, querySelectorAll: () => [], addEventListener: () => {}},
  setTimeout, clearTimeout,
};
vm.createContext(box);
vm.runInContext(fs.readFileSync(process.env.RENDER_JS, 'utf8'), box);
vm.runInContext(fs.readFileSync(process.env.SPEC_JS, 'utf8'), box);
const now = Math.floor(Date.now() / 1000);
const out = {
  day0: box.dayLabelOf(0),
  day1: box.dayLabelOf(1),
  today: box.dayLabelOf(now),
  yesterday: box.dayLabelOf(now - 86400),
  time0: box.timeText(0),
  clock0: box.clockText(0),
  since0: box.since(0),
  since2m: box.since(now - 120),
  sinceY: box.since(now - 86400),
  chain2m: box.applyChain(now - 120, ['since'], {}),
  burst: [
    box.bubbleGroupBreak(now, now + 299),
    box.bubbleGroupBreak(now, now + 301),
    box.bubbleGroupBreak(0, now),
    box.bubbleGroupBreak(now, 0),
  ],
};
process.stdout.write(JSON.stringify(out));
"""


class ConsolePureTest(unittest.TestCase):
    def test_time_and_burst_pure_functions(self):
        env = dict(os.environ, RENDER_JS=str(CONSOLE / "render.js"),
                   SPEC_JS=str(CONSOLE / "spec.js"))
        out = subprocess.run(["node", "-e", NODE_PROBE], capture_output=True, text=True,
                             timeout=60, env=env)
        self.assertEqual(out.returncode, 0, out.stderr[-500:])
        got = json.loads(out.stdout)
        self.assertEqual(got["day0"], "")
        self.assertEqual(got["day1"], "")
        self.assertEqual(got["time0"], "")
        self.assertEqual(got["clock0"], "")
        self.assertEqual(got["since0"], "—")
        self.assertIn("今天", got["today"])
        self.assertIn("昨天", got["yesterday"])
        self.assertIn("分钟前", got["since2m"])
        self.assertIn("昨天", got["sinceY"])
        self.assertIn("分钟前", got["chain2m"])
        self.assertEqual(got["burst"], [False, True, True, True])

    def test_shared_status_labels_do_not_diverge_across_views(self):
        """同一状态词在多页出现时必须同名：状态可以多处声明，但不能各叫各的。"""
        seen = {}
        for path in DEMANDS.glob("view-*.yaml"):
            view = _demand_flat(yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("view") or {}
            for key, label in (view.get("labels") or {}).items():
                if key in seen:
                    self.assertEqual(seen[key][0], label,
                                     "%s 在 %s 与 %s 文案不一致" % (key, seen[key][1], path.name))
                else:
                    seen[key] = (label, path.name)
        self.assertEqual(seen["queued"][0], "排队中")

    def test_ticket_chat_is_im_but_keeps_every_control(self):
        view = _view("ticket-thread")
        self.assertEqual(view.get("presentation"), "im")
        kinds = [s.get("kind") for s in view.get("sections") or []]
        self.assertIn("chat", kinds)
        self.assertIn("composer", kinds)
        chat = next(s for s in view["sections"] if s.get("kind") == "chat")
        comp = next(s for s in view["sections"] if s.get("kind") == "composer")
        # IM 化只收显示层级，不允许把既有能力收掉
        for key in ("actions", "roles_source", "clarify_demand", "todos_label",
                    "wire_demand", "raw_chars", "hide_events", "hide_roles"):
            self.assertIn(key, chat, key)
        self.assertTrue(any(a.get("label") == "结单" for a in chat.get("actions") or []))
        self.assertIn("voice", comp)
        self.assertIn("actions", comp)
        self.assertIn("submit", comp)
        self.assertTrue(any(a.get("label") == "追加备注" for a in comp.get("actions") or []))
        self.assertEqual(comp.get("disabled_when"), "{thread.locked}")
        self.assertEqual(chat["actions"][0].get("disabled_when"), "{thread.locked}")
        self.assertEqual(chat["wire_demand"], "message-wire")
        self.assertTrue(chat.get("hide_events"))
        self.assertTrue(chat.get("hide_roles"))
        self.assertLessEqual(len(chat.get("meta") or []), 3)

    def test_projects_are_conversation_lists_and_workspace_is_folded_last(self):
        view = _view("projects-list")
        cards = [s for s in view.get("sections") or [] if s.get("kind") == "cards"]
        self.assertTrue(all(s.get("layout") == "deck" for s in cards[:2]))
        # 列表只换版式，动作不能消失
        self.assertEqual([a.get("label") for a in cards[0].get("actions") or []], ["改名", "归档", "删除"])
        self.assertEqual([a.get("label") for a in cards[1].get("actions") or []], ["删除"])

        detail = _view("project-detail")
        secs = detail.get("sections") or []
        self.assertEqual(secs[-1].get("kind"), "table")
        self.assertEqual(secs[-1].get("as"), "workspace")
        self.assertIn("fold", secs[-1])
        # 工单列表仍在，且仍是可点进工单的入口
        tickets = next(s for s in secs if s.get("as") == "tickets")
        self.assertEqual(tickets.get("on_click", {}).get("view"), "ticket")
        # 项目详情的写操作一个都不能因为排版而消失；归档后统一由 project.archived 置灰
        labels = [a.get("label") for a in detail.get("actions") or []]
        self.assertEqual(labels, ["项目路径", "重命名", "归档", "删除", "＋ 新建工单"])
        self.assertTrue(all("{project.archived}" in str(a.get("disabled_when") or "")
                            for a in detail.get("actions") or [] if a.get("label") != "删除"))
        # 工单总列表先给三格统计，再用网格让 3 张同屏；项目详情里的工单小列表仍保持堆叠卡
        ticket_secs = _view("tickets").get("sections") or []
        self.assertEqual(ticket_secs[0].get("kind"), "stats")
        cards = next(x for x in ticket_secs if x.get("kind") == "cards")
        self.assertEqual(cards.get("layout"), "grid")
        self.assertEqual(tickets.get("layout"), "deck")
        by_as = {x.get("as"): x for x in secs}
        self.assertEqual(by_as["queue"].get("layout"), "deck")
        for as_name in ("queue", "tickets", "positions", "skills", "ptools"):
            self.assertIn(as_name, by_as)
        for as_name in ("positions", "skills", "ptools"):
            acts = [a.get("label") for a in by_as[as_name].get("actions") or []]
            self.assertEqual(acts, ["禁用", "启用"])

    def test_copy_is_short_and_im_shell_exists(self):
        ui = _console().get("ui") or {}
        self.assertEqual(ui.get("raw_title"), "原文")
        self.assertEqual(ui.get("tool_group"), "工具 ×{}")
        self.assertEqual(ui.get("role_board"), "成员状态")
        html = (CONSOLE / "manage.html").read_text(encoding="utf-8")
        self.assertIn('body[data-presentation="im"]', html)
        self.assertIn('.view-head{display:none', html.replace(" ", ""))
        self.assertIn("ticket-grid:has(.vsec[data-kind=\"chat\"])", html)

    def test_p3_missing_view_render_contracts(self):
        """P3 missing 视图锚点：cards/kv/stack suffix、stack chips、stats/stack 标题。"""
        probe = r"""
const fs = require('fs');
const vm = require('vm');
const store = new Map();
const box = {
  console,
  sessionStorage: {getItem: (k) => store.get(k) || null, setItem: (k, v) => store.set(k, v)},
  localStorage: {getItem: () => null, setItem: () => {}},
  window: {},
  document: {querySelector: () => null, querySelectorAll: () => [], addEventListener: () => {}},
  setTimeout, clearTimeout,
};
vm.createContext(box);
vm.runInContext(fs.readFileSync(process.env.APP_JS, 'utf8'), box);
vm.runInContext(fs.readFileSync(process.env.RENDER_JS, 'utf8'), box);
vm.runInContext(fs.readFileSync(process.env.SPEC_JS, 'utf8'), box);
const cards = box.cardsHtml({
  items: [{title: '卡片', count: '3'}],
  meta: [{label: '数量', value: '{row.count}', suffix: '个'}],
}, {});
const kv = box.kvHtml({rows: [{label: '容量', value: '12', suffix: 'GB'}]}, {});
const stack = box.stackHtml({
  source: 'rows',
  fields: [{label: '标签', value: 'row.tags', chips: true, suffix: '项'}],
}, {rows: [{id: 's1', tags: ['a', 'b']}]});
const stats = box.sectionHtml({
  kind: 'stats', heading: '统计标题', rows: [{label: '总数', value: '2'}],
}, {}, 0);
const stackSection = box.sectionHtml({
  kind: 'stack', heading: '栈标题', source: 'rows', fields: [],
}, {rows: [{id: 's1'}]}, 0);
const emptyCards = box.cardsHtml({items: null, empty: {text: '坏输入空态'}}, {});
const emptyStack = box.stackHtml({source: 'rows', empty: {text: '无栈'}}, {rows: []});
const emptyKv = box.kvHtml({rows: []}, {});
process.stdout.write(JSON.stringify({cards, kv, stack, stats, stackSection, emptyCards, emptyStack, emptyKv}));
"""
        env = dict(os.environ, APP_JS=str(CONSOLE / "app.js"),
                   RENDER_JS=str(CONSOLE / "render.js"),
                   SPEC_JS=str(CONSOLE / "spec.js"))
        out = subprocess.run(["node", "-e", probe], capture_output=True, text=True,
                             timeout=60, env=env)
        self.assertEqual(out.returncode, 0, out.stderr[-800:])
        got = json.loads(out.stdout)
        self.assertIn("数量 3 个", got["cards"])
        self.assertIn("12 GB", got["kv"])
        self.assertIn('class="chip"', got["stack"])
        self.assertIn("a", got["stack"])
        self.assertIn("b", got["stack"])
        self.assertIn("项", got["stack"])
        self.assertIn("统计标题", got["stats"])
        self.assertIn("栈标题", got["stackSection"])
        self.assertIn("坏输入空态", got["emptyCards"])
        self.assertIn("无栈", got["emptyStack"])
        self.assertIn("<aside", got["emptyKv"])


if __name__ == "__main__":
    unittest.main()
