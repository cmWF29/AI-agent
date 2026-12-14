"""Execute business logic written in a structured demand language.

Modules provide services and extension points. Files in data/demands/*.json describe
pluggable behavior with on, when and do statements. See private/_lang.py for syntax.

The engine loads, routes and interprets demands without domain knowledge.
Every service call occupies a call field in the statement tree, making
the full set of executable calls available to static analysis.
"""
from __future__ import annotations

from .private import _engine


async def _route_run(ctx, payload):
    demand_id = payload.get("id")
    if not isinstance(demand_id, str) or not demand_id.strip():
        raise ctx.ApiError("id 必须是非空字符串", code="bad_id", status=400)
    inputs = payload.get("input")
    if inputs is None:
        inputs = {}
    if not isinstance(inputs, dict):
        raise ctx.ApiError("input 必须是对象", code="bad_input", status=400)
    return await ctx.demand_engine.arun_callable(demand_id, inputs)


async def _route_batch(ctx, payload):
    """一次往返跑多条需求：控制台每翻一页要好几份数据，跨公网每条一个 RTT 就是几秒。

    calls 是同层可并行的 [{id, input}]；同一层的依赖关系由调用方（前端）算好，
    这里只负责并发跑、按序回。任一条失败只把那条标错，不拖垮同批其它数据。
    """
    import asyncio

    calls = payload.get("calls") or []
    if not isinstance(calls, list):
        raise ctx.ApiError("calls 必须是列表", code="bad_calls", status=400)

    async def one(call):
        try:
            out = await ctx.demand_engine.arun_callable(
                (call or {}).get("id"), (call or {}).get("input") or {})
            return {"ok": True, "result": out}
        except Exception as exc:  # noqa: BLE001 — 单条失败单独回报
            return {"ok": False, "error": str(exc), "code": getattr(exc, "code", "") or "demand_fail"}

    items = await asyncio.gather(*[one(c) for c in calls])
    return {"items": list(items)}


import re

_REF = re.compile(r"\{([^{}]+)\}")


def _dig(obj, path):
    cur = obj
    for part in str(path or "").split("."):
        if not part:
            continue
        if isinstance(cur, dict):
            if part not in cur:
                return None
            cur = cur[part]
        elif isinstance(cur, list):
            try:
                cur = cur[int(part)]
            except (ValueError, IndexError):
                return None
        else:
            return None
    return cur


def _value(expr, route, data, cache):
    """一条取值表达式的实际值：只认 route / data / cache 三种来源。"""
    expr = expr.strip()
    if expr.startswith("route."):
        return route.get(expr[6:])
    if expr.startswith("data."):
        rest = expr[5:]
        head = rest.split(".")[0]
        return _dig(data.get(head), rest[len(head) + 1:])
    if expr.startswith("cache."):
        rest = expr[6:]
        head = rest.split(".")[0]
        return _dig(cache.get(head), rest[len(head) + 1:])
    head = expr.split(".")[0]
    if head in data:
        return _dig(data.get(head), expr[len(head) + 1:])
    if head in cache:
        return _dig(cache.get(head), expr[len(head) + 1:])
    return None


def _literal(value):
    """disabled_when 右值字面量：去引号字符串 / 布尔 / 数字 / 裸词（如 gone）。

    唯一调用点已把右值裁成字符串（``_literal(right.strip())``），这里不再做类型分支：
    非字符串进来说明调用方写错了，按文本解析比悄悄原样返回更容易发现。
    """
    t = str(value).strip()
    if len(t) >= 2 and t[0] == t[-1] and t[0] in ("'", '"'):
        return t[1:-1]
    low = t.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in ("null", "none"):
        return None
    try:
        return float(t) if "." in t else int(t)
    except ValueError:
        return t


def _eval_disabled(expr, route, data, cache):
    """求值 data[].disabled_when 窄条件：仅支持 == / != 与 data./cache./route. 路径。

    为真表示该数据源在服务端解析前跳过（不发需求调用）。表达式引用尚未加载的同源
    data（自引用，如 data.chat.status == gone）时取值为 None，不会误判禁用——通用机制
    只覆盖已就绪的 route / 其它 data / cache；同源自引用需需求侧改为可在调用前判定的
    入参或上游数据源（见报告「需改需求」）。
    """
    if not isinstance(expr, str) or not expr.strip():
        return False
    text = expr.strip()
    for op in ("!=", "=="):
        if op in text:
            left, right = text.split(op, 1)
            lv = _value(left.strip(), route, data, cache)
            rv = _literal(right.strip())
            return (lv != rv) if op == "!=" else (lv == rv)
    return False


