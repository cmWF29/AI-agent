#!/usr/bin/env python3
"""可点实例清单门禁：清单里的每一条都必须能点、能定位、有自己的状态机、有明确去向。"""
import json
import os
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INV = ROOT + "/ai_new/modules/agent_common/demand_engine/data/ui-inventory.json"
CONSOLE = ROOT + "/ai_new/modules/agent_common/demand_engine/data/console.yaml"


sys.path.insert(0, os.path.join(ROOT, "scripts"))
from lib.diagnostics import Diagnostic, emit  # noqa: E402
from lib.dom_sig import inventory_snapshot  # noqa: E402

LOCATION = "ai_new/modules/agent_common/demand_engine/data/ui-inventory.json:1:1"


def source_sig():
    return inventory_snapshot(ROOT)[0]


def source_sources():
    return inventory_snapshot(ROOT)[1]


def unreadable(error):
    return Diagnostic("INV-01 清单或签名输入无法解析", LOCATION + " inventory",
                      {"inventory": "UTF-8 JSON 对象", "sources": "源码完整、声明可解析"},
                      {"error": str(error)}, fix="核对报错文件并重新运行 python scripts/ui_inventory.py",
                      forbidden_fix="忽略读取错误或手填清单", why="损坏的输入不能证明当前界面的可点契约")


def problems(path=None):
    path = path or INV
    try:
        with open(path, encoding="utf-8") as f:
            return validate_inventory(json.load(f))
    except FileNotFoundError as exc:
        if exc.filename != os.fspath(path):
            return [unreadable(exc)]
        return [Diagnostic('INV-01 可点清单缺失：清单是界面契约的一部分，缺了就没人知道哪些点可点',
                     'ai_new/modules/agent_common/demand_engine/data/ui-inventory.json:1:1 inventory',
                     {'inventory': '存在且由 scripts/ui_inventory.py 生成'},
                     {'inventory': '不存在'},
                     fix='python scripts/ui_inventory.py',
                     forbidden_fix='手写一份清单；把 gate_inventory 从 L0 摘掉',
                     why='没有清单，控件状态机与去向都无从核对')]
    except (OSError, ValueError, yaml.YAMLError) as exc:
        return [unreadable(exc)]


