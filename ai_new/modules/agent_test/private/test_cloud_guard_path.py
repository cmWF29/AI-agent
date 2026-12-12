# -*- coding: utf-8 -*-
"""cloud-profile-save 端点 path 段穿越校验：正常 / 异常 / 高并发 / 服务中断与重入。

需求原句（cloud-profile-save.yaml what.claim / observable）：「端点做协议/白名单/穿越校验」。
实现曾经只校验 scheme/host/allowed_hosts，path 段整段丢弃（`_guard.validate_endpoint` 的
`scheme, host, _ = _parse_url(endpoint)`），因此这里把 path 的每种穿越形态各钉一条。

判定全部走 `_guard.path_problems` 纯函数：无 IO、无共享可变状态，可被多线程同时调用。
"""
import base64
import os
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

from ai_new.modules.agent_common.boot.private._boot import _build as build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from ai_new.modules.agent.cloud.private import _guard, _pure, _seal  # noqa: E402
from _fixtures import stage, write_config  # noqa: E402


def _global_caller():
    return {"scope": "global", "project": "", "ticket": "",
            "session": "admin-s1", "role": "admin"}


class PathGuardUnitTest(unittest.TestCase):
    """纯函数层：合法 path 原样通过，越界形态逐个拒绝。"""

    # ---- 正常 ----

    def test_accepts_normal_path_and_keeps_it_verbatim(self):
        url = "https://oss.example.com/team-a/2026-12/backup"
        res = _guard.validate_endpoint(url)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["path"], "/team-a/2026-12/backup")
        self.assertEqual(_guard.path_problems("/team-a/2026-12/backup"), [])

    def test_accepts_root_and_trailing_slash(self):
        for url in ("https://oss.example.com", "https://oss.example.com/",
                    "https://oss.example.com/bucket/"):
            res = _guard.validate_endpoint(url)
            self.assertTrue(res["ok"], (url, res))

    def test_accepts_reserved_lookalikes(self):
        # 与保留名"看起来像"但并非保留名（COM10 / LPT0 / console / nullify）必须放行。
        for path in ("/console", "/com10", "/lpt0", "/nullify/x"):
            self.assertEqual(_guard.path_problems(path), [], path)

    # ---- 异常（每种形态一条）----

    def test_rejects_dotdot_segments(self):
        for path in ("/../secret", "/team-a/../secret", "/a/b/..",
                     "/..", "https://oss.example.com/../../etc/passwd"):
            if path.startswith("https://"):
                res = _guard.validate_endpoint(path)
                self.assertFalse(res["ok"], path)
                self.assertIn("path_traversal", res["errors"], path)
            else:
                self.assertIn("path_traversal", _guard.path_problems(path), path)

    def test_rejects_url_encoded_traversal(self):
        # %2e%2e / %2f / %5c 及其大小写混合；编码穿越一律拒，不做解码后放行。
        for path in ("/a/%2e%2e/b", "/a/%2E%2E/b", "/a/%2e%2E/b",
                     "/a%2fb", "/a%2Fb", "/a%2F%2Fb", "/a%5cb", "/a%5Cb",
                     "/a/%5c..%5cwindows"):
            codes = _guard.path_problems(path)
            self.assertIn("path_encoded_traversal", codes, path)

    def test_rejects_absolute_and_leading_separator(self):
        for path in ("//server/share", "\\\\server\\share", "/a\\b"):
            self.assertIn("path_absolute", _guard.path_problems(path), path)

    def test_rejects_empty_and_dot_segments(self):
        for path in ("/a//b", "/a/./b", "/./a", "/a//"):
            self.assertIn("path_bad_segment", _guard.path_problems(path), path)

    def test_rejects_windows_reserved_names(self):
        for seg in ("CON", "con", "PRN", "AUX", "NUL", "COM1", "com9", "LPT1", "lpt9"):
            self.assertIn("path_reserved_name", _guard.path_problems("/%s" % seg), seg)
            self.assertIn("path_reserved_name",
                          _guard.path_problems("/%s.json" % seg), seg + ".json")
        self.assertIn("path_reserved_name", _guard.path_problems("/a/CON.tar.gz"))

    def test_rejects_too_many_segments(self):
        deep = "/" + "/".join("s%d" % i for i in range(_guard.MAX_PATH_SEGMENTS + 1))
        self.assertIn("path_too_deep", _guard.path_problems(deep))
        ok = "/" + "/".join("s%d" % i for i in range(_guard.MAX_PATH_SEGMENTS))
        self.assertEqual(_guard.path_problems(ok), [])

    def test_rejects_overlong_segment(self):
        long_seg = "a" * (_guard.MAX_PATH_SEGMENT_LEN + 1)
        self.assertIn("path_segment_too_long", _guard.path_problems("/" + long_seg))
        edge = "a" * _guard.MAX_PATH_SEGMENT_LEN
        self.assertEqual(_guard.path_problems("/" + edge), [])

    def test_redirect_target_path_is_checked(self):
        bad = _guard.validate_redirect("https://oss.example.com/team-a",
                                       "https://oss.example.com/a/../../etc")
        self.assertFalse(bad["ok"], bad)
        self.assertIn("path_traversal", bad["errors"])
        rel = _guard.validate_redirect("https://oss.example.com/team-a", "/a/../b")
        self.assertFalse(rel["ok"], rel)
        good = _guard.validate_redirect("https://oss.example.com/team-a",
                                        "https://oss.example.com/team-b/next")
        self.assertTrue(good["ok"], good)

    def test_pure_delegate_matches_guard(self):
        self.assertEqual(_pure.validate_endpoint_path("/a/../b"), ["path_traversal"])
        self.assertEqual(_pure.validate_endpoint_path("/a/b"), [])

    # ---- 高并发 ----

    def test_concurrent_validation_has_no_cross_talk(self):
        cases = [("https://oss.example.com/a/b", True),
                 ("https://oss.example.com/a/../b", False),
                 ("https://oss.example.com/%2e%2e/x", False),
                 ("https://oss.example.com/con", False),
                 ("https://oss.example.com/deep/ok", True)]
        errors = []

        def worker(n):
            try:
                for _ in range(50):
                    for url, want in cases:
                        got = _guard.validate_endpoint(url)["ok"]
                        if got is not want:
                            errors.append((n, url, got, want))
                        codes = _guard.path_problems(_guard._parse_url(url)[2])
                        if bool(codes) is want:
                            errors.append((n, url, "path", codes))
            except Exception as exc:  # 线程内异常也要回传，不能吞
                errors.append((n, "exc", repr(exc)))

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [], "并发校验串了状态: %s" % errors[:5])


