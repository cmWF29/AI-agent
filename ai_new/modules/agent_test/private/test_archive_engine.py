"""D16 重写：D16 重写：archive 扫描、压缩失败收口与统计公共路由。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestArchiveEngineTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('archive.scan', {}, [('keys', ['summary', 'candidates'])]), ('archive.stats', {}, [('keys', ['index'])]), ('archive.compress', {}, [('keys', ['items', 'summary']), ('type', 'items', 'list')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('archive.stats', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
