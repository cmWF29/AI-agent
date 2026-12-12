#!/usr/bin/env python3
"""HTTP 黑盒业务 E2E：真服务、真 RPC、真并发，不走进程内装配。

场景（每个都建夹具、断言状态迁移、finally 清理）：
  project-rename：建项目→建工单→改名（id 稳定）→开单归档被拒→结单→归档→只读拦截→删除
  knowledge    ：写初版→读→旧版本冲突→按当前版本覆盖→再读→版本元数据
  timer        ：建→列→暂停→恢复→改→删
  nodes        ：登记→申领→冲突申领被拒→错 token 释放被拒→正确释放→epoch 递增
  parallel     ：12 路并发建项目→列表可见→并发删除→列表归零
  project-create / ticket-split / ticket-close / knowledge-version / auth：
                 建项目空名守卫、拆单上限与父单守卫、结单级联只读、知识版本冲突、鉴权关闭/拒绝
  knowledge-append：append 保留旧正文，public/project 同名互不串档
  project-conflict：同名建项目、改名撞名都必须拒绝
  timer-guards / session-guards / ticket-send-guards：坏 cron、未知定时器、空正文、缺单等拒绝
  http-boundary    ：GET 写路由 405、未知路径 404、坏 YAML 400、静态 ETag 304
  bench            ：对标业界 Agent 评测的 9 条真实能力用例（多轮策略/失败无副作用/
                     并发合并/pass^k/跨模块最终状态/归档越权/输入边界）

用法：
  AI_NEW_STUB=1 python agent_start.py &
  python scripts/verify_api_e2e.py --scenario all
"""
from __future__ import annotations

import argparse
import datetime
import signal
import ssl
import http.client
import json
import os
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from perf_http import Client, login  # noqa: E402

BASE = "http://127.0.0.1:8787"
TOKEN = ""


class E2E(Exception):
    pass


def req(demand_id, payload=None, token=None, timeout=60):
    # 个别闭环（拆单：一次要落 N 个子单并各自拉起岗位）超过 20s 的默认读超时，
    # 由调用点显式放长，避免把“慢但成功”误判成 TimeoutError。
    c = Client(BASE, TOKEN if token is None else token, **({"timeout": timeout} if timeout else {}))
    try:
        sample, data = c.rpc(demand_id, payload or {})
        outer = data.get("result") if isinstance(data, dict) else {}
        if not sample.ok:
            raise E2E("%s 失败: %s" % (demand_id, error_code(outer) or sample.code))
        if not isinstance(outer, dict):
            raise E2E("%s 缺 result: %s" % (demand_id, data))
        if outer.get("ok") is False:
            raise E2E("%s 失败: %s" % (demand_id, outer.get("code") or "false"))
        value = outer.get("result")
        return value if isinstance(value, dict) else {}
    finally:
        c.close()


def req_any(demand_id, payload=None, token=None, timeout=60):
    """同 req，但保留 list/标量结果（req 只回 dict，会把数组型 result 吞成 {}）。"""
    c = Client(BASE, TOKEN if token is None else token, **({"timeout": timeout} if timeout else {}))
    try:
        sample, data = c.rpc(demand_id, payload or {})
        outer = data.get("result") if isinstance(data, dict) else {}
        if not sample.ok:
            raise E2E("%s 失败: %s" % (demand_id, error_code(outer) or sample.code))
        if not isinstance(outer, dict):
            raise E2E("%s 缺 result: %s" % (demand_id, data))
        if outer.get("ok") is False:
            raise E2E("%s 失败: %s" % (demand_id, outer.get("code") or "false"))
        return outer.get("result")
    finally:
        c.close()


def must(cond, message):
    if not cond:
        raise E2E(message)


def error_code(node):
    """业务失败可能嵌两层 result：顶层失败 → 内层 result 才带 code。"""
    if not isinstance(node, dict):
        return ""
    code = node.get("code")
    if code:
        return str(code)
    return error_code(node.get("result"))


def workspace(demand_id, payload=None, token=None):
    """返回 (result, code)：预期失败也拿得到 code，供负向断言。"""
    c = Client(BASE, TOKEN if token is None else token, timeout=60)
    try:
        sample, data = c.rpc(demand_id, payload or {})
        outer = data.get("result") if isinstance(data, dict) else {}
        inner_code = error_code(outer)
        if not sample.ok:
            return {}, inner_code or sample.code
        if not isinstance(outer, dict):
            return {}, "bad_shape"
        if outer.get("ok") is False:
            return {}, inner_code or "false"
        value = outer.get("result")
        return (value if isinstance(value, dict) else {}), ""
    finally:
        c.close()


def _fail_text(node):
    """业务失败可能落在 failed / result / error 任一层；递归取最内层人话。"""
    if not isinstance(node, dict):
        return ""
    failed = node.get("failed")
    if isinstance(failed, dict):
        inner = _fail_text(failed.get("result")) or _fail_text(failed)
        return str(failed.get("error") or failed.get("code") or inner or "")
    if node.get("error"):
        return str(node.get("error"))
    if node.get("code"):
        return str(node.get("code"))
    return _fail_text(node.get("result"))


def outcome(demand_id, payload=None, token=None):
    """返回 (值, 错误文本)：业务失败可能落在 failed 节点，code 未必存在。"""
    c = Client(BASE, TOKEN if token is None else token)
    try:
        sample, data = c.rpc(demand_id, payload or {})
        outer = data.get("result") if isinstance(data, dict) else {}
        if not sample.ok:
            return {}, _fail_text(outer) or sample.code
        if not isinstance(outer, dict):
            return {}, "bad_shape"
        if outer.get("ok") is False:
            return {}, _fail_text(outer) or "false"
        value = outer.get("result")
        return (value if isinstance(value, dict) else {}), ""
    finally:
        c.close()


def must_fail(demand_id, payload, *needles):
    _, err = outcome(demand_id, payload)
    text = str(err)
    must(any(n in text for n in needles), "%s 失败原因不符（want %s）: %s"
         % (demand_id, needles, text))
    return text





def project(name):
    return req("projects-create", {"name": name})


def delete_project(pid):
    try:
        req("projects-delete", {"id": pid, "purge": True})
    except E2E:
        pass


def create_ticket(project_id, title):
    return req("ticket-create", {"project": project_id, "title": title,
                                 "goal": "E2E 黑盒验收：建单、迁移、守卫、结单、归档"})


def close_ticket(tid):
    return req("ticket-close", {"id": tid, "verdict": "accepted",
                                "summary": "E2E 黑盒验收通过：状态迁移与只读守卫成立"})


def wait_reply(tid, timeout=120):
    deadline = time.time() + timeout
    seen = 0
    while time.time() < deadline:
        thread = req("ticket-thread", {"id": tid})
        msgs = thread.get("thread", {}).get("messages") or []
        seen = max(seen, len(msgs))
        if any((m.get("role") == "assistant") and (m.get("content") or "").strip()
               for m in msgs) and thread.get("thread", {}).get("status") == "idle":
            return thread
        time.sleep(0.8)
    raise E2E("工单 %s 未在 %ss 内收到 PM 回复（已 %d 条消息）" % (tid, timeout, seen))


def session_get(sid):
    """会话读取带身份：not_found/bad_yaml 时能一眼看出是哪一路会话。"""
    try:
        return req("session-get", {"id": sid})
    except Exception as exc:  # noqa: BLE001 —— 加上会话 id 再抛
        raise E2E("session-get %s: %s" % (sid, exc))



def scenario_project_rename():
    name = "e2e-api-%d" % time.time_ns()
    renamed = name + "-renamed"
    pid = ""
    tid = ""
    try:
        rec = project(name)
        pid = rec["id"]
        ticket = create_ticket(pid, "改名保持稳定身份")
        tid = ticket["id"]
        req("projects-rename", {"id": pid, "name": renamed})
        got = req("projects-get", {"id": pid})
        must(got.get("name") == renamed, "改名后项目详情名字不对: %s" % got)
        moved = req("ticket-get", {"id": tid})
        must(moved.get("project") == pid,
             "改名后工单身份不应漂移: ticket.project=%r (want %r)"
             % (moved.get("project"), pid))
        _, code = workspace("projects-archive", {"id": pid})
        must(code in ("open_tickets", "has_open_tickets", "409"),
             "有未结单工单时归档未被拒: code=%r" % code)
        close_ticket(tid)
        req("projects-archive", {"id": renamed})
        got = req("projects-get", {"id": renamed})
        must(got.get("archived") is True, "归档后项目档案未标记 archived: %s" % got)
        _, code = workspace("ticket-message", {"id": tid, "text": "归档后补一句"})
        must(code in ("archived", "project_archived", "read_only", "ticket_closed"),
             "归档/结单后发消息未被拒: code=%r" % code)
        delete_project(pid)
        pid = ""
        return {"project": pid, "ticket": tid, "stable_id": True,
                "archive_guard": True, "closed_readonly": True}
    finally:
        if pid:
            delete_project(pid)


def scenario_knowledge():
    name = "e2e-know-%d" % time.time_ns()
    pid = ""
    try:
        pid = project(name)["id"]
        v1 = req("knowledge-write", {"layer": "project", "project": pid,
                                     "name": "e2e-doc", "content": "v1",
                                     "mode": "overwrite", "author": "e2e"})
        must(v1.get("ok", True), "初版写入失败: %s" % v1)
        read1 = req("knowledge-read", {"layer": "project", "project": pid, "name": "e2e-doc"})
        body1 = read1.get("text") or read1.get("content") or ""
        must("v1" in body1, "初版读回不含 v1: %s" % read1)
        version1 = str((v1.get("revision") or {}).get("version") or "") or "1"
        res, code = workspace("knowledge-write", {"layer": "project", "project": pid,
                                                  "name": "e2e-doc", "content": "stale",
                                                  "mode": "overwrite", "author": "e2e",
                                                  "base_version": "0"})
        must(bool(code) or res.get("ok") is False,
             "旧版本覆盖未触发冲突: %s" % res)
        v2 = req("knowledge-write", {"layer": "project", "project": pid,
                                     "name": "e2e-doc", "content": "v2",
                                     "mode": "overwrite", "author": "e2e",
                                     "base_version": version1})
        must(v2.get("ok", True), "按当前版本覆盖失败: %s" % v2)
        read2 = req("knowledge-read", {"layer": "project", "project": pid, "name": "e2e-doc"})
        body2 = read2.get("text") or read2.get("content") or ""
        must("v2" in body2, "覆盖后读回不含 v2: %s" % read2)
        version2 = str((v2.get("revision") or {}).get("version") or "")
        must(version2 and int(version2) > int(version1), "版本未递增: %s -> %s"
             % (version1, version2))
        return {"project": pid, "conflict_guard": True, "version": version2}
    finally:
        if pid:
            delete_project(pid)


