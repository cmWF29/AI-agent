# -*- coding: utf-8 -*-
"""最小复现：验证 caller 隐式补全是否发生身份串味 / 空身份全放行。

不启动整个应用，只拿 Registry 本体跑，避免被装配细节淹没。
"""
import sys, threading
sys.path.insert(0, r"E:\AI\hive-ai")

from ai_new.modules.agent_common.api.private import _registry as R


class ApiErr(Exception):
    def __init__(self, msg, code="", status=500):
        super().__init__(msg)
        self.code, self.status = code, status


class FakeMd:
    def exists(self, name): return False
    def read_text(self, name): return "{}"


class FakeStorage:
    def own(self, path): return FakeMd()


class FakeCodec:
    def yaml_decode(self, text): return {"value": {}}


class Ctx:
    ApiError = ApiErr
    cfg = {}
    loaded = {}
    storage = FakeStorage()
    codec = FakeCodec()


reg = R.Registry(Ctx())
seen = {}


def inner(ctx, payload):
    seen["inner_scope"] = R._SCOPE.get() or "<空>"
    return {"who": seen["inner_scope"]}


def outer(ctx, payload):
    seen["outer_scope"] = R._SCOPE.get() or "<空>"
    # 模块内部不传 caller（也就是全仓 593 处的写法）
    return reg.call("b.inner", {}, caller=None)


def outer_explicit(ctx, payload):
    # 显式冒充 platform 身份
    return reg.call("b.inner", {}, caller="platform:http")


reg.register("a.outer", outer)
reg.register("a.outer_explicit", outer_explicit)
reg.register("b.inner", inner)

print("=== 用例1：需求引擎以 demand_engine 身份进入 a.outer，a.outer 不传 caller 调 b.inner ===")
reg.call("a.outer", {}, caller="demand_engine", direct=True)
print("  a.outer 执行时 _SCOPE =", seen["outer_scope"])
print("  b.inner 执行时 _SCOPE =", seen["inner_scope"], " ← 应该是 b，实际是 a 的身份")

print("\n=== 用例2：在没有任何 handler 包裹的普通线程里调（模拟后台线程/定时器/线程池） ===")
res = {}
def bg():
    res["who"] = reg.call("b.inner", {}, caller=None)   # 不传 caller
t = threading.Thread(target=bg); t.start(); t.join()
print("  b.inner 执行时 _SCOPE =", res["who"].get("who"), " ← 空身份被补成 platform:boot")

print("\n=== 用例3：_implicit_caller 在空作用域下的返回值 ===")
R._SCOPE.set("")
print("  _implicit_caller() =", reg._implicit_caller())

print("\n=== 用例4：显式写 caller='platform:http' 直调业务路由，是否被拦 ===")
try:
    reg.call("a.outer_explicit", {}, caller="demand_engine", direct=True)
    print("  未被拦截：platform:http 直调 b.inner 成功")
except ApiErr as e:
    print("  被拦截:", e.code, e)
