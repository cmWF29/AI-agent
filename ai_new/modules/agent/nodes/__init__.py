"""Coordinate node registration, heartbeats, capacity, load, leases, fencing and project assignments.

Nodes stores assignments by project ID in its own data directory,
leaving project records unchanged. Tickets, knowledge, artifacts and
logs remain in their respective modules. Nodes decides where work runs
without providing a shared database or filesystem. It returns write
effects for the demand runtime to persist through store routes.
"""
from __future__ import annotations

import threading
from copy import deepcopy

from .private import _pure, _patrol

_PATH = "registry.json"
# 并发写同一本台账时 CAS 会撞车：重试预算留足，进程内先排队（下面 _WRITE_LOCK），
# 跨进程冲突再靠重试收敛（🔴 实测：未排队的 32 并发 200 心跳只有 65~90 成功）。
_CAS_RETRIES = 16
# 进程内写闸：同一进程里多线程不必靠 CAS 互相撞，先排队再落盘。
_WRITE_LOCK = threading.RLock()


def _now(ctx):
    row = ctx.api.call("clock.now", {}, caller=None)
    return (row or {}).get("ts") or 0.0


_TIME_FIELDS = {
    "node": ("registered_at", "last_seen"),
    "lease": ("acquired_at", "expires_at", "released_at", "renewed_at"),
    "migration": ("migrated_at",),
    "backup": ("created_at", "last_backup_at"),
    "assignment": ("acquired_at", "expires_at"),
}
# 列表键 → 行类型：只读视图与写路由出参同口径，别一处转一处不转。
_PLURAL_FIELDS = {"nodes": "node", "assignments": "lease",
                  "backups": "backup", "migrations": "migration"}
# 单值返回里直接露在顶层的租约时间点（nodes.project_node）。
_TOP_TIME = ("expires_at", "acquired_at")


def _iso_value(ctx, value):
    """对外时间点统一成 +08:00 ISO；口径收在 clock.iso_value，别处不再各写一份。"""
    return ctx.clock.iso_value(value)


def _shape_time_fields(ctx, obj, fields):
    return ctx.clock.iso_fields(obj, fields)


def _shape_result(ctx, result):
    """只在出参边界成形时间字段；持久化状态与内部比较仍保留 epoch。

    写路由与只读视图（nodes/overview/assignments/backups/project_node）走同一个成形器：
    同一条租约在列表里是 ISO、在详情里是 epoch，就是两份真相。
    """
    if not isinstance(result, dict):
        return result
    result = dict(result)
    for key, fields in _TIME_FIELDS.items():
        if isinstance(result.get(key), dict):
            result[key] = _shape_time_fields(ctx, result[key], fields)
    for key, singular in _PLURAL_FIELDS.items():
        rows = result.get(key)
        if isinstance(rows, list):
            result[key] = [_shape_time_fields(ctx, row, _TIME_FIELDS[singular])
                           for row in rows]
    return _shape_time_fields(ctx, result, _TOP_TIME)


def _read_state(ctx):
    """读协调台账；每次路由都从 store 读，不持进程内全局副本。

    全局副本会在多进程/多请求之间丢更新；协调状态的唯一真相是持久化记录。
    """
    row = ctx.api.call("store.read", {"module": "agent/nodes", "path": _PATH},
                       caller=None)
    rec = row.get("value")
    state = _pure.empty_state()
    if isinstance(rec, dict):
        for key in state:
            if key in rec:
                state[key] = rec[key]
    return state


def _view_state(ctx):
    """只读视图也要按当前时间推一遍失联回收，展示口径与写入口径一致。"""
    state = _read_state(ctx)
    _pure.sweep_expired(state, _now(ctx))
    return state


def _mutate(ctx, apply, sweep=True):
    """串行化本进程内的台账写入，再进 CAS 循环。

    控制面是单进程多线程（每个请求一个线程），同进程内的并发写全靠 CAS 抢同一个
    registry.json：32 并发时大批请求互相撞车直到重试耗尽（🔴 实测：200 心跳只有
    65~90 条成功，其余 ``conflict_exhausted`` 502）。进程内先排一次队，CAS 就只用来
    挡跨进程（两个服务实例共享同一数据根）的写冲突，语义不变、失败面收窄。
    """
    with _WRITE_LOCK:
        return _mutate_locked(ctx, apply, sweep)


