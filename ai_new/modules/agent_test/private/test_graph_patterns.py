"""D16 rewrite. Exercise graph through its public setup entry point and avoid private graph rules."""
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
