"""SSH contributor mode. The two endpoints use pipes and unrelated clocks, without a GPU."""

import base64
import os
import shlex
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from simple_rua.agents.claude import Claude
from simple_rua.agents.codex import Codex
from simple_rua.environment import Goal, TaskSpec
from simple_rua.recording.decisions import schedule
from simple_rua.runner import save_images
from simple_rua.tools.catalog import ToolSpec
from test_adapter_claude import messages, sse
from test_driver import Driver, TickMotion

from gib.agents import PROFILES, Session
from gib.agents.remote import client, command, receive, send
from gib.cli import parser
from gib.evaluator.remote import Serial, check_serial, supervise
from gib.registry.evidence import read

NS = 10**9


def worker(root, profile, limit):
    output = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    session = Session(*PROFILES[profile], fast=False)
    live = SimpleNamespace(session=session, ssh_output=output)
    for name in ("trace", "work", "obs", "video"):
        (root / name).mkdir()
    image = np.zeros((32, 32, 3), np.uint8)
    wrist = np.full_like(image, 255)

    def render_sample(row):
        row["wrist_rgb"] = wrist
        return image

    spec = TaskSpec(
        "unit_case",
        "test",
        {},
        image,
        30,
        (Goal("goal", image, {}, wrist_rgb=wrist),),
        tools={"move_j": ToolSpec(TickMotion, "advance", True)},
        metadata=dict(physics_hz=250, time_limit_s=limit, host_timing=2, deployment="test"),
    )
    env = SimpleNamespace(
        spec=spec, render_sample=render_sample, public_state=lambda x: x, evaluate=lambda row, seconds: None
    )
    save_images(spec, root / "obs", keys=("goal",))
    driver = Driver(env, Serial(limit * NS))
    with ExitStack() as stack, patch("simple_rua.system.host.prepare_shell", return_value=None):
        supervise(root, env, driver, stack, live, {})
        driver.source.save(root / "trace", driver.now)


