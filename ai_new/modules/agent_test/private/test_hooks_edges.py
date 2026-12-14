"""D16 rewrite. Check declared hook points and trigger receipts.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestHooksEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('hooks.points', {}, [('isinstance', 'list')]), ('hooks.emit', {'name': 'd16.unknown', 'payload': {}, 'level': 'info'}, [('isinstance', 'list'), ('len', '', 1), ('eq', '0.ok', False)])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('hooks.points', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
