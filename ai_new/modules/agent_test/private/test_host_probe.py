"""D16 重写：D16 重写：host 公共资源、环境、解释器与命令探测。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestHostProbeTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('host.info', {}, [('eq', 'ok', True), ('keys', ['total_mb', 'free_mb', 'load1'])]), ('host.env', {'name': 'PATH'}, [('eq', 'ok', True), ('keys', ['name', 'value'])]), ('host.executable', {}, [('eq', 'ok', True), ('type', 'path', 'str')]), ('host.which', {'name': 'python'}, [('eq', 'ok', True), ('keys', ['found'])])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('host.info', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
