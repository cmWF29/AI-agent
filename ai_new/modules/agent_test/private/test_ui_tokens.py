"""platform-ui-contract 的前端机制回归：令牌版本自检 + 渲染层几何档值。

U1/U3/U4/UN4 三条承诺在此机械可验：
1. UN4：首方 JS 必须识别令牌版本落后/缺变量并告警，不许静默沿用旧值。
2. 断点只允许 768（<768 手机 / ≥768 桌面），渲染层不得出现第三档。
3. 圆角与卡片间距档只取 4/8/12/full 与 4/8/12/16/24/32。
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CONSOLE = ROOT / "ai_new" / "modules" / "agent" / "web" / "data" / "console"
SPACING = {4, 8, 12, 16, 24, 32}
RADIUS = {4, 8, 12, 999}


def _read(name):
    return (CONSOLE / name).read_text(encoding="utf-8")


class TokenVersionTest(unittest.TestCase):
    def test_page_declares_version_and_js_compares_it(self):
        html = _read("manage.html")
        js = _read("app.js")
        m = re.search(r'data-token-version="(\d+)"', html)
        self.assertIsNotNone(m, "manage.html 必须声明 data-token-version")
        schema = re.search(r"const TOKEN_SCHEMA = (\d+);", js)
        self.assertIsNotNone(schema, "app.js 必须声明 TOKEN_SCHEMA")
        self.assertEqual(int(m.group(1)), int(schema.group(1)))

    def test_js_warns_on_missing_tokens(self):
        js = _read("app.js")
        self.assertIn("console.warn", js)
        self.assertRegex(js, r"落后于脚本")
        self.assertRegex(js, r"缺少令牌变量")
        self.assertIn("checkTokens();", js)

    def test_required_tokens_are_defined_in_shell(self):
        html = _read("manage.html")
        js = _read("app.js")
        required = re.search(r"const TOKEN_REQUIRED = \[(.*?)\];", js).group(1)
        names = re.findall(r'"(--[a-z0-9-]+)"', required)
        self.assertTrue(names)
        for name in names:
            self.assertRegex(html, re.escape(name) + r"\s*:", "令牌 %s 未在页面定义" % name)


class GeometryTokensTest(unittest.TestCase):
    def test_breakpoints_only_768(self):
        html = _read("manage.html")
        values = {int(v) for v in re.findall(r"@media[^{]*?(\d+)px", html)}
        self.assertTrue(values.issubset({768, 767}), "断点只能是 768（配套 767 上界）：%s" % sorted(values))

    def test_radius_on_scale(self):
        html = _read("manage.html")
        for val in re.findall(r"--radius:\s*([^;]+)", html):
            num = re.sub(r"[^0-9]", "", val)
            self.assertIn(int(num), RADIUS, "--radius 档外值：%s" % val)

    def test_card_spacing_on_scale(self):
        html = _read("manage.html")
        for val in re.findall(r"--pcard-(?:pad|gap):\s*([^;]+)", html):
            for num in re.findall(r"(\d+)px", val):
                self.assertIn(int(num), SPACING, "--pcard 间距档外值：%s" % val)


if __name__ == "__main__":
    unittest.main()