def _fill(tpl, route, data, cache):
    """把规格里的参数模板填成实际值（与前端 spec.fill 同一套语义）。"""
    if isinstance(tpl, str):
        if "{" in tpl:
            def one(m):
                v = _value(m.group(1).split("|")[0], route, data, cache)
                return "" if v is None else str(v)
            return _REF.sub(one, tpl)
        if re.match(r"^[A-Za-z_$][\w$]*(\.[\w$]+)+$", tpl):
            v = _value(tpl, route, data, cache)
            return "" if v is None else v
        return tpl
    if isinstance(tpl, list):
        return [_fill(x, route, data, cache) for x in tpl]
    if isinstance(tpl, dict):
        return {k: _fill(v, route, data, cache) for k, v in tpl.items()}
    return tpl


def _refs(tpl):
    """规格里引用到的数据源名：只有 data./cache. 才是"要等别的数据源"，route/row 上手就有。"""
    acc = set()
    if isinstance(tpl, str):
        if "{" not in tpl and re.match(r"^[A-Za-z_$][\w$]*(\.[\w$]+)+$", tpl) \
                and tpl.startswith(("data.", "cache.")):
            acc.add(tpl.split(".")[1])     # 不带花括号的裸路径同样是依赖
        for m in _REF.findall(tpl):
            p = m.split("|")[0].strip()
            if p.startswith("data.") or p.startswith("cache."):
                parts = p.split(".")
                if len(parts) > 1 and parts[1]:
                    acc.add(parts[1])
    elif isinstance(tpl, list):
        for x in tpl:
            acc |= _refs(x)
    elif isinstance(tpl, dict):
        for x in tpl.values():
            acc |= _refs(x)
    return acc


def _unwrap(val):
    """需求返回外面套了一层 {ok, demand, result, calls}，页面只认里面的 result。"""
    if isinstance(val, dict) and "result" in val and "demand" in val:
        out = val.get("result")
        if isinstance(out, dict) and "result" in out and "ok" in out:
            return out.get("result")   # 需求内部又调了一条，多套一层
        return out
    return val


async def _route_views_index(ctx, payload):
    return ctx.demand_engine.view_index()


async def _route_view_spec(ctx, payload):
    return ctx.demand_engine.view_spec(payload.get("key"))


async def _route_resolve(ctx, payload):
    """整页取数：前端只报"看哪一页、什么参数"，依赖与并发都由视图规格自己决定。

    一页要五份数据时，让浏览器算依赖就是把业务上下游搬到前端；这里按规格 data 声明的
    data./cache. 引用分层，同层 asyncio.gather，一次往返回整页。
    """
    import asyncio

    view_key = str(payload.get("view") or "")
    params = payload.get("params") or {}
    want_shell = bool(payload.get("shell"))
    only = {str(x) for x in (payload.get("only") or []) if x}   # 只补其中几份（局部刷新用）
    if not isinstance(params, dict):
        raise ctx.ApiError("params 必须是对象", code="bad_params", status=400)

    # 首屏只取“视图目录 + 当前页规格”，不再把全部页面的 sections 一次搬过来。
    views, shell = await asyncio.gather(
        ctx.demand_engine.arun_callable("views-index", {}),
        ctx.demand_engine.arun_callable("console-shell", {}) if want_shell else _noop())
    views, shell = _unwrap(views), _unwrap(shell)
    views = views if isinstance(views, list) else (views.get("items") if isinstance(views, dict) else []) or []

    specs, order = {}, []
    for it in views or []:
        v = (it or {}).get("view") or {}
        k = v.get("key")
        if k:
            specs[k] = v
            order.append(k)
    if not view_key:
        view_key = next((k for k in order if specs[k].get("default")), order[0] if order else "")
    spec = None
    requested = view_key
    if view_key not in specs:
        # 不认识的视图键分两种，都不能静默回首页（旧实现一律退默认页，地址还被前端改写，
        # 用户只看到"点了 links 却在项目页"）：
        #   退役 → 带 retired 说明与替代入口，URL 保留，HTTP 仍 200；
        #   写错/旧书签之外的真未知 → 带 unknown，前端渲染"未知视图"错误页。
        retired = {str(r.get("key")): r for r in ctx.demand_engine.retired_views()}
        if not specs:
            # 一张视图都没注册：连外壳都拼不出来，这才是真 404。
            raise ctx.ApiError("视图不存在：" + (requested or "（空）"), code="no_view", status=404)
        notice = {"view": requested, "spec": {}, "data": {}, "cache": {},
                  "missing": [], "views": list(views or [])}
        if want_shell:
            notice["shell"] = shell or {}
        if requested in retired:
            notice["retired"] = retired[requested]
        else:
            notice["unknown"] = True
        return notice

    # 当前页完整规格单独取：首屏渲染要它，索引只负责解析 URL 与菜单。
    full = _unwrap(await ctx.demand_engine.arun_callable("view-spec", {"key": view_key}))
    spec = full if isinstance(full, dict) else {}

    route = dict(params)
    out = {"view": view_key, "spec": spec, "data": {}, "cache": {},
           "missing": [k for k in (spec.get("require") or []) if not route.get(k)]}
    if want_shell:
        out["views"] = list(views or [])
        out["shell"] = shell or {}
    if out["missing"]:
        return out   # 缺必填参数：没有对象的页面不发请求，直接空态

    data, cache, disabled = {}, {}, []
    sources = list(spec.get("data") or [])
    if only:
        sources = [s for s in sources if str(s.get("as")) in only]
    done, pending = set(), sources

    async def one(src):
        try:
            return True, _unwrap(await ctx.demand_engine.arun_callable(str(src.get("demand") or ""), args_of(src)))
        except Exception as exc:  # noqa: BLE001 — 单条失败要指名到源
            return False, str(exc) or repr(exc)

    def args_of(src):
        return _fill(src.get("params") or {}, route, data, cache)

    while pending:
        ready, wait = [], []
        for src in pending:
            (ready if _refs(src.get("params") or {}) <= done else wait).append(src)
        if not ready:
            ready = [wait.pop(0)]   # 环或引用未声明：按声明顺序先跑一个，避免死等
        # disabled_when 在服务端解析前求值：命中即跳过该数据源，不发需求调用。
        run_now, skipped_now = [], []
        for src in ready:
            if _eval_disabled(src.get("disabled_when"), route, data, cache):
                skipped_now.append(src)
            else:
                run_now.append(src)
        for src in skipped_now:
            name = str(src.get("as") or src.get("demand") or "")
            disabled.append(name)
            done.add(name)
        results = await asyncio.gather(*[one(s) for s in run_now])
        for src, (ok, val) in zip(run_now, results):
            name = str(src.get("as") or src.get("demand") or "")
            if not ok:
                raise ctx.ApiError("%s：%s" % (name, val), code="data_fail", status=502)
            data[name] = val or {}
            if src.get("cache"):
                cache[str(src["cache"])] = val or {}
                done.add(str(src["cache"]))
        for src in run_now:
            done.add(str(src.get("as") or src.get("demand") or ""))
        pending = wait

    out.update({"data": data, "cache": cache, "disabled": disabled})
    return out


