"""D16 rewrite. Check archive scans, compression failures and statistics.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestArchiveEngineTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('archive.scan', {}, [('keys', ['summary', 'candidates'])]), ('archive.stats', {}, [('keys', ['index'])]), ('archive.compress', {}, [('keys', ['items', 'summary']), ('type', 'items', 'list')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('archive.stats', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
