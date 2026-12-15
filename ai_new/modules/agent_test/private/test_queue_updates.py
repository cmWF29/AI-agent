"""Check interleaved writes at the secretary boundary."""
from _public_contract import PublicApiCase


class QueueUpdates(PublicApiCase):
    def test_interleaved_queue_updates_preserve_receipts(self):
        project = "interleaved"
        self.call("demand_engine.run", {"id": "projects-create", "input": {"name": project}})
        writes = [self.call("secretary.push", dict(project=project, msg_id=str(i), text=str(i)))
                  for i in range(8)]
        for row in reversed(writes):
            self.assertTrue(self.call("runtime.apply", {"effect": row["effects"]})["ok"])
        queue = self.call("secretary.list", {"project": project})
        self.assertCountEqual([row["msg_id"] for row in queue["rows"]], [str(i) for i in range(8)])
