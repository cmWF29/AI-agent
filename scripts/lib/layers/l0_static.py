"""Run L0 static, architecture, documentation and mapping checks.

Invoke the original six gates plus the separate dead-code
scanner unchanged. Each runs in its own subprocess. Aggregate
exit codes and output while leaving decisions to the gates.

Append new static checks to GATES. Reuse shared parsers in scripts/lib/scan/.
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
GATES: list[tuple[str, str, Path, bool]] = [
    ("flow_contract", "全岗位状态机契约", SCRIPTS / "audit_flow_contract.py", True),
    ("ci_parity", "本地与 CI 清单一致", SCRIPTS / "gate_ci_parity.py", True),
    ("controls", "控件状态机：每个按钮/事件都要有声明过的状态机",
     SCRIPTS / "gate_controls.py", True),
    ("ops", "运维指标：指标与取数源一一对应", SCRIPTS / "gate_ops.py", True),
    ("inventory", "可点实例：每条都有控件 id / 状态机 / 去向",
     SCRIPTS / "gate_inventory.py", True),
    ("screens", "界面状态图：页面/浮层节点、浮层可关、入口可达",
     SCRIPTS / "gate_screens.py", True),
    ("views", "视图层：条件表达式 / 只读覆盖 / 工具卡单一折叠出口",
     SCRIPTS / "gate_views.py", True),
    ("card_size", "卡片尺寸：同区卡片整宽同高、无序号/内联尺寸",
     SCRIPTS / "gate_card_size.py", True),
    ("demand_tests", "需求↔用例映射：每条需求绑到 check 且映射表不过期",
     SCRIPTS / "gate_demand_tests.py", True),
    ("deadcode", "死代码：未引用函数/import/孤儿路由与工具",
     SCRIPTS / "gate_deadcode.py", True),
    ("copy", "界面文案：禁用句式 / 长度上限 / 术语一致 / 字段泄漏",
     SCRIPTS / "gate_copy.py", True),
    ("frontend", "界面信息预算：网格卡字段上限 / 说明长度 / 品牌无渐变",
     SCRIPTS / "gate_frontend.py", True),
    ("levels", "四级层级：能力 center/node 声明、互斥与证据真实",
     SCRIPTS / "gate_levels.py", True),
    ("wiring", "接线：表单提交→需求 with→API 入参逐项贯通",
     SCRIPTS / "gate_wiring.py", True),
    ("lifecycle", "需求生命周期：入口写需求声明收口，异步交接有消费者",
     SCRIPTS / "gate_demand_lifecycle.py", True),
    ("defaults", "隐含默认值：业务默认值必须登记，静默异常必须说明",
     SCRIPTS / "gate_implicit_defaults.py", True),
    ("answer_shape", "答案可改动性：默认值与部署端答案必须给值 / 覆盖链 / 受影响面",
     SCRIPTS / "gate_demand_answer_shape.py", False),
    ("dedupe", "分层去重：同一语义只允许平台契约一个权威出处，需求只能引用",
     SCRIPTS / "gate_demand_dedupe.py", True),
    ("deps", "依赖三方比对：代码 import / 需求 Q.dep.* 声明 / 依赖清单",
     SCRIPTS / "scan_deps.py", True),
    ("internal_calls", "跨模块直调棘轮：条数只减不增",
     SCRIPTS / "gate_internal_calls.py", True),
    ("prompt_semantics", "提示词语义：错误码缺 hint / 门禁纯哈希 / 压缩缺决策",
     SCRIPTS / "gate_prompt_semantics.py", True),
    ("demand_assertion", "万能断言棘轮：expect:1 / expect:true / 空 state",
     SCRIPTS / "gate_demand_assertion.py", True),
    ("spec_conformance", "规格双向差集：幽灵需求 / 漏声明行为",
     SCRIPTS / "gate_spec_conformance.py", True),
    ("change_coupling", "变更耦合：行为面与需求 yaml 必须同批改",
     SCRIPTS / "gate_change_coupling.py", True),
    ("evidence_change", "INV-02：只改哈希/计数无实质变更即红",
     SCRIPTS / "gate_evidence_change.py", True),
    ("assertion_freeze", "断言冻结：实现改了断言不许跟着改",
     SCRIPTS / "gate_assertion_freeze.py", True),
    ("assertion_diversity", "断言形态分布：防拆碎凑数",
     SCRIPTS / "gate_assertion_diversity.py", True),
]


def _run_gate(script: Path, timeout: float) -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, str(script), *(
            ["--worktree"] if script.name in {"gate_change_coupling.py", "gate_evidence_change.py"} else [])],
        cwd=str(ROOT), capture_output=True, text=True, timeout=timeout,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, out.strip()


def run(selected: list[str] | None = None, timeout: float = 120.0) -> LayerResult:
    selected = selected or [g[0] for g in GATES if g[3]]
    rec = Recorder()
    output_blocks: list[str] = []
    with Timer() as t:
        for gid, title, script, _default in GATES:
            if gid not in selected:
                continue
            if not script.is_file():
                rec.check("%s（脚本缺失）" % gid, False, str(script))
                continue
            try:
                code, out = _run_gate(script, timeout)
            except subprocess.TimeoutExpired:
                rec.check(gid, False, "超时 %.0fs 未退出" % timeout)
                continue
            ok = code == 0
            if ok:
                rec.check(gid, True, "通过")
            elif not out:
                rec.check(gid, False, "退出码 %d，且没有任何语义输出：该门禁还没接入 "
                                      "scripts/gate_semantics.py，红字对 AI 不可执行" % code)
            else:
                rec.check(gid, False, "退出码 %d（语义与禁止做法见下方输出块）" % code)
            if out:
                output_blocks.append("[%s]\n%s" % (gid, "\n".join("  " + l for l in out.splitlines())))
    note = "L0 同时跑引用级死代码与需求生命周期；前者管符号有没有人引用，后者管异步活有没有人接。"
    return LayerResult(
        layer="L0", title="静态/架构/文档/映射", ok=rec.ok, duration=t.elapsed,
        checks=rec.checks, output="\n".join(output_blocks), note=note,
    )
