"""Execute ordered calls, conditional blocks and list assembly."""
from __future__ import annotations

from hive_policy import module_text, policy

from . import _effects

_MAX_DEPTH = policy.engine.expression_depth

LEGAL_STATEMENT_ORDER = ("when", "append", "call")
LEGAL_STATEMENTS = frozenset(LEGAL_STATEMENT_ORDER)

# 明确不进入需求语言的控制流原语：等待/重试/并行/补偿/分支仍下沉模块纯函数。
FORBIDDEN_STATEMENTS = frozenset(
    ("until", "wait", "retry", "parallel", "compensate", "branch")
)


def statement_kind(stmt):
    """返回语句命中的合法判别键（按 LEGAL_STATEMENT_ORDER 优先级）；都不命中返回 None。"""
    if not isinstance(stmt, dict):
        return None
    for key in LEGAL_STATEMENT_ORDER:
        if key in stmt:
            return key
    return None


def is_expr(value):
    return isinstance(value, dict) and bool({"get", "lit", "op"} & set(value.keys()))


def eval_expr(expr, scope, depth=0):
    if depth > _MAX_DEPTH:
        raise ValueError(module_text("agent_common/demand_engine", "deep_expression"))
    if isinstance(expr, list):
        return [eval_expr(item, scope, depth + 1) for item in expr]
    if isinstance(expr, dict) and not is_expr(expr):
        return {key: eval_expr(value, scope, depth + 1) for key, value in expr.items()}
    if not is_expr(expr):
        return expr
    if "lit" in expr:
        return expr["lit"]
    if "get" in expr:
        return _get(scope, str(expr["get"]))
    op = expr.get("op")
    eval_expr(expr.get("a"), scope, depth + 1)
    eval_expr(expr.get("b"), scope, depth + 1)
    # 比较（== != > < >= <=）、逻辑（and or not）、集合（in）、度量（len）、
    # 字符串/列表拼装（+ append）都是业务装配，必须下沉到模块纯函数内用 Python 完成；
    # 需求层不保留这些运算符，避免编排树变成一门小语言。
    raise ValueError(module_text("agent_common/demand_engine", "unsupported_operator", op=repr(op)))


def _get(scope, path):
    value = scope
    for part in path.split("."):
        if isinstance(value, dict):
            value = value.get(part)
        elif isinstance(value, (list, tuple)):
            try:
                value = value[int(part)]
            except (ValueError, IndexError):
                return None
        else:
            return None
    return value


def routes_of(node):
    """语句树里所有的服务调用（给静态分析和可见性用）。"""
    found = []
    if isinstance(node, dict):
        if isinstance(node.get("call"), str):
            found.append(node["call"])
        for value in node.values():
            found.extend(routes_of(value))
    elif isinstance(node, list):
        for value in node:
            found.extend(routes_of(value))
    return found


def _calls(stmts, scope):
    """Evaluate each branch against the receipts available at this point."""
    for stmt in stmts or []:
        kind = statement_kind(stmt)
        if kind == "when":
            if eval_expr(stmt["when"], scope):
                yield from _calls(stmt.get("do"), scope)
        elif kind == "append":
            name = stmt["append"]
            if not name:
                raise ValueError(module_text("agent_common/demand_engine", "missing_append"))
            scope.setdefault(name, []).append(eval_expr(stmt.get("value"), scope))
        elif kind == "call":
            yield stmt
        else:
            raise ValueError(module_text("agent_common/demand_engine", "unexpected_statement", stmt=repr(stmt)))


def _prepare(stmt, scope, contract):
    payload = {key: eval_expr(expr, scope) for key, expr in (stmt.get("with") or {}).items()}
    if stmt["call"] == "runtime.apply":
        check = _effects.check(contract, payload.get("effect"))
        if not check["ok"]:
            return payload, check
    return payload, None


def _record(rows, scope, demand, stmt, value):
    ok = not (isinstance(value, dict) and value.get("ok") is False)
    row = dict(demand=demand, call=stmt["call"], result=value, ok=ok)
    if name := stmt.get("as"):
        scope[name] = value
        row["as"] = name
    if not ok:
        row.update(code=value.get("code", ""), error=value.get("error", ""), status=value.get("status"))
    rows.append(row)
    return ok


def _exception(ctx, exc, *, dispatched=False):
    api_error = getattr(ctx, "ApiError", None)
    if isinstance(api_error, type) and isinstance(exc, api_error):
        return dict(ok=False, code=exc.code, status=exc.status, error=str(exc))
    kind = type(exc).__name__
    failure = dict(ok=False, code="call_error", error=module_text("agent_common/demand_engine", "call_error", kind=kind, error=exc))
    if dispatched:
        failure.update(outcome_unknown=True, exception_type=kind)
    return failure


def _steps(stmts, scope, ctx, demand, rows):
    """A broken branch ends the demand without inventing a dispatched route."""
    try:
        yield from _calls(stmts, scope)
    except Exception as exc:
        _record(rows, scope, demand, {"call": ""}, _exception(ctx, exc))


def run(stmts, scope, api, ctx, demand_id="", results=None, contract=None):
    rows = [] if results is None else results
    for stmt in _steps(stmts, scope, ctx, demand_id, rows):
        route = stmt["call"]
        dispatched = False
        try:
            payload, result = _prepare(stmt, scope, contract)
            if result is None:
                dispatched = True
                if route == "demand_engine.run":
                    result = ctx.demand_engine.run_callable(payload.get("id"), payload.get("input") or {})
                else:
                    result = api.call(route, payload, caller=scope.get("caller"))
        except Exception as exc:
            result = _exception(ctx, exc, dispatched=dispatched)
        if not _record(rows, scope, demand_id, stmt, result):
            break
    return rows


async def arun(stmts, scope, api, ctx, demand_id="", results=None, contract=None):
    rows = [] if results is None else results
    for stmt in _steps(stmts, scope, ctx, demand_id, rows):
        route = stmt["call"]
        dispatched = False
        try:
            payload, result = _prepare(stmt, scope, contract)
            if result is None:
                dispatched = True
                if route == "demand_engine.run":
                    result = await ctx.demand_engine.arun_callable(payload.get("id"), payload.get("input") or {})
                else:
                    result = await api.acall(route, payload, caller=scope.get("caller"))
        except Exception as exc:
            result = _exception(ctx, exc, dispatched=dispatched)
        if not _record(rows, scope, demand_id, stmt, result):
            break
    return rows
