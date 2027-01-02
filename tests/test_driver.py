"""Exercise the deployment scheduler at real 250 Hz tick and 30 Hz exposure rates."""
import asyncio
import json
import tempfile
import threading
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image
from simple_rua.environment import MotionResult, TaskSpec
from simple_rua.recording.driver import TargetDriver
from simple_rua.recording.target import NS
from simple_rua.tools.bridge import Bridge
from simple_rua.tools.catalog import Arguments, ToolSpec


class TickMotion(Arguments):
    ticks: int
    status: str = "completed"



class Controller:
    def __init__(self):
        self.lock = threading.Lock()
        self.tick = self.step = 0
        self.job = None

    def snapshot(self):
        return dict(tick=self.tick, step=self.step, moving=bool(self.job), state={"tick": self.tick})

    def advance(self):
        self.tick += 1
        if self.job and self.tick == self.job["end"]:
            self.job["result"] = MotionResult(self.step, self.tick, self.job["status"])
            self.job = None

    def validate_actions(self, actions):
        pass

    def submit(self, tool, args):
        self.step += 1
        self.job = dict(end=self.tick + args["ticks"], status=args.get("status", "completed"))
        return self.job

    def query(self, tool, args):
        return dict(tick=self.tick)


class Driver(TargetDriver):
    def open_runtime(self, stop):
        return nullcontext(Controller())


