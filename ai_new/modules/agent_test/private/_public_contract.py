"""Offline module integration against a fresh copy of the source definitions."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from _fixtures import stage, write_config
from ai_new.modules.agent_common.boot.private._boot import Context, _build
from hive_policy import policy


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

    def concurrent_reads(self, route, batches):
        """Rendezvous inside the registered handler, then call its original implementation."""
        entry = self.ctx.api.route(route)
        original = entry["fn"]
        workers = len(batches[0])
        self.assertGreater(workers, 1)
        timeout = policy.acceptance.join_seconds
        entered = []
        if entry["is_async"]:
            ready = asyncio.Barrier(workers)

            async def overlap(ctx, payload):
                entered.append(payload)
                await asyncio.wait_for(ready.wait(), timeout)
                return await original(ctx, payload)
        else:
            ready = threading.Barrier(workers, timeout=timeout)

            def overlap(ctx, payload):
                entered.append(payload)
                ready.wait()
                return original(ctx, payload)

        with patch.dict(entry, fn=overlap), ThreadPoolExecutor(max_workers=workers) as pool:
            results = []
            for batch in batches:
                self.assertEqual(len(batch), workers)
                entered.clear()
                futures = [pool.submit(self.call, route, payload.copy()) for payload in batch]
                results.extend(f.result() for f in futures)
                self.assertCountEqual(entered, batch, route)
        return results
