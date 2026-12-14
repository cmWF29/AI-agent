"""Define the shared client and server wire protocol.

A frame contains a four-byte network-order length prefix
and a UTF-8 flow-style YAML message such as {v: 1, token:
"...", route: "module.fn", payload: {...}}. Responses also
use flow style, either {ok: true, result: ...} or {ok:
false, error, code}. Version v provides one extension point
for compression, fragmentation and idempotency keys.

Socket frames always use seq 0. Shared memory mailboxes distinguish
request and reply pairs with seq so callers cannot read stale replies.
"""
from __future__ import annotations

import struct

VERSION = 1
HDR = struct.Struct("!ii")      # (length, seq)
LEN = struct.Struct("!i")       # Length prefix for socket frames
MAX_PAYLOAD = 512 * 1024        # Exceeding the frame limit is a protocol error.


def pack(codec, route, payload, token="", seq=0, trace=""):
    """Build a request containing the route, payload, token and trace identity.

    Include trace only when set. Direct in-process calls send no cross-channel messages and leave the protocol unchanged.
    """
    rec = {"v": VERSION, "route": route, "payload": payload or {}}
    if token:
        rec["token"] = token
    if trace:
        rec["trace"] = str(trace)
    return codec.yaml_encode_flow(rec)["text"].encode("utf-8")


def unpack(codec, text):
    """Decode a request or reply into a dict. Raise on invalid structure so callers can report protocol errors."""
    return (codec.yaml_decode(text or "{}")["value"] or {})


def send_frame(sock, body):
    """Send a length prefix followed by one frame."""
    sock.sendall(LEN.pack(len(body)) + body)


def read_frame(sock, exhausted=None):
    """Read one frame. Return None on early disconnect and leave error semantics to the caller."""
    head = b""
    while len(head) < 4:
        chunk = sock.recv(4 - len(head))
        if not chunk:
            return None
        head += chunk
    length = LEN.unpack(head)[0]
    if length <= 0 or length > MAX_PAYLOAD:
        return None
    data = b""
    while len(data) < length:
        chunk = sock.recv(length - len(data))
        if not chunk:
            return None
        data += chunk
    return data
