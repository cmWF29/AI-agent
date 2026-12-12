"""view-project-detail queue 字面卡空态可达性回归。

queue 区块是“字面量单卡 + empty.text”混合规格；队列数据缺失/为空时必须渲染
empty.text，非空时仍渲染入口卡。前端只做呈现判断，不转换队列字段口径。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

CONSOLE = ROOT / "ai_new" / "modules" / "agent" / "web" / "data" / "console"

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
vm.runInContext(fs.readFileSync(process.env.APP_JS, 'utf8'), box);
vm.runInContext(fs.readFileSync(process.env.RENDER_JS, 'utf8'), box);
vm.runInContext(fs.readFileSync(process.env.SPEC_JS, 'utf8'), box);
const sec = {
  as: 'queue',
  layout: 'deck',
  items: [{title: '群聊秘书', sub: '{data.queue.counts.pending} 待处理 · {data.queue.counts.processing} 处理中'}],
  on_click: {view: 'secretary', params: {project: '{route.project}'}},
  empty: {text: '秘书队列读取失败，点开仍可查看'},
};
const base = {route: {project: 'P'}, data: {}, cache: {}, fields: {}, row: null};
const cases = {
  missing: box.cardsHtml(sec, base),
  emptyMessages: box.cardsHtml(sec, {...base, data: {queue: {messages: []}}}),
  zeroCounts: box.cardsHtml(sec, {...base, data: {queue: {counts: {pending: 0, processing: 0}}}}),
  nonEmptyMessages: box.cardsHtml(sec, {...base, data: {queue: {messages: [{msg_id: 'm1'}]}}}),
  positiveCounts: box.cardsHtml(sec, {...base, data: {queue: {counts: {pending: 1, processing: 0}}}}),
};
process.stdout.write(JSON.stringify(cases));
"""


class ProjectQueueEmptyTest(unittest.TestCase):
    def test_queue_empty_text_reachable_and_nonempty_card_rendered(self):
        env = dict(os.environ, APP_JS=str(CONSOLE / "app.js"),
                   RENDER_JS=str(CONSOLE / "render.js"),
                   SPEC_JS=str(CONSOLE / "spec.js"))
        proc = subprocess.run(["node", "-e", NODE_PROBE], capture_output=True,
                              text=True, timeout=60, env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr[-1200:])
        got = json.loads(proc.stdout)
        for key in ("missing", "emptyMessages", "zeroCounts"):
            self.assertIn("秘书队列读取失败，点开仍可查看", got[key], key)
            self.assertNotIn("群聊秘书", got[key], key)
            self.assertIn("data-go=", got[key], key)
        for key in ("nonEmptyMessages", "positiveCounts"):
            self.assertIn("群聊秘书", got[key], key)
            self.assertIn("data-go=", got[key], key)
            self.assertIn("data-clk=\"card_open\"", got[key], key)


if __name__ == "__main__":
    unittest.main()
