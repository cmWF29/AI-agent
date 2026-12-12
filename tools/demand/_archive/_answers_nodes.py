# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_nodes.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""nodes 批：14 条读面 + node-bind / node-configure 两条写面。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402
from _wt import tail  # noqa: E402

E = "expect:1"


def read_base(*, judge, same, unit, post, order, inp, shape, empty, codes, entry,
              consist, lst="不适用：单条结果", sort="不适用", silent="不吞异常",
              hidden="无副作用：纯函数只改内存态，落盘由需求 apply", auth="对外 API；HTTP 需 token",
              over=None):
    d = {
        "Q.term.judge": (judge, E),
        "Q.term.same": (same, E),
        "Q.term.unit": (unit, E),
        "Q.act.post": (post, E),
        "Q.act.hidden": (hidden, E),
        "Q.act.order": (order, E),
        "Q.bound.input": (inp, E),
        "Q.bound.list": (lst, E),
        "Q.bound.sort": (sort, E),
        "Q.data.shape": (shape, E),
        "Q.data.empty": (empty, E),
        "Q.data.encoding": ("UTF-8；时间为秒级浮点时间戳", E),
        "Q.default.silent": ("ttl 缺省 30 秒；role 缺省 executor", E),
        "Q.default.conflict": ("入参 ttl 覆盖节点 lease_ttl，节点值覆盖全局缺省", E),
        "Q.fail.codes": (codes, E),
        "Q.fail.silent": (silent, E),
        "Q.trig.entry": (entry, E),
        "Q.auth.who": (auth, E),
        "Q.life.owner": ("nodes 模块 owner", E),
        "Q.life.retire": ("多节点调度并入编排层时删除", E),
        "Q.compat.rename": ("改返回键断节点页与调用方，不兼容", E),
        "Q.consist.name": (consist, E),
    }
    d.update(over or {})
    return d


ACQUIRE = read_base(
    judge="申领成功 = 项目租约由该节点持有，同节点重复申领只续租不换 epoch",
    same="acquire 是新建/接手，renew 只延期；两者都校验 token",
    unit="ttl/expires_at 为秒；epoch 为整数且单调递增",
    post="{ok, lease:{project,node,token,epoch,state,tier,expires_at}, reused}",
    order="校验 project/node → 查节点状态 → 查旧租约 → 续租或签发新 epoch",
    inp="project 与 node 必填；ttl 可选；tier 缺省 weak",
    shape="lease 十键；reused 表示是否同节点续租",
    empty="无旧租约时 epoch 从 1 起",
    codes="missing_project_or_node、unknown_node、node_lost、lease_held",
    entry="节点绑定编排与手工 API",
    consist="id nodes-acquire ↔ nodes.acquire",
    over={"Q.term.judge": (E, "expect:1")},
)

RENEW = read_base(
    judge="续租成功 = token 匹配、租约仍 held 且未过期，expires_at 顺延一个 ttl",
    same="renew 不换 token 不换 epoch；接手才换",
    unit="ttl 为秒；expires_at 为秒级时间戳",
    post="{ok, lease}",
    order="查租约 → 校验 token → 校验状态 → 校验过期 → 顺延",
    inp="project 与 token 必填；checkpoint 可选",
    shape="{ok, lease}",
    empty="项目没有租约 → unknown_project",
    codes="unknown_project、token_mismatch、not_held、lease_expired",
    entry="节点心跳续期与手工 API",
    consist="id nodes-renew ↔ nodes.renew",
)

RELEASE = read_base(
    judge="释放成功 = token 匹配，租约状态置 released 并记 released_at",
    same="release 是主动放；sweep_expired 是超时被动放",
    unit="released_at 为秒级时间戳",
    post="{ok, lease}",
    order="查租约 → 校验 token → 置 released",
    inp="project 与 token 必填",
    shape="{ok, lease}",
    empty="项目没有租约 → unknown_project",
    codes="unknown_project、token_mismatch",
    entry="项目下线与手工 API",
    consist="id nodes-release ↔ nodes.release",
    over={"Q.act.hidden": ("无写盘：状态变更由需求 apply 落盘", E)},
)

