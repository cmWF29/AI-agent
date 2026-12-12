# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_w2.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""写面 W2：auth-login / auth-change-password / cloud 四写 / cloud-sync-run / ops-export / archive-gc。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402
from _rb import rb  # noqa: E402
from _wt import tail  # noqa: E402

E = "expect:1"

LOGIN = {
    "Q.term.judge": ("登录成功 = 密码校验通过并落一份会话文件", E),
    "Q.term.same": ("login 建会话，logout 删会话，status 查会话", E),
    "Q.term.unit": ("会话有效期为秒；时间为 ISO8601", E),
    "Q.act.post": ("{ok, user, session} + 写会话 effects", E),
    "Q.act.hidden": ("写会话文件（含签发时间与到期）", E),
    "Q.act.order": ("读口令哈希 → 校验 → 建会话 → 写盘", E),
    "Q.bound.input": ("password 必填；用户名缺省单用户", E),
    "Q.bound.list": ("一次一个会话", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, user, session:{path,expires_at}}", E),
    "Q.data.empty": ("密码错 → bad_credentials 401", E),
    "Q.data.encoding": ("UTF-8", E),
    "Q.default.silent": ("首启未设密码时用初始口令并在日志提醒", E),
    "Q.default.conflict": ("环境变量口令优先于文件", E),
    "Q.fail.codes": ("bad_credentials 401、locked 429（连续失败）", E),
    "Q.fail.silent": ("密码比对失败不落明文、不区分用户不存在", E),
    "Q.trig.entry": ("登录页", E),
    "Q.auth.who": ("登录入口本身免鉴权，其余接口靠会话", E),
    "Q.life.owner": ("auth 模块 owner", E),
    "Q.life.retire": ("改用外部 SSO 时删除", E),
    "Q.compat.rename": ("改名断登录页，不兼容", E),
    "Q.consist.name": ("id auth-login ↔ auth.login", E),
}

CHPWD = rb(
    judge="改密成功 = 旧密码校验通过且新密码已落盘",
    same="改密需要旧密码，登入只需要密码",
    post="{ok, changed:true}",
    shape="{ok, changed}",
    empty="旧密码错 → bad_credentials 401",
    codes="bad_credentials 401、weak_password 400",
    entry="「我的」页改密表单",
    consist="id auth-change-password ↔ auth.change_password",
    owner="auth",
    order="校验旧密 → 校验强度 → 写新哈希",
    inp="old_password 与 new_password 必填",
    hidden="有副作用：改写口令哈希文件",
    unit="无计数单位",
)

