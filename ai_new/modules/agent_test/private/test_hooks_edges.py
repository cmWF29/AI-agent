"""D16 重写：D16 重写：hooks 公共声明点清单与触发回执。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestHooksEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('hooks.points', {}, [('isinstance', 'list')]), ('hooks.emit', {'name': 'd16.unknown', 'payload': {}, 'level': 'info'}, [('isinstance', 'list'), ('len', '', 1), ('eq', '0.ok', False)])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('hooks.points', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
