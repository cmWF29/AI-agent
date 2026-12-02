"""T-20261202-0017 单测：sessions.wire_stats 只读诊断（AC1/AC2/AC5）。

跑法：python3 -m unittest test_wire_stats -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent.sessions.private._stats import wire_stats_p  # noqa: E402

ZERO = {"session_id": "", "found": False, "pointer_count": 0,
        "bypass_file_count": 0, "missing_file_count": 0, "total_bytes": 0,
        "pointers": [], "dedup_bypass_files": [], "missing_files": []}


def _rec(sid, msgs):
    return {"id": sid, "messages": msgs}


def test_missing_session_returns_zero_structure():
    # AC5：会话不存在 → 零值 + found=False，不抛异常
    assert wire_stats_p({"session_id": "nope", "rec": None}) == dict(
        ZERO, session_id="nope")


def test_session_without_wire_returns_zero():
    # AC5：有会话但无报文
    out = wire_stats_p({"session_id": "s1", "rec": _rec("s1", [{"wire": None}])})
    assert out["found"] is True and out["total_bytes"] == 0
    assert out["pointers"] == [] and out["missing_files"] == []


def test_pointers_dedup_and_total_bytes():
    # AC1/AC3：指针去重按 seq 首次出现顺序；字节按 UTF-8 累加
    msgs = [{"wire": {"ref": "a.jsonl"}}, {"wire": {"ref": "b.jsonl"}},
            {"wire": {"ref": "a.jsonl"}}]
    docs = {"a.jsonl": "中文", "b.jsonl": "ab"}  # 6 + 2 字节
    out = wire_stats_p({"session_id": "s1", "rec": _rec("s1", msgs), "docs": docs})
    assert out["pointers"] == ["a.jsonl", "b.jsonl"]
    assert out["total_bytes"] == 8
    assert out["missing_files"] == []


def test_missing_files_reported_not_swallowed():
    # AC3：读不到记为 missing，而不是像 wire_load 那样静默退回摘要
    docs = {"a.jsonl": "x", "gone.jsonl": None}
    msgs = [{"wire": {"ref": "a.jsonl"}}, {"wire": {"ref": "gone.jsonl"}}]
    out = wire_stats_p({"session_id": "s1", "rec": _rec("s1", msgs), "docs": docs})
    assert out["missing_files"] == ["gone.jsonl"]
    assert out["total_bytes"] == 1


def test_inline_wire_counted_and_dedup_bypass_is_unsupported():
    # AC3：旧内联报文按内联 JSON 字节计；dedup_bypass_files 当前无采集源，恒空
    msgs = [{"wire": {"url": "u", "body": "ab"}}]
    out = wire_stats_p({"session_id": "s1", "rec": _rec("s1", msgs), "docs": {}})
    assert out["total_bytes"] > 0
    assert out["pointers"] == [] and out["dedup_bypass_files"] == []
    assert set(out) == set(ZERO)


def test_blank_session_fills_id_from_rec():
    out = wire_stats_p({"session_id": "", "rec": _rec("s9", [])})
    assert out["session_id"] == "s9" and out["found"] is True


class WireStatsTest(unittest.TestCase):
    test_blank_session_fills_id_from_rec = staticmethod(test_blank_session_fills_id_from_rec)
    test_missing_session_returns_zero_structure = staticmethod(test_missing_session_returns_zero_structure)
    test_session_without_wire_returns_zero = staticmethod(test_session_without_wire_returns_zero)
    test_pointers_dedup_and_total_bytes = staticmethod(test_pointers_dedup_and_total_bytes)
    test_missing_files_reported_not_swallowed = staticmethod(test_missing_files_reported_not_swallowed)
    test_inline_wire_counted_and_dedup_bypass_is_unsupported = staticmethod(
        test_inline_wire_counted_and_dedup_bypass_is_unsupported)


if __name__ == "__main__":
    for n, f in sorted(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
    print("all wire_stats tests passed")
