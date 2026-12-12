"""需求 ↔ 用例语义门禁：不看“模块文件存在”，只认具体用例节点。

做四件事：
1) 每条需求必须被某个 check 覆盖；check 可以声明 covers_all（逐条跑全部需求的契约
   测试），也可以点名，但点名的 check 必须给出用例节点，不能只挂模块名；
2) check.cases 里的每个 test 必须在测试模块 AST 里真实存在；每个 e2e case 必须在
   场景脚本里真实打印同名 OK 标签，且场景里的每个标签都必须有 case 反指；
3) cases[].demands 必须指向真实需求，形成“需求 → 场景/单测”的双向闭合；
4) 把映射表现算现写进 demand-tests.md，CI 只比对，不写盘。
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import yaml

def _demand_flat(rec):
    """需求 yaml 的 what/how 两段式合回平面记录：所有读取入口都从这里过。"""
    if not isinstance(rec, dict) or not ("what" in rec or "how" in rec):
        return rec
    cached = globals().get("_DEMAND_SCHEMA_MOD")
    if cached is None:
        import importlib.util as _ilu
        import os as _os
        _d = _os.path.dirname(_os.path.abspath(__file__))
        while _d and not _os.path.isdir(_os.path.join(_d, "ai_new")):
            _n = _os.path.dirname(_d)
            if _n == _d:
                break
            _d = _n
        _p = _os.path.join(_d, "ai_new", "modules", "agent_common",
                           "demand_engine", "private", "_schema.py")
        _spec = _ilu.spec_from_file_location("_demand_schema_flat", _p)
        cached = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(cached)
        globals()["_DEMAND_SCHEMA_MOD"] = cached
    return cached.flatten(rec)

ROOT = Path(__file__).resolve().parents[1]
DEMANDS = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"
CHECKS = ROOT / "ai_new/modules/agent_test/data/checks.yaml"
MAP = ROOT / "ai_new/modules/agent_test/data/demand-tests.md"
TESTS = ROOT / "ai_new/modules/agent_test/private"
BENCH_FILE = ROOT / "scripts/verify_api_e2e.py"


def _demands():
    out = {}
    for p in sorted(DEMANDS.glob("*.yaml")):
        rec = _demand_flat(yaml.safe_load(p.read_text(encoding="utf-8")) or {})
        if rec.get("id") and rec.get("enabled", True) is not False:
            out[rec["id"]] = rec
    return out


def _checks():
    return (yaml.safe_load(CHECKS.read_text(encoding="utf-8")) or {}).get("checks") or []


def _module_file(check):
    mod = str(check.get("module") or "")
    if check.get("entry"):
        return ROOT / str(check["entry"])
    if mod.startswith("test_"):
        return TESTS / (mod + ".py")
    return None


def _test_methods(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {n.name for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def _method_asserts(path, name):
    """测试方法内必须真有断言，不能只留一个同名空壳。"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    fn = next((n for n in ast.walk(tree)
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and n.name == name), None)
    if fn is None:
        return False
    for node in ast.walk(fn):
        if isinstance(node, ast.Assert):
            return True
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr.startswith("assert")):
            return True
    return False


def _bench_labels():
    """只认 bench 场景里真打印的 OK 标签，并要求每个标签前至少有一条 must 断言。

    只看标签名会退化成“打印成功”；这里按源码顺序累计 must()，ok() 消费掉
    当前标签的断言数，保证每个 OK 背后有真实最终态断言。
    """
    tree = ast.parse(BENCH_FILE.read_text(encoding="utf-8"))
    fn = next((n for n in tree.body
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and n.name == "scenario_agent_bench"), None)
    if fn is None:
        return set(), {}, "scripts/verify_api_e2e.py 没有 scenario_agent_bench"

    def ordered(node):
        yield node
        for child in ast.iter_child_nodes(node):
            yield from ordered(child)

    labels, asserts, pending = [], {}, 0
    for node in ordered(fn):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "must"):
            pending += 1
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "ok" and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)):
            label = node.args[0].value
            labels.append(label)
            asserts[label] = pending
            pending = 0
    # SCENARIOS 必须把 bench 指向真函数，防止脚本里写了场景却没注册。
    scenarios = None
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == "SCENARIOS"
                and isinstance(node.value, ast.Dict)):
            scenarios = node.value
    registered = False
    if scenarios is not None:
        for k, v in zip(scenarios.keys, scenarios.values):
            if (isinstance(k, ast.Constant) and k.value == "bench"
                    and isinstance(v, ast.Name) and v.id == "scenario_agent_bench"):
                registered = True
    if not registered:
        return set(labels), asserts, "SCENARIOS 没有注册 bench → scenario_agent_bench"
    if len(labels) != len(set(labels)):
        return set(labels), asserts, "bench OK 标签重复: %s" % labels
    weak = [x for x in labels if asserts.get(x, 0) <= 0]
    if weak:
        return set(labels), asserts, "这些 bench 标签前没有 must 最终态断言: %s" % weak
    return set(labels), asserts, ""


def _case_key(case):
    return str(case.get("id") or case.get("test") or "")


