"""L0 静态 / 架构 / 文档 / 映射层。

口径：老六道门禁 + 死代码扫描（另一 Agent 交付，这里只转调不改本体）。
每道门禁作为独立子进程可单独跑；本层只汇总退出码与输出，不重写判定逻辑。

接缝：代码-文档同步扫描器落盘后，在 ``GATES`` 追加一条即可接入；
共享解析能力统一走 ``scripts/lib/scan/``，不在本层另建一套。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from report import Check, LayerResult, Timer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assert"))
from recorder import Recorder  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "scripts"

# id -> (标题, 脚本相对路径, 是否随缺省全量跑)
def _ci_gates() -> list[tuple]:
    """唯一清单来源：CI 静态 matrix。L0 不再自带第二份清单（C-06）。

    解析失败就返回空表，调用方据此判红——不允许悄悄退回到手抄名单。
    """
    import yaml
    ci = ROOT / ".github" / "workflows" / "ci.yml"
    try:
        doc = yaml.safe_load(ci.read_text(encoding="utf-8")) or {}
        rows = (((doc.get("jobs") or {}).get("static") or {}).get("strategy") or {}) \
            .get("matrix", {}).get("gate") or []
    except Exception:  # noqa: BLE001 —— yml 坏了必须显式红，不是静默
        return []
    out = []
    for row in rows:
        script = (row.get("script") or "").strip()
        if not script:
            continue
        out.append((Path(script).stem, row.get("name") or script,
                    SCRIPTS / script, True, (row.get("args") or "").strip()))
    return out


GATES: list[tuple] = _ci_gates()  # (id, 标题, 脚本, 缺省跑, 参数)


def _run_gate(script: Path, timeout: float, args: str = "") -> tuple[int, str]:
    argv = [sys.executable, str(script)] + ([args] if args else [])
    proc = subprocess.run(
        argv,
        cwd=str(ROOT), capture_output=True, text=True, timeout=timeout,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, out.strip()


def run(selected: list[str] | None = None, timeout: float = 120.0) -> LayerResult:
    selected = selected or [g[0] for g in GATES]
    rec = Recorder()
    output_blocks: list[str] = []
    with Timer() as t:
        for gid, title, script, _default, *extra in GATES:
            if gid not in selected:
                continue
            if not script.is_file():
                rec.check("%s（脚本缺失）" % gid, False, str(script))
                continue
            try:
                code, out = _run_gate(script, timeout, extra[0] if extra else "")
            except subprocess.TimeoutExpired:
                rec.check(gid, False, "超时 %.0fs 未退出" % timeout)
                continue
            ok = code == 0
            rec.check(gid, ok, ("通过" if ok else "退出码 %d" % code))
            if out:
                output_blocks.append("[%s]\n%s" % (gid, "\n".join("  " + l for l in out.splitlines())))
    note = "L0 同时跑引用级死代码与需求生命周期；前者管符号有没有人引用，后者管异步活有没有人接。"
    return LayerResult(
        layer="L0", title="静态/架构/文档/映射", ok=rec.ok, duration=t.elapsed,
        checks=rec.checks, output="\n".join(output_blocks), note=note,
    )