def validate_inventory(inv):
    if not isinstance(inv, dict):
        return [unreadable("顶层类型为 " + type(inv).__name__)]
    out = []
    rows = inv.get("rows")
    if not isinstance(rows, list) or not rows:
        return [Diagnostic('INV-01 可点清单是空的：扫描没跑通或页面没被枚举',
                     'ai_new/modules/agent_common/demand_engine/data/ui-inventory.json:1:1 inventory',
                     {'rows': '≥1'}, {'rows': 0 if isinstance(rows, list) else type(rows).__name__, 'pages': inv.get('pages')},
                     fix='python scripts/ui_inventory.py 并检查输出里的 pages/缺控件 id 计数',
                     forbidden_fix='把空清单提交上去',
                     why='空清单会让界面契约闸全部假绿')]
    sig = inv.get("sig") if isinstance(inv.get("sig"), dict) else {}
    prev = inv.get("sources") if isinstance(inv.get("sources"), dict) else {}
    here, now = inventory_snapshot(ROOT)
    if not sig.get("sha"):
        out.append(Diagnostic('INV-01 清单没有源码签名：清单必须能证明自己对应哪一版源码',
                        'ai_new/modules/agent_common/demand_engine/data/ui-inventory.json:1:1 inventory',
                        {'sig.sha': '<16 位十六进制>', 'sources': '<逐文件摘要>'},
                        {'sig.sha': None},
                        fix='python scripts/ui_inventory.py',
                        forbidden_fix='手填 sig；只改 sig 不重扫',
                        why='没有签名就无法判断清单是否过期'))
    elif sig != here or prev != now:
        added = sorted(set(now) - set(prev))
        removed = sorted(set(prev) - set(now))
        changed = sorted(k for k in set(prev) & set(now) if prev[k] != now[k])
        views_added = [os.path.basename(p)[5:-5] for p in added if '/view-' in p and p.endswith('.yaml')]
        views_removed = [os.path.basename(p)[5:-5] for p in removed if '/view-' in p and p.endswith('.yaml')]
        out.append(Diagnostic(
            'INV-02 清单与源码不一致：决定可点 DOM 的源码变了，清单必须重生成',
            'ai_new/modules/agent_common/demand_engine/data/ui-inventory.json:1:1 inventory',
            {'sig': here, 'sources': sorted(now), 'counts': {'files': len(now)}},
            {'sig': sig, 'sources': sorted(prev), 'added_files': added, 'removed_files': removed,
             'changed_files': changed, 'added_views': views_added,
             'removed_views': views_removed,
             'counts': {'files_stored': len(prev), 'files_now': len(now),
                        'added': len(added), 'removed': len(removed),
                        'changed': len(changed)}},
            fix='python scripts/ui_inventory.py；若新增/删除的是 view-*.yaml，'
                '同步在 demand_engine/data/console.yaml 的导航与 view 清单里登记/注销',
            forbidden_fix='只改清单里的 sig/sources；手写 rows 绕过扫描',
            why='清单过期时，界面上新增或删除的可点实例不会被任何闸看见，'
                '控件状态机与去向从此失守'))
    with open(CONSOLE, encoding="utf-8") as f:
        shell = yaml.safe_load(f) or {}
    kinds = {k["key"] for k in (shell.get("click_machine") or {}).get("kinds") or []}
    for i, row in enumerate(rows):
        r = row if isinstance(row, dict) else {}
        entity = f"rows[{i}] view={r.get('view')} ctl={r.get('ctl')}"

        def fail(reason, expected, actual):
            out.append(Diagnostic(
                "INV-03 " + reason, LOCATION + " " + entity, expected, actual,
                fix="核对该视图的 data-ctl、data-clk 与 console.yaml 控件状态机，再运行 python scripts/ui_inventory.py",
                forbidden_fix="删除失败行、手改 rows 或跳过校验",
                why="该实例无法可靠定位、判定点击状态或追踪点后去向"))

        for field, reason in (("view", "缺少页面"), ("ctl", "没有控件 id"), ("effect", "没有点后去向")):
            if not isinstance(r.get(field), str) or not r[field].strip():
                fail(reason, {field: "非空字符串"}, {field: r.get(field)})
        if not isinstance(r.get("kind"), str) or r["kind"] not in kinds:
            fail("点击种类未声明", {"kind": sorted(kinds)}, {"kind": r.get("kind")})
        states = r.get("states")
        if not isinstance(states, list) or not states:
            fail("没有状态机", {"states": "非空列表"}, {"states": states})
            states = []
        transitions = r.get("transitions", {})
        if not isinstance(transitions, dict):
            fail("状态转移格式无效", {"transitions": "起点到终点列表的映射"}, {"transitions": transitions})
            continue
        for src, targets in transitions.items():
            if src not in states:
                fail("状态机起点不在 states", {"states": states}, {"source": src})
            if not isinstance(targets, list):
                fail("状态机终点不是列表", {"targets": "列表"}, {"source": src, "targets": targets})
                continue
            for target in targets:
                if target not in states:
                    fail("状态机终点不在 states", {"states": states}, {"source": src, "target": target})
    return out


def main():
    bad = problems()
    if bad:
        return emit(bad)
    with open(INV, encoding="utf-8") as f:
        inv = json.load(f)
    print("可点实例门禁通过：%d 条记录，全部有控件 id、状态机与去向" % len(inv["rows"]))
    return 0


if __name__ == "__main__":
    # Windows 管道可能使用 GBK，无法输出标准诊断里的 ✗。
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
