"""D16 rewrite. Check platform lock, transport and process capability reports.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestLockEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('plat.capability', {}, [('keys', ['platform', 'lock', 'transport', 'proc']), ('keys', ['lock', 'transport', 'proc'])])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('plat.capability', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
