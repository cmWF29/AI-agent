"""D16 重写：D16 重写：decompose 公共任务状态与汇总视图。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestDecomposePureTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('decompose.status', {}, [('keys', ['tasks', 'counts', 'summary', 'audit_tree']), ('eq', 'summary.blocked', 0)])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('decompose.status', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
