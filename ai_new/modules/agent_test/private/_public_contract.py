"""Offline module integration against a fresh copy of the source definitions."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from _fixtures import stage, write_config
from ai_new.modules.agent_common.boot.private._boot import Context, _build


class PublicApiCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name)
        stage(root)
        write_config(root, {"server": {"host": "127.0.0.1", "port": 0}})
        cls.enterClassContext(patch.dict(os.environ, AI_NEW_DATA=str(root)))
        cls.ctx = Context(root)
        _build(cls.ctx, start_phase=False)
        cls.addClassCleanup(cls.ctx.http.server_close)

    def call(self, route, payload):
        return self.ctx.api.call(route, payload, caller=None)

    def assertConcurrentRead(self, route, payload, workers=4, rounds=4):
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(self.call, route, payload) for _ in range(workers * rounds)]
            for future in futures:
                self.assertIsInstance(future.result(), (dict, list), route)
