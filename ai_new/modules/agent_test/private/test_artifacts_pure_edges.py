"""Deliverable pagination."""
from _public_contract import PublicApiCase


class TestArtifactsPureEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        result = self.call("artifacts.rel", {"path": "sample/a.txt"})
        self.assertIsInstance(result, dict)
        page = self.call("artifacts.viewed", {"text": "abcdef", "offset": 1, "limit": 2})
        self.assertEqual(page["text"], "bc")
        self.assertTrue(page["has_more"])
        self.assertEqual(page["next_offset"], 3)

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('artifacts.viewed', {'text':'data'}, workers=4, rounds=4)