def _mutate_locked(ctx, apply, sweep):
    """在 CAS 循环里执行纯变更：读 → 失联回收 → 纯函数改 → 期望旧值提交。

    并发方只可能有一个把旧值换成新值；冲突方重读重算。超过重试上限显式报
    ``conflict_exhausted``，不把最后一次覆盖当成成功。写入口默认在变更前回收
    过期租约，避免租约过期后仍被旧节点续用；续租需要保留 ``lease_expired``
    分支时由调用方关闭预 sweep，由 renew 纯函数按需求顺序显式拒绝。
    """
    for _attempt in range(_CAS_RETRIES):
        before = _read_state(ctx)
        working = deepcopy(before)
        if sweep:
            _pure.sweep_expired(working, _now(ctx))
        result = apply(working)
        if working == before:
            return _shape_result(ctx, result)
        cas = ctx.api.call("store.cas", {
            "module": "agent/nodes", "path": _PATH,
            "expected": before, "create": True, "value": working}, caller=None)
        if cas.get("ok"):
            result = dict(result)
            result["effects"] = []
            return _shape_result(ctx, result)
        if not cas.get("conflict"):
            return {"ok": False, "code": cas.get("code") or "cas_error"}
    return {"ok": False, "code": "conflict_exhausted"}


def _node_secret(ctx):
    """节点推送通道共享密钥：只从配置 ``nodes.node_token`` 读。

    环境变量 ``AI_NEW_NODE_TOKEN`` 由 config 引导层载入配置，模块不自己碰环境；
    为空即本机开放态（与 server.auth 开放口径一致），对外部署必须在配置里设强密钥，
    代码里不写死任何默认密钥。
    """
    row = ctx.api.call("config.get", {"key": "nodes.node_token"}, caller=None)
    secret = row.get("value") if isinstance(row, dict) else None
    return str(secret or "")


def _auth_node(ctx, payload):
    """push 通道鉴权：通过返回 None，否则返回拒绝结果 dict（未登录/令牌不符）。"""
    secret = _node_secret(ctx)
    if not secret:
        return None
    if not _pure.token_matches((payload or {}).get("node_token"), secret):
        return {"ok": False, "code": "unauthorized", "reason": "bad_node_token"}
    return None


def setup(ctx):
    """装配入口：注册协调路由；不读全局副本，不产生外部效果。"""
    routes = [
        ("nodes.register", _route_register),
        ("nodes.heartbeat", _route_heartbeat),
        ("nodes.patrol_open", _patrol.open_job),
        ("nodes.patrol_control", _patrol.control),
        ("nodes.push_patrol", _route_push_patrol),
        ("nodes.push_register", _route_push_register),
        ("nodes.push_heartbeat", _route_push_heartbeat),
        ("nodes.acquire", _route_acquire),
        ("nodes.renew", _route_renew),
        ("nodes.release", _route_release),
        ("nodes.fence_check", _route_fence_check),
        ("nodes.nodes_view", _route_nodes_view),
        ("nodes.assignments", _route_assignments),
        ("nodes.overview", _route_overview),
        ("nodes.status", _route_status),
        ("nodes.project_node", _route_project_node),
        ("nodes.backups", _route_backups),
        ("nodes.backup_record", _route_backup_record),
        ("nodes.snapshot_plan", _route_snapshot_plan),
        ("nodes.verify_snapshot", _route_verify_snapshot),
        ("nodes.pick_node", _route_pick_node),
        ("nodes.reassign", _route_reassign),
        ("nodes.migrations", _route_migrations),
    ]
    for name, fn in routes:
        ctx.api.register(name, fn, module="nodes", internal=name in ("nodes.patrol_open", "nodes.patrol_control"))
    _register_tools(ctx)
    return True


