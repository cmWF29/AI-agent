#!/usr/bin/env python3
"""统一审计入口。

用法：
    python3 scripts/audit.py <sub> [--json] [--root PATH]
    python3 scripts/audit.py --help

子命令：
    modules   模块清单、跨模块导入边、包规模
    calls     ctx.api.call 字面量调用边 + 跨模块直调台账核对（--check 未登记即退出 1）
    funcs     函数规模排行（行/分支/调用），按 scripts/audit-thresholds.json 判红
    demands   需求规模（步数分布、零步、控制流使用、对外直绑率）
    routes    注册路由统计（公开/内部/需求未直绑）
    gates     门禁清单一致性（ci.yml vs L0）与可选计时
    scenarios 需求 × N/C/F/R 场景矩阵与空白清单

约定：仓库内不留一次性统计脚本；报告与文档里的数字必须标注由哪条子命令生成。
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from lib import audit  # noqa: E402


def main(argv):
    ap = argparse.ArgumentParser(prog="audit.py", description="统一审计工具")
    ap.add_argument("sub", choices=sorted(audit.SUBS))
    ap.add_argument("--json", action="store_true", help="输出机读 JSON")
    ap.add_argument("--root", default=str(ROOT), help="仓库根目录")
    ap.add_argument("--check", action="store_true", help="违规即退出 1（供门禁用）")
    ap.add_argument("--run", action="store_true", help="gates 子命令：实际执行并计时")
    ap.add_argument("--top", type=int, default=10, help="排行榜条数")
    args = ap.parse_args(argv)

    result = audit.SUBS[args.sub](Path(args.root), check=args.check, run=args.run, top=args.top)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for line in result.get("lines") or []:
            print(line)
    return 1 if (args.check and result.get("violations")) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
