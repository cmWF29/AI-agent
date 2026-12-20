"""Process output and timeout."""
import sys
from _public_contract import PublicApiCase


class TestExecRunnerTest(PublicApiCase):
    def test_public_route_contract(self):
        success = self.call("exec.run", {"argv": [sys.executable, "-c", "print('ready')"]})
        self.assertTrue(success["ok"])
        self.assertEqual(success["code"], 0)
        self.assertIn("ready", success["out"])
        timeout = self.call("exec.run", {"argv": [sys.executable, "-c", "import time; time.sleep(5)"],
                                        "timeout": 0.2})
        self.assertFalse(timeout["ok"])
        self.assertEqual(timeout["killed"], "timeout")

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('exec.run', {'argv': [sys.executable, '-c', "print('concurrent')"]}, workers=4, rounds=2)
