"""D16 rewrite. Run ReAct through react.run.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestReactPureTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('react.run', {'messages': [{'role': 'user', 'content': 'ping'}]}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('react.run', {'messages': [{'role': 'user', 'content': 'ping'}]}, workers=2, rounds=1)


if __name__ == "__main__":
    unittest.main()