def _claims():
    """需求 → 覆盖它的 check 列表；covers_all 展开为全部需求。"""
    demands, checks = _demands(), _checks()
    claimed = {}
    def add(d, c):
        bucket = claimed.setdefault(d, [])
        if all(x.get("id") != c.get("id") for x in bucket):
            bucket.append(c)
    for c in checks:
        if c.get("covers_all"):
            for d in demands:
                add(d, c)
        for d in c.get("demands") or []:
            add(d, c)
        for case in c.get("cases") or []:
            for d in case.get("demands") or []:
                add(d, c)
    return claimed


def problems():
    bad = []
    demands, checks = _demands(), _checks()
    claimed = _claims()
    covers_all = [c for c in checks if c.get("covers_all")]
    if len(covers_all) != 1:
        bad.append("covers_all 必须且只能有一个（当前 %d 个）" % len(covers_all))
    for c in covers_all:
        if c.get("module") != "test_demands":
            bad.append("check %s 声明 covers_all，但不是逐条执行需求的 test_demands" % c.get("id"))

    for c in checks:
        f = _module_file(c)
        if f is not None and not f.is_file():
            bad.append("check %s 指向的用例文件不存在: %s" % (c.get("id"), f))
        for d in c.get("demands") or []:
            if d not in demands:
                bad.append("check %s 点了不存在的需求: %s" % (c.get("id"), d))
        cases = c.get("cases") or []
        seen = set()
        for case in cases:
            key = _case_key(case)
            if not key:
                bad.append("check %s 有 case 缺 id/test" % c.get("id"))
                continue
            if key in seen:
                bad.append("check %s 的 case 重复: %s" % (c.get("id"), key))
            seen.add(key)
            ds = case.get("demands") or []
            if not ds:
                bad.append("case %s 没有反指需求" % key)
            for d in ds:
                if d not in demands:
                    bad.append("case %s 点了不存在的需求: %s" % (key, d))
            if not str(case.get("asserts") or "").strip():
                bad.append("case %s 没有最终状态断言说明" % key)
            test = case.get("test")
            if test and f is not None:
                if test not in _test_methods(f):
                    bad.append("case %s 的测试方法不存在: %s::%s" % (key, f.name, test))
                elif not _method_asserts(f, test):
                    bad.append("case %s 的测试方法没有断言: %s::%s" % (key, f.name, test))

    for d in sorted(set(demands) - set(claimed)):
        bad.append("需求没有绑定用例: %s" % d)
    for d in sorted(set(claimed) - set(demands)):
        bad.append("用例点了不存在的需求: %s" % d)

    bench = next((c for c in checks if c.get("id") == "agent-bench"), None)
    if bench is None:
        bad.append("缺少 agent-bench 语义检查项")
    else:
        labels, asserts, err = _bench_labels()
        if err:
            bad.append(err)
        cases = {str(c.get("id") or "") for c in bench.get("cases") or []}
        missing = sorted(labels - cases)
        extra = sorted(cases - labels)
        if missing:
            bad.append("bench 标签没有验收用例: %s" % missing)
        if extra:
            bad.append("bench 验收用例没有对应真实标签: %s" % extra)

    fresh = render(demands, checks, claimed)
    old = MAP.read_text(encoding="utf-8") if MAP.is_file() else ""
    if old.strip() != fresh.strip():
        bad.append("映射表不是最新：跑 python3 scripts/gate_demand_tests.py --write")
    return bad


def render(demands, checks, claimed):
    lines = [
        "<!-- 由 scripts/gate_demand_tests.py 生成，勿手改；改了跑 --write 刷新 -->",
        "",
        "# 需求 → 用例语义映射",
        "",
        "共 %d 条需求，%d 个检查项；每条需求至少被一个具体用例节点覆盖。" % (
            len(demands), len(checks)),
        "",
        "| 需求 | 业务域 | 检查项 | 用例节点 | 最终状态断言 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for d in sorted(demands):
        rec = demands[d]
        tag = (rec.get("tags") or ["-"])[0]
        for c in claimed.get(d, []):
            cases = [x for x in c.get("cases") or [] if d in (x.get("demands") or [])]
            if cases:
                for case in cases:
                    lines.append("| %s | %s | %s | %s | %s |" % (
                        d, tag, c.get("id"), _case_key(case),
                        str(case.get("asserts") or "").replace("|", "/")))
            else:
                lines.append("| %s | %s | %s | 需求契约逐条执行 | 调用顺序/载荷符合 expect |" % (
                    d, tag, c.get("id")))
    return "\n".join(lines) + "\n"


def main():
    write = "--write" in sys.argv
    if write:
        MAP.write_text(render(_demands(), _checks(), _claims()), encoding="utf-8")
        print("已刷新映射表：%s" % MAP.relative_to(ROOT))
        return 0
    bad = problems()
    if bad:
        print("需求↔用例语义门禁未通过：")
        for x in bad:
            print("  - " + x)
        return 1
    labels, asserts, _ = _bench_labels()
    print("需求↔用例语义门禁通过：%d 条需求、%d 个检查项；bench %d 个标签共 %d 条最终态断言"
          % (len(_demands()), len(_checks()), len(labels), sum(asserts.values())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
