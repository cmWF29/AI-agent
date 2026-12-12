"""D16 重写：D16 重写：demand_engine 公共需求清单与视图索引。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestDemandEngineTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('demand_engine.list', {}, [('isinstance', 'list')]), ('demand_engine.views_index', {}, [('isinstance', 'list')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('demand_engine.list', {}, workers=4, rounds=3)


if __name__ == "__main__":
    unittest.main()
