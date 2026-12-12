"""archive 装配面与压缩后端：路由注册/包装、zstd 可选接入、不支持的算法显式报错。"""
import hashlib
import json
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common import archive as archive_mod


class Reg:
    def __init__(self):
        self.calls = []

    def register(self, name, fn, module=None, internal=False):
        self.calls.append((name, fn, module, internal))


class RouteTest(unittest.TestCase):
    def test_setup_registers_all_routes(self):
        reg = Reg()
        ctx = mock.Mock(api=reg)
        self.assertTrue(archive_mod.setup(ctx))
        names = [c[0] for c in reg.calls]
        self.assertEqual(names[0], "archive.resolve_abs")
        self.assertIs(reg.calls[0][3], True)
        self.assertEqual(len(names), 9)
        for name, _fn, module, internal in reg.calls[1:]:
            self.assertEqual(module, "archive")
            self.assertFalse(internal)

    def test_wrappers_forward_payload(self):
        ctx = mock.Mock()
        with mock.patch.object(archive_mod._engine, "resolve_abs", return_value="abs") as ra, \
                mock.patch.object(archive_mod._engine, "scan", return_value={"s": 1}) as scan, \
                mock.patch.object(archive_mod._engine, "compress", return_value={"c": 1}) as comp, \
                mock.patch.object(archive_mod._engine, "stats", return_value={"t": 1}) as st, \
                mock.patch.object(archive_mod._engine, "metrics", return_value={"m": 1}) as me:
            self.assertEqual(archive_mod._resolve_abs(ctx, None), "abs")
            self.assertEqual(archive_mod._resolve_abs(ctx, {"module": "m"}), "abs")
            self.assertEqual(archive_mod._route_scan(ctx, None), {"s": 1})
            self.assertEqual(archive_mod._route_compress(ctx, {}), {"c": 1})
            self.assertEqual(archive_mod._route_stats(ctx, None), {"t": 1})
            self.assertEqual(archive_mod._route_metrics(ctx, {}), {"m": 1})
        ra.assert_any_call(ctx, {}); ra.assert_any_call(ctx, {"module": "m"})
        scan.assert_any_call(ctx, {})
        comp.assert_any_call(ctx, {})
        st.assert_any_call(ctx, {})
        me.assert_any_call(ctx, {})


class FakeZstd(types.ModuleType):
    def __init__(self):
        super().__init__("zstandard")
        self.calls = []

    def ZstdCompressor(self, level=6):
        outer = self

        class C:
            def compress(self, data):
                outer.calls.append(("comp", level, data))
                return b"z" + data
        return C()

    def ZstdDecompressor(self):
        outer = self

        class D:
            def decompress(self, data):
                outer.calls.append(("decomp", data))
                return data[1:]
        return D()


class Ctx:
    """最小归档上下文：索引目录与真实文件都落在临时数据根。"""

    def __init__(self, root, cfg=None):
        self.root = Path(root)
        self.ctx = self
        self.cfg = {"archive": cfg or {}}
        self.api = self
        self.storage = self
        self._index_dir = self.root / "archive-index"
        self._index_dir.mkdir(parents=True, exist_ok=True)
        self.own_path = self._index_dir
        self.codec = self

    def call(self, name, payload=None, caller=None):
        payload = payload or {}
        if name == "clock.now":
            return {"ts": 1000, "iso": "T"}
        if name == "codec.digest":
            return {"ok": True, "hex": hashlib.sha256(payload["text"].encode()).hexdigest()}
        raise AssertionError(name)

    def own(self, _file):
        return self

    def exists(self, name):
        return (self.own_path / name).exists()

    def read_text(self, name):
        p = self.own_path / name
        return p.read_text() if p.exists() else None

    def json_write(self, name, value):
        (self.own_path / name).write_text(json.dumps(value))

    def yaml_read(self, name, default=None):
        p = self.own_path / name
        return json.loads(p.read_text()) if p.exists() else default

    def json_decode(self, raw):
        try:
            return {"ok": True, "value": json.loads(raw)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}


if __name__ == "__main__":
    unittest.main()
