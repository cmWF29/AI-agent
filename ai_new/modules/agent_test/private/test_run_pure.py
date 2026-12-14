"""Cover all branches in sessions/private/_run_pure.py."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))



if __name__ == "__main__":
    unittest.main()


class WireLoadTest(unittest.TestCase):
    class Api:
        def __init__(self, text="", fail=False):
            self.text = text
            self.fail = fail

        def call(self, name, payload=None, caller=None):
            import json
            if name == "store.read_text":
                if self.fail:
                    raise RuntimeError("disk down")
                return {"value": self.text}
            if name == "codec.json_decode":
                try:
                    return {"ok": True, "value": json.loads((payload or {}).get("text") or "")}
                except Exception:  # noqa: BLE001
                    return {"ok": False, "value": None}
            raise AssertionError(name)

    def test_inline_pointer_and_broken_store(self):
        from ai_new.modules.agent.sessions import _route_wire_load
        ctx = type("C", (), {})()
        ctx.api = self.Api()
        self.assertEqual(_route_wire_load(ctx, {"wire": {"url": "u"}}), {"wire": {"url": "u"}})
        ctx.api.text = '{"id":"w1","wire":{"url":"u","request":"R"}}\n{"id":"w2","wire":{}}\n'
        w = {"url": "u", "id": "w1", "ref": "wire/s.jsonl"}
        self.assertEqual(_route_wire_load(ctx, {"wire": w})["wire"]["request"], "R")
        ctx.api.fail = True
        self.assertEqual(_route_wire_load(ctx, {"wire": w})["wire"], w)
        ctx.api.fail = False
        ctx.api.text = '{"id":"w2","wire":{"url":"x"}}'
        self.assertEqual(_route_wire_load(ctx, {"wire": w})["wire"], w)
        # Skip blank lines in the sidecar text before matching.
        ctx.api.text = '\n{"id":"w1","wire":{"url":"u","request":"R"}}'
        self.assertEqual(_route_wire_load(ctx, {"wire": w})["wire"]["request"], "R")


class AutoSignatureTextTest(unittest.TestCase):
    """New text counts as progress. Repeated text counts as a stall (2026-12-07 false-positive fix).

    Codec supplies fingerprints to pure functions without hashlib. Build tail_sig the same way here."""

    META = {"stage": "understand", "stage_actions": [], "stage_artifacts": [],
            "stage_commands": []}



class WaitingRolesNoStallTest(unittest.TestCase):
    """Exclude tracking waits from stalls (third false-positive fix on 2026-12-07)."""


    def _p(self, roles):
        return {"review": {"verdict": "pass"}, "idle_rounds": 2, "now": "n",
                "roles": roles}
