"""D16 rewrite. Check timer aggregation, lists and planning views.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestTimerEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('timer.index', {}, [('keys', ['total', 'rows', 'counts', 'groups']), ('eq', 'total', 0)]), ('timer.list', {}, [('keys', ['project', 'total', 'items']), ('eq', 'total', 0)]), ('timer.plan', {}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('timer.index', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