FENCE = read_base(
    judge="通过 = token 与 epoch 同时吻合，且租约仍 held 未过期",
    same="fence 是写前闸；acquire 的 epoch 单调是它的前提",
    unit="epoch 为整数；过期比较用秒",
    post="{ok:true, epoch} 或 {ok:false, code, current_epoch}",
    order="查租约 → 比 token → 比 epoch → 比状态 → 比过期",
    inp="project/token/epoch 必填",
    shape="{ok, epoch} 或错误码 + current_epoch",
    empty="无租约 → unknown_project",
    codes="unknown_project、token_mismatch、epoch_invalid、stale_epoch、not_held、lease_expired",
    entry="节点写盘前的 fencing 校验",
    consist="id nodes-fence-check ↔ nodes.fence_check",
    over={"Q.act.hidden": ("纯读：不写状态、不落盘", E)},
)

REGISTER = read_base(
    judge="登记成功 = 节点写入 nodes 表并置 alive；同 id 重复登记只刷新不新增",
    same="register 与 push_register 同一实现，后者多一道鉴权与 channel 标记",
    unit="registered_at/last_seen 为秒级时间戳；lease_ttl 为秒",
    post="{ok:true, node}；校验失败给 {ok:false, errors:[码]}",
    order="项校验 → 合并旧记录（保留首次注册时间）→ 置 alive",
    inp="id 与 endpoint 必填；capacity 必须是对象",
    shape="node 十键：id/endpoint/role/public_exposed/transport/region/capacity/load/registered_at/last_seen/lease_ttl/status",
    empty="空节点表即空视图，不伪造节点",
    codes="node_not_object、missing_id、missing_endpoint、capacity_not_object",
    entry="节点配置者对话、节点页登记、节点主动 push 注册",
    consist="id nodes-register ↔ nodes.register",
)

BEAT = read_base(
    judge="心跳成功 = 已知节点刷新 load 与 last_seen 并置 alive",
    same="heartbeat 与 push_heartbeat 同一实现，后者多鉴权",
    unit="last_seen 为秒级时间戳",
    post="{ok:true, node} 或 {ok:false, code:unknown_node}",
    order="查节点 → 刷负载与见活时间",
    inp="node 必填；load 可选对象",
    shape="{ok, node}",
    empty="未知节点报 unknown_node，不静默建节点",
    codes="unknown_node",
    entry="节点定时心跳",
    consist="id nodes-heartbeat ↔ nodes.heartbeat",
)

PUSH_REG = read_base(
    judge="push 注册成功 = 鉴权通过后与 register 等价的登记，回执带 channel=push",
    same="与 nodes-register 同一实现，只是入口在节点侧、先过令牌",
    unit="同 register：秒级时间戳",
    post="{ok, node, channel:'push'}",
    order="鉴权 → 登记/幂等刷新",
    inp="node(id/endpoint) 必填；token 由节点带",
    shape="register 回执 + channel",
    empty="鉴权失败直接拒，不建记录",
    codes="unauthorized（令牌缺失或不符）、register 侧四个校验码",
    entry="节点出网连云控面",
    consist="id nodes-push-register ↔ nodes.push_register",
    over={"Q.auth.who": ("节点侧调用：公共令牌常量时间比对；期望密钥为空时放行（本机开发）", E)},
)

PUSH_BEAT = read_base(
    judge="push 心跳成功 = 鉴权通过且节点已知，刷新负载与见活时间",
    same="与 nodes-heartbeat 同一实现，多鉴权与 channel",
    unit="last_seen 为秒级时间戳",
    post="{ok, node, channel:'push'}",
    order="鉴权 → 心跳刷新",
    inp="node 必填",
    shape="heartbeat 回执 + channel",
    empty="未知节点报 unknown_node",
    codes="unauthorized、unknown_node",
    entry="节点出网心跳",
    consist="id nodes-push-heartbeat ↔ nodes.push_heartbeat",
    over={"Q.auth.who": ("节点侧调用：公共令牌比对，空密钥放行", E)},
)