class EndpointPathRouteTest(unittest.TestCase):
    """路由层：路径非法 → 统一错误码（ApiError 形态的 ok/code/error），不静默降级、不留半成品。"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        stage(root)
        write_config(root, {
            "server": {"host": "127.0.0.1", "port": 0, "token": "t"},
            "llm": {"base_url": "http://stub.local/v1", "api_key": "k", "model": "stub"},
            "tickets": {"stall_check": {"enabled": False}},
            "cloud": {"allowed_hosts": []},
        })
        os.environ["AI_NEW_DATA"] = str(root)
        os.environ["AI_NEW_SECRET_KEY"] = base64.b64encode(b"0" * 32).decode()
        os.environ["AI_NEW_SECRET_KEY_FILE"] = str(root / "secrets.key")
        cls.ctx = Context(root)
        build(cls.ctx)

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("AI_NEW_DATA", None)
        os.environ.pop("AI_NEW_SECRET_KEY", None)
        os.environ.pop("AI_NEW_SECRET_KEY_FILE", None)
        shutil.rmtree(cls.tmp.name, ignore_errors=True)

    def _payload(self, pid, endpoint):
        return {"id": pid, "company": "co-a", "provider": "stub", "endpoint": endpoint,
                "root_dir": "team-a", "credentials": {"access_key": "tok-1"},
                "categories": ["knowledge"], "policy": {"interval_s": 3600, "max_attempts": 3, "backoff_base_s": 0, "backoff_cap_s": 0, "conflict_policy": "record", "max_body_bytes": 0}, "caller": _global_caller()}

    def _apply(self, res):
        effects = (res or {}).get("effects") or []
        if effects:
            self.ctx.runtime.apply({"effect": effects})

    def _profiles(self):
        return self.ctx.api.call("cloud.profile_list", {"caller": _global_caller()})["items"]

    def test_traversal_endpoint_rejected_with_code_and_no_state(self):
        pid = "p-trav-%d" % id(self)
        res = self.ctx.api.call("cloud.profile_save",
                                self._payload(pid, "https://oss.example.com/../etc/passwd"))
        self.assertFalse(res["ok"], res)
        self.assertEqual(res["code"], "path_traversal")
        self.assertTrue(res["error"], "错误码必须带面向用户的文案")
        self.assertEqual(res["status"], 400)
        writes = [e for e in res.get("effects") or [] if e.get("kind") == "write"]
        self.assertEqual(writes, [], "校验失败不许产生写盘 effect")
        self._apply(res)
        self.assertNotIn(pid, [p["id"] for p in self._profiles()])

    def test_encoded_traversal_endpoint_rejected(self):
        res = self.ctx.api.call("cloud.profile_save",
                                self._payload("p-enc-%d" % id(self),
                                              "https://oss.example.com/a/%2E%2e/secret"))
        self.assertFalse(res["ok"], res)
        self.assertEqual(res["code"], "path_encoded_traversal")
        self._apply(res)

    def test_valid_path_endpoint_saved_with_path_preserved(self):
        pid = "p-ok-%d" % id(self)
        res = self.ctx.api.call("cloud.profile_save",
                                self._payload(pid, "https://oss.example.com/team-a/backup"))
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["view"]["endpoint"], "https://oss.example.com/team-a/backup")
        self._apply(res)

    def test_reentry_after_rejection_still_rejects_then_succeeds(self):
        pid = "p-re-%d" % id(self)
        bad = self._payload(pid, "https://oss.example.com/%5c..%5cwindows")
        first = self.ctx.api.call("cloud.profile_save", bad)
        self.assertFalse(first["ok"])
        self._apply(first)
        # 重入同样的非法入参：仍拒，且码不变（没有"第一次拒、第二次放"的降级）
        second = self.ctx.api.call("cloud.profile_save", dict(bad))
        self.assertFalse(second["ok"])
        self.assertEqual(second["code"], first["code"])
        self._apply(second)
        self.assertNotIn(pid, [p["id"] for p in self._profiles()])
        # 改成合法 path 后同 id 可保存，说明失败没留下半成品挡住后续
        good = self.ctx.api.call("cloud.profile_save",
                                 self._payload(pid, "https://oss.example.com/team-a"))
        self.assertTrue(good["ok"], good)
        self._apply(good)
        self.assertIn(pid, [p["id"] for p in self._profiles()])

    def test_failure_midway_leaves_no_half_written_profile(self):
        pid = "p-half-%d" % id(self)
        original = _seal.seal_map
        _seal.seal_map = lambda *a, **k: (_ for _ in ()).throw(
            _seal.SealError("master_key_missing", "boom"))
        try:
            # 新契约（cloud-configure / cloud-profile-save how.errors）：密封失败在路由内
            # 归一为 4xx 业务响应，不异常上抛；未密封数据不写 state，仅留 deny 审计 effect。
            failed = self.ctx.api.call("cloud.profile_save",
                                       self._payload(pid, "https://oss.example.com/team-a"))
            self.assertFalse(failed["ok"], failed)
            self.assertEqual(failed["code"], "master_key_missing")
            self.assertEqual(failed["status"], 400)
            self.assertTrue(failed.get("effects"))
        finally:
            _seal.seal_map = original
        # 中断点在校验之后、写盘之前：状态里不应出现这个 profile
        self.assertNotIn(pid, [p["id"] for p in self._profiles()])
        # 恢复后重入同一 id 能正常保存，且只有一条
        res = self.ctx.api.call("cloud.profile_save",
                                self._payload(pid, "https://oss.example.com/team-a"))
        self.assertTrue(res["ok"], res)
        self._apply(res)
        ids = [p["id"] for p in self._profiles()]
        self.assertEqual(ids.count(pid), 1)


if __name__ == "__main__":
    unittest.main()
