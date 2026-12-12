"""D16 重写：D16 重写：cloud 公共提供方清单与非法端点保存拒绝。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestCloudGuardTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('cloud.providers', {}, [('keys', ['items']), ('type', 'items', 'list')]), ('cloud.profile_save', {'id': 'd16-bad-endpoint', 'company': 'co-d16', 'provider': 'stub', 'endpoint': 'not-a-url', 'credentials': {'access_key': 'k'}, 'categories': ['knowledge'], 'caller': {'scope': 'global', 'role': 'admin', 'session': 'd16'}}, [('eq', 'ok', False), ('eq', 'code', 'bad_endpoint')]), ('cloud.profile_list', {}, [('keys', ['items', 'active'])])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('cloud.providers', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
