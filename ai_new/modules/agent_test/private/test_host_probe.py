"""D16 rewrite. Probe host resources, environments, interpreters and commands.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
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
