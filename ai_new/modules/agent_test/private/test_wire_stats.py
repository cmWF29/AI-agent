"""D16 rewrite. Check wire health diagnostics through sessions.wire_stats.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestWireStatsTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('sessions.wire_stats', {'session_id': 'd16-wire-missing'}, [('isinstance', 'dict')]), ('sessions.flow_plan', {}, [('eq', 'verdict', 'pass')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('sessions.wire_stats', {'session_id': 'd16-wire-missing'}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
