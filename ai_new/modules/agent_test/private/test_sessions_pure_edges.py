"""D16 rewrite. Check session workflow plans and wire statistics diagnostics.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestSessionsPureEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('sessions.flow_plan', {}, [('eq', 'verdict', 'pass'), ('keys', ['rec', 'effects'])]), ('sessions.wire_stats', {'session_id': 'd16-missing'}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('sessions.flow_plan', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
