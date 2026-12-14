"""Validate cloud profiles, check permissions, diff manifests, compute backoff and redact views.

This layer has no clock, disk or network access. Routes return effects for the demand runtime
to apply. empty_state supplies an empty ledger. Code embeds no business defaults or seed data.
"""
from __future__ import annotations

from . import _guard

# ---------------------------------------------------------------- 类别与提供方

# 同步类别 → 归属模块与扫描面。类别是同步策略单位，新增类别在此登记来源。
CATEGORY_SOURCES = {
    "session": {"module": "agent/sessions", "glob": "sessions/*.yaml"},
    "ticket": {"module": "agent/tickets", "glob": "projects/**/tickets/**/ticket.yaml"},
    "knowledge": {"module": "agent/knowledge", "glob": "**/*.md"},
    "artifact": {"module": "agent/artifacts", "glob": "**/*"},
    "log": {"module": "agent/logs", "glob": "**/*.txt"},
    "trace": {"module": "agent_common/trace", "glob": "trace/**/*.jsonl"},
}

PROVIDER_KINDS = ("s3", "webdav", "http_dir", "wiki", "rsync", "fake", "stub")

# 提供方落地状态：ready 表示适配层已按统一接口接通；pending 表示接缝在位、真实协议
# 未接线（签名/通道/命令包装见报告「真实落地差异」）；fake/stub 为内存测试接缝。
PROVIDER_META = {
    "s3": {"transport": "https-rest-s3v4", "status": "ready",
           "note": "sigv4_multipart_resume"},
    "webdav": {"transport": "http-webdav", "status": "ready",
               "note": "basic_digest_chunked"},
    "http_dir": {"transport": "http-dir", "status": "ready", "note": ""},
    "wiki": {"transport": "http-api", "status": "pending", "note": "wiki_api_adapter_pending"},
    "rsync": {"transport": "ssh-command", "status": "pending", "note": "exec_wrapper_pending"},
    "fake": {"transport": "in-memory", "status": "ready", "note": "test_seam"},
    "stub": {"transport": "in-memory", "status": "ready", "note": "test_seam"},
}

# 默认协议白名单仅 https；http 须由配置 cloud.schemes 显式放开。
SCHEME_WHITELIST = _guard.DEFAULT_SCHEMES

REDACTED = "<redacted>"

# 配置类动作：只有公共级（global）岗位/管理员可执行。
CONFIG_ACTIONS = frozenset({
    "profile_save", "profile_switch", "profile_delete",
    "connection_test", "probe_roundtrip", "sync_run",
})
# 只读动作：各作用域均可查看，但视图不带凭证。
READ_ACTIONS = frozenset({
    "providers", "profile_list", "profile_get", "status",
    "project_status", "audit_list", "sync_plan",
})


def empty_state():
    """空台账：profiles / active / manifests（上次推送清单）/ ledger / resume（断点续传）。"""
    return {"profiles": {}, "active": "", "manifests": {}, "ledger": {}, "resume": {}}


def build_entry(rel, category, module, source_path, size, digest, mtime,
                archived=False, algorithm="", checksum=""):
    """清单条目成形：sha256 + size + mtime 三件套齐备，供增量比对与断点续传。"""
    return {
        "rel": rel,
        "category": category,
        "module": module,
        "source_path": source_path,
        "size": int(size or 0),
        "digest": digest or "",
        "mtime": float(mtime or 0),
        "archived": bool(archived),
        "algorithm": algorithm or "",
        "checksum": checksum or "",
    }


# ---------------------------------------------------------------- 调用方与权限

def normalize_caller(payload):
    """会话/请求上下文 → 权限调用方；角色、项目、工单以传入上下文为准，模型参数不可改写。"""
    raw = payload.get("caller") or {}
    raw = raw if isinstance(raw, dict) else {}
    scope = raw.get("scope") or ("ticket" if raw.get("ticket") else "project")
    return {
        "scope": scope,
        "project": raw.get("project") or "",
        "ticket": raw.get("ticket") or "",
        "session": raw.get("session") or "",
        "role": raw.get("role") or "",
        "kind": raw.get("kind") or "",
    }


