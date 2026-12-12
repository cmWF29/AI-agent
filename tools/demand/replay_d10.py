# -*- coding: utf-8 -*-
"""D10 收编重放器：对 B01-B03 的 18 条需求，逐命令比较 E:\\AI 原版与 tools/demand 收编版。

默认对真实工作区跑只读流程（demand_questions / code_scope 经 --code /
clarify_counts / split_demand_yaml --dry / verify_spec_out），不写需求 yaml、
spec-out 或台账；merge_spec 在系统临时目录的隔离沙箱中重放，原版路径常量
被重定向到同一沙箱，不触碰真实 ai_new/ 与 spec-out/。
原版脚本目录默认取 --ai-root（治理工作区），可用 --original-root 覆盖。
每条命令比较退出码、stdout 原始字节 SHA-256、stderr 原始字节 SHA-256；
18 条需求各自再生成一个 bundle SHA-256 作为流程级对照。

用法：
    python tools/demand/replay_d10.py --help
    python tools/demand/replay_d10.py --selftest
    python tools/demand/replay_d10.py --report <ai-root>/batches/d10-replay-report.md
"""
import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from _demand_common import prepare, selftest_ok  # noqa: E402

USAGE = """usage: replay_d10.py [--ids ID,ID] [--report PATH] [--original-root PATH]
                         [--root PATH] [--ai-root PATH] [--selftest]"""

DEFAULT_IDS = [
    "click-machine", "code-docs-group", "code-docs-read", "code-docs",
    "console-chrome", "console-shell",
    "cloud-audit-list", "cloud-configure", "cloud-connection-test",
    "cloud-probe-roundtrip", "cloud-profile-delete", "cloud-profile-get",
    "cloud-profile-list", "cloud-profile-save", "cloud-profile-switch",
    "cloud-project-status", "cloud-provider-list", "cloud-status",
]

FLOWS = [
    ("questions-json", "demand_questions.py", ["--json"]),
    ("questions-code-json", "demand_questions.py", ["--code", "--json"]),
    ("questions-text", "demand_questions.py", []),
    ("clarify-counts", "clarify_counts.py", []),
    ("split-dry", "split_demand_yaml.py", ["--dry"]),
    ("verify-spec", "verify_spec_out.py", []),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data or b"").hexdigest()


def run_command(cmd, cwd):
    # 原版历史脚本的 docstring 含非法转义，Python 3.12+ 会在 stderr 打 SyntaxWarning；
    # 重放只比较业务输出，统一在同一环境关闭解释器警告，避免把解释器版本噪声算成行为差异。
    env = os.environ.copy()
    env["PYTHONWARNINGS"] = "ignore"
    proc = subprocess.run(cmd, cwd=str(cwd), stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, env=env)
    return {
        "exit": proc.returncode,
        "stdout_sha256": sha256_bytes(proc.stdout),
        "stderr_sha256": sha256_bytes(proc.stderr),
        "stdout_len": len(proc.stdout),
        "stderr_len": len(proc.stderr),
        "stdout_preview": proc.stdout[:240].decode("utf-8", "replace"),
        "stderr_preview": proc.stderr[:240].decode("utf-8", "replace"),
    }


def command_pair(flow, script, extra_args, did, root, ai_root, original_root, tool_dir):
    original = [sys.executable, str(original_root / script), did] + extra_args
    collected = [sys.executable, str(tool_dir / script),
                  "--root", str(root), "--ai-root", str(ai_root), did] + extra_args
    return original, collected


