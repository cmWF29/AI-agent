"""L9 前端真实浏览器层（#41）：用 chromium 打开真实控制台，只断言用户能看见的行为。

覆盖：首屏无 JS 报错、增量挂载（容器与消息节点原地保留）、滚动位置不被打断、
401 失败态可见、并发翻页不串页、反复刷新后 DOM 规模收敛。

没有 playwright 或 chromium 时整层 skip（本地与 CI 结论一致，只是不判红）；
装了就跑真浏览器，不做"假 DOM"。
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ai_new.modules.agent_common.boot.private._boot import _build as build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from _fixtures import stage, write_config  # noqa: E402

CHROME = os.environ.get("CHROME", "/usr/local/bin/chromium")


def _browser_ready() -> bool:
    try:
        from playwright.sync_api import sync_playwright  # noqa: F401
    except Exception:  # noqa: BLE001
        return False
    return Path(CHROME).exists() or shutil.which("chromium") is not None


@unittest.skipUnless(_browser_ready(), "没有 playwright 或 chromium，浏览器层跳过")
class HeadlessTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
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
        cls.port = cls.ctx.http.server_address[1]
        cls.base = "http://127.0.0.1:%d" % cls.port
        from playwright.sync_api import sync_playwright
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(
            executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])

    @classmethod
    def tearDownClass(cls):
        try:
            cls.browser.close()
        finally:
            cls.pw.stop()
            cls.ctx.http.shutdown()
            cls.ctx.http.server_close()
            os.environ.pop("AI_NEW_DATA", None)
            cls.tmp.cleanup()

    def _page(self):
        """开一页并注入令牌：控制台从 localStorage 取令牌，注入比登录流程更接近真实。"""
        ctx = self.browser.new_context()
        ctx.add_cookies([{"name": "hive_token", "value": "t", "url": self.base}])
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.add_init_script("localStorage.setItem('ai_new_token', 't')")
        page.goto(self.base + "/manage.html", wait_until="domcontentloaded")
        page.wait_for_selector("#view-body .view-scroll", timeout=15000)
        return page, errs

    def test_first_paint_has_no_js_errors(self):
        page, errs = self._page()
        try:
            self.assertEqual([e for e in errs if "favicon" not in e], [],
                             "首屏不许有 JS 报错: %r" % (errs,))
            self.assertGreater(page.locator("#view-body .vsec").count(), 0, "首屏必须画出区块")
        finally:
            page.context.close()

    def test_incremental_mount_keeps_container_and_nodes(self):
        """刷新一次不许把整套 DOM 换掉：容器与消息节点原地保留才算增量。"""
        page, _errs = self._page()
        try:
            page.evaluate("""() => {
              const s = document.querySelector('#view-body .view-scroll');
              const chat = document.querySelector('#view-body .chat');
              s && (s.dataset.mark = 'keep');
              chat && (chat.dataset.mark = 'keep');
              window.__nodesBefore = chat ? chat.querySelectorAll('*').length : 0;
            }""")
            page.evaluate("() => render({ keepBanner: true })")
            page.wait_for_timeout(600)
            marks = page.evaluate("""() => {
              const s = document.querySelector('#view-body .view-scroll');
              const c = document.querySelector('#view-body .chat');
              return {
                scroll: s ? (s.dataset.mark || '') : 'no-scroll',
                chat: c ? (c.dataset.mark || '') : 'no-chat',
                nodes: c ? c.querySelectorAll('*').length : 0,
              };
            }""")
            self.assertEqual(marks["scroll"], "keep", "滚动容器不许被整段替换")
            if marks["chat"] != "no-chat":
                self.assertEqual(marks["chat"], "keep", "聊天容器不许被整段替换")
        finally:
            page.context.close()

    def test_scroll_position_survives_refresh(self):
        page, _errs = self._page()
        try:
            got = page.evaluate("""() => {
              const s = document.querySelector('#view-body .view-scroll');
              if (!s) return null;
              s.scrollTop = 180;
              return s.scrollTop;
            }""")
            self.assertIsNotNone(got, "没有滚动容器")
            page.evaluate("() => render({ keepBanner: true })")
            page.wait_for_timeout(500)
            after = page.evaluate("() => document.querySelector('#view-body .view-scroll').scrollTop")
            self.assertLessEqual(abs(after - got), 2, "刷新不该把用户滚回顶部: %s vs %s" % (got, after))
        finally:
            page.context.close()

    def test_401_is_a_failure_not_a_success(self):
        """令牌失效时 run 必须抛错（页面据此走失败态），不能把 401 当成功返回。"""
        page, _errs = self._page()
        try:
            res = page.evaluate("""async () => {
              clearToken();
              try {
                await run('health-self', {});
                return { thrown: false };
              } catch (e) {
                return { thrown: true, status: e.status, code: e.code, auth: !!e.auth };
              }
            }""")
            self.assertTrue(res.get("thrown"), "401 必须抛错，不能静默当成功: %r" % (res,))
            self.assertEqual(res.get("status"), 401)
            self.assertTrue(res.get("auth"), "错误要能被上层识别为鉴权失败: %r" % (res,))
        finally:
            page.context.close()

    def test_rapid_view_switch_does_not_mix_pages(self):
        """连点翻页：最后一次意图必须赢，且全程没有 JS 报错。"""
        page, errs = self._page()
        try:
            views = page.evaluate("""() => Object.keys(window.VIEWS || {})
              .filter((k) => !(((window.VIEWS[k] || {}).require) || []).length).slice(0, 4)""")
            self.assertGreaterEqual(len(views), 2, "可用视图不足两个，翻页无从验证: %r" % (views,))
            for v in views + views[:1]:
                page.evaluate("(v) => go({ view: v }, true)", v)
            page.wait_for_timeout(1500)
            cur = page.evaluate("() => state.view")
            self.assertEqual(cur, (views + views[:1])[-1], "最后一次翻页必须赢: %s" % (cur,))
            self.assertEqual([e for e in errs if "favicon" not in e], [],
                             "翻页过程不许有 JS 报错: %r" % (errs,))
        finally:
            page.context.close()

    def test_repeated_refresh_dom_stays_bounded(self):
        """反复刷新不能把 DOM 越堆越大：节点数围绕基线，不许单调上涨。"""
        page, _errs = self._page()
        try:
            base = page.evaluate("() => document.querySelectorAll('#view-body *').length")
            peak = base
            for _ in range(12):
                page.evaluate("() => render({ keepBanner: true })")
                page.wait_for_timeout(120)
                peak = max(peak, page.evaluate("() => document.querySelectorAll('#view-body *').length"))
            self.assertLess(peak, int(base * 1.5) + 40,
                            "12 次刷新后节点数不该翻倍：基线 %d，峰值 %d" % (base, peak))
        finally:
            page.context.close()


if __name__ == "__main__":
    unittest.main()
