"""D16 重写：D16 重写：react 公共协议解析与工具名视图。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestReactMechanismsTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('react.toolnames', {}, [('isinstance', 'list')]), ('react.schemas', {}, [('isinstance', 'list')]), ('react.extract_json', {'text': '```json\n{"answer": 1}\n```'}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('react.toolnames', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
