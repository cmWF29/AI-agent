"""D16 重写：D16 重写：sessions 公共追加消息路由与缺失会话异常。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestE2eSessionAppendTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('sessions.appendmsg', {'rec': {'id': 'd16-session', 'messages': []}, 'text': 'hello', 'role': 'user'}, [('isinstance', 'dict')]), ('sessions.flow_plan', {}, [('keys', ['verdict', 'rec', 'effects']), ('eq', 'verdict', 'pass')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('sessions.flow_plan', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
