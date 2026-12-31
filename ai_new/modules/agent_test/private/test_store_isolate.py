"""Workspace resolution and private copies of archived evidence."""
import asyncio
from contextlib import closing
import hashlib
import os
from pathlib import Path
from unittest.mock import patch

from _public_contract import PublicApiCase
from test_ticket_path import TicketFixture
from _prompt_fixture import load, MODULES
from ai_new.modules.agent.todos.private import _graph, _workspace
from ai_new.modules.agent_common.store.private import _files
from hive_policy import project_record_path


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


class WorkspaceExcerptTest(TicketFixture):
    def setUp(self):
        super().setUp()
        self.invoke("projects-create", name="demo")
        self.ticket = self.invoke("ticket-create", project="demo", goal="Review a long result")
        self.session = dict(project="demo", ticket=self.ticket["id"])
        self.text = "Unicode \u6c49\U0001f41d\r\n\x00\nend"
        self.digest = hashlib.sha256(self.text.encode()).hexdigest()

    def workspace(self, ticket):
        return self.ctx.api.call("projects.workspace", dict(id="demo", ticket=ticket, snapshot=True))

    def materialize(self):
        rel = _workspace.write_excerpt(self.ctx, self.session, self.digest, lambda: self.text)
        self.assertEqual(rel, _workspace.write_excerpt(self.ctx, self.session, self.digest,
                                                      lambda: self.fail("Reread an already verified source")))
        ws = self.workspace(self.ticket["id"])
        self.assertEqual(ws["snapshot"]["files"], [])
        self.assertEqual(self.ctx.api.call("store.ticket_output", dict(self.session, path=rel))["code"], "hidden_path")
        program = "import hashlib,pathlib,sys;print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())"
        args = dict(argv=["python" if os.name == "nt" else "python3", "-c", program, rel])
        result = asyncio.run(self.ctx.tools.execute("exec", args, session=self.session))
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["out"].strip(), self.digest)
        if os.name == "nt" and ws["mode"] == "checkpoint":
            self.assertEqual(result["process_scope"], "appcontainer_job")
        return Path(ws["cwd"]) / rel

    def test_exec_reads_only_the_private_result_and_cleanup_preserves_its_sibling(self):
        sibling = self.invoke("ticket-create", project="demo", goal="Independent work")
        live = self.materialize()
        current = Path(self.workspace(self.ticket["id"])["cwd"])
        sibling_file = Path(self.workspace(sibling["id"])["cwd"]) / live.relative_to(current)
        self.assertFalse(sibling_file.exists())
        sibling_file.parent.mkdir(parents=True)
        sibling_file.write_bytes(b"sibling")
        policy = load(MODULES / "agent/todos/data/execution.yaml")
        sources = [(module, path) for module, files in policy["checkpoint_sources"].items() for path in files]
        sources.append(("agent/projects", project_record_path(self.ctx.cfg, "demo")))
        with closing(self.ctx.storage.fork_workspace(self.ticket["id"], [], sources=sources)) as space:
            with space.activate():
                self.assertFalse((space.root / live.relative_to(current)).exists())
                branch = self.materialize()
                self.assertEqual(branch.relative_to(space.root), live.relative_to(current))
                self.assertFalse(space.publications)
                branch.write_bytes(b"branch")
                self.assertEqual(live.read_bytes(), self.text.encode())
        self.assertFalse(branch.exists())
        self.invoke("ticket-delete", project="demo", ids=[self.ticket["id"]], permanent=True,
                    owners={self.ticket["id"]: self.ticket["pm"]})
        self.assertFalse(live.exists())
        self.assertEqual(sibling_file.read_bytes(), b"sibling")

    def test_results_cwd_keeps_private_bytes_out_of_the_project(self):
        sibling = self.invoke("ticket-create", project="demo", goal="Work separately")
        private = Path(self.workspace(self.ticket["id"])["cwd"])
        shared = self.directory / "shared"
        shared.mkdir()
        self.invoke("projects-set-root", id="demo", root=str(shared))
        rel = _workspace.write_excerpt(self.ctx, self.session, self.digest, lambda: self.text)
        self.assertEqual((private / rel).read_bytes(), self.text.encode())
        self.assertEqual(Path(self.workspace(self.ticket["id"])["cwd"]), shared)
        program = "import pathlib,sys; p=pathlib.Path(sys.argv[1]); print(p.read_bytes().hex() if p.exists() else '-')"
        args = dict(argv=["python" if os.name == "nt" else "python3", "-c", program, rel], cwd="hive://results")
        for ticket, expected in [(self.ticket, self.text.encode().hex()), (sibling, "-")]:
            result = asyncio.run(self.ctx.tools.execute("exec", args, session=dict(self.session, ticket=ticket["id"])))
            self.assertTrue(result["ok"], result)
            self.assertEqual(result["out"].strip(), expected)
        result = asyncio.run(self.ctx.tools.execute("exec", args, session=dict(project="demo")))
        self.assertEqual(result["code"], "invalid_ticket")
        self.assertEqual(list(shared.iterdir()), [])
        self.invoke("ticket-delete", project="demo", ids=[self.ticket["id"]], permanent=True,
                    owners={self.ticket["id"]: self.ticket["pm"]})
        self.assertFalse((private / rel).exists())

    def test_excerpt_rejects_conflicts_links_changed_bytes_and_overlapping_roots(self):
        root = Path(self.workspace(self.ticket["id"])["cwd"])
        target = root / _workspace.excerpt_path(self.digest)
        def refuse():
            with self.assertRaises(_graph.Gap):
                _workspace.write_excerpt(self.ctx, self.session, self.digest, lambda: self.text)
        with self.assertRaises(_graph.Gap):
            _workspace.write_excerpt(self.ctx, self.session, self.digest, lambda: "wrong")
        self.assertFalse(target.exists())
        original = _files.create_bytes_atomic
        def collide(path, data):
            path.write_bytes(b"owner")
            original(path, data)
        with patch.object(_files, "create_bytes_atomic", side_effect=collide):
            refuse()
        self.assertEqual(target.read_bytes(), b"owner")
        self.assertEqual(list(target.parent.iterdir()), [target])
        target.unlink()
        other = root / "other.txt"
        other.write_bytes(self.text.encode())
        os.link(other, target)
        refuse()
        self.assertEqual(other.read_bytes(), self.text.encode())
        target.unlink()
        self.invoke("projects-set-root", id="demo", root=str(root.parent))
        refuse()
        self.assertFalse(target.exists())
