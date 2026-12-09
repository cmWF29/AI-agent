"""SSRF / 协议 / 路径穿越 / 体积上限负向用例：每条断言对应一类拒绝面。

纯函数校验，不联网、不碰盘（符号链接用例在临时目录内构造）。
"""
import os
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent.cloud.private import _guard, _pure  # noqa: E402


class SshArgsTest(unittest.TestCase):
    """rsync 的 -e 透传参数不得夹带 shell 元字符（R-09）。"""

    def test_plain_tokens_pass_through(self):
        from ai_new.modules.agent.cloud.private import _rsync
        self.assertEqual(_rsync._clean_ssh_args("-p 2222 -i /k"),
                         "-p 2222 -i /k")

    def test_metacharacters_are_rejected(self):
        from ai_new.modules.agent.cloud.private import _rsync
        for text in ("-p 22; rm -rf /", "x | y", "$(id)", "`id`", "a && b",
                     "f > g", "a\nb"):
            with self.assertRaises(ValueError):
                _rsync._clean_ssh_args(text)


class ProtocolTest(unittest.TestCase):
    def test_http_rejected_by_default(self):
        res = _guard.validate_endpoint("http://example.com/data")
        self.assertIn("bad_scheme", res["errors"])

    def test_userinfo_is_rejected(self):
        """守卫按整串判主机、客户端按 hostname 连：userinfo 会让两边分叉（R-02）。"""
        for url in ("https://ok@evil.example/x", "https://169.254.169.254@ok/x",
                    "https://ok@169.254.169.254/x", "https://ok:pw@127.0.0.1/x"):
            res = _guard.validate_endpoint(url)
            self.assertFalse(res["ok"], url)
            self.assertIn("bad_endpoint", res["errors"], url)
        self.assertFalse(_guard.validate_redirect("https://a.example/x", "https://ok@b.example/y")["ok"])

    def test_https_allowed(self):
        res = _guard.validate_endpoint("https://example.com/data")
        self.assertTrue(res["ok"], res["errors"])

    def test_file_scheme_rejected(self):
        res = _guard.validate_endpoint("file:///etc/passwd")
        self.assertIn("bad_scheme", res["errors"])

    def test_missing_scheme_rejected(self):
        res = _guard.validate_endpoint("example.com/data")
        self.assertIn("bad_endpoint", res["errors"])


class HostBlockTest(unittest.TestCase):
    def test_loopback_v4_blocked(self):
        self.assertTrue(_guard.host_is_blocked("127.0.0.1"))

    def test_loopback_v6_blocked(self):
        self.assertTrue(_guard.host_is_blocked("::1"))

    def test_localhost_blocked(self):
        self.assertTrue(_guard.host_is_blocked("localhost"))

    def test_zero_address_blocked(self):
        self.assertTrue(_guard.host_is_blocked("0.0.0.0"))

    def test_private_10_blocked(self):
        self.assertTrue(_guard.host_is_blocked("10.0.0.5"))

    def test_private_172_16_blocked(self):
        self.assertTrue(_guard.host_is_blocked("172.16.4.4"))

    def test_private_172_31_blocked(self):
        self.assertTrue(_guard.host_is_blocked("172.31.255.255"))

    def test_private_192_168_blocked(self):
        self.assertTrue(_guard.host_is_blocked("192.168.1.1"))

    def test_link_local_blocked(self):
        self.assertTrue(_guard.host_is_blocked("169.254.169.254"))

    def test_ipv6_ula_blocked(self):
        self.assertTrue(_guard.host_is_blocked("fc00::1"))
        self.assertTrue(_guard.host_is_blocked("fd00::1"))

    def test_ipv6_link_local_blocked(self):
        self.assertTrue(_guard.host_is_blocked("fe80::1"))

    def test_public_ip_not_blocked(self):
        self.assertFalse(_guard.host_is_blocked("8.8.8.8"))

    def test_domain_not_resolved_here(self):
        # 域名不在纯校验层做 DNS；解析私网由解析接缝回填后用 ip_is_private 判定。
        self.assertFalse(_guard.host_is_blocked("example.com"))


class DnsResultTest(unittest.TestCase):
    def test_resolved_private_ip_rejected(self):
        self.assertTrue(_guard.ip_is_private("10.2.3.4"))

    def test_resolved_public_ip_allowed(self):
        self.assertFalse(_guard.ip_is_private("8.8.8.8"))

    def test_unresolvable_text_unknown(self):
        self.assertIsNone(_guard.ip_is_private("example.com"))


