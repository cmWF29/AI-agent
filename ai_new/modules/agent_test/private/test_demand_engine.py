"""D16 rewrite. Verify demand_engine listings and the view index.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestDemandEngineTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('demand_engine.list', {}, [('isinstance', 'list')]), ('demand_engine.views_index', {}, [('isinstance', 'list')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('demand_engine.list', {}, workers=4, rounds=3)


if __name__ == "__main__":
    unittest.main()