def _msg(ctx):
    row = ctx.api.call("store.read", {"module": "agent/nodes", "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def _register_tools(ctx):
    """节点配置岗位的工具接线：只暴露登记、观测与租约申领，不暴露内部台账写。"""
    tools = ctx.tools if hasattr(ctx, "tools") else None
    if tools is None:
        return
    tpl = _msg(ctx)
    specs = [
        ("nodes_register", "nodes.register", "tool_nodes_register_desc", [
            {"name": "id", "type": "string", "required": True, "desc": "Unique node ID. Reuse it to refresh the record."},
            {"name": "endpoint", "type": "string", "required": True, "desc": "Service address, such as an HTTP URL or Unix socket path."},
            {"name": "transport", "type": "string", "desc": "Transport label, such as http, unix or direct."},
            {"name": "role", "type": "string", "desc": "Use entry for a control plane gateway or executor for a worker."},
            {"name": "public_exposed", "type": "boolean", "desc": "Whether the node is publicly reachable."},
            {"name": "capacity", "type": "object",
             "desc": "Reported resources such as cpu, memory_mb and disk_mb. Omitting this clears prior capacity."},
            {"name": "lease_ttl", "type": "number", "desc": "Heartbeat timeout and default lease duration in whole seconds."},
        ]),
        ("nodes_heartbeat", "nodes.heartbeat", "tool_nodes_heartbeat_desc", [
            {"name": "node", "type": "string", "required": True, "desc": "Registered node ID."},
            {"name": "load", "type": "object",
             "desc": 'Current load, e.g. {"running": 2} for two active jobs. Omitting this clears prior load.'},
        ]),
        ("nodes_view", "nodes.nodes_view", "tool_nodes_view_desc", []),
        ("nodes_project_node", "nodes.project_node", "tool_nodes_project_node_desc", [
            {"name": "project", "type": "string", "format": "scope-id", "required": True, "desc": "Project ID to look up."},
        ]),
        ("nodes_acquire", "nodes.acquire", "tool_nodes_acquire_desc", [
            {"name": "project", "type": "string", "format": "scope-id", "required": True, "desc": "Project ID for the lease."},
            {"name": "node", "type": "string", "required": True, "desc": "ID of a registered, live node."},
            {"name": "ttl", "type": "number", "desc": "Lease duration in whole seconds. Defaults to the node's lease_ttl."},
            {"name": "tier", "type": "string", "desc": "Label for a new lease, such as weak or strong. Renewal keeps the current tier."},
        ]),
        ("nodes_backups", "nodes.backups", "tool_nodes_backups_desc", []),
        ("nodes_migrations", "nodes.migrations", "tool_nodes_migrations_desc", []),
    ]
    for name, route, desc_key, params in specs:
        if tools.has(name):
            continue
        tools.register(name, tpl.get(desc_key) or "", params,
                       _tool_fn(route, brief=(name == "nodes_view")),
                       module="nodes", kinds=["role", "admin"], builtin=True)


def _tool_fn(route, brief=False):
    def fn(ctx, args, session=None):
        payload = dict(args or {})
        if brief:
            payload["brief"] = True
        return ctx.api.call(route, payload, caller=None)
    return fn


# ---------------------------------------------------------------- 协调路由

def _route_register(ctx, payload):
    return _mutate(ctx, lambda state: _pure.register(state, payload or {}, _now(ctx)))


def _route_heartbeat(ctx, payload):
    payload = payload or {}
    return _mutate(ctx, lambda state: _pure.heartbeat(
        state, payload.get("node"), payload.get("load"), _now(ctx)))


def _route_push_patrol(ctx, payload):
    if not _node_secret(ctx) or _auth_node(ctx, payload):
        return {"ok": False, "code": "unauthorized"}
    return _patrol.exchange(ctx, payload)


def _route_push_register(ctx, payload):
    """节点主动连云控面（出网）注册：先鉴权，再登记/幂等刷新。

    同 id 重复注册走 ``_pure.register`` 既有幂等口径：保留首次注册时间，只刷新
    endpoint/capacity/last_seen，不产生第二条节点记录。
    """
    payload = payload or {}
    denied = _auth_node(ctx, payload)
    if denied:
        return denied
    return _mutate(ctx, lambda state: {
        **_pure.register(state, payload, _now(ctx)),
        "channel": "push",
    })


def _route_push_heartbeat(ctx, payload):
    """push 通道心跳（租约续期信号）：鉴权后刷新负载与最后见活时间。"""
    payload = payload or {}
    denied = _auth_node(ctx, payload)
    if denied:
        return denied
    return _mutate(ctx, lambda state: {
        **_pure.heartbeat(state, payload.get("node"), payload.get("load"), _now(ctx)),
        "channel": "push",
    })


def _route_acquire(ctx, payload):
    payload = payload or {}
    return _mutate(ctx, lambda state: _pure.acquire(
        state, payload.get("project"), payload.get("node"), _now(ctx),
        ttl=payload.get("ttl"), tier=payload.get("tier")))


def _route_renew(ctx, payload):
    payload = payload or {}
    return _mutate(ctx, lambda state: _pure.renew(
        state, payload.get("project"), payload.get("token"), _now(ctx),
        checkpoint=payload.get("checkpoint"), ttl=payload.get("ttl")),
        sweep=False)


def _route_release(ctx, payload):
    payload = payload or {}
    return _mutate(ctx, lambda state: _pure.release(
        state, payload.get("project"), payload.get("token"), _now(ctx)))


def _route_fence_check(ctx, payload):
    payload = payload or {}
    return _pure.fence_check(
        _view_state(ctx), payload.get("project"), payload.get("token"),
        payload.get("epoch"), now=_now(ctx))


def _route_nodes_view(ctx, payload):
    payload = payload or {}
    rows = _pure.nodes_view(_view_state(ctx), _now(ctx), ttl=payload.get("ttl"))
    if payload.get("brief"):
        rows = [_pure.brief_node(row) for row in rows]
    return _shape_result(ctx, {"ok": True, "nodes": rows})


def _route_assignments(ctx, payload):
    return _shape_result(ctx, {"ok": True,
                               "assignments": _pure.assignments_view(_view_state(ctx))})


def _route_overview(ctx, payload):
    state = _view_state(ctx)
    now = _now(ctx)
    return _shape_result(ctx, {"ok": True, "nodes": _pure.nodes_view(state, now),
                               "assignments": _pure.assignments_view(state)})


def _route_status(ctx, payload):
    """运维页只读组合视图：节点状态（在线/假死/租约剩余）+ 归属 + 备份状态。"""
    payload = payload or {}
    state = _view_state(ctx)
    now = _now(ctx)
    return _shape_result(ctx, {"ok": True,
                               **_pure.status_view(state, now, ttl=payload.get("ttl"))})


def _route_project_node(ctx, payload):
    return _shape_result(ctx, {"ok": True, "assignment": _pure.project_node(
        _view_state(ctx), (payload or {}).get("project"))})


def _route_backups(ctx, payload):
    return _shape_result(ctx, {"ok": True, "backups": _pure.backups_view(_view_state(ctx))})


def _route_backup_record(ctx, payload):
    payload = payload or {}
    return _mutate(ctx, lambda state: {
        "ok": True,
        "backup": _pure.record_backup(state, payload.get("project"),
                                      payload.get("snapshot") or {}),
    })


def _route_snapshot_plan(ctx, payload):
    payload = payload or {}
    return _pure.plan_snapshot(payload.get("project"), payload.get("entries"), _now(ctx))


def _route_verify_snapshot(ctx, payload):
    payload = payload or {}
    return _pure.verify_manifest(payload.get("manifest") or {}, payload.get("digests") or {})


def _route_pick_node(ctx, payload):
    payload = payload or {}
    return {"ok": True, **_pure.pick_node(
        _view_state(ctx), payload.get("project"), _now(ctx), payload.get("policy"))}


def _route_reassign(ctx, payload):
    payload = payload or {}
    return _mutate(ctx, lambda state: _pure.reassign(
        state, payload.get("project"), _now(ctx),
        policy=payload.get("policy"), candidate=payload.get("candidate"),
        reason=payload.get("reason"), checkpoint=payload.get("checkpoint"),
        ttl=payload.get("ttl")))


def _route_migrations(ctx, payload):
    return _shape_result(ctx, {"ok": True, "migrations": _pure.migrations_view(_view_state(ctx))})
