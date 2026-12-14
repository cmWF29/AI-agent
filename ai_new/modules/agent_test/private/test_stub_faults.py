"""D16 rewrite. Check structured llm.chat results with a stub model.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestStubFaultsTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('llm.chat', {'messages': [{'role': 'user', 'content': 'ping'}]}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('llm.chat', {'messages': [{'role': 'user', 'content': 'ping'}]}, workers=2, rounds=1)


if __name__ == "__main__":
    unittest.main()
