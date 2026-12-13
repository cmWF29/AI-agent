"""需求语言：表达式 + 语句 + 解释器。

语言是**数据**（JSON AST），不是代码。这是需求层的语法，`demand_engine` 负责跑它。

需求树以顺序 `call` 为主；需要分支/遍历时必须显式写 `when`/`foreach`，
不允许藏在模块能力内部。等待、重试、并行仍不进入需求语言。

表达式：
    {"get": "event.data.layer"}                 从作用域取值（点号路径）
    {"lit": 任意 JSON}                          字面量
    裸字符串 / 数字 / 布尔 / 列表 / 普通字典       字面量

比较、逻辑、集合、度量、字符串/列表拼装运算符不在本语言内：路径、命名、
文本与列表装配一律下沉模块纯函数，需求层不再做任何拼接。

语句：
    {"call": "module.fn", "with": {"k": 表达式}, "as": "变量"}   调服务，结果可留作变量
    {"send": "module.fn", "with": {"k": 表达式}}                单向通知，不取结果
    {"when": 表达式, "do": [语句]}                              条件成立才执行显式块
    {"foreach": 表达式, "as": "变量", "do": [语句]}             遍历列表并显式执行块
    {"append": "变量名", "value": 表达式}                       向列表变量追加一项

合法语句判别键以本文件导出的 LEGAL_STATEMENTS 为唯一来源：解释器分发
（statement_kind）与 test_demands 的静态白名单都从它派生，文档/测试/引擎
三处不得各写一份。等待、重试、并行、补偿、分支（FORBIDDEN_STATEMENTS）仍不进语言。

解释器对外不溢出，对内分两类失败：语句标了 required 的（守卫/路径/权限）
失败即停，后面的写步骤不得继续；未标 required 的失败只记录，允许编排走
既定的兜底/收尾路径（例如 react 无回复仍要 finish 落盘）。
"""
from __future__ import annotations

from . import _effects

_MAX_DEPTH = 12

# 需求语言合法语句判别键（唯一来源）。顺序即解释器分发优先级：
# when/foreach/append 是显式编排/装配，先于 call/send 命中；call/send 是服务调用。
# 解释器分发（statement_kind）与 test_demands 静态白名单都从这里派生。
LEGAL_STATEMENT_ORDER = ("when", "foreach", "append", "call", "send")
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
        raise ValueError("表达式嵌套过深")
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
    raise ValueError("需求层不支持运算符 %r：判断/兜底/度量/拼装请下沉模块纯函数" % (op,))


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
        if isinstance(node.get("send"), str):
            found.append(node["send"])
        for value in node.values():
            found.extend(routes_of(value))
    elif isinstance(node, list):
        for value in node:
            found.extend(routes_of(value))
    return found


def run(stmts, scope, api, ctx, demand_id="", results=None, contract=None):
    """同步轨：顺序跑语句树；`when`/`foreach` 是显式编排，不再藏进模块。"""
    scope["_effect_contract"] = contract
    results = [] if results is None else results
    state = {"failed": False}
    _run_list(stmts, scope, api, ctx, demand_id, results, state)
    return results


async def arun(stmts, scope, api, ctx, demand_id="", results=None, contract=None):
    """异步轨：与同步轨同一套语句语义。"""
    scope["_effect_contract"] = contract
    results = [] if results is None else results
    state = {"failed": False}
    await _arun_list(stmts, scope, api, ctx, demand_id, results, state)
    return results


