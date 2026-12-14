"""D16 rewrite. Check exec.run process execution, output capture and timeout interruption.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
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
