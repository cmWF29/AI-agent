"""Keep outbound node push routes public because remote nodes lack session tickets.

Under nodes-push-register Q.auth.who, compare the shared token in constant time and
permit an empty expected secret for local development. A session gate would return 401
on registration and heartbeats with authentication enabled, reducing scheduling to one
host. On VPS port 8788 scripts/node_agent.py registration failed with unauthorized.

Both push routes are public. All other node writes still require sessions.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.http.private import _server  # noqa: E402


class PublicNodeChannelTest(unittest.TestCase):
    """Push is public. Nodes authenticates the caller with the shared secret."""

    def test_push_routes_are_public(self):
        for path in ("/api/rpc/nodes/push_register", "/api/rpc/nodes/push_heartbeat"):
            self.assertIn(path, _server._PUBLIC_API, path)

    def test_other_node_writes_stay_behind_session(self):
        for path in ("/api/rpc/nodes/register", "/api/rpc/nodes/heartbeat",
                     "/api/rpc/nodes/acquire", "/api/rpc/nodes/reassign"):
            self.assertNotIn(path, _server._PUBLIC_API, path)

    def test_public_push_routes_are_post_only(self):
        # Only side-effect-free routes may use GET. Registration and heartbeats both write state.
        for path in ("/api/rpc/nodes/push_register", "/api/rpc/nodes/push_heartbeat"):
            self.assertNotIn(path, _server._GET_API, path)


if __name__ == "__main__":
    unittest.main()