LIST = read_base(
    judge="节点行健康 = last_seen + ttl 覆盖当前时刻为 alive，否则 lost",
    same="list 与 overview 同源：都是 nodes_view + assignments_view",
    unit="lease_remaining 为秒；lease_count 为整数",
    post="{ok, nodes:[行], assignments:[归属]}；brief 时只回精简行",
    order="读状态 → 推导健康 → 拼接持有项目与租约剩余",
    inp="ttl 可选；brief 可选",
    shape="行含 id/role/public_exposed/endpoint_masked/health/lease_count/lease_remaining/projects/load/capacity",
    empty="无节点 → nodes 为空数组",
    codes="无自有错误码",
    entry="节点页与运维状态卡",
    consist="id nodes-list ↔ nodes.overview",
    over={"Q.data.encoding": ("UTF-8；真实 endpoint 不下发，只给 endpoint_masked", E)},
)

ENTRY = read_base(
    judge="入口节点 = role=entry 且 public_exposed 为真的节点",
    same="entry 是拓扑归属，不是健康状态：健康另由 health 判",
    unit="无计数单位",
    post="同 nodes-list：{ok, nodes, assignments}",
    order="同 nodes-list",
    inp="无必填入参",
    shape="同 nodes-list",
    empty="没有入口节点时列表里不出现 entry 行",
    codes="无自有错误码",
    entry="节点页",
    consist="id nodes-entry ↔ nodes.overview",
)

ROLE = read_base(
    judge="归属合法 = role 属于 entry/executor 两值；非法值回退 executor",
    same="role 与 public_exposed 分开：role 决定拓扑，public_exposed 决定能否对公网",
    unit="无计数单位",
    post="同 nodes-list：节点的 role 项",
    order="登记时归一 role，视图原样透出",
    inp="role 可选",
    shape="role ∈ {entry, executor}",
    empty="未声明 role 的节点按 executor 展示",
    codes="非法 role 不报错，静默回退 executor",
    entry="节点登记与节点页",
    consist="id nodes-role ↔ nodes.overview",
)

BACKUPS = read_base(
    judge="备份台账 = 每个项目最近一次快照记录（state 与条目数）",
    same="备份台账与迁移台账不同表，互不覆盖",
    unit="entries 为条数；created_at 为秒级时间戳",
    post="{ok, backups:[{project,snapshot_id,created_at,entries,state,note}]}",
    order="读状态 → 成形台账",
    inp="无入参",
    shape="backups 列表",
    empty="无备份 → 空数组",
    codes="无自有错误码",
    entry="节点页备份块",
    consist="id nodes-backups ↔ nodes.backups",
    over={"Q.bound.list": ("全量返回，不截断", E)},
)

MIGRATIONS = read_base(
    judge="迁移记录 = 每次 reassign 落一条（from/to/epoch/state）",
    same="迁移记录与租约是两件事：租约只记当前持有者",
    unit="migrated_at 为秒级时间戳；epoch 为整数",
    post="{ok, migrations:[{project,from_node,to_node,reason,epoch,migrated_at,state,checkpoint,note}]}",
    order="读状态 → 成形台账",
    inp="无入参",
    shape="migrations 列表",
    empty="无迁移 → 空数组",
    codes="无自有错误码",
    entry="节点页迁移块",
    consist="id nodes-migrations ↔ nodes.migrations",
    over={"Q.bound.list": ("全量返回，不截断", E), "Q.bound.sort": ("按迁移时间升序", E)},
)

PROJ_NODE = read_base(
    judge="命中 = 该项目当前有 held 租约；无租约给 null",
    same="project_node 查当前归属，assignments 查全量归属",
    unit="expires_at 为秒级时间戳",
    post="{ok, assignment:{project,node,state,tier,epoch,expires_at} 或 null}",
    order="读状态 → 查 leases[project]",
    inp="project 必填",
    shape="assignment 或 null",
    empty="项目未绑定节点 → assignment=null",
    codes="无自有错误码",
    entry="工单执行前确认项目落点",
    consist="id nodes-project-node ↔ nodes.project_node",
)

REASSIGN = read_base(
    judge="迁移成功 = 旧租约释放、新节点按新 epoch 持有、迁移台账落一条",
    same="reassign 是 acquire 的换节点版本，epoch 必须 +1",
    unit="epoch 为整数；migrated_at 为秒级时间戳",
    post="{ok, lease, migration}",
    order="读状态 → 选候选节点 → 释放旧租约 → 签发新 epoch → 记台账",
    inp="project 必填；candidate/policy/reason 可选",
    shape="{ok, lease, migration}",
    empty="无可用候选 → 失败码，不半迁",
    codes="unknown_project、no_candidate、lease_held",
    entry="运维手动迁移与节点失联重调度",
    consist="id nodes-reassign ↔ nodes.reassign",
)

