"""D16 重写：D16 重写：store 公共项目工作区与隔离能力视图。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestStoreIsolateTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('store.workspace', {'project': 'd16-isolate'}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('store.workspace', {'project': 'd16-isolate'}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