def bundle_hash(results):
    payload = json.dumps(results, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256_bytes(payload.encode("utf-8"))


def replay(ids, root, ai_root, original_root):
    tool_dir = Path(__file__).resolve().parent
    rows = []
    bundles = []
    for did in ids:
        flow_results = []
        for flow, script, extra in FLOWS:
            orig_cmd, new_cmd = command_pair(
                flow, script, extra, did, root, ai_root, original_root, tool_dir)
            orig = run_command(orig_cmd, ai_root)
            new = run_command(new_cmd, ai_root)
            same = (orig["exit"] == new["exit"]
                    and orig["stdout_sha256"] == new["stdout_sha256"]
                    and orig["stderr_sha256"] == new["stderr_sha256"])
            row = {
                "demand": did, "flow": flow, "same": same,
                "original": orig, "collected": new,
                "original_cmd": orig_cmd, "collected_cmd": new_cmd,
            }
            rows.append(row)
            flow_results.append({
                "flow": flow, "same": same,
                "exit": [orig["exit"], new["exit"]],
                "stdout_sha256": [orig["stdout_sha256"], new["stdout_sha256"]],
                "stderr_sha256": [orig["stderr_sha256"], new["stderr_sha256"]],
            })
        own = [r for r in rows if r["demand"] == did]
        orig_bundle = bundle_hash([r["original"] for r in own])
        new_bundle = bundle_hash([r["collected"] for r in own])
        bundles.append({
            "demand": did, "same": orig_bundle == new_bundle,
            "original_bundle_sha256": orig_bundle,
            "collected_bundle_sha256": new_bundle,
            "flows": flow_results,
        })
    return rows, bundles


def _copy_fixture(src: Path, dst: Path) -> None:
    if not src.is_file():
        raise FileNotFoundError(str(src))
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def sandbox_merge_one(did, root, ai_root, original_root, tool_dir, sandbox_root):
    """在同一临时沙箱内先后运行原版/收编版 merge_spec，比较进程输出与产物字节。"""
    sb = sandbox_root / did
    repo = sb / "repo"
    work = sb / "ai"
    spec = work / "spec-out"
    demands = repo / "ai_new/modules/agent_common/demand_engine/data/demands"
    private = repo / "ai_new/modules/agent_common/demand_engine/private"
    scripts = repo / "scripts"
    docs = repo / "docs"
    spec.mkdir(parents=True, exist_ok=True)

    _copy_fixture(root / "ai_new/modules/agent_common/demand_engine/data/demands" / f"{did}.yaml",
                  demands / f"{did}.yaml")
    _copy_fixture(root / "scripts/gate_demand_qa.py", scripts / "gate_demand_qa.py")
    _copy_fixture(root / "scripts/gate_semantics.py", scripts / "gate_semantics.py")
    _copy_fixture(root / "docs/demand-question-bank.yaml", docs / "demand-question-bank.yaml")
    _copy_fixture(root / "ai_new/modules/agent_common/demand_engine/private/_schema.py",
                  private / "_schema.py")
    for suffix in ("clarify.json", "verify.json"):
        src = ai_root / "spec-out" / f"{did}.{suffix}"
        if src.is_file():
            _copy_fixture(src, spec / f"{did}.{suffix}")

    original_text = (original_root / "merge_spec.py").read_text(encoding="utf-8")
    legacy_repo = (original_root / "hive-ai").as_posix()
    legacy_spec_out = (original_root / "spec-out").as_posix()
    redirected = (original_text
                   .replace(legacy_repo, repo.as_posix())
                   .replace(legacy_spec_out, spec.as_posix()))
    original_script = sb / "merge_spec_original.py"
    original_script.write_text(redirected, encoding="utf-8", newline="\n")

    original = run_command([sys.executable, str(original_script), did], work)
    output_path = spec / f"{did}.json"
    original_output = output_path.read_bytes() if output_path.exists() else b""
    if output_path.exists():
        output_path.unlink()

    collected = run_command([
        sys.executable, str(tool_dir / "merge_spec.py"),
        "--root", str(repo), "--ai-root", str(work), did,
    ], work)
    collected_output = output_path.read_bytes() if output_path.exists() else b""

    same = (original["exit"] == collected["exit"]
            and original["stdout_sha256"] == collected["stdout_sha256"]
            and original["stderr_sha256"] == collected["stderr_sha256"]
            and sha256_bytes(original_output) == sha256_bytes(collected_output))
    return {
        "demand": did,
        "same": same,
        "original": original,
        "collected": collected,
        "original_output_sha256": sha256_bytes(original_output),
        "collected_output_sha256": sha256_bytes(collected_output),
        "original_output_len": len(original_output),
        "collected_output_len": len(collected_output),
    }


def sandbox_merge_replay(ids, root, ai_root, original_root, tool_dir):
    rows = []
    with tempfile.TemporaryDirectory(prefix="d10-merge-sandbox-") as tmp:
        sandbox_root = Path(tmp)
        for did in ids:
            rows.append(sandbox_merge_one(
                did, root, ai_root, original_root, tool_dir, sandbox_root))
    return rows


def render_report(ids, root, ai_root, original_root, rows, bundles, merge_rows):
    total = len(rows)
    same = sum(1 for r in rows if r["same"])
    bundle_same = sum(1 for b in bundles if b["same"])
    merge_same = sum(1 for r in merge_rows if r["same"])
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    lines = [
        "# D10 收编重放 Hash 对照表", "",
        f"- 生成时间：{now}",
        f"- Python：{sys.version.split()[0]}（{platform.platform()}）",
        f"- 仓库 root：`{root}`",
        f"- 治理工作区 ai-root：`{ai_root}`",
        f"- 原版脚本目录：`{original_root}`",
        f"- 收编工具目录：`{Path(__file__).resolve().parent}`",
        "- 比对口径：每条命令分别比较退出码、stdout 原始字节 SHA-256、stderr 原始字节 SHA-256；"
        "bundle 对同一需求 6 条只读流程的结果做规范化 JSON 后再取 SHA-256。",
        "- 安全边界：真实工作区只执行只读命令；`split_demand_yaml.py` 显式带 `--dry`。"
        "`merge_spec.py` 在系统临时目录沙箱中运行，原版脚本中的仓库与 spec-out 绝对路径常量"
        "被重定向到同一沙箱，不修改真实 `ai_new/`、`scripts/`、`docs/` 或 `spec-out/`。", "",
        "## 汇总", "",
        f"- 需求流程：{len(ids)} 条（B01-B03 各 6 条）",
        f"- 每需求只读命令数：{len(FLOWS)}",
        f"- 只读命令对照总数：{total}",
        f"- 只读命令逐字节一致：{same}/{total}",
        f"- 需求 bundle 一致：{bundle_same}/{len(bundles)}",
        f"- 沙箱 merge_spec 产物一致：{merge_same}/{len(merge_rows)}",
        f"- 结论：{'全部一致' if same == total and bundle_same == len(bundles) and merge_same == len(merge_rows) else '存在差异，见下表'}", "",
        "## 18 条需求 Bundle 对照", "",
        "| 需求 | 流程数 | 原版 bundle SHA-256 | 收编版 bundle SHA-256 | 结果 |",
        "|---|---:|---|---|---|",
    ]
    for b in bundles:
        lines.append("| `%s` | %d | `%s` | `%s` | %s |" % (
            b["demand"], len(b["flows"]), b["original_bundle_sha256"],
            b["collected_bundle_sha256"], "✅一致" if b["same"] else "❌差异"))
    lines += ["", "## 逐条命令 Hash 对照", "",
              "| 需求 | 流程 | 退出码(原/新) | stdout SHA-256(原) | stdout SHA-256(新) | stderr SHA-256(原) | stderr SHA-256(新) | 结果 |",
              "|---|---|---:|---|---|---|---|---|"]
    for r in rows:
        o, n = r["original"], r["collected"]
        lines.append("| `%s` | `%s` | %d/%d | `%s` | `%s` | `%s` | `%s` | %s |" % (
            r["demand"], r["flow"], o["exit"], n["exit"],
            o["stdout_sha256"], n["stdout_sha256"],
            o["stderr_sha256"], n["stderr_sha256"],
            "✅" if r["same"] else "❌"))
    lines += ["", "## 沙箱 merge_spec 写流程 Hash 对照", "",
             "| 需求 | 退出码(原/新) | stdout SHA-256(原) | stdout SHA-256(新) | stderr SHA-256(原) | stderr SHA-256(新) | 产物 SHA-256(原) | 产物 SHA-256(新) | 结果 |",
             "|---|---:|---|---|---|---|---|---|---|"]
    for r in merge_rows:
        o, n = r["original"], r["collected"]
        lines.append("| `%s` | %d/%d | `%s` | `%s` | `%s` | `%s` | `%s` | `%s` | %s |" % (
            r["demand"], o["exit"], n["exit"],
            o["stdout_sha256"], n["stdout_sha256"],
            o["stderr_sha256"], n["stderr_sha256"],
            r["original_output_sha256"], r["collected_output_sha256"],
            "✅" if r["same"] else "❌"))
    mismatches = [r for r in rows if not r["same"]]
    merge_mismatches = [r for r in merge_rows if not r["same"]]
    lines += ["", "## 差异明细", ""]
    if not mismatches and not merge_mismatches:
        lines.append("无。所有只读流程及沙箱 merge_spec 的退出码、stdout、stderr、产物字节均一致。")
    else:
        for r in mismatches:
            lines += [
                "### %s / %s" % (r["demand"], r["flow"]),
                "- 原版命令：`%s`" % " ".join(r["original_cmd"]),
                "- 收编命令：`%s`" % " ".join(r["collected_cmd"]),
                "- 原版 stdout 预览：`%s`" % r["original"]["stdout_preview"].replace("`", "'"),
                "- 收编 stdout 预览：`%s`" % r["collected"]["stdout_preview"].replace("`", "'"),
                "- 原版 stderr 预览：`%s`" % r["original"]["stderr_preview"].replace("`", "'"),
                "- 收编 stderr 预览：`%s`" % r["collected"]["stderr_preview"].replace("`", "'"),
                "",
            ]
        for r in merge_mismatches:
            lines += [
                "### sandbox-merge / %s" % r["demand"],
                "- 原版 stdout 预览：`%s`" % r["original"]["stdout_preview"].replace("`", "'"),
                "- 收编 stdout 预览：`%s`" % r["collected"]["stdout_preview"].replace("`", "'"),
                "- 原版 stderr 预览：`%s`" % r["original"]["stderr_preview"].replace("`", "'"),
                "- 收编 stderr 预览：`%s`" % r["collected"]["stderr_preview"].replace("`", "'"),
                "- 原版产物 SHA-256：`%s`" % r["original_output_sha256"],
                "- 收编产物 SHA-256：`%s`" % r["collected_output_sha256"],
                "",
            ]
    lines += ["", "## 重放命令清单", ""]
    for flow, script, extra in FLOWS:
        lines.append("- `%s`: `%s` + 需求 ID + `%s`" % (flow, script, " ".join(extra) or "（无额外参数）"))
    lines.append("- `sandbox-merge-spec`: 临时沙箱内运行原版 `merge_spec.py <id>` 与收编版 `merge_spec.py --root <sandbox-repo> --ai-root <sandbox-ai> <id>`，比较 stdout/stderr/产物 JSON。")
    return "\n".join(lines) + "\n"


def selftest(root: Path, ai_root: Path) -> int:
    assert sha256_bytes(b"abc") == hashlib.sha256(b"abc").hexdigest()
    with tempfile.TemporaryDirectory(prefix="d10-replay-") as td:
        tmp = Path(td)
        orig = tmp / "orig"
        tool = tmp / "tool"
        orig.mkdir()
        tool.mkdir()
        (orig / "x.py").write_text("print('ok')\n", encoding="utf-8", newline="\n")
        (tool / "x.py").write_text("print('ok')\n", encoding="utf-8", newline="\n")
        a = run_command([sys.executable, str(orig / "x.py")], tmp)
        b = run_command([sys.executable, str(tool / "x.py")], tmp)
        assert a["stdout_sha256"] == b["stdout_sha256"]
        assert bundle_hash([a]) == bundle_hash([b])
    return selftest_ok("replay_d10", "hash/命令执行/bundle 规范化")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, ai_root = prepare(argv, USAGE, selftest)
    ap = argparse.ArgumentParser(description="D10 收编重放 hash 对照")
    ap.add_argument("--ids", default="", help="逗号分隔需求 ID；默认 B01-B03 共 18 条")
    ap.add_argument("--report", default="", help="Markdown 报告输出路径")
    ap.add_argument("--original-root", default="", help="原版脚本目录；默认 ai-root")
    args = ap.parse_args(argv)
    ids = [x.strip() for x in args.ids.split(",") if x.strip()] or DEFAULT_IDS
    original_root = Path(args.original_root or ai_root)
    required_originals = [s for _f, s, _e in FLOWS] + ["merge_spec.py"]
    missing = [str(original_root / s) for s in required_originals if not (original_root / s).is_file()]
    if missing:
        raise SystemExit("原版脚本缺失：%s" % ", ".join(missing))
    rows, bundles = replay(ids, root, ai_root, original_root)
    tool_dir = Path(__file__).resolve().parent
    merge_rows = sandbox_merge_replay(ids, root, ai_root, original_root, tool_dir)
    report = render_report(ids, root, ai_root, original_root, rows, bundles, merge_rows)
    if args.report:
        report_path = Path(args.report)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report, encoding="utf-8", newline="\n")
        print("report: %s" % report_path)
    same = sum(1 for r in rows if r["same"])
    merge_same = sum(1 for r in merge_rows if r["same"])
    print("commands=%d identical=%d bundles=%d/%d merge=%d/%d" % (
        len(rows), same, sum(b["same"] for b in bundles), len(bundles),
        merge_same, len(merge_rows)))
    ok = (same == len(rows) and all(b["same"] for b in bundles)
          and merge_same == len(merge_rows))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(cli())