def authorize(caller, action):
    """权限判定：配置动作仅 global 作用域或管理员角色；只读动作放行。

    返回 ``{"ok": True}`` 或 ``{"ok": False, "code": ..., "reason": ...}``。
    """
    if action in READ_ACTIONS:
        return {"ok": True}
    if action not in CONFIG_ACTIONS:
        return {"ok": False, "code": "unknown_action", "reason": "action_not_recognized"}
    if caller.get("scope") == "global" or caller.get("role") == "admin":
        return {"ok": True}
    return {"ok": False, "code": "forbidden_scope",
            "reason": "project_or_ticket_scope_cannot_configure_provider"}


# ---------------------------------------------------------------- 端点与路径校验

def validate_profile(payload, cfg, require_credentials=True):
    """校验并规范化 profile。返回 ``{"ok", "errors", "profile"}``；errors 为代码列表。

    更新已存在 profile 时允许不带凭证：``require_credentials=False`` 跳过此项，
    由路由沿用旧密封凭证，避免“改端点必须重填密钥”。
    """
    errors = []
    provider = str(payload.get("provider") or "")
    if provider not in PROVIDER_KINDS:
        errors.append("bad_provider")

    company = str(payload.get("company") or "").strip()
    if not company:
        errors.append("bad_company")

    endpoint = str(payload.get("endpoint") or "")
    root_dir = str(payload.get("root_dir") or "").strip("/")
    guard = _guard.validate_endpoint(endpoint, cfg)
    errors.extend(guard["errors"])

    if root_dir:
        if sanitize_key(root_dir) is None:
            errors.append("bad_root_dir")
    else:
        root_dir = ""

    credentials = payload.get("credentials") or {}
    if require_credentials and (not isinstance(credentials, dict) or not credentials):
        errors.append("bad_credentials")

    categories = payload.get("categories") or []
    if not isinstance(categories, list) or not categories:
        errors.append("bad_categories")
    else:
        for cat in categories:
            if cat not in CATEGORY_SOURCES:
                errors.append("unknown_category")

    # 策略必须由调用方显式给全：需求没写默认值，代码就不许兜底（纯函数无默认数据）。
    # 缺一个键就整体拒绝，不许「缺了就按 3600/3/1/30/record/0 猜」——那是把需求没声明的
    # 策略写进了持久化 profile，事后没人能分清这是调用方的意思还是实现的臆测。
    policy_in = payload.get("policy")
    bad_policy = False
    policy = {}
    if not isinstance(policy_in, dict):
        bad_policy = True
        policy_in = {}
    for key in ("interval_s", "max_attempts", "backoff_base_s", "backoff_cap_s", "max_body_bytes"):
        val = policy_in.get(key)
        if isinstance(val, bool) or not isinstance(val, int) or val < 0:
            bad_policy = True
            continue
        policy[key] = val
    conflict = policy_in.get("conflict_policy")
    if not isinstance(conflict, str) or not conflict:
        bad_policy = True
    else:
        policy["conflict_policy"] = conflict
    if bad_policy:
        errors.append("bad_policy")
    if policy.get("conflict_policy") not in (None, "record", "skip", "overwrite"):
        errors.append("bad_conflict_policy")

    profile_id = str(payload.get("id") or "")
    profile = {
        "id": profile_id,
        "company": company,
        "provider": provider,
        "endpoint": endpoint,
        "root_dir": root_dir,
        "credential_ref": str(payload.get("credential_ref") or ""),
        "credentials": credentials,
        "categories": categories if isinstance(categories, list) else [],
        "policy": policy,
        "exclude_projects": payload.get("exclude_projects") or [],
        # 状态目录：按 profile 隔离清单/台账/断点续传状态，不跨公司混用。
        "state_dir": "cloud/profiles/" + profile_id,
    }
    return {"ok": not errors, "errors": errors, "profile": profile}


