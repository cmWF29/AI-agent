"""控制台四条已知缺陷的契约守卫：退役视图不静默、队列空态不冒充失败、
需求三口径可分、登录页不靠水合才能输入。

这些是"呈现契约"用例：改文案/改加载方式时，必须连判据一起改，否则这里先红。
功能侧另有 ``scripts/verify_api_e2e.py::scenario_retired_view``（真实 HTTP）与
浏览器冒烟（登录页 → 控制台 → 需求页 → 工单）覆盖。
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

CONSOLE = ROOT / "ai_new" / "modules" / "agent" / "web" / "data" / "console"
DEMANDS = ROOT / "ai_new" / "modules" / "agent_common" / "demand_engine" / "data" / "demands"


class RetiredViewTest(unittest.TestCase):
    """缺陷 1：退役视图直链静默回落。"""

    def test_boot_keeps_unknown_view_key(self):
        src = (CONSOLE / "boot.js").read_text(encoding="utf-8")
        body = re.search(r"function currentViewKey\(\) \{(.*?)\n\}", src, re.S).group(1)
        # 去掉注释行再判：注释里留着旧写法做对照，不能把注释当实现
        code = "\n".join(ln for ln in body.splitlines() if not ln.strip().startswith("//"))
        # 旧写法 VIEWS[v] ? v : "projects" 会把退役直链悄悄换成项目页
        self.assertNotIn('VIEWS[v] ? v : "projects"', code)
        self.assertIn("return v;", code)

    def test_app_renders_retired_and_unknown_notice(self):
        src = (CONSOLE / "app.js").read_text(encoding="utf-8")
        self.assertIn("function renderViewNotice", src)
        self.assertIn("page.retired || page.unknown", src)
        self.assertIn("该视图已退役", src)
        self.assertIn("未知视图", src)
        # 说明卡必须给替代入口，且地址不被改写（boot 里 return 前不调用 replaceState）
        self.assertIn("替代入口", src)

    def test_retired_demands_declare_url_key_and_alternative(self):
        for name, key in (("view-code-doc.yaml", "code-doc"),
                          ("view-architecture.yaml", "architecture")):
            text = (DEMANDS / name).read_text(encoding="utf-8")
            self.assertIn("view_key: %s" % key, text, name)
            self.assertRegex(text, r"alternative:\s*\n\s*view: \S+", name)


class ProjectQueueEmptyTest(unittest.TestCase):
    """缺陷 2：秘书队列空态被写成读取失败。"""

    def test_view_spec_splits_empty_and_error_text(self):
        text = (DEMANDS / "view-project-detail.yaml").read_text(encoding="utf-8")
        self.assertIn("text: 暂无秘书队列", text)
        self.assertIn("text: 秘书队列读取失败，点开仍可查看", text)
        # 失败文案必须挂在 error 下，不能还留在 empty 里
        empty_block = re.search(r"empty:\s*\n\s*text: (.+)", text).group(1)
        self.assertNotIn("读取失败", empty_block)

    def test_render_distinguishes_missing_from_empty(self):
        src = (CONSOLE / "render.js").read_text(encoding="utf-8")
        self.assertIn("function queueState", src)
        self.assertIn('return "missing"', src)
        self.assertIn('"empty";', src)
        self.assertIn('qstate === "missing" && sec.error', src)


class DemandCountsTest(unittest.TestCase):
    """缺陷 3：页面 206 / 门禁 201 / 磁盘 204 三个数对不上。"""

    def test_manifest_declares_three_status_counts(self):
        src = (ROOT / "ai_new" / "modules" / "agent_common" / "demand_engine"
               / "private" / "_engine.py").read_text(encoding="utf-8")
        self.assertIn('status_counts = {"active": 0, "retired": 0, "disabled": 0}', src)
        self.assertIn('"counts": status_counts', src)
        self.assertIn('"status": status', src)

    def test_arch_view_note_shows_three_buckets(self):
        text = (DEMANDS / "view-arch.yaml").read_text(encoding="utf-8")
        self.assertIn("在役 {data.mf.counts.active}", text)
        self.assertIn("退役 {data.mf.counts.retired}", text)
        self.assertIn("禁用 {data.mf.counts.disabled}", text)


class LoginFirstPaintTest(unittest.TestCase):
    """缺陷 4：冷缓存首访要等 350+ shoelace chunk 才有输入框。"""

    def test_login_uses_native_inputs_without_shoelace(self):
        html = (CONSOLE / "login.html").read_text(encoding="utf-8")
        self.assertIn('<input id="username"', html)
        self.assertIn('<input id="password"', html)
        self.assertNotIn("<sl-input", html)
        self.assertNotIn("<sl-button", html)
        # 不再拉 shoelace 组件包（modulpreload / script module 都算）
        self.assertNotIn('src="assets/shoelace/shoelace.js"', html)

    def test_login_has_static_copy_before_hydration(self):
        html = (CONSOLE / "login.html").read_text(encoding="utf-8")
        for key in ('data-chrome="name"', 'data-chrome="submit"', 'data-chrome="user_label"'):
            self.assertIn(key, html, key)

    def test_manage_ships_css_skeleton(self):
        html = (CONSOLE / "manage.html").read_text(encoding="utf-8")
        self.assertIn('data-skel="boot"', html)
        self.assertIn("@keyframes skel", html)


if __name__ == "__main__":
    unittest.main()