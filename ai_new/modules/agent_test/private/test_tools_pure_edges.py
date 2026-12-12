"""D16 重写：D16 重写：tools 公共清单、选择与依赖盘点。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestToolsPureEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('tools.list', {}, [('keys', ['items']), ('type', 'items', 'list')]), ('tools.pick', {}, [('keys', ['items']), ('type', 'items', 'list')]), ('tools.deps', {}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('tools.list', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
