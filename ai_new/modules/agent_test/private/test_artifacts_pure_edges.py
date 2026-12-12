"""D16 重写：D16 重写：artifacts 公共分组、路径校验、统计与分页路由。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestArtifactsPureEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('artifacts.group', {}, [('keys', ['items', 'counts', 'tree']), ('eq', 'counts.public', 0)]), ('artifacts.rel', {'path': 'd16/a.txt'}, [('isinstance', 'dict')]), ('artifacts.stats', {}, [('keys', ['files', 'bytes', 'chars'])]), ('artifacts.viewed', {'text': 'abcdef', 'offset': 1, 'limit': 2}, [('eq', 'text', 'bc'), ('eq', 'has_more', True), ('eq', 'next_offset', 3)])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('artifacts.group', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
