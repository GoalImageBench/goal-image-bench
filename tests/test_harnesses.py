"""Exercise installed CLIs through local SSE servers, real MCP and the decision clock."""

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

from PIL import Image
from simple_rua.agents import HARNESSES, Opening
from simple_rua.agents.evaluation import Evaluation
from simple_rua.recording.decisions import Decisions
from simple_rua.runner import collect
from simple_rua.tools.bridge import Bridge

from gib.agents import OPUS, check_invocation


def anthropic(i, model):
    usage = dict(input_tokens=100, output_tokens=1, cache_creation_input_tokens=0, cache_read_input_tokens=0)
    msg = dict(
        type="message",
        id=f"msg_{i}",
        role="assistant",
        model=model,
        content=[],
        stop_reason=None,
        stop_sequence=None,
        usage=usage,
    )
    if i == 1:
        block = dict(type="tool_use", id="toolu_1", name="mcp__robot__get_robot_spec", input={})
        delta = dict(type="input_json_delta", partial_json="{}")
    else:
        block = dict(type="text", text="")
        delta = dict(type="text_delta", text="Done.")
    yield dict(type="message_start", message=msg)
    yield dict(type="content_block_start", index=0, content_block=block)
    yield dict(type="content_block_delta", index=0, delta=delta)
    yield dict(type="content_block_stop", index=0)
    if i == 1:
        time.sleep(0.35)  # Claude can already dispatch MCP before this response finishes.
    stop = dict(stop_reason="tool_use" if i == 1 else "end_turn", stop_sequence=None)
    yield dict(type="message_delta", delta=stop, usage=dict(output_tokens=10))
    yield dict(type="message_stop")


def google(i, model):
    call = dict(name="mcp_robot_get_robot_spec", args={"toolSummary": "Check robot"})
    part = dict(functionCall=call) if i == 1 else dict(text="Done.")
    candidate = dict(content=dict(role="model", parts=[part]), finishReason="STOP", index=0)
    yield dict(
        candidates=[candidate],
        modelVersion=model,
        responseId=f"resp{i}",
        usageMetadata=dict(promptTokenCount=20, candidatesTokenCount=7, totalTokenCount=27),
    )


def compatible(i, model):
    delta = dict(role="assistant")
    if i == 1:
        fn = dict(name="robot_get_robot_spec", arguments="{}")
        delta["tool_calls"] = [dict(index=0, id="call_1", type="function", function=fn)]
    else:
        delta["content"] = "Done."
    for d, reason in [(delta, None), ({}, "tool_calls" if i == 1 else "stop")]:
        yield dict(
            id=f"chatcmpl-{i}",
            object="chat.completion.chunk",
            created=int(time.time()),
            model=model,
            choices=[dict(index=0, delta=d, finish_reason=reason)],
            usage=dict(prompt_tokens=21, completion_tokens=8, total_tokens=29),
        )


@unittest.skipUnless(os.getenv("SIMPLE_RUA_CLI_FIXTURES"), "requires the installed agent CLIs")
class Harnesses(unittest.TestCase):
    def test_claude(self):
        body = self.exercise("claude", OPUS, "high", anthropic)
        self.assertEqual(body["output_config"]["effort"], "high")
        self.assertEqual(body["model"], OPUS)
        self.assertEqual(sum(x["type"] == "image" for x in body["messages"][0]["content"]), 3)

    def test_gemini(self):
        body = self.exercise("agy", "Gemini 4 Neon (High)", None, google)
        self.assertEqual(sum("inlineData" in x for x in body["contents"][0]["parts"]), 3)

    def test_opencode(self):
        body = self.exercise("opencode", "opencode/vision", None, compatible)
        self.assertEqual(body["model"], "vision")
        self.assertEqual(json.dumps(body["messages"]).count("data:image/png"), 3)

    def exercise(self, name, model, effort, response):
        out = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        stack = self.enterContext(ExitStack())
        for directory in ("work", "obs", "trace", "tmp"):
            (out / directory).mkdir()
        for i, key in enumerate(("start", "a", "b")):
            Image.new("RGB", (32, 32), (i * 80, 0, 0)).save(out / f"obs/{key}.png")
        goals = tuple(dict(index=i, label=k, image_path=f"../obs/{k}.png") for i, k in enumerate("ab"))
        opening = Opening(
            "Check the robot", {}, ("get_robot_spec",), {"image_path": "../obs/start.png"}, goals
        )
        bodies, sends = [], []

        class Local(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                bodies.append(body)
                i = len(bodies)
                if i > 2:
                    self.send_error(400)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("request-id", f"req_{i}")
                self.end_headers()
                for msg in response(i, body.get("model", model)):
                    if "type" in msg:
                        self.wfile.write(f"event: {msg['type']}\n".encode())
                    self.wfile.write(f"data: {json.dumps(msg)}\n\n".encode())
                    self.wfile.flush()
                if response is compatible:
                    self.wfile.write(b"data: [DONE]\n\n")

        def log(event, **row):
            if event == "tool.begin":
                at = source.before(row["id"], row["tool"], row["sent_ns"], 0)
                source.after(row["id"], at)
                sends.append(at)

        spec = SimpleNamespace(metadata={"host_timing": 2}, fps=30, tools=(), goals=(), get_robot_spec=dict)
        server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), Local))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        stack.callback(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}"
        env = dict(HOME=str(out), PATH=os.environ["PATH"], GIB_OPENCODE_BASE_URL=url + "/v1")
        with patch.dict(os.environ, env, clear=True):
            agent = HARNESSES[name](
                out, model, effort, stack=stack, test_url=None if name == "opencode" else url
            )
            ev = Evaluation(agent)
            source = Decisions(limit_ns=900_000_000_000, evidence=ev)
            launch = agent.instrument(ev.prepare(opening))
        launch.env.update(
            NO_PROXY="127.0.0.1,localhost", HTTPS_PROXY="http://127.0.0.1:1", HTTP_PROXY="http://127.0.0.1:1"
        )
        stdin = stack.enter_context(launch.stdin.open("rb")) if launch.stdin else subprocess.DEVNULL
        with (
            Bridge(out, SimpleNamespace(spec=spec), log, shell=True).serve(),
            subprocess.Popen(
                launch.argv, env=launch.env, cwd=out / "work", stdin=stdin, stdout=subprocess.PIPE
            ) as proc,
        ):
            timer = threading.Timer(30, proc.kill)
            timer.start()
            try:
                self.assertEqual(collect(proc, out / "trace", name, log, agent, True), 0)
            finally:
                timer.cancel()
        self.assertEqual(len(bodies), 2)
        self.assertEqual(len(sends), 1)
        self.assertGreater(source.finish(0), sends[0])
        first, second = ev.requests(final=True)
        self.assertLessEqual(first.end_ns, second.start_ns)
        if name == "claude":
            self.assertLess(sends[0], first.end_ns - first.start_ns)
        result = ev.audit()
        self.assertEqual(len(result["receipts"]), 2)
        meta = dict(agent=name, model=model, effort=effort, fast=False)
        self.assertTrue(check_invocation(meta, dict(meta, argv=launch.argv, fixture=True), result))
        return bodies[0]
