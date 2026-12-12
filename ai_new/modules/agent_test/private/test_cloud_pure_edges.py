"""D16 重写：D16 重写：cloud 公共提供方、profile 列表与状态视图。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestCloudPureEdgesTest(PublicApiCase):
    def test_public_route_contract(self):
        # cloud-status Q.data.shape：顶层固定 profile/last_run/pending 三键；
        # 未配置时 profile=None、last_run={}、pending=0，不再外抛 active/configured/counts。
        self.assertSteps([('cloud.providers', {}, [('keys', ['items'])]),
                          ('cloud.profile_list', {}, [('keys', ['items', 'active'])]),
                          ('cloud.status', {}, [('keys', ['profile', 'last_run', 'pending']),
                                                 ('eq', 'profile', None),
                                                 ('eq', 'pending', 0)])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('cloud.profile_list', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
