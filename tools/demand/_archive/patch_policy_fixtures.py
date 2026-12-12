# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\patch_policy_fixtures.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试夹具修补，仅供追溯，不再维护

"""测试夹具批量补全：所有 `"policy": {...}` 字面量必须带齐 6 个必填键。

背景：validate_profile 不再给 policy 兜底默认（D9 默认值类回退），缺键即 bad_policy。
夹具是规则性改动，用脚本改，避免手改漏项。
"""
import io
import re
import sys
from pathlib import Path

TESTS = Path(r"E:\AI\hive-ai\ai_new\modules\agent_test\private")
FILES = ["test_cloud_edges2.py", "test_cloud_s3.py", "test_cloud_guard_path.py",
         "test_cloud_sync.py", "test_cloud.py"]
REQUIRED = {"interval_s": "3600", "max_attempts": "3", "backoff_base_s": "0",
            "backoff_cap_s": "0", "conflict_policy": '"record"', "max_body_bytes": "0"}
PAT = re.compile(r'"policy":\s*\{')


def _span(text, start):
    """从 `{` 起按花括号配平，返回闭合位置（含）。"""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    raise ValueError("花括号不配平")


def _patch_literal(inner):
    have = set(re.findall(r'"(\w+)":', inner))
    add = [k for k in REQUIRED if k not in have]
    if not add:
        return inner, 0
    body = inner.strip()
    assert body.startswith("{") and body.endswith("}")
    core = body[1:-1].strip()
    extra = ", ".join('%s: %s' % (k, REQUIRED[k]) for k in REQUIRED if k in add)
    if core:
        core = core.rstrip().rstrip(",") + ", " + extra
    else:
        core = extra
    return "{" + core + "}", len(add)


def main():
    changed = {}
    for name in FILES:
        path = TESTS / name
        text = io.open(path, encoding="utf-8").read()
        out, pos, hits = [], 0, 0
        for m in PAT.finditer(text):
            if m.start() < pos:
                continue
            brace = m.end() - 1
            end = _span(text, brace)
            lit = text[brace:end + 1]
            new_lit, n = _patch_literal(lit)
            if n:
                hits += 1
            out.append(text[pos:brace])
            out.append(new_lit)
            pos = end + 1
        out.append(text[pos:])
        if hits:
            io.open(path, "w", encoding="utf-8", newline="\n").write("".join(out))
        changed[name] = hits
    for k, v in changed.items():
        print("%-28s %d 处" % (k, v))
    print("total %d" % sum(changed.values()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
