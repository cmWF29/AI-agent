"""Compute roles and flows for the role library. Demands retrieve and persist records."""
from __future__ import annotations

from .private import _pure


def setup(ctx):
    pairs = [
        ("library.todo_stage", _pure.todo_stage),
        ("library.list", _pure.listp),
        ("library.get", _pure.getp),
        ("library.positions", _pure.positionsp),
        ("library.position", _pure.positionp),
        ("library.bind_tools", _pure.bind_tools),
        ("library.design", _pure.designp),
        ("library.summary", _pure.summaryp),
        ("library.role_prompt", _pure.promptp),
        ("library.check", _pure.checkp),
        ("library.review", _pure.reviewp),
        ("library.prompt_blocks", _pure.prompt_blocks),
        ("library.stage_contract", _pure.stage_contractp),
        ("library.stage_transition", _pure.stage_transitionp),
        ("library.stage_forbidden", _pure.stage_forbiddenp),
        ("library.git_status_entries", _pure.git_status_entries),
        ("library.workspace_changes", _pure.workspace_changes),
        ("library.git_branch", _pure.git_branch),
        ("library.git_hash_paths", _pure.git_hash_paths),
        ("library.git_fingerprints", _pure.git_fingerprints),
        ("library.stage_tools", _pure.stage_toolsp),
        ("library.flow_context", _pure.flow_contextp),
        ("library.stage_block", _pure.stage_blockp),
        ("library.stage_gaps", _pure.stage_gapsp),
        ("library.stage_conditions", _pure.stage_conditionsp),
        ("library.stage_apply_overrides", _pure.stage_apply_overridesp),
        ("library.stage_refs", _pure.stage_refsp),
        ("library.kind_file", _pure.kind_file),
        ("library.prompt_path", _pure.prompt_path),
        ("library.prompt_fold", _pure.prompt_fold),
        ("library.save_record", _pure.save_record),
        ("library.skills_list", _pure.skills_listp),
        ("library.disabled_skills", _pure.disabled_p),
        ("library.skill_status", _pure.skill_statusp),
        ("library.skill_uninstall", _pure.skill_uninstallp),
    ]
    # 时间分层：skills_list 是只读视图，出参 created/updated 转 ISO；
    # skill_status 是写路径，updated 落盘保持 epoch，不在此转换。
    hooks = {
        "library.skills_list": (None, _normalize_skills_list),
    }
    for name, fn in pairs:
        pre, post = hooks.get(name, (_identity_pre, None))
        ctx.api.register(name, _as_handler(fn, pre or _identity_pre, post),
                         module="library")
    # PM 的提示词治理权：读提示词、追加/替换提示词规则；只放行 PM，不碰源码目录。
    if getattr(ctx, "tools", None) is None:
        return True
    ctx.tools.register_demand(
        "prompt_read", "PM only. Inspect the role's prompt file. Check role, ref and prompt. "
        "If missing or empty, verify the role ID and prompt file before editing.",
        [{"name": "role", "type": "string", "desc": "Exact role ID, e.g. pm or developer.", "required": True}],
        demand="library-role-prompt", module="library", kinds=["pm"])
    ctx.tools.register_demand(
        "prompt_patch", "PM only. Change a role's prompt file outside ticket execution. "
        "Read it first with prompt_read. The reply is a timestamp. "
        "Verify the edit with prompt_read before any retry.",
        [{"name": "role", "type": "string", "desc": "Exact role ID verified with prompt_read.", "required": True},
         {"name": "append", "type": "string", "desc": "New rule text required in append mode.", "required": False},
         {"name": "reason", "type": "string", "desc": "Required evidence of stalling or repeated actions this round.", "required": True},
         {"name": "mode", "type": "string", "desc": "append (default) adds a rule. replace overwrites the entire prompt.", "required": False},
         {"name": "text", "type": "string", "desc": "Complete new prompt required in replace mode.", "required": False}],
        demand="library-prompt-patch", module="library", kinds=["pm"])
    return True


def _normalize_skills_list(ctx, result):
    """skills_list 读边界：items[].created/updated 的 epoch 秒统一转 ISO8601。"""
    for item in result.get("items") or []:
        item["created"] = ctx.clock.iso_value(item.get("created"))
        item["updated"] = ctx.clock.iso_value(item.get("updated"))
    return result


def _identity_pre(ctx, payload):
    """默认 pre 钩子：不过手。写成无条件调用而不是 `if pre is not None`，
    是为了不留一条永远走不到的防御分支（当前没有任何路由注册 pre）。"""
    return payload


def _as_handler(fn, pre=_identity_pre, post=None):
    def handler(ctx, payload):
        row = ctx.api.call("store.read", {
            "module": "agent/library", "path": "messages.yaml"}, caller=None)
        payload = dict(payload or {})
        incoming_tpl = payload.get("tpl")
        messages = row.get("value") or {}
        if isinstance(incoming_tpl, str):
            # 需求显式传入的模板字符串（如 position-get 的 position_missing）保留给
            # 纯函数做缺失文案；内部渲染仍用 messages.yaml 字典，避免字符串被当 dict 调 .get。
            payload["tpl_input"] = incoming_tpl
            payload["tpl"] = messages
        elif incoming_tpl is None:
            payload["tpl"] = messages
        # 显式 dict tpl（直调/测试）原样保留。
        if "paths" not in payload:
            payload["paths"] = _cfg_paths(ctx)
        payload = pre(ctx, payload)
        result = fn(payload)
        if post is not None:
            result = post(ctx, result)
        return result
    return handler


def _cfg_paths(ctx):
    row = ctx.api.call("config.get", {"key": "library.paths"}, caller=None)
    return row.get("value") or {}
