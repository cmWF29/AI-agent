"""D16 rewrite. Check the knowledge index and grouping tree.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestKnowledgePureTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('knowledge.index', {}, [('keys', ['items', 'counts', 'tree']), ('eq', 'counts.public', 0)])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('knowledge.index', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
