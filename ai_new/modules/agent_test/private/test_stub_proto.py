"""D16 rewrite. Check the llm.chat protocol entry point and codec SSE decoding contract.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestStubProtoTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('llm.chat', {'messages': [{'role': 'user', 'content': 'ping'}]}, [('isinstance', 'dict')]), ('codec.sse_decode', {'text': 'data: {"choices":[]}\n\n'}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('llm.chat', {'messages': [{'role': 'user', 'content': 'ping'}]}, workers=2, rounds=1)


if __name__ == "__main__":
    unittest.main()