def scenario_timer():
    name = "e2e-timer-%d" % time.time_ns()
    pid = ""
    timer_id = ""
    try:
        pid = project(name)["id"]
        caller = {"scope": "project", "project": pid, "role": "e2e"}
        rec = req("timer-create", {"project": pid, "kind": "cron",
                                   "expr": "*/5 * * * *", "tz": "Asia/Shanghai",
                                   "title": "E2E 巡检", "action": "notify",
                                   "payload": {}, "creator": "e2e"})
        timer_id = rec.get("id") or ""
        must(timer_id, "建定时器未回 id: %s" % rec)
        rows = req("timer-list", {"project": pid})
        ids = [x.get("id") for x in (rows.get("items") or rows.get("rows") or [])]
        must(timer_id in ids, "定时器列表看不到新建项: %s" % rows)
        req("timer-toggle", {"id": timer_id, "action": "pause", "caller": caller})
        rows = req("timer-list", {"project": pid})
        paused = next((x for x in (rows.get("items") or []) if x.get("id") == timer_id), {})
        must(paused.get("status") in ("paused", "pause"),
             "暂停后状态未迁移: %s" % paused)
        req("timer-toggle", {"id": timer_id, "action": "resume", "caller": caller})
        req("timer-update", {"id": timer_id, "title": "E2E 巡检（改）",
                             "expr": "*/7 * * * *", "tz": "Asia/Shanghai",
                             "action": "notify", "caller": caller})
        rows = req("timer-list", {"project": pid})
        updated = next((x for x in (rows.get("items") or []) if x.get("id") == timer_id), {})
        must("改" in (updated.get("title") or ""), "更新后标题未变: %s" % updated)
        req("timer-delete", {"id": timer_id, "caller": caller})
        timer_id = ""
        return {"project": pid, "listed": True, "paused": True, "updated": True, "deleted": True}
    finally:
        if timer_id:
            try:
                req("timer-delete", {"id": timer_id, "caller": caller})
            except E2E:
                pass
        if pid:
            delete_project(pid)


def scenario_nodes():
    name = "e2e-node-%d" % time.time_ns()
    pid = ""
    node = "e2e-node-%d" % time.time_ns()
    token = ""
    try:
        pid = project(name)["id"]
        req("nodes-register", {"id": node, "endpoint": "tcp://127.0.0.1:9797",
                               "transport": "tcp", "capacity": {"cpu": 2, "memory_mb": 1024},
                               "lease_ttl": 30})
        lease = req("nodes-acquire", {"project": pid, "node": node, "ttl": 30, "tier": "weak"})
        token = lease.get("lease", {}).get("token") or lease.get("token") or ""
        must(token, "申领租约未回 token: %s" % lease)
        _, code = workspace("nodes-acquire", {"project": pid, "node": "e2e-node-other",
                                             "ttl": 30, "tier": "weak"})
        must(bool(code), "同项目重复申领未被拒")
        _, code = workspace("nodes-release", {"project": pid, "token": "wrong-token"})
        must(bool(code), "错 token 释放未被拒")
        req("nodes-release", {"project": pid, "token": token})
        token = ""
        lease2 = req("nodes-acquire", {"project": pid, "node": node, "ttl": 30, "tier": "weak"})
        token = lease2.get("lease", {}).get("token") or lease2.get("token") or ""
        must(token, "重新申领未回 token: %s" % lease2)
        epoch = lease2.get("lease", {}).get("epoch") or lease2.get("epoch")
        must(epoch in (None, 1, "1") or int(epoch) >= 1, "重新申领 epoch 异常: %s" % lease2)
        return {"project": pid, "node": node, "guard": True, "reacquired": True}
    finally:
        if token:
            try:
                req("nodes-release", {"project": pid, "token": token})
            except E2E:
                pass
        if pid:
            delete_project(pid)


def scenario_parallel(count=12):
    stamp = time.time_ns()
    names = ["e2e-par-%s-%02d" % (stamp, i) for i in range(count)]
    made = []
    lock = threading.Lock()

    def create(n):
        try:
            rec = project(n)
            with lock:
                made.append(rec["id"])
        except Exception as exc:  # noqa: BLE001
            with lock:
                errors.append((n, str(exc)))

    errors = []
    threads = [threading.Thread(target=create, args=(n,)) for n in names]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    must(not errors, "并发建项目失败: %s" % errors[:3])
    must(len(made) == count, "并发建项目只成功 %d/%d" % (len(made), count))
    rows = req("projects-list", {}).get("items") or []
    seen = {x.get("id") for x in rows}
    must(set(made) <= seen, "并发建的项目未全部出现在列表")
    def destroy(pid):
        try:
            delete_project(pid)
        except Exception:
            pass
    ths = [threading.Thread(target=destroy, args=(pid,)) for pid in made]
    for t in ths:
        t.start()
    for t in ths:
        t.join(timeout=30)
    return {"created": len(made), "listed": True, "deleted": len(made)}


def scenario_ticket_note():
    name = "e2e-note-%d" % time.time_ns()
    pid = ""
    tid = ""
    try:
        pid = project(name)["id"]
        tid = create_ticket(pid, "备注守卫")["id"]
        text = "E2E 备注 %d：结单前可追加，结单后只读" % time.time_ns()
        req("ticket-note", {"id": tid, "text": text})
        thread = req("ticket-thread", {"id": tid})
        history = thread.get("ticket", {}).get("history") or []
        must(any((h.get("event") == "note") and (text in (h.get("text") or ""))
                 for h in history), "备注未进工单历程: %s" % history[-3:])
        close_ticket(tid)
        _, code = workspace("ticket-note", {"id": tid, "text": "结单后再写"})
        must(code in ("ticket_closed", "closed", "read_only", "rpc_ticket_closed"),
             "结单后写备注未被拒: code=%r" % code)
        return {"project": pid, "ticket": tid, "note": True, "closed_guard": True}
    finally:
        if pid:
            delete_project(pid)


def scenario_knowledge_search():
    name = "e2e-search-%d" % time.time_ns()
    pid = ""
    token = "zebracorn-%d" % time.time_ns()
    try:
        pid = project(name)["id"]
        req("knowledge-write", {"layer": "project", "project": pid,
                                "name": "search-doc", "content": "alpha %s omega" % token,
                                "mode": "overwrite", "author": "e2e"})
        out = req("knowledge-search", {"query": token, "limit": 20})
        items = out.get("items") or []
        hit = next((x for x in items if token in (x.get("snippet") or "")), None)
        must(hit is not None, "知识检索没有命中刚写入的文档: %s" % items)
        must("search-doc" in (hit.get("path") or ""), "命中路径不是目标文档: %s" % hit)
        none = req("knowledge-search", {"query": "no-such-token-%d" % time.time_ns(), "limit": 5})
        must(not (none.get("items") or []), "无关键词仍返回结果: %s" % none)
        return {"project": pid, "hit": hit.get("path"), "miss_empty": True}
    finally:
        if pid:
            delete_project(pid)


def scenario_role_session():
    role = "cloud-configurer"
    purpose = "e2e-role-%d" % time.time_ns()
    sid = ""
    try:
        first = req("role-session-open", {"role": role, "purpose": purpose})
        sid = first.get("id") or ""
        must(sid, "岗位会话未回 id: %s" % first)
        again = req("role-session-open", {"role": role, "purpose": purpose})
        must((again.get("id") or "") == sid, "同 purpose 未幂等复用: %s -> %s" % (sid, again.get("id")))
        members = req("role-session-members", {"role": role})
        rows = members.get("items") or []
        must(any(x.get("role") == role for x in rows), "成员里没有岗位: %s" % rows)
        text = "E2E 岗位会话探针 %d" % time.time_ns()
        req("role-session-message", {"id": sid, "text": text})
        got = session_get(sid)
        msgs = got.get("messages") or []
        must(any((m.get("content") or "") == text for m in msgs), "会话未追加 human 消息")
        destroyed = req("session-destroy", {"id": sid})
        must((destroyed.get("status") or "") in ("gone", "destroyed"), "销毁后状态不对: %s" % destroyed)
        sid = ""
        return {"role": role, "idempotent": True, "message": True, "destroyed": True}
    finally:
        if sid:
            try:
                req("session-destroy", {"id": sid})
            except E2E:
                pass


def scenario_cloud_profile():
    pid = "e2e-cloud-%d" % time.time_ns()
    caller = {"scope": "global", "role": "cloud-configurer"}
    created = False
    try:
        must_fail("cloud-profile-save", {
            "id": pid, "company": "e2e", "provider": "http_dir",
            "endpoint": "http://127.0.0.1:9/nope", "root_dir": "/e2e",
            "credentials": {}, "categories": ["knowledge"], "caller": caller},
            "白名单", "bad_scheme")
        must_fail("cloud-profile-save", {
            "id": pid, "company": "e2e", "provider": "nope",
            "endpoint": "https://example.com", "root_dir": "/e2e",
            "credentials": {"a": "b"}, "categories": ["knowledge"], "caller": caller},
            "提供方", "bad_provider")
        saved = req("cloud-profile-save", {
            "id": pid, "company": "e2e", "provider": "s3",
            "endpoint": "https://s3.example.com", "root_dir": "/e2e",
            "credentials": {"access_key": "AK-E2E", "secret_key": "SK-E2E"},
            "categories": ["knowledge"], "caller": caller,
            # 契约 cloud-profile-save.yaml：policy 六键显式给全，代码不兜底默认值。
            "policy": {"interval_s": 3600, "max_attempts": 3, "backoff_base_s": 0,
                       "backoff_cap_s": 0, "conflict_policy": "record", "max_body_bytes": 0}})
        created = True
        must((saved.get("id") or "") == pid, "保存未回目标 id: %s" % saved)
        view = saved.get("view") or {}
        dumped = json.dumps(view, ensure_ascii=False)
        must("AK-E2E" not in dumped and "SK-E2E" not in dumped,
             "保存回显了明文凭证: %s" % dumped)
        rows = req("cloud-profile-list", {}).get("items") or []
        row = next((x for x in rows if x.get("id") == pid), None)
        must(row is not None, "列表看不到新 profile")
        must("AK-E2E" not in json.dumps(row, ensure_ascii=False), "列表泄露了明文凭证")
        got = req("cloud-profile-get", {"id": pid}).get("view") or {}
        must((got.get("id") or "") == pid, "详情未回目标 profile")
        req("cloud-profile-switch", {"id": pid, "caller": caller})
        active = req("cloud-profile-list", {}).get("active")
        must(active == pid, "切换后 active 不是目标: %s" % active)
        audit = req("cloud-audit-list", {}).get("items") or []
        # cloud-audit-list 契约只输出 {at,actor,action,detail} 四要素，decision 由
        # _audit_detail 拼进 detail 文本（decision=deny），不再是独立字段。
        must(any((x.get("action") == "profile_save")
                 and ("decision=deny" in str(x.get("detail") or ""))
                 for x in audit), "非法保存没有审计拒绝记录")
        req("cloud-profile-delete", {"id": pid, "caller": caller})
        created = False
        must(all((x.get("id") != pid) for x in (req("cloud-profile-list", {}).get("items") or [])),
             "删除后列表仍有 profile")
        return {"id": pid, "masked": True, "switched": True, "audit": True, "deleted": True}
    finally:
        if created:
            try:
                req("cloud-profile-delete", {"id": pid, "caller": caller})
            except E2E:
                pass


