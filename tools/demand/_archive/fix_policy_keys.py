# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\fix_policy_keys.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性夹具修补，仅供追溯，不再维护

"""修复 patch_policy_fixtures.py 的产物：把未加引号的键名补回引号。

只动 5 个测试文件里的这 6 个键，且只动 `key:` 形态（后面紧跟空格），不碰字符串内容。
"""
import io
import re
import sys
from pathlib import Path

TESTS = Path(r"E:\AI\hive-ai\ai_new\modules\agent_test\private")
FILES = ["test_cloud_edges2.py", "test_cloud_s3.py", "test_cloud_guard_path.py",
         "test_cloud_sync.py", "test_cloud.py"]
KEYS = ["interval_s", "max_attempts", "backoff_base_s", "backoff_cap_s",
        "conflict_policy", "max_body_bytes"]


def main():
    total = 0
    for name in FILES:
        p = TESTS / name
        text = io.open(p, encoding="utf-8").read()
        new, n = text, 0
        for k in KEYS:
            pat = re.compile(r'(?<!["\w.])%s\s*:\s' % k)
            new, c = pat.subn('"%s": ' % k, new)
            n += c
        if n:
            io.open(p, "w", encoding="utf-8", newline="\n").write(new)
        print("%-28s %d 处" % (name, n))
        total += n
    print("total %d" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
