"""只读检索白名单：形状表的每条分支都有用例，防止“漏一个旗标就是可写可执行”。

被测对象是纯函数，不启进程、不碰文件系统：``_repo_read_argv`` 做 rg→grep 的
参数映射，``_repo_read_denied`` 做参数级门禁，``_flag_shape_ok`` 是共用的形状
校验，``_argv_list`` 是入参收口。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.tools import (_argv_list, _flag_shape_ok,
                                               _repo_read_argv, _repo_read_denied)


class RepoReadDenyTest(unittest.TestCase):
    """拒绝面：旧黑名单放行过、但会写盘或起外部程序的写法。"""

    def test_unknown_command_is_rejected(self):
        for argv in ([], ["nano", "x"], ["bash", "-c", "id"], ["python3", "-c", "1"]):
            self.assertIn("只读检索只允许", _repo_read_denied(argv), argv)

    def test_sed_only_allows_quiet_print(self):
        # 没有 -n：原地修改/执行都从这里挡住
        for argv in (["sed"], ["sed", "1p"], ["sed", "-i", "s/a/b/", "f"]):
            self.assertIn("只允许 -n", _repo_read_denied(argv), argv)
        # -n 但没脚本
        self.assertIn("必须给打印脚本", _repo_read_denied(["sed", "-n"]))
        # 脚本里带 e（执行）、w（写文件）、r（读文件）或控制字符
        for script in ("1e echo X", "1w /tmp/x", "1p;e id", "1p\x01", "1r /etc/passwd"):
            self.assertIn("只允许纯打印", _repo_read_denied(["sed", "-n", script, "f"]),
                          script)
        # -n + 纯打印之后的额外旗标（例如补一个 -i）仍不接受
        self.assertIn("不接受参数 '-i'",
                      _repo_read_denied(["sed", "-n", "1,20p", "-i"]))

    def test_sed_print_forms_are_allowed(self):
        for argv in (["sed", "-n", "1,20p", "f"], ["sed", "-n", "$p", "f"],
                     ["sed", "-n", "/pat/p", "f"], ["sed", "-n", "/a\\/b/p", "f"],
                     ["sed", "--quiet", "5p", "f"], ["sed", "-n", "1p"]):
            self.assertEqual(_repo_read_denied(argv), "", argv)

    def test_find_query_predicates_pass_and_actions_do_not(self):
        for argv in (["find", ".", "-name", "*.py", "-type", "f"],
                     ["find", ".", "-maxdepth", "2", "-print"],
                     ["find", ".", "-newer", "x", "-quit"]):
            self.assertEqual(_repo_read_denied(argv), "", argv)
        for argv in (["find", ".", "-fprintf", "/tmp/x", "%p"],
                     ["find", ".", "-exec", "id", ";"],
                     ["find", ".", "-okdir", "sh", "-c", "id", ";"],
                     ["find", ".", "-fls", "/tmp/x"]):
            self.assertIn("find", _repo_read_denied(argv), argv)

    def test_git_only_read_subcommands(self):
        self.assertIn("必须直接给子命令", _repo_read_denied(["git"]))
        self.assertIn("必须直接给子命令",
                      _repo_read_denied(["git", "-c", "core.pager=id", "log"]))
        self.assertIn("只允许查询子命令", _repo_read_denied(["git", "rebase"]))
        # 全局选项放前面等于换了子命令解析入口，一律不接受
        self.assertIn("必须直接给子命令", _repo_read_denied(["git", "--version"]))

    def test_git_write_or_exec_switches_are_denied(self):
        for argv in (["git", "log", "--output=/tmp/x"],
                     ["git", "grep", "--open-files-in-pager=id", "pat"],
                     ["git", "log", "--ext-diff"], ["git", "diff", "--textconv"],
                     ["git", "log", "--upload-pack=id"],
                     ["git", "log", "--receive-pack=id"],
                     ["git", "log", "--exec=id"], ["git", "log", "-O", "x"]):
            self.assertIn("不允许", _repo_read_denied(argv), argv)

    def test_git_branch_is_readonly_and_takes_no_positional(self):
        self.assertIn("不接受位置参数", _repo_read_denied(["git", "branch", "new"]))
        # 删分支的 -D 不在只读旗标里，先被形状校验挡住（同样是拒绝）
        self.assertIn("不接受", _repo_read_denied(["git", "branch", "-D", "main"]))
        # 非 branch 的读子命令走“参数逐个比对拒绝表”后放行
        for argv in (["git", "log", "-5", "--oneline"], ["git", "diff", "--stat"],
                     ["git", "status", "--short"], ["git", "rev-parse", "HEAD"],
                     ["git", "ls-files"], ["git", "grep", "-n", "pat"],
                     ["git", "show", "HEAD", "--stat"]):
            self.assertEqual(_repo_read_denied(argv), "", argv)
        for argv in (["git", "branch"], ["git", "branch", "-a"],
                     ["git", "branch", "-vv", "--no-color"],
                     ["git", "branch", "--contains", "main"],
                     ["git", "branch", "--sort=-committerdate"]):
            self.assertEqual(_repo_read_denied(argv), "", argv)

    def test_grep_needs_pattern_and_scope(self):
        self.assertIn("限定目录", _repo_read_denied(["grep", "pat"]))
        self.assertIn("限定目录", _repo_read_denied(["grep", "-rn", "pat"]))

    def test_grep_shape_variants(self):
        for argv in (["grep", "-rn", "pat", "."],
                     ["grep", "-A3", "pat", "f"],
                     ["grep", "-A", "3", "pat", "f"],
                     ["grep", "--include=*.py", "-rn", "pat", "."],
                     ["grep", "-n", "--", "-pat", "."],
                     ["head", "-5", "f"], ["head", "-n", "5", "f"],
                     ["ls", "-la"], ["wc", "-l", "f"]):
            self.assertEqual(_repo_read_denied(argv), "", argv)
        self.assertEqual(_repo_read_denied(["grep", "-Z", "pat", "f"]),
                         "grep 不接受参数 '-Z'")
        self.assertEqual(_repo_read_denied(["ls", "--time-style=+%s"]),
                         "ls 不接受参数 '--time-style=+%s'")


class FlagShapeTest(unittest.TestCase):
    """形状校验本身的边界：-- 终止符、贴写取值、无位置参数模式。"""

    def test_double_dash_ends_flags(self):
        err, pos = _flag_shape_ok("grep", ["-n", "--", "-pat", "."], {"-n"}, set())
        self.assertEqual((err, pos), ("", ["-pat", "."]))

    def test_value_switch_forms(self):
        err, pos = _flag_shape_ok("x", ["--opt=v", "-A3", "-A", "3", "p"], set(),
                                  {"--opt", "-A"})
        self.assertEqual((err, pos), ("", ["p"]))
        # 值开关缺值：交给命令自己报错（形状上不拦）
        self.assertEqual(_flag_shape_ok("x", ["-A"], set(), {"-A"}), ("", []))

    def test_positional_switch(self):
        self.assertIn("x 不接受参数 '-k'", _flag_shape_ok("x", ["-k"], set(), set())[0])

    def test_no_positional_mode(self):
        err, _ = _flag_shape_ok("git branch", ["new"], {"-a"}, set(),
                                allow_positional=False)
        self.assertIn("不接受位置参数", err)


class RepoReadArgvTest(unittest.TestCase):
    """rg→grep 映射：剥掉 grep 不认识的 rg 专属选项，其余原样保留。"""

    def test_rg_options_are_stripped(self):
        got = _repo_read_argv(["rg", "-n", "--hidden", "--no-ignore", "--glob", "*.py",
                               "pat", "."])
        self.assertEqual(got, ["grep", "-rn", "pat", "."])
        got = _repo_read_argv(["rg", "--type=py", "-t", "js", "--color=always",
                               "--glob=*.py", "pat", "."])
        self.assertEqual(got, ["grep", "-rn", "pat", "."])
        self.assertEqual(_repo_read_argv(["rg", "pat", "."]), ["grep", "-rn", "pat", "."])
        self.assertEqual(_repo_read_argv(["grep", "pat", "."]), ["grep", "pat", "."])


class ArgvShapeTest(unittest.TestCase):
    """入参收口：字符串 argv 不能按字符拆开去执行。"""

    def test_only_string_lists_are_accepted(self):
        self.assertIsNone(_argv_list({"argv": "git status"}))
        self.assertIsNone(_argv_list({"argv": 1}))
        self.assertEqual(_argv_list({}), [])
        self.assertEqual(_argv_list({"argv": None}), [])
        self.assertEqual(_argv_list({"argv": ["git", 1]}), ["git", "1"])
        self.assertEqual(_argv_list({"argv": ("a", "b")}), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
