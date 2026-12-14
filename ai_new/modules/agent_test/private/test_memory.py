"""Test memory compression routes and pure functions for fidelity checks, chunking and failure fallback."""
import asyncio
import json
import unittest

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.memory import _route_compress, setup


class _Api:
    def __init__(self, replies=None, decode_error=False):
        self.replies = list(replies or [])
        self.calls = []
        self.decode_error = decode_error
        self.registered = []

    def register(self, name, fn, desc="", module=None, **kwargs):
        self.registered.append(name)
        return True

    def call(self, name, params=None, caller=None):
        self.calls.append(name)
        if name == "codec.json_encode":
            return json.dumps(params.get("value"), ensure_ascii=False)
        if name == "codec.json_decode":
            if self.decode_error:
                return {"ok": False}
            try:
                return {"ok": True, "value": json.loads(params.get("text") or "")}
            except Exception:
                return {"ok": False}
        return {}

    async def acall(self, name, params=None, caller=None):
        self.calls.append(name)
        if self.replies:
            return self.replies.pop(0)
        return {"ok": False, "error": "no reply"}


class _Ctx:
    def __init__(self):
        self.api = _Api()

    @property
    def registered(self):
        return self.api.registered


class _StripTest(unittest.TestCase):
    def test_strip(self):
        from ai_new.modules.agent_common.memory import _strip
        self.assertEqual(_strip("plain"), "plain")
        self.assertEqual(_strip("```json\n{\"a\":1}\n```"), '{"a":1}')
        self.assertEqual(_strip("```json {\"a\":1}```"), '{"a":1}')
        self.assertEqual(_strip("前言 {\"a\":1} 尾巴"), '{"a":1}')
        self.assertEqual(_strip("```"), "")
        from ai_new.modules.agent_common.memory import _encoded
        self.assertEqual(_encoded("x"), "x")
        self.assertEqual(_encoded({"value": "y"}), "y")
        self.assertEqual(_encoded({"result": "z"}), "z")
        self.assertEqual(_encoded(3), "")


