"""Codex 0.180.0 direct robot telemetry. Never redirect the service or log tool payloads.

In the pinned release, core/src/tools/call_trace.rs emits tool_call_received
before the client's admission lock and tool_result_ready after completion.
Only the live stderr feed is guaranteed to be available before the MCP reply.
"""
from bisect import bisect_right
from collections import deque
from dataclasses import replace
import re

from simple_rua.recording.decisions import MissingEvidence
from .adapter import InferenceEnded, InferenceStarted, ToolCallEmitted
from .codex_timing import DISCONNECT, select
from .evidence import appended, calibrate, put, utc_ns


def _fields(row):
    return {v["key"]: v["value"].get("stringValue") for v in row.get("attributes", ())}


def select_v1(packet):
    """Retain only identities, client milestones and transport status alongside v0 receipts."""
    yield from select(packet)
    for resource in packet.get("resourceSpans", ()):
        for scope in resource["scopeSpans"]:
            for span in scope["spans"]:
                if span["name"] == "mcp.tools.call":
                    a = _fields(span)
                    yield dict(signal="mcp_result", at=int(span["endTimeUnixNano"]),
                               call_id=a["tool.call_id"], server=a["mcp.server.name"],
                               outcome=a.get("codex.mcp.call.outcome"), error=a.get("error.type"))
                for event in span.get("events", ()):
                    # The synchronous trace already records emission before the RPC.
                    if event["name"] == "codex.tool_result_ready":
                        a = _fields(event)
                        yield dict(signal=event["name"], at=int(event["timeUnixNano"]),
                                   call_id=a["call_id"], tool=a["tool_name"],
                                   namespace=a.get("tool_namespace"), source=a.get("tool_source"))
    for resource in packet.get("resourceLogs", ()):
        for scope in resource["scopeLogs"]:
            for record in scope["logRecords"]:
                a = _fields(record)
                if a.get("event.name") == "codex.api_request":
                    attempt = next(v["value"] for v in record["attributes"] if v["key"] == "attempt")
                    if int(next(iter(attempt.values()))) != 0:
                        yield dict(signal="hidden_retry", at=int(record["observedTimeUnixNano"]))