class Remote(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.trace = self.root / "trace"

    def start(self, profile="astra-high", limit=45, **options):
        proc = subprocess.Popen(
            [sys.executable, "-B", __file__, str(self.root), profile, str(limit)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            **options,
        )
        self.enterContext(proc)
        self.addCleanup(lambda: proc.kill() if proc.poll() is None else None)
        return proc

    def test_command(self):
        args = parser().parse_args(
            [
                "eval",
                "tasks/example",
                "--remote",
                "user@linux",
                "--remote-dir",
                "/tmp/a b",
                "--verification",
                "output/old",
            ]
        )
        args.session = Session(*PROFILES["opus-high"], fast=False)
        cmd = command(args)
        self.assertEqual(cmd[-2], "user@linux")
        self.assertEqual(shlex.split(cmd[-1])[2], "/tmp/a b")
        self.assertIn("--ssh-worker", cmd[-1])
        self.assertNotIn("--remote ", cmd[-1])

    def test_serial(self):
        proc = self.start()
        hello = receive(proc.stdout)
        self.assertEqual(len(hello["images"]), 2)
        send(proc.stdin, tool="observe", args={}, rpc=42)
        self.assertTrue(receive(proc.stdout)["png"].startswith("iVBOR"))
        send(proc.stdin, tool="move_j", args={"ticks": 10}, rpc=43)
        self.assertTrue(receive(proc.stdout)["png"].startswith("iVBOR"))
        send(proc.stdin, tool="clock", args={}, rpc=44)
        clock = receive(proc.stdout)["data"]
        send(proc.stdin, finish=True)
        self.assertFalse(receive(proc.stdout)["deadline"])
        send(proc.stdin, version="fixture", fixture=True, argv=[], permissions={}, events="")
        self.assertEqual(proc.wait(timeout=15), 0)
        groups = read(self.trace / "decisions.json")["requests"]
        costs = read(self.trace / "target_costs.json")
        self.assertEqual(len(groups), 4)
        self.assertGreaterEqual(costs["tools"][1]["duration_ns"], 40_000_000)
        self.assertEqual(clock["elapsed_s"], costs["tools"][2]["start_ns"] / NS)
        self.assertEqual(
            costs["online_ns"], schedule(groups, {x["call"]: x["duration_ns"] for x in costs["tools"]})[0]
        )

    def test_execute_keeps_wrist_and_history_on_worker(self):
        proc = self.start()
        hello = receive(proc.stdout)
        self.assertEqual(len(hello["images"]), 2)
        self.assertEqual(hello["opening"]["goals"][0]["wrist_image_path"], "../obs/wrist/goal.png")
        actions = [dict(tool="move_j", ticks=10)] * 2
        send(proc.stdin, tool="execute", args={"actions": actions}, rpc=1)
        reply = receive(proc.stdout)
        obs = self.root / "obs"
        self.assertEqual(base64.b64decode(reply["png"]), (obs / "step-002.png").read_bytes())
        self.assertEqual(reply["data"]["history_path"], "../obs/execute-1.json")
        first, last = read(obs / "execute-1.json")
        self.assertEqual(last["wrist_image_path"], reply["data"]["wrist_image_path"])
        send(proc.stdin, tool="view_image", args={"path": first["wrist_image_path"]}, rpc=2)
        wrist = base64.b64decode(receive(proc.stdout)["png"])
        self.assertEqual(wrist, (obs / "wrist/step-001.png").read_bytes())
        send(proc.stdin, finish=True)
        self.assertFalse(receive(proc.stdout)["deadline"])
        send(proc.stdin, version="fixture", fixture=True, argv=[], permissions={}, events="")
        self.assertEqual(proc.wait(timeout=15), 0)

    def test_deadline(self):
        proc = self.start(limit=1)
        receive(proc.stdout)
        self.assertTrue(receive(proc.stdout)["deadline"])
        send(proc.stdin, version="fixture", fixture=True, argv=[], permissions={}, events="")
        self.assertEqual(proc.wait(timeout=15), 0)
        self.assertEqual(read(self.trace / "target_costs.json"), dict(online_ns=NS, tools=[]))

    def test_deadline_during_motion(self):
        proc = self.start(limit=1)
        receive(proc.stdout)
        send(proc.stdin, tool="move_j", args={"ticks": 1000}, rpc=1)
        self.assertEqual(receive(proc.stdout), {"deadline": True})
        send(proc.stdin, version="fixture", fixture=True, argv=[], permissions={}, events="")
        self.assertEqual(proc.wait(timeout=15), 0)
        costs = read(self.trace / "target_costs.json")
        self.assertEqual(costs["online_ns"], NS)
        (motion,) = costs["tools"]
        self.assertEqual(motion["start_ns"] + motion["duration_ns"], NS)

    def test_disconnect(self):
        proc = self.start(stderr=subprocess.PIPE)
        receive(proc.stdout)
        proc.stdin.close()
        self.assertNotEqual(proc.wait(timeout=10), 0)
        self.assertIn(b"Incomplete or oversized SSH", proc.stderr.read())
        self.assertFalse((self.root / "entry.json").exists())

    @unittest.skipUnless(os.getenv("SIMPLE_RUA_CLI_FIXTURES"), "needs local Codex and Claude Code")
    def test_native_clients(self):
        base = self.root
        for profile in PROFILES:
            with self.subTest(profile=profile):
                self.root = base / profile
                self.root.mkdir()
                self.native(profile)

    def native(self, profile):
        class Service(BaseHTTPRequestHandler):
            count = 0

            def log_message(self, *args):
                pass

            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                if self.path.partition("?")[0] not in ("/v1/responses", "/v1/messages"):
                    self.send_error(404)
                    return
                Service.count += 1
                i = Service.count
                if i > 2:
                    self.send_error(400)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                if profile == "opus-high":
                    for event in messages(i):
                        self.wfile.write(sse(event))
                    return
                rid = f"resp_{i}"
                self.wfile.write(
                    sse(dict(type="response.created", response=dict(id=rid, status="in_progress")))
                )
                if i == 1:
                    item = dict(
                        type="function_call",
                        id="fc_1",
                        call_id="call_1",
                        namespace="mcp__robot",
                        name="observe",
                        arguments="{}",
                    )
                else:
                    item = dict(
                        type="message",
                        id="msg",
                        role="assistant",
                        phase="final_answer",
                        content=[dict(type="output_text", text="Done.")],
                    )
                for suffix in ("added", "done"):
                    self.wfile.write(
                        sse(dict(type="response.output_item." + suffix, output_index=0, item=item))
                    )
                self.wfile.write(
                    sse(
                        dict(
                            type="response.completed",
                            response=dict(
                                id=rid,
                                object="response",
                                status="completed",
                                output=[item],
                                usage=dict(input_tokens=100, output_tokens=10, total_tokens=110),
                            ),
                        )
                    )
                )

        with ThreadingHTTPServer(("127.0.0.1", 0), Service) as server, ExitStack() as stack:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            stack.callback(server.shutdown)
            url = f"http://127.0.0.1:{server.server_port}"
            original = Codex.prepare

            def codex(agent, opening):
                launch = original(agent, opening)
                launch.argv[2:2] = [
                    "-c",
                    'model_provider="fixture"',
                    "-c",
                    "check_for_update_on_startup=false",
                    "-c",
                    f'model_providers.fixture={{name="Local",base_url="{url}/v1",wire_api="responses",supports_websockets=false,request_max_retries=0,stream_max_retries=0}}',
                ]
                return launch

            claude = Claude.prepare

            def local(agent, opening):
                agent.test_url = url
                return claude(agent, opening)

            proc = self.start(profile)
            session = Session(*PROFILES[profile], fast=False)
            home = self.root / "client"
            home.mkdir()
            env = dict(
                HOME=str(home),
                CODEX_HOME=str(home),
                PATH=os.environ["PATH"],
                NO_PROXY="127.0.0.1,localhost",
                HTTP_PROXY="http://127.0.0.1:1",
                HTTPS_PROXY="http://127.0.0.1:1",
                OPENBLAS_NUM_THREADS="1",
            )
            with (
                patch.object(Codex, "prepare", codex),
                patch.object(Claude, "prepare", local),
                patch.dict(os.environ, env, clear=True),
            ):
                client(home, session, proc)
            self.assertEqual(proc.wait(timeout=15), 0)
            trace = self.root / "trace"
            groups = read(trace / "decisions.json")
            costs = read(trace / "target_costs.json")
            permissions = read(trace / "permissions.json")
            launch = read(trace / "invocation.json")
            check_serial(trace, groups, costs, permissions, launch, 45 * NS)
            self.assertEqual(Service.count, 2)
            groups["requests"][0]["calls"][0]["tool"] = "run"
            with self.assertRaises(ValueError):
                check_serial(trace, groups, costs, permissions, launch, 45 * NS)


if __name__ == "__main__":
    worker(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]))