def _run_list(stmts, scope, api, ctx, demand_id, results, state):
    for stmt in stmts or []:
        if not isinstance(stmt, dict):
            results.append({"demand": demand_id, "ok": False, "call": "",
                            "error": "语句必须是对象: %r" % (stmt,)})
            state["failed"] = True
            continue
        kind = statement_kind(stmt)
        if kind == "when":
            if eval_expr(stmt["when"], scope):
                _run_list(stmt.get("do") or [], scope, api, ctx, demand_id, results, state)
            continue
        if kind == "foreach":
            items = eval_expr(stmt["foreach"], scope)
            for item in (items if isinstance(items, list) else []):
                scope[str(stmt.get("as") or "item")] = item
                _run_list(stmt.get("do") or [], scope, api, ctx, demand_id, results, state)
            continue
        if kind == "append":
            name = str(stmt.get("append") or "")
            if not name:
                results.append({"demand": demand_id, "ok": False, "call": "append",
                                "error": "append 必须点名目标变量"})
                state["failed"] = True
                continue
            scope.setdefault(name, [])
            scope[name].append(eval_expr(stmt.get("value"), scope))
            continue
        # call/send 落到 _run_one/_arun_one 做服务调用；未知语句由那里抛错。
        route = stmt.get("call")
        required = bool(stmt.get("required"))
        optional = bool(stmt.get("optional"))
        if state["failed"] and route != "runtime.apply":
            continue
        try:
            ok = _run_one(stmt, scope, api, ctx, demand_id, results)
        except Exception as exc:  # noqa: BLE001 —— 需求出错不许外溢
            error = "%s: %s" % (type(exc).__name__, exc)
            results.append({"demand": demand_id, "ok": False, "call": route,
                            "error": error})
            if stmt.get("as"):
                scope[stmt["as"]] = {"ok": False, "call": route, "error": error,
                                     "code": "call_error"}
            if not optional:
                state["failed"] = True
            continue
        if not ok and required:
            state["failed"] = True


async def _arun_list(stmts, scope, api, ctx, demand_id, results, state):
    for stmt in stmts or []:
        if not isinstance(stmt, dict):
            results.append({"demand": demand_id, "ok": False, "call": "",
                            "error": "语句必须是对象: %r" % (stmt,)})
            state["failed"] = True
            continue
        kind = statement_kind(stmt)
        if kind == "when":
            if eval_expr(stmt["when"], scope):
                await _arun_list(stmt.get("do") or [], scope, api, ctx, demand_id, results, state)
            continue
        if kind == "foreach":
            items = eval_expr(stmt["foreach"], scope)
            for item in (items if isinstance(items, list) else []):
                scope[str(stmt.get("as") or "item")] = item
                await _arun_list(stmt.get("do") or [], scope, api, ctx, demand_id, results, state)
            continue
        if kind == "append":
            name = str(stmt.get("append") or "")
            if not name:
                results.append({"demand": demand_id, "ok": False, "call": "append",
                                "error": "append 必须点名目标变量"})
                state["failed"] = True
                continue
            scope.setdefault(name, [])
            scope[name].append(eval_expr(stmt.get("value"), scope))
            continue
        # call/send 落到 _arun_one 做服务调用；未知语句由那里抛错。
        route = stmt.get("call")
        required = bool(stmt.get("required"))
        optional = bool(stmt.get("optional"))
        if state["failed"] and route != "runtime.apply":
            continue
        try:
            ok = await _arun_one(stmt, scope, api, ctx, demand_id, results)
        except Exception as exc:  # noqa: BLE001
            error = "%s: %s" % (type(exc).__name__, exc)
            results.append({"demand": demand_id, "ok": False, "call": route,
                            "error": error})
            if stmt.get("as"):
                scope[stmt["as"]] = {"ok": False, "call": route, "error": error,
                                     "code": "call_error"}
            if not optional:
                state["failed"] = True
            continue
        if not ok and required:
            state["failed"] = True


def _mark(results, demand_id, route, result, send=False, as_name=None):
    """记录一条调用：业务失败（ok:false）必须被识别，后续顺序语句随即终止。"""
    ok = not (isinstance(result, dict) and result.get("ok") is False)
    row = {"demand": demand_id, "call": route, "ok": ok, "result": result}
    if send:
        row["send"] = True
    if as_name:
        # 记录语句的 as 别名，供引擎把多步结果装配成 outputs={as: result}
        row["as"] = as_name
    if not ok:
        row["code"] = str(result.get("code") or "")
        row["error"] = str(result.get("error") or "")
        row["status"] = result.get("status")
    results.append(row)
    return ok


