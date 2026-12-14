"""D16 rewrite. Check artifact grouping, path validation, statistics and pagination.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestArtifactsPureEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('artifacts.group', {}, [('keys', ['items', 'counts', 'tree']), ('eq', 'counts.public', 0)]), ('artifacts.rel', {'path': 'd16/a.txt'}, [('isinstance', 'dict')]), ('artifacts.stats', {}, [('keys', ['files', 'bytes', 'chars'])]), ('artifacts.viewed', {'text': 'abcdef', 'offset': 1, 'limit': 2}, [('eq', 'text', 'bc'), ('eq', 'has_more', True), ('eq', 'next_offset', 3)])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('artifacts.group', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