async def _route_click_machine(ctx, payload):
    """点击状态机规格：前端按它做门禁，架构页按它显示，测试按它做全覆盖。"""
    if payload is not None and not isinstance(payload, dict):
        # 需求 errors 第 1 条：input 不是对象时必须是可区分的请求失败，不得降级成正常规格
        raise ctx.ApiError("click_machine 的 input 必须是对象", code="bad_input", status=400)
    try:
        shell = ctx.demand_engine.console() or {}
        spec = dict(shell.get("click_machine") or {})
        # 边数是迁移表自己算出来的，不手工维护：加一条迁移，展示页的数字自动跟着变
        spec["edges"] = sum(len(v or []) for v in (spec.get("transitions") or {}).values())
        return {"click_machine": spec, "screen_machine": ctx.demand_engine.screens(),
                "inventory": ctx.demand_engine.inventory()}
    except ctx.ApiError:
        raise
    except Exception as exc:  # 需求 errors 第 2 条：统一失败封装，不得伪装成成功
        return {"ok": False, "code": "demand_fail", "error": str(exc)}


async def _noop():
    return None


def setup(ctx):
    """装配入口：装填 ctx.demand_engine（需求装载 + 解释执行）。"""
    ctx.demand_engine = _engine.Engine(ctx)
    ctx.api.register("demand_engine.run", _route_run, "按名跑一段编排需求", module="demand_engine")
    ctx.api.register("demand_engine.batch", _route_batch, "同层多条需求一次往返", module="demand_engine")
    ctx.api.register("demand_engine.resolve", _route_resolve,
                     "整页取数：按视图规格的依赖分层并发跑完，一次往返回整页", module="demand_engine")
    ctx.api.register("demand_engine.views_index", _route_views_index,
                     "视图目录：只给 key/params/default/nav/menu，不带整页 sections", module="demand_engine")
    ctx.api.register("demand_engine.view_spec", _route_view_spec,
                     "当前视图完整规格：按 key 只回一页", module="demand_engine")
    ctx.api.register("demand_engine.list", lambda c, p: ctx.demand_engine.items(),
                     "当前需求（on/do/enabled）", module="demand_engine")
    ctx.api.register("demand_engine.manifest", lambda c, p: ctx.demand_engine.manifest(),
                     "全量需求的可视化形状（执行链 + 树节点）", module="demand_engine")
    ctx.api.register("demand_engine.console", lambda c, p: ctx.demand_engine.console(),
                     "控制台外壳（品牌、词表、配色、导航菜单）", module="demand_engine")
    ctx.api.register("demand_engine.click_machine", _route_click_machine,
                     "点击状态机规格（状态/迁移/每种可点控件的门禁）", module="demand_engine")
    ctx.api.register("demand_engine.chrome", lambda c, p: ctx.demand_engine.chrome(),
                     "登录页外壳（只回品牌与登录文案，未登录可读）", module="demand_engine")
    return ctx.demand_engine


def dispatch(ctx, hook, envelope):
    """把一次 hook 触发交给需求引擎。"""
    return ctx.demand_engine.dispatch(hook, envelope)
