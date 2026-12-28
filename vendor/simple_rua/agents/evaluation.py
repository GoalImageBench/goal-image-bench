"""Per-session permissions and online evidence for an audited evaluation."""
from dataclasses import replace
import json
import threading
import time

from simple_rua.recording.decisions import MissingEvidence


class Evaluation:
    """Collect native CLI evidence; never advance target time from an OTLP receipt."""

    def __init__(self, harness, *, fast=False):
        if not harness.audited:
            raise ValueError("No audited tool policy for this harness")
        if fast and not harness.fast_tier:
            raise ValueError(f"{harness.name} does not support Fast service")
        self.harness = harness
        harness.evaluation = self
        self.fast = fast
        self.trace = harness.out / "trace"
        self.tools = ()
        self.allowed = ()
        self.active, self.intervals = {}, []
        self.violations, self.failures = set(), set()
        self.condition = threading.Condition()
        self.batches, self.requests_cache = [], None
        self.transport, self.inflight = [], 0

    def prepare(self, opening):
        launch = self.harness.prepare(replace(opening, prefer_single=False))
        self.tools = opening.tools
        return self.harness.configure_evaluation(launch)

    def changed(self):
        with self.condition:
            self.requests_cache = None
            self.condition.notify_all()

    def receive(self, batch):
        with self.condition:
            self.batches.append(batch)
            self.requests_cache = None
            self.condition.notify_all()

    def begin_request(self):
        with self.condition:
            self.inflight += 1

    def end_request(self, request):
        with self.condition:
            self.transport.append(request)
            self.inflight -= 1
            self.requests_cache = None
            self.condition.notify_all()

    def observe(self, event, stamp):
        """Native stdout timestamps come from the runner, independent of bridge IDs."""
        if event.get("type") in ("turn.failed", "error") or event.get("is_error") or event.get("event") == "error":
            self.failures.add("harness_error")
        self.harness.observe_evaluation(event, stamp)

    def check_tool(self, tool, prefix):
        if not tool or not tool.startswith(prefix) or tool[len(prefix):] not in self.tools:
            self.violations.add(str(tool))

    def native(self, tool, key, start, stamp):
        if tool not in self.allowed:
            self.violations.add(str(tool))
        elif start:
            self.active.setdefault(key, stamp)
        elif key in self.active:
            self.intervals.append((self.active.pop(key), stamp))
        else:
            self.failures.add("native_start_missing")

    def native_intervals(self):
        merged = []
        for a, b in sorted(self.intervals):
            if merged and a <= merged[-1][1]:
                a, prev = merged.pop()
                b = max(prev, b)
            merged.append((a, b))
        return tuple(merged)

    def _rows(self):
        if self.transport or self.inflight:
            return tuple(self.transport)
        return tuple(self.harness.live_requests())

    def requests(self, *, through_ns=None, final=False, timeout=5):
        """Wait for provider evidence without adding that wait to simulated time."""
        deadline = time.monotonic() + timeout
        with self.condition:
            while True:
                if self.requests_cache is None:
                    self.requests_cache = self._rows()
                rows = self.requests_cache
                if through_ns is None and not final:
                    return rows
                if (rows and not self.inflight and all(r.end_ns is not None for r in rows)
                        and self.harness.ready(rows, through_ns, final)):
                    return rows
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise MissingEvidence(f"Incomplete {self.harness.name} dispatch or response telemetry")
                self.condition.wait(remaining)

    def audit(self, *, timed_out=False):
        """Post-run audit after the CLI and OTLP receiver have drained."""
        if self.active:
            self.failures.add("native_end_missing")
        receipts = self.harness.receipts(timed_out)
        tiers = {r["tier"] for r in receipts if r["tier"]}
        result = dict(harness=self.harness.name, portal=sorted(self.tools), native=list(self.allowed),
                      native_intervals=self.native_intervals(), violations=sorted(self.violations),
                      failures=sorted(self.failures), requested_tier="fast" if self.fast else None,
                      service_tier=next(iter(tiers)) if len(tiers) == 1 else None, receipts=receipts)
        (self.trace / "permissions.json").write_text(json.dumps(result, indent=2))
        return result
