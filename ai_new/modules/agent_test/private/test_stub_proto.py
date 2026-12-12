"""D16 重写：D16 重写：llm.chat 公共协议入口与 codec SSE 解码契约。

只断言模块 __init__ 导出的公共路由/函数契约；不导入 private 下划线实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestStubProtoTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('llm.chat', {'messages': [{'role': 'user', 'content': 'ping'}]}, [('isinstance', 'dict')]), ('codec.sse_decode', {'text': 'data: {"choices":[]}\n\n'}, [('isinstance', 'dict')])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('llm.chat', {'messages': [{'role': 'user', 'content': 'ping'}]}, workers=2, rounds=1)


if __name__ == "__main__":
    unittest.main()
