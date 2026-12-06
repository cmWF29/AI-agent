#!/usr/bin/env python3
"""存量会话瘦身：把旧版内联的上游报文导出到 wire 旁路，再换成指针；随后切分活跃段/冷存档。

背景：早期版本把每轮完整 request/response 写进会话 YAML，单文件涨到 26MB（正文占 99.9%）。
现行代码只写指针，但历史文件不会自己变小，本脚本负责一次性迁移：

1. 导出：每条带 request/response 的 wire 按 `{"id", "wire"}` 行写进
   `wire/<sid>/<时间戳>.jsonl`，与会话运行时写出的旁路文件同形，
   sessions.wire_load 可按 id 回读原文（审计不丢）。
2. 换指针：wire 只留 id/ref/url/method/model/status/stream/req_len/res_len/archived。
3. 切分：调 sessions 的 archive_split 纯函数，把超出 keep/max_bytes 的旧消息移到
   `sessions/archive/<id>/<seq>.yaml`，口径与线上配置同一份。

幂等：已经是指针的 wire 不再处理；活跃段已在上限内时切分为 no-op。
默认 dry-run，只报告前后字节；`--apply` 才落盘，落盘前整目录备份。
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import shutil
import sys
import time

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ai_new.modules.agent.sessions.private import _archive  # noqa: E402

DEFAULT_DATA = os.path.join(ROOT, "ai_new", "modules", "agent", "logs", "data")
DEFAULT_CONFIG = os.path.join(ROOT, "ai_new", "modules", "agent_common",
                              "config", "data", "config.default.yaml")


class Loader(yaml.SafeLoader):
    """不让 ISO 时间串被解析成 datetime：原样保留，回写才不变味。"""


Loader.yaml_implicit_resolvers = {
    ch: [(tag, rx) for tag, rx in pairs if tag != "tag:yaml.org,2002:timestamp"]
    for ch, pairs in yaml.SafeLoader.yaml_implicit_resolvers.items()}


def _policy(path, keep, max_bytes):
    """keep/max_bytes/路径模板都取配置默认值；命令行只做显式覆盖。"""
    cfg = yaml.safe_load(open(path, encoding="utf-8")) or {}
    got = {"keep": cfg.get("sessions", {}).get("archive_keep"),
           "max_bytes": cfg.get("sessions", {}).get("archive_max_bytes"),
           "arc_tpl": (cfg.get("logs", {}).get("paths") or {}).get("session_archive") or ""}
    if keep is not None:
        got["keep"] = keep
    if max_bytes is not None:
        got["max_bytes"] = max_bytes
    missing = [k for k in ("keep", "max_bytes", "arc_tpl") if not got.get(k)]
    if missing:
        raise SystemExit("配置缺项 %s：%s" % (missing, path))
    return got


def _pointer(wid, ref, w):
    return {"id": wid, "ref": ref, "url": str(w.get("url") or ""),
            "method": str(w.get("method") or "POST"),
            "model": str(w.get("model") or ""), "status": w.get("status"),
            "stream": bool(w.get("stream")),
            "req_len": len(str(w.get("request") or "")),
            "res_len": len(str(w.get("response") or "")), "archived": True}


def _plan(rec, name, policy, stamp, split):
    """算一份会话文件的迁移计划：导出哪些行、记录怎么写、要不要切冷段。"""
    sid = str(rec.get("id") or os.path.splitext(name)[0])
    msgs = list(rec.get("messages") or [])
    inline = [i for i, m in enumerate(msgs)
              if isinstance(m, dict) and isinstance(m.get("wire"), dict)
              and ("request" in m["wire"] or "response" in m["wire"])]
    if not inline:
        return {"strip": 0, "lines": [], "rec": rec, "cold": [], "moved": 0, "ref": ""}
    ref = "wire/%s/%s.jsonl" % (sid, stamp)
    lines, out = [], list(msgs)
    for i in inline:
        w = msgs[i]["wire"]
        wid = "%s:legacy:%d" % (sid, i)
        # headers 带 Authorization，不进审计副本
        lines.append({"id": wid, "wire": {k: v for k, v in w.items() if k != "headers"}})
        m2 = dict(msgs[i])
        m2["wire"] = _pointer(wid, ref, w)
        out[i] = m2
    rec2 = dict(rec)
    if not rec2.get("id"):
        rec2["id"] = sid
    rec2["messages"] = out
    meta = dict(rec.get("meta") or {})
    meta["legacy_wire_export"] = {
        "path": ref, "lines": len(lines),
        "at": datetime.datetime.now().isoformat(timespec="seconds")}
    rec2["meta"] = meta
    cold, moved = [], 0
    if split:
        got = _archive.archive_split({
            "rec": rec2, "keep": policy["keep"], "max_bytes": policy["max_bytes"],
            "arc_tpl": policy["arc_tpl"],
            "now": datetime.datetime.now().isoformat(timespec="seconds")})
        if not got.get("ok"):
            raise SystemExit("切分失败（%s）：%s" % (name, got.get("reason") or got.get("code")))
        rec2, cold, moved = got["rec"], got.get("cold") or [], got.get("moved") or 0
    return {"strip": len(inline), "lines": lines, "rec": rec2,
            "cold": cold, "moved": moved, "ref": ref}


def _dump(value):
    return yaml.safe_dump(value, allow_unicode=True, sort_keys=False)


def _write(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(_dump(value))


def main(argv=None):
    ap = argparse.ArgumentParser(description="存量会话瘦身（默认 dry-run）")
    ap.add_argument("--data", default=DEFAULT_DATA, help="logs/data 目录")
    ap.add_argument("--config", default=DEFAULT_CONFIG, help="config.default.yaml")
    ap.add_argument("--apply", action="store_true", help="真落盘（默认只报告）")
    ap.add_argument("--keep", type=int, default=None, help="覆盖 sessions.archive_keep")
    ap.add_argument("--max-bytes", type=int, default=None, help="覆盖 sessions.archive_max_bytes")
    ap.add_argument("--session", default="", help="只处理这份（文件名或会话 id）")
    ap.add_argument("--no-split", action="store_true", help="只换指针，不切冷存档")
    ap.add_argument("--backup-dir", default="", help="备份目录（默认同级 backup-sessions-<时间>）")
    args = ap.parse_args(argv)

    policy = _policy(args.config, args.keep, args.max_bytes)
    sdir = os.path.join(args.data, "sessions")
    names = sorted(n for n in os.listdir(sdir) if n.endswith(".yaml"))
    if args.session:
        names = [n for n in names if n in (args.session, args.session + ".yaml")]
        if not names:
            raise SystemExit("没有匹配的会话文件：%s" % args.session)

    stamp = "%d" % int(time.time())
    plans, total_before, total_after = [], 0, 0
    for name in names:
        path = os.path.join(sdir, name)
        raw = open(path, encoding="utf-8").read()
        rec = yaml.load(raw, Loader=Loader) or {}
        plan = _plan(rec, name, policy, stamp, not args.no_split)
        before = len(raw.encode("utf-8"))
        after = len(_dump(plan["rec"]).encode("utf-8"))
        plans.append(dict(plan, name=name, path=path, before=before, after=after,
                          id=str(rec.get("id") or os.path.splitext(name)[0])))
        total_before += before
        total_after += after
        if plan["strip"] or plan["moved"]:
            print("%-22s %8.1fKB -> %7.1fKB  strip=%-4d moved=%-4d cold=%d"
                  % (name, before / 1024.0, after / 1024.0, plan["strip"],
                     plan["moved"], len(plan["cold"])))

    print("合计 %d 份：%.1fMB -> %.1fMB（省 %.1fMB）%s"
          % (len(plans), total_before / 1048576.0, total_after / 1048576.0,
             (total_before - total_after) / 1048576.0,
             "" if args.apply else "  [dry-run，加 --apply 落盘]"))
    if not args.apply:
        return 0

    bdir = args.backup_dir or os.path.join(
        os.path.dirname(os.path.abspath(args.data)),
        "backup-sessions-%s" % datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    for p in plans:
        dst = os.path.join(bdir, "sessions", p["name"])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(p["path"], dst)
        if p["lines"]:
            wp = os.path.join(args.data, p["ref"])
            os.makedirs(os.path.dirname(wp), exist_ok=True)
            with open(wp, "w", encoding="utf-8") as fh:
                # 一行一个 JSON：报文正文含换行，YAML 流式写法会折成多行，读方按行解析必坏
                for line in p["lines"]:
                    fh.write(json.dumps(line, ensure_ascii=False) + "\n")
        for seg in p["cold"]:
            _write(os.path.join(args.data, seg["path"]), seg["value"])
        _write(p["path"], p["rec"])
    print("已落盘；原文件备份在 %s" % bdir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