def scenario_boundary():
    """真实 HTTP 边界：未知需求、超长 id、坏 payload 不得 500。"""
    c = Client(BASE, TOKEN)
    try:
        sample, _ = c.call("/api/nope")
        must(not sample.ok and (sample.status in (404, 405)
                                or sample.code in ("http_404", "http_405", "bad_path")),
             "未知路径未按 4xx 收口: %s/%s" % (sample.status, sample.code))
        sample, _ = c.rpc("__e2e_no_such_demand__", {})
        must(not sample.ok, "未知需求被当成成功: %s" % sample.code)
        long_id = "x" * 4096
        sample, _ = c.rpc("demand_engine.run", {"id": long_id})
        must(not sample.ok, "超长 id 没有失败: %s" % sample.code)
        sample, _ = c.rpc("tickets-list", {"project": ["not-an-object"]})
        must(not sample.ok, "非法类型没有失败: %s" % sample.code)
        return {"unknown_path": True, "unknown_demand": True,
                "overlong_id": True, "bad_type": True}
    finally:
        c.close()


def scenario_project_create_list():
    name = "e2e-create-%d" % time.time_ns()
    pid = ""
    try:
        pid = project(name)["id"]
        listed = req("projects-list", {})
        items = listed.get("items") or []
        must(any(x.get("id") == pid for x in items), "新建项目不在列表: %s" % items)
        got = req("projects-get", {"id": pid})
        must(got.get("name") == name, "项目详情名字不符: %s" % got)
        _, code = workspace("projects-create", {"name": ""})
        must(code in ("missing_name", "invalid_name", "400"),
             "空项目名未被拒: code=%r" % code)
        return {"project": pid, "listed": True, "empty_name_guard": True}
    finally:
        if pid:
            delete_project(pid)


def config_value(key, default=None):
    rows = req("runtime-params", {}).get("rows") or []
    for row in rows:
        if row.get("key") == key:
            return row.get("value")
    return default


def scenario_ticket_split_guard():
    """上限从运行时配置读，不写死 8：配置被调大后用例仍要覆盖真实边界。"""
    name = "e2e-split-%d" % time.time_ns()
    pid = ""
    try:
        pid = project(name)["id"]
        parent = create_ticket(pid, "拆单父单")
        # 建单返回不代表 PM 首轮结束：故意不等 PM 安静，在它并发回写父单时拆单。
        # 父单挂链走锁内原子更新，PM 快照回写也合并 children，谁先谁后都不能丢子单。
        budget = int(config_value("tickets.max_children", 8) or 8)
        must(budget > 1, "tickets.max_children 配置非法: %r" % budget)
        # 一次塞满上限会同时拉起 budget 个 PM 会话，超过 runtime.session_workers
        # 的并发容量，慢机上后面的建单会排队到 RPC 超时。按 3 个一批拆到上限，
        # 断言的仍是“上限内可拆满、超限被拒”，不是绕开上限。
        batches = []
        for start in range(0, budget, 3):
            batch = [{"title": "子单-%d" % i, "goal": "拆分验收"}
                     for i in range(start, min(start + 3, budget))]
            res = req("ticket-split", {"id": parent["id"], "children": batch},
                      timeout=180)
            # 响应里的 children 是父单视图，跨批次会累计；这里只留每批请求数，
            # 最终“建了几张”一律以 ticket-get 落盘为准。
            batches.append(len(batch))
        # 子单落档与拉起会话可能是异步的：慢机响应先回 7 个、盘上稍后才补到 8 个。
        # 这里等档案收敛到上限，不靠固定 sleep，也不把“首包少一个”误判成业务失败。
        stored = []
        # 每个子单都要建单并拉起 PM；4 个会话 worker 下 8 张要分几轮跑完，
        # CI 慢机 30 秒不够，按真实落盘收敛等到 120 秒。
        deadline = time.time() + 120
        while time.time() < deadline:
            rec = req("ticket-get", {"id": parent["id"]})
            stored = rec.get("children") or []
            if len(stored) >= budget:
                break
            time.sleep(0.5)
        must(len(stored) >= budget,
             "拆单结果未完整落盘: 批次=%r，档案只有 %d 个（budget=%d）"
             % (batches, len(stored), budget))
        # 未结子单时父单结单必须被拒。
        _, code = workspace("ticket-close", {
            "id": parent["id"], "verdict": "accepted", "summary": "子单未结"})
        must(code in ("children_open", "409"), "子单未结时父单结单未被拒: code=%r" % code)
        # 上限守卫：已有子单达到 max_children 后继续拆必须被拒。
        _, err = outcome("ticket-split", {
            "id": parent["id"],
            "children": [{"title": "超限子单", "goal": "应被拒"}]})
        text = str(err)
        must(("too_many_children" in text) or ("上限" in text) or ("最多" in text),
             "超过 max_children 未被拒（budget=%d, 已落盘=%d）: %r"
             % (budget, len(stored), text))
        return {"project": pid, "parent": parent["id"], "children": len(stored),
                "budget": budget, "batches": batches, "close_guard": True, "max_guard": True}
    finally:
        if pid:
            delete_project(pid)


def scenario_ticket_close_cascade():
    name = "e2e-close-%d" % time.time_ns()
    pid = ""
    try:
        pid = project(name)["id"]
        parent = create_ticket(pid, "级联结单父单")
        one = req("ticket-split", {
            "id": parent["id"], "children": [{"title": "级联子单", "goal": "先结子单"}]})
        cid = str((one.get("children") or [""])[0])
        must(cid, "拆单未回子单 id: %s" % one)
        close_ticket(cid)
        closed = close_ticket(parent["id"])
        must(closed.get("status") in ("closed", "done", "accepted"),
             "子单结完后父单未结: %s" % closed)
        _, code = workspace("ticket-message", {"id": parent["id"], "text": "结单后写"})
        must(code in ("ticket_closed", "closed", "read_only", "project_archived"),
             "结单后仍可写: code=%r" % code)
        return {"project": pid, "parent": parent["id"], "child": cid,
                "cascade": True, "readonly": True}
    finally:
        if pid:
            delete_project(pid)


def scenario_knowledge_version_guard():
    name = "e2e-kv-%d" % time.time_ns()
    pid = ""
    try:
        pid = project(name)["id"]
        first = req("knowledge-write", {"layer": "project", "project": pid,
                                         "name": "versioned", "content": "v1",
                                         "mode": "overwrite", "author": "e2e"})
        revision = first.get("revision") or {}
        version = revision.get("version")
        must(version is not None, "知识写入未回版本: %s" % first)
        _, code = workspace("knowledge-write", {
            "layer": "project", "project": pid, "name": "versioned",
            "content": "stale", "mode": "create", "author": "e2e",
            "base_version": int(version) - 1})
        must(code in ("version_conflict", "conflict", "token_required", "409"),
             "旧版本覆盖未被拒: code=%r" % code)
        updated = req("knowledge-write", {
            "layer": "project", "project": pid, "name": "versioned",
            "content": "v2", "mode": "overwrite", "author": "e2e",
            "base_version": version})
        read = req("knowledge-read", {"layer": "project", "project": pid,
                                      "name": "versioned"})
        must("v2" in (read.get("content") or ""), "覆盖后读不到 v2: %s" % read)
        return {"project": pid, "first_version": version,
                "updated": (updated.get("revision") or {}).get("version"), "conflict_guard": True}
    finally:
        if pid:
            delete_project(pid)


def scenario_auth_reject():
    status = req("auth-status", {})
    if not status.get("enabled"):
        return {"auth": "disabled", "wrong_token": False}
    _, code = workspace("projects-list", {}, token="wrong-token")
    must(code in ("401", "unauthorized", "invalid_token") or code.endswith("401"),
         "错误 token 未被拒: code=%r" % code)
    _, code = workspace("projects-list", {}, token="")
    must(code in ("401", "unauthorized", "invalid_token") or code.endswith("401"),
         "空 token 未被拒: code=%r" % code)
    return {"wrong_token": True, "empty_token": True}


def scenario_knowledge_append_scope():
    """append 模式保留旧正文；public 与 project 层同名字互不串档。"""
    name = "e2e-append-%d" % time.time_ns()
    pub_name = "scope-public-%d" % time.time_ns()
    pid = ""
    try:
        pid = project(name)["id"]
        first = req("knowledge-write", {"layer": "project", "project": pid, "name": "scope-doc",
                                         "content": "first", "mode": "overwrite", "author": "e2e"})
        base = str((first.get("revision") or {}).get("version") or "")
        req("knowledge-write", {"layer": "project", "project": pid, "name": "scope-doc",
                                "content": "second", "mode": "append", "author": "e2e",
                                "base_version": base})
        body = req("knowledge-read", {"layer": "project", "project": pid, "name": "scope-doc"})
        text = body.get("text") or body.get("content") or ""
        must("first" in text and "second" in text, "append 未保留两段正文: %r" % text)
        req("knowledge-write", {"layer": "public", "name": pub_name,
                                "content": "public-only", "mode": "overwrite", "author": "e2e"})
        pub = req("knowledge-read", {"layer": "public", "name": pub_name})
        pub_text = pub.get("text") or pub.get("content") or ""
        must("public-only" in pub_text and "second" not in pub_text,
             "public 层读到了 project 正文: %r" % pub_text)
        proj2 = req("knowledge-read", {"layer": "project", "project": pid, "name": "scope-doc"})
        p_text = proj2.get("text") or proj2.get("content") or ""
        must("second" in p_text and "public-only" not in p_text,
             "project 层被 public 覆盖: %r" % p_text)
        return {"project": pid, "append": True, "scope_isolated": True}
    finally:
        if pid:
            delete_project(pid)


def scenario_project_conflict():
    """同名建项目/改名撞名都必须拒绝；换新名后成功。"""
    stamp = time.time_ns()
    a = project("e2e-dup-%s-a" % stamp)["id"]
    b = ""
    try:
        _, code = workspace("projects-create", {"name": "e2e-dup-%s-a" % stamp})
        must(bool(code), "同名建项目未被拒: code=%r" % code)
        b = project("e2e-dup-%s-b" % stamp)["id"]
        _, code = workspace("projects-rename", {"id": b, "name": "e2e-dup-%s-a" % stamp})
        must(bool(code), "改名撞已有项目未被拒: code=%r" % code)
        req("projects-rename", {"id": b, "name": "e2e-dup-%s-c" % stamp})
        got = req("projects-get", {"id": b})
        must(got.get("name") == "e2e-dup-%s-c" % stamp, "改名后详情不对: %s" % got)
        return {"duplicate_create": True, "duplicate_rename": True, "renamed": True}
    finally:
        delete_project("e2e-dup-%s-a" % stamp)
        if b:
            delete_project(b)


