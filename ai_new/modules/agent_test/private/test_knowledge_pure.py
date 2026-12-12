"""D16 重写：D16 重写：knowledge 公共索引与分组树。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestKnowledgePureTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('knowledge.index', {}, [('keys', ['items', 'counts', 'tree']), ('eq', 'counts.public', 0)])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('knowledge.index', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