class RedirectTest(unittest.TestCase):
    def test_redirect_to_metadata_ip_rejected(self):
        res = _guard.validate_redirect("https://example.com/",
                                       "http://169.254.169.254/latest/meta-data")
        self.assertFalse(res["ok"])
        self.assertEqual(res["errors"][0], "redirect_blocked_host")

    def test_redirect_to_http_rejected(self):
        res = _guard.validate_redirect("https://example.com/", "http://example.com/")
        self.assertIn("bad_scheme", res["errors"])

    def test_relative_redirect_allowed(self):
        res = _guard.validate_redirect("https://example.com/base", "/other")
        self.assertTrue(res["ok"], res["errors"])

    def test_redirect_to_private_v6_rejected(self):
        res = _guard.validate_redirect("https://example.com/", "https://fd00::1/")
        self.assertIn("redirect_blocked_host", res["errors"])


class PathTraversalTest(unittest.TestCase):
    def test_dotdot_traversal_rejected(self):
        self.assertIsNone(_guard.sanitize_key("a/../b"))

    def test_encoded_dotdot_rejected(self):
        self.assertIsNone(_guard.sanitize_key("..%2fetc/passwd"))

    def test_encoded_backslash_rejected(self):
        self.assertIsNone(_guard.sanitize_key("a%5c..%5cb"))

    def test_absolute_path_rejected(self):
        self.assertIsNone(_guard.sanitize_key("/etc/passwd"))

    def test_unc_path_rejected(self):
        self.assertIsNone(_guard.sanitize_key("\\\\server\\share\\file"))
        self.assertIsNone(_guard.sanitize_key("//server/share/file"))

    def test_windows_reserved_name_rejected(self):
        self.assertIsNone(_guard.sanitize_key("CON"))
        self.assertIsNone(_guard.sanitize_key("con.txt"))
        self.assertIsNone(_guard.sanitize_key("COM1/log"))
        self.assertIsNone(_guard.sanitize_key("lpt9/x"))

    def test_normal_key_kept(self):
        self.assertEqual(_guard.sanitize_key("docs/2026/a.md"), "docs/2026/a.md")


class SymlinkEscapeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "real").mkdir()
        (self.root / "real" / "note.md").write_text("ok", encoding="utf-8")
        self.outside = Path(tempfile.mkdtemp(prefix="outside-"))
        self.link = self.root / "link"
        if os.name == "nt":
            # Windows 普通用户建 symlink 需要特权；目录 junction 不需要。
            subprocess.run(["cmd", "/c", "mklink", "/J", str(self.link), str(self.outside)],
                           check=True, capture_output=True)
        else:
            os.symlink(str(self.outside), str(self.link))

    def tearDown(self):
        if os.name == "nt" and self.link.exists():
            os.rmdir(self.link)
        self.tmp.cleanup()

    def test_symlink_escape_rejected(self):
        with self.assertRaises(_guard.GuardError) as cm:
            _guard.resolve_within(self.root, "link/hosts")
        self.assertEqual(cm.exception.code, "path_escape")

    def test_inside_path_allowed(self):
        resolved = _guard.resolve_within(self.root, "real/note.md")
        # CI 的临时目录可能带 8.3 短名（RUNNER~1），两边都 realpath+normcase 再比。
        root = os.path.normcase(os.path.realpath(str(self.root)))
        got = os.path.normcase(os.path.realpath(str(resolved)))
        self.assertEqual(os.path.commonpath([root, got]), root)


class BodySizeTest(unittest.TestCase):
    def test_oversize_body_rejected(self):
        with self.assertRaises(_guard.GuardError) as cm:
            _guard.check_body_size(b"x" * 10, 5)
        self.assertEqual(cm.exception.code, "body_too_large")

    def test_body_within_limit_returns_size(self):
        size = _guard.check_body_size(b"hello", 10)
        self.assertEqual(size, 5)

    def test_zero_limit_means_unlimited(self):
        size = _guard.check_body_size(b"x" * 100, 0)
        self.assertEqual(size, 100)


class HiddenSyncPathTest(unittest.TestCase):
    """云端清单收集：内部锁文件与隐藏目录不能进入同步清单。"""

    def test_lock_file_is_hidden(self):
        self.assertTrue(_pure.is_hidden_rel(".locks/a.lock"))
        self.assertTrue(_pure.is_hidden_rel("artifact/.locks/a.lock"))

    def test_normal_doc_is_visible(self):
        self.assertFalse(_pure.is_hidden_rel("projects/demo/plan.md"))
        self.assertFalse(_pure.is_hidden_rel("notes.md"))

    def test_parent_segment_is_not_hidden(self):
        self.assertFalse(_pure.is_hidden_rel("../x.md"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
