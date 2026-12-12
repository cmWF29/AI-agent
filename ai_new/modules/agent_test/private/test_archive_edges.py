"""D16 重写：D16 重写：archive 公共只读路由覆盖指标、索引查询与缺失读出口。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestArchiveEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('archive.metrics', {}, [('keys', ['decompress', 'labels', 'storage', 'cache'])]), ('archive.index_query', {}, [('keys', ['rows']), ('len', 'rows', 0)]), ('archive.read_text', {'module': 'agent/logs', 'path': 'd16-missing.txt'}, [('keys', ['exists', 'value']), ('eq', 'exists', False)])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('archive.metrics', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
