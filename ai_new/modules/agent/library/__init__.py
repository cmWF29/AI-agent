"""岗位库模块：角色/流程的纯计算。取数落盘在需求里。"""
from __future__ import annotations

from .private import _pure


def setup(ctx):
    pairs = [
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
    for name, fn in pairs:
        ctx.api.register(name, _as_handler(fn, name), module="library")
    # PM 的提示词治理权：读提示词、追加/替换提示词规则；只放行 PM，不碰源码目录。
    if getattr(ctx, "tools", None) is None:
        return True
    ctx.tools.register_demand("prompt_read", "只读读取指定岗位当前生效的提示词：传 role 岗位 id（pm/developer/tester/reviewer 等）。",
                              [{"name": "role", "type": "string", "desc": "岗位 id，如 pm/developer/tester/reviewer", "required": True}],
                              demand="library-role-prompt", module="library", kinds=["pm"])
    ctx.tools.register_demand("prompt_patch", "修改岗位提示词（PM 专用）：mode=append 追加治理规则（给 append），mode=replace 整段替换（给 text 完整新提示词）；reason 必填，写明本轮空转/重复动作证据。",
                              [{"name": "role", "type": "string", "desc": "目标岗位 id", "required": True},
                               {"name": "append", "type": "string", "desc": "追加的治理规则文本；mode=append 时必填", "required": False},
                               {"name": "reason", "type": "string", "desc": "修改理由，须写清本轮空转或重复动作的证据", "required": True},
                               {"name": "mode", "type": "string", "desc": "修改方式：append 追加（默认）/ replace 整段替换", "required": False},
                               {"name": "text", "type": "string", "desc": "mode=replace 时必填的完整新提示词", "required": False}],
                              demand="library-prompt-patch", module="library", kinds=["pm"])
    return True



_TEXT_FIELDS = ("id", "kind", "role", "flow")

# flow 在两个入口上形状本就不同：library.flow_context 收的是流程契约对象
# （{id, cn}，由 flow_contextp 当结构体读），library.check 收的是流程标识字符串。
# 在这里按 route 精确放行那一个组合，别为了它把整条形状校验关掉。
_STRUCT_FIELDS = {("library.flow_context", "flow")}


def _guard_text(ctx, route, payload):
    """入参形状校验：字符串位塞了对象/列表，就地拒，不让 TypeError 逸出到调用方。"""
    for field in _TEXT_FIELDS:
        if (route, field) in _STRUCT_FIELDS:
            continue
        value = (payload or {}).get(field)
        if value is None or isinstance(value, (str, int, float, bool)):
            continue
        raise ctx.ApiError("%s 的 %s 必须是字符串，收到 %s"
                           % (route, field, type(value).__name__),
                           code="bad_input", status=400)

def _as_handler(fn, route=""):
    def handler(ctx, payload):
        _guard_text(ctx, route, payload)
        row = ctx.api.call("store.read", {
            "module": "agent/library", "path": "messages.yaml"}, caller=None)
        payload = dict(payload or {})
        payload["tpl"] = row.get("value") or {}
        if "paths" not in payload:
            payload["paths"] = _cfg_paths(ctx)
        return fn(payload)
    return handler


def _cfg_paths(ctx):
    row = ctx.api.call("config.get", {"key": "library.paths"}, caller=None)
    return row.get("value") or {}