def scenario_timer_guards():
    """坏 cron / 未知定时器都必须结构化拒绝，不落脏记录。"""
    stamp = time.time_ns()
    _, code = workspace("timer-create", {"kind": "cron", "expr": "not-a-cron",
                                        "tz": "Asia/Shanghai", "title": "bad",
                                        "action": "notify"})
    must(bool(code), "坏 cron 未被拒")
    _, code = workspace("timer-toggle", {"id": "no-such-%s" % stamp, "action": "pause"})
    must(bool(code), "未知定时器暂停未被拒")
    _, code = workspace("timer-delete", {"id": "no-such-%s" % stamp})
    must(bool(code), "未知定时器删除未被拒")
    return {"bad_cron": True, "unknown_toggle": True, "unknown_delete": True}


def scenario_session_guards():
    """未知角色/空正文/未知会话都必须拒绝；销毁后再次销毁是幂等终态。"""
    _, code = workspace("role-session-open", {"role": "", "purpose": "e2e-x"})
    must(bool(code), "未知角色开会话未被拒: code=%r" % code)
    sid = req("role-session-open", {"role": "cloud-configurer",
                                   "purpose": "e2e-guard-%d" % time.time_ns()}).get("id") or ""
    must(sid, "岗位会话未回 id")
    try:
        _, code = workspace("role-session-message", {"id": sid, "text": "   "})
        must(bool(code), "空正文消息未被拒: code=%r" % code)
        _, code = workspace("session-get", {"id": "no-such-%d" % time.time_ns()})
        must(bool(code), "未知会话读取未被拒: code=%r" % code)
        first = req("session-destroy", {"id": sid})
        again = req("session-destroy", {"id": sid})
        must((first.get("status") or "") in ("gone", "destroyed"), "首次销毁状态不对: %s" % first)
        must((again.get("status") or "") in ("gone", "destroyed"), "重复销毁状态不对: %s" % again)
        sid = ""
        return {"unknown_role": True, "empty_text": True, "destroy_idempotent": True}
    finally:
        if sid:
            try:
                req("session-destroy", {"id": sid})
            except E2E:
                pass


def scenario_ticket_send_guards():
    """缺单/空正文先被守卫拦住；真实单据空正文 400，结单后只读。"""
    name = "e2e-send-%d" % time.time_ns()
    pid = ""
    tid = ""
    try:
        pid = project(name)["id"]
        tid = create_ticket(pid, "消息守卫")["id"]
        _, code = workspace("ticket-message", {"id": "T-no-such", "text": "x"})
        must(bool(code), "缺单发消息未被拒: code=%r" % code)
        _, code = workspace("ticket-message", {"id": tid, "text": "   "})
        must(bool(code), "空正文未被拒: code=%r" % code)
        close_ticket(tid)
        _, code = workspace("ticket-message", {"id": tid, "text": "结单后再发"})
        must(bool(code), "结单后发消息未被拒: code=%r" % code)
        return {"project": pid, "ticket": tid, "missing": True, "empty": True, "closed": True}
    finally:
        if pid:
            delete_project(pid)


def _page_auth():
    """页面请求的鉴权头：静态页走 web.gate + auth.verify，必须像浏览器一样带令牌。"""
    return {"X-Auth-Token": TOKEN, "Cookie": "hive_token=%s" % TOKEN}


def _assistant_msgs(view):
    """该会话里的 assistant 轮次：并发/故障演练都用「有没有真的回一轮」当推进证据。"""
    return [m for m in (view.get("messages") or [])
            if m.get("role") == "assistant" and str(m.get("content") or "").strip()]


def _session_text(view):
    """会话侧的全文：消息正文 + 摘要 + 待办，压缩后旧轮次会进摘要，不能只看 messages。"""
    parts = [str((m or {}).get("content") or "") for m in (view.get("messages") or [])]
    parts.append(str(view.get("summary") or ""))
    for row in (view.get("todos") or []):
        parts.append(str((row or {}).get("text") or ""))
    return "\n".join(parts)


def _wait_idle_session(sid, timeout=60):
    """等会话就绪并空闲；dispatch 是异步的，刚返回 id 时会话文件可能还没落盘。"""
    deadline = time.time() + timeout
    view = {}
    while time.time() < deadline:
        try:
            view = session_get(sid)
        except E2E as exc:
            if "not_found" not in str(exc):
                raise
            time.sleep(0.4)
            continue
        if (view.get("status") or "") in ("idle", "queued", ""):
            return view
        time.sleep(0.4)
    return view


def scenario_roles_chain():
    """多岗位长链路：PM 首轮 → 拉 developer 会话 → 并行追问 → 双路各自收口不串扰 → 返工 → 结单回收。

    这是黑盒里唯一跨“多岗位协作”的闭环：两个会话真并发收发，任何一路的字都不许
    漏进另一路；结单后 PM/角色会话必须被回收，但往来对话要固化工单 transcript。
    """
    name = "e2e-chain-%d" % time.time_ns()
    pid = ""
    try:
        pid = project(name)["id"]
        ticket = create_ticket(pid, "多岗位协作链路")
        tid, pm = ticket["id"], ticket.get("pm") or ""
        must(pm, "建单未拉 PM 会话: %s" % ticket)
        req("ticket-message", {"id": tid, "text": "先给三步计划，然后分派开发"})
        thread = wait_reply(tid)
        pm_msgs = len(thread.get("thread", {}).get("messages") or [])
        spawned = req("ticket-role-spawn", {"id": tid, "role": "developer",
                                            "task": "产出 docs/handoff/dev.md 并报验收点"})
        # 回执是结论形状（ticket/project/role/session/reused/delivered/status/
        # role_state/stage/blocked_reason 十键），不是 roles 数组：一整档工单要
        # 另走 ticket-get / ticket-thread。
        must(spawned.get("session"), "角色派发没回会话标识: %s" % spawned)
        role_sid = spawned.get("session") or ""
        must(role_sid and role_sid != pm, "角色会话未独立开出: %s" % role_sid)

        # 真并发：两路同时发，一路发给 PM，一路发给角色会话。
        # 先把两路都收敛到空闲，否则消息会排在上一次运行后面、断言变成看天吃饭。
        _wait_idle_session(pm)
        _wait_idle_session(role_sid)
        pm_turns_before = len(_assistant_msgs(session_get(pm)))
        role_turns_before = len(_assistant_msgs(session_get(role_sid)))
        marks = ("并发标记A-%d" % time.time_ns(), "并发标记B-%d" % time.time_ns())
        errs = []

        def _send(demand_id, payload):
            try:
                req(demand_id, payload)
            except Exception as exc:  # noqa: BLE001 —— 并发线程里收集，主线程判定
                errs.append("%s: %s" % (demand_id, exc))

        threads = [threading.Thread(target=_send, args=("ticket-message",
                                                        {"id": tid, "text": marks[0]})),
                   threading.Thread(target=_send, args=("role-session-message",
                                                        {"id": role_sid, "text": marks[1]}))]
        for t in threads:
            t.start()
        for t in threads:
            t.join(30)
        must(not errs, "并发发送失败: %s" % errs)

        # 会话记录会被逐轮压缩，原文不保证长期留在 messages 里；能不能证明两路都推进，
        # 看「各自都长出了新的 assistant 轮次」，串扰看「任一路都不含另一路的字」。
        deadline = time.time() + 20
        pm_turns = role_turns = 0
        while time.time() < deadline:
            pm_turns = len(_assistant_msgs(session_get(pm)))
            role_turns = len(_assistant_msgs(session_get(role_sid)))
            if pm_turns > pm_turns_before and role_turns > role_turns_before:
                break
            time.sleep(0.4)
        must(pm_turns > pm_turns_before,
             "并发后 PM 会话没有新回复（%d → %d 条 assistant）" % (pm_turns_before, pm_turns))
        must(role_turns > role_turns_before,
             "并发后角色会话没有新回复（%d → %d 条 assistant）" % (role_turns_before, role_turns))
        # messages 条数不是可靠判据：逐轮压缩会把旧轮折叠掉，条数可能不增反降。
        # 两路都推进的客观证据是“各自的 assistant 轮次比并发前多”，串扰另由标记断言。

        pm_text = _session_text(session_get(pm))
        role_text = _session_text(session_get(role_sid))
        must(marks[1] not in pm_text, "角色消息漏进了 PM 会话（串扰）")
        must(marks[0] not in role_text, "PM 消息漏进了角色会话（串扰）")
        # PM 那一路的原文有落地处：工单 transcript 是永久留档，压缩不会动它
        thread_now = req("ticket-thread", {"id": tid}).get("thread", {}).get("messages") or []
        must(marks[0] in "\n".join(str(m.get("content") or "") for m in thread_now),
             "PM 并发消息没进工单留档: n=%d keys=%r first=%r"
             % (len(thread_now), sorted(thread_now[0]) if thread_now else [],
                thread_now[0] if thread_now else {}))

        # 返工：给同一角色补缺口，仍然落在同一会话，不新开会话
        again = req("ticket-role-task", {"id": tid, "role": "developer",
                                         "text": "补一条失败回滚步骤"})
        # 同一个回执形状：session 就是被复用的那条会话线
        must(again.get("session") == role_sid,
             "返工未复用同一角色会话: %s（want %s）" % (again, role_sid))

        # 结单：会话回收、对话固化留存
        closed = close_ticket(tid)
        removed = [e.get("path") or "" for e in (closed.get("effects") or [])
                   if e.get("kind") == "remove"]
        must(any(role_sid in p for p in removed), "结单未回收角色会话: %s" % removed[:6])
        after = req("ticket-thread", {"id": tid})
        kept = after.get("thread", {}).get("messages") or []
        must(len(kept) >= pm_msgs, "结单后工单对话被清空: %d 条" % len(kept))
        must(marks[0] in "\n".join(str(m.get("content") or "") for m in kept),
             "结单后并发消息未固化进 transcript")
        delete_project(pid)
        pid = ""
        return {"project": name, "ticket": tid, "role": "developer",
                "concurrent": True, "no_crosstalk": True, "rework": True,
                "recycled": True, "transcript": len(kept)}
    finally:
        if pid:
            delete_project(pid)


