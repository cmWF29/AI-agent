"""统一错误类型。由 api 模块装配到 ctx.ApiError，http 模块负责转成 JSON 响应。"""
from __future__ import annotations


class ApiError(Exception):
    """跨模块统一错误。

    ``message`` 不许为空：空串错误会以 ``{ok:false, error:"", code:"not_found"}`` 的形式
    混在 200 响应里，调用方只能看见"失败"却拿不到任何可读原因。与其静默，不如在抛出处就炸掉。
    """

    def __init__(self, message, code="error", status=400, payload=None):
        text = str(message if message is not None else "").strip()
        if not text:
            raise ValueError("ApiError 的 message 不能为空；失败必须带可读原因（code=%s）" % code)
        super().__init__(text)
        self.message = text
        self.code = code
        self.status = status
        self.payload = payload
