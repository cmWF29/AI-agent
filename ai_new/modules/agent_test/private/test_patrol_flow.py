"""Exercise public secretary, ticket, session and authenticated node contracts."""
from pathlib import Path
import sys
import time
from unittest.mock import patch

from _public_contract import PublicApiCase

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
from patrol_worker import combine, patch as apply_patch


class PatrolFlowTest(PublicApiCase):
    extra_env = {"AI_NEW_NODE_TOKEN": "fixture"}

    def exchange(self, **kwargs):
        return self.call("nodes.push_patrol", dict({"worker": "w", "node": "win-01",
                                                   "node_token": "fixture"}, **kwargs))

    def test_interleaved_queue_updates_preserve_receipts(self):
        project = "interleaved"
        self.call("demand_engine.run", {"id": "projects-create", "input": {"name": project}})
        writes = [self.call("secretary.push", dict(project=project, msg_id=str(i), text=str(i)))
                  for i in range(8)]
        for row in reversed(writes):
            self.assertTrue(self.call("runtime.apply", {"effect": row["effects"]})["ok"])
        queue = self.call("secretary.list", {"project": project})
        self.assertCountEqual([row["msg_id"] for row in queue["rows"]], [str(i) for i in range(8)])

    def test_node_secret_required(self):
        self.assertEqual(self.exchange(node_token="wrong")["code"], "unauthorized")
        with patch.dict("os.environ", AI_NEW_NODE_TOKEN=""):
            self.assertEqual(self.exchange(node_token="")["code"], "unauthorized")

    def test_full_rule_cannot_smuggle_a_second_change(self):
        before = "td[data-label]::before { color:var(--muted) }"
        spec = {"anchor": before, "path": "nodes.css"}
        reply = before.replace(" }", "; align-self:start }")
        result = apply_patch("frontend", spec, before, reply)
        self.assertEqual(result, "td[data-label]::before { color:var(--muted); align-self:start; }\n")
        with self.assertRaises(ValueError):
            apply_patch("frontend", spec, before, reply.replace("var(--muted)", "red"))

    def test_index_overlap_stops(self):
        self.assertEqual(combine({"a": 1}, {"b": 2}), {"a": 1, "b": 2})
        with self.assertRaises(ValueError):
            combine({"a": 1}, {"a": 2})

    def test_secretary_requires_ordered_answers(self):
        self.ctx.cfg.setdefault("api", {})["internal_call_mode"] = "enforce"
        project = "hive-self-patrol"

        def run(demand, **data):
            return self.call("demand_engine.run", dict(id=demand, input=data))

        self.assertTrue(run("projects-create", name=project)["ok"])
        for target in ("frontend", "gate"):
            request = dict(project=project, text="Inspect " + target, msg_id=target,
                           fields={"patrol": {"target": target, "base": "a" * 40}})
            self.assertTrue(run("secretary-intake", **request)["ok"])
            self.assertFalse(run("secretary-intake", **request)["result"]["created"])
        tickets = set()
        for _ in range(2):
            for attempt in range(10):
                run("secretary-flush", project=project)
                job = self.exchange()["job"]
                if job:
                    break
                time.sleep(.2)
            self.assertTrue(job)
            tickets.add(job["ticket"])
            self.assertEqual(list(job["sessions"]), ["pm"])
            while job:
                index = len(job["history"])
                step = job["todos"][index]
                report = dict(ticket=job["ticket"], epoch=job["epoch"], index=index,
                              tool=step["tool"], answer="Test answer", ask=step.get("ask"),
                              raised_while=step.get("raised_while"), discipline=step.get("discipline"),
                              prompt_sha256="1" * 64, commit="2" * 40, candidate="3" * 40)
                if index == 0:
                    for bad in (dict(tool="edit"), dict(epoch=0), dict(index=1), dict(answer=" "),
                                dict(ask="wrong"), dict(raised_while="wrong")):
                        self.assertEqual(self.exchange(report=dict(report, **bad))["code"], "patrol_rejected")
                if step["tool"] == "edit" and not job.get("retries"):
                    self.assertFalse(self.exchange(report=dict(report, error="Not a literal edit"))["job"])
                    control = dict(ticket=job["ticket"], retry=True, epoch=job["epoch"])
                    self.assertTrue(run("nodes-patrol-control", **control)["ok"])
                    self.assertFalse(run("nodes-patrol-control", **control)["ok"])
                    resumed = self.exchange()["job"]
                    self.assertEqual(resumed["history"], job["history"])
                    self.assertGreater(resumed["epoch"], job["epoch"])
                    self.assertEqual(self.exchange(report=report)["code"], "patrol_rejected")
                    job = resumed
                    continue
                if step["tool"] == "submit":
                    self.assertEqual(set(job["sessions"]), {"pm"})
                    self.assertEqual({h["session"] for h in job["history"]}, {job["sessions"]["pm"]})
                    self.assertEqual({h["role"] for h in job["history"]}, {"pm", "developer", "tester"})
                    row = run("session-get", id=job["sessions"]["pm"])["result"]
                    self.assertEqual(row["meta"]["active"], [step["id"]])
                    self.assertTrue(all(t["status"] == "done" for t in row["todos"][:-1]))
                job = self.exchange(report=report)["job"]
        self.assertEqual(len(tickets), 2)
        self.assertFalse(self.exchange()["job"])