def is_hidden_rel(rel):
    """同步清单是否属于内部隐藏路径：任意一段以 ``.`` 开头即视为内部件。

    ``artifact/.locks/*.lock`` 这类运行时锁文件不是用户资料，不能推到云端；
    隐藏目录 / 文件统一在收集入口剔除，避免同步体积与远端清单被内部件污染。
    """
    parts = str(rel or "").replace("\\", "/").split("/")
    return any(part.startswith(".") and part not in (".", "..") for part in parts)


def sanitize_key(key):
    """远端对象键校验：委托给 _guard；返回规范化 posix 键或 None。"""
    return _guard.sanitize_key(key)


def validate_endpoint_path(path):
    """端点路径段校验：委托给 _guard.path_problems；返回错误码列表（空 = 通过）。"""
    return _guard.path_problems(path)


# ---------------------------------------------------------------- 清单差分

def diff_plan(local_entries, pushed_entries, remote_entries):
    """本地清单 × 上次推送清单 × 远端现状 → 推送计划。

    - ``to_push``：本地新增，或本地内容相对上次推送发生变化；
    - ``unchanged``：摘要与上次推送一致；
    - ``conflicts``：远端自上次推送后被改动（远端摘要 ≠ 上次推送摘要），不静默覆盖；
    - ``missing_remote``：上次推送的对象远端已不存在。
    """
    local = {e["rel"]: e for e in local_entries}
    pushed = {e["rel"]: e for e in pushed_entries}
    remote = {k: v for k, v in (remote_entries or {}).items()}

    to_push, unchanged, conflicts, missing_remote, to_delete = [], [], [], [], []
    for rel, entry in local.items():
        last = pushed.get(rel)
        rem = remote.get(rel)
        if last is None:
            # 本地清单无记录：远端已存在相同内容则幂等跳过，不重复推送。
            if rem and rem.get("digest") == entry["digest"]:
                unchanged.append({**entry, "remote_identical": True})
            else:
                to_push.append(entry)
            continue
        # 远端自上次推送后被外部改动：无论本地是否变化都记冲突，不静默覆盖。
        if rem and rem.get("digest") != last.get("digest"):
            conflicts.append({**entry, "remote_digest": rem.get("digest"),
                              "kind": "remote_modified"})
            continue
        if entry["digest"] == last["digest"]:
            unchanged.append(entry)
            continue
        to_push.append(entry)
    for rel in pushed:
        if rel not in local:
            if rel in remote:
                # 本地已删除、远端仍存在：删除传播到远端（需显式 prune 开关执行）。
                to_delete.append({"rel": rel,
                                  "remote_digest": remote[rel].get("digest")})
            else:
                missing_remote.append({"rel": rel})
    return {"to_push": to_push, "unchanged": unchanged,
            "conflicts": conflicts, "missing_remote": missing_remote,
            "to_delete": to_delete}


def backoff_delay(attempt, base_s, cap_s):
    """指数退避：第 attempt 次失败后的等待秒数；attempt 从 0 起。"""
    base = max(0, float(base_s or 0))
    cap = max(base, float(cap_s or base))
    return min(cap, base * (2 ** max(0, attempt)))


def backoff_jittered(attempt, base_s, cap_s, ratio=0.0, fraction=0.0):
    """指数退避 + 抖动：在指数值上叠加 ``ratio`` 比例内抖动，封顶 cap_s。

    ``fraction`` ∈ [0,1] 由调用方经 codec 随机接缝取入；本层不自持随机数。
    """
    base = backoff_delay(attempt, base_s, cap_s)
    cap = max(base, float(cap_s or base))
    if base <= 0:
        return 0.0
    fraction = min(1.0, max(0.0, float(fraction or 0.0)))
    delay = base + base * max(0.0, float(ratio or 0.0)) * fraction
    return min(cap, delay)


# ---------------------------------------------------------------- 视图成形

