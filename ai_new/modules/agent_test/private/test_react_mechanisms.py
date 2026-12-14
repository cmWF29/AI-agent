"""D16 rewrite. Check ReAct protocol parsing and tool name views.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestReactMechanismsTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('react.toolnames', {}, [('isinstance', 'list')]), ('react.schemas', {}, [('isinstance', 'list')]), ('react.extract_json', {'text': '```json\n{"answer": 1}\n```'}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('react.toolnames', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