C_SAVE = {
    "Q.term.judge": ("保存成功 = profile 写入 profiles.yaml 且项通过校验", E),
    "Q.term.same": ("save 建/改档，switch 只切 active", E),
    "Q.term.unit": ("容量与超时为整数；时间为 ISO8601", E),
    "Q.act.post": ("profile 视图 + 写盘 effects", E),
    "Q.act.hidden": ("写 profiles.yaml；不主动测连通", E),
    "Q.act.order": ("校验项 → profile_save → 写盘", E),
    "Q.bound.input": ("name/provider/endpoint 必填；凭证项可选", E),
    "Q.bound.list": ("一次一个 profile", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, profile:{name,provider,endpoint,root,scope}}", E),
    "Q.data.empty": ("缺项 → 400，不落半档", E),
    "Q.data.encoding": ("UTF-8 YAML；凭证只落掩码", E),
    "Q.default.silent": ("root 缺省空；scope 缺省全量", E),
    "Q.default.conflict": ("入参优先于既有档", E),
    "Q.fail.codes": ("bad_profile 400、provider_unknown 400", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("云端配置者对话", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("cloud 模块 owner", E),
    "Q.life.retire": ("并入 configure 时删除", E),
    "Q.compat.rename": ("改名断配置链，不兼容", E),
    "Q.consist.name": ("id cloud-profile-save ↔ cloud.profile_save", E),
}

C_SWITCH = {
    "Q.term.judge": ("切换成功 = active 标记指向该 profile", E),
    "Q.term.same": ("switch 只改 active，save 才改内容", E),
    "Q.term.unit": ("无计数单位", E),
    "Q.act.post": ("{ok, active} + 写盘 effects", E),
    "Q.act.hidden": ("写 profiles.yaml 的 active 项", E),
    "Q.act.order": ("查档 → 置 active → 写盘", E),
    "Q.bound.input": ("name 必填", E),
    "Q.bound.list": ("一次一个", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, active}", E),
    "Q.data.empty": ("profile 不存在 → not_found 404", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("无默认 profile", E),
    "Q.default.conflict": ("active 唯一，后切覆盖", E),
    "Q.fail.codes": ("not_found 404", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("云端配置页切换", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("cloud 模块 owner", E),
    "Q.life.retire": ("并入 configure 时删除", E),
    "Q.compat.rename": ("改名断切换，不兼容", E),
    "Q.consist.name": ("id cloud-profile-switch ↔ cloud.profile_switch", E),
}

C_DEL = {
    "Q.term.judge": ("删除成功 = profile 从 profiles.yaml 移除；删 active 时一并清标记", E),
    "Q.term.same": ("delete 删档，switch 只切", E),
    "Q.term.unit": ("无计数单位", E),
    "Q.act.post": ("{ok, removed:true} + 写盘 effects", E),
    "Q.act.hidden": ("写 profiles.yaml", E),
    "Q.act.order": ("查档 → 移除 → 若为 active 清标记 → 写盘", E),
    "Q.bound.input": ("name 必填", E),
    "Q.bound.list": ("一次一个", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, name, removed}", E),
    "Q.data.empty": ("不存在 → not_found 404", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("无默认", E),
    "Q.default.conflict": ("无 config 项", E),
    "Q.fail.codes": ("not_found 404", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("云端配置页删除", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("cloud 模块 owner", E),
    "Q.life.retire": ("并入 configure 时删除", E),
    "Q.compat.rename": ("改名断删除，不兼容", E),
    "Q.consist.name": ("id cloud-profile-delete ↔ cloud.profile_delete", E),
}

C_CONF = {
    "Q.term.judge": ("配置成功 = profile 落盘并切成 active（save + switch 两步都成）", E),
    "Q.term.same": ("configure 是 save+switch 的组合入口", E),
    "Q.term.unit": ("无计数单位", E),
    "Q.act.post": ("profile 视图 + 两批写盘 effects", E),
    "Q.act.hidden": ("写 profiles.yaml 两次（内容与 active）", E),
    "Q.act.order": ("profile_save 必须先于 profile_switch", E),
    "Q.bound.input": ("name/provider/endpoint 必填", E),
    "Q.bound.list": ("一次一个 profile", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, profile, active}", E),
    "Q.data.empty": ("项缺失 → 400，不切 active", E),
    "Q.data.encoding": ("UTF-8 YAML", E),
    "Q.default.silent": ("scope 缺省全量", E),
    "Q.default.conflict": ("入参优先", E),
    "Q.fail.codes": ("bad_profile 400、provider_unknown 400", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("云端配置者对话（收口径后一次落）", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("cloud 模块 owner", E),
    "Q.life.retire": ("并入 profile-save 的自动切换时删除", E),
    "Q.compat.rename": ("改名断对话链，不兼容", E),
    "Q.consist.name": ("id cloud-configure ↔ profile_save + profile_switch", E),
}

C_SYNC = {
    "Q.term.judge": ("同步成功 = plan 里的动作全部执行且记账一致", E),
    "Q.term.same": ("sync-run 执行 plan，plan 只算", E),
    "Q.term.unit": ("字节数为整数；耗时秒", E),
    "Q.act.post": ("{ok, done:[{action,path}], failed:[], bytes} + 写盘 effects", E),
    "Q.act.hidden": ("读写远端、写本地同步记账", E),
    "Q.act.order": ("读 plan → 逐条执行 → 记账 → 写盘", E),
    "Q.bound.input": ("project 或 profile 必填；dry_run 可选", E),
    "Q.bound.list": ("按 plan 全量执行，单条失败不中断整轮", E),
    "Q.bound.sort": ("按 action 分组：先 upload 再 download 后 delete", E),
    "Q.data.shape": ("{ok, done, failed, bytes}", E),
    "Q.data.empty": ("plan 为空 → 空执行成功", E),
    "Q.data.encoding": ("UTF-8；路径为相对根", E),
    "Q.default.silent": ("dry_run 缺省 false", E),
    "Q.default.conflict": ("无第二处默认", E),
    "Q.fail.codes": ("no_profile 400、remote_error 502", E),
    "Q.fail.silent": ("单条失败进 failed，不中断整轮", E),
    "Q.trig.entry": ("云端同步按钮与定时同步", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("cloud 模块 owner", E),
    "Q.life.retire": ("并入 plan 的即时执行时删除", E),
    "Q.compat.rename": ("改名断同步链，不兼容", E),
    "Q.consist.name": ("id cloud-sync-run ↔ cloud.sync_run", E),
}

EXPORT = {
    "Q.term.judge": ("导出成功 = 打包文件落在 exports 下且可下载", E),
    "Q.term.same": ("导出是打包归档，同步是把文件推到云端", E),
    "Q.term.unit": ("包大小为字节；名称为时间戳串", E),
    "Q.act.post": ("{ok, path, bytes}", E),
    "Q.act.hidden": ("在 exports 下写 zip；不删源数据", E),
    "Q.act.order": ("clock.now → export_path → store.archive", E),
    "Q.bound.input": ("name 可选，缺省按时间戳", E),
    "Q.bound.list": ("一次一个包", E),
    "Q.bound.sort": ("不适用", E),
    "Q.data.shape": ("{ok, path, bytes}", E),
    "Q.data.empty": ("无可导出模块 → 400", E),
    "Q.data.encoding": ("zip 二进制；名称为 ASCII 时间戳", E),
    "Q.default.silent": ("name 缺省 data-YYYYMMDD-HHMM.zip", E),
    "Q.default.conflict": ("无第二处默认", E),
    "Q.fail.codes": ("bad_module 400、archive_failed 500", E),
    "Q.fail.silent": ("不吞异常", E),
    "Q.trig.entry": ("运维页「导出数据」", E),
    "Q.auth.who": ("对外 API；HTTP 需 token", E),
    "Q.life.owner": ("ops 模块 owner", E),
    "Q.life.retire": ("并入通用备份时删除", E),
    "Q.compat.rename": ("改名断导出按钮，不兼容", E),
    "Q.consist.name": ("id ops-export ↔ ops.export_path + store.archive", E),
}

GC = {
    "Q.term.judge": ("回收 = 超过保留策略的归档段被压缩且统计更新", E),
    "Q.term.same": ("gc 压缩归档段，sync 推云端，两件事", E),
    "Q.term.unit": ("字节为整数；段数为整数", E),
    "Q.act.post": ("{ok, scanned, compressed, stats}", E),
    "Q.act.hidden": ("压缩段文件、更新索引", E),
    "Q.act.order": ("scan 找候选 → compress → stats 汇总", E),
    "Q.bound.input": ("无必填入参；保留策略来自配置", E),
    "Q.bound.list": ("按段处理，全量扫", E),
    "Q.bound.sort": ("按段时间升序（老的先压）", E),
    "Q.data.shape": ("{ok, scanned, compressed, stats:{ratio,bytes}}", E),
    "Q.data.empty": ("无候选 → scanned 0、compressed 0", E),
    "Q.data.encoding": ("UTF-8 索引；段为二进制压缩块", E),
    "Q.default.silent": ("未配置保留策略时不压缩", E),
    "Q.default.conflict": ("配置优先于代码缺省", E),
    "Q.fail.codes": ("无自有错误码；单段失败跳过", E),
    "Q.fail.silent": ("单段压缩失败跳过并保留原段", E),
    "Q.trig.entry": ("定时回收与手工触发", E),
    "Q.auth.who": ("内部定时与对外 API；HTTP 需 token", E),
    "Q.life.owner": ("archive 模块 owner", E),
    "Q.life.retire": ("归档改为对象存储时删除", E),
    "Q.compat.rename": ("改名断回收链，不兼容", E),
    "Q.consist.name": ("id archive-gc ↔ archive.scan/compress/stats", E),
}

def logtail(path):
    return {
        "Q.log.body": ("无独立日志行：该档本身即台账", E),
        "Q.log.maxlen": ("无单条长度上限", E),
        "Q.log.rotate": ("无轮转", E),
        "Q.log.sensitive": ("不脱敏：凭证只存掩码，其余原文", E),
        "Q.log.level": ("无级别", E),
        "Q.log.fields": ("条目含 at/action/归属", E),
        "Q.log.place": (path, E),
    }


for name, base, path in [
    ("auth-login", LOGIN, "agent/auth/session.yaml"),
    ("cloud-profile-save", C_SAVE, "agent/cloud/profiles.yaml"),
    ("cloud-profile-switch", C_SWITCH, "agent/cloud/profiles.yaml"),
    ("cloud-profile-delete", C_DEL, "agent/cloud/profiles.yaml"),
    ("cloud-configure", C_CONF, "agent/cloud/profiles.yaml"),
    ("cloud-sync-run", C_SYNC, "agent/cloud/<project>/sync.yaml"),
    ("ops-export", EXPORT, "agent/exports/<name>.zip"),
    ("archive-gc", GC, "agent/archive/<seg>.gz"),
]:
    ans = dict(base)
    ans.update(tail(path))
    ans.update(logtail(path))
    print(name, apply(name, ans))

print("auth-change-password", apply("auth-change-password", CHPWD))
