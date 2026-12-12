"""D16 重写：D16 重写：api.snapshot 公共通信通道与路由快照。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestTransportTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('api.snapshot', {}, [('keys', ['transport', 'routes', 'items']), ('type', 'routes', 'int')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('api.snapshot', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
