"""D16 重写：D16 重写：timer 公共聚合、列表与规划视图。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestTimerEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('timer.index', {}, [('keys', ['total', 'rows', 'counts', 'groups']), ('eq', 'total', 0)]), ('timer.list', {}, [('keys', ['project', 'total', 'items']), ('eq', 'total', 0)]), ('timer.plan', {}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('timer.index', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
