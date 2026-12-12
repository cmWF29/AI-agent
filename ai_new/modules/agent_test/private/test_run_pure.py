"""sessions/private/_run_pure.py 全分支单测。"""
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
        # 旁路原文有空行时跳过空行再匹配
        ctx.api.text = '\n{"id":"w1","wire":{"url":"u","request":"R"}}'
        self.assertEqual(_route_wire_load(ctx, {"wire": w})["wire"]["request"], "R")


class AutoSignatureTextTest(unittest.TestCase):
    """成文算进展、复读同文算停摆（2026-12-07 文本轮误杀修复）。

    摘要指纹经 codec 注入（纯函数不自带 hashlib）：这里按同一约定造 tail_sig。"""

    META = {"stage": "understand", "stage_actions": [], "stage_artifacts": [],
            "stage_commands": []}



class WaitingRolesNoStallTest(unittest.TestCase):
    """跟踪等待不计停摆（2026-12-07 无进展误杀第三处）。"""


    def _p(self, roles):
        return {"review": {"verdict": "pass"}, "idle_rounds": 2, "now": "n",
                "roles": roles}
