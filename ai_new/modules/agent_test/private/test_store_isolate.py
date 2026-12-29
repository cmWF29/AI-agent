"""Workspace resolution."""
from _public_contract import PublicApiCase
from pathlib import Path


class TestStoreIsolateTest(PublicApiCase):
    def test_public_route_contract(self):
        workspace = self.call("store.workspace", {"project": "sample"})
        self.assertTrue(workspace["ok"])
        self.assertEqual(workspace["project"], "sample")
        self.assertEqual((workspace["mode"], workspace["ticket"], workspace["root"]), ("default", "", None))
        root = Path(self.ctx.data_root) / "agent"
        self.assertEqual(Path(workspace["dirs"]["tickets"]), root / "tickets/projects/sample/tickets")
        self.assertNotIn("cwd", workspace)

    def test_concurrent_public_reads(self):
        batches = [[dict(project=f"project-{r}-{i}", ticket=f"ticket-{i}") for i in range(4)]
                   for r in range(4)]
        results = self.concurrent_reads("store.workspace", batches)
        for request, result in zip(sum(batches, []), results, strict=True):
            with self.subTest(**request):
                self.assertIs(result.get("ok"), True, result)
                project, ticket = request["project"], request["ticket"]
                self.assertEqual((result["project"], result["ticket"]), (project, ticket))
                root = Path(self.ctx.data_root) / "agent"
                artifacts = root / "artifacts/projects" / project
                private = root / "tickets/projects" / project / "tickets" / ticket
                expected = dict(artifacts=artifacts, documents=artifacts / "documents",
                                tickets=private, logs=root / "logs/projects" / project)
                self.assertEqual({name: Path(path) for name, path in result["dirs"].items()}, expected)
                self.assertEqual(Path(result["cwd"]), private / "workspace")
