"""从本地记录查找问题来历。传入标识，或用 - 从标准输入读取日志。"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def lookup(query):
    tokens = set(re.findall(r"[a-z0-9_]+(?:-[a-z0-9_]+)*", query.lower()))
    for value in re.findall(r'"gate"\s*:\s*"(\w+)"', query.lower()):
        tokens.add("gate_" + value)
    history = (HERE / "README.md").read_text(encoding="utf-8")
    for section in history.split("\n## ")[1:]:
        card = section.split("\n---\n", 1)[0].strip()
        aliases = re.findall(r"`([^`]+)`", card.splitlines()[1].lower())
        if tokens.intersection(aliases) or query.strip() == card[:2]:
            yield "## " + card
    index = (HERE / "registry.md").read_text(encoding="utf-8")
    for row in index.splitlines():
        if row.startswith("|["):
            name, kind, commit, question, related = row.split("|")[1:6]
            if name[1:].split("]")[0] in tokens and related == "待查":
                yield f"{name} ({kind}) 现场待查。路径添加提交 {commit}。\n{question}"


def main():
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    query = sys.stdin.read() if sys.argv[1] == "-" else " ".join(sys.argv[1:])
    found = list(lookup(query))
    if not found:
        print("未匹配已收录标识。请查原始提交或工单，勿据此推断原因。")
        return 1
    print("以下为历史线索，本次根因待核对。相对链接从 docs/gate-history/ 解析。")
    print("\n\n".join(found))
    return 0


if __name__ == "__main__":
    sys.exit(main())
