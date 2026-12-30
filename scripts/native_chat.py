"""Stream Qwen3 native calls through the resident llama.cpp sampler on loopback."""
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import sys

if __package__:
    from .pc_model import PORTS, SETTINGS, request_bytes
else:
    from pc_model import PORTS, SETTINGS, request_bytes

from ai_new.modules.agent_common.llm import native_prompt, native_sampling, thinking_markers, verified_native
from hive_policy import module_text, policy


def _json(item):
    return json.dumps(item, ensure_ascii=False, allow_nan=False)


def completion(request):
    """Reject stale requests before contacting the resident. Never weaken a grammar."""
    options = request["options"]
    markers = SETTINGS["tool_delimiters"]
    expected = native_sampling(request.get("tools"), markers, request.get("think"),
                               policy.pc.decoder, options.get("temperature"))
    if (not SETTINGS["native"] or request["model"] != SETTINGS["models"]["/api/chat"]
            or request.get("stream") is not True or request.get("native") != expected
            or any(options.get(key) != val for key, val in SETTINGS["warmup"]["options"].items())
            or "tools" in request and "format" in request):
        raise ValueError(module_text("agent_common/llm", "native_mismatch"))
    body = dict(request["native"], prompt=native_prompt(request, markers, json), stream=True, return_tokens=True,
                cache_prompt=policy.pc.decoder.cache_prompt)
    if "num_predict" in options:
        body["n_predict"] = options["num_predict"]
    if request.get("format"):
        body["json_schema"] = request["format"]
    return body


def _calls(block, markers):
    """Read one JSON value per Qwen call. A tag inside a string is data."""
    def distinct(pairs):
        values = dict(pairs)
        if len(values) != len(pairs):
            raise ValueError()
        return values

    decoder = json.JSONDecoder(object_pairs_hook=distinct)
    calls = []
    pos = 0

    def space():
        nonlocal pos
        while pos < len(block) and block[pos] in " \r\n\t":
            pos += 1

    while True:
        space()
        fn, pos = decoder.raw_decode(block, pos)
        if (not isinstance(fn, dict) or set(fn) != {"name", "arguments"}
                or not isinstance(fn["name"], str) or not fn["name"]
                or not isinstance(fn["arguments"], dict)):
            raise ValueError()
        space()
        if not block.startswith(markers["end"], pos):
            raise ValueError()
        pos += len(markers["end"])
        calls.append(dict(type="function", function=dict(index=len(calls), **fn)))
        space()
        if pos == len(block):
            return calls
        if not block.startswith(markers["start"], pos):
            raise ValueError()
        pos += len(markers["start"])


def _timings(item):
    result = {}
    timings = item.get("timings") or {}
    for key, target in (("prompt_ms", "prompt_eval_duration"), ("predicted_ms", "eval_duration")):
        if key in timings:
            duration_ms = timings[key]
            result[target] = round(duration_ms * 1_000_000)
    total, used, cached = item.get("tokens_evaluated"), timings.get("prompt_n"), timings.get("cache_n")
    if type(total) is int:
        result["prompt_eval_count"] = total
        if type(cached) is int and 0 <= cached <= total and (used is None or used == total - cached):
            result["prompt_eval_cached_count"] = cached
        elif cached is None and type(used) is int and 0 <= used <= total:
            result["prompt_eval_cached_count"] = total - used
    result["eval_count"] = item.get("tokens_predicted", timings.get("predicted_n"))
    return result


