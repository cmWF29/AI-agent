"""Workspace resolution."""
from _public_contract import PublicApiCase


class TestStoreIsolateTest(PublicApiCase):
    def test_public_route_contract(self):
        workspace = self.call("store.workspace", {"project": "sample"})
        self.assertTrue(workspace["ok"])
        self.assertEqual(workspace["project"], "sample")

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('store.workspace', {'project': 'sample'}, workers=4, rounds=4)
