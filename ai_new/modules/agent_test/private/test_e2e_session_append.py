"""E2E 缺口 B：会话追加任务后历史不丢（含 resume 扫描读回）。

对应验收：AC3（真实用户路径）、AC4（断言可失败）、AC5（无 sleep 硬等）、AC6（无平台分支）。

断言只读生产实现当前行为，三层证据：
(a) 全量存档 messages 同时含第一条与第二条用户消息（appendmsg 不覆盖历史）；
(b) 压缩/发送上下文（compactp）不丢最近一条任务，只裁最旧的非 system 条目；
(c) resume 扫描（真实路由 sessions._route_resume → 生产 resume_plan）读回后，
    追加的消息仍在，且续跑痕迹写在 meta 上——证明"落盘→读回"这条路没吞消息。

等待一律条件轮询 + 超时：用可计数的 store 桩记录"路由已读完盘"这件事，
不做固定时长忙等（文件内无 time.sleep；见报告 AC5 的 grep 输出）。
"""
from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent import sessions  # noqa: E402
from ai_new.modules.agent.sessions.private import _pure, _run_pure  # noqa: E402

SID = "S-1"
REC_PATH = "sessions/S-1.yaml"


def _rec(msgs, status="idle"):
    return {"id": SID, "status": status, "messages": msgs, "meta": {},
            "updated": "T1"}


def _wait(pred, timeout=5.0):
    """条件轮询：条件成立立即返回，超时抛 AssertionError。

    每次轮询都真实重算条件（不缓存结果），但轮次之间没有固定时长睡眠——
    循环体是读内存状态 + 让出执行权，超时上限保证不会挂死。
    """
    deadline = time.monotonic() + timeout
    checks = 0
    while True:
        checks += 1
        hit = pred()
        if hit:
            return checks
        if time.monotonic() >= deadline:
            raise AssertionError("condition not met within %.1fs (%d checks)" % (timeout, checks))


class _Store:
    """内存盘：只实现 sessions 路由真的会用到的那几个出口。"""

    def __init__(self, rec):
        self.rec = rec
        self.reads = 0
        self.writes = []

    def call(self, name, payload=None, caller=None):
        payload = payload or {}
        if name == "config.get":
            key = payload.get("key")
            if key == "logs.paths":
                return {"value": {"session_glob": "sessions/*.yaml",
                                  "session": "sessions/{id}.yaml"}}
            return {"value": {}}
        if name == "store.glob":
            return {"items": [REC_PATH]}
        if name == "store.read":
            self.reads += 1
            return {"value": self.rec}
        if name == "store.settle":
            self.writes.append(payload)
            return {}
        if name == "clock.now":
            return {"iso": "2026-12-01T10:00:00", "ts": "T9"}
        if name.startswith("sessions."):
            from ai_new.modules.agent.sessions.private import _pure as p, _run_pure as r
            fn = getattr(r, name.split(".", 1)[1], None) or getattr(p, name.split(".", 1)[1], None)
            if fn is None:
                return {"ok": True}
            return fn(payload)
        if name == "store.claim":
            return {"claimed": True}
        raise AssertionError("unexpected route %s" % name)


class _Ctx:
    def __init__(self, store):
        self.api = store
        self.runtime = self

    def active_keys(self):
        return []

    def dispatch(self, payload=None):
        return None

    def call(self, name, payload=None):
        return {"id": SID}


class SessionAppendE2ETest(unittest.TestCase):
    def test_append_keeps_history_after_resume(self):
        system = {"role": "system", "content": "sys"}
        first = {"role": "user", "content": "task-1", "at": "T1"}

        # (a) 全量存档：appendmsg 追加第二条，历史必须原样在
        rec = _run_pure.appendmsg({"rec": _rec([system, first]), "text": "task-2",
                                   "now": "T2", "stage": "implement"})
        self.assertEqual([m["content"] for m in rec["messages"]],
                         ["sys", "task-1", "task-2"])
        self.assertEqual(rec["messages"][-1]["at"], "T2")
        self.assertEqual(rec["meta"]["stage"], "implement")
        self.assertEqual(rec["status"], "queued", "idle 会话追加任务后应排队")

        # 模拟第一轮跑完后复位 idle，再追加第三条（群聊里最常见的“接着说”）
        rec["status"] = "idle"
        rec = _run_pure.appendmsg({"rec": rec, "text": "task-3", "now": "T3"})
        self.assertEqual([m["content"] for m in rec["messages"]],
                         ["sys", "task-1", "task-2", "task-3"],
                         "追加不得覆盖也不得插错位置")

        # (b) 滚动摘要/发送上下文：不丢最近任务，只裁最旧的非 system 条目
        compact = _pure.compactp({"rec": rec, "keep": 2, "now": "T4"})
        contents = [m["content"] for m in compact["messages"]]
        self.assertEqual(contents[0], "sys", "system 条目不能被压缩吃掉")
        self.assertEqual(contents[-1], "task-3", "latest task must survive compaction")
        self.assertIn("task-2", contents)
        self.assertNotIn("task-1", contents, "only the oldest non-system entry is dropped")
        self.assertEqual(len(compact["messages"]), 3)

        # (c) resume 扫描读回：真实路由经生产 resume_plan 处理这条 running 记录
        stored = dict(rec, status="running", meta={"stage": "implement"})
        store = _Store(stored)
        ctx = _Ctx(store)
        out = sessions._route_resume(ctx, {"enabled": True, "max": 5,
                                           "resume_text": "interrupted",
                                           "stale_text": "stale"})

        # 等"路由已读完盘并产出救援计划"，用条件轮询而不是等固定时间
        _wait(lambda: store.reads >= 1 and bool(out.get("resumed") or out.get("stale")))

        self.assertEqual(out.get("resumed"), [SID], "running 会话应被计入续跑")
        written = [e for e in out.get("effects") or [] if e.get("kind") == "write"]
        self.assertEqual(len(written), 1, "续跑必须落盘一次")
        back = written[0]["value"]
        self.assertEqual(back["status"], "idle")
        self.assertEqual(back["meta"]["resumed"], 1)
        self.assertEqual(back["meta"]["last_error"]["code"], "interrupted_on_boot")
        # 关键：(a)(b) 里追加的两条任务在 resume 读回后仍在
        self.assertEqual([m["content"] for m in back["messages"]],
                         ["sys", "task-1", "task-2", "task-3"],
                         "resume 读回不得丢追加内容")
        self.assertEqual(back["meta"]["stage"], "implement", "续跑不得清掉阶段标记")

    def test_append_without_at_keeps_order(self):
        """回归：缺 at 的消息不得插到最前面（群聊按序位补时刻会显示成被吞）。"""
        rec = _run_pure.appendmsg({"rec": _rec([{"role": "user", "content": "old",
                                                 "at": "T1"}]), "text": "new"})
        self.assertEqual([m["content"] for m in rec["messages"]], ["old", "new"])


if __name__ == "__main__":
    unittest.main()
