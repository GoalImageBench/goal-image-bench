"""Claude Code 2.1.358. Time Messages SSE at the client's private loopback gateway.

This CLI can dispatch before message_stop and waits for the HTTP body to end.
Keep Claude's own authentication and request bytes. Never persist headers or payloads.
"""
from contextlib import closing, contextmanager
from dataclasses import replace
from http.client import HTTPConnection, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import secrets
from threading import Lock, Thread
import time
from urllib.parse import urlsplit

from .adapter import InferenceEnded, InferenceStarted, ToolCallEmitted
from .evidence import calibrate, utc_ns


VERSION = "2.1.358"
PREFIX = "mcp__robot__"


class ClaudeError(ValueError):
    """Only non-sensitive diagnostics may reach the permanent audit."""


def decode_json(raw, source):
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        offset = exc.pos if isinstance(exc, json.JSONDecodeError) else exc.start
        raise ClaudeError(f"Invalid Claude {source} ({type(exc).__name__}, length={len(raw)}, offset={offset})") from None


class Transcript:
    """Join the model stream to native tool results and the CLI's terminal decision."""

    def __init__(self, agent):
        self.agent = agent
        self.ev = agent.evaluation
        self.attempt = 0
        self.last = None
        self.calls = {}
        self.local = set()
        self.messages = set()
        self.stop_reason = None
        self.seen = set()
        self.delivered = set()
        self.initialized = False
        self.skew, self.offset = min(calibrate() for _ in range(8))

    def _result_time(self, cid, stamp, observed):
        # The CLI timestamps creation of its user envelope. Draining a large
        # image from stdout can finish after the next RPC has already arrived.
        if not isinstance(stamp, str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", stamp):
            raise ClaudeError("Missing or invalid Claude result timestamp")
        skew, offset = calibrate()
        if not getattr(self.ev, "serial_ssh", False) and 2 * abs(offset - self.offset) > skew + self.skew + 2:
            raise ClaudeError("Claude wall/monotonic clock mapping changed")
        tick = utc_ns(stamp) + self.offset
        # JS Date has millisecond resolution. Intersect that tick with the
        # independently witnessed RPC interval, before looking at any later
        # dispatch. Use its lower bound consistently, even for sub-ms tools.
        with self.ev.lock:
            matches = [rpc for rpc, (_, call, _) in self.ev.bindings.items() if call == cid]
            if len(matches) != 1 or matches[0] not in self.ev.returned:
                raise ClaudeError("Missing unique Claude RPC return")
            returned = self.ev.returned[matches[0]]
        if getattr(self.ev, "serial_ssh", False):
            # The native envelope confirms receipt. Linux independently measures the serial wait.
            if observed < returned:
                raise ClaudeError("Claude result observed before RPC return")
            return observed
        first = max(tick, returned)
        if first >= tick + 1_000_000 or first > observed:
            raise ClaudeError("Claude result timestamp outside RPC interval")
        return first

    def begin(self, body):
        if (body["model"] != self.agent.model or body.get("stream") is not True or
                self.agent.effort and body.get("output_config", {}).get("effort") != self.agent.effort):
            raise ClaudeError("Unexpected Claude model, streaming mode or effort")
        allowed = {PREFIX + name for name in self.ev.tools}
        if {t["name"] for t in body.get("tools", ())} != allowed:
            raise ClaudeError("Unexpected Claude tool surface")
        # Only native receipts establish delivery. The client may compact its prompt.
        if self.stop_reason == "end_turn":
            raise ClaudeError("Unexpected Claude request after end_turn")
        self.attempt += 1
        return Stream(self, f"claude-{self.attempt}")

    def observe(self, event, at):
        kind = event["type"]
        parent = event.get("parent_tool_use_id")
        # Native waiting heartbeats name the pending tool as their parent. They
        # neither start a new agent nor acknowledge receipt of the tool result.
        if (kind == "tool_progress" and event.get("heartbeat") is True and not event.get("agent_id")
                and parent in self.seen and parent not in self.delivered
                and event.get("tool_name") == self.calls[parent][2]):
            return
        if parent or event.get("agent_id"):
            raise ClaudeError("Claude secondary source")
        if kind == "system" and event.get("subtype") == "init":
            if self.initialized or event.get("claude_code_version") != VERSION:
                raise ClaudeError("Unverified Claude version or second session")
            self.initialized = True
        elif kind == "assistant":
            msg = event["message"]
            if msg["id"] not in self.messages:
                raise ClaudeError("Unknown Claude response")
            for block in msg["content"]:
                if block["type"] != "tool_use":
                    continue
                cid = block["id"]
                if cid in self.seen or cid not in self.calls or self.calls[cid][1:] != (msg["id"], block["name"]):
                    raise ClaudeError("Claude call identity mismatch")
                self.seen.add(cid)
        elif kind == "user":
            results = {m["id"]: m for m in event["tool_result_meta"]}
            for block in event["message"]["content"]:
                if block["type"] != "tool_result":
                    continue
                cid = block["tool_use_id"]
                if cid not in self.seen or cid in self.delivered:
                    raise ClaudeError("Unexpected Claude tool result")
                meta = results[cid]
                if cid in self.local:
                    # Claude can reject a proposal without ever sending it to MCP.
                    if (block.get("is_error") is not True or meta.get("mcp_error_source")
                            or not (meta.get("call_ended") == "target_unavailable" or meta.get("input_invalid") is True)):
                        raise ClaudeError("Unconfirmed local Claude tool rejection")
                    self.delivered.add(cid)
                    continue
                if meta.get("mcp_error_source") != ("downstream_error" if block.get("is_error") else None):
                    raise ClaudeError("Claude tool transport failed")
                native = self._result_time(cid, event.get("timestamp"), at)
                self.delivered.add(cid)
                self.ev.delivered(cid, native, request_id=self.calls[cid][0])
        elif kind == "result":
            if (not self.initialized or not self.agent.submitted(event) or event.get("permission_denials")
                    or event.get("terminal_reason") != "completed" or event.get("stop_reason") != "end_turn"
                    or self.stop_reason != "end_turn" or self.last.final
                    or self.calls.keys() != self.delivered):
                raise ClaudeError("Incomplete Claude submission")
            self.last = replace(self.last, final=True)
            self.ev.emit(self.last)


class Stream:
    """One service attempt. Only a complete and validated tool_use can release a call."""

    def __init__(self, transcript, rid):
        self.trace, self.id = transcript, rid
        self.used_tool = False
        self.calls = []
        self.usage = {}
        self.message = self.block = self.reason = None
        self.index = 0
        self.stopped = False

    def event(self, obj, at):
        kind = obj["type"]
        if kind == "ping":
            return
        if self.stopped:
            raise ClaudeError("Data after Claude message_stop")
        if kind == "message_start":
            m = obj["message"]
            if (self.message or not m["id"] or m["id"] in self.trace.messages
                    or m["model"] != self.trace.agent.model or m["content"]):
                raise ClaudeError("Invalid Claude message")
            self.message = m["id"]
            self.trace.messages.add(self.message)
            self.usage.update(self.trace.agent.counters(m.get("usage") or {}))
        elif not self.message:
            raise ClaudeError("Missing Claude message_start")
        elif kind == "content_block_start":
            if self.block is not None or obj["index"] != self.index or self.reason:
                raise ClaudeError("Nonsequential Claude block")
            self.block = obj["content_block"]
            if self.block["type"] not in ("tool_use", "text", "thinking", "redacted_thinking"):
                raise ClaudeError("Unsupported Claude block")
            self.args = []
        elif kind in ("content_block_delta", "content_block_stop"):
            if self.block is None or obj["index"] != self.index:
                raise ClaudeError("Missing Claude block")
            if kind == "content_block_delta":
                if self.block["type"] == "tool_use":
                    if obj["delta"]["type"] != "input_json_delta":
                        raise ClaudeError("Unexpected Claude tool delta")
                    self.args.append(obj["delta"]["partial_json"])
                return
            if self.block["type"] == "tool_use":
                cid, name = self.block["id"], self.block["name"]
                if not cid or cid in self.trace.calls:
                    raise ClaudeError("Missing or duplicate Claude tool ID")
                self.trace.calls[cid] = self.id, self.message, name
                self.used_tool = True
                # The native client normalizes valid JSON and handles unknown tools
                # and malformed JSON locally. Only MCP calls create simulator work.
                try:
                    json.loads("".join(self.args) or "{}")
                except json.JSONDecodeError:
                    self.trace.local.add(cid)
                else:
                    if name.startswith(PREFIX) and name[len(PREFIX):] in self.trace.ev.tools:
                        self.trace.ev.emit(ToolCallEmitted(self.id, cid, name[len(PREFIX):], at, len(self.calls)))
                        self.calls.append(cid)
                    else:
                        self.trace.local.add(cid)
            self.index += 1
            self.block = None
        elif kind == "message_delta":
            self.reason = obj["delta"].get("stop_reason") or self.reason
            self.usage.update(self.trace.agent.counters(obj.get("usage") or {}))
        elif kind == "message_stop":
            if self.block is not None or self.reason != ("tool_use" if self.used_tool else "end_turn"):
                raise ClaudeError("Truncated or unsupported Claude stop")
            self.stopped = True
        else:
            raise ClaudeError("Unexpected Claude stream event")

    def end(self, at, outcome="completed"):
        if outcome == "completed" and not self.stopped:
            raise ClaudeError("Incomplete Claude stream")
        self.trace.stop_reason = self.reason if self.stopped else None
        end = InferenceEnded(self.id, at, tuple(self.calls), outcome=outcome)
        self.trace.last = end
        self.trace.ev.emit(end)


def forward(body, sink, stream):
    """Timestamp at ingress before parsing, and report calls before forwarding the completing bytes."""
    buf = b""
    data = []
    while chunk := body.read1(65536):
        at = time.monotonic_ns()
        *lines, buf = (buf + chunk).split(b"\n")
        for line in lines:
            line = line.removesuffix(b"\r")
            if line.startswith(b"data:"):
                data.append(line[5:].lstrip())
            elif not line and data:
                stream.event(decode_json(b"\n".join(data), "SSE data"), at)
                data.clear()
        sink.write(chunk)
    at = time.monotonic_ns()
    if data or buf.strip() or getattr(body, "length", None):
        raise ClaudeError("Truncated Claude SSE event")
    stream.end(at)


@contextmanager
def messages(agent, launch):
    """Bind a private session, with no general forward-proxy endpoint or stored credentials."""
    catalog = agent.out / "trace/robot_tools.json"
    if catalog.exists():
        for tool in json.loads(catalog.read_text()):
            if tool["name"] in agent.evaluation.tools and (tool.get("annotations") or {}).get("readOnlyHint"):
                raise ClaudeError("Claude serial policy requires unannotated robot tools")
    target = urlsplit(agent.test_url or "https://api.anthropic.com")
    if agent.test_url and (target.hostname != "127.0.0.1" or target.scheme != "http"):
        raise ClaudeError("Claude fixture must be loopback")
    route = "/" + secrets.token_hex(24)
    session = launch.argv[launch.argv.index("--session-id") + 1]
    active = Lock()
    evidence = agent.evaluation
    connection = HTTPConnection if agent.test_url else HTTPSConnection

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            if (self.path.partition("?")[0] != route + "/v1/messages"
                    or self.headers.get("X-Claude-Code-Session-Id") != session):
                self.send_error(403)
                return
            if not active.acquire(blocking=False):
                evidence.fail("Overlapping Claude service attempts")
                self.send_error(409)
                return
            # Robot simulation can outlast an upstream keep-alive. Never replay a POST.
            try:
                with closing(connection(target.hostname, target.port, timeout=600)) as conn:
                    self.relay(conn)
            finally:
                active.release()

        def relay(self, conn):
            started = False
            try:
                if not self.headers.get("User-Agent", "").startswith(f"claude-cli/{VERSION} "):
                    raise ClaudeError("Unverified Claude version")
                self.connection.settimeout(30)
                n = int(self.headers["Content-Length"])
                if not 0 < n <= 32 << 20:
                    raise ClaudeError("Invalid Claude request size")
                raw = self.rfile.read(n)
                if self.headers.get("Content-Encoding", "identity").lower() != "identity":
                    raise ClaudeError("Unsupported Claude request encoding")
                stream = agent.transcript.begin(decode_json(raw, "request"))
                headers = {k: v for k, v in self.headers.items() if k.lower() not in
                           ("host", "connection", "accept-encoding", "transfer-encoding")}
                start = time.monotonic_ns()
                evidence.emit(InferenceStarted(stream.id, start))
                conn.request("POST", self.path[len(route):], raw, headers)
                with conn.getresponse() as response:
                    self.send_response(response.status)
                    for k, v in response.getheaders():
                        if k.lower() not in ("transfer-encoding", "connection", "content-length"):
                            self.send_header(k, v)
                    self.end_headers()
                    started = True
                    if response.status != 200:
                        self.wfile.write(response.read())
                        stream.end(time.monotonic_ns(), "failed")
                    elif response.headers.get_content_type() != "text/event-stream":
                        raise ClaudeError("Expected Claude SSE")
                    elif response.getheader("Content-Encoding", "identity").lower() != "identity":
                        raise ClaudeError("Unsupported Claude SSE encoding")
                    else:
                        forward(response, self.wfile, stream)
                    end = evidence.ends[stream.id]
                    row = dict(id=stream.id, start_ns=start, end_ns=end.at_ns, status=end.outcome,
                               model=agent.model, usage=stream.usage, timing_source="claude.messages")
                    print(json.dumps(row), file=receipts, flush=True)
            except Exception as exc:
                evidence.fail(str(exc) if isinstance(exc, ClaudeError) else
                              f"Invalid Claude service stream ({type(exc).__name__})")
                if not started:
                    self.send_error(502)

    with ((agent.out / "trace/claude-provider.jsonl").open("x") as receipts,
          ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server):
        thread = Thread(target=server.serve_forever, args=(.05,), daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}{route}"
        finally:
            server.shutdown()
            thread.join()
