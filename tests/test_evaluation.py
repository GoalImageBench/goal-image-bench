"""Deployment CLI policies and real-time evidence. No model accounts are used."""
import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from simple_rua.agents import HARNESSES, Opening
from simple_rua.agents.codex_timing import select
from simple_rua.agents.evaluation import Evaluation
from simple_rua.recording.decisions import Decisions, MissingEvidence
from simple_rua.tools.bridge import Bridge


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.stack = self.enterContext(ExitStack())
        for name in ("work", "obs", "trace", "tmp", "home"):
            (self.out/name).mkdir()
        self.opening = Opening("Check the robot", {}, ("get_robot_spec",),
                               {"image_path": "../obs/start.png"})
        (self.out/"obs/start.png").write_bytes(b"fixture")

    def new(self, name="codex"):
        agent = HARNESSES[name](self.out, "gpt-6.3-astra" if name == "codex" else "fixture/vision",
                                "high" if name == "codex" else None, stack=self.stack,
                                test_url=None if name == "codex" else "http://127.0.0.1:1")
        return Evaluation(agent, fast=name == "codex")

    def test_preflight_and_forbidden_native_calls(self):
        data = dict(models=[dict(slug="gpt-6.3-astra", tool_mode="code_mode_only")])
        codex = self.new()
        with patch("simple_rua.agents.codex.subprocess.check_output", return_value=json.dumps(data)):
            cmd = codex.prepare(self.opening).argv
        self.assertIn('service_tier="fast"', cmd)
        self.assertNotIn("tool_mode", (codex.trace/"codex-tools.json").read_text())
        self.assertIn("shell_tool", cmd)
        codex.observe(dict(type="item.started", item=dict(type="tool_call", id=2, tool="exec")), 10)
        self.assertEqual(codex.audit()["violations"], ["exec"])
        for name, event in (
            ("claude", dict(type="assistant", message=dict(content=[dict(type="tool_use", name="Bash")]))),
            ("opencode", dict(type="tool_use", part=dict(tool="bash"))),
            ("agy", dict(event="step_update", step_update=dict(step_type="tool", tool_name="command"))),
        ):
            with self.subTest(harness=name):
                evidence = self.new(name)
                launch = evidence.prepare(self.opening)
                if name == "claude":
                    self.assertEqual(launch.argv[launch.argv.index("--tools")+1], "")
                elif name == "opencode":
                    config = json.loads((evidence.harness.home/".config/opencode/opencode.json").read_text())
                    self.assertEqual(config["permissions"][0]["effect"], "deny")
                    self.assertFalse(config["mcp"]["servers"]["robot"]["codemode"])
                else:
                    profile = evidence.harness.home/".gemini/config/agents/robot.md"
                    self.assertIn("tools: []", profile.read_text())
                evidence.observe(event, 20)
                self.assertEqual(len(evidence.audit()["violations"]), 1)

    def test_native_intervals_and_server_identity(self):
        ev = self.new()
        ev.allowed = ("list_mcp_resources",)
        ev.tools = self.opening.tools
        for key, start, stamp in ((1, True, 11), (2, True, 12), (2, False, 16), (1, False, 19)):
            item = dict(type="mcp_tool_call", server="codex", tool="list_mcp_resources", id=key)
            ev.observe(dict(type="item.started" if start else "item.completed", item=item), stamp)
        self.assertEqual(ev.native_intervals(), ((11, 19),))
        for server in ("robot", "other"):
            item = dict(type="mcp_tool_call", server=server, tool="get_robot_spec")
            ev.observe(dict(type="item.started", item=item), 40)
        self.assertEqual(ev.audit()["violations"], ["other/get_robot_spec"])

    def test_retried_http_request_retains_failure(self):
        ev = self.new()
        span = dict(name="stream_request", trace="abc", parent="p", usage={})
        ev.receive(dict(mono_ns=800, wall_ns=300, records=[
            dict(span, span="a", start=10, end=20),
            dict(signal="http_error", at=20, status=503),
            dict(span, span="b", start=80, end=100),
            dict(signal="completed", at=130, tier="priority", effort="high", model="gpt-6.3-astra")]))
        first, second = ev.requests(final=True)
        self.assertEqual((first.status, first.end_ns), ("failed", 520))
        self.assertEqual((second.status, second.start_ns, second.end_ns), ("completed", 580, 630))
        self.assertNotEqual(first.id, second.id)
        self.assertEqual(ev.audit()["failures"], ["http_error"])

    def test_dispatch_exported_after_later_tool_send(self):
        ev = self.new()
        span = dict(name="stream_request", trace="abc", usage={})
        ev.receive(dict(mono_ns=800, wall_ns=300, records=[
            dict(span, span="a", parent="p1", start=10, end=20),
            dict(signal="completed", at=25),
            dict(span, name="try_run_sampling_request", span="p1", parent="root", start=5, end=75)]))
        with self.assertRaises(MissingEvidence):
            ev.requests(through_ns=705, timeout=.001)
        ev.receive(dict(mono_ns=1000, wall_ns=500, records=[
            dict(span, span="b", parent="p2", start=150, end=165),
            dict(signal="completed", at=215)]))
        first, second = ev.requests(through_ns=705)
        self.assertEqual((first.end_ns, second.start_ns, second.end_ns), (525, 650, 715))

    def test_live_signal_while_outer_span_open(self):
        ev = self.new()
        with self.assertRaises(MissingEvidence):
            ev.requests(through_ns=1, timeout=.001)
        ev.receive(dict(mono_ns=1200, wall_ns=200, records=[
            dict(name="stream_request", trace="t", span="s", parent="outer", start=10, end=20, usage={})]))
        before, = ev.requests()
        self.assertEqual(before.start_ns, 1010)
        self.assertIsNone(before.end_ns)
        with self.assertRaises(MissingEvidence):
            ev.requests(through_ns=1100, timeout=.001)
        ev.receive(dict(mono_ns=1400, wall_ns=400, records=[
            dict(signal="completed", at=310, tier="priority", effort="high", model="gpt-6.3-astra")]))
        # A ready response needs neither a grace period nor the outer sampling span.
        with patch("time.monotonic_ns", return_value=1100):
            after, = ev.requests(through_ns=1100, timeout=0)
        self.assertEqual((after.id, after.end_ns), (before.id, 1310))
        self.assertNotIn("sampling_end", after.points)
        self.assertEqual(ev.audit()["failures"], [])

    def test_tool_waits_for_both_queues_and_uses_source_times(self):
        # Completion preceded the send by 3 ms. The second batch arrived 57 ms after the send.
        dispatch = dict(name="stream_request", trace="t", span="s", parent="p", start=0, end=10, usage={})
        done = dict(signal="completed", at=5_000_000_000)
        for first, second in ((dispatch, done), (done, dispatch)):
            with self.subTest(first=first.get("name", "completed")):
                ev = self.new()
                clock = Decisions(limit_ns=10_000_000_000, evidence=ev)
                ev.receive(dict(mono_ns=5_002_000_000, wall_ns=5_002_000_000, records=[first]))
                late = dict(mono_ns=5_060_000_000, wall_ns=5_060_000_000, records=[second])
                with patch.object(ev.condition, "wait", side_effect=lambda _: ev.receive(late)) as wait:
                    at = clock.before(1, "move_j", 5_003_000_000, 0)
                wait.assert_called_once()
                self.assertEqual(at, 5_000_000_000)
                clock.after(1, at)
                self.assertEqual(clock.finish(at), at)

    def test_failure_and_redaction(self):
        attrs = [dict(key=k, value=dict(stringValue=v)) for k, v in (
            ("event.name", "codex.api_request"), ("http.response.status_code", "503"),
            ("request.body", "secret"))]
        row, = select(dict(resourceLogs=[dict(scopeLogs=[dict(logRecords=[
            dict(observedTimeUnixNano=15, attributes=attrs)])])]))
        self.assertNotIn("secret", json.dumps(row))
        ev = self.new()
        ev.receive(dict(mono_ns=20, wall_ns=20, records=[row]))
        self.assertIn("http_error", ev.audit()["failures"])

    @unittest.skipUnless(os.getenv("SIMPLE_RUA_CODEX_FIXTURE"), "opt in to the installed CLI and loopback SSE")
    def test_direct_mcp_offline(self):
        from PIL import Image
        Image.new("RGB", (32, 32)).save(self.out/"obs/start.png")
        ev = self.new()
        source = Decisions(limit_ns=900_000_000_000, evidence=ev)
        bodies, sends = [], []

        class Local(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                packet = self.rfile.read(int(self.headers["Content-Length"]))
                if self.path != "/v1/responses" or len(bodies) >= 2:
                    self.send_error(400)
                    return
                bodies.append(json.loads(packet))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                rid = f"resp_{len(bodies)}"
                item = (dict(type="function_call", id="fc_1", call_id="call_1", namespace="mcp__robot",
                             name="get_robot_spec", arguments="{}") if len(bodies) == 1 else
                        dict(type="message", id="msg_1", role="assistant", content=[dict(type="output_text", text="OK")]))
                usage = dict(input_tokens=100, output_tokens=10, total_tokens=110)
                for event in (dict(type="response.created",response=dict(id=rid, status="in_progress")),
                              dict(type="response.output_item.added", output_index=0, item=item),
                              dict(type="response.output_item.done", output_index=0, item=item),
                              dict(type="response.completed", response=dict(id=rid, object="response",
                                   status="completed", output=[item], usage=usage))):
                    if len(bodies) == 1 and event["type"] == "response.completed":
                        time.sleep(.35)
                    self.wfile.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())
                    self.wfile.flush()

        def log(event, **data):
            if event == "tool.begin":
                at = source.before(data["id"], data["tool"], data["sent_ns"], 0)
                source.after(data["id"], at)
                sends.append((at, ev.requests()[0].end_ns))

        spec = SimpleNamespace(metadata={"host_timing":2}, fps=30, tools=(), goals=(), get_robot_spec=dict)
        env = dict(HOME=str(self.out/"home"), CODEX_HOME=str(self.out/"home"), TMPDIR=str(self.out/"tmp"),
                   PATH=os.environ["PATH"], NO_PROXY="127.0.0.1,localhost", HTTPS_PROXY="http://127.0.0.1:1",
                   HTTP_PROXY="http://127.0.0.1:1", OPENBLAS_NUM_THREADS="1")
        with patch.dict(os.environ, env, clear=True):
            launch = ev.harness.instrument(ev.prepare(self.opening))
        with ThreadingHTTPServer(("127.0.0.1", 0), Local) as http, \
             Bridge(self.out, SimpleNamespace(spec=spec), log, shell=True).serve():
            threading.Thread(target=http.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{http.server_port}/v1"
            args = ["-c", 'model_provider="fixture"', "-c", "check_for_update_on_startup=false", "-c",
                    f'model_providers.fixture={{name="Local",base_url="{url}",wire_api="responses",'
                    'request_max_retries=0,stream_max_retries=0}']
            try:
                result = subprocess.run([*launch.argv[:2], *args, *launch.argv[2:]], env=launch.env,
                                        cwd=self.out/"work", text=True, capture_output=True,
                                        stdin=subprocess.DEVNULL, timeout=25)
            finally:
                http.shutdown()
        self.assertEqual(result.returncode, 0, result.stderr)
        for line in result.stdout.splitlines():
            ev.observe(json.loads(line), time.monotonic_ns())
        self.assertEqual(len(bodies), 2)
        self.assertEqual(bodies[0]["service_tier"], "priority")
        self.assertEqual(bodies[0]["reasoning"]["effort"], "high")
        tools = [t for part in bodies[0]["input"] for group in part.get("tools", []) for t in group["tools"]]
        self.assertIn("get_robot_spec", [t["name"] for t in tools])
        self.assertNotIn("exec", [t["name"] for t in tools])
        self.assertEqual(len(sends), 1)
        self.assertIsNotNone(sends[0][1])
        first, _ = ev.requests(final=True)
        self.assertEqual(sends[0][1], first.points["completed"])
        self.assertLess(sends[0][0], first.end_ns - first.start_ns)
        self.assertGreater(source.finish(0), sends[0][0])
        audit = ev.audit()
        self.assertEqual((audit["violations"], audit["failures"]), ([], []))
        self.assertEqual(audit["service_tier"], "priority")
