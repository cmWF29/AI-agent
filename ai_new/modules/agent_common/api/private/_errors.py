"""Common error type installed as ctx.ApiError by api. The http module converts errors to JSON responses."""
from __future__ import annotations


class ApiError(Exception):
    """Shared error type for all modules.

    Reject empty messages at the throw site. Otherwise a 200 response could contain
    {ok:false, error:"", code:"not_found"} and leave callers without a readable cause.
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
