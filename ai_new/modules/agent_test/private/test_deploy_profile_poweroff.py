"""部署侧的就绪判定：机器下电、重启、依赖被卸掉时的口径。

部署是"这台机器现在能不能干活"的判定，所以它对下电最敏感：
- 探针取不到事实时，必须判不可用并列出缺什么，不许默认放行；
- 重启后探针回来了，就绪度要跟着翻绿，不留旧结论；
- 分层配置在重启后仍按 public→node→project→ticket 覆盖，最具体的赢。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.host.private import _profile  # noqa: E402

TOOL = {"deps": {"cli": ["git", "ssh"], "pip": ["yaml"], "env": ["HIVE_TOKEN"]}}


def _profile_of(**kw):
    base = {"os": "linux", "shell": "bash", "executable": "/usr/bin/python3",
            "cli": {"git": True, "ssh": True}, "pkgs": {"yaml": True},
            "env": {"HIVE_TOKEN": "t"}}
    base.update(kw)
    return _profile.build_profile(base, node="n1")


class NormalTest(unittest.TestCase):
    def test_ready_when_all_deps_present(self):
        got = _profile.readiness(TOOL, _profile_of())
        self.assertTrue(got["ready"])
        self.assertEqual(got["status"], "ready")
        self.assertEqual(got["missing"], {"cli": [], "pip": [], "env": []})


class FaultTest(unittest.TestCase):
    def test_one_missing_cli_is_enough_to_block(self):
        got = _profile.readiness(TOOL, _profile_of(cli={"git": True}))
        self.assertFalse(got["ready"])
        self.assertEqual(got["status"], "missing_deps")
        self.assertEqual(got["missing"]["cli"], ["ssh"])

    def test_empty_env_value_counts_as_missing(self):
        """空串不是"配了"，否则缺 token 的机器会被判成可跑。"""
        got = _profile.readiness(TOOL, _profile_of(env={"HIVE_TOKEN": ""}))
        self.assertFalse(got["ready"])
        self.assertEqual(got["missing"]["env"], ["HIVE_TOKEN"])


class PoweroffTest(unittest.TestCase):
    def test_poweroff_blank_probes_never_mean_ready(self):
        """机器刚上电、探针一个都没回来：不许把空事实当成"什么都不缺"。"""
        got = _profile.readiness(TOOL, _profile.build_profile({}, node="n1"))
        self.assertFalse(got["ready"], "探针全空被判成就绪，部署会往空机器上跑")
        self.assertEqual(got["missing"]["cli"], ["git", "ssh"])
        self.assertEqual(got["missing"]["pip"], ["yaml"])
        self.assertEqual(got["missing"]["env"], ["HIVE_TOKEN"])

    def test_missing_profile_object_is_not_ready(self):
        self.assertFalse(_profile.readiness(TOOL, None)["ready"])


class RecoverTest(unittest.TestCase):
    def test_deps_restored_flips_back_to_ready(self):
        """依赖装回来后，就绪度必须翻绿——不能因为缓存一直判不可用。"""
        broken = _profile.readiness(TOOL, _profile_of(cli={"git": False}))
        self.assertFalse(broken["ready"])
        healed = _profile.readiness(TOOL, _profile_of())
        self.assertTrue(healed["ready"])
        self.assertEqual(healed["missing"], {"cli": [], "pip": [], "env": []})

    def test_layered_resolution_after_restart_keeps_precedence(self):
        """重启后重新解析：最具体的层仍然赢，不会退回公共层旧值。"""
        public = {"model": "base", "timeout": 30}
        node = {"model": "node-model"}
        project = {"timeout": 60}
        ticket = {"model": "ticket-model"}
        got = _profile.resolve_layered([public, node, project, ticket])
        self.assertEqual(got["model"], "ticket-model")
        self.assertEqual(got["timeout"], 60)
        self.assertEqual(_profile.resolve_layered([public])["model"], "base")


if __name__ == "__main__":
    unittest.main()
