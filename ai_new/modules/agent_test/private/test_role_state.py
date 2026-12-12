"""D16 重写：D16 重写：tickets 公共工单视图、角色与会话流程计划。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestRoleStateTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('tickets.view', {}, [('keys', ['id', 'status', 'children', 'roles', 'history'])]), ('tickets.roles', {}, [('isinstance', 'dict')]), ('sessions.flow_plan', {}, [('eq', 'verdict', 'pass')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('tickets.view', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
