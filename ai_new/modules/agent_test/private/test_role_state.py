"""D16 rewrite. Check ticket views, roles and session workflow plans.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestRoleStateTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('tickets.view', {}, [('keys', ['id', 'status', 'children', 'roles', 'history'])]), ('tickets.roles', {}, [('isinstance', 'dict')]), ('sessions.flow_plan', {}, [('eq', 'verdict', 'pass')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('tickets.view', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
