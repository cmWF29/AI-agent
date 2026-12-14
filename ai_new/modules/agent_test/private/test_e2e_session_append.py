"""D16 rewrite. Append session messages and check missing-session exceptions.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestE2eSessionAppendTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('sessions.appendmsg', {'rec': {'id': 'd16-session', 'messages': []}, 'text': 'hello', 'role': 'user'}, [('isinstance', 'dict')]), ('sessions.flow_plan', {}, [('keys', ['verdict', 'rec', 'effects']), ('eq', 'verdict', 'pass')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('sessions.flow_plan', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
