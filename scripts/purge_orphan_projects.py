#!/usr/bin/env python3
"""清理没有项目档案承载的孤儿项目数据：知识 / 交付件 / 日志 / 工单四处一并摘除。

背景：项目是业务聚合根。项目档案被删后，`projects/<pid>/` 下的工单、知识、交付件、
日志，以及三个模块 index.yaml 的同归属条目都必须一起消失；否则控制台仍能按 id
命中旧目录/旧清单，用户看到的就是“项目删了、知识还在”。

本脚本只做**存量修复**，不是删除项目的替代入口：
  - 正常删除走 `projects-delete`，能力内已级联目录与索引；
  - 本脚本用于修复历史版本/改名漂移/人工删档留下的孤儿，幂等、可审计。

幂等、可审计：
  - plan(agent_root) 只盘点，返回孤儿项目清单（目录 / 索引条目 / 工单 / 会话），不写盘；
  - apply(plan) 先把待删文件、目录与原始 index.yaml 整棵备份到
    `<agent_root>/_archive_orphan_projects/<时间戳>/`，再删除并从索引摘除；
  - 第二次盘点为空，不重复备份、不重复删除。

用法：
  python3 scripts/purge_orphan_projects.py <data_root_or_agent_root>          # dry-run
  python3 scripts/purge_orphan_projects.py <data_root_or_agent_root> --apply  # 备份后清理
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import yaml

MODULES = ("knowledge", "artifacts", "logs", "tickets")
INDEXED_MODULES = ("knowledge", "artifacts", "logs")
LEGACY_TICKET_MODULES = ("knowledge", "logs", "tickets")
ARCHIVE_DIR = "_archive_orphan_projects"


def _agent_root(path: Path) -> Path:
    """接受部署根（含 agent/）或 agent 数据根本身。"""
    path = path.resolve()
    if (path / "agent").is_dir():
        return path / "agent"
    return path


def _module_root(agent_root: Path, module: str) -> Path:
    """模块数据根：兼容扁平 `agent/<module>/` 与部署版 `agent/<module>/data/`。"""
    nested = agent_root / module / "data"
    return nested if nested.is_dir() else agent_root / module


def _load_yaml(path: Path) -> dict:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}
    return doc if isinstance(doc, dict) else {}


def _records(agent_root: Path) -> dict:
    """项目档案：id(小写) -> 原始 id。api/messages 等非档案 yaml 不计入。"""
    recs = {}
    base = _module_root(agent_root, "projects")
    if not base.is_dir():
        return recs
    for f in base.glob("*.yaml"):
        doc = _load_yaml(f)
        if not doc.get("id") and not doc.get("name"):
            continue
        pid = str(doc.get("id") or f.stem)
        recs[pid.lower()] = pid
    return recs


def _index_entries(agent_root: Path, module: str) -> list:
    idx = _module_root(agent_root, module) / "index.yaml"
    if not idx.is_file():
        return []
    return [e for e in (_load_yaml(idx).get("entries") or []) if isinstance(e, dict)]


def _project_dirs(agent_root: Path, module: str) -> list:
    base = _module_root(agent_root, module) / "projects"
    if not base.is_dir():
        return []
    return [d for d in base.iterdir() if d.is_dir()]


def _ticket_dirs(agent_root: Path, pid: str) -> list:
    base = _module_root(agent_root, "tickets") / "projects" / pid / "tickets"
    if not base.is_dir():
        return []
    return [d for d in base.iterdir() if d.is_dir()]


def _session_files(agent_root: Path, ticket_ids: set) -> list:
    base = _module_root(agent_root, "logs") / "sessions"
    if not base.is_dir() or not ticket_ids:
        return []
    out = []
    for f in base.glob("*.yaml"):
        rec = _load_yaml(f)
        if str(rec.get("ticket") or "").lower() in ticket_ids:
            out.append(f)
    return out


def _live_ticket_ids(agent_root: Path) -> set:
    """活工单：档案仍在 `tickets/projects/<pid>/tickets/<tid>/ticket.yaml` 上。"""
    out = set()
    base = _module_root(agent_root, "tickets") / "projects"
    if not base.is_dir():
        return out
    for f in base.glob("*/tickets/*/ticket.yaml"):
        doc = _load_yaml(f)
        tid = str(doc.get("id") or f.parent.name).lower()
        if tid:
            out.add(tid)
    return out


def _legacy_ticket_dirs(agent_root: Path, live_tickets: set) -> list:
    """旧布局的工单级目录：`<module>/tickets/<tid>/`，新布局已收进 projects 树。

    这些目录不会被 `_project_dirs` 扫到；工单档案已删而目录仍留，就是同一种
    孤儿：项目/工单是聚合根，目录不能自己活着。`tool/` 是全局审计桶，不是工单。
    """
    out = []
    for module in LEGACY_TICKET_MODULES:
        base = _module_root(agent_root, module) / "tickets"
        if not base.is_dir():
            continue
        for d in base.iterdir():
            if not d.is_dir() or d.name.lower() in live_tickets or d.name.lower() == "tool":
                continue
            out.append({"module": module, "ticket": d.name,
                        "path": d.relative_to(agent_root).as_posix()})
    return out


def plan(data_root: Path) -> dict:
    """盘点孤儿项目：不写盘。"""
    agent_root = _agent_root(data_root)
    live = _records(agent_root)
    candidates = set()
    for module in MODULES:
        for d in _project_dirs(agent_root, module):
            candidates.add(d.name)
    for module in INDEXED_MODULES:
        for e in _index_entries(agent_root, module):
            if str(e.get("layer") or "") in ("project", "ticket") and e.get("project"):
                candidates.add(str(e.get("project")))
    orphans = {}
    for pid in sorted(candidates):
        if not pid or pid.lower() in live:
            continue
        key = pid.lower()
        dirs, files, entries = [], [], []
        ticket_ids = set()
        for module in MODULES:
            d = _module_root(agent_root, module) / "projects" / pid
            if d.is_dir():
                dirs.append(d.relative_to(agent_root).as_posix())
        for td in _ticket_dirs(agent_root, pid):
            ticket_ids.add(td.name.lower())
        for module in INDEXED_MODULES:
            for e in _index_entries(agent_root, module):
                rel = str(e.get("path") or "")
                same_project = str(e.get("project") or "").lower() == key
                same_path = rel.startswith("projects/%s/" % pid)
                same_ticket = str(e.get("ticket") or "").lower() in ticket_ids
                if same_project or same_path or same_ticket:
                    entries.append({"module": module, "path": rel,
                                    "project": e.get("project") or "",
                                    "ticket": e.get("ticket") or ""})
                if same_project and e.get("ticket"):
                    ticket_ids.add(str(e.get("ticket")).lower())
        for tid in sorted(ticket_ids):
            d = _module_root(agent_root, "knowledge") / "tickets" / tid
            if d.is_dir():
                dirs.append(d.relative_to(agent_root).as_posix())
        for f in _session_files(agent_root, ticket_ids):
            files.append(f.relative_to(agent_root).as_posix())
            entries.append({"module": "logs", "path": "sessions/%s" % f.name,
                            "project": "", "ticket": ""})
        orphans[pid] = {"project": pid, "dirs": dirs, "files": files,
                        "tickets": sorted(ticket_ids), "entries": entries}
    return {"agent_root": str(agent_root), "live": live, "orphans": orphans,
            "legacy_tickets": _legacy_ticket_dirs(agent_root, _live_ticket_ids(agent_root))}


def _backup_file(src: Path, dst: Path) -> None:
    if src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def apply(plan_doc: dict, timestamp: str | None = None) -> dict:
    """备份后清理；返回执行报告与 manifest 路径。"""
    ts = timestamp or time.strftime("%Y%m%d-%H%M%S")
    agent_root = Path(plan_doc["agent_root"])
    archive = agent_root / ARCHIVE_DIR / ts
    report = {"timestamp": ts, "agent_root": str(agent_root),
              "purged_projects": [], "removed_dirs": [], "removed_files": [],
              "removed_legacy_tickets": [], "index_changes": {}}
    if not plan_doc["orphans"] and not plan_doc.get("legacy_tickets"):
        return {"report": report, "manifest": ""}

    # 1) 备份原始索引，保证可回溯
    for module in INDEXED_MODULES:
        idx = _module_root(agent_root, module) / "index.yaml"
        _backup_file(idx, archive / module / "index.yaml")

    # 2) 备份目录与文件
    for pid, row in plan_doc["orphans"].items():
        for rel in row["dirs"]:
            src = agent_root / rel
            if src.is_dir():
                shutil.copytree(src, archive / rel)
        for rel in row["files"]:
            _backup_file(agent_root / rel, archive / rel)

    # 3) 删除目录与文件
    for pid, row in plan_doc["orphans"].items():
        for rel in row["dirs"]:
            src = agent_root / rel
            if src.is_dir():
                shutil.rmtree(src, ignore_errors=True)
                report["removed_dirs"].append(rel)
        for rel in row["files"]:
            src = agent_root / rel
            if src.is_file():
                src.unlink()
                report["removed_files"].append(rel)
        report["purged_projects"].append(pid)

    # 3b) 旧布局的工单级目录：档案没了，目录也不能留
    for row in plan_doc.get("legacy_tickets") or []:
        src = agent_root / row["path"]
        if src.is_dir():
            shutil.copytree(src, archive / row["path"])
            shutil.rmtree(src, ignore_errors=True)
            report["removed_legacy_tickets"].append(row["path"])

    # 4) 从三个索引摘除同归属条目（路径前缀 / project / ticket 三重匹配）
    for module in INDEXED_MODULES:
        idx = _module_root(agent_root, module) / "index.yaml"
        if not idx.is_file():
            continue
        doc = _load_yaml(idx)
        drop_projects = {pid.lower() for pid in plan_doc["orphans"]}
        drop_tickets = {tid for row in plan_doc["orphans"].values()
                        for tid in row["tickets"]}
        keep, removed = [], 0
        for e in doc.get("entries") or []:
            if not isinstance(e, dict):
                continue
            rel = str(e.get("path") or "")
            pid = str(e.get("project") or "").lower()
            tid = str(e.get("ticket") or "").lower()
            hit_path = any(rel.startswith("projects/%s/" % p) for p in
                           {row["project"] for row in plan_doc["orphans"].values()})
            if pid in drop_projects or tid in drop_tickets or hit_path:
                removed += 1
                continue
            keep.append(e)
        if removed:
            doc["entries"] = keep
            idx.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False),
                           encoding="utf-8")
            report["index_changes"][module] = removed

    manifest = archive / "manifest.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"report": report, "manifest": str(manifest)}


def _print_plan(plan_doc: dict) -> None:
    live = plan_doc["live"]
    print("项目档案 %d 个；孤儿项目 %d 个" % (len(live), len(plan_doc["orphans"])))
    for pid, row in plan_doc["orphans"].items():
        print("  [%s] 目录 %d / 文件 %d / 工单 %s"
              % (pid, len(row["dirs"]), len(row["files"]),
                 ", ".join(row["tickets"]) or "—"))
        for rel in row["dirs"]:
            print("    目录 %s/" % rel)
        for rel in row["files"]:
            print("    文件 %s" % rel)
        for e in row["entries"]:
            print("    索引 %s:%s" % (e["module"], e["path"]))
    legacy = plan_doc.get("legacy_tickets") or []
    if not plan_doc["orphans"] and not legacy:
        print("没有孤儿项目：项目数据都能被项目档案承载。")
    if legacy:
        print("遗留工单目录 %d 个：" % len(legacy))
        for row in legacy:
            print("  %s/%s" % (row["module"], row["ticket"]))


def main() -> int:
    ap = argparse.ArgumentParser(description="清理无项目档案承载的孤儿项目数据（幂等，先备份）")
    ap.add_argument("data_root", help="部署数据根（含 agent/）或 agent 数据根")
    ap.add_argument("--apply", action="store_true", help="备份后实际清理；缺省只 dry-run")
    ap.add_argument("--timestamp", help=argparse.SUPPRESS)
    args = ap.parse_args()
    plan_doc = plan(Path(args.data_root))
    _print_plan(plan_doc)
    if not args.apply:
        print("\ndry-run：未写盘。加 --apply 备份后清理。")
        return 0
    result = apply(plan_doc, timestamp=args.timestamp)
    print("\n已清理：manifest %s" % result["manifest"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
