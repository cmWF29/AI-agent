"""工作记忆纯函数与压缩路由：保真校验、分块、失败兜底。"""
import asyncio
import json
import unittest

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.memory import _route_compress, setup
from ai_new.modules.agent_common.memory.private import _pure
from ai_new.modules.agent_common.react.private import _pure as react_pure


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


class MemoryPureTest(unittest.TestCase):
    def test_empty_normalize_and_render(self):
        self.assertEqual(_pure.empty()["facts"], [])
        st = _pure.normalize({"state": {
            "facts": ["裸事实", {"id": "F1", "text": "路径 a/b.md", "source": {"kind": "tool", "junk": 1}},
                       None, {"no": "text"}],
            "decisions": [{"text": "票层不进索引", "source": "用户第3轮"}, 7],
            "artifacts": [{"path": "docs/x.md", "bytes": 3, "source": {"kind": "artifact"}}],
            "open": ["未决", {"text": "另一个未决"}],
            "conflicts": [{"key": "k", "old": "5", "new": "14", "source": {"kind": "tool"}}]}})
        self.assertEqual(st["facts"][0]["text"], "裸事实")
        self.assertEqual(st["facts"][1]["source"], {"kind": "tool"})
        self.assertEqual(st["decisions"][0]["source"], "用户第3轮")
        self.assertEqual(st["open"], ["未决", "另一个未决"])
        self.assertEqual(st["conflicts"][0]["source"], {"kind": "tool"})
        self.assertEqual(_pure.render({"memory": {}})["text"], "")
        text = _pure.render({"memory": st})["text"]
        self.assertIn("## 工作记忆", text)
        self.assertIn("票层不进索引", text)
        self.assertIn("路径 a/b.md", text)
        self.assertIn("docs/x.md", text)
        self.assertIn("冲突", text)

    def test_render_fallback_mark_true_puts_literal_on_first_line(self):
        """fallback=True：标记字面量独占首行，其后换行接原渲染内容。"""
        st = _pure.normalize({"state": {"facts": [{"text": "F", "source": "s"}]}})
        st["fallback"] = True
        self.assertEqual(_pure.render({"memory": st})["text"],
                         "兜底原文，需回查\n"
                         "## 工作记忆\n以下事实带来源；需要细节时先读来源/句柄，禁止凭印象补全。"
                         "\n### 事实\n- [F1] F（来源：s）")

    def test_render_fallback_false_keeps_exact_output(self):
        """fallback=False：输出与加标记前逐字节一致，断言完整期望串。"""
        st = _pure.normalize({"state": {"facts": [{"text": "F", "source": "s"}]}})
        self.assertFalse(st["fallback"])
        self.assertEqual(_pure.render({"memory": st})["text"],
                         "## 工作记忆\n以下事实带来源；需要细节时先读来源/句柄，禁止凭印象补全。"
                         "\n### 事实\n- [F1] F（来源：s）")

    def test_context_view_prefers_memory_over_summary(self):
        msgs = [{"role": "system", "content": "sys"},
                {"role": "user", "content": "旧用户"},
                {"role": "user", "content": "本轮指令"}]
        view = react_pure.context_view({"messages": msgs, "summary": "旧摘要",
                                        "memory_text": "## 工作记忆\n- F1 事实"})["messages"]
        self.assertTrue(any(m.get("kind") == "working-memory" for m in view))
        self.assertFalse(any(m.get("kind") == "summary" for m in view))
        self.assertEqual(view[-1]["content"], "本轮指令")
        view2 = react_pure.context_view({"messages": msgs, "summary": "旧摘要"})["messages"]
        self.assertTrue(any(m.get("kind") == "summary" for m in view2))

    def test_merge_dedupe_and_ids(self):
        prev = {"facts": [{"text": "同一事实", "source": "s"}], "open": ["待办"]}
        delta = {"facts": [{"text": "同一事实", "source": "s"},
                           {"text": "新事实", "source": "t"}],
                 "decisions": [{"text": "决定"}],
                 "artifacts": [{"path": "a.md"}, {"path": "a.md"}],
                 "open": ["待办", "新待办"],
                 "conflicts": [{"key": "k", "old": "1", "new": "2"}]}
        out = _pure.merge({"previous": prev, "delta": delta, "now": "t"})
        self.assertEqual(len(out["facts"]), 2)
        self.assertEqual(out["facts"][0]["id"], "F1")
        self.assertEqual(out["facts"][1]["id"], "F2")
        self.assertEqual(out["open"], ["待办", "新待办"])
        self.assertEqual(len(out["artifacts"]), 1)
        self.assertEqual(len(out["conflicts"]), 1)

    def test_entities_and_validate(self):
        src = "把 a/b.md 里 T-20261203-0011 的 14 篇和 6000 字符写进 index.yaml"
        ents = _pure.collect_entities({"text": src})
        for item in ("a/b.md", "index.yaml", "T-20261203-0011", "14 篇", "6000 字符"):
            self.assertIn(item, ents)
        good = {"facts": [{"text": "a/b.md index.yaml T-20261203-0011 14 篇 6000 字符"}]}
        self.assertTrue(_pure.validate({"source": src, "state": good})["ok"])
        bad = _pure.validate({"source": src, "state": {"facts": [{"text": "a/b.md"}]}})
        self.assertFalse(bad["ok"])
        self.assertIn("index.yaml", bad["missing"])
        invented = _pure.validate({"source": "a/b.md", "state": {"facts": [{"text": "ghost/x.md"}]}})
        self.assertIn("ghost/x.md", invented["invented"])
        # 工具回执的协议元数据不是业务实体：时间戳/seq/size/offset 不得触发虚假丢事实。
        meta = ('{"at": 1796346173.8004498, "seq": 13, "size": 20006, "offset": 13821, '
                '"path": "ai_new/modules/tickets/data/projects/ai-agent/tickets", '
                '"url": "api.deepseek.com/v1/chat/completions", '
                '"wire": "wire/pm-132/1796346173.8004498.jsonl"}')
        self.assertEqual(_pure.collect_entities({"text": meta}), [])
        # 硬约束只认用户原话；助理举例和工具元数据不因措辞变化触发原轮兜底。
        user = "审计最近 20 张工单，超过 24小时未结"
        assistant = "例如 23 小时 vs 25 小时，5 个问题"
        out = _pure.validate({"source": user + assistant, "required": user,
                              "state": {"facts": [{"text": "最近20张；24 小时未结"}]}})
        self.assertTrue(out["ok"], out)

    def test_fallback_and_chunk(self):
        msgs = [{"role": "user", "content": "决定 a/b.md"},
                {"role": "tool", "content": "14 篇"},
                {"role": "assistant", "content": "结论"},
                {"role": "tool", "content": ""}]
        st = _pure.fallback({"messages": msgs, "now": "t"})
        self.assertTrue(st["fallback"])
        self.assertEqual(st["decisions"][0]["text"], "决定 a/b.md")
        self.assertEqual(len(st["facts"]), 2)
        chunks = _pure.chunk({"messages": msgs, "limit": 10})["chunks"]
        self.assertEqual(len(chunks), 2)
        chunks2 = _pure.chunk({"messages": msgs, "limit": 999})["chunks"]
        self.assertEqual(len(chunks2), 1)
        self.assertEqual(_pure.chunk({"messages": [], "limit": 1})["chunks"], [])


    def test_source_items_dedupe_and_render_sections(self):
        self.assertEqual(_pure._source(" 工具:read "), "工具:read")
        self.assertEqual(_pure._source(3), "")
        self.assertEqual(_pure._source({"kind": "tool", "hidden": "x", "path": ""}), {"kind": "tool"})
        self.assertEqual(_pure._items([" ", "ok", 3, {"path": "a"}, {"x": 1}], ("text", "path")),
                         [{"text": "ok"}, {"path": "a"}])
        self.assertEqual(_pure._dedupe([3, {"text": ""}, {"text": "a"}, {"text": "a"}], ("text",)),
                         [{"text": "a"}])
        text = _pure.render({"memory": {"facts": [{"text": "只有事实", "source": "s"}]}})["text"]
        self.assertIn("### 事实", text)
        self.assertNotIn("### 决定", text)
        self.assertEqual(_pure.fallback({"messages": [{"role": "assistant", "content": "结论"},
                                                     {"role": "system", "content": "忽略"}]})["facts"]
                         [0]["text"], "结论")
        rich = _pure.render({"memory": {
            "facts": [{"text": "事实", "evidence": {"call": "rg", "seq": 2}, "source": {"kind": "tool"}}],
            "artifacts": [{"path": "a.md", "bytes": 12, "source": {"kind": "artifact"}}],
            "conflicts": [{"key": "n", "old": "5", "new": "14", "source": {"kind": "tool"}}]}})["text"]
        self.assertIn("证据：call=rg", rich)
        self.assertIn("12 B", rich)
        self.assertIn("5 → 14", rich)
        self.assertEqual(_pure._source({"kind": "artifact", "hidden": "x"}), {"kind": "artifact"})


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
                                                "previous": {}, "prompt": ""}))
        self.assertTrue(out["fallback"])
        self.assertTrue(out["ok"])
        self.assertTrue(any(f["text"] == "a/b.md" for f in out["state"]["decisions"]))
        ctx.api = _Api()
        out = asyncio.run(_route_compress(ctx, {
            "messages": [{"role": "user", "content": "a/b.md"}],
            "previous": {"facts": [{"text": "旧"}]},
            "prompt": "p", "failed": {"error": "net"}}))
        self.assertEqual(out["calls"], 0, "失败轮不应再打压缩模型")
        self.assertEqual(out["state"]["facts"][0]["text"], "旧")

    def test_compress_llm_fail_json_fail_and_invented(self):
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
        bad = json.dumps({"facts": [{"text": "ghost/x.md"}]})
        ctx = _Ctx()
        ctx.api = _Api([{"ok": True, "content": bad}])
        out = asyncio.run(_route_compress(ctx, {"messages": msgs, "prompt": "p"}))
        self.assertTrue(out["fallback"])
        self.assertNotIn("ghost/x.md", json.dumps(out["state"], ensure_ascii=False))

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

    def test_compress_fallback_keeps_latest_state_after_chunks(self):
        """末块校验失败时用最后一个中间状态兜底，不能退回原始 previous。"""
        prev = {"facts": [{"text": "旧事实", "source": "old"}]}
        msgs = [{"role": "user", "content": "a/b.md 14"},
                {"role": "user", "content": "c/d.md 30"}]
        r1 = {"ok": True, "content": json.dumps({"facts": [{"text": "a/b.md 14", "source": {"seq": 0}}]})}
        r2 = {"ok": True, "content": json.dumps({"facts": [{"text": "c/d.md 30", "source": {"seq": 1}}]})}
        ctx = _Ctx()
        ctx.api = _Api([r1, r2])
        out = asyncio.run(_route_compress(ctx, {"messages": msgs, "previous": prev,
                                                "prompt": "p", "chunk_chars": 5}))
        self.assertTrue(out["fallback"])
        texts = [f["text"] for f in out["state"]["facts"]] + [
            d["text"] for d in out["state"]["decisions"]]
        self.assertIn("旧事实", texts)
        self.assertIn("a/b.md 14", texts)
        self.assertIn("c/d.md 30", texts)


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
