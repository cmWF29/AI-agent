"""D16 rewrite. Check archive metrics, index queries and missing reads.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestArchiveEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('archive.metrics', {}, [('keys', ['decompress', 'labels', 'storage', 'cache'])]), ('archive.index_query', {}, [('keys', ['rows']), ('len', 'rows', 0)]), ('archive.read_text', {'module': 'agent/logs', 'path': 'd16-missing.txt'}, [('keys', ['exists', 'value']), ('eq', 'exists', False)])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('archive.metrics', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
