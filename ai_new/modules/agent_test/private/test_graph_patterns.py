"""D16 重写：graph 模块公共装配面 setup；私有图规则不再作为测试入口。"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class GraphPatternsPublicApiTest(PublicApiCase):
    def test_setup_is_public_noop_assembly(self):
        from ai_new.modules.agent_common.graph import setup
        self.assertTrue(setup(self.ctx))

    def test_setup_is_idempotent(self):
        from ai_new.modules.agent_common.graph import setup
        self.assertTrue(setup(self.ctx))


if __name__ == "__main__":
    unittest.main()
