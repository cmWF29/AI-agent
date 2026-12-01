"""主机读数：真实 /proc 读取 + 各探针失败退化分支。"""
import builtins
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.host.private import _probe  # noqa: E402


class HostProbeTest(unittest.TestCase):
    def test_pkg_name_mapping(self):
        self.assertEqual(_probe._norm_pkg(" Python_Docx.X "), "python-docx-x")
        self.assertEqual(_probe._import_name("python-docx"), "docx")
        self.assertEqual(_probe._import_name("some-pkg"), "some_pkg")
        self.assertEqual(_probe._import_name(""), "")

    def test_mem_reads_proc_and_falls_back(self):
        real = _probe._mem()
        self.assertIsNotNone(real["total_mb"])

        if os.name == "nt":
            with mock.patch.object(_probe, "_win_mem", return_value={
                    "total_mb": 1024.0, "free_mb": 512.0}):
                fallback = _probe._mem()
            self.assertIsNotNone(fallback["total_mb"])
            with mock.patch.object(_probe, "_win_mem", return_value=None):
                empty = _probe._mem()
            self.assertEqual(empty, {"total_mb": None, "free_mb": None})
            return

        with mock.patch.object(builtins, "open", side_effect=OSError):
            with mock.patch.object(os, "sysconf", side_effect=lambda k: 1024):
                fallback = _probe._mem()
        self.assertIsNotNone(fallback["total_mb"])

        with mock.patch.object(builtins, "open", side_effect=OSError):
            with mock.patch.object(os, "sysconf", side_effect=AttributeError):
                empty = _probe._mem()
        self.assertEqual(empty, {"total_mb": None, "free_mb": None})

    def test_win_mem_reads_and_degrades(self):
        """Windows 读数分支在任意宿主都可注入验证：成功、API 返回 0、原语异常。"""
        import ctypes

        fake = mock.Mock()
        fake.kernel32.GlobalMemoryStatusEx.return_value = 1
        with mock.patch.object(ctypes, "windll", fake, create=True):
            got = _probe._win_mem()
        self.assertEqual(got, {"total_mb": 0.0, "free_mb": 0.0})

        fake.kernel32.GlobalMemoryStatusEx.return_value = 0
        with mock.patch.object(ctypes, "windll", fake, create=True):
            self.assertIsNone(_probe._win_mem())

        fake.kernel32.GlobalMemoryStatusEx.side_effect = OSError("no api")
        with mock.patch.object(ctypes, "windll", fake, create=True):
            self.assertIsNone(_probe._win_mem())

    def test_mem_windows_branch(self):
        with mock.patch.object(_probe.os, "name", "nt"), \
                mock.patch.object(_probe, "_win_mem",
                                  return_value={"total_mb": 2048.0, "free_mb": 1024.0}):
            self.assertEqual(_probe._mem(),
                             {"total_mb": 2048.0, "free_mb": 1024.0})
        with mock.patch.object(_probe.os, "name", "nt"), \
                mock.patch.object(_probe, "_win_mem", return_value=None):
            self.assertEqual(_probe._mem(), {"total_mb": None, "free_mb": None})

    def test_disk_and_load_degrades(self):
        ctx = mock.Mock()
        ctx.root = ROOT
        self.assertIsNotNone(_probe._disk(ROOT)["total_gb"])
        with mock.patch.object(_probe.shutil, "disk_usage", side_effect=OSError):
            self.assertEqual(_probe._disk(ROOT), {"total_gb": None, "free_gb": None})
        with mock.patch.object(_probe.os, "getloadavg", side_effect=OSError, create=True):
            self.assertEqual(_probe._load(), {"load1": None})

    def test_info_env_which_executable(self):
        ctx = mock.Mock()
        ctx.root = ROOT
        info = _probe.info(ctx)
        self.assertTrue(info["ok"])
        self.assertIn("total_mb", info)
        with mock.patch.dict(os.environ, {"HIVE_X": "1"}):
            self.assertEqual(_probe.env("HIVE_X")["value"], "1")
        self.assertTrue(_probe.which(ctx, {"name": sys.executable})["found"])
        self.assertFalse(_probe.which(ctx, {"name": "definitely-not-a-cmd"})["found"])
        self.assertFalse(_probe.which(ctx, {})["found"])
        self.assertEqual(_probe.executable(ctx), {"ok": True, "path": sys.executable})

    def test_importable_paths(self):
        ctx = mock.Mock()
        self.assertTrue(_probe.importable(ctx, {"name": "pyyaml"})["importable"])
        self.assertFalse(_probe.importable(ctx, {"name": "./"})["importable"])
        self.assertFalse(_probe.importable(ctx, {})["importable"])
        with mock.patch.object(_probe.importlib.util, "find_spec", side_effect=ImportError):
            self.assertFalse(_probe.importable(ctx, {"name": "yaml"})["importable"])


if __name__ == "__main__":
    unittest.main()