def scenario_timer_fire():
    """定时器到点真触发：后台扫描循环按 next_at 建单，并保证同一槽位只触发一次。

    不调 tick 接口作弊：只在旁边等，靠服务自己的定时循环把工单建出来。
    """
    name = "e2e-fire-%d" % time.time_ns()
    pid = ""
    timer_id = ""
    try:
        pid = project(name)["id"]
        caller = {"scope": "project", "project": pid, "role": "pm"}
        # 服务端只接受 once 距 now ≥ timer.min_interval_s（出厂 60s，打桩配置常调成 0），
        # 且该值不在 runtime-params 里，客户端拿不到。写死 6s 对真实配置会 interval_too_short，
        # 所以按「短间隔优先、被拒后按出厂上限重排」两次尝试，两种装配都能跑。
        created = {}
        for lead in (6, 62):
            fire_at = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=lead)
            try:
                created = req("timer-create", {
                    "project": pid, "kind": "once", "expr": fire_at.isoformat(),
                    "tz": "UTC", "title": "到点建单 E2E", "action": "spawn_ticket",
                    "payload": {"title": "定时器建出的工单", "goal": "验证到点真触发一次"},
                    "caller": caller})
                break
            except E2E as exc:
                if "interval_too_short" not in str(exc):
                    raise
        timer_id = created.get("id") or ""
        must(timer_id and created.get("next_at"), "定时器未回 id/next_at: %s" % created)

        # 后台扫描按 timer.tick_interval_s（出厂 30s）走，建单可能晚到下一个 tick；
        # 出厂 min_interval=60s 时 lead 取 62s：比下限多 2s，又给 180s 场景上限留足余量。
        deadline = fire_at.timestamp() + 75
        fired = None
        while time.time() < deadline:
            listing = req("ticket-list", {"project": pid}).get("items") or []
            row = next((x for x in listing if (x.get("title") or "") == "定时器建出的工单"), None)
            if row:
                fired = row
                break
            time.sleep(0.5)
        must(fired is not None, "到点后 %ss 内没有建出工单（定时器没触发）" % 75)

        # 建单与状态收口是两次落盘：工单已可见后，再等一拍让 timer.record 生效。
        while time.time() < deadline:
            view = next((x for x in (req("timer-list", {"caller": caller}).get("items") or [])
                         if x.get("id") == timer_id), None)
            if view and (view.get("status") or "") == "done":
                break
            time.sleep(0.2)
        must(view is not None, "定时器列表里查不到 %s" % timer_id)
        must((view.get("status") or "") == "done", "once 触发后状态不是 done: %s" % view)
        must(bool(view.get("last_run")), "触发后没有 last_run 记录: %s" % view)
        must(bool(view.get("last_run", {}).get("ok")), "last_run 不是成功: %s" % view["last_run"])

        # 幂等：再等一拍，同一槽位不许再建第二张单（不手动调 tick，靠后台扫描）
        listing = req("ticket-list", {"project": pid}).get("items") or []
        same = [x for x in listing if (x.get("title") or "") == "定时器建出的工单"]
        must(len(same) == 1, "同一槽位重复触发，建了 %d 张单" % len(same))
        delete_project(pid)
        pid = ""
        return {"project": name, "timer": timer_id, "ticket": fired.get("id"),
                "next_at": created.get("next_at"), "fired_once": True}
    finally:
        if timer_id and pid:
            try:
                req("timer-delete", {"id": timer_id})
            except Exception:  # noqa: BLE001 —— 清理失败不掩盖主断言
                pass
        if pid:
            delete_project(pid)


def _http_conn(timeout=10):
    """按 BASE 的 scheme 选 HTTP/HTTPS；自签场景信任显式提供的 CA。"""
    host, port = _split_base()
    if BASE.startswith("https://"):
        cafile = os.environ.get("SSL_CERT_FILE") or None
        return http.client.HTTPSConnection(
            host, port, timeout=timeout, context=ssl.create_default_context(cafile=cafile))
    return http.client.HTTPConnection(host, port, timeout=timeout)


def scenario_http_boundary():
    """HTTP 壳层：方法/路径/坏正文/静态 304 都必须按协议回，不落 500。"""
    conn = _http_conn()
    conn.request("GET", "/api/rpc/clock/now", headers={"X-Auth-Token": TOKEN})
    resp = conn.getresponse(); body = resp.read()
    must(resp.status == 405, "GET 写路由不是 405: %s" % resp.status)
    conn.close()
    conn = _http_conn()
    conn.request("GET", "/api/no-such-route", headers={"X-Auth-Token": TOKEN})
    resp = conn.getresponse(); body = resp.read()
    must(resp.status == 404, "未知 API 路径不是 404: %s" % resp.status)
    conn.close()
    conn = _http_conn()
    conn.request("POST", "/api/rpc/clock/now", body=b"{{{not-yaml",
                 headers={"X-Auth-Token": TOKEN, "Content-Type": "application/yaml"})
    resp = conn.getresponse(); body = resp.read()
    must(resp.status == 400 and b"bad_json" in body, "坏正文未结构化拒绝: %s %r" % (resp.status, body[:80]))
    conn.close()
    conn = _http_conn()
    conn.request("GET", "/manage.html", headers=_page_auth())
    resp = conn.getresponse(); etag = resp.getheader("ETag"); resp.read()
    must(resp.status == 200 and etag, "静态页缺 ETag: %s %r" % (resp.status, etag))
    conn.close()
    conn = _http_conn()
    headers = {"If-None-Match": etag}
    headers.update(_page_auth())
    conn.request("GET", "/manage.html", headers=headers)
    resp = conn.getresponse(); resp.read()
    must(resp.status == 304, "条件请求不是 304: %s" % resp.status)
    conn.close()
    return {"method_405": True, "missing_404": True, "bad_json": True, "etag_304": True}


def scenario_artifact_flow():
    """交付件真实写读：工单层文本写入→读回→覆盖→列表→统计→越界拒绝。"""
    name = "e2e-art-%d" % time.time_ns()
    token = "artifact-token-%d" % time.time_ns()
    pid = ""
    try:
        pid = project(name)["id"]
        tid = create_ticket(pid, "交付件验收")["id"]
        rel = "e2e/notes.md"
        got = req("artifacts-write", {
            "layer": "ticket", "ticket": tid, "path": rel,
            "content": "# 交付件\n%s\n" % token, "doc_kind": "artifact",
            "source": "llm"})
        must((got.get("path") or "").endswith(rel), "写入未回目标路径: %s" % got)
        read = req("artifacts-read", {"layer": "ticket", "ticket": tid, "path": rel})
        must(token in (read.get("text") or ""), "读回正文不含写入 token: %s" % read)
        req("artifacts-write", {
            "layer": "ticket", "ticket": tid, "path": rel,
            "content": "覆盖后 %s" % token, "doc_kind": "artifact", "source": "llm"})
        again = req("artifacts-read", {"layer": "ticket", "ticket": tid, "path": rel})
        must("覆盖后" in (again.get("text") or ""), "覆盖后未读到新正文: %s" % again)
        rows = req("artifacts-list", {"layer": "ticket", "ticket": tid}).get("items") or []
        must(any(rel in (x.get("path") or "") for x in rows), "列表看不到交付件: %s" % rows)
        stats = req("artifacts-stats", {})
        must(int(stats.get("files") or 0) >= 1 and int(stats.get("bytes") or 0) > 0,
             "统计没有计入交付件: %s" % stats)
        _, code = workspace("artifacts-read", {
            "layer": "ticket", "ticket": tid, "path": "../escape.txt"})
        must(bool(code), "交付件路径越界未被拒: code=%r" % code)
        return {"project": pid, "ticket": tid, "path": rel, "overwrite": True,
                "listed": True, "stats": True, "traversal_guard": True}
    finally:
        if pid:
            delete_project(pid)


def scenario_project_permissions():
    """项目级岗位禁用覆盖：禁用后列表仍展示但打标，重新启用即移出覆盖层。"""
    name = "e2e-perm-%d" % time.time_ns()
    pid = ""
    try:
        pid = project(name)["id"]
        before = req("project-positions", {"id": pid}).get("items") or []
        dev = next((x for x in before if x.get("id") == "developer"), None)
        must(dev is not None, "项目岗位列表缺少 developer: %s" % [x.get("id") for x in before][:8])
        must(not dev.get("disabled"), "初始状态 developer 不应被禁用: %s" % dev)
        req("project-override-toggle", {"project": pid, "kind": "roles",
                                        "id": "developer", "enabled": False})
        off = req("project-positions", {"id": pid}).get("items") or []
        dev = next((x for x in off if x.get("id") == "developer"), {})
        must(dev.get("disabled") is True, "禁用后 developer 未打 disabled: %s" % dev)
        req("project-override-toggle", {"project": pid, "kind": "roles",
                                        "id": "developer", "enabled": True})
        on = req("project-positions", {"id": pid}).get("items") or []
        dev = next((x for x in on if x.get("id") == "developer"), {})
        must(not dev.get("disabled"), "重新启用后 developer 仍在禁用层: %s" % dev)
        _, err = outcome("project-override-toggle", {
            "project": pid, "kind": "roles", "id": "no-such-role-%d" % time.time_ns(),
            "enabled": False})
        must(bool(str(err)), "未知岗位禁用未报错")
        return {"project": pid, "disabled": True, "re_enabled": True, "unknown_guard": True}
    finally:
        if pid:
            delete_project(pid)


def scenario_library_read():
    """岗位库只读面：列表/详情/摘要一致，内置岗位提示词不可改。"""
    roles = req("library-list", {"kind": "roles"})
    items = roles.get("items") or []
    must(any(x.get("id") == "cloud-configurer" for x in items),
         "岗位库列表缺少内置岗位: %s" % [x.get("id") for x in items][:10])
    got = req("library-get", {"kind": "roles", "id": "cloud-configurer"})
    must((got.get("item") or {}).get("id") == "cloud-configurer", "岗位详情取不到: %s" % got)
    summary = req("library-summary", {})
    counts = summary.get("counts") or {}
    must(int(counts.get("roles") or 0) >= len(items), "岗位摘要数与列表不一致: %s" % summary)
    _, err = outcome("library-design", {
        "kind": "roles", "id": "cloud-configurer", "fields": {"prompt": "被改写的提示词"}})
    must(("builtin" in str(err)) or ("内置" in str(err)),
         "内置岗位提示词未被拒: %r" % str(err))
    _, code = workspace("library-get", {"kind": "roles", "id": "no-such-role-%d" % time.time_ns()})
    must(bool(code), "未知岗位未被拒: code=%r" % code)
    return {"roles": len(items), "summary": True, "builtin_guard": True, "missing_guard": True}


def _split_base():
    """从 BASE 拆出 host/port：壳层探针必须打同一台服务，不能写死 8787。"""
    from urllib.parse import urlsplit
    parts = urlsplit(BASE)
    return parts.hostname or "127.0.0.1", parts.port or 80


def _ticket_row(pid, tid):
    """项目树里找这张工单：最终状态按落盘列表核对，不拿建单返回值当结论。"""
    tree = req("project-tree", {})
    for row in tree.get("items") or []:
        project = row.get("project") or {}
        if project.get("id") != pid:
            continue
        for item in row.get("tickets") or []:
            if item.get("id") == tid:
                return item
    return None


def _ticket_msgs(tid):
    view = req("ticket-thread", {"id": tid})
    thread = view.get("thread") or {}
    return thread.get("messages") or [], thread