def mask_profile(profile):
    """脱敏视图：凭证值一律替换，密封串与明文都不进前端/日志。"""
    view = {k: v for k, v in profile.items() if k != "credentials"}
    view["credentials"] = {k: REDACTED for k in (profile.get("credentials") or {})}
    return view


# ---------------------------------------------------------------- 审计台账成形

# cloud-audit-list 需求 Q.act.post / Q.data.shape：出参每条严格 at/actor/action/detail。
# 成形函数只显式读取原始审计行（_audit 落盘键）重建新 dict；credentials / secret /
# password / token / access_key 等凭证类键从不被读取，结构性不可能进入出参
# （需求 L3「不含凭证」、expect.promise「条目不含凭证」），而非靠事后字符串替换。


def _audit_actor(entry):
    """谁：角色 + 授权作用域 + 会话标识拼成可读主体；缺失段跳过。"""
    parts = []
    role = str(entry.get("role") or "")
    scope = str(entry.get("caller_scope") or "")
    session = str(entry.get("caller_session") or "")
    if role:
        parts.append(role)
    if scope:
        parts.append("scope=" + scope)
    if session:
        parts.append("session=" + session)
    return " ".join(parts)


def _audit_detail(entry):
    """结果与原因：改了哪个对象（target）+ 决策（decision）+ 原因（reason）。"""
    parts = []
    target = str(entry.get("target_id") or "")
    decision = str(entry.get("decision") or "")
    reason = str(entry.get("reason") or "")
    if target:
        parts.append("target=" + target)
    if decision:
        parts.append("decision=" + decision)
    if reason:
        parts.append("reason=" + reason)
    return "; ".join(parts)


def shape_audit_entry(entry):
    """审计原始 json 行 → 需求声明的 ``{at, actor, action, detail}`` 四要素。

    纯函数：不读盘、不调时钟；非 dict 输入按空行归一（坏行由路由层解码失败跳过，
    能解码但缺字段的行仍成形为空串字段，保持台账条数不丢）。
    """
    if not isinstance(entry, dict):
        entry = {}
    return {
        "at": entry.get("at") if entry.get("at") is not None else "",
        "actor": _audit_actor(entry),
        "action": str(entry.get("action") or ""),
        "detail": _audit_detail(entry),
    }


def status_view(state):
    """全局同步状态：当前 profile 脱敏视图 + 最近一次运行摘要 + 待同步计数。

    出参契约（cloud-status Q.data.shape）固定三键 ``profile / last_run / pending``：
    ``pending`` 为当前生效 profile 的断点待传条数；active/configured/counts 等派生键
    不再外抛（生效 id 已并入 ``profile.id``，未配置时 ``profile=None``）。
    """
    active_id = state.get("active") or ""
    profile = (state.get("profiles") or {}).get(active_id)
    ledger = (state.get("ledger") or {}).get(active_id) or {}
    resume = (state.get("resume") or {}).get(active_id) or {}
    return {
        "profile": mask_profile(profile) if profile else None,
        "last_run": ledger,
        "pending": len(resume.get("pending") or []),
    }


def project_sync_view(state, project, exists):
    """项目只读视图：是否已纳入全局同步；不返回端点与凭证。

    ``exists`` 由路由层经项目注册表（store 只读 ``agent/projects``）核实后显式传入：
    空项目标识或注册表中不存在的项目一律返回 ``not_found`` 错误形状，绝不补默认项目、
    不伪造 ``included=true``（cloud-project-status what.inputs / what.errors）。
    """
    project = str(project or "").strip()
    if not project or not exists:
        return {"ok": False, "code": "not_found", "status": 404,
                "error": "project_not_found", "project": project}
    active_id = state.get("active") or ""
    profile = (state.get("profiles") or {}).get(active_id)
    if not profile:
        return {"project": project, "included": False, "reason": "no_active_profile"}
    excluded = set(profile.get("exclude_projects") or [])
    included = project not in excluded
    return {"project": project, "included": included,
            "reason": "" if included else "excluded_by_profile"}
