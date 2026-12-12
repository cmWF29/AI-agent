"""D16 重写：D16 重写：sandbox 公共隔离能力、档位选择与执行计划。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestIsolationTiersTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('sandbox.capability', {}, [('keys', ['ok', 'tiers', 'binaries', 'lock', 'path_isolation'])]), ('sandbox.pick_tier', {}, [('eq', 'ok', True), ('keys', ['tier', 'reason', 'conditions'])]), ('sandbox.plan', {'project': 'd16', 'tier': 'weak', 'workspace': {}}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('sandbox.capability', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