class CodexProbe:
    """Join the streaming trace-safe feed to the matching native request and MCP spans."""

    def __init__(self, ev, version):
        if version != "codex-cli 0.180.0":
            raise MissingEvidence(f"Unsupported Codex timing version {version}")
        self.ev = ev
        self.skew, self.offset = min(calibrate() for _ in range(8))
        self.pos = 0
        self.receipts = []
        self.terminals = []
        self.disconnects = set()
        self.failed_streams = {}
        self.failure_logs = set()
        self.requests = {}
        self.completed = {}
        self.emitted, self.ready, self.results = {}, {}, {}
        self.pending, self.owners, self.updated = deque(), {}, set()
        self.interrupted = set()
        self.submitted = self.finished = False
        self.count = None

    def observe(self, event):
        if event["type"] == "item.completed":
            self.submitted = self.ev.harness.submitted(event)
        if event["type"] == "turn.completed":
            self.finished = True
        if event["type"] in ("turn.failed", "error"):
            self.ev.fail("Codex turn failed")

    @property
    def path(self):
        return self.ev.probe_source(self.ev.trace / "stderr.log")

    def _line(self, line):
        if "codex_otel.trace_safe:" not in line:
            return
        if 'event.name="codex.turn_profile"' in line:
            count = re.search(r'\bsampling_request_count=(\d+)\b', line)
            retries = re.search(r'\bsampling_retry_count=(\d+)\b', line)
            if self.count is not None or not count or not retries or int(retries[1]) != len(self.disconnects):
                raise MissingEvidence("Ambiguous Codex foreground turn")
            self.count = int(count[1])
        elif 'startup.phase="startup_prewarm_after_preconnect"' in line and self.terminals:
            # A WebSocket generate=false handshake normally has no model usage.
            # A terminal with usage before the first attempt is ambiguous.
            raise MissingEvidence("Unexpected model usage during Codex startup prewarm")
        elif 'event.name="codex.sse_event" event.kind=response.completed' in line:
            if f"error.message={DISCONNECT}" in line:
                if "input_token_count=" in line:
                    raise MissingEvidence("Conflicting Codex completion and disconnect")
                self.disconnects.add(len(self.terminals))
            elif "input_token_count=" not in line:
                return  # generate=false prewarm with no usage
            self.terminals.append(utc_ns(line.split()[0]))
        elif 'event.name="codex.tool_call_received"' in line:
            fields = dict(re.findall(r'(\w+)="([^"\\]*)"', line))
            tool = fields["tool_name"]
            if tool in self.ev.allowed:
                return  # Native resource discovery is checked separately by observe_evaluation.
            if fields["tool_source"] != "direct" or fields["tool_namespace"] != "mcp__robot" or tool not in self.ev.tools:
                raise MissingEvidence("Unexpected Codex tool path")
            key = fields["call_id"]
            if key in self.emitted:
                raise MissingEvidence("Reused Codex MCP call ID")
            self.emitted[key] = (utc_ns(line.split()[0]), tool)
            self.pending.append(key)

    def _drain(self):
        path = self.path
        if not self.pos and not path.exists():
            return
        for pos, line in appended(path, self.pos):
            if not line.endswith(b"\n"):
                break
            if b"codex_otel.trace_safe:" in line:
                self._line(line.decode())
            self.pos = pos

    def _batch(self, batch):
        # CLOCK_MONOTONIC and CLOCK_REALTIME run at the same rate on this host.
        # Reject a stepped wall clock instead of re-mapping committed events.
        drift = abs(batch["mono_ns"] - batch["wall_ns"] - self.offset)
        # SSH contributor runs only use these events for native identities and ordering.
        if not getattr(self.ev, "serial_ssh", False) and 2 * drift > self.skew + batch["skew_ns"] + 2:
            raise MissingEvidence("Codex wall/monotonic clock mapping changed")
        for row in batch["records"]:
            kind = row.get("signal")
            if row.get("name") == "stream_request":
                index = bisect_right(self.terminals, row["start"])
                put(self.requests, index, (row["start"], row["trace"] + "/" + row["span"],
                                           (row["trace"], row.get("parent"))))
            elif row.get("name") == "receiving_stream" and self.disconnects:
                index = bisect_right(self.terminals, row["end"]) - 1
                if index in self.disconnects and row["start"] <= self.terminals[index]:
                    put(self.failed_streams, index, ((row["trace"], row["parent"]), row["end"]))
            elif kind == "completed" and "tier" in row:
                self.receipts.append(dict(row))
            elif kind == "disconnected":
                self.failure_logs.add(row["at"])
            elif row.get("name") == "handle_responses" and row["usage"]:
                # Consumption of ResponseEvent::Completed in the sampling loop.
                # The surrounding sampling span includes the tool drain.
                index = bisect_right(self.terminals, row["end"]) - 1
                if index < 0 or index in self.disconnects:
                    raise MissingEvidence("No Codex terminal signal for consumed response")
                put(self.completed, index, row["end"])
            elif kind in ("failed", "incomplete", "http_error", "hidden_retry"):
                raise MissingEvidence("Failed or retried Codex request lacks an independent service interval")
            elif kind == "mcp_result":
                if row["outcome"] == "interrupted":
                    self.interrupted.add(row["call_id"])
                elif row["server"] != "robot" or not (row["outcome"] == "ok" or
                        row["outcome"] == "error" and row["error"] == "tool_result"):
                    raise MissingEvidence("Codex MCP transport did not supply an actionable result")
                else:
                    put(self.results, row["call_id"], row["at"])
                    self.updated.add(row["call_id"])
            elif kind == "codex.tool_result_ready":
                if row["tool"] in self.ev.allowed:
                    continue
                if row["source"] != "direct" or row["namespace"] != "mcp__robot":
                    raise MissingEvidence("Unexpected Codex tool source")
                put(self.ready, row["call_id"], (row["at"], row["tool"]))
                self.updated.add(row["call_id"])

    def collect(self):
        try:
            # These synchronous markers are written before the corresponding
            # usage spans can be exported. They disambiguate reordered batches.
            self._drain()
            while self.ev.batches:
                self._batch(self.ev.batches.popleft())
            self._publish()
        except (KeyError, ValueError, OSError, MissingEvidence) as exc:
            self.ev.fail(f"Invalid Codex telemetry: {exc}")
            raise MissingEvidence(f"Invalid Codex telemetry: {exc}") from exc

    def _publish(self):
        ev = self.ev
        i = len(ev.ends)
        while i in self.requests:
            start, rid, parent = self.requests[i]
            if rid not in ev.starts:
                ev.emit(InferenceStarted(rid, start + self.offset))
            elif rid in ev.ends:
                raise MissingEvidence("Reused Codex service attempt ID")
            end = self.completed.get(i)
            if i in self.disconnects:
                # No tool may have crossed a broken stream. In this case the
                # consumer exits without a tool drain. Its end and the next
                # stream start bound the native reconnect delay.
                if ev.calls.get(rid) or (self.pending and self.emitted[self.pending[0]][0] <= self.terminals[i]):
                    raise MissingEvidence("Codex disconnected after issuing a tool")
                if i not in self.failed_streams:
                    break
                owner, end = self.failed_streams[i]
                if not parent[1] or owner != parent or start > self.terminals[i]:
                    raise MissingEvidence("Unmatched Codex disconnect")
                put(self.completed, i, end)
                ev.emit(InferenceEnded(rid, end + self.offset, (), outcome="failed"))
                i += 1
                continue
            # When a wire terminal has arrived but consumption evidence is
            # still pending, withhold later calls until we know their owner.
            upper = end or (self.terminals[i] if i < len(self.terminals) else None)
            while self.pending:
                key = self.pending[0]
                at, tool = self.emitted[key]
                if upper is not None and at > upper:
                    break
                index = len(ev.calls.get(rid, {}))
                ev.emit(ToolCallEmitted(rid, key, tool, at + self.offset, index))
                self.pending.popleft()
                self.owners[key] = rid
                self.updated.add(key)
            if end is None:
                break
            calls = tuple(c.call_id for c in ev.calls.get(rid, {}).values())
            ev.emit(InferenceEnded(rid, end + self.offset, calls))
            i += 1

        # Tool spans can be exported before or after their enclosing response.
        for key in sorted(self.updated, key=lambda k: self.ready.get(k, (0,))[0]):
            rid = self.owners.get(key)
            if rid and key in self.results and key in self.ready and (rid, key) not in ev.deliveries:
                ready_at, name = self.ready[key]
                if ready_at < self.results[key] or name != self.emitted[key][1]:
                    raise MissingEvidence("Inconsistent Codex tool result")
                ev.delivered(key, ready_at + self.offset, request_id=rid)
        self.updated.clear()
        if self.submitted and self.finished and i and i == self.count == len(self.requests):
            last = ev.ends[self.requests[i-1][1]]
            if not last.calls and not last.final:
                ev.emit(replace(last, final=True))

    def verify(self, timed_out):
        ev = self.ev
        if not self.path.exists() or not self.requests:
            raise MissingEvidence("Missing Codex trace")
        if len(self.failure_logs) != len(self.disconnects) or any(
                i not in self.requests or i not in self.failed_streams or
                sum(self.requests[i][0] <= t <= self.failed_streams[i][1] for t in self.failure_logs) != 1
                for i in self.disconnects):
            raise MissingEvidence("Uncorroborated Codex disconnect")
        if timed_out:
            return  # The driver validates the committed prefix, the last RPC may still be outstanding.
        if self.path.stat().st_size != self.pos:
            raise MissingEvidence("Missing or truncated Codex trace")
        if not (self.count == len(self.requests) == len(self.completed) == len(self.terminals)
                and any(e.final for e in ev.ends.values())):
            raise MissingEvidence("Incomplete Codex response or missing final answer")
        if self.interrupted or not (
            self.emitted.keys() == self.ready.keys() == self.results.keys()
            == {k for _, k in ev.deliveries} == {key for e in ev.ends.values() for key in e.calls}
            == {key for _, key, _ in ev.bindings.values()}
        ):
            raise MissingEvidence("Unmatched Codex tool receipt")