def stream(body, events):
    """Preserve raw sampler evidence. Only an actual native start token opens a call."""
    markers = SETTINGS["tool_delimiters"]
    opening, closing = thinking_markers()
    # Until the first boundary, Qwen can still close an implicit thought.
    # Do not send its prefix to visible-text callbacks, even temporarily.
    pending = [] if opening in body["preserved_tokens"] else None
    thought = False
    token = None
    block = []
    for index, item in enumerate(events):
        message = dict(role="assistant", content="")
        event = dict(done=False, message=message, decoder_event=item)
        if not index:
            event["decoder_request"] = body
        if item.get("error"):
            yield from pending or ()
            event.update(done=True, error=item["error"])
            yield event
            return
        piece = item.get("content") or ""
        tool_start = "grammar" in body and piece == markers["start"] and len(item.get("tokens", [])) == 1
        if pending is not None:
            implicit = piece == closing and item.get("tokens") == [policy.pc.decoder.thinking_end_token]
            if not (implicit or piece == opening or tool_start or item.get("stop")):
                pending.append(event)
                continue
            channel = "thinking" if implicit else "content"
            for prior in pending:
                prior["message"][channel] = prior["decoder_event"].get("content") or ""
                yield prior
            pending = None
            if implicit:
                piece = ""
        if token is not None:
            block.append(piece)
        elif thought:
            if piece == closing:
                thought = False
            else:
                message["thinking"] = piece
        elif piece == opening and opening in body["preserved_tokens"]:
            thought = True
        elif tool_start:
            token = item["tokens"][0]
            event["tool_start_token"] = token
        else:
            message["content"] = piece
        if not item.get("stop"):
            yield event
            continue
        settings = item.get("generation_settings", {})
        limited = item.get("stop_type") == "limit" or item.get("stopped_limit") or item.get("truncated")
        event.update(done=True, done_reason="length" if limited else "stop", **_timings(item))
        if not verified_native(body, settings, token):
            event["error"] = module_text("agent_common/llm", "native_incomplete")
        elif not limited and thought:
            event["error"] = module_text("agent_common/llm", "native_thought")
        elif not limited:
            try:
                if token is not None:
                    message["tool_calls"] = _calls("".join(block), markers)
            except ValueError:
                event["error"] = module_text("agent_common/llm", "native_parse")
        yield event
        return
    yield from pending or ()
    yield dict(done=True, error=module_text("agent_common/llm", "native_incomplete"))


def _events(response):
    for raw in response:
        line = raw.strip()
        if line.startswith(b"data:"):
            data = line.removeprefix(b"data:").strip()
            if data == b"[DONE]":
                return
            yield json.loads(data)


class Native(BaseHTTPRequestHandler):
    """Bind the managed model on loopback. No fallback or retry on a broken stream."""
    timeout = SETTINGS["timeout"]
    disable_nagle_algorithm = True

    def log_message(self, *args):
        pass

    def _reply(self, status, body):
        data = _json(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path not in ("/health", "/api/ps"):
            return self.send_error(404)
        upstream = HTTPConnection("127.0.0.1", PORTS["decoder"], timeout=SETTINGS["resident"]["probe_timeout"])
        try:
            upstream.request("GET", "/health")
            response = upstream.getresponse()
            if response.status != 200:
                return self.send_error(response.status)
            model = SETTINGS["models"]["/api/chat"]
            self._reply(response.status, dict(models=[dict(model=model, name=model)])
                        if self.path == "/api/ps" else dict(status="ok"))
        except (HTTPException, OSError):
            self.send_error(503)
        finally:
            upstream.close()

    def do_POST(self):
        if self.path != "/api/chat":
            return self.send_error(404)
        try:
            size = request_bytes(self.headers)
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError()
            body = completion(json.loads(raw))
        except (TypeError, KeyError, AttributeError, ValueError):
            return self.send_error(400, module_text("agent_common/llm", "native_mismatch"))
        upstream = HTTPConnection("127.0.0.1", PORTS["decoder"], timeout=self.timeout)
        started = False
        try:
            upstream.request("POST", "/completion", _json(body).encode(), {"Content-Type": "application/json"})
            response = upstream.getresponse()
            if response.status != 200:
                return self._reply(response.status, dict(error=response.read().decode("utf-8", "replace")))
            self.send_response(response.status)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            started = True
            for event in stream(body, _events(response)):
                self.wfile.write((_json(event) + "\n").encode())
        except (HTTPException, OSError, ValueError) as exc:
            if not started:
                self.send_error(502, module_text("agent_common/llm", "native_unavailable", detail=str(exc)))
        finally:
            upstream.close()


if __name__ == "__main__":
    if not SETTINGS["native"]:
        sys.exit(module_text("agent_common/llm", "native_mismatch"))
    with ThreadingHTTPServer(("127.0.0.1", PORTS["native"]), Native) as server:
        server.serve_forever()
