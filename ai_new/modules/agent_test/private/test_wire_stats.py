"""D16 重写：D16 重写：sessions.wire_stats 公共报文健康诊断。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestWireStatsTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('sessions.wire_stats', {'session_id': 'd16-wire-missing'}, [('isinstance', 'dict')]), ('sessions.flow_plan', {}, [('eq', 'verdict', 'pass')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('sessions.wire_stats', {'session_id': 'd16-wire-missing'}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
