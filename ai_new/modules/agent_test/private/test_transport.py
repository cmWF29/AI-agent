"""D16 rewrite. Check communication channels and route snapshots through api.snapshot.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestTransportTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('api.snapshot', {}, [('keys', ['transport', 'routes', 'items']), ('type', 'routes', 'int')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('api.snapshot', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
