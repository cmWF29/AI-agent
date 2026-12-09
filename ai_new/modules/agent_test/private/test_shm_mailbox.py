"""共享内存信箱：文件与目录权限必须钉死（R-04）。"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.api.private import _serve  # noqa: E402


class IpcTokenCompareTest(unittest.TestCase):
    """IPC 令牌必须常量时间比较（R-07）：用源码探针钉住实现，避免回退成 `!=`。"""

    def test_uses_compare_digest(self):
        src = Path(_serve.__file__).read_text(encoding="utf-8")
        self.assertIn("hmac.compare_digest", src)
        self.assertNotIn('rec.get("token") != token', src)


class ShmPermTest(unittest.TestCase):
    def test_mailbox_file_is_0600(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "req.bin"
            _serve._ensure_shm_file(f, size=64)
            self.assertEqual(oct(f.stat().st_mode & 0o777), "0o600")
            self.assertEqual(f.stat().st_size, 64)
            # 再次调用只补权限，不截断已有内容
            _serve._ensure_shm_file(f, size=64)
            self.assertEqual(oct(f.stat().st_mode & 0o777), "0o600")

    @unittest.skipUnless(os.name == "posix", "POSIX 权限位")
    def test_directory_is_0700(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "shm"
            srv = _serve.Server.__new__(_serve.Server)
            srv._threads = []
            srv._stop = __import__("threading").Event()
            srv._start_shm(str(d))
            self.assertEqual(oct(d.stat().st_mode & 0o777), "0o700")
            srv._stop.set()


if __name__ == "__main__":
    unittest.main()