BIND = {
    "Q.term.judge": ("绑定成功 = 项目租约由目标节点持有，effects 把节点态落盘", E),
    "Q.term.same": ("= nodes.acquire + 落盘；绑定与续租是同一租约的不同动作", E),
    "Q.term.unit": ("ttl 为秒；epoch 为整数", E),
    "Q.act.post": ("{ok, lease, effects:[写节点态]}", E),
    "Q.act.hidden": ("写节点状态文件；不写项目档案", E),
    "Q.act.order": ("acquire 判定先于 apply 落盘", E),
    "Q.bound.input": ("project 与 node 必填；tier 可选", E),
    "Q.bound.list": ("单个项目单次绑定", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, lease, effects}", E),
    "Q.data.empty": ("无可用节点 → 失败码，不落空租约", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("ttl 缺省取节点值再取 30 秒", E),
    "Q.default.conflict": ("入参 ttl > 节点 lease_ttl > 全局 30 秒", E),
    "Q.fail.codes": ("unknown_node、node_lost、lease_held、missing_project_or_node", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("项目创建与工单派发前绑定", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("nodes 模块 owner", E),
    "Q.life.retire": ("绑定并入项目档案项时删除", E),
    "Q.compat.rename": ("改名断派发链，不兼容", E),
    "Q.consist.name": ("id node-bind ↔ nodes.acquire + runtime.apply", E),
}

CONF = {
    "Q.term.judge": ("配置成功 = 节点登记/刷新并落盘，回执给节点行", E),
    "Q.term.same": ("= nodes.register + 落盘；与 push 注册同一实现", E),
    "Q.term.unit": ("lease_ttl 为秒；容量为整数槽位", E),
    "Q.act.post": ("{ok, node, effects:[写节点态]}", E),
    "Q.act.hidden": ("写节点状态文件", E),
    "Q.act.order": ("校验 → register 合并 → apply 落盘", E),
    "Q.bound.input": ("id 与 endpoint 必填；capacity 必须是对象", E),
    "Q.bound.list": ("一次登记一个节点", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, node, effects}；校验失败给 errors 数组", E),
    "Q.data.empty": ("缺 id/endpoint → 四个校验码之一，不落脏记录", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("role 缺省 executor、transport 缺省 direct", E),
    "Q.default.conflict": ("入参优先，其次旧记录，最后代码缺省", E),
    "Q.fail.codes": ("node_not_object、missing_id、missing_endpoint、capacity_not_object", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("节点配置者对话与节点页登记", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("nodes 模块 owner", E),
    "Q.life.retire": ("节点登记并入部署脚本时删除", E),
    "Q.compat.rename": ("改名断登记入口，不兼容", E),
    "Q.consist.name": ("id node-configure ↔ nodes.register + runtime.apply", E),
}


def logtail(path):
    return {
        "Q.log.body": ("无独立日志行：节点状态表本身即台账", E),
        "Q.log.maxlen": ("无单条长度上限", E),
        "Q.log.rotate": ("无轮转", E),
        "Q.log.sensitive": ("节点真实地址不进只读视图，只落节点态文件", E),
        "Q.log.level": ("无级别", E),
        "Q.log.fields": ("节点行含 id/endpoint/role/capacity/last_seen", E),
        "Q.log.place": (path, E),
    }


for name, ans in [
    ("nodes-acquire", ACQUIRE), ("nodes-renew", RENEW), ("nodes-release", RELEASE),
    ("nodes-fence-check", FENCE), ("nodes-register", REGISTER), ("nodes-heartbeat", BEAT),
    ("nodes-push-register", PUSH_REG),
    ("nodes-list", LIST), ("nodes-entry", ENTRY), ("nodes-role", ROLE),
    ("nodes-backups", BACKUPS), ("nodes-migrations", MIGRATIONS),
    ("nodes-project-node", PROJ_NODE), ("nodes-reassign", REASSIGN),
]:
    print(name, apply(name, ans))

for name, base in [("node-bind", BIND), ("node-configure", CONF)]:
    ans = dict(base)
    ans.update(tail("agent/nodes/nodes.yaml"))
    ans.update(logtail("agent/nodes/nodes.yaml"))
    print(name, apply(name, ans))
