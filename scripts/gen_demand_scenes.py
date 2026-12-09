"""每条需求的六个场景，逐个显式声明。

用户口径：205 条需求，每条都要把「正常 / 异常 / 高并发 / 多节点部署 / 弹性扩缩 /
服务中断与重启」六个方面声明出来，门禁静态扫；确实不需要考虑的场景，写空声明
（`na` + 理由）也可以接受。

本脚本生成 `ai_new/modules/agent_test/data/demand-scenes.yaml`：每条需求 6 个格子，
每格只有三种状态，且都能被门禁静态验证：

- ``by``     本条需求被某个真实用例逐条断言（最强，例：`test_demand_scenes` 里按需求 id 逐条 subTest）。
- ``domain`` 所属域有该场景的真实用例，但没挂到本需求 id 上（弱一档，如实标注）。
- ``na``     设计上确实不需要（必须给理由，且该域该列必须真的没有用例，不许拿 na 藏债）。
- ``todo``   需要但还没有（计入债务清单，门禁不判红但会打印）。

为什么不按"每条都写一套"来：205 × 6 = 1230 个场景，手写必然注水。
能通用到底的就通用（坏输入/并发一致/重启一致三条按需求 id 逐条跑），
真正需要域级知识（多节点、扩缩）的才靠域用例或如实记债。

用法：
  python3 scripts/gen_demand_scenes.py            # 打印统计
  python3 scripts/gen_demand_scenes.py --write     # 生成声明文件
  python3 scripts/gen_demand_scenes.py --check     # 文件与当前证据不一致即退出 1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from fill_demand_scenarios import MODULE_DOMAIN, _domain_of, _first_call  # noqa: E402

DEMANDS = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"
CHECKS = ROOT / "ai_new/modules/agent_test/data/checks.yaml"
SCENARIOS = ROOT / "ai_new/modules/agent_test/data/scenarios.yaml"
OUT = ROOT / "ai_new/modules/agent_test/data/demand-scenes.yaml"
TESTS_DIR = ROOT / "ai_new/modules/agent_test/private"

COLUMNS = ("normal", "fault", "concurrent", "cloud", "elastic", "restart")
COL_LABEL = {"normal": "正常", "fault": "异常", "concurrent": "高并发",
             "cloud": "多节点部署", "elastic": "弹性扩缩", "restart": "服务中断与重启"}

# 通用用例：每条需求都会被它们逐条跑一遍（subTest），因此可以逐条当证据用。
# 注意档位差别：contract = 桩层契约（_Api/_Storage 内存替身），by = 真实装配/真实进程。
REF_NORMAL = "test_demands.DemandContractTest.test_expectation_holds"
REF_CONCURRENT = ("test_demand_scenes.ConcurrentTest."
                  "test_every_demand_is_deterministic_under_parallel_runs")
REF_CONCURRENT_E2E = ("test_e2e_scenes.RealAssemblyTest."
                      "test_every_demand_capability_concurrent_without_corruption")
REF_RESTART = ("test_demand_scenes.RestartTest."
               "test_every_demand_behaves_identically_after_engine_rebuild")
REF_FAULT = ("test_e2e_scenes.RealAssemblyTest."
             "test_every_demand_first_capability_survives_dirty_payload")
REF_VIEW = "test_e2e_scenes.RealAssemblyTest.test_every_view_serves_from_real_assembly"
REF_CONCURRENT_REAL = ("test_e2e_scenes.RealAssemblyTest."
                       "test_parallel_appends_to_one_file_keep_every_line")
REF_RESTART_E2E = ("test_e2e_scenes.ProcessKillTest."
                   "test_every_demand_behaves_same_after_service_sigkill")
REF_CLOUD_PLATFORM = "test_nodes_cloud.ConcurrentTest.test_two_nodes_race_single_winner"
REF_ELASTIC_PLATFORM = "test_nodes_cloud.ElasticTest.test_capacity_expand_and_shrink"

# 走平台幂等原语的需求：跨节点一致性由 store 幂等台账 + nodes 租约兜底，
# 本需求自身不持有跨节点可变状态，所以登记为 platform（平台级证据，如实标注）。
PLATFORM_MARKERS = ("store.claim", "runtime.apply", "store.cas")

READ_ONLY = re.compile(r"\.(list|get|read|view|stats|status|detect|inspect|check|describe"
                       r"|overview|assignments|nodes_view|mask_endpoint)$")

# 门禁按方法名判"这条用例是不是真在这个场景下"：名字对不上就不许当证据。
COL_HINT = {
    "normal": re.compile(r"expect|normal|roundtrip", re.I),
    "fault": re.compile(r"fault|bad_input|invalid|reject|error", re.I),
    "concurrent": re.compile(r"concurren|parallel|race|deterministic", re.I),
    "restart": re.compile(r"restart|rebuild|recover|resume|poweroff", re.I),
    "cloud": re.compile(r"cloud|multi_node|nodes_|race_single", re.I),
    "elastic": re.compile(r"elastic|expand|shrink|capacity", re.I),
}


_CLASS_OF = {}


def _qualify(module, method):
    """checks.yaml 只写方法名，声明要写 module.Class.method：按 AST 反查所属类。"""
    key = (module, method)
    if key in _CLASS_OF:
        return _CLASS_OF[key]
    path = TESTS_DIR / (module + ".py")
    klass = ""
    if path.is_file():
        import ast
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                            and item.name == method:
                        klass = node.name
                        break
            if klass:
                break
    _CLASS_OF[key] = "%s.%s.%s" % (module, klass, method) if klass else ""
    return _CLASS_OF[key]


def _scenario_counts():
    return (yaml.safe_load(SCENARIOS.read_text(encoding="utf-8")) or {}).get("counts") or {}


def _check_scene_demands():
    """checks.yaml 里挂了 cloud/elastic 的场景 case：这是需求级多节点证据。"""
    rec = yaml.safe_load(CHECKS.read_text(encoding="utf-8")) or {}
    out = {}
    for check in rec.get("checks") or []:
        module = check.get("module") or ""
        for case in check.get("cases") or []:
            tags = {str(x) for x in (case.get("scenarios") or [])}
            name = case.get("test") or ""
            if not name:
                continue
            ref = _qualify(module, name)  # 类名按 AST 反查，指向真实存在的用例
            for demand in case.get("demands") or []:
                for tag in tags & {"cloud", "elastic"}:
                    if ref:
                        out.setdefault((str(demand), tag), []).append(ref)
    return out


def build():
    counts = _scenario_counts()
    scene_demands = _check_scene_demands()
    out = []
    for path in sorted(DEMANDS.glob("*.yaml")):
        rec = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        did = str(rec.get("id") or path.stem)
        text = path.read_text(encoding="utf-8")
        call = _first_call(text)
        static_only = (rec.get("callable") is False) and not (rec.get("do") or [])
        if not call and not static_only:
            # 单步需求可能只写 expect.calls（例如 send 型通知的需求），取第一条当真实入口。
            calls = ((rec.get("expect") or {}).get("calls") or [])
            call = str(calls[0]) if calls else ""
        domain = _domain_of(call, text)
        cells = {
            "normal": {"state": "contract", "ref": REF_NORMAL,
                       "why": "桩层契约：_Api 回固定形状 + _Storage 内存替身，断言的是需求契约成立，"
                              "不是真实模块装配下的行为"},
            "fault": {"state": "by", "ref": REF_FAULT},
            "concurrent": {"state": "by", "ref": REF_CONCURRENT_E2E},
            "restart": {"state": "by", "ref": REF_RESTART_E2E},
        }

        if static_only:
            cells["concurrent"] = {"state": "by", "ref": REF_VIEW}
            cells["normal"] = {"state": "by", "ref": REF_VIEW}
            cells["fault"] = {"state": "by", "ref": REF_VIEW}
        if not call and not (static_only and (rec.get("view") or {}).get("key")):
            cells["restart"] = {"state": "contract", "ref": REF_RESTART,
                                "why": "该需求没有可调用入口，真重启只能覆盖其所属视图入口，按契约级计"}
        if not call:
            cells["fault"] = {"state": "contract", "ref": REF_FAULT,
                              "why": "该需求没有可调用的 call（纯展示/静态项），脏载荷只能打到其"
                                     "所属视图入口，按契约级计"}

        idempotent = any(m in text for m in PLATFORM_MARKERS)
        read_only = static_only or bool(READ_ONLY.search(call or ""))
        for col in ("cloud", "elastic"):
            refs = scene_demands.get((did, col)) or []
            if refs:
                cells[col] = {"state": "by", "ref": refs[0]}
                continue
            if idempotent and not read_only:
                cells[col] = {"state": "platform",
                              "ref": REF_CLOUD_PLATFORM if col == "cloud" else REF_ELASTIC_PLATFORM,
                              "why": "本需求写盘走 store.claim/runtime.apply 平台幂等原语，跨节点重复执行由幂等台账"
                                     "与节点租约兜底（证据为 nodes 域用例），需求自身不持有跨节点可变状态"}
                continue
            if read_only:
                cells[col] = {"state": "na",
                              "why": "视图/通知类需求自身不执行，%s 不改变展示结果（数据由被测能力侧保证）"
                                     % COL_LABEL[col]}
                continue
            cells[col] = {"state": "todo",
                          "why": "%s 下 %s 的行为还没有对应用例；需要补一条跨节点断言"
                                 % (COL_LABEL[col], call or did)}
        out.append({"id": did, "domain": domain, "static_only": static_only,
                    "scenes": {c: cells[c] for c in COLUMNS}})
    return out


def render(rows):
    body = {
        "generated_by": "scripts/gen_demand_scenes.py --write",
        "note": ("每条需求六个场景必须显式声明；by=本需求在真实装配/真实进程下被用例逐条断言，"
                 "contract=桩层契约断言（_Api/_Storage 内存替身，只证明契约成立），"
                 "platform=由平台原语（幂等台账/节点租约）域用例兜底，domain=本域有用例，"
                 "na=设计上不需要（须给理由），todo=需要但还没用例（计入债务）。"),
        "columns": {c: COL_LABEL[c] for c in COLUMNS},
        "stats": stats_of(rows),
        "demands": {r["id"]: {"domain": r["domain"], "scenes": r["scenes"]} for r in rows},
    }
    return yaml.safe_dump(body, allow_unicode=True, sort_keys=False, width=200)


def stats_of(rows):
    counts = {c: {"by": 0, "contract": 0, "domain": 0, "platform": 0, "na": 0, "todo": 0}
              for c in COLUMNS}
    for r in rows:
        for col in COLUMNS:
            counts[col][r["scenes"][col]["state"]] = \
                counts[col].get(r["scenes"][col]["state"], 0) + 1
    return counts


def main(argv=None):
    ap = argparse.ArgumentParser(description="生成每条需求的六场景声明")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    rows = build()
    stats = stats_of(rows)
    if args.json:
        print(json.dumps({"stats": stats,
                          "demands": {r["id"]: r["scenes"] for r in rows}},
                         ensure_ascii=False, indent=2))
        return 0
    total = len(rows) * len(COLUMNS)
    print("需求 %d 条 / 场景格子 %d 个" % (len(rows), total))
    for col in COLUMNS:
        s = stats[col]
        print("  %-10s by %3d | domain %3d | platform %3d | na %3d | todo %3d"
              % (COL_LABEL[col], s["by"], s["domain"], s["platform"], s["na"], s["todo"]))
    todo = [r["id"] for r in rows if any(r["scenes"][c]["state"] == "todo" for c in COLUMNS)]
    print("带债务的需求 %d 条（多节点/弹性尚无对应用例）" % len(todo))
    if args.write:
        OUT.write_text(render(rows), encoding="utf-8")
        print("已写入 %s" % OUT.relative_to(ROOT))
    if args.check and OUT.exists() and OUT.read_text(encoding="utf-8") != render(rows):
        print("demand-scenes.yaml 与当前证据不一致：跑 --write 再提交")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