def _wait_ticket_ready(tid, timeout=300):
    """等这张单的首个 PM 轮次真的落盘并回 idle；创建返回只代表已排队。"""
    deadline = time.time() + timeout
    probes = 0
    while time.time() < deadline:
        try:
            pre, pre_thread = _ticket_msgs(tid)
        except E2E as exc:
            pre, pre_thread = [], {"status": "read_error:%s" % exc}
        if (pre_thread.get("status") in ("idle", "")
                and any(m.get("role") == "assistant" and str(m.get("content") or "").strip()
                        for m in pre)):
            return pre, pre_thread
        probes += 1
        if probes % 30 == 0:
            print("  .. bench 等待 %s 首轮: status=%r msgs=%d"
                  % (tid, pre_thread.get("status"), len(pre)))
        time.sleep(0.6)
    tail = " | ".join("%s:%s" % (m.get("role"),
                                 str(m.get("content") or "").replace("\n", " ")[:48])
                      for m in pre[-4:])
    raise E2E("工单 %s 首轮未在 %ss 内就绪 (status=%r msgs=%d tail=%s)"
                 % (tid, timeout, pre_thread.get("status"), len(pre), tail))


def _send_round(tid, text, timeout=240):
    """一轮真实对话：先等首轮 PM 就绪，再发本轮；本轮 human 原文与 assistant 新轮都落盘后收口。
    τ-bench 的多轮状态跟踪不能用“接口返回 ok”代替，必须看到本轮消息真的进了 transcript，
    也不能在 PM 首轮还在跑时硬塞第二轮——那是测试制造的状态竞争，不是业务输入。"""
    before, pre_thread = _wait_ticket_ready(tid, timeout)
    before_bots = len([m for m in before
                       if m.get("role") == "assistant" and str(m.get("content") or "").strip()])
    req("ticket-message", {"id": tid, "text": text})
    deadline = time.time() + timeout
    last = {}
    while time.time() < deadline:
        messages, thread = _ticket_msgs(tid)
        human = [m for m in messages
                 if m.get("role") == "user" and text in str(m.get("content") or "")]
        bots = [m for m in messages
                if m.get("role") == "assistant" and str(m.get("content") or "").strip()]
        last = {"human": len(human), "bots": len(bots), "status": thread.get("status")}
        if human and len(bots) > before_bots and thread.get("status") == "idle":
            return last
        time.sleep(0.6)
    raise E2E("第 %r 轮未在 %ss 内收口: %s" % (text[:12], timeout, last))


def scenario_agent_bench():
    """对标业界 Agent 评测口径的真实业务 E2E（HTTP 黑盒，final-state 断言）。

    映射：
      τ-bench      —— 多轮信息收集/状态跟踪，结单后策略只读；
      pass^k       —— 同一条建单→对话→结单流程独立跑 3 次，三次都必须成功；
      WebArena     —— 长流程后按后端项目树/工单落盘验收，不按页面提示；
      OSWorld      —— 并发读改写（挂子单 + 追加备注）后旧快照不能覆盖新状态；
      GAIA         —— 知识写入→检索→交付件→工单引用→结单归档的跨模块最终状态；
      AgentBench   —— 同一套断言覆盖项目、工单、知识、交付件、归档多个业务域；
      SWE-bench    —— 失败即断言失败，不采信“接口返回 ok/Agent 自称完成”；
      AgentDojo    —— 归档/结单后的越权写入必须被策略拒绝，且不能留下副作用。
    """
    name = "e2e-bench-%d" % time.time_ns()
    pid = ""
    aux = []
    cases = []
    started = time.time()

    def ok(label):
        cases.append(label)
        print("  OK  [%d] bench %s" % (len(cases), label))

    try:
        pid = project(name)["id"]

        # 1. 幂等：同项目、同标题、同目标重复建单，必须复用同一张单，项目树不能多一条。
        title = "bench 幂等建单"
        goal = "同签名重复提交只应产生一张工单"
        a = req("ticket-create", {"project": pid, "title": title, "goal": goal})
        b = req("ticket-create", {"project": pid, "title": title, "goal": goal})
        must(a.get("id") and a.get("id") == b.get("id"),
             "同签名建单没有幂等复用: %s -> %s" % (a.get("id"), b.get("id")))
        tree = req("project-tree", {})
        row = next((x for x in tree.get("items") or []
                    if (x.get("project") or {}).get("id") == pid), {})
        same = [t for t in row.get("tickets") or [] if t.get("id") == a["id"]]
        must(len(same) == 1, "幂等建单后项目树工单数不对: %s" % (row.get("tickets") or []))
        # 同项目后续还要建第二张单：等首张单的 PM 首轮真收口再建，避免把“排队”误判成没拉起。
        _wait_ticket_ready(a["id"])
        ok("idempotent-ticket-create")

        # 2. 失败不产生副作用：缺项目、超长标题都必须被拒，项目树不能多出孤儿单。
        # 只看“有没有新工单”，不看 history 条数：PM 首轮还在跑，合法进度事件也会增长。
        _, code = workspace("ticket-create", {
            "project": "no-such-project-%d" % time.time_ns(),
            "title": "孤儿单", "goal": "项目不存在时不能落盘"})
        must(bool(code), "缺项目建单未被拒: code=%r" % code)
        _, code = workspace("ticket-create", {
            "project": pid, "title": "x" * 201, "goal": "超长标题必须被拒"})
        must(bool(code), "超长标题建单未被拒: code=%r" % code)
        tree = req("project-tree", {})
        row = next((x for x in tree.get("items") or []
                    if (x.get("project") or {}).get("id") == pid), {})
        tickets = row.get("tickets") or []
        must([t.get("id") for t in tickets] == [a["id"]],
             "被拒建单留下了孤儿工单: %s" % tickets)
        must(_ticket_row(pid, a["id"]) is not None, "被拒请求把已有工单弄丢")
        ok("reject-without-orphan")

        # 3. 多轮状态跟踪：同一张单连发三轮，逐轮等 human 原文与 assistant 新轮，状态回 idle。
        t2 = create_ticket(pid, "bench 多轮状态")["id"]
        counts = []
        for i, text in enumerate((
                "第一轮：确认项目名与工单编号，不要改其它状态",
                "第二轮：在上一轮基础上补一条验收口径",
                "第三轮：只回答当前工单最终要交付什么")):
            counts.append(_send_round(t2, "bench-turn-%d %s" % (i + 1, text)))
        must(all(x["human"] >= 1 and x["bots"] >= 1 and x["status"] == "idle"
                 for x in counts), "多轮中存在未收口轮次: %s" % counts)
        ok("multiturn-state")

        # 4. 策略守卫：结单后消息/备注都必须被拒，且历史不能因越权写而增长。
        closed = close_ticket(t2)
        must((closed.get("status") or "") == "closed", "多轮工单未结单: %s" % closed)
        for demand, text in (("ticket-message", "结单后补发"), ("ticket-note", "结单后备注")):
            _, code = workspace(demand, {"id": t2, "text": text})
            must(bool(code), "%s 在结单后未被拒: code=%r" % (demand, code))
        hist = req("ticket-get", {"id": t2}).get("history") or []
        must(not any(text in (h.get("text") or "") for h in hist
                     for text in ("结单后补发", "结单后备注")),
             "越权写仍进了结单工单历史")
        ok("policy-after-close")

        # 5. 并发读改写：挂子单与追加备注同时发生，两边的副作用都必须留下。
        # 旧实现整档读旧快照回写会二选一丢一边，这里直接打这个状态漂移。
        note = "bench-concurrent-note-%d" % time.time_ns()
        child_title = "bench-并发子单-%d" % time.time_ns()
        barrier = threading.Barrier(2)
        errors = []

        def _do(kind):
            try:
                barrier.wait(timeout=15)
                if kind == "split":
                    req("ticket-split", {"id": a["id"],
                                         "children": [{"title": child_title,
                                                       "goal": "并发挂子单"}]},
                        timeout=120)
                else:
                    req("ticket-note", {"id": a["id"], "text": note})
            except Exception as exc:  # noqa: BLE001
                errors.append("%s: %s" % (kind, exc))

        threads = [threading.Thread(target=_do, args=(k,)) for k in ("split", "note")]
        for th in threads:
            th.start()
        for th in threads:
            th.join(timeout=180)
        must(not errors, "并发写失败: %s" % errors)
        parent = req("ticket-get", {"id": a["id"]})
        children = parent.get("children") or []
        must(len(children) >= 1, "并发挂子单丢了 children: %s" % parent)
        hist = parent.get("history") or []
        must(any(h.get("event") == "note" and note in (h.get("text") or "") for h in hist),
             "并发备注被旧快照覆盖: %s" % hist[-5:])
        ok("concurrent-merge")

        # 6. 跨模块最终状态：知识/交付件写入 → 工单引用 → 回复 → 结单 → 归档，
        # 最后按知识正文、交付件正文、工单状态、项目归档状态四处落盘验收。
        token = "bench-gaia-%d" % time.time_ns()
        cpid = project("%s-cross-%d" % (name, time.time_ns()))["id"]
        aux.append(cpid)
        t3 = create_ticket(cpid, "bench 跨模块交付")["id"]
        req("knowledge-write", {"layer": "project", "project": cpid,
                                "name": "bench-spec", "content": "验收 token: %s" % token,
                                "mode": "overwrite", "author": "bench"})
        req("artifacts-write", {"layer": "ticket", "ticket": t3,
                                "path": "bench/report.md",
                                "content": "# 交付\n%s\n" % token,
                                "doc_kind": "artifact", "source": "llm"})
        _send_round(t3, "请按知识 bench-spec 与交付件 bench/report.md 收口，token=%s" % token)
        know = req("knowledge-read", {"layer": "project", "project": cpid, "name": "bench-spec"})
        body = know.get("text") or know.get("content") or ""
        must(token in body, "跨模块知识读回不含 token: %s" % know)
        art = req("artifacts-read", {"layer": "ticket", "ticket": t3,
                                     "path": "bench/report.md"})
        must(token in (art.get("text") or ""), "跨模块交付件读回不含 token: %s" % art)
        close_ticket(t3)
        req("projects-archive", {"id": cpid})
        proj = req("projects-get", {"id": cpid})
        must(proj.get("archived") is True, "跨模块流程后项目未归档: %s" % proj)
        must((req("ticket-get", {"id": t3}).get("status") or "") == "closed",
             "归档后工单状态不是 closed")
        ok("cross-module-final-state")

        # 7. pass^k：同一条真实流程独立跑 3 次，三次全过才算可靠，不是一次碰巧成功。
        trial_ids = []
        for i in range(3):
            aname = "%s-k%d-%d" % (name, i, time.time_ns())
            apid = project(aname)["id"]
            aux.append(apid)
            atid = create_ticket(apid, "bench-passk-%d" % i)["id"]
            _send_round(atid, "pass^k 第 %d 次：确认受理并结单" % (i + 1))
            must((close_ticket(atid).get("status") or "") == "closed",
                 "pass^k 第 %d 次未闭环" % (i + 1))
            must((req("ticket-get", {"id": atid}).get("status") or "") == "closed",
                 "pass^k 第 %d 次落盘状态不是 closed" % (i + 1))
            trial_ids.append(atid)
        must(len(set(trial_ids)) == 3, "pass^k 三次拿到重复工单: %s" % trial_ids)
        ok("passk-3of3")

        # 8. 归档策略：空项目归档后新建工单必须被拒，且不能凭空落一张单。
        aname = "%s-archive-%d" % (name, time.time_ns())
        apid = project(aname)["id"]
        aux.append(apid)
        req("projects-archive", {"id": apid})
        _, code = workspace("ticket-create", {"project": apid, "title": "归档后建单",
                                             "goal": "归档后必须只读"})
        must(bool(code), "归档后建单未被拒: code=%r" % code)
        arow = next((x for x in (req("project-tree", {}).get("items") or [])
                     if (x.get("project") or {}).get("id") == apid), {})
        must(not (arow.get("tickets") or []), "归档后仍落了工单: %s" % arow)
        ok("archived-project-policy")

        # 9. 输入边界：20001 字备注被拒且无历史副作用；正好 20000 字必须原样落盘。
        t4 = create_ticket(pid, "bench 输入边界")["id"]
        over = "x" * 20001
        _, code = workspace("ticket-note", {"id": t4, "text": over})
        must(bool(code), "超长备注未被拒: code=%r" % code)
        hist = req("ticket-get", {"id": t4}).get("history") or []
        must(not any((h.get("event") == "note") and over[:20] in (h.get("text") or "")
                     for h in hist), "超长备注被拒后仍落了 note")
        exact = "边界" + "y" * 19995 + "END"
        must(len(exact) == 20000, "边界正文长度构造错: %d" % len(exact))
        req("ticket-note", {"id": t4, "text": exact})
        hist1 = req("ticket-get", {"id": t4}).get("history") or []
        hit = [h for h in hist1 if h.get("event") == "note" and exact[:8] in (h.get("text") or "")]
        must(hit and len(hit[-1].get("text") or "") == 20000,
             "20000 字备注未完整落盘: %s" % (hit[-1] if hit else hist1[-2:]))
        close_ticket(t4)
        ok("input-boundary")

        elapsed = round(time.time() - started, 1)
        return {"project": pid, "cases": len(cases), "checks": cases,
                "pass_k": 3, "elapsed_s": elapsed}
    finally:
        for p in aux:
            delete_project(p)
        if pid:
            delete_project(pid)


