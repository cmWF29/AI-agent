"""D16 重写：D16 重写：sessions 公共流程计划与报文统计诊断。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestSessionsPureEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('sessions.flow_plan', {}, [('eq', 'verdict', 'pass'), ('keys', ['rec', 'effects'])]), ('sessions.wire_stats', {'session_id': 'd16-missing'}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('sessions.flow_plan', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
