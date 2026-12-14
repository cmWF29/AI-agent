"""D16 rewrite. Verify cloud provider, profile list and status views.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestCloudPureEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        # cloud-status Q.data.shape fixes the top-level keys to profile, last_run and pending.
        # When unconfigured return profile=None, last_run={} and pending=0. Omit active, configured and counts.
        self.assertSteps([('cloud.providers', {}, [('keys', ['items'])]),
                          ('cloud.profile_list', {}, [('keys', ['items', 'active'])]),
                          ('cloud.status', {}, [('keys', ['profile', 'last_run', 'pending']),
                                                 ('eq', 'profile', None),
                                                 ('eq', 'pending', 0)])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('cloud.profile_list', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
