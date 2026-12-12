"""D16 重写：D16 重写：exec.run 公共进程执行、输出捕获与超时打断。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestExecRunnerTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('exec.run', {'argv': ['python', '-c', "print('d16-ok')"]}, [('eq', 'ok', True), ('eq', 'code', 0), ('in', 'out', 'd16-ok')]), ('exec.run', {'argv': ['python', '-c', 'import time; time.sleep(5)'], 'timeout': 0.2}, [('eq', 'ok', False), ('eq', 'killed', 'timeout')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('exec.run', {'argv': ['python', '-c', "print('concurrent')"]}, workers=4, rounds=2)


if __name__ == "__main__":
    unittest.main()