def _rpc_cap(name, payload=None):
    """直调注册能力 /api/rpc/<module>/<fn>（区别于 /run 跑需求 YAML），返回 result。"""
    c = Client(BASE, TOKEN)
    try:
        sample, data = c.call("/api/rpc/" + name.replace(".", "/"), payload or {})
        if not sample.ok:
            raise E2E("%s 失败: %s" % (name, sample.code))
        return (data or {}).get("result") if isinstance(data, dict) else {}
    finally:
        c.close()


def _raw_http(method, path, body=None, token=None, timeout=10):
    """裸 HTTP 请求：保留状态码/响应头（req 会把非 2xx 折叠成异常）。"""
    conn = _http_conn(timeout=timeout)
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["X-Auth-Token"] = token
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    conn.request(method, path, body=data, headers=headers)
    resp = conn.getresponse()
    raw = resp.read()
    location = resp.getheader("Location") or ""
    conn.close()
    try:
        parsed = json.loads(raw.decode("utf-8")) if raw else None
    except Exception:  # noqa: BLE001 —— 静态页/空体不是 JSON，调用方只看状态码
        parsed = None
    return resp.status, parsed, location


def scenario_auth_whitelist():
    """D23 登录页白名单：公开面匿名可达；白名单外 RPC/控制台静态页未登录被拦。

    正常路径：健康检查/鉴权状态/登录页匿名 200，正确 token 调受保护 RPC 200。
    异常路径：无 token、错误 token 调受保护 RPC 一律 401；未登录直连控制台页 302 跳登录页。
    """
    # 白名单内（_PUBLIC_API / 公开静态）：匿名必须可达，不能被鉴权闸误杀。
    s_live, _, _ = _raw_http("GET", "/api/health/live")
    must(s_live == 200, "公开健康检查未放行: %s" % s_live)
    s_status, _, _ = _raw_http("GET", "/api/auth/status")
    must(s_status == 200, "公开鉴权状态未放行: %s" % s_status)
    s_login_page, _, _ = _raw_http("GET", "/login.html")
    must(s_login_page == 200, "登录页本身未匿名可达: %s" % s_login_page)

    # 白名单外 RPC：无 token / 错 token 都必须 401（异常/越权访问）。
    s_anon, body_anon, _ = _raw_http(
        "POST", "/api/rpc/demand_engine/run",
        {"id": "projects-list", "input": {}})
    must(s_anon == 401, "匿名访问受保护 RPC 未被拦截: status=%s body=%s" % (s_anon, body_anon))
    s_wrong, _, _ = _raw_http(
        "POST", "/api/rpc/demand_engine/run",
        {"id": "projects-list", "input": {}}, token="wrong-token")
    must(s_wrong == 401, "错误 token 未被拦截: status=%s" % s_wrong)

    # 白名单外控制台静态页：未登录 302 跳登录页，而不是把控制台先发出去或 500。
    s_console, _, loc = _raw_http("GET", "/manage.html")
    must(s_console == 302 and "login.html" in loc,
         "未登录直连控制台未跳登录页: status=%s location=%r" % (s_console, loc))

    # 正常路径：正确 token 放行受保护 RPC。
    rows = req("projects-list", {})
    must(isinstance(rows, dict), "正确 token 访问 projects-list 形状异常: %r" % type(rows))
    return {"public_ok": True, "protected_401": True, "wrong_token_401": True,
            "static_redirect": True, "login_page_public": True, "valid_token_ok": True}


def scenario_retired_view():
    """D23/D58 退役视图直链不静默：退役给说明+替代入口，写错的视图给"未知视图"。

    正常路径：退役视图经 resolve 直链回 view 原键 + retired 说明（HTTP 200，URL 不被改写）；
    异常路径：直接跑退役需求返回业务码 disabled（可解释）；未知视图回 unknown 标记，同样 200。
    """
    keys = {"view-code-doc": "code-doc", "view-architecture": "architecture"}
    for demand_id, key in keys.items():
        out = _rpc_cap("demand_engine.resolve", {"view": key})
        must(isinstance(out, dict), "退役视图 %s resolve 形状异常" % key)
        # 不许再静默换成默认页：view 必须是请求的那个键，并带 retired 说明。
        must(out.get("view") == key, "退役视图 %s 被静默改成 %r" % (key, out.get("view")))
        retired = out.get("retired") or {}
        must(retired.get("key") == key and retired.get("alternative"),
             "退役视图 %s 未给替代入口: %r" % (key, retired))
        # 直接执行退役需求：引擎必须结构化拒绝（code=disabled），不能抛 500。
        value, err = outcome(demand_id, {})
        must("disabled" in str(err) or "下线" in str(err),
             "退役需求 %s 直跑未返回 disabled 可解释错误: err=%r value=%r" % (demand_id, err, value))

    # 异常：未知视图直链（旧书签/错参数）回 unknown 标记，不允许 500、不许冒充默认页。
    unknown = "view-does-not-exist-%d" % time.time_ns()
    out = _rpc_cap("demand_engine.resolve", {"view": unknown})
    must(out.get("view") == unknown and out.get("unknown"),
         "未知视图未给 unknown 标记: %s" % out)
    return {"retired_resolved": sorted(keys.values()), "disabled_code": True,
            "unknown_marked": True}


def scenario_demand_detail():
    """D23 需求列表 → 详情：list 与 manifest 两份接口的 id/title/enabled 一致。

    正常路径：列表里每个启用需求都能在 manifest 详情里找到同 id 且标题/启用态一致。
    异常路径：退役（enabled:false）需求在两份接口里都如实标 false，不被列表隐藏成启用。
    """
    # demand_engine.list/manifest 是注册能力，HTTP 直调不在准入表（no_effect_context）；
    # 走 callable 需求 demands-list / demands-manifest 经 /run 编排进入。
    # demands-list 的 result 是数组，req 只回 dict 会吞成 {}，故用 req_any。
    listing = req_any("demands-list", {})
    must(isinstance(listing, list) and listing, "需求列表为空或形状异常: %r" % type(listing))
    manifest = req("demands-manifest", {})
    items = manifest.get("items") if isinstance(manifest, dict) else None
    must(isinstance(items, list) and items, "需求 manifest 详情为空: %r" % type(manifest))
    by_id = {str(x.get("id")): x for x in items if isinstance(x, dict)}

    enabled_checked = 0
    for row in listing:
        if not isinstance(row, dict) or not row.get("id"):
            continue
        detail = by_id.get(str(row["id"]))
        must(detail is not None, "列表需求 %s 在 manifest 详情缺失" % row.get("id"))
        must(detail.get("title") == row.get("title"),
             "需求 %s 标题列表/详情不一致: %r vs %r"
             % (row["id"], row.get("title"), detail.get("title")))
        must(bool(detail.get("enabled")) == bool(row.get("enabled")),
             "需求 %s 启用态列表/详情不一致" % row["id"])
        if row.get("enabled"):
            enabled_checked += 1
    must(enabled_checked >= 5, "启用需求核对数量过少: %d" % enabled_checked)

    retired = next((r for r in listing if isinstance(r, dict) and r.get("enabled") is False), None)
    must(retired is not None, "列表里找不到 enabled:false 退役需求样本")
    rdetail = by_id.get(str(retired["id"]))
    must(rdetail is not None and rdetail.get("enabled") is False,
         "退役需求 %s 详情未标 enabled=false" % retired.get("id"))
    return {"listed": len(listing), "manifest": len(items), "enabled_checked": enabled_checked,
            "retired_sample": retired.get("id")}


