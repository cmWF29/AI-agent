"""D16 rewrite. Inspect project workspaces and isolation capabilities through store.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestStoreIsolateTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('store.workspace', {'project': 'd16-isolate'}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('store.workspace', {'project': 'd16-isolate'}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
