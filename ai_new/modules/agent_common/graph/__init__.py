"""图模式模块装配入口。

当前公共面只有 setup(ctx)：graph 不注册 API 路由，也不导出私有纯函数。
"""
from __future__ import annotations


def setup(ctx):
    return True