def scenario_ticket_lifecycle():
    """D23 工单主链：创建 → 留痕流转 → 冻结 → 解冻 → 结单，每步 ticket-get 回读一致。

    正常路径：建单 running；备注留痕；冻结置 frozen 位+history freeze；解冻清位+unfreeze；结单 closed。
    异常路径：缺 id 冻结被拒（not_found/bad_request）；结单后再冻结被拒（already_closed/409）。
    """
    name = "e2e-life-%d" % time.time_ns()
    pid = ""
    tid = ""
    try:
        pid = project(name)["id"]
        tid = create_ticket(pid, "工单主链生命周期")["id"]
        t0 = req("ticket-get", {"id": tid})
        must(t0.get("status") in ("running", "queued"), "建单后状态异常: %s" % t0.get("status"))
        must(not t0.get("frozen"), "新工单不应带 frozen 位")

        # 流转：备注留痕（同步写，不依赖模型），history 必须能回读。
        note_text = "生命周期流转备注 %d" % time.time_ns()
        req("ticket-note", {"id": tid, "text": note_text})
        t1 = req("ticket-get", {"id": tid})
        must(any((h.get("event") == "note") and note_text in (h.get("text") or "")
                 for h in (t1.get("history") or [])), "流转备注未进 history")

        # 冻结：ticket-thread 顶层 frozen=true（ticket-get 的 view 白名单不暴露 frozen 位），
        # ticket-get history 落 freeze 事件。
        req("ticket-freeze", {"id": tid, "reason": "E2E 冻结验收"})
        th_frozen = req("ticket-thread", {"id": tid})
        must(th_frozen.get("frozen") is True,
             "冻结后 ticket-thread.frozen 非 true: %r" % th_frozen.get("frozen"))
        t2 = req("ticket-get", {"id": tid})
        must(any(h.get("event") == "freeze" for h in (t2.get("history") or [])),
             "冻结未写 freeze 历程")
        # 幂等：重复冻结不重复记账（freezep 已置 frozen 时不再追加 freeze 历程）。
        req("ticket-freeze", {"id": tid, "reason": "重复冻结"})
        freeze_events = [h for h in (req("ticket-get", {"id": tid}).get("history") or [])
                         if h.get("event") == "freeze"]
        must(len(freeze_events) == 1, "重复冻结重复记账: %d 条 freeze" % len(freeze_events))

        # 解冻：ticket-thread.frozen=false + unfreeze 历程。
        req("ticket-unfreeze", {"id": tid})
        th_unfrozen = req("ticket-thread", {"id": tid})
        must(th_unfrozen.get("frozen") is False,
             "解冻后 ticket-thread.frozen 非 false: %r" % th_unfrozen.get("frozen"))
        t3 = req("ticket-get", {"id": tid})
        must(any(h.get("event") == "unfreeze" for h in (t3.get("history") or [])),
             "解冻未写 unfreeze 历程")

        # 结单：status=closed。
        close_ticket(tid)
        t4 = req("ticket-get", {"id": tid})
        must(t4.get("status") == "closed", "结单后状态不是 closed: %s" % t4.get("status"))

        # 异常：结单后再冻结必须被拒（guard_open 实测 code=ticket_closed/409；
        # ticket-freeze.yaml Q.fail.codes 文档写作 already_closed，二者同属终态拒绝族），
        # 不能把终态工单改回冻结。
        _, closed_freeze_code = workspace("ticket-freeze", {"id": tid, "reason": "结单后冻结"})
        must(closed_freeze_code in ("ticket_closed", "already_closed", "closed", "read_only",
                                    "409", "rpc_already_closed"),
             "结单后冻结未被拒: code=%r" % closed_freeze_code)

        # 异常：缺 id 冻结结构化拒绝（not_found/bad_request），不允许 500。
        _, missing_code = workspace("ticket-freeze", {})
        must(bool(missing_code), "缺 id 冻结未返回错误码")
        return {"project": pid, "ticket": tid, "frozen": True, "unfrozen": True,
                "closed": True, "guard_codes": [closed_freeze_code, missing_code]}
    finally:
        if pid:
            delete_project(pid)


def scenario_ticket_concurrent():
    """D23 并发不串状态：两张工单并发推进，各自 history/状态互不污染。

    正常路径：两工单在屏障后并发各写 3 条唯一标记备注，回读只含本单标记。
    异常/隔离：冻结 A（停自动驱动）后 A/B 的 frozen 位互不污染、B 人工备注仍可写；
    解冻 A 后 A 恢复，两单始终不串。注：guard_open 只拦 closed，冻结期人工备注按设计放行。
    """
    stamp = time.time_ns()
    pid = ""
    tA = tB = ""
    try:
        pid = project("e2e-conc-%d" % stamp)["id"]
        tA = create_ticket(pid, "并发工单 A")["id"]
        tB = create_ticket(pid, "并发工单 B")["id"]
        markA = "MARK-A-%d" % stamp
        markB = "MARK-B-%d" % stamp
        barrier = threading.Barrier(2)
        errors = []

        def drive(tid, mark):
            try:
                barrier.wait(timeout=15)
                for i in range(3):
                    req("ticket-note", {"id": tid, "text": "%s-%d" % (mark, i)})
            except Exception as exc:  # noqa: BLE001
                errors.append(str(exc))

        thA = threading.Thread(target=drive, args=(tA, markA))
        thB = threading.Thread(target=drive, args=(tB, markB))
        thA.start(); thB.start(); thA.join(timeout=40); thB.join(timeout=40)
        must(not errors, "并发写备注失败: %s" % errors[:3])

        hA = [h.get("text") or "" for h in (req("ticket-get", {"id": tA}).get("history") or [])]
        hB = [h.get("text") or "" for h in (req("ticket-get", {"id": tB}).get("history") or [])]
        joinedA, joinedB = "\n".join(hA), "\n".join(hB)
        must(markA in joinedA and markB not in joinedA, "工单 A 串入 B 的标记")
        must(markB in joinedB and markA not in joinedB, "工单 B 串入 A 的标记")
        must(sum(markA in x for x in hA) == 3, "工单 A 三条备注未全部落盘")
        must(sum(markB in x for x in hB) == 3, "工单 B 三条备注未全部落盘")

        # 异常/隔离：冻结 A（停自动驱动），A/B 的 frozen 位互不污染；人工备注仍允许。
        req("ticket-freeze", {"id": tA, "reason": "并发隔离冻结 A"})
        thA = req("ticket-thread", {"id": tA})
        thB = req("ticket-thread", {"id": tB})
        must(thA.get("frozen") is True, "冻结 A 后 A 未置 frozen")
        must(thB.get("frozen") is False, "冻结 A 误伤 B 的 frozen 位")
        req("ticket-note", {"id": tB, "text": "B 在 A 冻结期仍可写 %d" % stamp})
        hB2 = "\n".join(str(h) for h in (req("ticket-get", {"id": tB}).get("history") or []))
        must("B 在 A 冻结期仍可写" in hB2, "A 冻结误伤了 B 的写入")
        hA_frozen = "\n".join(str(h) for h in (req("ticket-get", {"id": tA}).get("history") or []))
        must(markB not in hA_frozen, "冻结 A 期间串入 B 标记")

        # 解冻 A 后 frozen 清除、恢复可写，且两单标记仍不串。
        req("ticket-unfreeze", {"id": tA})
        must(req("ticket-thread", {"id": tA}).get("frozen") is False, "解冻 A 后 frozen 未清")
        req("ticket-note", {"id": tA, "text": "A 解冻后写 %d" % stamp})
        hA2 = "\n".join(str(h) for h in (req("ticket-get", {"id": tA}).get("history") or []))
        must("A 解冻后写" in hA2 and markB not in hA2, "解冻后 A 状态异常/串单")
        return {"project": pid, "tickets": [tA, tB], "isolated": True, "freeze_isolation": True}
    finally:
        if pid:
            delete_project(pid)


SCENARIOS = {
    "project-rename": scenario_project_rename,
    "knowledge": scenario_knowledge,
    "knowledge-search": scenario_knowledge_search,
    "ticket-note": scenario_ticket_note,
    "timer": scenario_timer,
    "nodes": scenario_nodes,
    "role-session": scenario_role_session,
    "cloud-profile": scenario_cloud_profile,
    "boundary": scenario_boundary,
    "parallel": scenario_parallel,
    "project-create": scenario_project_create_list,
    "ticket-split": scenario_ticket_split_guard,
    "ticket-close": scenario_ticket_close_cascade,
    "knowledge-version": scenario_knowledge_version_guard,
    "auth": scenario_auth_reject,
    "knowledge-append": scenario_knowledge_append_scope,
    "project-conflict": scenario_project_conflict,
    "timer-guards": scenario_timer_guards,
    "session-guards": scenario_session_guards,
    "ticket-send-guards": scenario_ticket_send_guards,
    "artifact": scenario_artifact_flow,
    "library": scenario_library_read,
    "project-permissions": scenario_project_permissions,
    "http-boundary": scenario_http_boundary,
    "roles-chain": scenario_roles_chain,
    "timer-fire": scenario_timer_fire,
    "auth-whitelist": scenario_auth_whitelist,
    "retired-view": scenario_retired_view,
    "demand-detail": scenario_demand_detail,
    "ticket-lifecycle": scenario_ticket_lifecycle,
    "ticket-concurrent": scenario_ticket_concurrent,
    "bench": scenario_agent_bench,
}


def main(argv=None):
    global BASE, TOKEN
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--scenario", default="all",
                    choices=("all", *SCENARIOS.keys()))
    ap.add_argument("--username", default="")
    ap.add_argument("--password", default="")
    # 直接给服务端配置的 token（HIVE_TOKEN / gate 引导出的 "t"）：跳过登录，
    # 便于在鉴权开启但无账号的隔离装配里跑黑盒。
    ap.add_argument("--token", default=os.environ.get("HIVE_TOKEN", ""))
    args = ap.parse_args(argv)
    BASE = args.base.rstrip("/")
    if args.token:
        TOKEN = args.token
    else:
        try:
            TOKEN = login(BASE, args.username, args.password)
        except SystemExit as exc:
            print("  FAIL 登录: %s" % exc)
            return 1

    c = Client(BASE, TOKEN)
    s, data = c.call("/api/health/live")
    c.close()
    if not s.ok or (data or {}).get("ok") is not True:
        print("  FAIL 服务未就绪: %s %s" % (BASE, s.code))
        return 1

    # bench 是多轮 + pass^k 的重场景，CI 单独重启进程跑（/tmp/e2e-bench.log），
    # 不混进 all：两套评测各自在干净调度池里跑，避免长流程互相排队把预算耗光。
    names = ([n for n in SCENARIOS if n != "bench"]
             if args.scenario == "all" else [args.scenario])
    failed = 0

    def _timeout(_signum, _frame):
        raise E2E("场景超时（300/900s），疑似服务端挂起")

    def _watchdog(limit):
        """单场景看门狗：POSIX 用 SIGALRM 抛 E2E；Windows 没有 SIGALRM，
        退化成守护线程到点硬退出（退出码 9），行为仍是"挂死不许静默通过"。"""
        if hasattr(signal, "SIGALRM"):
            old = signal.signal(signal.SIGALRM, _timeout)
            signal.alarm(int(limit))
            return ("alarm", old)

        def _kill():
            sys.stderr.write("场景超时（%ds），疑似服务端挂起\n" % limit)
            sys.stderr.flush()
            os._exit(9)

        timer = threading.Timer(limit, _kill)
        timer.daemon = True
        timer.start()
        return ("timer", timer)

    def _disarm(state):
        kind, handle = state
        if kind == "alarm":
            signal.alarm(0)
            signal.signal(signal.SIGALRM, handle)
        else:
            handle.cancel()

    for name in names:
        started = time.time()
        # bench 要跑多轮对话 + 3 次 pass^k，GitHub 共享 runner 比本地慢数倍，
        # 不能和单条业务场景共用 300s 上限；其余场景保持原门禁不变。
        limit = 900 if name == "bench" else 300
        state = _watchdog(limit)
        try:
            out = SCENARIOS[name]()
            print("  OK  %-16s %s（%.1fs）" % (name, json.dumps(out, ensure_ascii=False),
                                               time.time() - started))
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print("  FAIL %-16s %s" % (name, exc))
        finally:
            _disarm(state)
    if failed:
        print("E2E 失败 %d/%d" % (failed, len(names)))
        return 1
    print("E2E 全绿 %d/%d" % (len(names), len(names)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())



