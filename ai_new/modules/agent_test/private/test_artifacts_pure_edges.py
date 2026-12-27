"""Deliverable pagination."""
from _public_contract import PublicApiCase


class TestArtifactsPureEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        result = self.call("artifacts.rel", {"path": "sample/a.txt"})
        self.assertIsInstance(result, dict)
        page = self.call("artifacts.viewed", dict(scope="ticket", text="bc", offset=1, total=6, path="sample/a.txt", exists=True, encoding="utf8", size=6))
        self.assertEqual(page["text"], "bc")
        self.assertTrue(page["has_more"])
        self.assertEqual(page["next_offset"], 3)

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('artifacts.viewed', dict(scope="project", text="data", offset=0, total=4, path="sample/a.txt", exists=True, encoding="utf8", size=4), workers=4, rounds=4)