class Deployment(unittest.TestCase):
    def boot(self, *, first=20_000_000, final=0, limit=900, image_ns=0, video=True):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "obs").mkdir()
        self.events = []
        self.end = None
        self.stop = stop = threading.Event()
        spec = TaskSpec("test", "task", {}, np.zeros((2, 2, 3), np.uint8), 30,
                        tools={"move_j": ToolSpec(TickMotion, "advance", True),
                               "solve_ik": ToolSpec(Arguments, "read tick")},
                        metadata=dict(physics_hz=250, time_limit_s=limit))
        env = SimpleNamespace(spec=spec, render_sample=lambda _: spec.start, public_state=lambda x: x,
                              evaluate=lambda row, seconds: None)
        source = SimpleNamespace(before=lambda key, tool, sent, now: first if key == 1 else now,
                                 after=lambda key, now: None, finish=lambda now: now + final)
        driver = Driver(env, source, image_ns=image_ns, record_video=video)
        self.bridge = Bridge(root, driver, lambda kind, **event: self.events.append((kind, event)),
                             shell=True, driver=driver)
        self.bridge.run_command = lambda cmd: dict(output=cmd, exit_code=0, truncated=False)
        self.stream = driver.stream(stop, SimpleNamespace(handle_request=lambda: None), self, self.bridge)
        self.addCleanup(self.stream.close)
        self.append(next(self.stream), self.bridge.publish)
        return driver

    def append(self, frame, publish):
        frame.host["frame"] = (frame.target_ns * 30) // NS
        self.pts = (frame.target_ns + 500) // 1000
        self.end = frame
        publish(frame)

    def finish(self):
        self.stop.set()
        self.assertEqual(list(self.stream), [])

    def test_clock_reads_decision_time_without_action_or_observation(self):
        from simple_rua.tools.robot import create_server

        driver = self.boot(first=65_125_123_456, limit=120)
        server = create_server(self.bridge.root, ["clock"])
        clock, = [tool for tool in asyncio.run(server.list_tools()) if tool.name == "clock"]
        self.assertEqual(clock.inputSchema["properties"], {})
        expected = dict(elapsed="01:05.125", remaining="00:54.875",
                        elapsed_s=65.125123456, remaining_s=54.874876544)
        for _ in range(2):
            self.assertEqual(self.bridge.call("clock", {}), dict(data=expected))
        self.assertEqual((driver.now, driver.runtime.tick, driver.runtime.step),
                         (65_125_123_456, 16281, 0))
        self.assertFalse(any(k == "observation" for k, _ in self.events))
        self.finish()

    def test_clock_cannot_return_after_deadline(self):
        driver = self.boot(first=NS, limit=1)
        self.assertIn("error", self.bridge.call("clock", {}))
        self.assertTrue(driver.timed_out)
        self.finish()

    def test_stream_feedback_and_zero_cost_calls(self):
        driver = self.boot()
        for tool in ("solve_ik", "run", "run"):
            self.bridge.call(tool, {"cmd": "sleep 3"} if tool == "run" else {})
            self.assertEqual((driver.now, driver.runtime.tick), (20_000_000, 5))
        response = self.bridge.call("execute", {"actions": [{"tool": "move_j", "ticks": 250}] * 2})
        self.assertEqual(driver.now, 2_043_333_334)
        self.assertEqual(response["data"]["state"], {"tick": 508})
        self.assertEqual(driver.runtime.tick, 510)
        self.assertEqual(driver.runtime.step, 2)
        self.assertEqual([e["min_tick"] for k, e in self.events if k == "observation"], [505])
        data = response["data"]
        self.assertEqual(data["intermediate_images"], ["../obs/step-001.png"])
        self.assertEqual(data["image_path"], "../obs/step-002.png")
        self.assertTrue((self.bridge.root / "obs/step-001.png").is_file())
        history = json.loads((self.bridge.root / "obs/execute-4.json").read_text())
        self.assertEqual([r["sample_ns"] for r in history], [1_000_000_000, 2_033_333_334])
        self.assertEqual([r["end_ns"] for r in history], [1_020_000_000, 2_020_000_000])
        self.assertEqual([r["state"]["tick"] for r in history], [250, 508])
        self.finish()
        self.assertTrue(self.end.terminal)
        self.assertEqual(self.end.target_ns, driver.now)

    def test_separate_wrist_files_are_paired_with_the_primary_exposure(self):
        driver = self.boot()

        def render(row):
            row["wrist_rgb"] = np.full((2, 2, 3), row["tick"], dtype=np.uint8)
            return driver.spec.start

        driver.env.render_sample = render
        action = {"tool": "move_j", "ticks": 18}
        reply = self.bridge.call("execute", {"actions": [action, action]})
        self.assertEqual(reply["image"], "obs/step-002.png")
        self.assertEqual(reply["data"]["wrist_image_path"], "../obs/wrist/step-002.png")
        obs = self.bridge.root / "obs"
        history = json.loads((obs / "execute-1.json").read_text())
        for row in history:
            path = self.bridge.root / row["wrist_image_path"].removeprefix("../")
            with Image.open(path) as wrist:
                self.assertEqual(wrist.getpixel((0, 0))[0], row["state"]["tick"])
        self.assertFalse(list((self.bridge.root / "trace").rglob("*.png")))
        result = self.bridge.call("observe", {})
        self.assertEqual(result["data"]["wrist_image_path"], "../obs/wrist/look-2.png")
        self.assertTrue((obs / "wrist/look-2.png").exists())
        self.finish()

    def test_stall_returns_one_feedback(self):
        driver = self.boot(first=20_000_001)
        stop = {"tool": "move_j", "ticks": 19, "status": "stalled"}
        response = self.bridge.call("execute", {"actions": [stop, stop]})
        self.assertIn("stalled", response["data"]["error"])
        self.assertEqual(response["data"]["intermediate_images"], [])
        self.assertEqual(driver.runtime.step, 1)
        self.assertEqual([e["sampled_tick"] for k, e in self.events if k == "observation"], [25])
        self.assertEqual(driver.now, 110_000_000)
        self.finish()

    def test_cutoff_halfway_through_motion(self):
        driver = self.boot(first=899_980_000_000)
        self.assertIn("error", self.bridge.call("move_j", {"ticks": 10}))
        self.assertTrue(driver.timed_out)
        self.assertTrue(self.end.moving)
        self.assertEqual((driver.now, self.end.tick), (900 * NS, 225_000))
        self.assertFalse(any(k == "observation" for k, _ in self.events))
        self.finish()

    def test_reference_feedback_waits_without_pixels(self):
        from unittest.mock import Mock

        driver = self.boot(first=20_000_001, image_ns=17_000_000, video=False)
        self.assertIsNotNone(self.end.rgb)
        driver.env.render_sample = Mock(side_effect=AssertionError("unexpected camera render"))
        # The second motion starts at 128 ms and misses the 200 ms exposure.
        for tick, ready in ((25, 127_000_000), (58, 260_333_334)):
            reply = self.bridge.call("move_j", {"ticks": 19})
            self.assertNotIn("image", reply)
            self.assertEqual(reply["data"]["state"]["tick"], tick)
            self.assertEqual(driver.now, ready)
        self.finish()
        self.assertIsNone(self.end.rgb)
        self.assertFalse(list((self.bridge.root / "obs").iterdir()))
        driver.env.render_sample.assert_not_called()

    def test_deadline_precedes_equal_time_delivery(self):
        for video in (True, False):
            driver = self.boot(first=96_000_000, image_ns=10_000_000, limit=.12, video=video)
            self.assertIn("error", self.bridge.call("move_j", {"ticks": 1}))
            self.assertTrue(driver.timed_out)
            self.assertFalse(any(k == "observation" for k, _ in self.events))
            self.finish()
            self.assertEqual(self.end.target_ns, 120_000_000)

    def test_ordinary_observe_uses_latest_available_exposure(self):
        driver = self.boot(first=125_000_000, image_ns=10_000_000)
        response = self.bridge.call("observe", {})
        self.assertEqual(response["data"]["state"], {"tick": 25})
        self.assertEqual(driver.now, 135_000_000)
        self.finish()

    def test_cutoff_on_submission(self):
        driver = self.boot(final=10 * NS, limit=1)
        self.finish()
        self.assertEqual((driver.now, driver.timed_out), (NS, True))
        driver = self.boot(final=NS, limit=1)
        self.finish()
        self.assertEqual((driver.now, driver.timed_out), (NS, True))

    def test_replay_displays_resolved_tool_and_submission_times(self):
        from simple_rua.replay.index import activity, session

        events = [
            dict(event="tool.begin", id=7, tool="run", arguments={"cmd": "true"}, target_ns=0, mono_ns=10),
            dict(event="target.decision", source="environment", data=dict(call=7, end_ns=20_000_000), mono_ns=20),
            dict(event="tool.end", id=7, target_ns=20_000_000, mono_ns=30),
            dict(event="message", text="Finished", target_ns=20_000_000, mono_ns=40),
            dict(event="agent.submitted", target_ns=20_000_000, mono_ns=40),
            dict(event="target.finish", source="environment", data=dict(end_ns=50_000_000), mono_ns=50)]
        calls, notes, views = session(None, None, events, lambda x: x)
        activity(events, calls, views, lambda x: x)
        self.assertEqual((calls[0]["ms"], calls[0]["done"]), (20, 20))
        self.assertEqual(notes, [dict(ms=50, text="Finished", final=True)])
        self.assertEqual(events[0]["target_ns"], 0)
        self.assertEqual(events[0]["t_ms"], 20)
