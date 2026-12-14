"""D16 rewrite. Check sandbox capabilities, tier selection and execution plans.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestIsolationTiersTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('sandbox.capability', {}, [('keys', ['ok', 'tiers', 'binaries', 'lock', 'path_isolation'])]), ('sandbox.pick_tier', {}, [('eq', 'ok', True), ('keys', ['tier', 'reason', 'conditions'])]), ('sandbox.plan', {'project': 'd16', 'tier': 'weak', 'workspace': {}}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('sandbox.capability', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
