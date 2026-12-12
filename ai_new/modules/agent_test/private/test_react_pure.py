"""D16 重写：D16 重写：react.run 公共 ReAct 执行入口。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestReactPureTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('react.run', {'messages': [{'role': 'user', 'content': 'ping'}]}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('react.run', {'messages': [{'role': 'user', 'content': 'ping'}]}, workers=2, rounds=1)


if __name__ == "__main__":
    unittest.main()