def _run_one(stmt, scope, api, ctx, demand_id, results):
    if not isinstance(stmt, dict):
        raise ValueError("语句必须是对象: %r" % (stmt,))

    if "call" in stmt:
        route = stmt["call"]
        as_name = stmt.get("as")
        payload = dict(scope.get("event") or {})
        for key, expr in (stmt.get("with") or {}).items():
            payload[key] = eval_expr(expr, scope)
        # 单向通道（内存队列/远端 HTTP）没有回头值：需求必须写 send；
        # 通道若经 api.is_one_way(route) 声明该路由单向，call 在此显式拒绝。
        one_way = getattr(api, "is_one_way", None)
        if callable(one_way) and one_way(route):
            blocked = {"ok": False, "code": "one_way_use_send", "status": 400,
                       "error": "单向通道 %s 无回头值，请改用 send 语句" % route}
            if as_name:
                scope[as_name] = blocked
            return _mark(results, demand_id, route, blocked, as_name=as_name)
        if route == "runtime.apply":
            bad = _effects.check(scope.get("_effect_contract"), payload.get("effect"))
            if bad.get("ok") is False:
                if as_name:
                    scope[as_name] = bad
                return _mark(results, demand_id, route, bad, as_name=as_name)
        if route == "demand_engine.run":
            # 嵌套需求在同步轨内递归跑完，不回投事件循环占线等待。
            result = ctx.demand_engine.run_callable(
                payload.get("id"), payload.get("input") or {})
        else:
            result = api.call(route, payload, caller=scope.get("caller"))
        if as_name:
            scope[as_name] = result
        return _mark(results, demand_id, route, result, as_name=as_name)

    if "send" in stmt:
        route = stmt["send"]
        payload = dict(scope.get("event") or {})
        for key, expr in (stmt.get("with") or {}).items():
            payload[key] = eval_expr(expr, scope)
        result = api.notify(route, payload, caller=scope.get("caller"))
        return _mark(results, demand_id, route, result, send=True,
                     as_name=stmt.get("as"))

    raise ValueError("未知语句: %s" % sorted(stmt.keys()))


async def _arun_one(stmt, scope, api, ctx, demand_id, results):
    if not isinstance(stmt, dict):
        raise ValueError("语句必须是对象: %r" % (stmt,))

    if "call" in stmt:
        route = stmt["call"]
        as_name = stmt.get("as")
        payload = dict(scope.get("event") or {})
        for key, expr in (stmt.get("with") or {}).items():
            payload[key] = eval_expr(expr, scope)
        one_way = getattr(api, "is_one_way", None)
        if callable(one_way) and one_way(route):
            blocked = {"ok": False, "code": "one_way_use_send", "status": 400,
                       "error": "单向通道 %s 无回头值，请改用 send 语句" % route}
            if as_name:
                scope[as_name] = blocked
            return _mark(results, demand_id, route, blocked, as_name=as_name)
        if route == "runtime.apply":
            bad = _effects.check(scope.get("_effect_contract"), payload.get("effect"))
            if bad.get("ok") is False:
                if as_name:
                    scope[as_name] = bad
                return _mark(results, demand_id, route, bad, as_name=as_name)
        if route == "demand_engine.run":
            result = await ctx.demand_engine.arun_callable(
                payload.get("id"), payload.get("input") or {})
        else:
            result = await api.acall(route, payload, caller=scope.get("caller"))
        if as_name:
            scope[as_name] = result
        return _mark(results, demand_id, route, result, as_name=as_name)

    if "send" in stmt:
        route = stmt["send"]
        payload = dict(scope.get("event") or {})
        for key, expr in (stmt.get("with") or {}).items():
            payload[key] = eval_expr(expr, scope)
        result = api.notify(route, payload, caller=scope.get("caller"))
        return _mark(results, demand_id, route, result, send=True,
                     as_name=stmt.get("as"))

    raise ValueError("未知语句: %s" % sorted(stmt.keys()))
