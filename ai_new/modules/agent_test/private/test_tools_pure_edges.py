"""D16 rewrite. Check tool listings, selection and dependency inventories.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestToolsPureEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('tools.list', {}, [('keys', ['items']), ('type', 'items', 'list')]), ('tools.pick', {}, [('keys', ['items']), ('type', 'items', 'list')]), ('tools.deps', {}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('tools.list', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
