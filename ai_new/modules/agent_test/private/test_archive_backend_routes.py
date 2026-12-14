"""Test archive route registration and wrappers, optional zstd support and explicit errors for unsupported algorithms."""
import gzip
import hashlib
import json
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common import archive as archive_mod
from ai_new.modules.agent_common.archive.private import _engine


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
        self.assertEqual(len(names), 10)
        self.assertIn("archive.rebuild_index", names)
        for name, _fn, module, internal in reg.calls[1:]:
            self.assertEqual(module, "archive")
            self.assertFalse(internal)

    def test_wrappers_forward_payload(self):
        ctx = mock.Mock()
        with mock.patch.object(archive_mod._engine, "resolve_abs", return_value="abs") as ra, \
                mock.patch.object(archive_mod._engine, "scan", return_value={"s": 1}) as scan, \
                mock.patch.object(archive_mod._engine, "compress", return_value={"c": 1}) as comp, \
                mock.patch.object(archive_mod._engine, "stats", return_value={"t": 1}) as st, \
                mock.patch.object(archive_mod._engine, "metrics", return_value={"m": 1}) as me, \
                mock.patch.object(archive_mod._engine, "rebuild_index", return_value={"r": 1}) as rb:
            self.assertEqual(archive_mod._resolve_abs(ctx, None), "abs")
            self.assertEqual(archive_mod._resolve_abs(ctx, {"module": "m"}), "abs")
            self.assertEqual(archive_mod._route_scan(ctx, None), {"s": 1})
            self.assertEqual(archive_mod._route_compress(ctx, {}), {"c": 1})
            self.assertEqual(archive_mod._route_stats(ctx, None), {"t": 1})
            self.assertEqual(archive_mod._route_metrics(ctx, {}), {"m": 1})
            self.assertEqual(archive_mod._route_rebuild_index(ctx, {"roots": []}), {"r": 1})
        ra.assert_any_call(ctx, {}); ra.assert_any_call(ctx, {"module": "m"})
        scan.assert_any_call(ctx, {})
        comp.assert_any_call(ctx, {})
        st.assert_any_call(ctx, {})
        me.assert_any_call(ctx, {})
        rb.assert_any_call(ctx, {"roots": []})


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
            raw = payload.get("text") or b""
            if isinstance(raw, str):
                raw = raw.encode()
            return {"ok": True, "hex": hashlib.sha256(raw).hexdigest()}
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


class EngineIdempotencyAndRebuildTest(unittest.TestCase):
    """复合幂等键（绝对路径+原文 sha256）与 .gz 反查重建（archive-gc Q.idem.key/Q.crash.reenter）。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="arc-test-")
        self.ctx = Ctx(self.tmp)
        self.data_dir = Path(self.tmp) / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.src = self.data_dir / "demo.yaml"
        self.cfg = {"algorithm": "gzip", "compress_level": 6, "max_attempts": 2}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _compress(self, data):
        self.src.write_bytes(data)
        return _engine.compress(self.ctx, {"paths": [str(self.src)]})

    def test_unchanged_original_skips_changed_recompresses(self):
        data = b"hello archive\n" * 100
        first = self._compress(data)
        self.assertEqual(first["items"][0]["status"], "compressed")
        self.assertFalse(self.src.exists())  # 压缩成功后原文删除

        # 同内容原文重建：sha256 与索引一致 → 幂等跳过，不重压。
        self.src.write_bytes(data)
        skipped = _engine._compress_one(self.ctx, str(self.src), "cat", self.cfg)
        self.assertEqual(skipped["status"], "skipped")
        self.assertEqual(skipped["reason"], "already_archived")

        # 同路径原文被替换：sha 不符 → 不得跳过，重新压缩覆盖旧 .gz。
        self.src.write_bytes(b"different content\n" * 50)
        recompressed = _engine._compress_one(self.ctx, str(self.src), "cat", self.cfg)
        self.assertEqual(recompressed["status"], "compressed")
        self.assertTrue(Path(str(self.src) + ".gz").is_file())

    def test_rebuild_index_from_gz_after_index_loss(self):
        data = b"recover me\n" * 50
        first = self._compress(data)
        self.assertEqual(first["summary"]["compressed"], 1)
        index_file = Path(self.tmp) / "archive-index" / "index.json"
        self.assertTrue(index_file.exists())
        index_file.unlink()  # 模拟索引台账丢失

        # 读路径仍按 outcomes 承诺报 archive_index_missing，不静默返空。
        with self.assertRaises(_engine.ArchiveCorrupt) as cm:
            _engine.resolve_abs(self.ctx, {"abs": str(self.src)})
        self.assertEqual(cm.exception.code, "archive_index_missing")

        # 显式完整扫描重建：解压 .gz 重算 sha256 并回登索引。
        out = _engine.rebuild_index(self.ctx, {"roots": [str(self.data_dir)]})
        self.assertEqual(out["rebuilt"], 1)
        self.assertEqual(out["skipped"], 0)
        self.assertEqual(out["rows"][0]["checksum"], hashlib.sha256(data).hexdigest())

        # 重建后透明读恢复原文。
        res = _engine.resolve_abs(self.ctx, {"abs": str(self.src)})
        self.assertTrue(res["exists"])
        self.assertEqual(res["raw"], data)

        # 再次重建幂等：已有 archived 记录且 .gz 在 → skipped。
        again = _engine.rebuild_index(self.ctx, {"roots": [str(self.data_dir)]})
        self.assertEqual(again["rebuilt"], 0)
        self.assertEqual(again["skipped"], 1)

    def test_rebuild_continues_on_corrupt_stream(self):
        good = self.data_dir / "good.yaml.gz"
        good.write_bytes(gzip.compress(b"good"))
        bad = self.data_dir / "bad.yaml.gz"
        bad.write_bytes(b"not-a-real-gzip")
        out = _engine.rebuild_index(self.ctx, {"roots": [str(self.data_dir)]})
        self.assertEqual(out["rebuilt"], 1)
        errors = [r for r in out["rows"] if r.get("error")]
        self.assertEqual(len(errors), 1)
        self.assertIn("bad.yaml", errors[0]["original"])


if __name__ == "__main__":
    unittest.main()
