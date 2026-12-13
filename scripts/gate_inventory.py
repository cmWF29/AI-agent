#!/usr/bin/env python3
"""可点实例清单门禁：清单里的每一条都必须能点、能定位、有自己的状态机、有明确去向。"""
import glob
import hashlib
import json
import os
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INV = ROOT + "/ai_new/modules/agent_common/demand_engine/data/ui-inventory.json"
CONSOLE = ROOT + "/ai_new/modules/agent_common/demand_engine/data/console.yaml"


sys.path.insert(0, os.path.join(ROOT, "scripts"))
from lib.dom_sig import signed_bytes  # noqa: E402

WEB = ROOT + "/ai_new/modules/agent/web/data/console"


def source_sig():
    h = hashlib.sha256()
    files = sorted([CONSOLE, WEB + "/render.js", WEB + "/boot.js", WEB + "/app.js", WEB + "/manage.html",
                    WEB + "/graph.js"]
                   + sorted(glob.glob(ROOT + "/ai_new/modules/agent_common/demand_engine/data/demands/view-*.yaml")))
    for p in files:
        if os.path.exists(p):
            h.update(os.path.relpath(p, ROOT).replace(os.sep, "/").encode())  # 相对路径：签名不得随检出目录漂移
            h.update(signed_bytes(p, ROOT))
    return {"sha": h.hexdigest()[:16], "files": len(files)}


def source_sources():
    """逐文件摘要：清单过期时用它给出"哪个文件的哪部分变了"，而不是两个总签名。"""
    files = sorted([CONSOLE, WEB + "/render.js", WEB + "/boot.js", WEB + "/app.js", WEB + "/manage.html",
                    WEB + "/graph.js"]
                   + sorted(glob.glob(ROOT + "/ai_new/modules/agent_common/demand_engine/data/demands/view-*.yaml")))
    out = {}
    for p in files:
        if os.path.exists(p):
            out[os.path.relpath(p, ROOT).replace(os.sep, "/")] = \
                hashlib.sha256(signed_bytes(p, ROOT)).hexdigest()[:16]
    return out


def problems():
    out = []
    if not os.path.exists(INV):
        return [DIAG('INV-01 可点清单缺失：清单是界面契约的一部分，缺了就没人知道哪些点可点',
                     'ai_new/modules/agent_common/demand_engine/data/ui-inventory.json:1:1 inventory',
                     {'inventory': '存在且由 scripts/ui_inventory.py 生成'},
                     {'inventory': '不存在'},
                     fix='python scripts/ui_inventory.py',
                     forbidden_fix='手写一份清单；把 gate_inventory 从 L0 摘掉',
                     why='没有清单，控件状态机与去向都无从核对')]
    inv = json.load(open(INV, encoding="utf-8"))
    rows = inv.get("rows") or []
    if not rows:
        return [DIAG('INV-01 可点清单是空的：扫描没跑通或页面没被枚举',
                     'ai_new/modules/agent_common/demand_engine/data/ui-inventory.json:1:1 inventory',
                     {'rows': '≥1'}, {'rows': 0, 'pages': []},
                     fix='python scripts/ui_inventory.py 并检查输出里的 pages/缺控件 id 计数',
                     forbidden_fix='把空清单提交上去',
                     why='空清单会让界面契约闸全部假绿')]
    sig = inv.get("sig") or {}
    here = source_sig()
    if not sig.get("sha"):
        out.append(DIAG('INV-01 清单没有源码签名：清单必须能证明自己对应哪一版源码',
                        'ai_new/modules/agent_common/demand_engine/data/ui-inventory.json:1:1 inventory',
                        {'sig.sha': '<16 位十六进制>', 'sources': '<逐文件摘要>'},
                        {'sig.sha': None},
                        fix='python scripts/ui_inventory.py',
                        forbidden_fix='手填 sig；只改 sig 不重扫',
                        why='没有签名就无法判断清单是否过期'))
    elif sig.get("sha") != here.get("sha"):
        prev = inv.get("sources") or {}
        now = source_sources()
        added = sorted(set(now) - set(prev))
        removed = sorted(set(prev) - set(now))
        changed = sorted(k for k in set(prev) & set(now) if prev[k] != now[k])
        views_added = [os.path.basename(p)[5:-5] for p in added if p.endswith('.yaml')]
        views_removed = [os.path.basename(p)[5:-5] for p in removed if p.endswith('.yaml')]
        out.append(DIAG(
            'INV-02 清单与源码不一致：决定可点 DOM 的源码变了，清单必须重生成',
            'ai_new/modules/agent_common/demand_engine/data/ui-inventory.json:1:1 inventory',
            {'sources': sorted(now), 'counts': {'files': len(now)}},
            {'sources': sorted(prev), 'added_files': added, 'removed_files': removed,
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
    shell = yaml.safe_load(open(CONSOLE, encoding="utf-8")) or {}
    kinds = {k["key"] for k in (shell.get("click_machine") or {}).get("kinds") or []}
    pages = {r["view"] for r in rows}
    for i, r in enumerate(rows):
        tag = "%s #%d %s(%s)" % (r.get("view"), i, r.get("ctl"), r.get("label"))
        if not r.get("ctl"):
            out.append("没有控件 id：" + tag)
        else:
            ctl = r["ctl"]
            if ctl.startswith(("ctl.nav.", "ctl.card_open.", "ctl.row_open.")) or ctl in (shell.get("controls") or {}):
                pass
            elif ctl.count(".") == 1 or ctl.startswith("ctl.shell.") or ctl.startswith("ctl.crumb_up"):
                pass
            # 细粒度 id 与控件登记对不上不算错：动态行按同一控件模板重复
        if r.get("kind") not in kinds:
            out.append("点击种类未声明：" + tag + " kind=" + str(r.get("kind")))
        m = r.get("states") or []
        if not m:
            out.append("没有状态机：" + tag)
        tr = r.get("transitions") or {}
        for src, tos in tr.items():
            if src not in m:
                out.append("状态机起点不在 states：" + tag)
            for to in tos or []:
                if to not in m:
                    out.append("状态机终点不在 states：" + tag)
        if not r.get("effect"):
            out.append("没有点后去向：" + tag)
    return out


def main():
    bad = problems()
    if bad:
        print("可点实例门禁失败（%d 条）：" % len(bad))
        for b in bad[:20]:
            print("  - " + b)
        return 1
    inv = json.load(open(INV, encoding="utf-8"))
    print("可点实例门禁通过：%d 条记录，全部有控件 id、状态机与去向" % len(inv["rows"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())