class MemoryRouteTest(unittest.TestCase):
    def test_setup(self):
        ctx = _Ctx()
        self.assertTrue(setup(ctx))
        for name in ("memory.compress", "memory.render"):
            self.assertIn(name, ctx.registered)

    def test_compress_empty_and_prompt_missing(self):
        ctx = _Ctx()
        out = asyncio.run(_route_compress(ctx, {"messages": [], "previous": {"facts": [{"text": "旧"}]}}))
        self.assertEqual(out["state"]["facts"][0]["text"], "旧")
        self.assertEqual(out["calls"], 0)
        ctx.api = _Api()
        out = asyncio.run(_route_compress(ctx, {"messages": [{"role": "user", "content": "a/b.md"}],
                                                "previous": {"facts": [{"text": "旧"}]}, "prompt": ""}))
        self.assertTrue(out["fallback"])
        self.assertTrue(out["ok"])
        # 压缩者不可用就保留上一份有效记忆，不把原始回执 merge 回来制造膨胀。
        self.assertEqual(out["state"]["facts"][0]["text"], "旧")
        ctx.api = _Api()
        out = asyncio.run(_route_compress(ctx, {
            "messages": [{"role": "user", "content": "a/b.md"}],
            "previous": {"facts": [{"text": "旧"}]},
            "prompt": "p", "failed": {"error": "net"}}))
        self.assertEqual(out["calls"], 0, "失败轮不应再打压缩模型")
        self.assertEqual(out["state"]["facts"][0]["text"], "旧")

    def test_compress_llm_fail_json_fail_and_semantics_not_judged(self):
        msgs = [{"role": "user", "content": "保留 a/b.md 14 篇"}]
        ctx = _Ctx()
        ctx.api = _Api([{"ok": False, "error": "net"}])
        out = asyncio.run(_route_compress(ctx, {"messages": msgs, "prompt": "p"}))
        self.assertTrue(out["fallback"])
        self.assertTrue(out["ok"])
        ctx = _Ctx()
        ctx.api = _Api([{"ok": True, "content": "不是 json"},
                        {"ok": True, "content": "仍不是 json"}], decode_error=True)
        out = asyncio.run(_route_compress(ctx, {"messages": msgs, "prompt": "p"}))
        self.assertTrue(out["fallback"])
        self.assertEqual(out["calls"], 2, "坏 JSON 应重试一次")
        good = json.dumps({"facts": [{"text": "a/b.md 14 篇", "source": {"kind": "message", "seq": 0}}]})
        ctx = _Ctx()
        ctx.api = _Api([{"ok": True, "content": good}])
        out = asyncio.run(_route_compress(ctx, {"messages": msgs, "prompt": "p"}))
        self.assertFalse(out["fallback"])
        self.assertEqual(out["calls"], 1)
        # 语义真假不在系统层判：结构合法的状态直接接受，路径真伪由后续工具回执校验。
        path_like = json.dumps({"facts": [{"text": "ghost/x.md"}]})
        ctx = _Ctx()
        ctx.api = _Api([{"ok": True, "content": path_like}])
        out = asyncio.run(_route_compress(ctx, {"messages": msgs, "prompt": "p"}))
        self.assertFalse(out["fallback"])
        self.assertIn("ghost/x.md", json.dumps(out["state"], ensure_ascii=False))

    def test_compress_chunks_merge(self):
        msgs = [{"role": "user", "content": "a/b.md 14"},
                {"role": "user", "content": "c/d.md 30"}]
        r1 = {"ok": True, "content": json.dumps({"facts": [{"text": "a/b.md 14", "source": {"seq": 0}}]})}
        # 压缩者输出完整状态：第二块必须带上第一块仍有效的结论，而不是只给本轮增量。
        r2 = {"ok": True, "content": json.dumps({"facts": [
            {"text": "a/b.md 14", "source": {"seq": 0}},
            {"text": "c/d.md 30", "source": {"seq": 1}}]})}
        ctx = _Ctx()
        ctx.api = _Api([r1, r2])
        out = asyncio.run(_route_compress(ctx, {"messages": msgs, "prompt": "p", "chunk_chars": 5}))
        self.assertGreaterEqual(out["calls"], 2)
        self.assertFalse(out["fallback"])
        self.assertEqual(len(out["state"]["facts"]), 2)

    def test_compress_keeps_previous_paths_without_false_invented(self):
        """上一轮记忆里的真实路径被压缩者保留时，不能当成本轮编造而整批兜底。

        真实故障：previous 里是交付件的绝对路径，本轮消息只有相对路径；只拿本轮当
        source，保真校验把合法保留判成幻觉，回落“旧记忆 + 原始回执”后记忆反而膨胀。
        """
        prev = {"facts": [{"text": "交付件 /home/user/work/repo/ai_new/out/node-delivery.md 3766B",
                           "source": {"kind": "tool", "seq": 9}}]}
        msgs = [{"role": "user", "content": "保留 a/b.md 14 篇"}]
        reply = {"ok": True, "content": json.dumps({"facts": [
            {"text": "a/b.md 14 篇", "source": {"seq": 0}},
            {"text": "交付件 /home/user/work/repo/ai_new/out/node-delivery.md 3766B",
             "source": {"kind": "tool", "seq": 9}}]})}
        ctx = _Ctx()
        ctx.api = _Api([reply])
        out = asyncio.run(_route_compress(ctx, {"messages": msgs, "previous": prev, "prompt": "p"}))
        self.assertFalse(out["fallback"])
        self.assertIn("node-delivery.md", json.dumps(out["state"], ensure_ascii=False))

    def test_compress_replaces_superseded_previous(self):
        """previous 里的旧状态可被新结论替换，不再与旧版一起累积。"""
        prev = {"facts": [{"text": "dev-node-2 health=alive", "source": "s1"},
                          {"text": "工单 T-20261130-0035 存在", "source": "s2"}],
                "conflicts": [{"key": "dev-node-2.health", "old": "alive", "new": "lost"}]}
        msgs = [{"role": "tool", "content": "dev-node-2 health=lost"}]
        reply = {"ok": True, "content": json.dumps({"facts": [
            {"text": "dev-node-2 health=lost", "source": {"seq": 0}},
            {"text": "工单 T-20261130-0035 存在", "source": {"seq": 1}}],
            "conflicts": []})}
        ctx = _Ctx()
        ctx.api = _Api([reply])
        out = asyncio.run(_route_compress(ctx, {"messages": msgs, "previous": prev, "prompt": "p"}))
        self.assertFalse(out["fallback"])
        self.assertEqual([f["text"] for f in out["state"]["facts"]],
                         ["dev-node-2 health=lost", "工单 T-20261130-0035 存在"])
        self.assertEqual(out["state"]["conflicts"], [])

    def test_compress_last_chunk_wins_without_semantic_gate(self):
        """系统不替压缩者判语义：模型自己输出“完整状态”，末块给什么就用什么。

        上一版在末块缺旧事实时整批丢弃再 merge 原始回执，结果记忆越压越大；
        现在只认结构，语义完整性由压缩者按提示词负责。
        """
        prev = {"facts": [{"text": "旧事实", "source": "old"}]}
        msgs = [{"role": "user", "content": "a/b.md 14"},
                {"role": "user", "content": "c/d.md 30"}]
        r1 = {"ok": True, "content": json.dumps({"facts": [{"text": "a/b.md 14", "source": {"seq": 0}}]})}
        r2 = {"ok": True, "content": json.dumps({"facts": [{"text": "c/d.md 30", "source": {"seq": 1}}]})}
        ctx = _Ctx()
        ctx.api = _Api([r1, r2])
        out = asyncio.run(_route_compress(ctx, {"messages": msgs, "previous": prev,
                                                "prompt": "p", "chunk_chars": 5}))
        self.assertFalse(out["fallback"])
        self.assertEqual([f["text"] for f in out["state"]["facts"]], ["c/d.md 30"])

    def test_compress_empty_state_keeps_previous(self):
        """压缩者回空状态时不能把已有记忆清空：没有新结论就沿用上一轮快照。"""
        prev = {"facts": [{"text": "旧事实", "source": "old"}]}
        msgs = [{"role": "user", "content": "没有新结论"}]
        ctx = _Ctx()
        ctx.api = _Api([{"ok": True, "content": "{}"}])
        out = asyncio.run(_route_compress(ctx, {"messages": msgs, "previous": prev,
                                                "prompt": "p"}))
        self.assertFalse(out["fallback"])
        self.assertEqual(out["state"]["facts"][0]["text"], "旧事实")


if __name__ == "__main__":
    unittest.main()
