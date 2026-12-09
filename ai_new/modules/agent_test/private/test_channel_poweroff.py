"""频道日志的下电语义：一频道一行一消息，追加写最怕留个半截末行。

这里测 channel 自己的承诺，不重复测 store：
- 下电时留下半截行（JSON 未闭合），读频道不许整体报错，只跳过坏行；
- 游标只按完整行推进，绝不跨过坏行——否则重连后中间那几条永久丢失；
- 坏行在中间也不许把后面完整行一起吞掉；
- 重启后再追加，since 从旧游标继续，不漏不重。
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent.channel import _read_rows  # noqa: E402
from ai_new.modules.agent.channel.private import _pure  # noqa: E402


class _Codec:
    @staticmethod
    def json_decode(text):
        try:
            return {"ok": True, "value": json.loads(text)}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)}

    @staticmethod
    def json_encode(value):
        return {"text": json.dumps(value, ensure_ascii=False)}


def _row(seq, content="第%d条" % 0):
    return {"id": "c-%06d" % seq, "seq": seq, "channel": "c", "role": "user",
            "content": content, "ts": seq, "meta": {}}


class _Ctx:
    def __init__(self, text):
        self._text = text
        self.codec = _Codec()
        self.api = self

    def call(self, name, payload, caller=None):
        if name == "config.get":
            return {"value": {"channel": "logs/{id}.jsonl"}}
        if name == "store.read_text":
            return {"value": self._text}
        if name == "channel.split":
            return _pure.split(payload)
        if name == "codec.json_decode":
            return _Codec.json_decode(payload.get("text"))
        if name == "codec.json_encode":
            return _Codec.json_encode(payload.get("value"))
        raise AssertionError("未预期的调用：" + name)


def _lines(rows, tail=""):
    body = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
    return body + ("\n" + tail if tail else "")


class NormalTest(unittest.TestCase):
    def test_all_whole_lines_are_read(self):
        rows = [_row(i, "内容%d" % i) for i in range(1, 4)]
        got = _read_rows(_Ctx(_lines(rows)), "c")
        self.assertEqual([r["seq"] for r in got], [1, 2, 3])


class FaultTest(unittest.TestCase):
    def test_non_json_line_is_skipped_not_fatal(self):
        """运维误写一行纯文本不许让整个频道读不出来。"""
        text = _lines([_row(1)], tail="这不是 JSON")
        self.assertEqual([r["seq"] for r in _read_rows(_Ctx(text), "c")], [1])

    def test_empty_channel_reads_nothing(self):
        self.assertEqual(_read_rows(_Ctx(""), "c"), [])


class PoweroffTest(unittest.TestCase):
    def test_half_written_last_line_is_dropped(self):
        """下电时最后一行只写了一半：读出来的必须是前两条完整消息。"""
        rows = [_row(1), _row(2)]
        half = '{"id": "c-000003", "seq": 3, "channel": "c", "role": "us'
        got = _read_rows(_Ctx(_lines(rows, half)), "c")
        self.assertEqual([r["seq"] for r in got], [1, 2], "半截行被当成消息读出来了")

    def test_cursor_stops_before_half_line(self):
        """游标只能停到最后一条完整行，跨过坏行就等于永久丢消息。"""
        rows = [_row(1), _row(2)]
        half = '{"seq": 3, "content": "写'
        ctx = _Ctx(_lines(rows, half))
        out = _pure.tail({"rows": _read_rows(ctx, "c"), "channel": "c", "limit": 5,
                          "default_limit": 5, "max_limit": 50})
        self.assertEqual(out["cursor"], 2)
        self.assertEqual(len(out["messages"]), 2)

    def test_half_line_in_the_middle_keeps_later_lines(self):
        """坏行夹在中间：后面完整行仍要读出来，不能因为一行坏就截断。"""
        text = _lines([_row(1)]) + "\n{\"seq\": 2, \"cont\n" + json.dumps(_row(3), ensure_ascii=False)
        self.assertEqual([r["seq"] for r in _read_rows(_Ctx(text), "c")], [1, 3])


class RecoverTest(unittest.TestCase):
    def test_resume_from_old_cursor_skips_nothing(self):
        """重启后补写两条：since 从旧游标续，既不重读也不漏读。"""
        rows = [_row(1), _row(2)]
        ctx = _Ctx(_lines(rows))
        first = _pure.since({"rows": _read_rows(ctx, "c"), "cursor": 0})
        self.assertEqual([i["seq"] for i in first["items"]], [1, 2])

        rows += [_row(3), _row(4)]
        ctx2 = _Ctx(_lines(rows))
        nxt = _pure.since({"rows": _read_rows(ctx2, "c"), "cursor": first["cursor"]})
        self.assertEqual([i["seq"] for i in nxt["items"]], [3, 4], "续读重复或漏条")
        self.assertEqual(nxt["cursor"], 4)

    def test_bad_cursor_is_400_not_500(self):
        got = _pure.since({"rows": [], "cursor": "abc"})
        self.assertFalse(got["ok"])
        self.assertEqual(got["status"], 400)


if __name__ == "__main__":
    unittest.main()
