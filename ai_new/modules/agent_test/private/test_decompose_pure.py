"""D16 rewrite. Check decomposition task status and summary views.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestDecomposePureTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('decompose.status', {}, [('keys', ['tasks', 'counts', 'summary', 'audit_tree']), ('eq', 'summary.blocked', 0)])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('decompose.status', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
