"""Conformance tests for stream timing. No model, physics engine or display needed."""

import asyncio
import json
import tempfile
import threading
import time
import unittest
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
from simple_rua.agents.adapter import (
    AllOf,
    AnyOf,
    Immediate,
    InferenceEnd,
    InferenceEnded,
    InferenceStarted,
    ToolCallEmitted,
    ToolResult,
)
from simple_rua.agents.evaluation import Evaluation
from simple_rua.environment import TaskSpec
from simple_rua.recording.causal import schedule
from simple_rua.recording.decisions import MissingEvidence
from simple_rua.recording.stream import BLOCKED, WAIT, StreamDecisions
from simple_rua.recording.target import NS
from simple_rua.runner import stop_agent
from simple_rua.tools.bridge import Bridge, stream_request
from simple_rua.tools.catalog import ToolSpec
from simple_rua.tools.channel import Packet
from simple_rua.tools.robot import create_server
from test_driver import Driver, TickMotion

from gib.evaluator.audit import reconstruct

MS = 10**6


class Agent:
    adapter_v1 = audited = True
    model = name = "test"
    mcp_id_key = "callId"

    def dispatch_condition(self, call, history):
        return Immediate()

    def resume_condition(self, inference, history):
        return AllOf(*(ToolResult(c.call_id) for c in history))


class StreamTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ("trace", "obs", "work"):
            (self.root / name).mkdir()
        self.agent = Agent()
        self.agent.out = self.root
        self.ev = Evaluation(self.agent, adapter_v1=True)
        self.source = StreamDecisions(limit_ns=NS, evidence=self.ev)
        # Separating synthetic host stamps from test runtime makes the example deterministic.
        self.zero = time.monotonic_ns() + 30 * NS
        self.ev.emit(InferenceStarted("a", self.zero))

    def call(self, n, emit, dispatch, tool="run", args=None, bound=False):
        self.ev.emit(ToolCallEmitted("a", str(n), tool, self.zero + emit, n - 1, bound))
        sender = dict(rpc_id=n, sent_ns=self.zero + dispatch, mcp_meta={"callId": str(n)})
        self.source.arrive(sender)
        return Packet(tool, args or {}, sender, None)

    def end(self, ns):
        ids = tuple(c.call_id for c in self.ev.calls.get("a", {}).values())
        self.ev.emit(InferenceEnded("a", self.zero + ns, ids))

    def next_attempt(self, at, duration=10):
        self.ev.emit(InferenceStarted("b", self.zero + at))
        self.ev.emit(InferenceEnded("b", self.zero + at + duration, (), True))

    def start(self, packet):
        plan = self.source.plan(packet)
        self.source.begin(plan, packet)
        return plan.at

    def test_early_dispatch_stays_early_and_host_delay_drops_out(self):
        cmd = self.call(1, 10, 14)
        self.assertEqual(self.start(cmd), 14)
        self.assertEqual(self.source.plan(), WAIT)
        self.end(50)
        self.assertEqual(self.source.plan(), BLOCKED)
        self.source.complete(1, 14)
        self.next_attempt(800_000_009)
        self.assertEqual(self.source.plan(), WAIT)
        self.ev.delivered("1", self.zero + 800_000_000)
        self.assertEqual(self.source.plan().at, 69)
        self.source.save(self.root, 69)
        program = json.loads((self.root / "decisions.json").read_text())
        tools = json.loads((self.root / "target_costs.json").read_text())
        audit = dict(calls=[dict(call=1, duration_ns=55)], total_ns=55)
        result = reconstruct(program, tools, audit, NS)
        self.assertEqual((result["online_ns"], result["reference_ns"]), (69, 88))
        tools["tools"][0]["start_ns"] += 1
        with self.assertRaises(MissingEvidence):
            reconstruct(program, tools, audit, NS)

    def test_bound_needs_a_mandatory_end_gate(self):
        packet = self.call(1, 80, 87, bound=True)
        self.end(80)
        with self.assertRaises(MissingEvidence):
            self.source.plan(packet)

    def test_unsealed_and_late_confirmation(self):
        self.agent.dispatch_condition = lambda c, h: InferenceEnd("a")
        cmd = self.call(1, 90, 98, bound=True)
        self.assertEqual(self.source.plan(cmd), WAIT)
        self.end(90)
        self.assertEqual(self.start(cmd), 98)
        self.source.complete(1, 98)
        self.ev.delivered("1", self.zero + 300)
        self.ev.emit(InferenceStarted("b", self.zero + 301))
        self.ev.emit(InferenceEnded("b", self.zero + 310, ()))
        self.assertEqual(self.source.plan(), WAIT)
        self.ev.emit(InferenceEnded("b", self.zero + 310, (), True))
        self.assertEqual(self.source.plan().at, 108)

    def test_streamed_serial_call_waits_for_its_seal_before_deadline(self):
        self.agent.dispatch_condition = lambda c, h: ToolResult("1") if h else Immediate()
        first = self.call(1, 10, 20, "move_j")
        self.start(first)
        self.ev.emit(ToolCallEmitted("a", "2", "clock", self.zero + 30, 1))
        self.assertEqual(self.source.plan(), WAIT)
        self.end(40)
        self.assertEqual(self.source.plan(), BLOCKED)
        self.source.complete(1, NS, service=20)
        self.source.save(self.root, NS)
        frozen = json.loads((self.root / "decisions.json").read_text())["requests"]
        self.assertEqual([c["call_id"] for c in frozen[0]["calls"]], ["1"])

    def test_no_hidden_serialization_when_first_result_is_slow(self):
        self.agent.resume_condition = lambda e, h: (
            AnyOf(ToolResult("1"), ToolResult("2")) if h else Immediate()
        )
        a = self.call(1, 1, 2, "move_j")
        b = self.call(2, 3, 4, "clock")
        self.end(6)
        self.assertEqual(self.start(a), 2)
        self.assertEqual(self.start(b), 4)
        self.source.complete(2, 4)
        self.ev.delivered("2", self.zero + 22)
        self.next_attempt(30)
        self.assertEqual(self.source.plan(), BLOCKED)
        self.source.complete(1, 210, service=2, freed=200)
        self.ev.delivered("1", self.zero + 250)
        self.assertEqual(self.source.plan().at, 210)
        self.source.save(self.root, 210)

    def test_late_confirmation_can_decide_a_disjunction(self):
        self.agent.dispatch_condition = lambda c, h: (
            AnyOf(ToolResult("1"), ToolResult("2")) if len(h) == 2 else Immediate()
        )
        a, b, c = self.call(1, 1, 2), self.call(2, 3, 4), self.call(3, 5, 150)
        self.end(7)
        self.start(a)
        self.start(b)
        self.source.complete(1, 2)
        self.source.complete(2, 4)
        self.ev.delivered("2", self.zero + 100)
        self.assertEqual(self.source.plan(c), WAIT)
        self.ev.delivered("1", self.zero + 80)
        self.assertEqual(self.start(c), 75)
        self.source.complete(3, 75)
        self.ev.delivered("3", self.zero + 180)
        self.next_attempt(191)
        self.assertEqual(self.source.plan().at, 96)
        self.source.save(self.root, 96)

    def test_serial_gate_preserves_only_real_post_result_work(self):
        self.agent.dispatch_condition = lambda c, h: ToolResult("1") if h else Immediate()
        first = self.call(1, 100, 110, "move_j")
        self.assertEqual(self.start(first), 110)
        self.source.complete(1, 310)
        second = self.call(2, 140, 6008)
        self.end(160)
        self.assertEqual(self.source.plan(second), WAIT)
        self.ev.delivered("1", self.zero + 6000)
        self.assertEqual(self.start(second), 318)
        self.source.complete(2, 318)
        self.ev.delivered("2", self.zero + 6020)
        self.next_attempt(6050)
        self.assertEqual(self.source.plan().at, 358)
        self.source.save(self.root, 358)

    def test_repricing_preserves_the_online_winner_of_a_race(self):
        race = AnyOf(ToolResult("1"), ToolResult("2"))
        self.agent.dispatch_condition = lambda c, h: AllOf(race) if len(h) == 2 else Immediate()
        self.agent.resume_condition = lambda e, h: race if h else Immediate()
        a = self.call(1, 1, 1)
        b = self.call(2, 1, 1, "observe")
        c = self.call(3, 2, 2, "move_j")
        self.end(3)
        self.start(a)
        self.start(b)
        self.source.complete(1, 1)
        self.ev.delivered("1", self.zero + 1)
        self.assertEqual(self.start(c), 2)
        self.source.complete(2, 5)
        self.source.complete(3, 22)
        self.ev.delivered("2", self.zero + 5)
        self.ev.delivered("3", self.zero + 22)
        self.next_attempt(3, duration=25)
        self.assertEqual(self.source.plan().at, 28)
        self.source.save(self.root, 28)
        rows = list(self.source.costs.values())
        # The script won at 1. Charging 8 moves its dependents to 9, even
        # though the observation would now be available sooner at 5.
        result = schedule(self.source.groups, rows, {1: 8}, limit=NS)
        self.assertEqual(result, (34, {1: 1, 2: 1, 3: 9}))
        self.assertEqual(schedule(self.source.groups, rows, limit=NS)[0], 28)

    def test_failed_attempt_and_backoff_both_count(self):
        self.ev.emit(InferenceEnded("a", self.zero + 200, (), False, "failed"))
        self.next_attempt(900)
        self.assertEqual(self.source.plan().at, 910)
        self.source.save(self.root, 910)

    def test_mismatched_identity_order_and_clock(self):
        first, second = self.call(1, 1, 4), self.call(2, 2, 3)
        self.end(8)
        with self.assertRaises(MissingEvidence):
            self.start(second)
        self.assertEqual(self.start(first), 4)
        with self.assertRaises(MissingEvidence):
            self.start(second)

    def test_transport_loss_and_early_return_never_become_feedback(self):
        first = self.call(1, 1, 2)
        self.end(8)
        self.start(first)
        self.source.complete(1, 2)
        self.next_attempt(100)
        self.assertEqual(self.source.plan(), WAIT)
        with self.assertRaises(MissingEvidence):
            self.source.save(self.root, 8)
        self.ev.delivered("1", 0)
        with self.assertRaises(MissingEvidence):
            self.source.plan()

    def test_deadline_does_not_let_the_cli_observe_an_mcp_disconnect(self):
        for deadline in (False, True):
            with self.subTest(deadline=deadline), patch("simple_rua.runner.host.terminate_agent") as stop:
                proc, cleanup = Mock(), Mock()
                proc.poll.return_value = None
                stop_agent(proc, cleanup, deadline=deadline)
                stop.assert_called_once_with(proc, force=deadline)
                proc.wait.assert_called_once()
                cleanup.close.assert_called_once()

    def test_deadline_before_first_dispatch(self):
        packet = self.call(1, NS, NS)
        self.end(NS)
        self.assertEqual(self.source.plan(packet).at, NS)
        self.source.save(self.root, NS)

    def test_cutoff_after_a_repriced_serial_dependency(self):
        self.agent.dispatch_condition = lambda c, h: ToolResult("1") if h else Immediate()
        a = self.call(1, 10, 10)
        b = self.call(2, 15, 2 * NS + 20)
        self.end(20)
        self.start(a)
        self.source.complete(1, 10)
        self.ev.delivered("1", self.zero + NS)
        self.assertEqual(self.source.plan(b).at, NS)
        self.source.save(self.root, NS)
        rows = list(self.source.costs.values())
        end, _ = schedule(self.source.groups, rows, {1: 70}, limit=NS)
        # The first 5 ns overlap the gap until the next emission.
        self.assertEqual(end, NS + 65)
        with self.assertRaises(MissingEvidence):
            schedule(self.source.groups, rows, {1: 70, 2: 0}, limit=NS)

    def test_conflicting_foreground_attempt_and_reversed_emissions(self):
        self.end(100)
        self.next_attempt(70)
        with self.assertRaises(MissingEvidence):
            self.source.plan()
        ev = self.ev
        ev.emit(ToolCallEmitted("new", "later", "clock", 10, 1))
        with self.assertRaises(MissingEvidence):
            ev.emit(ToolCallEmitted("new", "earlier", "clock", 11, 0))

    def test_a_late_client_receipt_cannot_change_identity(self):
        packet = self.call(1, 10, 10)
        self.end(12)
        self.start(packet)
        self.source.complete(1, 10)
        self.ev.delivered("1", self.zero + 100)
        self.ev.delivered("1", self.zero + 100, request_id="a")
        self.next_attempt(110)
        with self.assertRaises(MissingEvidence):
            self.source.plan()

    def test_an_incomplete_request_is_a_snapshot_not_a_response_timeout(self):
        self.assertIsNone(self.ev.requests()[0].end_ns)
        with self.assertRaises(MissingEvidence):
            self.ev.requests(final=True)
        with self.assertRaises(TypeError):
            self.ev.requests(through_ns=self.zero)

    def test_probe_keeps_cursor_across_close_and_preserves_exact_bytes(self):
        self.addCleanup(self.ev.buffers.close)
        path = self.ev.trace / "test-probe.jsonl"
        src = self.ev.probe_file(path.name)
        line = b'{"kind":"end","request_id":"a","at_ns":%d,"calls":[],"final":true}\n' % (self.zero + 11)
        with src.open("ab", buffering=0) as writer:
            writer.write(line[:-2])
            self.ev.read_probe(path)
            self.assertIsNone(self.ev.requests()[0].end_ns)
            writer.write(line[-2:])
            self.ev.read_probe(path)
        count = len(self.ev._log)
        self.ev.buffers.close()
        self.ev.read_probe(path)
        self.assertEqual(path.read_bytes(), line)
        self.assertEqual(self.ev.requests(final=True)[0].end_ns, self.zero + 11)
        self.assertEqual(len(self.ev._log), count)

    def test_burst_preserves_dispatch_order_and_acknowledges_earlier_results(self):
        spec = SimpleNamespace(metadata={}, tools={}, goals=(), fps=30)
        driver = SimpleNamespace(source=self.source)
        bridge = Bridge(self.root, SimpleNamespace(spec=spec), None, False, driver=driver)

        async def send():
            lock = asyncio.Lock()
            replies = await asyncio.gather(
                *(stream_request(self.root, "clock", {}, i, {"callId": str(i)}, lock) for i in range(48))
            )
            self.assertEqual([r["number"] for r in replies], list(range(48)))

        def receive(channel):
            for i in range(48):
                channel.poll(3)
                packet = channel.queue.popleft()
                self.assertEqual(packet.sender["rpc_id"], i)
                channel.reply(packet, dict(number=i))

        async def run():
            with bridge.serve() as channel:
                await asyncio.gather(send(), asyncio.to_thread(receive, channel))

        asyncio.run(run())

    def test_forward_reference_and_empty_any(self):
        with self.assertRaises(ValueError):
            AnyOf()
        self.agent.dispatch_condition = lambda c, h: ToolResult("1")
        with self.assertRaises(MissingEvidence):
            self.start(self.call(1, 1, 2))

    def test_duplicate_missing_ambiguous_evidence(self):
        self.ev.emit(InferenceEnded("a", self.zero + 10, ("1",)))
        self.assertEqual(self.source.plan(), WAIT)
        with self.assertRaises(MissingEvidence):
            self.ev.emit(ToolCallEmitted("a", "2", "run", self.zero + 9, 0))
        with self.assertRaises(MissingEvidence):
            self.ev.refresh()

    def drive(self, source, packets):
        stop = threading.Event()
        spec = TaskSpec(
            "test",
            "streaming",
            {},
            np.zeros((4, 4, 3), np.uint8),
            30,
            tools={"move_j": ToolSpec(TickMotion, "advance", True)},
            metadata=dict(physics_hz=250, time_limit_s=1),
        )
        env = SimpleNamespace(
            spec=spec, render_sample=lambda _: spec.start, public_state=lambda s: s, evaluate=lambda *a: None
        )
        driver = Driver(env, source)
        shell = any(packet.tool == "run" for packet in packets)
        bridge = Bridge(self.root, driver, lambda *a, **kw: None, shell=shell, driver=driver)
        returns, samples = {}, []

        def reply(packet, result):
            key = packet.sender["rpc_id"]
            returns[key] = (driver.now, result)
            if not source.frozen:
                self.ev.delivered(str(key), self.zero + 2 * NS + driver.now)
                if len(returns) == len(packets):
                    self.next_attempt(2 * NS + driver.now + 5 * MS, 10 * MS)
            if len(returns) == len(packets):
                stop.set()

        def append(frame, publish):
            frame.host["frame"] = len(samples)
            samples.append((frame.target_ns, frame.tick))
            recorder.pts = frame.target_ns // 1000
            publish(frame)

        channel = SimpleNamespace(
            queue=deque(packets), reply=reply, poll=lambda _: self.fail("Unexpected wait")
        )
        recorder = SimpleNamespace(append=append)
        for sample in driver.stream(stop, channel, recorder, bridge):
            append(sample, bridge.publish)
        source.save(self.root, driver.now)
        return driver, returns, samples

    def test_camera_and_clock_during_motion_then_frozen_replay(self):
        packets = [
            self.call(1, 4 * MS, 4 * MS, "move_j", dict(ticks=100)),
            self.call(2, 50 * MS, 50 * MS, "observe"),
            self.call(3, 60 * MS, 60 * MS, "clock"),
            self.call(4, 100 * MS, 100 * MS, "move_j", dict(ticks=10)),
        ]
        self.end(120 * MS)
        driver, returns, samples = self.drive(self.source, packets)
        self.assertEqual(list(returns), [2, 3, 1, 4])
        self.assertEqual(returns[2][0], 50 * MS)
        self.assertEqual(returns[2][1]["data"]["state"]["tick"], 8)
        self.assertEqual(returns[3][1]["data"]["elapsed_s"], 0.06)
        self.assertEqual(returns[1][0], 443_333_334)
        self.assertEqual(returns[4][0], 476_666_667)
        self.assertEqual(driver.now, 491_666_667)
        frozen = json.loads((self.root / "decisions.json").read_text())["requests"]
        replay = StreamDecisions(limit_ns=NS, frozen=frozen)
        repeat, responses, frames = self.drive(replay, packets)
        self.assertEqual((repeat.now, responses, frames), (driver.now, returns, samples))

    def test_motion_cutoff_records_one_partial_service(self):
        packets = [self.call(1, 900 * MS, 900 * MS, "move_j", dict(ticks=100))]
        self.end(970 * MS)
        driver, returns, _ = self.drive(self.source, packets)
        self.assertTrue(driver.timed_out)
        self.assertEqual(returns, {})
        self.assertEqual(self.source.costs[1]["duration_ns"], 100 * MS)

    def test_batch_is_interruptible_and_retains_one_actuator(self):
        actions = [
            dict(tool="move_j", ticks=20),
            dict(tool="move_j", ticks=20, status="interrupted"),
            dict(tool="move_j", ticks=400),
        ]
        packets = [
            self.call(1, 4 * MS, 4 * MS, "execute", dict(actions=actions)),
            self.call(2, 50 * MS, 50 * MS, "observe"),
            self.call(3, 60 * MS, 60 * MS, "move_j", dict(ticks=10)),
        ]
        self.end(80 * MS)
        driver, replies, frames = self.drive(self.source, packets)
        self.assertEqual(list(replies), [2, 1, 3])
        self.assertEqual(replies[2][0], 50 * MS)
        self.assertIn("Action 2 (move_j) interrupted", replies[1][1]["data"]["error"])
        result = replies[1][1]["data"]
        self.assertEqual(result["intermediate_images"], ["../obs/step-001.png"])
        self.assertEqual(result["history_path"], "../obs/execute-1.json")
        path = self.root / "obs/execute-1.json"
        history = json.loads(path.read_text())
        self.assertEqual([r["step"] for r in history], [1, 2])
        self.assertEqual([r["motion"] for r in history], ["completed", "interrupted"])
        self.assertEqual(history[0]["sample_ns"], 66_666_667)
        self.assertEqual(history[0]["end_ns"], 84 * MS)
        self.assertEqual(history[0]["state"], {"tick": 16})
        self.assertEqual(history[1]["state"], result["state"])
        self.assertTrue((self.root / "obs/step-001.png").is_file())
        self.assertEqual(driver.runtime.step, 3)
        self.assertEqual(self.source.costs[1]["busy_ns"], 160 * MS)
        self.assertEqual(self.source.costs[3]["busy_ns"], 40 * MS)
        replay = StreamDecisions(limit_ns=NS, frozen=self.source.groups)
        other, results, samples = self.drive(replay, packets)
        self.assertEqual((other.now, results, samples), (driver.now, replies, frames))
        self.assertEqual(json.loads(path.read_text()), history)

    def test_unfinished_batch_keeps_partial_observations_private(self):
        actions = [dict(tool="move_j", ticks=15), dict(tool="move_j", ticks=400)]
        packets = [self.call(1, 4 * MS, 4 * MS, "execute", dict(actions=actions))]
        self.end(70 * MS)
        driver, replies, _ = self.drive(self.source, packets)
        self.assertTrue(driver.timed_out)
        self.assertEqual(replies, {})
        self.assertFalse(list((self.root / "obs").glob("step-*.png")))
        self.assertFalse(list((self.root / "obs").glob("execute-*.json")))

    def test_builtin_validation_failure_reaches_the_clock_once(self):
        from mcp.server.fastmcp.exceptions import ToolError

        (self.root / "trace/adapter.json").write_text("{}")
        server = create_server(self.root, ["run"])
        ctx = SimpleNamespace(request_context=SimpleNamespace(meta=None, request_id=58))
        with patch.object(server, "get_context", return_value=ctx), patch(
            "simple_rua.tools.robot.stream_request", return_value={"error": "Invalid MCP arguments"}
        ) as send:
            with self.assertRaisesRegex(ToolError, "validation error"):
                asyncio.run(server.call_tool("run", {"command": "wrong field"}))
            send.assert_awaited_once()
            self.assertEqual(send.await_args.args[1:4], ("run", {"command": "wrong field"}, 58))
            self.assertTrue(send.await_args.kwargs["invalid_arguments"])

    def test_rejected_script_preserves_next_call_and_replays_without_script_cost(self):
        packets = [
            self.call(1, 5, 10, "run", {"command": "wrong field"}),
            self.call(2, 15, 20, "clock"),
        ]
        packets[0].sender["invalid_arguments"] = True
        self.end(25)
        driver, replies, frames = self.drive(self.source, packets)
        self.assertIn("error", replies[1][1])
        self.assertIn("data", replies[2][1])
        self.assertEqual(self.source.costs[1]["duration_ns"], 0)
        self.assertTrue(self.source.groups[0]["calls"][0]["rejected"])
        program = json.loads((self.root / "decisions.json").read_text())
        measured = json.loads((self.root / "target_costs.json").read_text())
        result = reconstruct(program, measured, dict(calls=[], total_ns=0), NS)
        self.assertEqual(result["script_count"], 0)
        self.assertEqual(result["reference_ns"], driver.now)
        replay = StreamDecisions(limit_ns=NS, frozen=self.source.groups)
        other, results, samples = self.drive(replay, packets)
        self.assertEqual((other.now, results, samples), (driver.now, replies, frames))

    def test_invalid_batch_never_moves(self):
        packets = [self.call(1, 5, 10, "execute", dict(actions=[]))]
        self.end(20)
        driver, replies, _ = self.drive(self.source, packets)
        self.assertEqual(driver.runtime.step, 0)
        self.assertIn("error", replies[1][1])
        self.assertEqual(self.source.costs[1]["duration_ns"], 0)
        self.assertTrue(self.source.groups[0]["calls"][0]["rejected"])

    def test_deadline_cuts_a_queued_motion_without_starting_it(self):
        packets = [
            self.call(1, 500 * MS, 500 * MS, "move_j", dict(ticks=200)),
            self.call(2, 600 * MS, 600 * MS, "move_j", dict(ticks=100)),
        ]
        self.end(700 * MS)
        driver, results, _ = self.drive(self.source, packets)
        self.assertEqual(results, {})
        self.assertEqual(driver.runtime.step, 1)
        self.assertEqual(self.source.costs[2]["busy_ns"], 0)
        self.assertEqual(self.source.costs[2]["duration_ns"], 0)
        replay = StreamDecisions(limit_ns=NS, frozen=self.source.groups)
        other, results, _ = self.drive(replay, packets)
        self.assertEqual(other.now, NS)
        self.assertEqual(results, {})
