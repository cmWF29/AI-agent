"""节点出网 push 通道必须是公开入口：跨机部署时节点拿不到会话票据。

契约来源：``nodes-push-register`` 的 Q.auth.who —— 「节点侧调用：公共令牌常量时间
比对；期望密钥为空时放行（本机开发）」。若 push 路由被会话闸挡住，节点注册/心跳
在开了鉴权的部署上永远 401，多节点调度退化成单机（🔴 跨机实测：VPS 8788 开鉴权后
``scripts/node_agent.py`` 注册被拒 unauthorized）。

这里锁的是入口分层：push 两条是公开面，其余 nodes 写入口仍必须过会话。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.http.private import _server  # noqa: E402


class PublicNodeChannelTest(unittest.TestCase):
    """push 通道在公开面；节点身份由 nodes 模块用共享密钥校验。"""

    def test_push_routes_are_public(self):
        for path in ("/api/rpc/nodes/push_register", "/api/rpc/nodes/push_heartbeat"):
            self.assertIn(path, _server._PUBLIC_API, path)

    def test_other_node_writes_stay_behind_session(self):
        for path in ("/api/rpc/nodes/register", "/api/rpc/nodes/heartbeat",
                     "/api/rpc/nodes/acquire", "/api/rpc/nodes/reassign"):
            self.assertNotIn(path, _server._PUBLIC_API, path)

    def test_public_push_routes_are_post_only(self):
        # GET 面只留无副作用入口：注册/心跳都是写，不能出现在 GET 名单里。
        for path in ("/api/rpc/nodes/push_register", "/api/rpc/nodes/push_heartbeat"):
            self.assertNotIn(path, _server._GET_API, path)


if __name__ == "__main__":
    unittest.main()