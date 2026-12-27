"""Deliverable pagination."""
from _public_contract import PublicApiCase


class TestArtifactsPureEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        base = "projects/sample/tickets/t1"
        result = self.call("artifacts.rel", dict(base=base, path="sample/a.txt"))
        self.assertEqual(result, dict(ok=True, path=base + "/sample/a.txt"))
        denied = self.call("artifacts.rel", dict(base=base, path="../outside.txt"))
        self.assertEqual((denied["ok"], denied["code"], denied["status"]), (False, "path_escape", 403))
        request = dict(scope="ticket", text="bc", offset=1, total=6, path="sample/a.txt",
                       exists=True, encoding="utf8", size=6)
        self.assertEqual(self.call("artifacts.viewed", request.copy()),
                         dict(request, truncated=True, has_more=True, next_offset=3))

    def test_concurrent_public_reads(self):
        def page(r, i):
            text = f"page-{r}-{i}"
            offset = r * 4 + i
            total = offset + len(text) + i % 2
            return dict(scope=("project", "ticket")[r % 2], path=f"item/{offset}.txt",
                        text=text, offset=offset, total=total, exists=True, encoding="utf8", size=total)

        batches = [[page(r, i) for i in range(4)] for r in range(4)]
        results = self.concurrent_reads("artifacts.viewed", batches)
        for request, result in zip(sum(batches, []), results, strict=True):
            with self.subTest(path=request["path"]):
                more = bool(request["offset"] % 2)
                self.assertEqual(result, dict(request, truncated=more, has_more=more,
                                              next_offset=request["total"] - 1 if more else 0))
